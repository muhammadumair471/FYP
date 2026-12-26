from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import health, router
from app.core.config import Settings, settings


def create_app(config: Settings) -> FastAPI:
    application = FastAPI(title="Dispatch AI", version="1.0.0")
    application.state.settings = config
    application.add_middleware(
        CORSMiddleware,
        allow_origins=[str(origin).rstrip("/") for origin in config.cors_origins],
        allow_methods=["GET"],
        allow_headers=["Authorization", "Content-Type"],
        allow_credentials=False,
    )
    application.add_api_route(
        "/health", health, methods=["GET"], tags=["Health"], operation_id="root_health"
    )
    application.include_router(router, prefix="/api/v1")
    return application


app = create_app(settings)
