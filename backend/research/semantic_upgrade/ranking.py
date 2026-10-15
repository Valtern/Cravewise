"""Deterministic offline ranking comparisons; no recipe eligibility decisions.

RRF reference: Cormack, Clarke and Buettcher, SIGIR 2009,
https://research.google/pubs/reciprocal-rank-fusion-outperforms-condorcet-and-individual-rank-learning-methods/
"""

import math
import re
from collections import Counter

from research.semantic_upgrade.legacy import STOP


def terms(text: str) -> list[str]:
    words = [word for word in re.findall(r"[^\W_]+", text.casefold()) if word not in STOP]
    # Native titles are source-supported aliases; bigrams avoid treating an entire
    # unsegmented CJK query as one lexical token. Dense models remain independent.
    for block in re.findall(r"[\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]+", text):
        words.extend(block[index : index + 2] for index in range(len(block) - 1))
    return words


def bm25(query: str, documents: dict[int, str]) -> dict[int, float]:
    """BM25 with fixed k1=1.2,b=.75; no query-specific synonym/attribute labels."""
    counts = {key: Counter(terms(document)) for key, document in documents.items()}
    lengths = {key: sum(count.values()) for key, count in counts.items()}
    average = sum(lengths.values()) / max(1, len(lengths))
    wanted = set(terms(query))
    frequencies = {word: sum(word in row for row in counts.values()) for word in wanted}
    result = {}
    for key, row in counts.items():
        score = 0.0
        for word in wanted:
            frequency = row[word]
            if frequency:
                idf = math.log(
                    1 + (len(counts) - frequencies[word] + 0.5) / (frequencies[word] + 0.5)
                )
                denominator = frequency + 1.2 * (0.25 + 0.75 * lengths[key] / max(1, average))
                score += idf * frequency * 2.2 / denominator
        result[key] = score
    return result


def ordered(ids: list[int], scores: dict[int, float]) -> list[int]:
    """Retain incoming Phase 1 order for six-decimal score ties."""
    if set(ids) != set(scores) or any(not math.isfinite(value) for value in scores.values()):
        raise ValueError("Incomplete or invalid ranking scores")
    return sorted(ids, key=lambda key: -round(float(scores[key]), 6))


def fuse(ids: list[int], *rankings: list[int], k: int = 60) -> list[int]:
    """Complete stable RRF. A channel may omit zero-evidence lexical candidates."""
    if k <= 0 or len(ids) != len(set(ids)):
        raise ValueError("Invalid fusion inputs")
    score = dict.fromkeys(ids, 0.0)
    for ranking in rankings:
        if len(ranking) != len(set(ranking)) or not set(ranking) <= set(ids):
            raise ValueError("Fusion channel has duplicate or ineligible IDs")
        for position, key in enumerate(ranking, 1):
            score[key] += 1 / (k + position)
    return ordered(ids, score)


def reranked(ids: list[int], initial: list[int], head: list[int]) -> list[int]:
    """A reranker changes its bounded head, preserving the complete candidate tail."""
    if set(initial) != set(ids) or len(initial) != len(ids):
        raise ValueError("Initial ranking differs from eligible set")
    if len(head) != len(set(head)) or set(head) != set(initial[: len(head)]):
        raise ValueError("Reranker changed candidate membership")
    return head + initial[len(head) :]
