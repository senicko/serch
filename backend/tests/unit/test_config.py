from pathlib import Path

import pytest
from pydantic import SecretStr, ValidationError

from serch.config import Settings


@pytest.fixture
def settings() -> Settings:
    return Settings(
        database_url="postgresql://user:password@localhost/serch",
        redis_url="redis://localhost:6379/0",
        secret_key=SecretStr("test-only-secret-key-0123456789abcdef"),
        smtp_host="localhost",
        smtp_port=1025,
        mail_from="serch@example.com",
        app_origin="https://app.example.com",
    )


def test_short_secret_key_is_refused_without_revealing_it(settings: Settings) -> None:
    with pytest.raises(ValidationError) as error:
        Settings.model_validate(settings.model_dump() | {"secret_key": "weak-key"})

    assert "weak-key" not in str(error.value)


def test_plain_http_is_refused_outside_localhost(settings: Settings) -> None:
    values = settings.model_dump()
    Settings.model_validate(values | {"app_origin": "http://localhost:5173"})

    for origin in ("http://app.example.com", "http://localhost.example.com"):
        with pytest.raises(ValidationError):
            Settings.model_validate(values | {"app_origin": origin})


def test_api_reference_is_off_unless_turned_on(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.delenv("IS_API_REFERENCE_ENABLED")
    monkeypatch.chdir(tmp_path)
    assert Settings().is_api_reference_enabled is False
