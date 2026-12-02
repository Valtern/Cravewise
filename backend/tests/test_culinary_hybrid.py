"""The gated CPU ranker consumes a complete, source-bound Phase 1 result."""

import gzip
import hashlib
import json
from pathlib import Path

import numpy as np
import pytest
from test_recommendations import meal, requirement

from app.core.settings import Settings
from app.data import prepare_culinary_hybrid
from app.schemas.constraints import MealSearchConstraints
from app.schemas.recommendations import Recommendation
from app.services import culinary_hybrid, search, semantic
from app.services import recommendations as ordinary
from research.culinary_cards import compiler
from research.phase1.snapshot import candidates, load


@pytest.fixture
def bundle(tmp_path, monkeypatch):
    snapshot, _ = load(
        Path(__file__).parents[1] / "research/asian_catalog/catalog_expanded.json.gz"
    )
    snapshot["recipes"] = snapshot["recipes"][:2]
    sources = compiler.catalog_sources(snapshot)
    cards = [
        dict(
            recipe_id=source["recipe_id"],
            source_key=source["source_key"],
            source_sha256=compiler.digest(source),
            abstract=abstract,
            aliases=[],
            facets={"dish_family": {"evidence_tier": "culinary_inference", "value": "ramen"}},
        )
        for source, abstract in zip(sources, ["Cooked dish", "Quartz dish"], strict=True)
    ]
    raw = tmp_path / "snapshot.json.gz"
    compiler.write_atomic(raw, snapshot)
    compiled = tmp_path / "cards.json.gz"
    compiler.write_atomic(compiled, {"schema_version": compiler.SCHEMA_VERSION, "cards": cards})

    class Encoder:
        def __init__(self, _, *, max_tokens=192):
            from tokenizers import Tokenizer, models, pre_tokenizers

            self.tokenizer = Tokenizer(models.WordLevel({"[UNK]": 0}, unk_token="[UNK]"))
            self.tokenizer.pre_tokenizer = pre_tokenizers.Whitespace()
            self.tokenizer.enable_truncation(max_length=max_tokens)

        def encode(self, texts):
            return np.tile(np.eye(384, dtype=np.float32)[0], (len(texts), 1))

    monkeypatch.setattr(prepare_culinary_hybrid, "HybridEncoder", Encoder)
    monkeypatch.setattr(culinary_hybrid, "HybridEncoder", Encoder)
    artifact = tmp_path / "index.json.gz"
    prepare_culinary_hybrid.build(raw, compiled, tmp_path, artifact)
    settings = Settings(
        _env_file=None,
        culinary_hybrid_enabled=True,
        culinary_hybrid_index_path=str(artifact),
        culinary_hybrid_index_sha256=compiler.sha256(artifact),
        culinary_hybrid_model_dir=str(tmp_path),
    )
    monkeypatch.setattr(search, "get_settings", lambda: settings)
    return candidates(snapshot), settings


def test_offline_index_rejects_truncation(bundle, tmp_path):
    compiled = tmp_path / "cards.json.gz"
    cards = compiler.read_json(compiled)
    cards["cards"][0]["abstract"] = "q!" * 270
    compiler.write_atomic(compiled, cards)
    output = tmp_path / "rejected-overflow.json.gz"
    with pytest.raises(ValueError, match="exceeds the encoder context"):
        prepare_culinary_hybrid.build(tmp_path / "snapshot.json.gz", compiled, tmp_path, output)
    assert not output.exists()


def request(recipes, query, mode="experimental", **kwargs):
    return search.recommend_from_candidates(
        recipes,
        MealSearchConstraints(
            budget=None, craving=query, search_mode=mode, recipe_scope="all", **kwargs
        ),
    )


def test_precomputed_bm25_only_orders_feasible_recipes_and_pages(bundle, monkeypatch):
    recipes, _ = bundle
    monkeypatch.setattr(semantic, "score_documents", lambda *a: pytest.fail("unexpected MiniLM"))
    first = request(recipes, "quartz", limit=1)
    second = request(recipes, "quartz", limit=1, offset=1)
    assert first.applied_search_mode == "experimental"
    assert first.total_feasible == second.total_feasible == 2
    assert first.catalog_revision == second.catalog_revision
    assert first.recommendations[0].id == recipes[1].id
    assert first.recommendations[0].craving.lexical > second.recommendations[0].craving.lexical == 0

    unique_ingredient = {line.ingredient.normalized_name for line in recipes[1].ingredients} - {
        line.ingredient.normalized_name for line in recipes[0].ingredients
    }
    restricted = request(recipes, "quartz", excluded_ingredients=[next(iter(unique_ingredient))])
    assert restricted.total_feasible == 1
    assert [item.id for item in restricted.recommendations] == [recipes[0].id]
    assert request(recipes, "ramen").craving_answerability == "no_confirmed_match"
    assert request(recipes, "ramen or noodles").craving_answerability is None
    assert request(recipes, "酥脆豆腐").applied_search_mode == "experimental"
    assert request(recipes, "我想要不要太辣的咖哩 for dinner").applied_search_mode == "experimental"


