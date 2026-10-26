"""Offline full-query rank fusion v1. Never imported by serving or study code."""

from app.services.craving_plan import _bm25

POLICY = "offline-full-query-rrf60-v1"


def sparse_order(query, order, documents):
    scores = _bm25(query, {rid: documents[rid] for rid in order})
    return sorted((rid for rid in order if scores[rid] > 0), key=lambda rid: -round(scores[rid], 6))


def fuse(order, sparse_orders):
    if len(set(order)) != len(order):
        raise ValueError("Duplicate feasible ID")
    feasible = set(order)
    scores = {rid: 1 / (60 + rank) for rank, rid in enumerate(order, 1)}
    for sparse in sparse_orders:
        if len(set(sparse)) != len(sparse) or not set(sparse) <= feasible:
            raise ValueError("Invalid sparse membership")
        for rank, rid in enumerate(sparse, 1):
            scores[rid] += 1 / (60 + rank)
    return sorted(order, key=lambda rid: -round(scores[rid], 12))
