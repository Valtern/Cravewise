"""Quarantined recipe sources and immutable official price observations."""

from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, query_expression, relationship

from app.core.database import Base


class ImportedRecipe(Base):
    __tablename__ = "imported_recipes"
    __table_args__ = (UniqueConstraint("source", "external_id", name="uq_recipe_source_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source: Mapped[str] = mapped_column(String(40), nullable=False)
    external_id: Mapped[str] = mapped_column(String(80), nullable=False)
    source_url: Mapped[str] = mapped_column(String(500), nullable=False)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    data: Mapped[dict] = mapped_column(JSON, nullable=False)
    serving_data: Mapped[dict | None] = query_expression()

    @property
    def operational_data(self) -> dict:
        """Read-only customer projection, with full evidence for offline tools."""
        # A tool may already have loaded/edited the full object in this Session.
        # Prefer that authoritative value over a previous read projection.
        if "data" in self.__dict__:
            return self.data
        return self.serving_data if self.serving_data is not None else self.data

    recipe_id: Mapped[int | None] = mapped_column(
        ForeignKey("recipes.id", ondelete="SET NULL"), unique=True
    )
    recipe: Mapped["Recipe | None"] = relationship(back_populates="import_record")


class PriceObservation(Base):
    __tablename__ = "price_observations"
    __table_args__ = (
        CheckConstraint("price > 0", name="ck_observation_price_positive"),
        CheckConstraint("quantity > 0 AND source_quantity > 0", name="ck_observation_quantity"),
        CheckConstraint("kind IN ('retail', 'wholesale')", name="ck_observation_kind"),
        CheckConstraint("currency = 'TWD' AND unit = 'g'", name="ck_observation_currency_unit"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    fingerprint: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    canonical: Mapped[str] = mapped_column(String(120), nullable=False)
    original_product: Mapped[str] = mapped_column(String(200), nullable=False)
    source_product_code: Mapped[str] = mapped_column(String(80), nullable=False)
    source_market_code: Mapped[str] = mapped_column(String(80), nullable=False)
    source: Mapped[str] = mapped_column(String(40), nullable=False)
    source_url: Mapped[str] = mapped_column(String(500), nullable=False)
    agency: Mapped[str] = mapped_column(String(200), nullable=False)
    dataset: Mapped[str] = mapped_column(String(40), nullable=False)
    location: Mapped[str] = mapped_column(String(200), nullable=False)
    kind: Mapped[str] = mapped_column(String(20), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    source_quantity: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False)
    source_unit: Mapped[str] = mapped_column(String(32), nullable=False)
    quantity: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False)
    unit: Mapped[str] = mapped_column(String(32), nullable=False)
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    price_id: Mapped[int | None] = mapped_column(
        ForeignKey("ingredient_prices.id", ondelete="SET NULL"), unique=True
    )
    price_record: Mapped["IngredientPrice | None"] = relationship(back_populates="observation")


class PriceSourceRow(Base):
    """Immutable original rows, including unavailable/unmapped/rejected products."""

    __tablename__ = "price_source_rows"
    __table_args__ = (UniqueConstraint("source", "content_hash", name="uq_price_source_row"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source: Mapped[str] = mapped_column(String(40), nullable=False)
    dataset: Mapped[str] = mapped_column(String(40), nullable=False)
    agency: Mapped[str] = mapped_column(String(200), nullable=False)
    source_url: Mapped[str] = mapped_column(String(500), nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    data: Mapped[dict] = mapped_column(JSON, nullable=False)


class DailyPriceReference(Base):
    """Versioned derivation; only the latest usable reference per source stays current."""

    __tablename__ = "daily_price_references"
    __table_args__ = (CheckConstraint("kind IN ('retail', 'wholesale')", name="ck_reference_kind"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    fingerprint: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    source: Mapped[str] = mapped_column(String(40), nullable=False)
    dataset: Mapped[str] = mapped_column(String(40), nullable=False)
    kind: Mapped[str] = mapped_column(String(20), nullable=False)
    is_current: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    price_id: Mapped[int] = mapped_column(
        ForeignKey("ingredient_prices.id", ondelete="RESTRICT"), unique=True, nullable=False
    )
    data: Mapped[dict] = mapped_column(JSON, nullable=False)
    price_record: Mapped["IngredientPrice"] = relationship(back_populates="daily_reference")


if TYPE_CHECKING:
    from app.models.catalog import IngredientPrice, Recipe
