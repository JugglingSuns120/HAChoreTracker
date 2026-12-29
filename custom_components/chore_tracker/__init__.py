"""The Chore Tracker integration."""

from __future__ import annotations

import logging
import uuid
from typing import Any

import voluptuous as vol

from homeassistant.components.todo import TodoItem, TodoItemStatus
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, ServiceCall, SupportsResponse
from homeassistant.exceptions import ConfigEntryNotReady, ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.service import async_register_admin_service
from homeassistant.util import dt as dt_util

from .const import (
    ATTR_AMOUNT,
    ATTR_APPROVER,
    ATTR_ASSIGNED_BY,
    ATTR_AVAILABLE,
    ATTR_AVAILABLE_ONLY,
    ATTR_CLAIM_UID,
    ATTR_CREATED_BY,
    ATTR_DATE,
    ATTR_DESCRIPTION,
    ATTR_DUE_DATE,
    ATTR_INCLUDE_COMPLETED,
    ATTR_NAME,
    ATTR_PENDING_ONLY,
    ATTR_PERSON,
    ATTR_POINT_COST,
    ATTR_POINTS,
    ATTR_RECURRENCE_DAYS_OF_WEEK,
    ATTR_RECURRENCE_END_DATE,
    ATTR_RECURRENCE_FREQUENCY,
    ATTR_REPEATABLE,
    ATTR_REWARD_UID,
    ATTR_START_DATE,
    ATTR_STATUS,
    ATTR_TASK_TYPE,
    ATTR_TASK_UID,
    ATTR_UP_FOR_GRABS,
    CONF_PERSONS,
    DOMAIN,
    SERVICE_ADJUST_POINTS,
    SERVICE_APPROVE_REWARD,
    SERVICE_ASSIGN_CHORE,
    SERVICE_CLAIM_REWARD,
    SERVICE_CLAIM_TASK,
    SERVICE_CREATE_REWARD,
    SERVICE_CREATE_TASK,
    SERVICE_DELETE_REWARD,
    SERVICE_DELETE_TASK,
    SERVICE_DENY_REWARD,
    SERVICE_GET_DAILY_VIEW,
    SERVICE_GET_PERSON_SUMMARY,
    SERVICE_GET_REWARDS,
    SERVICE_GET_REWARD_CLAIMS,
    SERVICE_GET_TASK,
    SERVICE_GET_ALL_TASKS,
    SERVICE_GET_UP_FOR_GRABS_TASKS,
    SERVICE_GET_TASK_DEFINITIONS,
    SERVICE_GET_WEEKLY_VIEW,
    SERVICE_UPDATE_REWARD,
    SERVICE_UPDATE_TASK,
    RecurrenceFrequency,
    TaskType,
)
from .frontend import async_register_frontend, async_register_panel, async_remove_panel
from .coordinator import ChoreTrackerCoordinator
from .models import RecurrencePattern
from .store import ChoreTrackerStore

_LOGGER = logging.getLogger(__name__)

PLATFORMS = [Platform.TODO, Platform.SENSOR]

type ChoreTrackerConfigEntry = ConfigEntry[ChoreTrackerCoordinator]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

# Service schemas
ASSIGN_CHORE_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_NAME): cv.string,
        vol.Required(ATTR_POINTS): vol.All(vol.Coerce(int), vol.Range(min=1)),
        vol.Optional(ATTR_PERSON): vol.Any(None, cv.entity_id),
        vol.Optional(ATTR_TASK_TYPE, default=TaskType.CHORE.value): vol.In(
            [e.value for e in TaskType]
        ),
        vol.Optional(ATTR_ASSIGNED_BY): cv.entity_id,
        vol.Optional(ATTR_DUE_DATE): cv.date,
        vol.Optional(ATTR_DESCRIPTION): cv.string,
        vol.Optional(ATTR_UP_FOR_GRABS, default=False): cv.boolean,
        vol.Optional(ATTR_RECURRENCE_FREQUENCY): vol.In(
            [e.value for e in RecurrenceFrequency]
        ),
        vol.Optional(ATTR_RECURRENCE_DAYS_OF_WEEK): vol.All(
            cv.ensure_list, [vol.In(range(7))]
        ),
        vol.Optional(ATTR_RECURRENCE_END_DATE): cv.date,
    }
)

