"""Tests for the Chore Tracker integration."""

from typing import Any

from custom_components.chore_tracker.const import DOMAIN

from homeassistant.core import Context, HomeAssistant

PERSON = "person.kid"
TODO_ENTITY = "todo.kid_tasks_and_chores"
TODAY = "2026-12-30"  # A Wednesday


async def create_task(hass: HomeAssistant, name: str, **data: Any) -> None:
    """Create a chore worth 5 points."""
    await hass.services.async_call(
        DOMAIN,
        "create_task",
        {"name": name, "points": 5, "person": PERSON, "task_type": "chore", **data},
        blocking=True,
    )


async def create_daily_task(hass: HomeAssistant, name: str, **data: Any) -> None:
    """Create a daily task for today."""
    await create_task(
        hass, name, **{"task_type": "daily_task", "due_date": TODAY, **data}
    )


async def update_item(
    hass: HomeAssistant, item: str, context: Context | None = None, **data: Any
) -> None:
    """Update an item of the to-do list."""
    await hass.services.async_call(
        "todo",
        "update_item",
        {"entity_id": TODO_ENTITY, "item": item, **data},
        blocking=True,
        context=context,
    )


async def check(hass: HomeAssistant, item: str) -> None:
    """Check off an item."""
    await update_item(hass, item, status="completed")


async def uncheck(hass: HomeAssistant, item: str) -> None:
    """Uncheck an item."""
    await update_item(hass, item, status="needs_action")


async def remove_item(hass: HomeAssistant, item: str) -> None:
    """Remove an item from the to-do list."""
    await hass.services.async_call(
        "todo",
        "remove_item",
        {"entity_id": TODO_ENTITY, "item": [item]},
        blocking=True,
    )


async def get_items(hass: HomeAssistant) -> list[dict[str, Any]]:
    """Get all items of the to-do list, sorted by name."""
    response = await hass.services.async_call(
        "todo",
        "get_items",
        {"entity_id": TODO_ENTITY, "status": ["needs_action", "completed"]},
        blocking=True,
        return_response=True,
    )
    return sorted(response[TODO_ENTITY]["items"], key=lambda item: item["summary"])


async def get_names(hass: HomeAssistant) -> list[str]:
    """Get the names of all items of the to-do list."""
    return [item["summary"] for item in await get_items(hass)]
