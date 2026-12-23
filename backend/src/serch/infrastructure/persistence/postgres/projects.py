from typing import Self
from uuid import UUID

from psycopg import Connection
from psycopg.errors import ForeignKeyViolation
from psycopg.rows import class_row

from serch.domain.projects.errors import ProjectHasDocumentsError
from serch.domain.projects.models import Chat, Document, Message, Project
from serch.infrastructure.persistence.postgres.unit_of_work import UnitOfWork, require_row


class PostgresProjectRepo:
    def __init__(self, connection: Connection) -> None:
        self._connection = connection

    def add_project(self, user_id: UUID, name: str) -> Project:
        with self._connection.cursor(row_factory=class_row(Project)) as cursor:
            cursor.execute(
                """
                INSERT INTO projects (user_id, name) VALUES (%s, %s)
                RETURNING id, name, created_at
                """,
                (user_id, name),
            )

            return require_row(cursor.fetchone())

    def list_projects(self, user_id: UUID) -> list[Project]:
        with self._connection.cursor(row_factory=class_row(Project)) as cursor:
            return cursor.execute(
                """
                SELECT id, name, created_at FROM projects
                WHERE user_id = %s
                ORDER BY created_at DESC, id DESC
                """,
                (user_id,),
            ).fetchall()

    def find_project(self, user_id: UUID, project_id: UUID) -> Project | None:
        with self._connection.cursor(row_factory=class_row(Project)) as cursor:
            return cursor.execute(
                "SELECT id, name, created_at FROM projects WHERE id = %s AND user_id = %s",
                (project_id, user_id),
            ).fetchone()

    def rename_project(self, user_id: UUID, project_id: UUID, name: str) -> Project | None:
        with self._connection.cursor(row_factory=class_row(Project)) as cursor:
            return cursor.execute(
                """
                UPDATE projects SET name = %s
                WHERE id = %s AND user_id = %s
                RETURNING id, name, created_at
                """,
                (name, project_id, user_id),
            ).fetchone()

    def delete_project(self, user_id: UUID, project_id: UUID) -> bool:
        try:
            cursor = self._connection.execute(
                "DELETE FROM projects WHERE id = %s AND user_id = %s", (project_id, user_id)
            )
        except ForeignKeyViolation as error:
            if error.diag.constraint_name != "documents_project_id_fkey":
                raise

            raise ProjectHasDocumentsError from error

        return cursor.rowcount == 1

    def list_documents(self, user_id: UUID, project_id: UUID) -> list[Document]:
        with self._connection.cursor(row_factory=class_row(Document)) as cursor:
            return cursor.execute(
                """
                SELECT
                    documents.id,
                    documents.project_id,
                    documents.file_name,
                    documents.size_bytes,
                    documents.status,
                    documents.created_at
                FROM documents JOIN projects ON projects.id = documents.project_id
                WHERE documents.project_id = %s AND projects.user_id = %s
                ORDER BY documents.created_at DESC, documents.id DESC
                """,
                (project_id, user_id),
            ).fetchall()


class PostgresChatRepo:
    def __init__(self, connection: Connection) -> None:
        self._connection = connection

    def add_chat(self, user_id: UUID, project_id: UUID, title: str | None) -> Chat | None:
        with self._connection.cursor(row_factory=class_row(Chat)) as cursor:
            if title is None:
                return cursor.execute(
                    """
                    INSERT INTO chats (project_id)
                    SELECT id FROM projects WHERE id = %s AND user_id = %s FOR KEY SHARE
                    RETURNING id, project_id, title, created_at
                    """,
                    (project_id, user_id),
                ).fetchone()

            return cursor.execute(
                """
                INSERT INTO chats (project_id, title)
                SELECT id, %s FROM projects WHERE id = %s AND user_id = %s FOR KEY SHARE
                RETURNING id, project_id, title, created_at
                """,
                (title, project_id, user_id),
            ).fetchone()

    def list_chats(self, user_id: UUID, project_id: UUID) -> list[Chat]:
        with self._connection.cursor(row_factory=class_row(Chat)) as cursor:
            return cursor.execute(
                """
                SELECT chats.id, chats.project_id, chats.title, chats.created_at
                FROM chats JOIN projects ON projects.id = chats.project_id
                WHERE chats.project_id = %s AND projects.user_id = %s
                ORDER BY chats.created_at DESC, chats.id DESC
                """,
                (project_id, user_id),
            ).fetchall()

    def find_chat(self, user_id: UUID, chat_id: UUID) -> Chat | None:
        with self._connection.cursor(row_factory=class_row(Chat)) as cursor:
            return cursor.execute(
                """
                SELECT chats.id, chats.project_id, chats.title, chats.created_at
                FROM chats JOIN projects ON projects.id = chats.project_id
                WHERE chats.id = %s AND projects.user_id = %s
                """,
                (chat_id, user_id),
            ).fetchone()

    def rename_chat(self, user_id: UUID, chat_id: UUID, title: str) -> Chat | None:
        with self._connection.cursor(row_factory=class_row(Chat)) as cursor:
            return cursor.execute(
                """
                UPDATE chats SET title = %s
                FROM projects
                WHERE projects.id = chats.project_id AND chats.id = %s AND projects.user_id = %s
                RETURNING chats.id, chats.project_id, chats.title, chats.created_at
                """,
                (title, chat_id, user_id),
            ).fetchone()

    def delete_chat(self, user_id: UUID, chat_id: UUID) -> bool:
        cursor = self._connection.execute(
            """
            DELETE FROM chats USING projects
            WHERE projects.id = chats.project_id AND chats.id = %s AND projects.user_id = %s
            """,
            (chat_id, user_id),
        )

        return cursor.rowcount == 1

    def list_messages(self, user_id: UUID, chat_id: UUID) -> list[Message]:
        with self._connection.cursor(row_factory=class_row(Message)) as cursor:
            return cursor.execute(
                """
                SELECT messages.id, messages.role, messages.content, messages.citations
                FROM messages
                JOIN chats ON chats.id = messages.chat_id
                JOIN projects ON projects.id = chats.project_id
                WHERE messages.chat_id = %s AND projects.user_id = %s
                ORDER BY messages.created_at, messages.id
                """,
                (chat_id, user_id),
            ).fetchall()


class PostgresProjectUnitOfWork(UnitOfWork):
    project_repo: PostgresProjectRepo
    chat_repo: PostgresChatRepo

    def __enter__(self) -> Self:
        super().__enter__()
        self.project_repo = PostgresProjectRepo(self.connection)
        self.chat_repo = PostgresChatRepo(self.connection)
        return self
