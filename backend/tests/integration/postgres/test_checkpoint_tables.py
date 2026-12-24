from collections.abc import AsyncIterator

import pytest
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from psycopg.conninfo import make_conninfo
from psycopg_pool import AsyncConnectionPool

from serch.dependencies import load_settings


@pytest.fixture
async def package_schema(pool: AsyncConnectionPool) -> AsyncIterator[str]:
    """A schema with the tables that the installed version of the package creates."""

    create_sql = "CREATE SCHEMA langgraph_package"
    drop_sql = "DROP SCHEMA langgraph_package CASCADE"

    async with pool.connection() as conn:
        await conn.execute(create_sql)

    conninfo = make_conninfo(
        load_settings().database_url, options="-c search_path=langgraph_package"
    )

    async with AsyncPostgresSaver.from_conn_string(conninfo) as checkpointer:
        await checkpointer.setup()

    yield "langgraph_package"

    async with pool.connection() as conn:
        await conn.execute(drop_sql)


async def read_structure(pool: AsyncConnectionPool, schema: str) -> list[tuple[str, ...]]:
    """Return the columns, constraints and indexes of a schema, and its applied migrations."""

    sql = """
    SELECT 'column', concat_ws(
        ' ', table_name, ordinal_position, column_name, data_type, is_nullable, column_default
    )
    FROM information_schema.columns WHERE table_schema = %(schema)s
    UNION ALL
    SELECT 'constraint', concat_ws(' ', conrelid::regclass, conname, pg_get_constraintdef(oid))
    FROM pg_constraint WHERE connamespace = %(schema)s::regnamespace
    UNION ALL
    SELECT 'index', indexdef FROM pg_indexes WHERE schemaname = %(schema)s
    UNION ALL
    SELECT 'migration', v::text FROM checkpoint_migrations
    ORDER BY 1, 2
    """

    async with pool.connection() as conn:
        await conn.execute("SELECT set_config('search_path', %s, true)", (schema,))
        rows = await (await conn.execute(sql, {"schema": schema})).fetchall()

    return [(kind, definition.replace(f"{schema}.", "")) for kind, definition in rows]


async def test_checkpoint_tables_match_the_installed_package(
    pool: AsyncConnectionPool, package_schema: str
) -> None:
    structure = await read_structure(pool, "langgraph")

    assert len(structure) > 30
    assert structure == await read_structure(pool, package_schema)
