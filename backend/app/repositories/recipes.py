"""Recipe catalog queries. Future candidate retrieval can grow here."""

from sqlalchemy import JSON, and_, case, cast, column, func, literal, or_, select, type_coerce
from sqlalchemy.orm import Session, joinedload, selectinload, with_loader_criteria

from app.core.recipe_quality import KINDS, POLICY
from app.models import (
    DailyPriceReference,
    ImportedRecipe,
    Ingredient,
    IngredientPrice,
    Recipe,
    RecipeIngredient,
)

SERVING_DATA_KEYS = (
    "quality_review",
    "curation",
    "quantity_estimates",
    "license",
    "page_title",
    "revision_url",
    "revision_id",
    "semantic_metadata",
    "phase1_safety",
)


def serving_import(session: Session):
    """Project operational JSON without replacing or loading the archival column."""
    if session.get_bind().dialect.name == "postgresql":
        # PostgreSQL JSON reparses the complete archived document for each ->.
        # Expand the requested fields together, retaining missing keys as null.
        # Match ->'key' on malformed/non-object metadata without raising.
        safe_data = case(
            (func.json_typeof(ImportedRecipe.data) == "object", ImportedRecipe.data),
            else_=cast(literal("{}"), JSON),
        )
        record = (
            func.json_to_record(safe_data)
            .table_valued(*(column(key, JSON) for key in SERVING_DATA_KEYS))
            .render_derived(with_types=True)
        )
        projection = (
            select(func.row_to_json(record.table_valued()))
            .select_from(record)
            .correlate(ImportedRecipe)
            .scalar_subquery()
        )
    else:
        fields = [part for key in SERVING_DATA_KEYS for part in (key, ImportedRecipe.data[key])]
        constructor = (
            func.json_object
            if session.get_bind().dialect.name == "sqlite"
            else func.json_build_object
        )
        projection = constructor(*fields)
    return (
        joinedload(Recipe.import_record)
        .defer(ImportedRecipe.data, raiseload=True)
        .with_expression(ImportedRecipe.serving_data, type_coerce(projection, JSON))
    )


def list_recipes(session: Session, *, limit: int) -> list[Recipe]:
    statement = (
        select(Recipe)
        .where(Recipe.is_active.is_(True))
        .options(serving_import(session))
        .order_by(Recipe.name, Recipe.id)
        .limit(limit)
    )
    return list(session.scalars(statement))


def catalog_distribution(session: Session) -> dict[str, int]:
    """Aggregate source-bound categories without loading methods or price history."""
    review = ImportedRecipe.data["quality_review"]
    category = case(
        (ImportedRecipe.id.is_(None), "main"),
        (
            and_(
                review["policy"].as_string() == POLICY,
                review["content_hash"].as_string() == ImportedRecipe.content_hash,
                review["category"].as_string().in_(KINDS),
            ),
            review["category"].as_string(),
        ),
        else_="unreviewed",
    )
    return dict(
        session.execute(
            select(category, func.count(Recipe.id))
            .outerjoin(Recipe.import_record)
            .where(Recipe.is_active.is_(True))
            .group_by(category)
        ).all()
    )


def list_recipe_candidates(
    session: Session, *, scope: str = "all", serving: bool = False
) -> list[Recipe]:
    """Load the small catalog and its evaluation inputs without per-recipe queries."""
    statement = (
        select(Recipe)
        .where(Recipe.is_active.is_(True))
        .options(
            serving_import(session) if serving else joinedload(Recipe.import_record),
            selectinload(Recipe.tags),
            selectinload(Recipe.ingredients)
            .joinedload(RecipeIngredient.ingredient)
            .selectinload(Ingredient.prices)
            .joinedload(IngredientPrice.observation),
            selectinload(Recipe.ingredients)
            .joinedload(RecipeIngredient.ingredient)
            .selectinload(Ingredient.prices)
            .joinedload(IngredientPrice.daily_reference),
            # Archive derivations without loading the growing history for customers.
            with_loader_criteria(
                IngredientPrice,
                ~IngredientPrice.daily_reference.has()
                | IngredientPrice.daily_reference.has(DailyPriceReference.is_current.is_(True)),
            ),
        )
        .order_by(Recipe.name, Recipe.id)
    )
    if scope != "all":
        review = ImportedRecipe.data["quality_review"]
        categories = ["main", "breakfast"] if scope == "meals" else [scope]
        valid = and_(
            review["policy"].as_string() == POLICY,
            review["content_hash"].as_string() == ImportedRecipe.content_hash,
            review["category"].as_string().in_(categories),
        )
        if scope in {"meals", "main"}:
            valid = or_(ImportedRecipe.id.is_(None), valid)
        statement = statement.outerjoin(Recipe.import_record).where(valid)
    return list(session.scalars(statement))
