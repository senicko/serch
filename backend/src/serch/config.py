from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """
    Settings read from environment variables, then `.env`.

    Raises:
        ValidationError: A value is missing or invalid.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore",
        hide_input_in_errors=True,
    )

    database_url: str = Field(repr=False)
    redis_url: str = Field(repr=False)
    secret_key: SecretStr = Field(min_length=32)
    smtp_host: str
    smtp_port: int
    mail_from: str
    app_origin: str = Field(pattern=r"^(https://[^/]+|http://localhost(:[0-9]+)?)$")
    """
    Browser origin allowed to call the API, for example `https://app.example.com`.

    Plain HTTP is accepted only for `localhost`.
    """
    is_api_reference_enabled: bool = False
    """Whether anyone who can reach the API may open `/docs` and `/openapi.json`."""
    app_database_pool_size: int = Field(default=10, ge=1)
    """How many Postgres connections one web process may open."""
    worker_database_pool_size: int = Field(default=10, ge=1)
    """How many Postgres connections one worker process may open, without those for checkpoints."""
    worker_checkpoint_pool_size: int = Field(default=4, ge=1)
    """How many more Postgres connections one worker process may open to save checkpoints."""
    relay_database_pool_size: int = Field(default=3, ge=1)
    """How many Postgres connections one relay may open to deliver messages and sweep runs."""


class ModelSettings(BaseSettings):
    """
    Settings for processes that call language models, read like `Settings`.

    The web process does not call models, so it runs without them.

    Raises:
        ValidationError: A value is missing or invalid.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore",
        hide_input_in_errors=True,
    )

    openrouter_api_key: SecretStr = Field(min_length=1)
    model_chat: str = Field(min_length=1)
    """OpenRouter name of the model that writes answers."""
