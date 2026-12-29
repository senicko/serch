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
    """Browser origin allowed to call the API, for example `https://app.example.com`."""
    is_api_reference_enabled: bool = False
    """Whether anyone who can reach the API may open `/docs` and `/openapi.json`."""
    app_database_pool_size: int = Field(default=10, ge=1)
    """How many Postgres connections one web process may open."""
    worker_database_pool_size: int = Field(default=10, ge=1)
    """How many Postgres connections one worker process may open, without those for checkpoints."""
    worker_checkpoint_pool_size: int = Field(default=4, ge=1)
    """How many more Postgres connections one worker process may open to save checkpoints."""
    ingestion_database_pool_size: int = Field(default=2, ge=1)
    """How many Postgres connections one ingestion worker process may open."""
    relay_database_pool_size: int = Field(default=3, ge=1)
    """How many Postgres connections one relay may open to deliver messages and sweep runs."""


class FileStorageSettings(BaseSettings):
    """
    Settings for processes that store files in S3, read like `Settings`.

    Raises:
        ValidationError: A value is missing or invalid.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore",
        hide_input_in_errors=True,
    )

    s3_endpoint_url: str | None = None
    """Address of a server that is compatible with S3, or None for AWS itself."""
    s3_region: str = Field(min_length=1)
    s3_bucket: str = Field(min_length=1)
    s3_access_key_id: str = Field(min_length=1)
    s3_secret_access_key: SecretStr = Field(min_length=1)


class KnowledgeSettings(BaseSettings):
    """
    Settings for processes that use the chunk index, read like `Settings`.

    Raises:
        ValidationError: A value is missing or invalid.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore",
        hide_input_in_errors=True,
    )

    model_embedding: str = Field(min_length=1)
    """OpenRouter name of the model that embeds texts. A new model needs all documents again."""


class ModelSettings(BaseSettings):
    """
    Settings for processes that call language models, read like `Settings`.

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
    model_title: str = Field(min_length=1)
    """OpenRouter name of the small model that writes the titles of chats."""
