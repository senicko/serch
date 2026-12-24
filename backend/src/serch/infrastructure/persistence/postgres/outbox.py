from psycopg import AsyncConnection
from psycopg.types.json import Jsonb

from serch.application.outbox.ports import ResearchJob


class PostgresOutboxRepo:
    def __init__(self, connection: AsyncConnection) -> None:
        self._connection = connection

    async def add_message(self, job: ResearchJob) -> None:
        sql = "INSERT INTO outbox_messages (job_name, payload) VALUES ('research', %s)"
        await self._connection.execute(sql, (Jsonb({"run_id": str(job.run_id)}),))