CREATE_TASK_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_NAME): cv.string,
        vol.Required(ATTR_POINTS): vol.All(vol.Coerce(int), vol.Range(min=1)),
        vol.Optional(ATTR_PERSON): vol.Any(None, cv.entity_id),
        vol.Required(ATTR_TASK_TYPE): vol.In([e.value for e in TaskType]),
        vol.Optional(ATTR_DUE_DATE): cv.date,
        vol.Optional(ATTR_DESCRIPTION): cv.string,
        vol.Optional(ATTR_RECURRENCE_FREQUENCY): vol.In(
            [e.value for e in RecurrenceFrequency]
        ),
        vol.Optional(ATTR_RECURRENCE_DAYS_OF_WEEK): vol.All(
            cv.ensure_list, [vol.In(range(7))]
        ),
        vol.Optional(ATTR_RECURRENCE_END_DATE): cv.date,
    }
)

UPDATE_TASK_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_TASK_UID): cv.string,
        vol.Optional(ATTR_NAME): cv.string,
        vol.Optional(ATTR_POINTS): vol.All(vol.Coerce(int), vol.Range(min=1)),
        vol.Optional(ATTR_PERSON): vol.Any(None, cv.entity_id),
        vol.Optional(ATTR_TASK_TYPE): vol.In([e.value for e in TaskType]),
        vol.Optional(ATTR_DUE_DATE): vol.Any(None, cv.date),
        vol.Optional(ATTR_DESCRIPTION): cv.string,
        vol.Optional(ATTR_UP_FOR_GRABS): cv.boolean,
        vol.Optional(ATTR_RECURRENCE_FREQUENCY): vol.In(
            [e.value for e in RecurrenceFrequency]
        ),
        vol.Optional(ATTR_RECURRENCE_DAYS_OF_WEEK): vol.All(
            cv.ensure_list, [vol.In(range(7))]
        ),
        vol.Optional(ATTR_RECURRENCE_END_DATE): cv.date,
    }
)

DELETE_TASK_SCHEMA = vol.Schema({vol.Required(ATTR_TASK_UID): cv.string})

GET_TASK_DEFINITIONS_SCHEMA = vol.Schema({})

UPDATE_REWARD_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_REWARD_UID): cv.string,
        vol.Optional(ATTR_NAME): cv.string,
        vol.Optional(ATTR_POINT_COST): vol.All(vol.Coerce(int), vol.Range(min=1)),
        vol.Optional(ATTR_DESCRIPTION): cv.string,
        vol.Optional(ATTR_REPEATABLE): cv.boolean,
        vol.Optional(ATTR_AVAILABLE): cv.boolean,
    }
)

DELETE_REWARD_SCHEMA = vol.Schema({vol.Required(ATTR_REWARD_UID): cv.string})

CREATE_REWARD_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_NAME): cv.string,
        vol.Required(ATTR_POINT_COST): vol.All(vol.Coerce(int), vol.Range(min=1)),
        vol.Optional(ATTR_PERSON): cv.entity_id,  # creator
        vol.Optional(ATTR_DESCRIPTION, default=""): cv.string,
        vol.Optional(ATTR_REPEATABLE, default=True): cv.boolean,
    }
)

CLAIM_REWARD_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_REWARD_UID): cv.string,
        vol.Required(ATTR_PERSON): cv.entity_id,
    }
)

APPROVE_REWARD_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_CLAIM_UID): cv.string,
        vol.Optional(ATTR_APPROVER): cv.entity_id,
    }
)

DENY_REWARD_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_CLAIM_UID): cv.string,
    }
)

ADJUST_POINTS_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_PERSON): cv.entity_id,
        vol.Required(ATTR_AMOUNT): vol.Coerce(int),
        vol.Optional(ATTR_DESCRIPTION): cv.string,
    }
)

GET_DAILY_VIEW_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_PERSON): cv.entity_id,
        vol.Optional(ATTR_DATE): cv.date,
    }
)

GET_WEEKLY_VIEW_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_PERSON): cv.entity_id,
        vol.Optional(ATTR_START_DATE): cv.date,
    }
)

GET_TASK_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_TASK_UID): cv.string,
    }
)

