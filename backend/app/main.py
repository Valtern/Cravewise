"""FastAPI application factory."""

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError
from starlette.middleware.gzip import GZipMiddleware

from app.api.routes.auth import router as auth_router
from app.api.routes.health import router as health_router
from app.api.routes.ingredients import router as ingredients_router
from app.api.routes.recipes import router as recipes_router
from app.api.routes.recommendations import router as recommendations_router
from app.core.security import APISafeguards, FixedWindowLimiter
from app.core.settings import Settings, get_settings


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    app = FastAPI(
        title="CraveWise API",
        version="0.1.0",
        docs_url="/docs" if settings.api_docs_enabled else None,
        redoc_url=None,
        # The Android release safety gate verifies the public API contract here.
        openapi_url="/openapi.json",
    )
    app.state.settings = settings
    app.state.limiter = FixedWindowLimiter(settings.rate_limit_window_seconds)

    @app.get("/api/v1/client-policy")
    def client_policy():
        return JSONResponse(
            {
                "minimum_android_build": settings.minimum_android_build,
                "enforced": settings.minimum_android_enforced,
            },
            headers={"Cache-Control": "no-store"},
        )

    @app.exception_handler(SQLAlchemyError)
    async def database_error(_request: Request, _error: SQLAlchemyError):
        return JSONResponse({"detail": "Database unavailable"}, status_code=503)

    @app.exception_handler(RequestValidationError)
    async def validation_error(_request: Request, error: RequestValidationError):
        # Never echo submitted credentials/token material through validation errors.
        errors = [{key: item[key] for key in ("loc", "msg", "type")} for item in error.errors()]
        return JSONResponse({"detail": errors}, status_code=422)

    app.add_middleware(GZipMiddleware, minimum_size=1024, compresslevel=5)
    app.add_middleware(APISafeguards, settings=settings, limiter=app.state.limiter)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_methods=["GET", "POST", "PUT", "PATCH"],
        allow_headers=["*"],
        expose_headers=["Retry-After"],
    )
    app.include_router(health_router)
    app.include_router(auth_router, prefix="/api/v1")
    app.include_router(ingredients_router, prefix="/api/v1")
    app.include_router(recipes_router, prefix="/api/v1")
    app.include_router(recommendations_router, prefix="/api/v1")
    return app


app = create_app()
