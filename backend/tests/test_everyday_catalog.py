from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.core.database import Base
from app.core.recipe_quality import recipe_quality
from app.data.promote_discovery_catalog import load_bundle, promote_discovery_catalog
from app.models import ImportedRecipe, IngredientPrice, Recipe
from research.everyday_catalog.build_catalog import build


def test_built_bundle_activates_through_reviewed_ingestion_without_prices():
    bundle = load_bundle("everyday")
    assert (bundle, build()[1]) == build()
    assert len(bundle["recipes"]) == 20
    assert len({r["data"]["external_id"] for r in bundle["recipes"]}) == 20
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    try:
        with Session(engine) as session, session.begin():
            assert promote_discovery_catalog(session, bundle=bundle)["recipes_added"] == 20
            assert not session.scalar(select(Recipe.id))
            assert (
                promote_discovery_catalog(session, bundle=bundle, dry_run=False)["recipes_added"]
                == 20
            )
            session.flush()
            recipes = list(session.scalars(select(Recipe)))
            assert len(recipes) == 20
            assert all(recipe_quality(r) for r in recipes)
            assert all("AI-assisted" in r.instructions for r in recipes)
            assert session.scalar(select(IngredientPrice.id)) is None
            assert all(
                row.data["original_source"] for row in session.scalars(select(ImportedRecipe))
            )
            assert (
                promote_discovery_catalog(session, bundle=bundle, dry_run=False)["recipes_added"]
                == 0
            )
    finally:
        engine.dispose()
