"""Bounded teacher-supervised fitting; held-out query labels are never read here."""

import argparse
import gc
import random
import time
from pathlib import Path

from research.cpu_distillation.data import SEED, digest, read, write
from research.cpu_distillation.models import Student, expected


def examples(labels, queries, documents, split, exclusions):
    lookup = {q["id"]: q for q in queries if q["split"] == split}
    rows, triples = [], []
    for qid, teacher in labels.items():
        if qid not in lookup:
            continue
        query = lookup[qid]
        allowed = []
        for rid, probabilities in teacher["labels"].items():
            key = int(rid)
            doc = documents[rid]
            if [qid, key] in exclusions:
                continue
            if split == "train" and (
                doc["split"] != "train" or doc["source"] not in {"basedcooking", "howtocook"}
            ):
                raise ValueError("Forbidden source or held-out recipe in training")
            if split == "validation" and doc["split"] == "test":
                raise ValueError("Test recipe leaked into validation")
            expected(probabilities)
            rows.append((query["text"], doc["evidence"], probabilities))
            allowed.append((key, expected(probabilities)))
        ranked = sorted(allowed, key=lambda pair: -pair[1])
        for first in ranked[:4]:
            for second in ranked[-4:]:
                gap = first[1] - second[1]
                if first[0] != second[0] and gap >= 0.25:
                    triples.append(
                        (
                            query["text"],
                            documents[str(first[0])]["semantic_text"],
                            documents[str(second[0])]["semantic_text"],
                            gap,
                        )
                    )
    if not rows or not triples:
        raise ValueError("Insufficient teacher labels or meaningful ranking differences")
    return rows, triples


def seed_everything(seed):
    import numpy as np
    import torch

    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.cuda.manual_seed_all(seed)
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    torch.use_deterministic_algorithms(True, warn_only=True)


def loss(model, batch):
    torch = model.torch
    if model.kind == "bi":
        query, positive, negative, targets = zip(*batch, strict=True)
        q, p, n = [model.embeddings(list(texts)) for texts in (query, positive, negative)]
        predicted = (q * p).sum(1) - (q * n).sum(1)
        return torch.nn.functional.mse_loss(predicted, torch.tensor(targets, device=model.device))
    queries, documents, probabilities = zip(*batch, strict=True)
    logp = model.logits(list(queries), list(documents)).log_softmax(-1)
    targets = torch.tensor(probabilities, dtype=torch.float32, device=model.device)
    return torch.nn.functional.kl_div(logp, targets, reduction="batchmean")


def fit(base, kind, training, validation, destination, *, epochs=4, batch_size=8):
    import torch

    seed_everything(SEED)
    model = Student(base, kind, device="cuda")
    optimizer = torch.optim.AdamW(model.parameters(), lr=2e-5, weight_decay=0.01)
    rng, curves = random.Random(SEED), []
    best, best_epoch = float("inf"), None
    torch.cuda.reset_peak_memory_stats()
    started = time.perf_counter()
    for epoch in range(1, epochs + 1):
        indices = list(range(len(training)))
        rng.shuffle(indices)
        model.train()
        losses = []
        for offset in range(0, len(indices), batch_size):
            batch = [training[i] for i in indices[offset : offset + batch_size]]
            optimizer.zero_grad(set_to_none=True)
            value = loss(model, batch)
            if not torch.isfinite(value):
                raise ValueError("Nonfinite training loss")
            value.backward()
            torch.nn.utils.clip_grad_norm_(list(model.parameters()), 1.0)
            optimizer.step()
            losses.append(float(value.detach()))
        model.eval()
        evaluated = []
        with torch.inference_mode():
            for offset in range(0, len(validation), batch_size):
                batch = validation[offset : offset + batch_size]
                evaluated.append((float(loss(model, batch)), len(batch)))
        val = sum(x * n for x, n in evaluated) / sum(n for _, n in evaluated)
        record = {
            "epoch": epoch,
            "training_loss": sum(losses) / len(losses),
            "validation_loss": val,
            "elapsed_seconds": time.perf_counter() - started,
        }
        curves.append(record)
        print({"candidate": kind, **record}, flush=True)
        if val < best:
            best, best_epoch = val, epoch
            model.save(destination)
    result = {
        "kind": kind,
        "seed": SEED,
        "epochs": epochs,
        "batch_size": batch_size,
        "optimizer": "AdamW",
        "lr": 2e-5,
        "weight_decay": 0.01,
        "gradient_norm": 1.0,
        "loss": "MarginMSE" if kind == "bi" else "KL(A/B/C/D)",
        "training_examples": len(training),
        "validation_examples": len(validation),
        "selected_epoch": best_epoch,
        "selected_validation_loss": best,
        "selection_rule": "minimum validation loss; no test labels accessed",
        "curves": curves,
        "elapsed_seconds": time.perf_counter() - started,
        "peak_allocated_bytes": torch.cuda.max_memory_allocated(),
        "peak_reserved_bytes": torch.cuda.max_memory_reserved(),
        "files": {
            p.name: {"bytes": p.stat().st_size, "sha256": digest(p.read_bytes())}
            for p in sorted(destination.iterdir())
            if p.is_file()
        },
    }
    del model, optimizer
    gc.collect()
    torch.cuda.empty_cache()
    return result


