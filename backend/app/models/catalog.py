"""Phase 1 recipe catalog and estimated ingredient prices."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    func,
    true,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class Recipe(Base):
    __tablename__ = "recipes"
    __table_args__ = (
        CheckConstraint("prep_minutes >= 0", name="ck_recipes_prep_minutes_nonnegative"),
        CheckConstraint("servings > 0", name="ck_recipes_servings_positive"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    prep_minutes: Mapped[int | None] = mapped_column(Integer)
    servings: Mapped[int | None] = mapped_column(Integer)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=true()
    )
    instructions: Mapped[str] = mapped_column(Text, nullable=False)
    cuisine: Mapped[str | None] = mapped_column(String(80))
    source: Mapped[str | None] = mapped_column(String(300))

    ingredients: Mapped[list[RecipeIngredient]] = relationship(
        back_populates="recipe", cascade="all, delete-orphan"
    )
    tags: Mapped[list[RecipeTag]] = relationship(
        back_populates="recipe", cascade="all, delete-orphan"
    )
    import_record: Mapped[ImportedRecipe | None] = relationship(
        back_populates="recipe", uselist=False
    )


class Ingredient(Base):
    __tablename__ = "ingredients"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    normalized_name: Mapped[str] = mapped_column(
        String(120), unique=True, index=True, nullable=False
    )

    recipes: Mapped[list[RecipeIngredient]] = relationship(back_populates="ingredient")
    prices: Mapped[list[IngredientPrice]] = relationship(back_populates="ingredient")


class RecipeIngredient(Base):
    __tablename__ = "recipe_ingredients"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="ck_recipe_ingredients_quantity_positive"),
    )

    recipe_id: Mapped[int] = mapped_column(
        ForeignKey("recipes.id", ondelete="CASCADE"), primary_key=True
    )
    ingredient_id: Mapped[int] = mapped_column(
        ForeignKey("ingredients.id", ondelete="RESTRICT"), primary_key=True
    )
    quantity: Mapped[Decimal | None] = mapped_column(Numeric(12, 3))
    source_measure: Mapped[str | None] = mapped_column(Text)
    unit: Mapped[str] = mapped_column(String(32), nullable=False)
    is_optional: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    recipe: Mapped[Recipe] = relationship(back_populates="ingredients")
    ingredient: Mapped[Ingredient] = relationship(back_populates="recipes")


class IngredientPrice(Base):
    __tablename__ = "ingredient_prices"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="ck_ingredient_prices_quantity_positive"),
        CheckConstraint("estimated_price >= 0", name="ck_ingredient_prices_price_nonnegative"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    ingredient_id: Mapped[int] = mapped_column(
        ForeignKey("ingredients.id", ondelete="CASCADE"), nullable=False, index=True
    )
    quantity: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False)
    unit: Mapped[str] = mapped_column(String(32), nullable=False)
    estimated_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    source: Mapped[str | None] = mapped_column(String(200))
    observed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    ingredient: Mapped[Ingredient] = relationship(back_populates="prices")
    observation: Mapped[PriceObservation | None] = relationship(
        back_populates="price_record", uselist=False
    )
    daily_reference: Mapped[DailyPriceReference | None] = relationship(
        back_populates="price_record", uselist=False
    )


class RecipeTag(Base):
    __tablename__ = "recipe_tags"

    recipe_id: Mapped[int] = mapped_column(
        ForeignKey("recipes.id", ondelete="CASCADE"), primary_key=True
    )
    name: Mapped[str] = mapped_column(String(64), primary_key=True)

    recipe: Mapped[Recipe] = relationship(back_populates="tags")


if TYPE_CHECKING:
    from app.models.imports import DailyPriceReference, ImportedRecipe, PriceObservation
