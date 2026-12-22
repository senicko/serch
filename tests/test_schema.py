"""Check the rules that the database itself enforces."""

from uuid import UUID, uuid4

import psycopg
import pytest
from psycopg import errors


def add_user(conn: psycopg.Connection, email: str = "ada@example.com") -> UUID:
    row = conn.execute("INSERT INTO users (email) VALUES (%s) RETURNING id", (email,)).fetchone()
    assert row is not None

    return row[0]


def add_project(conn: psycopg.Connection, user_id: UUID, name: str = "Papers") -> UUID:
    row = conn.execute(
        "INSERT INTO projects (user_id, name) VALUES (%s, %s) RETURNING id", (user_id, name)
    ).fetchone()
    assert row is not None

    return row[0]


def test_email_is_unique_regardless_of_case(conn: psycopg.Connection) -> None:
    add_user(conn, "ada@example.com")

    with pytest.raises(errors.UniqueViolation):
        add_user(conn, "Ada@Example.com")


def test_project_needs_an_existing_user(conn: psycopg.Connection) -> None:
    with pytest.raises(errors.ForeignKeyViolation):
        add_project(conn, uuid4())


def test_project_name_cannot_be_blank(conn: psycopg.Connection) -> None:
    user_id = add_user(conn)

    with pytest.raises(errors.CheckViolation):
        add_project(conn, user_id, "   ")


def test_deleting_a_project_deletes_its_chats(conn: psycopg.Connection) -> None:
    project_id = add_project(conn, add_user(conn))
    conn.execute("INSERT INTO chats (project_id) VALUES (%s)", (project_id,))
    conn.execute("DELETE FROM projects WHERE id = %s", (project_id,))
    assert conn.execute("SELECT count(*) FROM chats").fetchone() == (0,)


def test_user_with_projects_cannot_be_deleted(conn: psycopg.Connection) -> None:
    user_id = add_user(conn)
    add_project(conn, user_id)

    with pytest.raises(errors.ForeignKeyViolation):
        conn.execute("DELETE FROM users WHERE id = %s", (user_id,))
