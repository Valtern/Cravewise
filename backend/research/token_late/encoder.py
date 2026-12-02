"""Pinned ColBERT ONNX inference, with explicit original query/doc masking."""

import hashlib
import string
from pathlib import Path

import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer

FILES = {
    "model.onnx": "bd4bee8b055ed7a8e8b6e401792ae6e9137d9712c35eaa16f915ba69cae6d633",
    "tokenizer.json": "d241a60d5e8f04cc1b2b3e9ef7a4921b27bf526d9f6050ab90f9267a1f9e5c66",
}
REVISION = "934fa8bb4ce2284f4c2baa232d81aca4d076fa5e"


def query_inputs(tokens):
    ids = [101, 1, *tokens, 102]
    length = max(32, ((len(ids) + 15) // 16) * 16)
    if length > 128:
        raise ValueError("Query exceeds frozen token bound")
    return ids + [103] * (length - len(ids)), [1] * len(ids) + [0] * (length - len(ids))


def chunks(tokens):
    if not tokens:
        raise ValueError("Empty source")
    for start in range(0, len(tokens), 257):
        yield [101, 2, *tokens[start : start + 297], 102]
        if start + 297 >= len(tokens):
            break


def late_scores(query, vectors, offsets, ids):
    """Exact per-recipe token MaxSim; never max across different recipes."""
    blocks = [vectors[offsets[i] : offsets[i + 1]] for i in ids]
    lengths = [len(block) for block in blocks]
    packed = np.concatenate(blocks).astype(np.float32)
    similarities = packed @ query.T
    starts = np.cumsum([0, *lengths[:-1]])
    return np.maximum.reduceat(similarities, starts, axis=0).sum(axis=1)


class Encoder:
    def __init__(self, directory: Path):
        for name, expected in FILES.items():
            if hashlib.sha256((directory / name).read_bytes()).hexdigest() != expected:
                raise ValueError("Pinned model artifact mismatch: " + name)
        self.tokenizer = Tokenizer.from_file(str(directory / "tokenizer.json"))
        self.tokenizer.no_truncation()
        self.tokenizer.no_padding()
        self.punctuation = {
            self.tokenizer.encode(symbol, add_special_tokens=False).ids[0]
            for symbol in string.punctuation
        }
        options = ort.SessionOptions()
        options.intra_op_num_threads = 2
        options.inter_op_num_threads = 1
        self.session = ort.InferenceSession(
            str(directory / "model.onnx"), options, providers=["CPUExecutionProvider"]
        )

    def tokens(self, text):
        return self.tokenizer.encode(text, add_special_tokens=False).ids

    def infer(self, batches, masks):
        length = max(map(len, batches))
        ids = np.zeros((len(batches), length), dtype=np.int64)
        attention = np.zeros_like(ids)
        for i, (row, mask) in enumerate(zip(batches, masks, strict=True)):
            ids[i, : len(row)] = row
            attention[i, : len(row)] = mask
        output = self.session.run(
            None,
            {"input_ids": ids, "attention_mask": attention, "token_type_ids": np.zeros_like(ids)},
        )[0]
        if output.shape != (*ids.shape, 96) or not np.isfinite(output).all():
            raise ValueError("Invalid trained token output")
        output /= np.maximum(np.linalg.norm(output, axis=2, keepdims=True), 1e-12)
        return output

    def query(self, text):
        ids, mask = query_inputs(self.tokens(text))
        # Expansion has attention zero but participates in scoring, as in ColBERT.
        return self.infer([ids], [mask])[0]

    def documents(self, token_batches):
        output = self.infer(token_batches, [[1] * len(row) for row in token_batches])
        result = []
        for i, ids in enumerate(token_batches):
            keep = [j for j, token in enumerate(ids) if token and token not in self.punctuation]
            result.append(output[i, keep].astype(np.float16))
        return result
