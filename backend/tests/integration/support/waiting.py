import asyncio
from collections.abc import Awaitable, Callable


async def wait_until[T](read: Callable[[], Awaitable[T]], timeout: float = 10) -> T:  # noqa: ASYNC109
    """
    Call a function until it returns something truthy, and return that.

    Raises:
        TimeoutError: It did not happen within `timeout` seconds.
    """

    async with asyncio.timeout(timeout):
        while True:
            if result := await read():
                return result

            await asyncio.sleep(0.01)
