"""CPU-only ONNX students with bounded ranking and no application configuration."""

import argparse
import ctypes
import json
import os
import platform
import statistics
import time
from pathlib import Path

from research.cpu_distillation.data import digest, read, write
from research.cpu_distillation.models import GAINS, Student, permutation


class CPUModel:
    def __init__(self, directory, kind, *, quantized=True):
        import numpy as np
        import onnxruntime as ort
        from tokenizers import Tokenizer

        self.np, self.kind = np, kind
        self.tokenizer = Tokenizer.from_file(str(directory / "tokenizer.json"))
        self.tokenizer.enable_truncation(
            max_length=256 if kind == "bi" else 384,
            strategy="longest_first" if kind == "bi" else "only_second",
        )
        self.tokenizer.enable_padding()
        options = ort.SessionOptions()
        options.intra_op_num_threads = 1
        options.inter_op_num_threads = 1
        model = directory / ("student-int8.onnx" if quantized else "student-fp32.onnx")
        self.session = ort.InferenceSession(str(model), options, providers=["CPUExecutionProvider"])

    def encode(self, inputs, batch_size=16):
        np = self.np
        chunks = []
        for start in range(0, len(inputs), batch_size):
            batch = self.tokenizer.encode_batch(inputs[start : start + batch_size])
            arrays = {
                "input_ids": np.array([e.ids for e in batch], dtype=np.int64),
                "attention_mask": np.array([e.attention_mask for e in batch], dtype=np.int64),
                "token_type_ids": np.array([e.type_ids for e in batch], dtype=np.int64),
            }
            chunks.append(self.session.run(None, arrays)[0])
        return np.concatenate(chunks)

    def scores(self, query, documents):
        logits = self.encode([(query, doc) for doc in documents], batch_size=8)
        p = self.np.exp(logits - logits.max(axis=1, keepdims=True))
        p /= p.sum(axis=1, keepdims=True)
        return (p @ self.np.array(GAINS, dtype=self.np.float32)).tolist()


def export(directory, kind, samples=None):
    import numpy as np
    import torch
    from onnxruntime.quantization import QuantType, quantize_dynamic

    torch.set_num_threads(1)
    student = Student(directory, kind, checkpoint=True, attention="eager")

    class Wrapper(torch.nn.Module):
        def __init__(self):
            super().__init__()
            self.encoder = student.encoder
            self.head = student.head

        def forward(self, input_ids, attention_mask, token_type_ids):
            output = self.encoder(
                input_ids=input_ids, attention_mask=attention_mask, token_type_ids=token_type_ids
            ).last_hidden_state
            if self.head is not None:
                return self.head(output[:, 0])
            mask = attention_mask.unsqueeze(-1)
            pooled = (output * mask).sum(1) / mask.sum(1).clamp(min=1)
            return torch.nn.functional.normalize(pooled, dim=1)

    inputs = student.tokenizer(["warm bean soup"], return_tensors="pt")
    wrapper = Wrapper().eval()
    names = ["input_ids", "attention_mask", "token_type_ids"]
    fp32, quant = directory / "student-fp32.onnx", directory / "student-int8.onnx"
    torch.onnx.export(
        wrapper,
        tuple(inputs[n] for n in names),
        str(fp32),
        opset_version=17,
        dynamo=False,
        input_names=names,
        output_names=["output"],
        dynamic_axes={**{n: {0: "batch", 1: "sequence"} for n in names}, "output": {0: "batch"}},
    )
    quantize_dynamic(
        str(fp32),
        str(quant),
        weight_type=QuantType.QInt8,
        per_channel=True,
        reduce_range=True,
        op_types_to_quantize=["MatMul"],
    )
    samples = samples or (
        ["warm bean soup", "soup"]
        if kind == "bi"
        else [("warm bean soup", "Simmer beans in broth."), ("rice", "Boil rice.")]
    )
    if kind == "cross":
        queries, documents = zip(*samples, strict=True)
        checked = student.tokenizer(
            list(queries),
            list(documents),
            padding=True,
            truncation="only_second",
            max_length=384,
            return_tensors="pt",
        )
    else:
        checked = student.tokenizer(
            samples, padding=True, truncation=True, max_length=256, return_tensors="pt"
        )
    with torch.inference_mode():
        reference = wrapper(**checked).numpy()
    actual = CPUModel(directory, kind, quantized=False).encode(samples)
    quantized = CPUModel(directory, kind).encode(samples)
    error = float(np.max(np.abs(reference - actual)))
    if error > 1e-4:
        raise ValueError("Float32 ONNX export differs from Torch")
    if kind == "bi":
        drift = float(np.min(np.sum(actual * quantized, axis=1)))
        if drift < 0.98:
            raise ValueError("Quantized validation embedding cosine below 0.98")
    else:

        def score(logits):
            probabilities = np.exp(logits - logits.max(axis=1, keepdims=True))
            probabilities /= probabilities.sum(axis=1, keepdims=True)
            return probabilities @ np.array(GAINS)

        drift = float(np.max(np.abs(score(actual) - score(quantized))))
        if drift > 0.1:
            raise ValueError("Quantized validation grade error exceeds 0.1")
    return {
        "fp32_bytes": fp32.stat().st_size,
        "quantized_bytes": quant.stat().st_size,
        "fp32_sha256": digest(fp32.read_bytes()),
        "int8_sha256": digest(quant.read_bytes()),
        "export_max_absolute_error": error,
        "validation_samples": len(samples),
        "quantization_validation_drift": drift,
        "quantization": "dynamic QInt8 per-channel MatMul, reduce_range; float32 embeddings",
    }


