"""Test repeating tasks."""

from datetime import timedelta

from custom_components.chore_tracker.const import DOMAIN
from freezegun.api import FrozenDateTimeFactory
import pytest
from pytest_homeassistant.common import MockConfigEntry

from homeassistant.core import HomeAssistant

from . import (  # noqa: TID251
    PERSON,
    TODAY,
    check,
    create_daily_task,
    create_task,
    get_items,
    get_names,
    remove_item,
)


async def advance_days(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    entry: MockConfigEntry,
    days: int = 1,
) -> None:
    """Move to a later day and let the coordinator create its tasks."""
    freezer.tick(timedelta(days=days))
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()


async def test_listed_once(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    """Test only the instance for today is listed, with its description."""
    await create_task(
        hass, "Teeth", recurrence_frequency="daily", description="Two minutes"
    )
    assert await get_names(hass) == ["Teeth"]
    await hass.config_entries.async_reload(entry.entry_id)
    [item] = await get_items(hass)
    assert item["description"] == "Two minutes"


async def test_template_does_not_block_points(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    """Test the unlisted template is not needed to complete the day."""
    await create_daily_task(hass, "Teeth", recurrence_frequency="daily")
    await check(hass, "Teeth")
    assert entry.runtime_data.get_person_profile(PERSON).total_points == 5


async def test_completed_stays_completed(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    """Test a completed instance is not created again on the same day."""
    await create_task(hass, "Teeth", recurrence_frequency="daily")
    await check(hass, "Teeth")
    await entry.runtime_data.async_refresh()
    await hass.config_entries.async_reload(entry.entry_id)
    [item] = await get_items(hass)
    assert item["status"] == "completed"


async def test_missed_instance_is_replaced(
    hass: HomeAssistant, entry: MockConfigEntry, freezer: FrozenDateTimeFactory
) -> None:
    """Test a missed instance makes way, and a completed one stays."""
    await create_task(hass, "Teeth", recurrence_frequency="daily")
    await advance_days(hass, freezer, entry)
    assert await get_names(hass) == ["Teeth"]
    await hass.config_entries.async_reload(entry.entry_id)
    assert await get_names(hass) == ["Teeth"]

    await check(hass, "Teeth")
    await advance_days(hass, freezer, entry)
    assert await get_names(hass) == ["Teeth", "Teeth"]


async def test_removing_open_instance_stops_repeating(
    hass: HomeAssistant, entry: MockConfigEntry, freezer: FrozenDateTimeFactory
) -> None:
    """Test removing the open instance of today."""
    await create_task(hass, "Teeth", recurrence_frequency="daily")
    await remove_item(hass, "Teeth")
    await advance_days(hass, freezer, entry)
    assert await get_names(hass) == []


async def test_removing_completed_instance_keeps_repeating(
    hass: HomeAssistant, entry: MockConfigEntry, freezer: FrozenDateTimeFactory
) -> None:
    """Test removing a completed instance."""
    await create_task(hass, "Teeth", recurrence_frequency="daily")
    await check(hass, "Teeth")
    await remove_item(hass, "Teeth")
    await entry.runtime_data.async_refresh()
    assert await get_names(hass) == []
    await advance_days(hass, freezer, entry)
    assert await get_names(hass) == ["Teeth"]


@pytest.mark.parametrize("frequency", ["one_time", "specific_days"])
async def test_task_that_never_repeats_is_listed(
    hass: HomeAssistant, entry: MockConfigEntry, frequency: str
) -> None:
    """Test tasks with a frequency that creates no instances."""
    await create_task(hass, "Teeth", recurrence_frequency=frequency)
    assert await get_names(hass) == ["Teeth"]


@pytest.mark.parametrize(
    ("data", "days_until_first"),
    [
        pytest.param({}, 0, id="day_of_creation"),
        pytest.param({"due_date": "2027-01-01"}, 2, id="day_of_due_date"),
    ],
)
async def test_weekly(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
    data: dict[str, str],
    days_until_first: int,
) -> None:
    """Test weekly tasks repeat on the weekday they start."""
    await create_task(hass, "Trash", recurrence_frequency="weekly", **data)
    await advance_days(hass, freezer, entry, days_until_first)
    await check(hass, "Trash")
    await remove_item(hass, "Trash")

    await advance_days(hass, freezer, entry, 6)
    assert await get_names(hass) == []
    await advance_days(hass, freezer, entry)
    assert await get_names(hass) == ["Trash"]


async def test_get_task_by_template(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    """Test a card for a repeating task gets the instance of today."""
    await create_task(hass, "Teeth", recurrence_frequency="daily")
    [template] = [
        task
        for task in entry.runtime_data.store.get_all_task_metadata()
        if task.repeats
    ]
    response = await hass.services.async_call(
        DOMAIN,
        "get_task",
        {"task_uid": template.uid},
        blocking=True,
        return_response=True,
    )
    assert response["uid"] == f"{template.uid}_{TODAY}"
