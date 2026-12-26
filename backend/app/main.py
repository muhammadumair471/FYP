from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import health, router
from app.auth.errors import install_handlers
from app.core.config import Settings, settings
from app.fleet.storage import RequestLimit
from app.routing.service import RouteService


def create_app(config: Settings) -> FastAPI:
    application = FastAPI(title="Dispatch AI", version="1.0.0")
    application.state.settings = config
    application.state.routing = RouteService(config)
    install_handlers(application)
    application.add_middleware(RequestLimit)
    application.add_middleware(
        CORSMiddleware,
        allow_origins=[str(origin).rstrip("/") for origin in config.cors_origins],
        allow_methods=["GET", "POST", "PATCH", "DELETE"],
        allow_headers=[
            "Authorization",
            "Content-Type",
            "X-CSRF-Token",
            "Idempotency-Key",
            "X-Carrier-Id",
        ],
        allow_credentials=True,
    )
    application.add_api_route(
        "/health", health, methods=["GET"], tags=["Health"], operation_id="root_health"
    )
    application.include_router(router, prefix="/api/v1")
    return application


app = create_app(settings)