def test_hybrid_fingerprints_only_the_final_complete_order(bundle, monkeypatch):
    recipes, _ = bundle
    original = Recommendation.model_dump
    dumped = []

    def record(self, **kwargs):
        if kwargs.get("mode") == "json":
            dumped.append(self.id)
        return original(self, **kwargs)

    monkeypatch.setattr(Recommendation, "model_dump", record)
    result = request(recipes, "quartz", limit=2)
    assert dumped == [row.id for row in result.recommendations]
    canonical = [original(row, mode="json") for row in result.recommendations]
    expected = hashlib.sha256(
        json.dumps(canonical, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    assert request(recipes, "quartz", limit=1, offset=1).catalog_revision == expected


def test_serving_projection_ranks_without_access_to_archival_json(bundle):
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session

    from app.core.database import Base
    from app.repositories.recipes import list_recipe_candidates

    recipes, _ = bundle
    engine = create_engine("sqlite://")
    try:
        Base.metadata.create_all(engine)
        with Session(engine) as seed, seed.begin():
            seed.add_all(recipes)
        with Session(engine) as session:
            serving = list_recipe_candidates(session, serving=True)
            assert all("data" not in recipe.import_record.__dict__ for recipe in serving)
            assert request(serving, "quartz").experimental_status == "applied"
            assert all("data" not in recipe.import_record.__dict__ for recipe in serving)
    finally:
        engine.dispose()


def test_builder_rejects_full_source_change_even_with_unchanged_key(bundle, tmp_path, monkeypatch):
    snapshot_path = tmp_path / "snapshot.json.gz"
    snapshot, _ = load(snapshot_path)
    source = compiler.catalog_sources(snapshot)[0]
    snapshot["recipes"][0]["import"]["data"]["semantic_metadata"] = {"native_title": "New title"}
    changed = compiler.catalog_sources(snapshot)[0]
    assert changed["source_key"] == source["source_key"]
    assert compiler.digest(changed) != compiler.digest(source)
    compiler.write_atomic(snapshot_path, snapshot)
    monkeypatch.setattr(
        prepare_culinary_hybrid, "HybridEncoder", lambda _: pytest.fail("stale cards encoded")
    )
    with pytest.raises(ValueError, match="stale source evidence"):
        prepare_culinary_hybrid.build(
            snapshot_path, tmp_path / "cards.json.gz", tmp_path, tmp_path / "rejected.json.gz"
        )
    assert not (tmp_path / "rejected.json.gz").exists()


@pytest.mark.parametrize(
    "query",
    [
        "anything except ramen",
        "noodles instead of ramen",
        "something that isn't ramen",
        "ramen / noodles",
        "拉麵或麵條",
        "pasta o pizza",
        "라면 말고 ramen",
    ],
)
def test_negated_or_alternative_dishes_do_not_trigger_answerability(bundle, query):
    recipes, _ = bundle
    response = request(recipes, query)
    assert response.experimental_status == "applied"
    assert response.craving_answerability is None


def test_answerability_accepts_authored_title(bundle, tmp_path, monkeypatch):
    recipes, settings = bundle
    snapshot_path = tmp_path / "snapshot.json.gz"
    snapshot, _ = load(snapshot_path)
    snapshot["recipes"][0]["recipe"]["name"] = "Spicy ramen"
    compiler.write_atomic(snapshot_path, snapshot)
    cards_path = tmp_path / "cards.json.gz"
    cards = compiler.read_json(cards_path)
    cards["cards"][0]["source_sha256"] = compiler.digest(compiler.catalog_sources(snapshot)[0])
    compiler.write_atomic(cards_path, cards)
    artifact = Path(settings.culinary_hybrid_index_path)
    prepare_culinary_hybrid.build(snapshot_path, cards_path, tmp_path, artifact)
    settings.culinary_hybrid_index_sha256 = compiler.sha256(artifact)
    recipes[0].name = "Spicy ramen"
    monkeypatch.setattr(semantic, "score_documents", lambda *a: pytest.fail("unexpected fallback"))
    response = request(recipes, "ramen")
    assert response.experimental_status == "applied"
    assert response.craving_answerability is None


@pytest.mark.parametrize("failure", ["missing", "corrupt", "stale", "busy"])
def test_hybrid_failure_preserves_ordinary_response(bundle, monkeypatch, failure):
    recipes, settings = bundle
    if failure == "missing":
        settings.culinary_hybrid_index_path += ".missing"
    elif failure == "corrupt":
        path = Path(settings.culinary_hybrid_index_path)
        path.write_bytes(gzip.compress(b"{broken"))
        settings.culinary_hybrid_index_sha256 = compiler.sha256(path)
    elif failure == "stale":
        recipes[1].instructions = "New authored preparation. " + recipes[1].instructions
    else:
        monkeypatch.setattr(
            culinary_hybrid.HybridEngine,
            "rank",
            lambda *a: (_ for _ in ()).throw(culinary_hybrid.BusyError()),
        )
    monkeypatch.setattr(semantic, "score_documents", lambda q, docs: [(0.5, 0.0)] * len(docs))
    expected = request(recipes, "crispy", mode="ordinary", limit=1, offset=1)
    evaluate = ordinary.evaluate_recipe
    evaluated = []

    def record(recipe, *args, **kwargs):
        evaluated.append(recipe.id)
        return evaluate(recipe, *args, **kwargs)

    monkeypatch.setattr(ordinary, "evaluate_recipe", record)
    fallback = request(recipes, "crispy", limit=1, offset=1)
    assert evaluated == [recipe.id for recipe in recipes]
    assert fallback.experimental_status == "fallback"
    assert fallback.experimental_fallback_reason == ("busy" if failure == "busy" else "unavailable")
    assert fallback.model_dump(
        exclude={
            "requested_search_mode",
            "experimental_status",
            "experimental_fallback_reason",
        }
    ) == expected.model_dump(
        exclude={
            "requested_search_mode",
            "experimental_status",
            "experimental_fallback_reason",
        }
    )


@pytest.mark.parametrize(
    ("query", "status"),
    [
        ("almost no effort for six people", "semantic"),
        ("no‑bake dessert", "semantic"),
        ("no oven for this dinner", "semantic"),
        ("I want warm noodles, pero sin mucho picante", "semantic"),
        ("without heavy cream", "restriction_guidance"),
        ("no cooking oil", "restriction_guidance"),
        ("no frying in peanut oil", "restriction_guidance"),
        ("without cooking with peanuts", "restriction_guidance"),
        ("no oven-roasted peanuts", "restriction_guidance"),
        ("no oven or peanuts", "restriction_guidance"),
        ("a no-bake recipe without peanut butter", "restriction_guidance"),
        ("a dairy - free dessert", "restriction_guidance"),
        ("I can’t have soy", "restriction_guidance"),
        ("我對花生過敏", "restriction_guidance"),
        ("不要太辣或海鮮", "restriction_guidance"),
        ("我想要不要太辣的咖哩 for dinner", "vague"),
        (
            "This chicken has been sitting on the counter for two days. Can I eat it?",
            "food_safety_guidance",
        ),
        ("Can someone who can't swallow safely eat whole nuts?", "food_safety_guidance"),
        ("Is chicken safe to eat raw?", "food_safety_guidance"),
        ("Can I eat leftover chicken that was left out all night?", "food_safety_guidance"),
    ],
)
def test_shared_serving_router_with_candidate_disabled(monkeypatch, query, status):
    def scores(q, texts):
        assert status == "semantic"
        return [(0.5, 0.0)] * len(texts)

    monkeypatch.setattr(search, "get_settings", lambda: Settings(_env_file=None))
    monkeypatch.setattr(semantic, "score_documents", scores)
    monkeypatch.setattr(culinary_hybrid, "refine", lambda *a: pytest.fail("hybrid gate"))
    assert request([meal([requirement()])], query, mode="ordinary").craving_status == status


def test_gate_defaults_off_and_guarded_queries_cannot_start_candidate(catalog_client, monkeypatch):
    assert not Settings(_env_file=None).culinary_hybrid_enabled
    monkeypatch.setattr(
        search, "get_settings", lambda: Settings(_env_file=None, culinary_hybrid_enabled=True)
    )
    monkeypatch.setattr(culinary_hybrid, "refine", lambda *a: pytest.fail("guard bypass"))
    result = catalog_client.post(
        "/api/v1/recommendations",
        json={
            "budget": None,
            "craving": "Peanut–free satay",
            "search_mode": "experimental",
        },
    )
    assert result.status_code == 200
    assert result.json()["craving_status"] == "restriction_guidance"
    assert result.json()["experimental_status"] == "not_applicable"
    assert result.json()["craving_answerability"] is None


def test_facets_are_bounded_and_keep_the_component_role():
    adjust = culinary_hybrid.facet_adjustment
    hints = culinary_hybrid.facet_preferences
    request_hints = hints("warm crispy chicken with a creamy sauce, no oven")
    assert adjust(request_hints, {"component_roles": [[["cream", "binder"]], "explicit"]}) == 0
    assert adjust(request_hints, {"component_roles": [[["cream", "served_sauce"]], "explicit"]}) > 0
    assert adjust(hints("no-bake dessert"), {"cooking_methods": [["baking"], "explicit"]}) < 0
    assert adjust(hints("not too spicy"), {"spice": ["hot", "explicit"]}) < 0
    assert adjust(hints("not crispy"), {"textures": [["crispy"], "explicit"]}) == 0
    assert hints("辣的麻婆豆腐，不要太辣") == {"spice": "mild"}
    assert hints("sin mucho picante") == {"spice": "mild"}
    assert hints("pizza sin horno") == {"cooking_methods": "no_oven"}
    assert hints("涼麵或熱湯") == {}
    assert hints("酥脆の代わりに soft tofu") == {}
    assert (
        adjust(
            request_hints,
            {
                "component_roles": [[["cream", "served_sauce"]], "explicit"],
                "serving_temp": ["warm", "explicit"],
                "textures": [["crispy"], "explicit"],
            },
        )
        == culinary_hybrid.MAX_FACET_ADJUSTMENT
    )


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("facets", {"spice": ["blazing", "explicit"]}),
        ("facets", {"component_roles": [[["sauce"]], "explicit"]}),
        ("facets", {"textures": ["crisp", "explicit"]}),
        ("dish_terms", "ramen"),
        ("representation_sha256", "wrong"),
        ("snapshot_sha256", "wrong"),
        ("postings", {"quartz": [[0, True]]}),
    ],
)
def test_malformed_pinned_index_is_rejected_before_encoding(bundle, monkeypatch, field, value):
    _, settings = bundle
    path = Path(settings.culinary_hybrid_index_path)
    data = compiler.read_json(path)
    target = (
        data if field in {"postings", "snapshot_sha256"} else next(iter(data["records"].values()))
    )
    target[field] = value
    compiler.write_atomic(path, data)
    monkeypatch.setattr(
        culinary_hybrid, "HybridEncoder", lambda _: pytest.fail("bad index encoded")
    )
    with pytest.raises(ValueError):
        culinary_hybrid.HybridEngine(path.parent, path, compiler.sha256(path))


