from datetime import timedelta
from uuid import UUID

from httpx2 import AsyncClient
from psycopg_pool import AsyncConnectionPool
from starlette.types import ASGIApp

from serch.application.auth.service import hash_session_token
from serch.infrastructure.persistence.postgres.auth import PostgresAuthUnitOfWork
from tests.support.clients import create_client


async def create_logged_in_client(
    app: ASGIApp, pool: AsyncConnectionPool, email: str
) -> tuple[UUID, AsyncClient]:
    """
    Create a user with a session.

    Returns:
        The user ID and a client that sends the session cookie.
    """

    token = f"token of {email}"

    async with PostgresAuthUnitOfWork(pool) as uow:
        user = await uow.auth_repo.get_or_create_user(email)
        await uow.auth_repo.add_session(user.id, hash_session_token(token), timedelta(hours=1))
        await uow.commit()

    client = create_client(app)
    client.cookies.set("__Host-session", token)

    return user.id, client
