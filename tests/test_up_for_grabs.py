"""Test tasks that are up for grabs."""

from datetime import timedelta
from typing import Any

from custom_components.chore_tracker.const import CONF_PERSONS, DOMAIN
from freezegun.api import FrozenDateTimeFactory
import pytest
from pytest_homeassistant.common import MockConfigEntry

from homeassistant.core import Context, HomeAssistant
from homeassistant.exceptions import ServiceValidationError

from . import (  # noqa: TID251
    PERSON,
    TODO_ENTITY,
    check,
    create_daily_task,
    create_task,
    get_items,
    get_names,
)


async def get_response(hass: HomeAssistant, service: str) -> list[dict[str, Any]]:
    """Get the tasks an action responds with."""
    response = await hass.services.async_call(
        DOMAIN, service, {}, blocking=True, return_response=True
    )
    return response["tasks"]


async def claim(
    hass: HomeAssistant, uid: str, person: str = PERSON, context: Context | None = None
) -> None:
    """Claim a task."""
    await hass.services.async_call(
        DOMAIN,
        "claim_task",
        {"task_uid": uid, "person": person},
        blocking=True,
        context=context,
    )


@pytest.mark.parametrize(
    ("service", "data"),
    [
        pytest.param("create_task", {}, id="create_without_person"),
        pytest.param("assign_chore", {"person": None}, id="assign_blank"),
        pytest.param(
            "assign_chore", {"person": PERSON, "up_for_grabs": True}, id="both"
        ),
    ],
)
async def test_claim(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    kid_context: Context,
    service: str,
    data: dict[str, Any],
) -> None:
    """Test a task belongs to nobody until it is claimed."""
    await hass.services.async_call(
        DOMAIN,
        service,
        {"name": "Car", "points": 5, "task_type": "chore", **data},
        blocking=True,
    )
    await hass.async_block_till_done()
    assert await get_names(hass) == []
    assert hass.states.get(TODO_ENTITY).attributes["up_for_grabs"] == ["Car"]
    [task] = await get_response(hass, "get_up_for_grabs_tasks")
    assert task["assigned_to_person"] is None

    with pytest.raises(ServiceValidationError, match="profile"):
        await claim(hass, task["uid"], "person.nobody")
    await claim(hass, task["uid"], context=kid_context)
    [item] = await get_items(hass)
    assert "grabs" not in item["description"]
    assert await get_response(hass, "get_up_for_grabs_tasks") == []
    [definition] = await get_response(hass, "get_task_definitions")
    assert definition["assigned_to_person"] == PERSON
    with pytest.raises(ServiceValidationError, match="not up for grabs"):
        await claim(hass, task["uid"])

    await check(hass, "Car")
    assert entry.runtime_data.get_person_profile(PERSON).total_points == 5


async def test_repeating(
    hass: HomeAssistant, entry: MockConfigEntry, freezer: FrozenDateTimeFactory
) -> None:
    """Test each day is claimed separately."""
    await create_task(hass, "Dog", person=None, recurrence_frequency="daily")
    [definition] = await get_response(hass, "get_task_definitions")
    assert definition["claimed_by"] is None
    with pytest.raises(ServiceValidationError, match="at the moment"):
        await claim(hass, definition["uid"])

    [task] = await get_response(hass, "get_up_for_grabs_tasks")
    await claim(hass, task["uid"])
    assert await get_names(hass) == ["Dog"]
    [definition] = await get_response(hass, "get_task_definitions")
    assert definition["claimed_by"] == PERSON
    assert definition["assigned_to_person"] is None

    freezer.tick(timedelta(days=1))
    await entry.runtime_data.async_refresh()
    assert await get_names(hass) == []
    [new_task] = await get_response(hass, "get_up_for_grabs_tasks")
    assert new_task["uid"] != task["uid"]


async def test_unclaimed_daily_task_does_not_block_points(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    """Test a day can be completed while a task is up for grabs."""
    await create_daily_task(hass, "Dog", person=None)
    await create_daily_task(hass, "Teeth")
    await check(hass, "Teeth")
    assert entry.runtime_data.get_person_profile(PERSON).total_points == 5


async def test_edit(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    """Test putting a task up for grabs and assigning it again."""
    await create_task(hass, "Car")
    [task] = await get_response(hass, "get_task_definitions")

    async def update(**data: Any) -> None:
        await hass.services.async_call(
            DOMAIN, "update_task", {"task_uid": task["uid"], **data}, blocking=True
        )

    for data in ({"person": None}, {"up_for_grabs": True}):
        await update(**data)
        assert await get_names(hass) == []
        [open_task] = await get_response(hass, "get_up_for_grabs_tasks")
        assert open_task["uid"] == task["uid"]
        with pytest.raises(ServiceValidationError, match="Select the person"):
            await update(up_for_grabs=False)
        await update(person=PERSON)
        assert await get_names(hass) == ["Car"]
        assert await get_response(hass, "get_up_for_grabs_tasks") == []


async def test_stored_with_person(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """Test tasks from when up-for-grabs tasks still had a person."""
    task = {
        "task_type": "chore",
        "points": 5,
        "assigned_to_person": PERSON,
        "up_for_grabs": True,
        "created_at": "2026-12-29T12:00:00+00:00",
    }
    hass.states.async_set(PERSON, "home", {"friendly_name": "Kid"})
    entry = MockConfigEntry(domain=DOMAIN, options={CONF_PERSONS: [PERSON]})
    hass_storage[f"{DOMAIN}.{entry.entry_id}"] = {
        "version": 1,
        "minor_version": 1,
        "data": {
            "persons": {},
            "rewards": {},
            "reward_claims": {},
            "task_metadata": {
                "open": {**task, "uid": "open", "name": "Open"},
                "done": {
                    **task,
                    "uid": "done",
                    "name": "Done",
                    "completed_at": "2026-12-29T13:00:00+00:00",
                },
            },
        },
    }
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert await get_names(hass) == ["Done"]
    [open_task] = await get_response(hass, "get_up_for_grabs_tasks")
    assert open_task["summary"] == "Open"
