from functools import lru_cache

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env",),
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
    )

    # Compose maps OPTICS_DUMP_DATABASE_URL → DATABASE_URL; bare uvicorn may see either.
    database_url: str = Field(
        validation_alias=AliasChoices("DATABASE_URL", "OPTICS_DUMP_DATABASE_URL")
    )
    optics_dump_token: str = Field(alias="OPTICS_DUMP_TOKEN")


@lru_cache
def get_settings() -> Settings:
    return Settings()
