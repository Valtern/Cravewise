"""Local CPU prototype over the unchanged study/Phase 1 engine; never a live arm."""

import argparse
import json
from pathlib import Path

from research.cpu_distillation.data import digest, read
from research.cpu_distillation.models import permutation


def refine(prepared, kind, model, documents, index=None):
    order = prepared["baseline_order"]
    if prepared["gpu_input"] is None or not order:
        return order
    if any(str(rid) not in documents for rid in order):
        raise ValueError("Model corpus differs from authoritative candidates")
    query = prepared["gpu_input"]["query"]
    if kind == "bi":
        if index is None:
            vectors = model.encode([documents[str(rid)]["semantic_text"] for rid in order])
        else:
            import numpy as np

            vectors = np.stack([index[rid] for rid in order])
        scores = (vectors @ model.encode([query])[0]).tolist()
        return permutation(order, dict(zip(order, scores, strict=True)))
    if kind != "cross":
        raise ValueError("Unknown CPU student")
    scores = model.scores(
        query, [prepared["gpu_input"]["evidence"][str(rid)] for rid in order[:50]]
    )
    return permutation(order, dict(zip(order[:50], scores, strict=True)), 50)


def run(directory, kind, payload, request):
    from research.cpu_distillation.cpu import CPUModel
    from research.human_study.engine import prepare_search

    prepared = prepare_search(request)
    # Guarded/empty results never instantiate or invoke the student.
    if prepared["gpu_input"] is None or not prepared["baseline_order"]:
        return {
            "status": prepared["status"],
            "order": prepared["baseline_order"],
            "student_applied": False,
        }
    if prepared["metadata"]["catalog_sha256"] != payload["source_freeze"]["catalog_sha256"]:
        raise ValueError("Frozen catalog mismatch")
    model = CPUModel(directory, kind)
    index = None
    if kind == "bi":
        import numpy as np

        metadata = read(directory / "index.json")
        if (
            metadata["model_sha256"] != digest((directory / "student-int8.onnx").read_bytes())
            or metadata["documents_sha256"] != digest(payload["documents"])
            or metadata["index_sha256"] != digest((directory / "index.npz").read_bytes())
        ):
            raise ValueError("Stale student vector index")
        with np.load(directory / "index.npz", allow_pickle=False) as stored:
            index = dict(zip(stored["ids"].tolist(), stored["vectors"], strict=True))
    order = refine(prepared, kind, model, payload["documents"], index)
    names = {r["id"]: r["name"] for r in prepared["recipes"]}
    return {
        "status": prepared["status"],
        "order": order,
        "student_applied": True,
        "model_sha256": digest((directory / "student-int8.onnx").read_bytes()),
        "top_five": [{"id": rid, "name": names[rid]} for rid in order[:5]],
        "feasible_count": len(order),
        "offline_prototype": True,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, required=True)
    parser.add_argument("--kind", choices=["bi", "cross"], required=True)
    parser.add_argument("--payload", type=Path, required=True)
    parser.add_argument(
        "--request",
        type=Path,
        required=True,
        help="Local public test constraints JSON; never uploaded",
    )
    args = parser.parse_args()
    print(
        json.dumps(
            run(args.directory, args.kind, read(args.payload), read(args.request)),
            ensure_ascii=False,
        )
    )
