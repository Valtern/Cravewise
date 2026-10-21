from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.core.settings import Settings
from app.schemas.constraints import MealSearchConstraints


def test_neon_uri_selects_psycopg_without_changing_its_parameters() -> None:
    url = "postgresql://user:password@host.neon.tech/db?sslmode=require"
    settings = Settings(_env_file=None, database_url=url)
    assert settings.sqlalchemy_database_url == url.replace(
        "postgresql://", "postgresql+psycopg://", 1
    )


def test_constraint_contract_normalizes_names_and_currency() -> None:
    request = MealSearchConstraints(
        budget=Decimal("100"),
        currency="twd",
        available_ingredients=[" Rice ", "rice", "Egg"],
        excluded_ingredients=["  Pork  "],
    )
    assert request.currency == "TWD"
    assert request.available_ingredients == ["rice", "egg"]
    assert request.excluded_ingredients == ["pork"]


def test_blank_ingredients_and_wildcard_cors_are_rejected() -> None:
    with pytest.raises(ValidationError):
        MealSearchConstraints(budget=10, available_ingredients=["  "])
    with pytest.raises(ValidationError):
        Settings(_env_file=None, cors_origins="*")
