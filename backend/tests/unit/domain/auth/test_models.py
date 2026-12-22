from datetime import timedelta
from uuid import uuid4

from serch.domain.auth.models import NewSession, User


def test_session_token_is_hidden_from_logs() -> None:
    session = NewSession("secret-token", User(uuid4(), "ada@example.com"), timedelta(days=1))
    assert "secret-token" not in repr(session)
