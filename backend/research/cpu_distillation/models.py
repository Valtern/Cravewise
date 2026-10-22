"""Small research students; optional Torch imports stay outside normal backend CI."""

import itertools
import json
import math
from pathlib import Path

MODEL_ID = "sentence-transformers/all-MiniLM-L6-v2"
REVISION = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
GAINS = [1.0, 2 / 3, 1 / 3, 0.0]


def expected(row):
    if len(row) != 4 or any(not math.isfinite(p) or not 0 <= p <= 1 for p in row):
        raise ValueError("Invalid teacher distribution")
    if abs(sum(row) - 1) > 1e-5:
        raise ValueError("Teacher class probabilities do not sum to one")
    return sum(p * g for p, g in zip(row, GAINS, strict=True))


def permutation(order, scores, limit=None):
    """Stable finite-score sorting only; never admit or drop a Phase 1 ID."""
    if len(set(order)) != len(order):
        raise ValueError("Duplicate eligible IDs")
    head = order if limit is None else order[:limit]
    if set(scores) != set(head) or any(not math.isfinite(v) for v in scores.values()):
        raise ValueError("Incomplete or invalid student scores")
    return sorted(head, key=lambda k: -round(scores[k], 6)) + order[len(head) :]


class Student:
    def __init__(self, directory, kind, *, device="cpu", checkpoint=False, attention="sdpa"):
        import torch
        from transformers import AutoModel, AutoTokenizer

        if kind not in {"bi", "cross"} or device not in {"cpu", "cuda"}:
            raise ValueError("Unsupported research model")
        self.torch, self.kind, self.device = torch, kind, device
        self.tokenizer = AutoTokenizer.from_pretrained(
            directory, local_files_only=True, trust_remote_code=False
        )
        self.encoder = AutoModel.from_pretrained(
            directory,
            local_files_only=True,
            trust_remote_code=False,
            attn_implementation=attention,
        ).to(device)
        self.head = (
            torch.nn.Linear(self.encoder.config.hidden_size, 4).to(device)
            if kind == "cross"
            else None
        )
        if checkpoint and self.head is not None:
            from safetensors.torch import load_file

            self.head.load_state_dict(load_file(str(Path(directory) / "head.safetensors")))
        self.eval()

    def parameters(self):
        return itertools.chain(
            self.encoder.parameters(), self.head.parameters() if self.head is not None else []
        )

    def train(self):
        self.encoder.train()
        if self.head is not None:
            self.head.train()

    def eval(self):
        self.encoder.eval()
        if self.head is not None:
            self.head.eval()

    def embeddings(self, texts):
        torch = self.torch
        inputs = self.tokenizer(
            texts, padding=True, truncation=True, max_length=256, return_tensors="pt"
        ).to(self.device)
        output = self.encoder(**inputs).last_hidden_state
        mask = inputs["attention_mask"].unsqueeze(-1)
        pooled = (output * mask).sum(1) / mask.sum(1).clamp(min=1)
        return torch.nn.functional.normalize(pooled, dim=1)

    def logits(self, queries, documents):
        if self.head is None:
            raise ValueError("Cross-encoder head required")
        inputs = self.tokenizer(
            queries,
            documents,
            padding=True,
            truncation="only_second",
            max_length=384,
            return_tensors="pt",
        ).to(self.device)
        return self.head(self.encoder(**inputs).last_hidden_state[:, 0])

    def encode(self, texts, batch_size=16):
        torch = self.torch
        self.eval()
        with torch.inference_mode():
            return torch.cat(
                [
                    self.embeddings(texts[i : i + batch_size]).cpu()
                    for i in range(0, len(texts), batch_size)
                ]
            )

    def scores(self, query, documents, batch_size=8):
        torch = self.torch
        if self.head is None:
            raise ValueError("Cross-encoder head required")
        self.eval()
        rows = []
        with torch.inference_mode():
            for start in range(0, len(documents), batch_size):
                batch = documents[start : start + batch_size]
                probabilities = self.logits([query] * len(batch), batch).softmax(-1)
                weights = torch.tensor(GAINS, device=self.device)
                rows.extend((probabilities @ weights).cpu().tolist())
        return rows

    def save(self, directory):
        from safetensors.torch import save_file

        directory = Path(directory)
        directory.mkdir(parents=True, exist_ok=True)
        self.encoder.save_pretrained(directory, safe_serialization=True)
        self.tokenizer.save_pretrained(directory)
        if self.head is not None:
            save_file(
                {k: v.detach().cpu().contiguous() for k, v in self.head.state_dict().items()},
                str(directory / "head.safetensors"),
            )
        (directory / "student.json").write_text(
            json.dumps(
                {
                    "kind": self.kind,
                    "base_model": MODEL_ID,
                    "revision": REVISION,
                    "max_length": 256 if self.kind == "bi" else 384,
                    "policy": "offline-qwen-distillation-v1",
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
