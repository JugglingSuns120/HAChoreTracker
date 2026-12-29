"""Test that missed copies of repeating tasks do not pile up."""

from datetime import date, timedelta
from typing import Any

from custom_components.chore_tracker.models import TaskMetadata
from freezegun.api import FrozenDateTimeFactory
import pytest
from pytest_homeassistant.common import MockConfigEntry

from homeassistant.core import HomeAssistant

from . import PERSON, TODAY, create_task, get_items, get_names, remove_item  # noqa: TID251


def old_task(uid: str, recurrence: dict[str, Any] | None = None) -> TaskMetadata:
    """Return a task as version 0.1.0 stored it."""
    return TaskMetadata.from_dict(
        {
            "uid": uid,
            "name": "Teeth",
            "task_type": "daily_task",
            "points": 1,
            "recurrence": recurrence,
            "assigned_to_person": PERSON,
            "created_at": "2026-12-01T00:00:00",
            "completed_at": None,
        }
    )


@pytest.mark.parametrize(
    ("recurrence", "days_ago"),
    [
        pytest.param({"frequency": "daily"}, [2, 1, 0], id="daily_upgraded_today"),
        pytest.param({"frequency": "daily"}, [3, 2, 1], id="daily_upgraded_later"),
        pytest.param({"frequency": "weekly"}, [16, 9, 2], id="weekly"),
        pytest.param(
            {"frequency": "specific_days", "days_of_week": [0]},
            [16, 9, 2],
            id="specific_days",
        ),
        pytest.param(
            {"frequency": "daily", "end_date": "2026-12-28"}, [4, 3, 2], id="ended"
        ),
    ],
)
async def test_pile_from_older_version_is_cleared(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    recurrence: dict[str, Any],
    days_ago: list[int],
) -> None:
    """Test only one open copy is left after upgrading from 0.1.0."""
    store = entry.runtime_data.store
    await store.async_add_task_metadata(old_task("old", recurrence))
    for days in days_ago:
        day = date.fromisoformat(TODAY) - timedelta(days=days)
        await store.async_add_task_metadata(old_task(f"old_{day}"))

    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert await get_names(hass) == ["Teeth"]


async def test_missed_copies_stay_gone_when_series_is_removed(
    hass: HomeAssistant, entry: MockConfigEntry, freezer: FrozenDateTimeFactory
) -> None:
    """Test ending a series does not bring back the days that were missed."""
    await create_task(hass, "Teeth", recurrence_frequency="daily")
    for _ in range(3):
        freezer.tick(timedelta(days=1))
        await entry.runtime_data.async_refresh()
    [item] = await get_items(hass)
    await remove_item(hass, item["uid"])
    await hass.config_entries.async_reload(entry.entry_id)
    assert await get_names(hass) == []
