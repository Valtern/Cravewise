"""Small customer-only account boundary; catalog and meal calculation stay public."""

from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.database import get_session
from app.core.security import client_address
from app.models.accounts import Customer
from app.models.auth_security import VerifiedEmail
from app.schemas.auth import (
    CustomerResponse,
    LoginRequest,
    NameUpdate,
    RefreshRequest,
    RegisterRequest,
    SessionResponse,
)
from app.schemas.auth_security import (
    ChallengeResponse,
    CodeFinish,
    DeviceEnrollment,
    DeviceLogin,
    DeviceRemoval,
    EmailStart,
    PasswordChange,
    RecoveryFinish,
    RegistrationStart,
)
from app.schemas.preferences import CustomerPreferences
from app.services import account_security, auth, device_credentials, preferences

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
def logout(data: RefreshRequest, session: DBSession, request: Request) -> Response:
    auth.logout(session, data.refresh_token.get_secret_value(), request.app.state.settings)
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


@router.get("/capabilities")
def capabilities(request: Request) -> dict:
    settings = request.app.state.settings
    available = bool(
        settings.auth_security_enabled
        and settings.email_delivery_enabled
        and len(settings.auth_code_secret.get_secret_value()) >= 32
        and settings.resend_api_key.get_secret_value()
    )
    return {
        "email_available": available,
        "registration_verification_required": settings.registration_verification_required,
        "password_minimum": 8,
        "fingerprint_login_available": settings.auth_security_enabled,
    }


def start_code(data, session, request, purpose, *, email=None):
    settings = request.app.state.settings
    return account_security.start(
        session,
        settings,
        purpose=purpose,
        email=email or str(data.email),
        request_id=str(data.request_id),
        ip=client_address(request.scope, railway=bool(settings.railway_environment_id)),
        name=getattr(data, "name", None),
        password=data.password.get_secret_value() if isinstance(data, RegistrationStart) else None,
    )


@router.post("/registration/start", response_model=ChallengeResponse, status_code=202)
def registration_start(data: RegistrationStart, session: DBSession, request: Request):
    return start_code(data, session, request, "registration")


@router.post("/registration/finish", response_model=SessionResponse, status_code=201)
def registration_finish(data: CodeFinish, session: DBSession, request: Request):
    return account_security.finish_registration(
        session,
        request.app.state.settings,
        str(data.challenge_id),
        data.code.get_secret_value(),
    )


@router.post("/recovery/start", response_model=ChallengeResponse, status_code=202)
def recovery_start(data: EmailStart, session: DBSession, request: Request):
    return start_code(data, session, request, "recovery")


@router.post("/recovery/finish", status_code=204)
def recovery_finish(data: RecoveryFinish, session: DBSession, request: Request):
    account_security.finish_recovery(
        session,
        request.app.state.settings,
        str(data.challenge_id),
        data.code.get_secret_value(),
        data.password.get_secret_value(),
    )
    return Response(status_code=204)


@router.post("/fingerprint/enroll")
def fingerprint_enroll(
    data: DeviceEnrollment, customer: SignedInCustomer, session: DBSession, request: Request
):
    access = request.headers["authorization"].split()[1]
    return device_credentials.enroll(
        session,
        customer,
        access,
        request.app.state.settings,
        str(data.credential_id) if data.credential_id else None,
    )


@router.post("/fingerprint/login", response_model=SessionResponse)
def fingerprint_login(data: DeviceLogin, session: DBSession, request: Request):
    return device_credentials.login(
        session, data.device_token.get_secret_value(), request.app.state.settings
    )


@router.post("/fingerprint/remove", status_code=204)
def fingerprint_remove(
    data: DeviceRemoval, customer: SignedInCustomer, session: DBSession, request: Request
):
    device_credentials.remove(
        session,
        customer,
        request.headers["authorization"].split()[1],
        str(data.credential_id),
        request.app.state.settings,
    )
    return Response(status_code=204)


@router.get("/email-status")
def email_status(customer: SignedInCustomer, session: DBSession, request: Request):
    if not request.app.state.settings.auth_security_enabled:
        return {"verified": False, "available": False}
    return {"verified": session.get(VerifiedEmail, customer.id) is not None, "available": True}


@router.post("/verification/start", response_model=ChallengeResponse, status_code=202)
def verification_start(
    data: EmailStart, customer: SignedInCustomer, session: DBSession, request: Request
):
    return start_code(data, session, request, "verification", email=customer.email)


@router.post("/verification/finish", status_code=204)
def verification_finish(
    data: CodeFinish, customer: SignedInCustomer, session: DBSession, request: Request
):
    account_security.finish_verification(
        session,
        request.app.state.settings,
        customer,
        str(data.challenge_id),
        data.code.get_secret_value(),
    )
    return Response(status_code=204)


@router.post("/password", status_code=204)
def password_change(
    data: PasswordChange, customer: SignedInCustomer, session: DBSession, request: Request
):
    auth.change_password(
        session,
        customer,
        data.current_password.get_secret_value(),
        data.password.get_secret_value(),
        request.app.state.settings,
    )
    return Response(status_code=204)
