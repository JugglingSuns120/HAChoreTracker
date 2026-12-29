"""Test managing tasks and rewards, as the dashboard for admins does."""

from datetime import timedelta
from typing import Any

from custom_components.chore_tracker.const import CONF_PERSONS, DOMAIN
from freezegun.api import FrozenDateTimeFactory
import pytest
from pytest_homeassistant.common import MockConfigEntry

from homeassistant.components.frontend import async_panel_exists
from homeassistant.core import Context, HomeAssistant
from homeassistant.exceptions import ServiceValidationError, Unauthorized

from . import (  # noqa: TID251
    PERSON,
    check,
    create_daily_task,
    create_task,
    get_items,
    get_names,
)

SIBLING = "person.sibling"


async def call(hass: HomeAssistant, service: str, **data: Any) -> None:
    """Call an action of the integration."""
    await hass.services.async_call(DOMAIN, service, data, blocking=True)


async def get_tasks(hass: HomeAssistant) -> list[dict[str, Any]]:
    """Get the tasks the dashboard shows."""
    response = await hass.services.async_call(
        DOMAIN, "get_task_definitions", {}, blocking=True, return_response=True
    )
    return response["tasks"]


async def next_day(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, entry: MockConfigEntry
) -> None:
    """Move to the next day."""
    freezer.tick(timedelta(days=1))
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()


