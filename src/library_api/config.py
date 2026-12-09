"""Settings, read from environment variables (or a .env file) in one place."""

from __future__ import annotations

from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# The JWT_SECRET published in .env.example. It is fine for a local run, but anyone
# can read it, so with it anyone could make a valid token. A test keeps the two equal.
EXAMPLE_JWT_SECRET = "replace-this-with-a-long-random-string-before-any-real-use"


class Settings(BaseSettings):
    """Every setting of the API. Missing or invalid values stop the start-up with a clear error."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # A SQLAlchemy URL. The default is a SQLite file in the folder the API starts in.
    database_url: str = "sqlite:///library.db"

    jwt_secret: str = Field(min_length=32)
    token_minutes: int = Field(default=30, ge=1, le=24 * 60)

    # The librarian the API creates at start-up if it is missing. Leave the password
    # empty to create no one. In the staging deployment both come from the environment.
    librarian_username: str = Field(default="librarian", min_length=1, max_length=50)
    librarian_password: str = Field(default="", max_length=200)

    @field_validator("librarian_password")
    @classmethod
    def _empty_or_long_enough(cls, value: str) -> str:
        if value and len(value) < 8:
            raise ValueError("LIBRARIAN_PASSWORD must be empty or at least 8 characters")
        return value

    def uses_example_secret(self) -> bool:
        """Return True if JWT_SECRET is still the public value from .env.example."""
        return self.jwt_secret == EXAMPLE_JWT_SECRET


@lru_cache
def get_settings() -> Settings:
    """Return the settings, read once."""
    return Settings()  # type: ignore[call-arg]  # values come from the environment
