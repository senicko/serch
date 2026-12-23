from datetime import timedelta
from uuid import UUID

from flask.testing import FlaskClient

from serch.application.auth.service import hash_session_token
from serch.bootstrap import WebProcess
from serch.infrastructure.persistence.postgres.auth import PostgresAuthUnitOfWork


def create_logged_in_client(web: WebProcess, email: str) -> tuple[UUID, FlaskClient]:
    """Create a user with a session. Return the user ID and a client that sends its cookie."""

    token = f"token of {email}"

    with PostgresAuthUnitOfWork(web.pool) as uow:
        user = uow.auth_repo.get_or_create_user(email)
        uow.auth_repo.add_session(user.id, hash_session_token(token), timedelta(hours=1))
        uow.commit()

    client = web.app.test_client()
    client.set_cookie("__Host-session", token)

    return user.id, client