async def test_panel(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    """Test the page is only there while the integration is loaded."""
    assert async_panel_exists(hass, "chore-tracker")
    await hass.config_entries.async_reload(entry.entry_id)
    assert async_panel_exists(hass, "chore-tracker")
    await hass.config_entries.async_unload(entry.entry_id)
    assert not async_panel_exists(hass, "chore-tracker")


@pytest.mark.parametrize(
    ("service", "data"),
    [
        ("update_task", {"task_uid": "x"}),
        ("delete_task", {"task_uid": "x"}),
        ("update_reward", {"reward_uid": "x"}),
        ("delete_reward", {"reward_uid": "x"}),
    ],
)
async def test_requires_admin_and_existing_item(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    kid_context: Context,
    service: str,
    data: dict[str, str],
) -> None:
    """Test who can manage, and unknown items."""
    with pytest.raises(Unauthorized):
        await hass.services.async_call(
            DOMAIN, service, data, blocking=True, context=kid_context
        )
    with pytest.raises(ServiceValidationError, match="not found"):
        await hass.services.async_call(DOMAIN, service, data, blocking=True)


async def test_definitions(
    hass: HomeAssistant, entry: MockConfigEntry, freezer: FrozenDateTimeFactory
) -> None:
    """Test a repeating task is one definition, however many days it has."""
    await create_task(hass, "Teeth", recurrence_frequency="daily")
    await create_task(hass, "Dishes")
    await check(hass, "Teeth")
    teeth, dishes = await get_tasks(hass)
    assert (teeth["repeats"], teeth["status"]) == (True, "completed")
    assert (dishes["repeats"], dishes["status"]) == (False, "needs_action")

    await next_day(hass, freezer, entry)
    teeth, _ = await get_tasks(hass)
    assert (teeth["last_instance"], teeth["status"]) == ("2026-12-31", "needs_action")


async def test_edit_repeating_task(
    hass: HomeAssistant, entry: MockConfigEntry, freezer: FrozenDateTimeFactory
) -> None:
    """Test changes apply to the open copy and to later days."""
    await create_task(hass, "Teeth", recurrence_frequency="daily")
    [task] = await get_tasks(hass)
    await call(
        hass,
        "update_task",
        task_uid=task["uid"],
        name="Floss",
        points=8,
        description="Slowly",
    )
    for _ in range(2):
        [item] = await get_items(hass)
        assert (item["summary"], item["description"]) == ("Floss", "Slowly")
        await next_day(hass, freezer, entry)
    await check(hass, "Floss")
    assert entry.runtime_data.get_person_profile(PERSON).total_points == 8


async def test_edit_keeps_completed_day(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    """Test the completed copy of today is history."""
    await create_task(hass, "Teeth", recurrence_frequency="daily")
    await check(hass, "Teeth")
    [task] = await get_tasks(hass)
    await call(hass, "update_task", task_uid=task["uid"], name="Floss")
    assert await get_names(hass) == ["Teeth"]


async def test_edit_schedule(
    hass: HomeAssistant, entry: MockConfigEntry, freezer: FrozenDateTimeFactory
) -> None:
    """Test a one-time task can start repeating, and change days."""
    await create_task(hass, "Trash")
    [task] = await get_tasks(hass)
    uid = task["uid"]
    # Tomorrow is a Thursday
    await call(
        hass,
        "update_task",
        task_uid=uid,
        recurrence_frequency="specific_days",
        recurrence_days_of_week=[3],
    )
    assert await get_names(hass) == []
    await next_day(hass, freezer, entry)
    assert await get_names(hass) == ["Trash"]

    for data in (
        {"recurrence_frequency": "one_time"},
        {"recurrence_frequency": "specific_days"},
        {"recurrence_days_of_week": [1]},
    ):
        with pytest.raises(ServiceValidationError):
            await call(hass, "update_task", task_uid=uid, **data)


async def test_reassign(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    """Test moving a repeating task to someone else."""
    hass.states.async_set(SIBLING, "home", {"friendly_name": "Sibling"})
    hass.config_entries.async_update_entry(
        entry, options={CONF_PERSONS: [PERSON, SIBLING]}
    )
    await hass.async_block_till_done()
    await create_task(hass, "Teeth", recurrence_frequency="daily")
    [task] = await get_tasks(hass)
    with pytest.raises(ServiceValidationError):
        await call(hass, "update_task", task_uid=task["uid"], person="person.nobody")
    await call(hass, "update_task", task_uid=task["uid"], person=SIBLING)
    assert await get_names(hass) == []
    [item] = entry.runtime_data.get_person_tasks(SIBLING)
    assert item.summary == "Teeth"


async def test_delete_repeating_task(
    hass: HomeAssistant, entry: MockConfigEntry, freezer: FrozenDateTimeFactory
) -> None:
    """Test no open copy is left, which would also hold back the points."""
    await create_daily_task(hass, "Teeth", recurrence_frequency="daily")
    await next_day(hass, freezer, entry)
    await create_daily_task(hass, "Bed", due_date="2026-12-31")
    teeth, _ = await get_tasks(hass)
    await call(hass, "delete_task", task_uid=teeth["uid"])
    assert await get_names(hass) == ["Bed"]
    await check(hass, "Bed")
    assert entry.runtime_data.get_person_profile(PERSON).total_points == 5


@pytest.mark.parametrize("stored_by_older_version", [False, True])
@pytest.mark.parametrize(
    ("service", "available"), [("approve_reward", 30), ("deny_reward", 50)]
)
async def test_change_reward_with_pending_claim(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    service: str,
    available: int,
    stored_by_older_version: bool,
) -> None:
    """Test a claim keeps its cost, and the reward can go once it is settled."""
    store = entry.runtime_data.store
    await call(hass, "create_reward", name="Ice cream", point_cost=20)
    await call(hass, "adjust_points", person=PERSON, amount=50)
    [reward] = store.get_all_rewards()
    await call(hass, "claim_reward", reward_uid=reward.uid, person=PERSON)
    [claim] = store.get_all_reward_claims()
    if stored_by_older_version:
        claim.reward_name = claim.point_cost = None
        await store.async_update_reward_claim(claim)

    await call(hass, "update_reward", reward_uid=reward.uid, name="Cake", point_cost=45)
    with pytest.raises(ServiceValidationError, match="pending"):
        await call(hass, "delete_reward", reward_uid=reward.uid)

    await call(hass, service, claim_uid=claim.uid)
    profile = entry.runtime_data.get_person_profile(PERSON)
    assert profile.points_pending_approval == 0
    assert profile.total_points - profile.points_spent == available

    await call(hass, "delete_reward", reward_uid=reward.uid)
    assert store.get_all_rewards() == []
    names = [claim.reward_name for claim in store.get_all_reward_claims()]
    assert names == ["Ice cream"] * (service == "approve_reward")
