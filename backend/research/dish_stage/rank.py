"""Fixed ablations, without learned weights, inferred source facts or eligibility rules."""

from research.semantic_upgrade.ranking import bm25, fuse, ordered


def field_orders(query, eligible, titles, ingredients):
    channels = []
    for documents in (titles, ingredients):
        scores = bm25(query, {rid: documents[rid] for rid in eligible})
        channels.append([rid for rid in ordered(eligible, scores) if scores[rid] > 0])
    return channels


def field_rank(ordinary, channels):
    return fuse(ordinary, ordinary, *channels, k=60)


def head(ordinary, title_order):
    return list(dict.fromkeys([*ordinary[:50], *title_order[:8]]))


def condition_rank(ordinary, candidates, signals):
    """Minimize worst condition's ordinal rank, then summed ranks, then dense rank.

    Signals are similarities, NOT support probabilities or verified conditions.
    Every candidate must have the same finite signal columns. Preserve the full
    eligible tail and resolve score ties by the original dense position.
    """
    import numpy as np

    matrix = np.asarray(signals)
    if (
        matrix.ndim != 2
        or matrix.shape[0] != len(candidates)
        or matrix.shape[1] < 1
        or not np.isfinite(matrix).all()
        or len(set(candidates)) != len(candidates)
        or not set(candidates) <= set(ordinary)
    ):
        raise ValueError("Invalid condition similarities or candidate membership")
    positions = {rid: i for i, rid in enumerate(ordinary)}
    ranks = np.empty(matrix.shape, dtype=int)
    for column in range(matrix.shape[1]):
        indices = sorted(
            range(len(candidates)),
            key=lambda i: (-round(float(matrix[i, column]), 6), positions[candidates[i]]),
        )
        for rank, i in enumerate(indices, 1):
            ranks[i, column] = rank
    ranked = sorted(
        range(len(candidates)),
        key=lambda i: (int(ranks[i].max()), int(ranks[i].sum()), positions[candidates[i]]),
    )
    selected = set(candidates)
    return [candidates[i] for i in ranked] + [rid for rid in ordinary if rid not in selected]


def validate_plan(query, plan):
    if not isinstance(plan["ambiguous"], bool) or len(plan["essential"]) > 4:
        raise ValueError("Invalid plan bounds")
    for span in [plan["identity"], *plan["essential"], *plan["negotiable"]]:
        if not isinstance(span, str) or (span and span not in query):
            raise ValueError("Plan must retain exact query spans")


def abstains(plan, status):
    return bool(status or not plan["identity"] or plan["ambiguous"])
