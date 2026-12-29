from typing import Self
from uuid import UUID

from psycopg import AsyncConnection
from psycopg.errors import ForeignKeyViolation
from psycopg.rows import class_row, scalar_row

from serch.domain.projects.errors import ProjectHasDocumentsError
from serch.domain.projects.models import Chat, Document, Project
from serch.infrastructure.persistence.postgres.unit_of_work import UnitOfWork, require_row


class PostgresProjectRepo:
    def __init__(self, connection: AsyncConnection) -> None:
        self._connection = connection

    async def add_project(self, user_id: UUID, name: str) -> Project:
        sql = """
        INSERT INTO projects (user_id, name) VALUES (%s, %s)
        RETURNING id, name, created_at
        """

        async with self._connection.cursor(row_factory=class_row(Project)) as cursor:
            await cursor.execute(sql, (user_id, name))

            return require_row(await cursor.fetchone())

    async def list_projects(self, user_id: UUID) -> list[Project]:
        sql = """
        SELECT id, name, created_at FROM projects
        WHERE user_id = %s
        ORDER BY created_at DESC, id DESC
        """

        async with self._connection.cursor(row_factory=class_row(Project)) as cursor:
            await cursor.execute(sql, (user_id,))

            return await cursor.fetchall()

    async def find_project(self, user_id: UUID, project_id: UUID) -> Project | None:
        sql = "SELECT id, name, created_at FROM projects WHERE id = %s AND user_id = %s"

        async with self._connection.cursor(row_factory=class_row(Project)) as cursor:
            await cursor.execute(sql, (project_id, user_id))
            return await cursor.fetchone()

    async def rename_project(self, user_id: UUID, project_id: UUID, name: str) -> Project | None:
        sql = """
        UPDATE projects SET name = %s
        WHERE id = %s AND user_id = %s
        RETURNING id, name, created_at
        """

        async with self._connection.cursor(row_factory=class_row(Project)) as cursor:
            await cursor.execute(sql, (name, project_id, user_id))

            return await cursor.fetchone()

    async def delete_project(self, user_id: UUID, project_id: UUID) -> bool:
        sql = "DELETE FROM projects WHERE id = %s AND user_id = %s"

        try:
            cursor = await self._connection.execute(sql, (project_id, user_id))
        except ForeignKeyViolation as error:
            if error.diag.constraint_name != "documents_project_id_fkey":
                raise

            raise ProjectHasDocumentsError from error

        return cursor.rowcount == 1

    async def list_documents(self, user_id: UUID, project_id: UUID) -> list[Document]:
        sql = """
        SELECT
            documents.id,
            documents.project_id,
            documents.file_name,
            documents.size_bytes,
            documents.status,
            documents.error_code,
            documents.created_at
        FROM documents JOIN projects ON projects.id = documents.project_id
        WHERE documents.project_id = %s AND projects.user_id = %s
        ORDER BY documents.created_at DESC, documents.id DESC
        """

        async with self._connection.cursor(row_factory=class_row(Document)) as cursor:
            await cursor.execute(sql, (project_id, user_id))

            return await cursor.fetchall()


class PostgresChatRepo:
    def __init__(self, connection: AsyncConnection) -> None:
        self._connection = connection

    async def add_chat(self, user_id: UUID, project_id: UUID, title: str) -> Chat | None:
        sql = """
        INSERT INTO chats (project_id, title, is_title_pending)
        SELECT id, %s, true FROM projects WHERE id = %s AND user_id = %s FOR KEY SHARE
        RETURNING id, project_id, title, is_title_pending, created_at
        """

        async with self._connection.cursor(row_factory=class_row(Chat)) as cursor:
            await cursor.execute(sql, (title, project_id, user_id))

            return await cursor.fetchone()

    async def list_chats(self, user_id: UUID, project_id: UUID) -> list[Chat]:
        sql = """
        SELECT chats.id, chats.project_id, chats.title, chats.is_title_pending, chats.created_at
        FROM chats JOIN projects ON projects.id = chats.project_id
        WHERE chats.project_id = %s AND projects.user_id = %s
        ORDER BY chats.created_at DESC, chats.id DESC
        """

        async with self._connection.cursor(row_factory=class_row(Chat)) as cursor:
            await cursor.execute(sql, (project_id, user_id))

            return await cursor.fetchall()

    async def find_chat(self, user_id: UUID, chat_id: UUID) -> Chat | None:
        sql = """
        SELECT chats.id, chats.project_id, chats.title, chats.is_title_pending, chats.created_at
        FROM chats JOIN projects ON projects.id = chats.project_id
        WHERE chats.id = %s AND projects.user_id = %s
        """

        async with self._connection.cursor(row_factory=class_row(Chat)) as cursor:
            await cursor.execute(sql, (chat_id, user_id))

            return await cursor.fetchone()

    async def rename_chat(self, user_id: UUID, chat_id: UUID, title: str) -> Chat | None:
        sql = """
        UPDATE chats SET title = %s, is_title_pending = false
        FROM projects
        WHERE projects.id = chats.project_id AND chats.id = %s AND projects.user_id = %s
        RETURNING
            chats.id,
            chats.project_id,
            chats.title,
            chats.is_title_pending,
            chats.created_at
        """

        async with self._connection.cursor(row_factory=class_row(Chat)) as cursor:
            await cursor.execute(sql, (title, chat_id, user_id))

            return await cursor.fetchone()

    async def find_question_to_title(self, chat_id: UUID) -> str | None:
        sql = """
        SELECT messages.content
        FROM chats JOIN messages ON messages.chat_id = chats.id
        WHERE chats.id = %s AND chats.is_title_pending AND messages.role = 'user'
        ORDER BY messages.created_at, messages.id
        LIMIT 1
        """

        async with self._connection.cursor(row_factory=scalar_row) as cursor:
            await cursor.execute(sql, (chat_id,))

            return await cursor.fetchone()

    async def finish_title(self, chat_id: UUID, title: str | None) -> None:
        sql = """
        UPDATE chats SET title = coalesce(%s, title), is_title_pending = false
        WHERE id = %s AND is_title_pending
        """

        await self._connection.execute(sql, (title, chat_id))

    async def delete_chat(self, user_id: UUID, chat_id: UUID) -> bool:
        sql = """
        DELETE FROM chats USING projects
        WHERE projects.id = chats.project_id AND chats.id = %s AND projects.user_id = %s
        """

        cursor = await self._connection.execute(sql, (chat_id, user_id))

        return cursor.rowcount == 1


class PostgresProjectUnitOfWork(UnitOfWork):
    project_repo: PostgresProjectRepo
    chat_repo: PostgresChatRepo

    async def __aenter__(self) -> Self:
        await super().__aenter__()
        self.project_repo = PostgresProjectRepo(self.connection)
        self.chat_repo = PostgresChatRepo(self.connection)
        return self
