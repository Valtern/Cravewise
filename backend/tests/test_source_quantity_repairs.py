from decimal import Decimal

from app.data.promote_source_quantities import source_quantity


def test_exact_source_measure_same_dimension():
    assert source_quantity("250 g butter", "g") == Decimal("250")
    assert source_quantity("1.5 kg potatoes", "g") == Decimal("1500")
    assert source_quantity("500 ml water", "ml") == Decimal("500")


def test_source_quantity_rejects_ambiguity_or_cross_dimension():
    for measure, unit in [
        ("1-2 kg potatoes", "g"),
        ("2 cups flour", "g"),
        ("100 g or 200 g flour", "g"),
        ("50 g milk", "ml"),
        ("100 g flour; 50 g flour", "g"),
        ("100 g flour (or 90 g)", "g"),
        ("15ml 醋 * 份数", "ml"),
    ]:
        assert source_quantity(measure, unit) is None


def test_repair_is_source_bound_and_repeatable_without_changing_original():
    from copy import deepcopy
    from datetime import UTC, datetime

    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session

    from app.core.database import Base
    from app.data.ingestion.parsers import digest
    from app.data.promote_source_quantities import promote_source_quantities
    from app.models import ImportedRecipe, Ingredient, Recipe, RecipeIngredient

    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    try:
        with Session(engine) as db, db.begin():
            source = {
                "ingredients": [
                    {
                        "canonical": "butter",
                        "source_measure": "250 g butter",
                        "quantity": None,
                        "unit": "g",
                    }
                ],
                "name": "cake",
            }
            source["content_hash"] = digest(source)
            original = deepcopy(source)
            recipe = Recipe(name="cake", instructions="Bake.")
            recipe.import_record = ImportedRecipe(
                source="manual",
                external_id="fixture",
                source_url="https://example.org",
                fetched_at=datetime.now(UTC),
                content_hash=source["content_hash"],
                data=source,
            )
            recipe.ingredients = [
                RecipeIngredient(
                    ingredient=Ingredient(name="butter", normalized_name="butter"),
                    quantity=None,
                    unit="g",
                    source_measure="250 g butter",
                )
            ]
            db.add(recipe)
            db.flush()
            assert promote_source_quantities(db)["quantities_repaired"] == 1
            assert recipe.ingredients[0].quantity is None
            assert promote_source_quantities(db, dry_run=False)["quantities_repaired"] == 1
            db.flush()
            assert recipe.ingredients[0].quantity == Decimal("250")
            assert all(recipe.import_record.data[k] == v for k, v in original.items())
            assert promote_source_quantities(db, dry_run=False)["quantities_repaired"] == 0
            recipe.ingredients[0].quantity = None
            recipe.import_record.data = {**recipe.import_record.data, "name": "tampered"}
            db.flush()
            assert promote_source_quantities(db)["quantities_repaired"] == 0
    finally:
        engine.dispose()
