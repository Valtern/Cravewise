from app.data.price_model_audit import audit


def test_pinned_catalog_improves_evidence_without_inventing_quantities():
    first = audit()
    assert first == audit()
    assert first["canonical_count"] == 263
    assert first["active_recipes"] == 212
    assert first["canonical_before"]["synthetic"] == 208
    assert first["canonical_after"]["synthetic"] == 147
    assert first["required_before"]["unpriced"] == 43
    assert first["required_after"]["unpriced"] == 42
    assert first["required_source_only"] == 922
    assert (
        first["canonical_before"]["direct_official"] == first["canonical_after"]["direct_official"]
    )
    assert first["complete_empty_pantry"] == {"before": 4, "after": 8}
    assert first["zero_legacy_recipes"] == {"before": 0, "after": 35}
    profile = first["common_pantry_profile"]
    assert profile["before"]["priceable"] == 19
    assert profile["after"]["priceable"] == 23
    assert profile["after"]["budget_feasible"] == {"20": 11, "50": 14, "100": 18, "200": 21}