def reproduce(base, sample):
    import torch

    hashes = []
    for _ in range(2):
        seed_everything(SEED)
        model = Student(base, "bi", device="cuda")
        optimizer = torch.optim.AdamW(model.parameters(), lr=2e-5, weight_decay=0.01)
        model.train()
        value = loss(model, sample)
        value.backward()
        torch.nn.utils.clip_grad_norm_(list(model.parameters()), 1.0)
        optimizer.step()
        values = [p.detach().cpu().numpy().tobytes() for p in model.parameters()]
        hashes.append(digest(b"".join(values)))
        del values, model, optimizer
        gc.collect()
        torch.cuda.empty_cache()
    if hashes[0] != hashes[1]:
        raise ValueError("Identical-seed update reproduction failed")
    return {"seed": SEED, "identical_one_update_sha256": hashes[0], "repetitions": 2}


def run(directory, base, output):
    import torch

    if not torch.cuda.is_available() or "A100" not in torch.cuda.get_device_name():
        raise RuntimeError("Owner requires Colab A100 training; no hardware substitution")
    queries = read(directory / "queries-trainval.json")
    documents = read(directory / "documents.json.gz")
    artifact = read(directory / "teacher-trainval.json.gz")
    validate_artifact(artifact, queries, documents)
    labels = artifact["results"]
    audit = read(directory / "training-audit.json")
    validate_audit(
        audit, artifact, documents, digest((directory / "teacher-trainval.json.gz").read_bytes())
    )
    exclusions = audit["excluded"]
    training = examples(labels, queries, documents, "train", exclusions)
    validation = examples(labels, queries, documents, "validation", exclusions)
    output.mkdir(parents=True, exist_ok=False)
    proof = reproduce(base, training[1][:8])
    results = {}
    for kind, index in [("bi", 1), ("cross", 0)]:
        results[kind] = fit(base, kind, training[index], validation[index], output / kind)
    report = {
        "models": results,
        "reproduction": proof,
        "device": torch.cuda.get_device_name(),
        "torch": torch.__version__,
        "human_training_examples": 0,
        "teacher_rows": len(training[0]),
        "ranking_triples": len(training[1]),
        "test_accessed": False,
        "training_artifacts": {
            name: digest((directory / name).read_bytes())
            for name in [
                "teacher-trainval.json.gz",
                "queries-trainval.json",
                "documents.json.gz",
                "training-audit.json",
            ]
        },
    }
    write(output / "selection.json", report)
    return report


def validate_artifact(artifact, queries, documents):
    if any(q["split"] not in {"train", "validation"} for q in queries):
        raise ValueError("Test queries are not allowed in fitting inputs")
    if not artifact.get("complete") or set(artifact["results"]) != {q["id"] for q in queries}:
        raise ValueError("Incomplete teacher artifact")
    if artifact.get("documents_sha256") != digest(documents):
        raise ValueError("Teacher source mismatch")
    if artifact.get("queries_sha256") != digest(queries):
        raise ValueError("Teacher query mismatch")


def validate_audit(audit, artifact, documents, teacher_sha256, minimum=24):
    if audit.get("teacher_sha256") != teacher_sha256 or len(audit.get("cases", [])) < minimum:
        raise ValueError("Missing or stale factual teacher audit")
    excluded, seen = [], set()
    for row in audit["cases"]:
        key = (row["qid"], row["rid"])
        if key in seen or not row["qid"].startswith("train-"):
            raise ValueError("Duplicate or nontraining audit case")
        seen.add(key)
        if str(row["rid"]) not in artifact["results"][row["qid"]]["labels"]:
            raise ValueError("Audit references an unobserved judgment")
        evidence = documents[str(row["rid"])]["evidence"]
        if row.get("grade") not in list("ABCD") or not row.get("reason") or not row.get("quotes"):
            raise ValueError("Audit needs an explicit source-supported decision")
        if any(not quote or quote not in evidence for quote in row["quotes"]):
            raise ValueError("Audit source quote mismatch")
        if row["decision"] == "exclude":
            excluded.append([row["qid"], row["rid"]])
        elif row["decision"] != "retain":
            raise ValueError("Unsupported audit decision")
    if sorted(audit["excluded"]) != sorted(excluded):
        raise ValueError("Audit exclusions do not match reviewed decisions")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ["directory", "base", "output"]:
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    run(args.directory, args.base, args.output)
