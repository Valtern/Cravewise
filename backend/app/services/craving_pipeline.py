"""Opt-in GPU retrieval refinement, bounded after authoritative feasibility."""

import hashlib
from collections import OrderedDict
from threading import Lock

from app.services.craving_plan import expand_candidates
from app.services.craving_verifier import LocalRecipeVerifier

POLICY = "source-verified-top20-v1"


class CravingPipeline:
    def __init__(self, coarse, verifier):
        self.coarse = coarse
        self.verifier = verifier
        self.cache = OrderedDict()
        self.lock = Lock()

    def rank(self, query, order, evidence, names):
        if not order:
            return [], {}
        key = (
            query,
            tuple(order),
            tuple(names[rid] for rid in order),
            tuple(hashlib.sha256(evidence[rid].encode()).digest() for rid in order),
        )
        with self.lock:
            if key in self.cache:
                self.cache.move_to_end(key)
                ranked, priorities = self.cache[key]
                return list(ranked), dict(priorities)
            expanded = expand_candidates(query, order, evidence, names)
            head = expanded[:80]
            values = self.coarse.score([query], [evidence[rid] for rid in head])[0]
            if len(values) != len(head) or any(not 0 <= value <= 1 for value in values):
                raise ValueError("Invalid coarse ranking output")
            coarse_scores = dict(zip(head, values, strict=True))
            coarse_order = (
                sorted(head, key=lambda rid: -round(coarse_scores[rid], 6)) + expanded[len(head) :]
            )
            checked = coarse_order[:20]
            verified, _ = self.verifier.score(query, [evidence[rid] for rid in checked])
            if len(verified) != len(checked) or any(not 0 <= value <= 1 for value in verified):
                raise ValueError("Invalid recipe verification output")
            verified_scores = dict(zip(checked, verified, strict=True))
            ranked = (
                sorted(checked, key=lambda rid: -round(verified_scores[rid], 6))
                + coarse_order[len(checked) :]
            )
            # These are ordering priorities, not calibrated relevance probabilities.
            priorities = {rid: 0.0 for rid in ranked}
            priorities.update({rid: round(1 + value, 6) for rid, value in coarse_scores.items()})
            priorities.update({rid: round(2 + value, 6) for rid, value in verified_scores.items()})
            self.cache[key] = (tuple(ranked), dict(priorities))
            if len(self.cache) > 32:
                self.cache.popitem(last=False)
            return ranked, priorities


def load_pipeline(reranker_dir, verifier_dir):
    import torch

    if not torch.cuda.is_available():
        raise RuntimeError("The optional source verifier requires a CUDA runtime")
    from app.services.craving_plan import LocalQueryPlanner
    from app.services.craving_reranker import LocalReranker

    torch.backends.cuda.matmul.allow_tf32 = False
    planner = LocalQueryPlanner(verifier_dir, device="cuda")
    coarse = LocalReranker(reranker_dir, device="cuda")
    return CravingPipeline(coarse, LocalRecipeVerifier(planner))
