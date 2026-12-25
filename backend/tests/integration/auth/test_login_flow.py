import re
from collections.abc import AsyncIterator
from uuid import uuid4

import pytest
from httpx2 import AsyncClient

from tests.integration.support.mailpit import delete_mail, read_mail


@pytest.fixture
async def email() -> AsyncIterator[str]:
    address = f"{uuid4()}@example.com"
    yield address
    await delete_mail(address)


async def log_in_by_email(client: AsyncClient, email: str) -> None:
    response = await client.post("/auth/codes", json={"email": email})
    assert response.status_code == 202
    match = re.search(r"\b\d{6}\b", await read_mail(email))
    assert match is not None

    login = {
        "login_id": response.json()["login_id"],
        "code": match.group(),
    }

    response = await client.post("/auth/session", json=login)
    assert response.status_code == 201


async def test_log_in_and_out(client: AsyncClient, email: str) -> None:
    assert (await client.get("/auth/session")).status_code == 401

    await log_in_by_email(client, email)
    response = await client.get("/auth/session")
    assert response.json()["user"]["email"] == email

    copied_cookie = client.cookies["__Host-session"]
    assert (await client.delete("/auth/session")).status_code == 204
    assert (await client.get("/auth/session")).status_code == 401

    client.cookies.set("__Host-session", copied_cookie)
    assert (await client.get("/auth/session")).status_code == 401
