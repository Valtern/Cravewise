"""SQLAlchemy model registry."""

from app.models.accounts import Customer, CustomerPreference, CustomerSession
from app.models.auth_security import (
    AuthAbuse,
    DeviceCredential,
    EmailChallenge,
    EmailGate,
    SessionLifetime,
    SpentRefresh,
    VerifiedEmail,
)
from app.models.catalog import Ingredient, IngredientPrice, Recipe, RecipeIngredient, RecipeTag
from app.models.imports import DailyPriceReference, ImportedRecipe, PriceObservation, PriceSourceRow

__all__ = [
    "AuthAbuse",
    "DeviceCredential",
    "EmailChallenge",
    "EmailGate",
    "SessionLifetime",
    "SpentRefresh",
    "VerifiedEmail",
    "Customer",
    "CustomerPreference",
    "CustomerSession",
    "DailyPriceReference",
    "Ingredient",
    "IngredientPrice",
    "ImportedRecipe",
    "PriceObservation",
    "PriceSourceRow",
    "Recipe",
    "RecipeIngredient",
    "RecipeTag",
]
