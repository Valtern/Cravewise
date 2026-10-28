"""Pinned three-way NLI; CPU only, no remote code or runtime model downloads."""

import hashlib
import time
from pathlib import Path

import numpy as np

MODEL_ID = "cross-encoder/nli-MiniLM2-L6-H768"
MODEL_REVISION = "b95119ce93d3e065de6214e38cd4a97b0f2f2c6d"
MODEL_FILES = {
    "model_quint8_avx2.onnx": (
        "onnx/model_quint8_avx2.onnx",
        "44391a5241a62e0083c1a8899a71e69a092b95aea5ba89e14062925468eceac7",
    ),
    "tokenizer.json": (
        "tokenizer.json",
        "82139106e603ee4e1d5bc99d056ccbed5a92bc24848b1b5a7137c26e00d0dbf6",
    ),
    "config.json": (
        "config.json",
        "8b0e41caff7567c0f53e6983f35591c3dec59507c9173ab125c5823394fb57f3",
    ),
}


class NliScorer:
    def __init__(self, directory: Path):
        import onnxruntime as ort
        from tokenizers import Tokenizer

        for name, (_, expected) in MODEL_FILES.items():
            with (directory / name).open("rb") as source:
                if hashlib.file_digest(source, "sha256").hexdigest() != expected:
                    raise ValueError("Source model checksum mismatch")
        self.ort = ort
        self.tokenizer = Tokenizer.from_file(str(directory / "tokenizer.json"))
        self.tokenizer.no_truncation()
        self.tokenizer.enable_padding()
        options = ort.SessionOptions()
        options.intra_op_num_threads = 1
        options.inter_op_num_threads = 1
        options.enable_cpu_mem_arena = False
        self.session = ort.InferenceSession(
            str(directory / "model_quint8_avx2.onnx"),
            options,
            providers=["CPUExecutionProvider"],
        )
        self.inputs = {x.name for x in self.session.get_inputs()}

    def score(self, premise, hypotheses, *, deadline, run_options):
        result = []
        for start in range(0, len(premise), 2):
            if time.monotonic() >= deadline:
                raise TimeoutError("Source inference budget exhausted")
            pairs = list(
                zip(premise[start : start + 2], hypotheses[start : start + 2], strict=True)
            )
            encoded = self.tokenizer.encode_batch(pairs)
            if any(len(e.ids) > 512 for e in encoded):
                # Never silently truncate the final instructions or the craving.
                raise ValueError("Source context exceeds model window")
            inputs = {
                "input_ids": np.asarray([e.ids for e in encoded], dtype=np.int64),
                "attention_mask": np.asarray([e.attention_mask for e in encoded], dtype=np.int64),
                "token_type_ids": np.asarray([e.type_ids for e in encoded], dtype=np.int64),
            }
            logits = self.session.run(
                None,
                {k: v for k, v in inputs.items() if k in self.inputs},
                run_options,
            )[0]
            if logits.shape != (len(pairs), 3) or not np.isfinite(logits).all():
                raise ValueError("Invalid source-model logits")
            values = np.exp(logits - logits.max(axis=1, keepdims=True))
            result.extend((values / values.sum(axis=1, keepdims=True)).tolist())
        return result
