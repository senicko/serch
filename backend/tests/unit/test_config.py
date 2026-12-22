import pytest
from pydantic import SecretStr, ValidationError

from serch.config import Settings


@pytest.fixture
def settings() -> Settings:
    return Settings(
        database_url="postgresql://user:password@localhost/serch",
        secret_key=SecretStr("test-only-secret-key-0123456789abcdef"),
        smtp_host="localhost",
        smtp_port=1025,
        mail_from="serch@example.com",
        app_origin="https://app.example.com",
    )


def test_short_secret_key_is_refused(settings: Settings) -> None:
    with pytest.raises(ValidationError):
        Settings.model_validate(settings.model_dump() | {"secret_key": "short"})


def test_secrets_are_hidden_from_logs(settings: Settings) -> None:
    assert "password" not in repr(settings)
    assert settings.secret_key.get_secret_value() not in repr(settings)
