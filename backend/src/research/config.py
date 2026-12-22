from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Settings from environment variables or .env. A missing value stops the app at startup."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str
    secret_key: SecretStr = Field(min_length=32)
    smtp_host: str
    smtp_port: int
    mail_from: str
    # The only website allowed to call the API from a browser, such as https://app.example.com
    app_origin: str = Field(pattern=r"^https://[^/]+$")