def peak_ram():
    if os.name == "nt":
        from ctypes import wintypes

        class Counters(ctypes.Structure):
            _fields_ = [
                ("cb", wintypes.DWORD),
                ("PageFaultCount", wintypes.DWORD),
                *[
                    (name, ctypes.c_size_t)
                    for name in [
                        "PeakWorkingSetSize",
                        "WorkingSetSize",
                        "QuotaPeakPagedPoolUsage",
                        "QuotaPagedPoolUsage",
                        "QuotaPeakNonPagedPoolUsage",
                        "QuotaNonPagedPoolUsage",
                        "PagefileUsage",
                        "PeakPagefileUsage",
                    ]
                ],
            ]

        counters = Counters()
        counters.cb = ctypes.sizeof(counters)
        handle = ctypes.windll.kernel32.GetCurrentProcess
        handle.restype = wintypes.HANDLE
        memory_info = ctypes.windll.psapi.GetProcessMemoryInfo
        memory_info.argtypes = [wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD]
        memory_info.restype = wintypes.BOOL
        if not memory_info(handle(), ctypes.byref(counters), counters.cb):
            raise ctypes.WinError()
        return counters.PeakWorkingSetSize
    import resource

    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (
        1 if platform.system() == "Darwin" else 1024
    )


def profile(directory, kind, payload_path, output, baseline_dir=None, *, fp32=False):
    os.environ["OPENBLAS_NUM_THREADS"] = "1"
    os.environ["OMP_NUM_THREADS"] = "1"
    started = time.perf_counter()
    payload = read(payload_path)
    documents = payload["documents"]
    grouped = {}
    for query in payload["queries"]:
        if query["split"] == "test":
            grouped.setdefault(query["group"], []).append(query)
    selected = [rows[i % len(rows)] for i, rows in enumerate(grouped.values())]
    baseline, baseline_vectors = None, None
    ids = sorted(map(int, documents))
    if kind in {"cross", "baseline"} or (kind == "bi" and baseline_dir is not None):
        if baseline_dir is None:
            raise ValueError("Full baseline cost is required for CPU profiling")
        import numpy as np

        from app.services.semantic import Encoder, fingerprint, load_vectors

        baseline = Encoder(baseline_dir)
        baseline_vectors = np.array(
            [load_vectors()[fingerprint(documents[str(k)]["semantic_text"])] for k in ids],
            dtype=np.float32,
        )
    model = CPUModel(directory, kind, quantized=not fp32) if kind != "baseline" else None
    loaded_ms = 1000 * (time.perf_counter() - started)
    vectors, index_ms = None, 0
    if kind == "bi":
        ids = sorted(map(int, documents))
        t0 = time.perf_counter()
        index_path = directory / ("index-fp32.npz" if fp32 else "index.npz")
        if index_path.exists():
            import numpy as np

            with np.load(index_path, allow_pickle=False) as index:
                if index["ids"].tolist() != ids:
                    raise ValueError("CPU profile index membership mismatch")
                vectors = index["vectors"]
        else:
            vectors = model.encode([documents[str(k)]["semantic_text"] for k in ids])
        index_ms = 1000 * (time.perf_counter() - t0)
    elapsed = []
    for query in selected:
        order = payload["baseline_orders"][query["id"]]
        t0 = time.perf_counter()
        if baseline is not None:
            values = baseline_vectors @ baseline.encode([query["text"]])[0]
            order = permutation(order, dict(zip(ids, values.tolist(), strict=True)))
        if kind == "bi":
            values = vectors @ model.encode([query["text"]])[0]
            permutation(order, dict(zip(ids, values.tolist(), strict=True)))
        elif kind == "cross":
            values = model.scores(
                query["text"], [documents[str(k)]["evidence"] for k in order[:50]]
            )
            permutation(order, dict(zip(order[:50], values, strict=True)), 50)
        elapsed.append(1000 * (time.perf_counter() - t0))
    report = {
        "kind": kind,
        "quantized": not fp32 if model else None,
        "device": "CPUExecutionProvider",
        "threads": 1,
        "platform": platform.platform(),
        "cold_load_ms": loaded_ms,
        "index_build_ms": index_ms,
        "cold_to_ready_ms": loaded_ms + index_ms,
        "warm_ms": elapsed,
        "first_inference_ms": elapsed[0],
        "median_ms": statistics.median(elapsed[1:]),
        "max_ms": max(elapsed),
        "peak_process_ram_bytes": peak_ram(),
        "model_bytes": (
            (directory / ("student-fp32.onnx" if fp32 else "student-int8.onnx")).stat().st_size
            if model
            else 0
        )
        + ((baseline_dir / "model.onnx").stat().st_size if baseline else 0),
        "vectors_bytes": (vectors.nbytes if vectors is not None else 0)
        + (baseline_vectors.nbytes if baseline_vectors is not None else 0),
        "includes_frozen_baseline": baseline is not None,
        "queries": len(selected),
        "timing_scope": "model scoring and complete ordering; "
        "excludes feasibility/HTTP serialization",
    }
    write(output, report)
    print(json.dumps(report))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, required=True)
    parser.add_argument("--kind", choices=["bi", "cross", "baseline"], required=True)
    parser.add_argument("--payload", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--baseline-dir", type=Path)
    parser.add_argument("--fp32", action="store_true")
    args = parser.parse_args()
    profile(args.directory, args.kind, args.payload, args.output, args.baseline_dir, fp32=args.fp32)
