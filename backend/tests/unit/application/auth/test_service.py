import re
from typing import Any, cast
from unittest.mock import Mock, create_autospec
from uuid import uuid4

import pytest

from serch.application.auth.ports import AuthRepo, AuthUnitOfWork, Mailer
from serch.application.auth.service import (
    MAX_LOGIN_CODES_PER_HOUR,
    LoginCodeAuthService,
    hash_session_token,
)
from serch.domain.auth.errors import TooManyLoginCodesError
from serch.domain.auth.models import LoginCode, User

EMAIL = "ada@example.com"


@pytest.fixture
def uow() -> Mock:
    uow = create_autospec(AuthUnitOfWork, instance=True)
    uow.auth_repo = create_autospec(AuthRepo, instance=True)
    uow.auth_repo.count_login_codes_since.return_value = 0
    uow.__enter__.return_value = uow
    uow.__exit__.return_value = None

    return uow


@pytest.fixture
def mailer() -> Mock:
    return create_autospec(Mailer, instance=True)


@pytest.fixture
def auth_service(uow: Mock, mailer: Mock) -> LoginCodeAuthService:
    return LoginCodeAuthService(lambda: uow, mailer, "secret-key")


def test_code_is_emailed_only_after_it_is_saved(
    auth_service: LoginCodeAuthService, uow: Mock, mailer: Mock
) -> None:
    mailer.send.side_effect = lambda **_: uow.__exit__.assert_called_once()
    auth_service.request_login_code(EMAIL)
    uow.commit.assert_called_once_with()
    mailer.send.assert_called_once()


def test_nothing_is_saved_or_sent_over_the_limit(
    auth_service: LoginCodeAuthService, uow: Mock, mailer: Mock
) -> None:
    uow.auth_repo.count_login_codes_since.return_value = MAX_LOGIN_CODES_PER_HOUR

    with pytest.raises(TooManyLoginCodesError):
        auth_service.request_login_code(EMAIL)

    uow.auth_repo.add_login_code.assert_not_called()
    uow.commit.assert_not_called()
    mailer.send.assert_not_called()


def test_wrong_code_is_counted_but_creates_no_session(
    auth_service: LoginCodeAuthService, uow: Mock
) -> None:
    uow.auth_repo.claim_login_attempt.return_value = LoginCode(EMAIL, b"another hash")
    assert auth_service.log_in(uuid4(), "123456") is None
    uow.commit.assert_called_once_with()
    uow.auth_repo.mark_login_code_used.assert_not_called()
    uow.auth_repo.add_session.assert_not_called()


def test_correct_code_uses_it_up_and_saves_only_the_token_hash(
    auth_service: LoginCodeAuthService, uow: Mock, mailer: Mock
) -> None:
    user = User(uuid4(), EMAIL)
    login_id = uuid4()
    auth_service.request_login_code(EMAIL)
    code_hash = uow.auth_repo.add_login_code.call_args.args[1]
    code = re.search(r"\d{6}", mailer.send.call_args.kwargs["text"])
    assert code is not None
    uow.reset_mock()
    uow.auth_repo.claim_login_attempt.return_value = LoginCode(EMAIL, code_hash)
    uow.auth_repo.get_or_create_user.return_value = user

    session = auth_service.log_in(login_id, code.group())
    assert session is not None
    assert session.user == user
    uow.auth_repo.mark_login_code_used.assert_called_once_with(login_id)
    uow.auth_repo.add_session.assert_called_once_with(
        user.id, hash_session_token(session.token), session.lifetime
    )
    uow.commit.assert_called_once_with()


def test_secret_key_is_hidden_from_logs() -> None:
    unused = cast(Any, None)
    assert "secret-key" not in repr(LoginCodeAuthService(unused, unused, "secret-key"))
