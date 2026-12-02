from copy import deepcopy

import pytest

from research.everyday_sources import declared_diets


def test_overlay_rejects_changed_source_and_selected_ingredient():
    bundle, evidence = declared_diets.test_inputs()
    result, changes = declared_diets.apply_overlay(bundle, evidence)
    assert changes and bundle != result
    assert bundle == declared_diets.test_inputs()[0]
    changed = deepcopy(bundle)
    record = next(
        r for r in changed["recipes"] if r["data"]["external_id"] == changes[0]["external_id"]
    )
    record["data"]["ingredients"][0]["canonical"] = "chicken stock"
    with pytest.raises(ValueError):
        declared_diets.apply_overlay(changed, evidence)
    changed = deepcopy(evidence)
    record = next(r for r in changed["sources"] if r["external_id"] == changes[0]["external_id"])
    record["original_sha256"] = "0" * 64
    with pytest.raises(ValueError):
        declared_diets.apply_overlay(bundle, changed)
