import re
from typing import Any, cast
from unittest.mock import Mock, create_autospec
from uuid import uuid4

import pytest

from serch.application.auth.ports import AuthRepository, AuthUnitOfWork, Mailer
from serch.application.auth.service import MAX_CODES_PER_HOUR, EmailCodeAuthService, hash_token
from serch.domain.auth.errors import TooManyCodes
from serch.domain.auth.models import LoginCode, User

EMAIL = "ada@example.com"


@pytest.fixture
def uow() -> Mock:
    uow = create_autospec(AuthUnitOfWork, instance=True)
    uow.auth = create_autospec(AuthRepository, instance=True)
    uow.auth.count_codes_since.return_value = 0
    uow.__enter__.return_value = uow
    uow.__exit__.return_value = None

    return uow


@pytest.fixture
def mailer() -> Mock:
    return create_autospec(Mailer, instance=True)


@pytest.fixture
def service(uow: Mock, mailer: Mock) -> EmailCodeAuthService:
    return EmailCodeAuthService(lambda: uow, mailer, "secret-key")


def test_code_is_emailed_only_after_it_is_saved(
    service: EmailCodeAuthService, uow: Mock, mailer: Mock
) -> None:
    mailer.send.side_effect = lambda **_: uow.__exit__.assert_called_once()
    service.request_code(EMAIL)
    uow.commit.assert_called_once_with()
    mailer.send.assert_called_once()


def test_nothing_is_saved_or_sent_over_the_limit(
    service: EmailCodeAuthService, uow: Mock, mailer: Mock
) -> None:
    uow.auth.count_codes_since.return_value = MAX_CODES_PER_HOUR

    with pytest.raises(TooManyCodes):
        service.request_code(EMAIL)

    uow.auth.add_code.assert_not_called()
    uow.commit.assert_not_called()
    mailer.send.assert_not_called()


def test_wrong_code_is_counted_but_creates_no_session(
    service: EmailCodeAuthService, uow: Mock
) -> None:
    uow.auth.claim_attempt.return_value = LoginCode(EMAIL, b"another hash")
    assert service.log_in(uuid4(), "123456") is None
    uow.commit.assert_called_once_with()
    uow.auth.mark_code_used.assert_not_called()
    uow.auth.add_session.assert_not_called()


def test_correct_code_uses_it_up_and_saves_only_the_token_hash(
    service: EmailCodeAuthService, uow: Mock, mailer: Mock
) -> None:
    user = User(uuid4(), EMAIL)
    login_id = uuid4()
    service.request_code(EMAIL)
    code_hash = uow.auth.add_code.call_args.args[1]
    code = re.search(r"\d{6}", mailer.send.call_args.kwargs["text"])
    assert code is not None
    uow.reset_mock()
    uow.auth.claim_attempt.return_value = LoginCode(EMAIL, code_hash)
    uow.auth.get_or_create_user.return_value = user

    session = service.log_in(login_id, code.group())
    assert session is not None
    assert session.user == user
    uow.auth.mark_code_used.assert_called_once_with(login_id)
    uow.auth.add_session.assert_called_once_with(
        user.id, hash_token(session.token), session.lifetime
    )
    uow.commit.assert_called_once_with()


def test_secret_key_is_hidden_from_logs() -> None:
    unused = cast(Any, None)
    assert "secret-key" not in repr(EmailCodeAuthService(unused, unused, "secret-key"))
