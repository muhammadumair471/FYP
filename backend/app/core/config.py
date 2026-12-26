from pathlib import Path
from typing import Literal

from pydantic import AnyHttpUrl, Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.ai.matching.engine import Lane


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[2] / ".env",
        env_file_encoding="utf-8-sig",
        extra="ignore",
    )

    price_source: Literal["disabled", "synthetic", "historical"] = "disabled"
    price_method: Literal["baseline", "forest"] = "baseline"
    price_artifact: str | None = Field(None, pattern=r"^[A-Za-z0-9_-]+\.joblib$")
    price_sha256: str | None = Field(None, pattern="^[a-f0-9]{64}$")

    osrm_base_url: AnyHttpUrl | None = None

    @property
    def public_osrm(self) -> bool:
        return bool(
            self.osrm_base_url
            and self.osrm_base_url.host.rstrip(".")
            in {"routing.openstreetmap.de", "router.project-osrm.org"}
        )

    osrm_profile: str = Field("driving", pattern=r"^[a-zA-Z0-9_-]{1,40}$")
    osrm_timeout_seconds: float = Field(4, gt=0, le=30)
    osrm_cache_seconds: int = Field(900, ge=0, le=86400)
    osrm_cache_entries: int = Field(128, ge=1, le=2000)
    osrm_min_interval_seconds: float = Field(1, ge=0, le=3600)
    osrm_matching_enabled: bool = False

    @field_validator("osrm_base_url", mode="before")
    @classmethod
    def blank_disables_routing(cls, value):
        return None if value == "" else value

    @field_validator("osrm_base_url")
    @classmethod
    def provider_address(cls, url: AnyHttpUrl | None) -> AnyHttpUrl | None:
        if url and (
            url.username
            or url.password
            or url.query is not None
            or url.fragment is not None
        ):
            raise ValueError("OSRM base URL must omit credentials, query and fragment")
        return url

    matching_routes: list[Lane] = []

    @field_validator("matching_routes")
    @classmethod
    def unique_lanes(cls, lanes: list[Lane]) -> list[Lane]:
        if any(r.source != "manual" or r.estimated_at is not None for r in lanes):
            raise ValueError("Configured routes must be manual")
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