GET_ALL_TASKS_SCHEMA = vol.Schema(
    {
        vol.Optional(ATTR_PERSON): cv.entity_id,
        vol.Optional(ATTR_TASK_TYPE): vol.In([e.value for e in TaskType]),
        vol.Optional(ATTR_STATUS): vol.In(["needs_action", "completed"]),
        vol.Optional(ATTR_UP_FOR_GRABS): cv.boolean,
        vol.Optional(ATTR_INCLUDE_COMPLETED, default=False): cv.boolean,
    }
)

GET_REWARDS_SCHEMA = vol.Schema(
    {
        vol.Optional(ATTR_AVAILABLE_ONLY, default=True): cv.boolean,
        vol.Optional(ATTR_CREATED_BY): cv.entity_id,
    }
)

GET_REWARD_CLAIMS_SCHEMA = vol.Schema(
    {
        vol.Optional(ATTR_PERSON): cv.entity_id,
        vol.Optional(ATTR_PENDING_ONLY, default=False): cv.boolean,
    }
)

GET_PERSON_SUMMARY_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_PERSON): cv.entity_id,
    }
)

GET_UP_FOR_GRABS_SCHEMA = vol.Schema({})

CLAIM_TASK_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_TASK_UID): cv.string,
        vol.Required(ATTR_PERSON): cv.entity_id,
    }
)


async def async_setup(hass: HomeAssistant, config: dict[str, Any]) -> bool:
    """Set up the Chore Tracker component."""
    hass.data.setdefault(DOMAIN, {})

    # Register frontend resources (Lovelace cards) early
    # This happens once per domain load, not per config entry
    await async_register_frontend(hass)

    return True


async def async_setup_entry(hass: HomeAssistant, entry: ChoreTrackerConfigEntry) -> bool:
    """Set up Chore Tracker from a config entry."""
    # Initialize storage
    store = ChoreTrackerStore(hass, entry.entry_id)
    try:
        await store.async_load()
    except OSError as err:
        raise ConfigEntryNotReady(f"Failed to load storage: {err}") from err

    # Create coordinator
    coordinator = ChoreTrackerCoordinator(hass, store, entry)
    await coordinator.async_config_entry_first_refresh()

    # Store coordinator in runtime data
    entry.runtime_data = coordinator

    # Create person profiles for selected persons
    selected_persons = entry.options.get(CONF_PERSONS, [])
    for person_entity_id in selected_persons:
        if not coordinator.get_person_profile(person_entity_id):
            # Get person name from state
            person_state = hass.states.get(person_entity_id)
            if person_state:
                display_name = person_state.attributes.get(
                    "friendly_name", person_entity_id
                )
                await coordinator.async_create_person_profile(
                    person_entity_id, display_name
                )

    # Register services
    await async_setup_services(hass)

    # Forward to platforms
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    await async_register_panel(hass)

    # Listen for options updates
    entry.async_on_unload(entry.add_update_listener(async_reload_entry))

    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        async_remove_panel(hass)
    return unloaded


