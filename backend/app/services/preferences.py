"""Small account-owned record; recommendations remain stateless."""

from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.accounts import Customer, CustomerPreference
from app.models.catalog import Ingredient
from app.schemas.preferences import CustomerPreferences


def canonical_pantry(session: Session) -> set[str]:
    return set(session.scalars(select(Ingredient.name)))


def load(session: Session, customer_id: int) -> CustomerPreferences:
    row = session.get(CustomerPreference, customer_id)
    if row is None:
        return CustomerPreferences()
    try:
        data = CustomerPreferences(
            pantry=row.pantry, budget=row.budget, restrictions=row.restrictions
        )
    except ValidationError:
        # Corrupt storage must never enter recommendation inputs or leak internals.
        return CustomerPreferences()
    data.pantry = sorted(set(data.pantry) & canonical_pantry(session))
    return data


def save(session: Session, customer_id: int, data: CustomerPreferences) -> CustomerPreferences:
    if set(data.pantry) - canonical_pantry(session):
        raise HTTPException(status_code=422, detail="Pantry must use canonical catalog ingredients")
    # Lock the account before its first preference row exists, too.
    session.scalar(select(Customer.id).where(Customer.id == customer_id).with_for_update())
    row = session.get(CustomerPreference, customer_id)
    if row is None:
        row = CustomerPreference(customer_id=customer_id)
        session.add(row)
    row.pantry, row.budget, row.restrictions = data.pantry, data.budget, data.restrictions
    session.commit()
    return data
