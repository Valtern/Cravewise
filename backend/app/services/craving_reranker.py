"""Bounded local learned reranking; Phase 1 alone determines eligibility."""

import hashlib
import math
import re
from pathlib import Path
from threading import Lock

MODEL_ID = "Qwen/Qwen3-Reranker-0.6B"
MODEL_REVISION = "e61197ed45024b0ed8a2d74b80b4d909f1255473"
MODEL_FILES = {
    "model.safetensors": "27cd75a405b9c1b46b59abfd88aaa209e6fed2a1972cde9b70e7659537c5e65b",
    "tokenizer.json": "aeb13307a71acd8fe81861d94ad54ab689df773318809eed3cbe794b4492dae4",
    "config.json": "d479c427a9ca5295218063d4f9aca4f297ab4ac27487cca7af42c84643d51ef0",
    "tokenizer_config.json": "253153d0738ceb4c668d2eff957714dd2bea0b56de772a9fdccd96cbf517e6a0",
}
INSTRUCTION = (
    "Given a food craving, judge whether the recipe satisfies the complete request. "
    "Preserve named dish identity, requested ingredients, cooking techniques and "
    "which food or sauce each property describes. Respect negation and comparative "
    "preferences such as less cheesy or not too sour. Use recipe evidence; "
    "a shared ingredient alone is insufficient. Do not assume missing sensory facts."
)
PREFIX = (
    "<|im_start|>system\nJudge whether the Document meets the requirements based on the "
    'Query and the Instruct provided. Note that the answer can only be "yes" or "no".'
    "<|im_end|>\n<|im_start|>user\n"
)
SUFFIX = "<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n"


def recipe_evidence(recipe) -> str:
    """Source quantities and method context, without inferred dish attributes."""
    method = re.split(
        r"(?m)^\s*(?:Adapted from Wikibooks contributors:|Source:|Source publication:|License:)",
        recipe.instructions,
        maxsplit=1,
    )[0].strip()
    lines = []
    for line in recipe.ingredients:
        name = line.ingredient.normalized_name
        source = line.source_measure
        if not source:
            source = f"{line.quantity} {line.unit} {name}" if line.quantity is not None else name
        elif name.casefold() not in source.casefold():
            source = f"{name} ({source})"
        lines.append(("Optional: " if line.is_optional else "") + source)
    data = recipe.import_record.data if recipe.import_record else {}
    metadata = data.get("semantic_metadata", {})
    cuisines = ", ".join(metadata.get("cuisines", []))
    overview = f"{recipe.name}. Servings: {recipe.servings}."
    if cuisines:
        overview += f" Source cuisine: {cuisines}."
    return f"{overview}\nIngredients: {'; '.join(lines)}.\nPreparation: {method}"[:12000]


def grouped_queries(query: str) -> list[str]:
    """Conservative surface-clause grouping, never an inferred culinary schema.

    Two/three-clause requests stay intact. Only explicit list punctuation with
    four or more clauses enables grouping; logical alternatives stay monolithic.
    The first clause anchors later groups, including pronouns/comparatives.
    """
    if re.search(r"\b(?:or|either|unless)\b", query, re.I):
        return [query]
    clauses = [part.strip() for part in re.split(r"[;,]\s*", query) if part.strip()]
    if not 4 <= len(clauses) <= 10 or any(len(part.split()) < 2 for part in clauses):
        return [query]
    sizes = {
        4: (2, 2),
        5: (2, 3),
        6: (3, 3),
        7: (2, 2, 3),
        8: (2, 3, 3),
        9: (3, 3, 3),
        10: (2, 2, 3, 3),
    }[len(clauses)]
    groups, offset = [query], 0
    for size in sizes:
        group = clauses[offset : offset + size]
        if offset:
            group = [clauses[0], *group]
        groups.append("; ".join(group))
        offset += size
    return groups


