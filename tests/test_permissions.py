"""Test what users who are not admins can do."""

from typing import Any

from custom_components.chore_tracker.const import DOMAIN
import pytest
from pytest_homeassistant.common import MockConfigEntry

from homeassistant.core import Context, HomeAssistant
from homeassistant.exceptions import Unauthorized

from . import PERSON, TODO_ENTITY, check, create_task, get_items, update_item  # noqa: TID251

TASK = {"name": "New", "points": 5, "person": PERSON}
ITEM = {"entity_id": TODO_ENTITY, "item": "Dishes"}


@pytest.mark.parametrize(
    ("domain", "service", "data"),
    [
        pytest.param(DOMAIN, "assign_chore", TASK, id="assign"),
        pytest.param(
            DOMAIN, "create_task", {**TASK, "task_type": "chore"}, id="create"
        ),
        pytest.param("todo", "add_item", {**ITEM, "item": "New"}, id="add_item"),
        pytest.param("todo", "remove_item", ITEM, id="remove"),
        pytest.param(
            "todo",
            "remove_completed_items",
            {"entity_id": TODO_ENTITY},
            id="remove_completed",
        ),
        pytest.param("todo", "update_item", {**ITEM, "rename": "New"}, id="rename"),
        pytest.param(
            "todo", "update_item", {**ITEM, "due_date": "2027-03-01"}, id="set_due"
        ),
        pytest.param("todo", "update_item", {**ITEM, "due_date": None}, id="clear_due"),
        pytest.param(
            "todo", "update_item", {**ITEM, "description": "New"}, id="describe"
        ),
        pytest.param(
            "todo",
            "update_item",
            {**ITEM, "status": "needs_action", "rename": "New"},
            id="uncheck_and_rename",
        ),
    ],
)
async def test_changing_tasks_requires_admin(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    admin_context: Context,
    kid_context: Context,
    domain: str,
    service: str,
    data: dict[str, Any],
) -> None:
    """Test only admins can create, edit and remove tasks."""
    await create_task(hass, "Dishes", due_date="2027-01-01")
    await check(hass, "Dishes")
    items = await get_items(hass)

    with pytest.raises(Unauthorized):
        await hass.services.async_call(
            domain, service, data, blocking=True, context=kid_context
        )
    assert await get_items(hass) == items

    await hass.services.async_call(
        domain, service, data, blocking=True, context=admin_context
    )
    assert await get_items(hass) != items


@pytest.mark.parametrize(
    "data",
    [
        pytest.param({}, id="generated_description"),
        pytest.param({"description": "Use soap"}, id="own_description"),
    ],
)
async def test_everyone_can_check_and_uncheck(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    kid_context: Context,
    data: dict[str, str],
) -> None:
    """Test checking items like the frontend does, which sends every field."""
    await create_task(hass, "Dishes", due_date="2027-01-01", **data)
    [item] = await get_items(hass)
    for status in ("completed", "needs_action"):
        await update_item(
            hass,
            item["uid"],
            kid_context,
            rename=item["summary"],
            due_date=item["due"],
            description=item["description"],
            status=status,
        )
        assert await get_items(hass) == [{**item, "status": status}]


async def test_everyone_can_claim_tasks(
    hass: HomeAssistant, entry: MockConfigEntry, kid_context: Context
) -> None:
    """Test claiming a task that is up for grabs."""
    await hass.services.async_call(
        DOMAIN, "assign_chore", {**TASK, "up_for_grabs": True}, blocking=True
    )
    [item] = await get_items(hass)
    await hass.services.async_call(
        DOMAIN,
        "claim_task",
        {"task_uid": item["uid"], "person": PERSON},
        blocking=True,
        context=kid_context,
    )
    assert not entry.runtime_data.store.get_task_metadata(item["uid"]).up_for_grabs


@pytest.mark.parametrize(
    ("service", "data", "claims_left"),
    [
        pytest.param("approve_reward", {"approver": PERSON}, 1, id="approve"),
        pytest.param("deny_reward", {}, 0, id="deny"),
    ],
)
async def test_rewards(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    admin_context: Context,
    kid_context: Context,
    service: str,
    data: dict[str, str],
    claims_left: int,
) -> None:
    """Test everyone can claim rewards, and only admins can do the rest."""
    store = entry.runtime_data.store
    reward = {"name": "Ice cream", "point_cost": 20, "person": PERSON}
    points = {"person": PERSON, "amount": 50}

    for admin_service, service_data in (
        ("create_reward", reward),
        ("adjust_points", points),
    ):
        with pytest.raises(Unauthorized):
            await hass.services.async_call(
                DOMAIN, admin_service, service_data, blocking=True, context=kid_context
            )
        await hass.services.async_call(
            DOMAIN, admin_service, service_data, blocking=True, context=admin_context
        )

    [stored_reward] = store.get_all_rewards()
    await hass.services.async_call(
        DOMAIN,
        "claim_reward",
        {"reward_uid": stored_reward.uid, "person": PERSON},
        blocking=True,
        context=kid_context,
    )

    [claim] = store.get_pending_reward_claims()
    data = {"claim_uid": claim.uid, **data}
    with pytest.raises(Unauthorized):
        await hass.services.async_call(
            DOMAIN, service, data, blocking=True, context=kid_context
        )
    await hass.services.async_call(
        DOMAIN, service, data, blocking=True, context=admin_context
    )
    assert store.get_pending_reward_claims() == []
    assert len(store.get_all_reward_claims()) == claims_left
