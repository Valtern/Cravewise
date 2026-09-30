"""FastAPI application factory."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes.health import router as health_router
from app.api.routes.ingredients import router as ingredients_router
from app.api.routes.recipes import router as recipes_router
from app.api.routes.recommendations import router as recommendations_router
from app.core.config import Settings, get_settings
from app.core.security import APISafeguards, FixedWindowLimiter


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    app = FastAPI(title="CraveWise API", version="0.1.0")
    app.state.settings = settings
    app.state.limiter = FixedWindowLimiter(settings.rate_limit_window_seconds)
    app.add_middleware(APISafeguards, settings=settings, limiter=app.state.limiter)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["Retry-After"],
    )
    app.include_router(health_router)
    app.include_router(ingredients_router, prefix="/api/v1")
    app.include_router(recipes_router, prefix="/api/v1")
    app.include_router(recommendations_router, prefix="/api/v1")
    return app


app = create_app()
