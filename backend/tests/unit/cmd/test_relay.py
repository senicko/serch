import asyncio
from datetime import timedelta

from serch.cmd.relay import run_repeatedly


async def test_relay_stops_even_if_its_last_cleanup_fails() -> None:
    started = asyncio.Event()

    async def fail_when_cancelled() -> None:
        started.set()

        try:
            await asyncio.Event().wait()
        finally:
            raise ConnectionError

    task = asyncio.create_task(
        run_repeatedly("Failing", fail_when_cancelled, timedelta(seconds=60))
    )

    await started.wait()
    task.cancel()
    _, still_running = await asyncio.wait({task}, timeout=1)

    assert not still_running
