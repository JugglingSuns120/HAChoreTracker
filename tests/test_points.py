"""Test how points are paid out."""

from custom_components.chore_tracker.const import DOMAIN
from custom_components.chore_tracker.models import TaskMetadata
from pytest_homeassistant.common import MockConfigEntry

from homeassistant.core import HomeAssistant

from . import PERSON, check, create_daily_task, create_task, get_items, uncheck  # noqa: TID251


def get_points(entry: MockConfigEntry) -> int:
    """Get the total points of the person."""
    return entry.runtime_data.get_person_profile(PERSON).total_points


async def test_chore(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    """Test a chore pays once, and unchecking it takes the points back."""
    await create_task(hass, "Dishes")
    for _ in range(2):
        await check(hass, "Dishes")
        assert get_points(entry) == 5
        await check(hass, "Dishes")
        assert get_points(entry) == 5
        await uncheck(hass, "Dishes")
        assert get_points(entry) == 0

    await hass.config_entries.async_reload(entry.entry_id)
    [item] = await get_items(hass)
    assert item["status"] == "needs_action"


async def test_daily_tasks_pay_together(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    """Test daily tasks all pay once the day is complete."""
    await create_daily_task(hass, "Teeth")
    await create_daily_task(hass, "Bed", points=7)
    await check(hass, "Teeth")
    assert get_points(entry) == 0
    await check(hass, "Bed")
    assert get_points(entry) == 12
    await uncheck(hass, "Teeth")
    assert get_points(entry) == 0
    await check(hass, "Teeth")
    assert get_points(entry) == 12


async def test_unpaid_completion_survives_reload(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    """Test a completed daily task that did not pay yet stays completed."""
    await create_daily_task(hass, "Teeth")
    await create_daily_task(hass, "Bed", points=7)
    await check(hass, "Teeth")
    await hass.config_entries.async_reload(entry.entry_id)
    await check(hass, "Bed")
    assert get_points(entry) == 12


async def test_undated_daily_task(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    """Test a daily task without a date counts for the day it is completed."""
    await create_task(hass, "Anytime", points=3, task_type="daily_task")
    await create_daily_task(hass, "Teeth")
    await check(hass, "Anytime")
    assert get_points(entry) == 0
    await check(hass, "Teeth")
    assert get_points(entry) == 8


async def test_days_are_independent(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    """Test an incomplete day does not pay when another day is completed."""
    await create_daily_task(hass, "Teeth yesterday", due_date="2026-12-29")
    await create_daily_task(hass, "Bed yesterday", due_date="2026-12-29")
    await create_daily_task(hass, "Teeth")
    await check(hass, "Teeth yesterday")
    await check(hass, "Teeth")
    assert get_points(entry) == 5


async def test_points_can_not_be_farmed(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    """Test points that could not be taken back are not paid again."""
    await create_task(hass, "Dishes")
    await check(hass, "Dishes")
    await hass.services.async_call(
        DOMAIN, "adjust_points", {"person": PERSON, "amount": -5}, blocking=True
    )
    await uncheck(hass, "Dishes")
    await check(hass, "Dishes")
    assert get_points(entry) == 0


async def test_data_from_older_versions(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    """Test a task paid out before payouts were stored can be unchecked."""
    store = entry.runtime_data.store
    await store.async_add_task_metadata(
        TaskMetadata.from_dict(
            {
                "uid": "old",
                "name": "Old",
                "task_type": "chore",
                "points": 5,
                "assigned_to_person": PERSON,
                "created_at": "2026-01-01T00:00:00",
                "completed_at": "2026-01-02T00:00:00",
            }
        )
    )
    await hass.services.async_call(
        DOMAIN, "adjust_points", {"person": PERSON, "amount": 5}, blocking=True
    )
    await hass.config_entries.async_reload(entry.entry_id)
    await uncheck(hass, "Old")
    assert get_points(entry) == 0
