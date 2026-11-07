"""Algorithm controls independent of model weights or empirical recipe labels."""

import numpy as np
import pytest

from research.token_late.encoder import chunks, late_scores, query_inputs


def test_query_markers_expansion_and_complete_long_query():
    ids, attention = query_inputs([200, 201])
    assert ids[:5] == [101, 1, 200, 201, 102]
    assert ids[5:] == [103] * 27
    assert attention == [1] * 5 + [0] * 27
    ids, attention = query_inputs([200] * 70)
    assert len(ids) == 80 and sum(attention) == 73 and ids.count(200) == 70
    with pytest.raises(ValueError):
        query_inputs([200] * 126)


def test_document_chunks_cover_suffix_and_keep_context_overlap():
    tokens = list(range(1000, 1650))
    windows = list(chunks(tokens))
    assert all(w[:2] == [101, 2] and w[-1] == 102 and len(w) <= 300 for w in windows)
    assert windows[0][-41:-1] == windows[1][2:42]
    assert set(tokens) == {x for w in windows for x in w[2:-1]}
    assert windows[-1][-2] == tokens[-1]


def test_maxsim_masks_recipe_boundaries_and_uses_all_query_tokens():
    query = np.eye(2, dtype=np.float32)
    vectors = np.array([[1, 0], [0, 1], [0.6, 0.8], [-1, 0]], dtype=np.float16)
    scores = late_scores(query, vectors, [0, 2, 3, 4], [2, 0, 1])
    assert scores.tolist() == pytest.approx([-1, 2, 1.4], abs=0.001)