async def async_reload_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Reload config entry when options change."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_setup_services(hass: HomeAssistant) -> None:
    """Register integration services."""
    if hass.services.has_service(DOMAIN, SERVICE_ASSIGN_CHORE):
        return  # Services already registered

    def get_coordinator(entry_id: str | None = None) -> ChoreTrackerCoordinator:
        """Get coordinator from the first entry."""
        entries = hass.config_entries.async_entries(DOMAIN)
        if not entries:
            raise ServiceValidationError("Chore Tracker not configured")
        entry = entries[0] if not entry_id else hass.config_entries.async_get_entry(entry_id)
        if not entry:
            raise ServiceValidationError("Chore Tracker entry not found")
        return entry.runtime_data

    def get_caller_person(call: ServiceCall) -> str | None:
        """Get the person that belongs to the user who made the call."""
        if not call.context.user_id:
            return None
        return next(
            (
                state.entity_id
                for state in hass.states.async_all("person")
                if state.attributes.get("user_id") == call.context.user_id
            ),
            None,
        )

    async def async_assign_chore(call: ServiceCall) -> None:
        """Assign a chore to a person, or put it up for grabs."""
        coordinator = get_coordinator()

        recurrence = None
        if ATTR_RECURRENCE_FREQUENCY in call.data:
            recurrence = RecurrencePattern(
                frequency=RecurrenceFrequency(call.data[ATTR_RECURRENCE_FREQUENCY]),
                days_of_week=call.data.get(ATTR_RECURRENCE_DAYS_OF_WEEK),
                end_date=call.data.get(ATTR_RECURRENCE_END_DATE),
            )

        # Create todo item
        item = TodoItem(
            uid=str(uuid.uuid4()),
            summary=call.data[ATTR_NAME],
            status=TodoItemStatus.NEEDS_ACTION,
            due=call.data.get(ATTR_DUE_DATE),
            description=call.data.get(ATTR_DESCRIPTION),
        )

        await coordinator.async_create_task(
            person_entity_id=call.data.get(ATTR_PERSON),
            item=item,
            task_type=TaskType(call.data[ATTR_TASK_TYPE]),
            points=call.data[ATTR_POINTS],
            recurrence=recurrence,
            assigned_by=call.data.get(ATTR_ASSIGNED_BY),
            up_for_grabs=call.data.get(ATTR_UP_FOR_GRABS, False),
        )

        await coordinator.async_request_refresh()

    async def async_create_task(call: ServiceCall) -> None:
        """Create a task."""
        coordinator = get_coordinator()

        recurrence = None
        if ATTR_RECURRENCE_FREQUENCY in call.data:
            recurrence = RecurrencePattern(
                frequency=RecurrenceFrequency(call.data[ATTR_RECURRENCE_FREQUENCY]),
                days_of_week=call.data.get(ATTR_RECURRENCE_DAYS_OF_WEEK),
                end_date=call.data.get(ATTR_RECURRENCE_END_DATE),
            )

        item = TodoItem(
            uid=str(uuid.uuid4()),
            summary=call.data[ATTR_NAME],
            status=TodoItemStatus.NEEDS_ACTION,
            due=call.data.get(ATTR_DUE_DATE),
            description=call.data.get(ATTR_DESCRIPTION),
        )

        await coordinator.async_create_task(
            person_entity_id=call.data.get(ATTR_PERSON),
            item=item,
            task_type=TaskType(call.data[ATTR_TASK_TYPE]),
            points=call.data[ATTR_POINTS],
            recurrence=recurrence,
        )

        await coordinator.async_request_refresh()

    async def async_update_task(call: ServiceCall) -> None:
        """Change a task."""
        coordinator = get_coordinator()

        changes = {
            field: call.data[attr]
            for attr, field in (
                (ATTR_NAME, "name"),
                (ATTR_POINTS, "points"),
                (ATTR_PERSON, "assigned_to_person"),
                (ATTR_DUE_DATE, "due"),
                (ATTR_UP_FOR_GRABS, "up_for_grabs"),
            )
            if attr in call.data
        }
        if ATTR_TASK_TYPE in call.data:
            changes["task_type"] = TaskType(call.data[ATTR_TASK_TYPE])
        if ATTR_DESCRIPTION in call.data:
            changes["description"] = call.data[ATTR_DESCRIPTION] or None
        if ATTR_RECURRENCE_FREQUENCY in call.data:
            frequency = RecurrenceFrequency(call.data[ATTR_RECURRENCE_FREQUENCY])
            changes["recurrence"] = (
                None
                if frequency == RecurrenceFrequency.ONE_TIME
                else RecurrencePattern(
                    frequency=frequency,
                    days_of_week=call.data.get(ATTR_RECURRENCE_DAYS_OF_WEEK),
                    end_date=call.data.get(ATTR_RECURRENCE_END_DATE),
                )
            )
        elif (
            ATTR_RECURRENCE_DAYS_OF_WEEK in call.data
            or ATTR_RECURRENCE_END_DATE in call.data
        ):
            raise ServiceValidationError(
                "Set the recurrence frequency to change when a task repeats"
            )

        await coordinator.async_edit_task(call.data[ATTR_TASK_UID], changes)
        await coordinator.async_request_refresh()

    async def async_delete_task(call: ServiceCall) -> None:
        """Delete a task."""
        coordinator = get_coordinator()

        task_uid = call.data[ATTR_TASK_UID]
        if not coordinator.store.get_task_metadata(task_uid):
            raise ServiceValidationError("Task not found")
        await coordinator.async_delete_task(task_uid)
        await coordinator.async_request_refresh()

    async def async_get_task_definitions(call: ServiceCall) -> dict[str, Any]:
        """Get tasks the way they are managed, without the days they repeat on."""
        return {"tasks": get_coordinator().get_task_definitions()}

    async def async_update_reward(call: ServiceCall) -> None:
        """Change a reward."""
        coordinator = get_coordinator()

        changes = {
            attr: call.data[attr]
            for attr in (
                ATTR_NAME,
                ATTR_DESCRIPTION,
                ATTR_POINT_COST,
                ATTR_REPEATABLE,
                ATTR_AVAILABLE,
            )
            if attr in call.data
        }
        await coordinator.async_edit_reward(call.data[ATTR_REWARD_UID], changes)
        await coordinator.async_request_refresh()

    async def async_delete_reward(call: ServiceCall) -> None:
        """Delete a reward."""
        coordinator = get_coordinator()

        await coordinator.async_delete_reward(call.data[ATTR_REWARD_UID])
        await coordinator.async_request_refresh()

    async def async_create_reward(call: ServiceCall) -> None:
        """Create a reward."""
        coordinator = get_coordinator()

        await coordinator.async_create_reward(
            name=call.data[ATTR_NAME],
            description=call.data[ATTR_DESCRIPTION],
            point_cost=call.data[ATTR_POINT_COST],
            created_by=call.data.get(ATTR_PERSON) or get_caller_person(call),
            repeatable=call.data[ATTR_REPEATABLE],
        )

        await coordinator.async_request_refresh()

    async def async_claim_reward(call: ServiceCall) -> None:
        """Claim a reward."""
        coordinator = get_coordinator()

        await coordinator.async_claim_reward(
            reward_uid=call.data[ATTR_REWARD_UID],
            person_entity_id=call.data[ATTR_PERSON],
        )

        await coordinator.async_request_refresh()

    async def async_approve_reward(call: ServiceCall) -> None:
        """Approve a reward claim."""
        coordinator = get_coordinator()

        await coordinator.async_approve_reward(
            claim_uid=call.data[ATTR_CLAIM_UID],
            approver_person_entity_id=(
                call.data.get(ATTR_APPROVER) or get_caller_person(call)
            ),
        )

        await coordinator.async_request_refresh()

    async def async_deny_reward(call: ServiceCall) -> None:
        """Deny a reward claim."""
        coordinator = get_coordinator()

        await coordinator.async_deny_reward(
            claim_uid=call.data[ATTR_CLAIM_UID],
        )

        await coordinator.async_request_refresh()

    async def async_adjust_points(call: ServiceCall) -> None:
        """Adjust points for a person."""
        coordinator = get_coordinator()

        await coordinator.async_adjust_points(
            person_entity_id=call.data[ATTR_PERSON],
            amount=call.data[ATTR_AMOUNT],
            reason=call.data.get(ATTR_DESCRIPTION),
        )

        await coordinator.async_request_refresh()

    async def async_get_daily_view(call: ServiceCall) -> dict[str, Any]:
        """Get daily view for a person."""
        coordinator = get_coordinator()

        target_date = call.data.get(ATTR_DATE) or dt_util.now().date()
        person_entity_id = call.data[ATTR_PERSON]

        tasks = coordinator.get_person_tasks(person_entity_id)
        daily_tasks = []
        for task in tasks:
            if task.uid and coordinator.is_task_for_today(task, target_date):
                task_meta = coordinator.store.get_task_metadata(task.uid)
                daily_tasks.append(
                    {
                        "uid": task.uid,
                        "summary": task.summary,
                        "status": task.status,
                        "points": task_meta.points if task_meta else 0,
                    }
                )

        profile = coordinator.get_person_profile(person_entity_id)

        return {
            "date": target_date.isoformat(),
            "person": person_entity_id,
            "tasks": daily_tasks,
            "points_available": (
                profile.total_points - profile.points_spent - profile.points_pending_approval
                if profile
                else 0
            ),
        }

    async def async_get_weekly_view(call: ServiceCall) -> dict[str, Any]:
        """Get weekly view for a person."""
        coordinator = get_coordinator()

        start_date = call.data.get(ATTR_START_DATE) or dt_util.now().date()
        person_entity_id = call.data[ATTR_PERSON]

        # Get tasks for 7 days
        weekly_data = []
        for i in range(7):
            current_date = start_date + dt_util.dt.timedelta(days=i)
            tasks = coordinator.get_person_tasks(person_entity_id)
            daily_tasks = []
            for task in tasks:
                if task.uid and coordinator.is_task_for_today(task, current_date):
                    task_meta = coordinator.store.get_task_metadata(task.uid)
                    daily_tasks.append(
                        {
                            "uid": task.uid,
                            "summary": task.summary,
                            "status": task.status,
                            "points": task_meta.points if task_meta else 0,
                        }
                    )
            weekly_data.append(
                {
                    "date": current_date.isoformat(),
                    "tasks": daily_tasks,
                }
            )

        profile = coordinator.get_person_profile(person_entity_id)

        return {
            "start_date": start_date.isoformat(),
            "person": person_entity_id,
            "week": weekly_data,
            "points_available": (
                profile.total_points - profile.points_spent - profile.points_pending_approval
                if profile
                else 0
            ),
        }

    async def async_get_task(call: ServiceCall) -> dict[str, Any]:
        """Get task details by UID."""
        coordinator = get_coordinator()

        task_data = coordinator.get_task_with_metadata(call.data[ATTR_TASK_UID])
        if not task_data:
            raise ServiceValidationError("Task not found")

        return task_data

    async def async_get_all_tasks(call: ServiceCall) -> dict[str, Any]:
        """Get all tasks with optional filters."""
        coordinator = get_coordinator()

        task_type = None
        if ATTR_TASK_TYPE in call.data:
            task_type = TaskType(call.data[ATTR_TASK_TYPE])

        tasks = coordinator.get_all_tasks_filtered(
            person_entity_id=call.data.get(ATTR_PERSON),
            task_type=task_type,
            status=call.data.get(ATTR_STATUS),
            up_for_grabs=call.data.get(ATTR_UP_FOR_GRABS),
            include_completed=call.data.get(ATTR_INCLUDE_COMPLETED, False),
        )

        return {
            "tasks": tasks,
            "count": len(tasks),
        }

    async def async_get_rewards(call: ServiceCall) -> dict[str, Any]:
        """Get all rewards with optional filters."""
        coordinator = get_coordinator()

        available_only = call.data.get(ATTR_AVAILABLE_ONLY, True)
        created_by = call.data.get(ATTR_CREATED_BY)

        if available_only:
            rewards = coordinator.store.get_available_rewards()
        else:
            rewards = coordinator.store.get_all_rewards()

        # Filter by creator if specified
        if created_by:
            rewards = [r for r in rewards if r.created_by_person == created_by]

        return {
            "rewards": [
                {
                    "uid": r.uid,
                    "name": r.name,
                    "description": r.description,
                    "point_cost": r.point_cost,
                    "created_by_person": r.created_by_person,
                    "available": r.available,
                    "repeatable": r.repeatable,
                }
                for r in rewards
            ],
            "count": len(rewards),
        }

    async def async_get_reward_claims(call: ServiceCall) -> dict[str, Any]:
        """Get reward claims with optional filters."""
        coordinator = get_coordinator()

        person_entity_id = call.data.get(ATTR_PERSON)
        pending_only = call.data.get(ATTR_PENDING_ONLY, False)

        if pending_only:
            claims = coordinator.store.get_pending_reward_claims()
        else:
            claims = coordinator.store.get_all_reward_claims()

        # Filter by person if specified
        if person_entity_id:
            claims = [c for c in claims if c.claimant_person == person_entity_id]

        # Get reward names for the claims
        claim_data = []
        for claim in claims:
            reward = coordinator.store.get_reward(claim.reward_uid)
            claim_data.append(
                {
                    "uid": claim.uid,
                    "reward_uid": claim.reward_uid,
                    "reward_name": claim.reward_name
                    or (reward.name if reward else "Unknown"),
                    "point_cost": (
                        claim.point_cost
                        if claim.point_cost is not None
                        else reward.point_cost if reward else 0
                    ),
                    "claimant_person": claim.claimant_person,
                    "claimed_at": claim.claimed_at.isoformat(),
                    "approved": claim.approved,
                    "approved_by_person": claim.approved_by_person,
                    "approved_at": (
                        claim.approved_at.isoformat() if claim.approved_at else None
                    ),
                }
            )

        return {
            "claims": claim_data,
            "count": len(claim_data),
        }

    async def async_get_person_summary(call: ServiceCall) -> dict[str, Any]:
        """Get comprehensive person summary."""
        coordinator = get_coordinator()

        person_entity_id = call.data[ATTR_PERSON]
        return await coordinator.get_person_statistics(person_entity_id)

    async def async_get_up_for_grabs_tasks(call: ServiceCall) -> dict[str, Any]:
        """Get all up-for-grabs tasks."""
        coordinator = get_coordinator()

        tasks = coordinator.get_all_tasks_filtered(up_for_grabs=True, include_completed=False)

        return {
            "tasks": tasks,
            "count": len(tasks),
        }

    async def async_claim_task(call: ServiceCall) -> None:
        """Claim an up-for-grabs task."""
        coordinator = get_coordinator()

        await coordinator.async_claim_task(
            task_uid=call.data[ATTR_TASK_UID],
            person_entity_id=call.data[ATTR_PERSON],
        )

        await coordinator.async_request_refresh()

    async_register_admin_service(
        hass, DOMAIN, SERVICE_ASSIGN_CHORE, async_assign_chore, schema=ASSIGN_CHORE_SCHEMA
    )
    async_register_admin_service(
        hass, DOMAIN, SERVICE_CREATE_TASK, async_create_task, schema=CREATE_TASK_SCHEMA
    )
    for service, handler, schema in (
        (SERVICE_UPDATE_TASK, async_update_task, UPDATE_TASK_SCHEMA),
        (SERVICE_DELETE_TASK, async_delete_task, DELETE_TASK_SCHEMA),
        (SERVICE_UPDATE_REWARD, async_update_reward, UPDATE_REWARD_SCHEMA),
        (SERVICE_DELETE_REWARD, async_delete_reward, DELETE_REWARD_SCHEMA),
    ):
        async_register_admin_service(hass, DOMAIN, service, handler, schema=schema)
    async_register_admin_service(
        hass,
        DOMAIN,
        SERVICE_GET_TASK_DEFINITIONS,
        async_get_task_definitions,
        schema=GET_TASK_DEFINITIONS_SCHEMA,
        supports_response=SupportsResponse.ONLY,
    )
    async_register_admin_service(
        hass,
        DOMAIN,
        SERVICE_CREATE_REWARD,
        async_create_reward,
        schema=CREATE_REWARD_SCHEMA,
    )
    hass.services.async_register(
        DOMAIN, SERVICE_CLAIM_REWARD, async_claim_reward, schema=CLAIM_REWARD_SCHEMA
    )
    async_register_admin_service(
        hass,
        DOMAIN,
        SERVICE_APPROVE_REWARD,
        async_approve_reward,
        schema=APPROVE_REWARD_SCHEMA,
    )
    async_register_admin_service(
        hass, DOMAIN, SERVICE_DENY_REWARD, async_deny_reward, schema=DENY_REWARD_SCHEMA
    )
    async_register_admin_service(
        hass, DOMAIN, SERVICE_ADJUST_POINTS, async_adjust_points, schema=ADJUST_POINTS_SCHEMA
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_GET_DAILY_VIEW,
        async_get_daily_view,
        schema=GET_DAILY_VIEW_SCHEMA,
        supports_response=SupportsResponse.ONLY,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_GET_WEEKLY_VIEW,
        async_get_weekly_view,
        schema=GET_WEEKLY_VIEW_SCHEMA,
        supports_response=SupportsResponse.ONLY,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_GET_TASK,
        async_get_task,
        schema=GET_TASK_SCHEMA,
        supports_response=SupportsResponse.ONLY,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_GET_ALL_TASKS,
        async_get_all_tasks,
        schema=GET_ALL_TASKS_SCHEMA,
        supports_response=SupportsResponse.ONLY,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_GET_REWARDS,
        async_get_rewards,
        schema=GET_REWARDS_SCHEMA,
        supports_response=SupportsResponse.ONLY,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_GET_REWARD_CLAIMS,
        async_get_reward_claims,
        schema=GET_REWARD_CLAIMS_SCHEMA,
        supports_response=SupportsResponse.ONLY,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_GET_PERSON_SUMMARY,
        async_get_person_summary,
        schema=GET_PERSON_SUMMARY_SCHEMA,
        supports_response=SupportsResponse.ONLY,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_GET_UP_FOR_GRABS_TASKS,
        async_get_up_for_grabs_tasks,
        schema=GET_UP_FOR_GRABS_SCHEMA,
        supports_response=SupportsResponse.ONLY,
    )
    hass.services.async_register(
        DOMAIN, SERVICE_CLAIM_TASK, async_claim_task, schema=CLAIM_TASK_SCHEMA
    )

    _LOGGER.info("Chore Tracker services registered")