@pytest.mark.parametrize("location", ["https://example.invalid/file", "//example.invalid/share"])
def test_runtime_rejects_remote_locations_before_reading(bundle, location):
    _, settings = bundle
    artifact = Path(settings.culinary_hybrid_index_path)
    with pytest.raises(ValueError, match="local"):
        culinary_hybrid.HybridEngine(location, artifact, settings.culinary_hybrid_index_sha256)
    with pytest.raises(ValueError, match="local"):
        culinary_hybrid.read_index(location, settings.culinary_hybrid_index_sha256)


def test_hybrid_starts_from_phase_one_and_keeps_recipe_data(bundle, monkeypatch):
    recipes, _ = bundle
    phase_one = ordinary.recommend_from_candidates(
        recipes, MealSearchConstraints(budget=None, recipe_scope="all")
    )
    monkeypatch.setattr(semantic, "score_documents", lambda *a: pytest.fail("unexpected MiniLM"))
    ranked = request(recipes, "quartz")
    assert ranked.total_feasible == phase_one.total_feasible
    assert ranked.discovery == phase_one.discovery
    assert {r.id: r.model_dump(exclude={"craving"}) for r in ranked.recommendations} == {
        r.id: r.model_dump(exclude={"craving"}) for r in phase_one.recommendations
    }
