from pathlib import Path

from pydantic import AnyHttpUrl, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[2] / ".env",
        env_file_encoding="utf-8-sig",
        extra="ignore",
    )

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
                raise ValueError("Use exact HTTP(S) origins without paths or credentials")
        return origins


settings = Settings()
