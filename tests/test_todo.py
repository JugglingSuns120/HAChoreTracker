"""Test the to-do list."""

from custom_components.chore_tracker.const import DOMAIN
import pytest
from pytest_homeassistant.common import MockConfigEntry

from homeassistant.core import HomeAssistant

from . import PERSON, TODO_ENTITY, create_task, get_items, update_item  # noqa: TID251


async def test_person_attribute(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    """Test the attribute the cards use to find tracked people."""
    assert hass.states.get(TODO_ENTITY).attributes["person_entity_id"] == PERSON


async def test_add_item(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    """Test adding an item from the to-do list."""
    await hass.services.async_call(
        "todo", "add_item", {"entity_id": TODO_ENTITY, "item": "Dishes"}, blocking=True
    )
    [item] = await get_items(hass)
    assert item["summary"] == "Dishes"
    assert item["uid"]


async def test_details_survive_reload(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    """Test due dates and descriptions are stored."""
    await create_task(hass, "Dishes", due_date="2027-01-01")
    await update_item(hass, "Dishes", due_date="2027-01-05", description="Use soap")
    await hass.config_entries.async_reload(entry.entry_id)
    [item] = await get_items(hass)
    assert item["due"] == "2027-01-05"
    assert item["description"] == "Use soap"

    await update_item(hass, "Dishes", due_date=None)
    await hass.config_entries.async_reload(entry.entry_id)
    [item] = await get_items(hass)
    assert "due" not in item


@pytest.mark.parametrize(
    ("data", "task_type"),
    [
        pytest.param({}, "chore", id="default"),
        pytest.param({"task_type": "chore"}, "chore", id="chore"),
        pytest.param({"task_type": "daily_task"}, "daily_task", id="daily_task"),
        pytest.param({"task_type": "reward_goal"}, "reward_goal", id="reward_goal"),
    ],
)
async def test_assign_task_type(
    hass: HomeAssistant, entry: MockConfigEntry, data: dict[str, str], task_type: str
) -> None:
    """Test the type of assigned tasks."""
    await hass.services.async_call(
        DOMAIN,
        "assign_chore",
        {"name": "Dishes", "points": 5, "person": PERSON, **data},
        blocking=True,
    )
    response = await hass.services.async_call(
        DOMAIN, "get_all_tasks", {}, blocking=True, return_response=True
    )
    assert [task["task_type"] for task in response["tasks"]] == [task_type]
