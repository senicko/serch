from serch.agents.tools.dates import count_days_between, get_current_time


async def test_current_time_is_the_one_in_the_time_zone() -> None:
    assert (await get_current_time.ainvoke({"timezone": "Asia/Tokyo"})).endswith("+09:00")


async def test_days_are_counted_from_start_to_end() -> None:
    days = await count_days_between.ainvoke(
        {
            "start": "2028-02-28",
            "end": "2028-03-01",
        }
    )
    assert days == 2
