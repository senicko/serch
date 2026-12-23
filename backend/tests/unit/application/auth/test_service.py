from unittest.mock import Mock, create_autospec

import pytest

from serch.application.auth.ports import AuthRepo, AuthUnitOfWork, Mailer
from serch.application.auth.service import MAX_LOGIN_CODES_PER_HOUR, LoginCodeAuthService
from serch.domain.auth.errors import TooManyLoginCodesError

EMAIL = "ada@example.com"


@pytest.fixture
def uow() -> Mock:
    uow = create_autospec(AuthUnitOfWork, instance=True)
    uow.auth_repo = create_autospec(AuthRepo, instance=True)
    uow.auth_repo.count_login_codes_since.return_value = 0
    uow.__aenter__.return_value = uow
    uow.__aexit__.return_value = None

    return uow


@pytest.fixture
def mailer() -> Mock:
    return create_autospec(Mailer, instance=True)


@pytest.fixture
def auth_service(uow: Mock, mailer: Mock) -> LoginCodeAuthService:
    return LoginCodeAuthService(lambda: uow, mailer, "secret-key")


async def test_code_is_emailed_only_after_it_is_saved(
    auth_service: LoginCodeAuthService, uow: Mock, mailer: Mock
) -> None:
    mailer.send.side_effect = lambda **_: uow.__aexit__.assert_called_once()
    await auth_service.request_login_code(EMAIL)
    uow.commit.assert_called_once_with()
    mailer.send.assert_called_once()


async def test_nothing_is_saved_or_sent_over_the_limit(
    auth_service: LoginCodeAuthService, uow: Mock, mailer: Mock
) -> None:
    uow.auth_repo.count_login_codes_since.return_value = MAX_LOGIN_CODES_PER_HOUR

    with pytest.raises(TooManyLoginCodesError):
        await auth_service.request_login_code(EMAIL)

    uow.auth_repo.add_login_code.assert_not_called()
    uow.commit.assert_not_called()
    mailer.send.assert_not_called()