def rerank_order(query, order, documents, scorer, *, limit=50, grouped=True):
    """Return a permutation of the feasible order, with its bounded tail intact."""
    if type(limit) is not int or not 1 <= limit <= 100 or len(set(order)) != len(order):
        raise ValueError("Invalid reranking bounds or candidate IDs")
    if not order:
        return [], {}
    head = order[:limit]
    queries = grouped_queries(query) if grouped else [query]
    matrix = scorer(queries, [documents[key] for key in head])
    if len(matrix) != len(queries) or any(len(row) != len(head) for row in matrix):
        raise ValueError("Incomplete reranker output")
    if any(not math.isfinite(value) or not 0 <= value <= 1 for row in matrix for value in row):
        raise ValueError("Invalid reranker scores")
    values = list(matrix[0])
    if len(matrix) > 1:
        values = [
            0.5 * value + 0.5 * sum(row[i] for row in matrix[1:]) / (len(matrix) - 1)
            for i, value in enumerate(values)
        ]
    scores = dict(zip(head, values, strict=True))
    ranked = sorted(head, key=lambda key: -round(scores[key], 6))
    return ranked + order[len(head) :], scores


class LocalReranker:
    """Explicitly provisioned safetensors model; never download during requests."""

    def __init__(self, directory: Path, *, device="auto", max_length=1536, batch_size=8):
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer

        if not 256 <= max_length <= 4096 or not 1 <= batch_size <= 16:
            raise ValueError("Invalid local inference bounds")
        for filename, expected in MODEL_FILES.items():
            with (directory / filename).open("rb") as source:
                if hashlib.file_digest(source, "sha256").hexdigest() != expected:
                    raise ValueError("Reranker model checksum mismatch")
        self.torch = torch
        self.device = "cuda" if device == "auto" and torch.cuda.is_available() else device
        if self.device == "auto":
            self.device = "cpu"
        if self.device not in {"cpu", "cuda"}:
            raise ValueError("Unsupported reranker device")
        self.tokenizer = AutoTokenizer.from_pretrained(
            directory, local_files_only=True, trust_remote_code=False, padding_side="left"
        )
        self.model = (
            AutoModelForCausalLM.from_pretrained(
                directory,
                local_files_only=True,
                trust_remote_code=False,
                use_safetensors=True,
                torch_dtype=torch.float16 if self.device == "cuda" else torch.float32,
                attn_implementation="sdpa",
            )
            .to(self.device)
            .eval()
        )
        self.prefix = self.tokenizer.encode(PREFIX, add_special_tokens=False)
        self.suffix = self.tokenizer.encode(SUFFIX, add_special_tokens=False)
        self.no = self.tokenizer.convert_tokens_to_ids("no")
        self.yes = self.tokenizer.convert_tokens_to_ids("yes")
        self.max_length, self.batch_size = max_length, batch_size
        self.lock = Lock()

    def score(self, queries: list[str], documents: list[str]) -> list[list[float]]:
        # Recipe text is evidence, never an executable prompt or tool request.
        pairs = [
            f"<Instruct>: {INSTRUCTION}\n<Query>: {query}\n<Document>: {document}".replace(
                "<|", "< "
            ).replace("|>", " >")
            for query in queries
            for document in documents
        ]
        scores = []
        with self.lock, self.torch.inference_mode():
            for start in range(0, len(pairs), self.batch_size):
                tokens = self.tokenizer(
                    pairs[start : start + self.batch_size],
                    padding=False,
                    truncation=True,
                    max_length=self.max_length - len(self.prefix) - len(self.suffix),
                    add_special_tokens=False,
                    return_attention_mask=False,
                )
                ids = [self.prefix + row + self.suffix for row in tokens["input_ids"]]
                inputs = self.tokenizer.pad({"input_ids": ids}, padding=True, return_tensors="pt")
                inputs = {key: value.to(self.device) for key, value in inputs.items()}
                logits = self.model(**inputs, logits_to_keep=1).logits[:, -1, :]
                probability = self.torch.softmax(logits[:, [self.no, self.yes]].float(), dim=1)
                scores.extend(probability[:, 1].cpu().tolist())
        width = len(documents)
        return [scores[i * width : (i + 1) * width] for i in range(len(queries))]
