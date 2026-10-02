"""Small customer-only account boundary; catalog and meal calculation stay public."""

from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.database import get_session
from app.models.accounts import Customer
from app.schemas.auth import (
    CustomerResponse,
    LoginRequest,
    NameUpdate,
    RefreshRequest,
    RegisterRequest,
    SessionResponse,
)
from app.schemas.preferences import CustomerPreferences
from app.services import auth, preferences

router = APIRouter(prefix="/auth", tags=["customer authentication"])
DBSession = Annotated[Session, Depends(get_session)]
bearer = HTTPBearer(auto_error=False)


def get_customer(
    session: DBSession,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> Customer:
    if credentials is None or len(credentials.credentials) > 128:
        raise auth.unauthorized()
    return auth.current_customer(session, credentials.credentials)


SignedInCustomer = Annotated[Customer, Depends(get_customer)]


@router.post("/register", response_model=SessionResponse, status_code=201)
def register(data: RegisterRequest, session: DBSession, request: Request) -> SessionResponse:
    return auth.register(session, data, request.app.state.settings)


@router.post("/login", response_model=SessionResponse)
def login(data: LoginRequest, session: DBSession, request: Request) -> SessionResponse:
    return auth.login(
        session, str(data.email), data.password.get_secret_value(), request.app.state.settings
    )


@router.post("/refresh", response_model=SessionResponse)
def refresh(data: RefreshRequest, session: DBSession, request: Request) -> SessionResponse:
    return auth.refresh(session, data.refresh_token.get_secret_value(), request.app.state.settings)


@router.post("/logout", status_code=204)
def logout(data: RefreshRequest, session: DBSession) -> Response:
    auth.logout(session, data.refresh_token.get_secret_value())
    return Response(status_code=204)


@router.get("/me", response_model=CustomerResponse)
def me(customer: SignedInCustomer) -> Customer:
    return customer


@router.patch("/me", response_model=CustomerResponse)
def update_me(data: NameUpdate, customer: SignedInCustomer, session: DBSession) -> Customer:
    customer.name = data.name
    session.commit()
    session.refresh(customer)
    return customer


@router.get("/preferences", response_model=CustomerPreferences)
def get_preferences(customer: SignedInCustomer, session: DBSession) -> CustomerPreferences:
    return preferences.load(session, customer.id)


@router.put("/preferences", response_model=CustomerPreferences)
def put_preferences(
    data: CustomerPreferences, customer: SignedInCustomer, session: DBSession
) -> CustomerPreferences:
    return preferences.save(session, customer.id, data)
