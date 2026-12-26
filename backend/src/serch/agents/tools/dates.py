from datetime import date, datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from langchain.tools import ToolException, tool


@tool
async def get_current_time(timezone: str) -> str:
    """
    Get the current date and time in a time zone.

    Args:
        timezone: IANA name of the time zone, such as `Europe/Warsaw` or `UTC`.
    """

    try:
        zone = ZoneInfo(timezone)
    except (ZoneInfoNotFoundError, ValueError) as error:
        raise ToolException(
            f"Unknown time zone: {timezone}. Use an IANA name such as Europe/Warsaw."
        ) from error

    return datetime.now(zone).isoformat(timespec="seconds")


@tool
async def count_days_between(start: date, end: date) -> int:
    """
    Count the days from one date to another. The result is negative if `end` is before `start`.

    Args:
        start: The first date, as YYYY-MM-DD.
        end: The second date, as YYYY-MM-DD.
    """

    return (end - start).days
