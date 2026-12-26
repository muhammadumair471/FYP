from pathlib import Path

from pydantic import AnyHttpUrl, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.ai.matching.engine import Lane


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[2] / ".env",
        env_file_encoding="utf-8-sig",
        extra="ignore",
    )

    matching_routes: list[Lane] = []

    @field_validator("matching_routes")
    @classmethod
    def unique_lanes(cls, lanes: list[Lane]) -> list[Lane]:
        if len({(r.origin, r.destination) for r in lanes}) != len(lanes):
            raise ValueError("Duplicate directed route")
        return lanes

    cors_origins: list[AnyHttpUrl] = []
    database_url: SecretStr | None = None
    jwt_secret: SecretStr | None = None

    @field_validator("cors_origins")
    @classmethod
    def require_exact_origins(cls, origins: list[AnyHttpUrl]) -> list[AnyHttpUrl]:
        for url in origins:
            if (
                "*" in str(url)
                or url.username is not None
                or url.password is not None
                or url.path not in ("", "/", None)
                or url.query is not None
                or url.fragment is not None
            ):
                raise ValueError(
                    "Use exact HTTP(S) origins without paths or credentials"
                )
        return origins


settings = Settings()
