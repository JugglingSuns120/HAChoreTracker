"""Coordinator for the Chore Tracker integration."""

from __future__ import annotations

import logging
import uuid
from dataclasses import replace
from datetime import date, timedelta
from typing import Any

from homeassistant.components.todo import TodoItem, TodoItemStatus
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.util import dt as dt_util

from .const import (
    CONF_CONFETTI_DAILY_COMPLETION,
    CONF_CONFETTI_REWARD_APPROVAL,
    CONF_ENABLE_CONFETTI,
    CONF_UPDATE_INTERVAL,
    DEFAULT_CONFETTI_DAILY_COMPLETION,
    DEFAULT_CONFETTI_REWARD_APPROVAL,
    DEFAULT_ENABLE_CONFETTI,
    DEFAULT_UPDATE_INTERVAL,
    DOMAIN,
    EVENT_CONFETTI_TRIGGER,
    EVENT_REWARD_APPROVED,
    RecurrenceFrequency,
    TaskType,
)
from .models import PersonProfile, Reward, RewardClaim, TaskMetadata
from .store import ChoreTrackerStore

_LOGGER = logging.getLogger(__name__)

UPDATE_INTERVAL = timedelta(minutes=5)

# Fields that the instances of a repeating task copy from it
INSTANCE_FIELDS = (
    "name",
    "task_type",
    "points",
    "assigned_to_person",
    "up_for_grabs",
    "description",
)


class ChoreTrackerCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Coordinator to manage chore tracker data and business logic."""

    def __init__(
        self,
        hass: HomeAssistant,
        store: ChoreTrackerStore,
        config_entry: ConfigEntry,
    ) -> None:
        """Initialize the coordinator."""
        update_interval_minutes = config_entry.options.get(
            CONF_UPDATE_INTERVAL, DEFAULT_UPDATE_INTERVAL
        )

        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(minutes=update_interval_minutes),
            config_entry=config_entry,
        )
        self.store = store
        self.config_entry = config_entry
        # Todo items by person, tasks that are up for grabs are under None
        self._todo_items: dict[str | None, list[TodoItem]] = {}

    async def _async_update_data(self) -> dict[str, Any]:
        """Fetch data and check recurring tasks."""
        await self.async_check_recurring_tasks()
        # The to-do lists refresh the tasks of their person
        self.refresh_person_tasks(None)
        return self.store.get_all_data()

    # Recurring task management
    async def async_check_recurring_tasks(self) -> None:
        """Check and create new instances of recurring tasks."""
        now = dt_util.now()
        today = now.date()

        for task_meta in self.store.get_all_task_metadata():
            await self._async_restore_last_instance(task_meta)
            if self._should_create_new_instance(task_meta, today):
                await self._create_task_instance(task_meta, today)

    async def _async_restore_last_instance(self, task_meta: TaskMetadata) -> None:
        """Find the last instance of a repeating task from before it was stored."""
        if not task_meta.repeats or task_meta.last_instance:
            return
        days = [
            day
            for other in self.store.get_all_task_metadata()
            if other.uid.rpartition("_")[0] == task_meta.uid
            and (day := self._get_instance_day(other.uid))
        ]
        if days:
            task_meta.last_instance = max(days)
            await self.store.async_update_task_metadata(task_meta)

    def _should_create_new_instance(self, task_meta: TaskMetadata, today: date) -> bool:
        """Determine if a new instance should be created."""
        if not task_meta.recurrence or not task_meta.repeats:
            return False

        # Check if end date has passed
        if task_meta.recurrence.end_date and today > task_meta.recurrence.end_date:
            return False

        if task_meta.last_instance == today or self.store.get_task_metadata(
            self._get_instance_uid(task_meta, today)
        ):
            return False

        freq = task_meta.recurrence.frequency

        if freq == RecurrenceFrequency.DAILY:
            return True

        if freq == RecurrenceFrequency.WEEKLY:
            start = task_meta.due or task_meta.created_at.date()
            return today.weekday() == start.weekday()

        if freq == RecurrenceFrequency.SPECIFIC_DAYS:
            if task_meta.recurrence.days_of_week:
                return today.weekday() in task_meta.recurrence.days_of_week

        return False

    @staticmethod
    def _get_instance_uid(task_meta: TaskMetadata, day: date) -> str:
        """Get the UID of the instance of a recurring task for a day."""
        return f"{task_meta.uid}_{day.isoformat()}"

    @staticmethod
    def _get_instance_day(uid: str) -> date | None:
        """Get the day from the UID of an instance, None for other tasks."""
        template_uid, _, day = uid.rpartition("_")
        if not template_uid:
            return None
        try:
            return date.fromisoformat(day)
        except ValueError:
            return None

    async def _create_task_instance(self, task_meta: TaskMetadata, today: date) -> None:
        """Create a new instance of a recurring task."""
        _LOGGER.debug(
            "Creating new instance of recurring task %s for %s",
            task_meta.uid,
            today,
        )
        instance_uid = self._get_instance_uid(task_meta, today)

        # Create task metadata for this instance
        instance_meta = TaskMetadata(
            uid=instance_uid,
            name=task_meta.name,  # Copy name from template
            task_type=task_meta.task_type,
            points=task_meta.points,
            recurrence=None,  # Instances don't have recurrence
            assigned_to_person=task_meta.assigned_to_person,
            assigned_by_person=task_meta.assigned_by_person,
            up_for_grabs=task_meta.up_for_grabs,
            description=task_meta.description,
        )

        await self.store.async_add_task_metadata(instance_meta)
        task_meta.last_instance = today
        await self.store.async_update_task_metadata(task_meta)

    def _get_template(self, task_meta: TaskMetadata) -> TaskMetadata | None:
        """Get the repeating task that a task is an instance of."""
        template = self.store.get_task_metadata(task_meta.uid.rpartition("_")[0])
        return template if template and template.repeats else None

    def _is_listed(self, task_meta: TaskMetadata) -> bool:
        """Return if a task belongs in the list of its person.

        Repeating tasks are listed through their instances. A missed instance
        makes way for the next one, and is gone when the task stops repeating.
        """
        if task_meta.repeats:
            return False
        if task_meta.completed_at or not self._get_instance_day(task_meta.uid):
            return True
        template = self._get_template(task_meta)
        return template is not None and task_meta.uid == self._get_last_instance_uid(
            template
        )

    def _get_last_instance_uid(self, template: TaskMetadata) -> str | None:
        """Get the UID of the last instance of a repeating task."""
        if template.last_instance is None:
            return None
        return self._get_instance_uid(template, template.last_instance)

    def refresh_person_tasks(self, person_entity_id: str | None) -> None:
        """Rebuild the todo items of a person, or of unassigned tasks for None."""
        existing_items = {
            item.uid: item for item in self.get_person_tasks(person_entity_id)
        }
        self._todo_items[person_entity_id] = [
            existing_items.get(task_meta.uid)
            or TodoItem(
                uid=task_meta.uid,
                summary=task_meta.name,
                status=(
                    TodoItemStatus.COMPLETED
                    if task_meta.completed_at
                    else TodoItemStatus.NEEDS_ACTION
                ),
                due=task_meta.due,
                description=task_meta.description or task_meta.generated_description,
            )
            for task_meta in self.store.get_person_task_metadata(person_entity_id)
            if self._is_listed(task_meta)
        ]

    # Point management
    async def async_set_task_completed(self, task_uid: str, completed: bool) -> None:
        """Record a task being checked or unchecked and settle its points."""
        task_meta = self.store.get_task_metadata(task_uid)
        if not task_meta:
            _LOGGER.warning("Task metadata not found for %s", task_uid)
            return

        task_meta.completed_at = dt_util.now() if completed else None
        await self.store.async_update_task_metadata(task_meta)

        person_entity_id = task_meta.assigned_to_person
        if task_meta.task_type != TaskType.DAILY_TASK:
            await self._async_settle_points(person_entity_id, [task_meta], completed)
            return

        day = self._get_task_day(task_meta)
        if not completed:
            # A day that is no longer complete loses the points of all its tasks
            tasks = self._get_daily_tasks(person_entity_id, day) if day else [task_meta]
            await self._async_settle_points(person_entity_id, tasks, False)
            return

        tasks = self._get_daily_tasks(person_entity_id, day or dt_util.now().date())
        if not all(task.completed_at for task in tasks):
            _LOGGER.debug(
                "Not all daily tasks complete for %s, points not awarded yet",
                person_entity_id,
            )
            return

        change = await self._async_settle_points(person_entity_id, tasks, True)
        if (
            change > 0
            and self.config_entry.options.get(
                CONF_ENABLE_CONFETTI, DEFAULT_ENABLE_CONFETTI
            )
            and self.config_entry.options.get(
                CONF_CONFETTI_DAILY_COMPLETION, DEFAULT_CONFETTI_DAILY_COMPLETION
            )
        ):
            self.hass.bus.async_fire(
                EVENT_CONFETTI_TRIGGER,
                {
                    "person": person_entity_id,
                    "type": "daily_complete",
                    "progress": 100,
                },
            )

    async def _async_settle_points(
        self, person_entity_id: str, tasks: list[TaskMetadata], earned: bool
    ) -> int:
        """Pay out or take back the points of tasks, return the change in points."""
        profile = self.store.get_person_profile(person_entity_id)
        if not profile:
            _LOGGER.warning("Person profile not found for %s", person_entity_id)
            return 0

        previous_points = profile.total_points
        for task_meta in tasks:
            # What can not be taken back stays recorded, so it is not paid out twice
            change = (
                task_meta.points - task_meta.points_awarded
                if earned
                else -min(task_meta.points_awarded, profile.total_points)
            )
            if not change:
                continue
            profile.total_points += change
            task_meta.points_awarded += change
            await self.store.async_update_task_metadata(task_meta)

        total_change = profile.total_points - previous_points
        if total_change:
            await self.store.async_update_person_profile(profile)
            _LOGGER.info("Changed points of %s by %d", person_entity_id, total_change)
        return total_change

    def _get_task_day(self, task_meta: TaskMetadata) -> date | None:
        """Get the day a task is for, from its due date or recurring instance UID."""
        return task_meta.due or self._get_instance_day(task_meta.uid)

    def _get_daily_tasks(self, person_entity_id: str, day: date) -> list[TaskMetadata]:
        """Get daily tasks for a day, and undated ones that were completed on it."""
        return [
            task_meta
            for task_meta in self.store.get_person_task_metadata(person_entity_id)
            if task_meta.task_type == TaskType.DAILY_TASK
            and not task_meta.repeats
            and (
                self._get_task_day(task_meta)
                or (
                    task_meta.completed_at
                    and dt_util.as_local(task_meta.completed_at).date()
                )
            )
            == day
        ]

    def _all_daily_tasks_complete(self, person_entity_id: str) -> bool:
        """Check if all daily tasks for today are complete."""
        return all(
            task_meta.completed_at
            for task_meta in self._get_daily_tasks(
                person_entity_id, dt_util.now().date()
            )
        )

    def is_task_for_today(self, item: TodoItem, today: date) -> bool:
        """Check if a task is for today."""
        # Check due date
        if item.due:
            if isinstance(item.due, date):
                return item.due == today
            return item.due.date() == today

        # Check if UID contains today's date
        if item.uid:
            today_str = today.isoformat()
            return today_str in item.uid
        return False

    # Task CRUD operations
    async def async_create_task(
        self,
        person_entity_id: str | None,
        item: TodoItem,
        task_type: TaskType,
        points: int,
        recurrence: Any = None,
        assigned_by: str | None = None,
        up_for_grabs: bool = False,
    ) -> None:
        """Create a new task. Tasks without a person are up for grabs."""
        if not item.uid:
            _LOGGER.warning("Cannot create task without UID")
            return

        if up_for_grabs:
            person_entity_id = None

        metadata = TaskMetadata(
            uid=item.uid,
            name=item.summary or f"Task {item.uid[:8]}",  # Use summary from TodoItem
            task_type=task_type,
            points=points,
            recurrence=recurrence,
            assigned_to_person=person_entity_id,
            assigned_by_person=assigned_by,
            up_for_grabs=person_entity_id is None,
            due=item.due,
            description=item.description,
        )

        await self.store.async_add_task_metadata(metadata)

        await self.async_check_recurring_tasks()
        self.refresh_person_tasks(person_entity_id)

    async def async_update_task(self, item: TodoItem) -> None:
        """Update an existing task."""
        if not item.uid:
            _LOGGER.warning("Cannot update task without UID")
            return

        task_meta = self.store.get_task_metadata(item.uid)
        if not task_meta:
            return

        description = item.description
        if description == task_meta.generated_description:
            description = None
        updated_meta = replace(
            task_meta,
            name=item.summary or task_meta.name,
            due=item.due,
            description=description,
        )
        if updated_meta != task_meta:
            await self.store.async_update_task_metadata(updated_meta)

        # Update todo item in cache
        person_id = task_meta.assigned_to_person
        if person_id in self._todo_items:
            for i, existing_item in enumerate(self._todo_items[person_id]):
                if existing_item.uid == item.uid:
                    self._todo_items[person_id][i] = item
                    break

    async def async_edit_task(self, uid: str, changes: dict[str, Any]) -> None:
        """Change fields of a task.

        Changes to a repeating task also apply to its open instance.
        """
        task_meta = self.store.get_task_metadata(uid)
        if not task_meta:
            raise ServiceValidationError("Task not found")
        if task_meta.completed_at:
            raise ServiceValidationError("Completed tasks can not be changed")

        if changes.get("up_for_grabs"):
            changes = {**changes, "assigned_to_person": None}
        elif "assigned_to_person" in changes:
            changes = {
                **changes,
                "up_for_grabs": changes["assigned_to_person"] is None,
            }
        elif "up_for_grabs" in changes and task_meta.up_for_grabs:
            raise ServiceValidationError("Select the person to assign the task to")

        updated = replace(task_meta, **changes)
        if "recurrence" in changes:
            if updated.recurrence and self._get_instance_day(uid):
                raise ServiceValidationError(
                    "This is one day of a repeating task, change that task instead"
                )
            if updated.recurrence and not updated.repeats:
                raise ServiceValidationError("Select the days to repeat the task on")
            if task_meta.repeats and not updated.repeats:
                raise ServiceValidationError(
                    "A repeating task can not become a one-time task, delete it instead"
                )
        if (
            updated.assigned_to_person
            and updated.assigned_to_person != task_meta.assigned_to_person
            and not self.store.get_person_profile(updated.assigned_to_person)
        ):
            raise ServiceValidationError("Person profile not found")

        edited = [(task_meta, updated)]
        if (
            task_meta.repeats
            and (instance_uid := self._get_last_instance_uid(task_meta))
            and (instance := self.store.get_task_metadata(instance_uid))
            and not instance.completed_at
        ):
            instance_changes = {
                field: getattr(updated, field)
                for field in INSTANCE_FIELDS
                if getattr(updated, field) != getattr(task_meta, field)
            }
            if task_meta.up_for_grabs and not instance.up_for_grabs:
                # Someone claimed this instance, so it stays theirs
                instance_changes.pop("assigned_to_person", None)
                instance_changes.pop("up_for_grabs", None)
            edited.append((instance, replace(instance, **instance_changes)))

        for _, new in edited:
            await self.store.async_update_task_metadata(new)
        await self.async_check_recurring_tasks()

        # Listed items are reused, so drop the outdated ones first
        uids = {old.uid for old, _ in edited}
        for person_id in {
            task.assigned_to_person for versions in edited for task in versions
        }:
            self._todo_items[person_id] = [
                item
                for item in self.get_person_tasks(person_id)
                if item.uid not in uids
            ]
            self.refresh_person_tasks(person_id)

    async def async_delete_task(self, uid: str) -> None:
        """Delete a task. Deleting a repeating task stops it."""
        task_meta = self.store.get_task_metadata(uid)
        if not task_meta:
            return

        if task_meta.repeats:
            # An open instance of today would keep the day from being completed
            instance = self.store.get_task_metadata(
                self._get_instance_uid(task_meta, dt_util.now().date())
            )
            await self.store.async_remove_task_metadata(uid)
            if instance and not instance.completed_at:
                await self.async_delete_task(instance.uid)
            for person_id in self._todo_items:
                self.refresh_person_tasks(person_id)
            return

        # Deleting the open instance of today is how a repeating task is stopped
        template = self._get_template(task_meta)
        if (
            template
            and not task_meta.completed_at
            and task_meta.uid
            == self._get_instance_uid(template, dt_util.now().date())
        ):
            await self.store.async_remove_task_metadata(template.uid)

        # Remove from cache
        person_id = task_meta.assigned_to_person
        if person_id in self._todo_items:
            self._todo_items[person_id] = [
                item for item in self._todo_items[person_id] if item.uid != uid
            ]

        await self.store.async_remove_task_metadata(uid)

    def get_task_status(self, uid: str) -> TodoItemStatus | None:
        """Get the current status of a task."""
        for items in self._todo_items.values():
            for item in items:
                if item.uid == uid:
                    return item.status
        return None

    def get_person_tasks(self, person_entity_id: str | None) -> list[TodoItem]:
        """Get all tasks for a person, or unassigned tasks for None."""
        return self._todo_items.get(person_entity_id, [])

    # Reward management
    async def async_create_reward(
        self,
        name: str,
        description: str,
        point_cost: int,
        created_by: str | None,
        repeatable: bool = True,
    ) -> str:
        """Create a new reward."""
        reward = Reward(
            uid=str(uuid.uuid4()),
            name=name,
            description=description,
            point_cost=point_cost,
            created_by_person=created_by,
            repeatable=repeatable,
        )

        await self.store.async_add_reward(reward)
        return reward.uid

    async def async_edit_reward(self, uid: str, changes: dict[str, Any]) -> None:
        """Change fields of a reward. Existing claims keep their name and cost."""
        reward = self.store.get_reward(uid)
        if not reward:
            raise ServiceValidationError("Reward not found")
        await self._async_complete_claims(reward)
        await self.store.async_update_reward(replace(reward, **changes))

    async def async_delete_reward(self, uid: str) -> None:
        """Delete a reward. Approved claims stay in the history."""
        reward = self.store.get_reward(uid)
        if not reward:
            raise ServiceValidationError("Reward not found")
        if any(
            claim.reward_uid == uid for claim in self.store.get_pending_reward_claims()
        ):
            raise ServiceValidationError(
                "Approve or deny the pending claims of this reward first"
            )
        await self._async_complete_claims(reward)
        await self.store.async_remove_reward(uid)

    async def _async_complete_claims(self, reward: Reward) -> None:
        """Store the name and cost on claims from before these were stored."""
        for claim in self.store.get_all_reward_claims():
            if claim.reward_uid == reward.uid and claim.point_cost is None:
                claim.reward_name = reward.name
                claim.point_cost = reward.point_cost
                await self.store.async_update_reward_claim(claim)

    @staticmethod
    def _get_claim_cost(claim: RewardClaim, reward: Reward) -> int:
        """Get the points that were reserved for a claim."""
        return reward.point_cost if claim.point_cost is None else claim.point_cost

    async def async_claim_reward(
        self,
        reward_uid: str,
        person_entity_id: str,
    ) -> str:
        """Create a reward claim pending approval."""
        reward = self.store.get_reward(reward_uid)
        if not reward:
            raise ServiceValidationError("Reward not found")

        if not reward.available:
            raise ServiceValidationError("Reward is not available")

        profile = self.store.get_person_profile(person_entity_id)
        if not profile:
            raise ServiceValidationError("Person profile not found")

        # Validate sufficient points
        available_points = (
            profile.total_points
            - profile.points_spent
            - profile.points_pending_approval
        )

        if available_points < reward.point_cost:
            raise ServiceValidationError(
                f"Insufficient points. Need {reward.point_cost}, have {available_points}"
            )

        # Create claim
        claim = RewardClaim(
            uid=str(uuid.uuid4()),
            reward_uid=reward_uid,
            claimant_person=person_entity_id,
            claimed_at=dt_util.now(),
            reward_name=reward.name,
            point_cost=reward.point_cost,
        )

        # Update pending points
        profile.points_pending_approval += reward.point_cost

        await self.store.async_add_reward_claim(claim)
        await self.store.async_update_person_profile(profile)

        _LOGGER.info(
            "Created reward claim %s for %s (reward: %s)",
            claim.uid,
            person_entity_id,
            reward.name,
        )

        return claim.uid

    async def async_approve_reward(
        self,
        claim_uid: str,
        approver_person_entity_id: str | None,
    ) -> None:
        """Approve a reward claim."""
        claim = self.store.get_reward_claim(claim_uid)
        if not claim:
            raise ServiceValidationError("Reward claim not found")

        if claim.approved:
            raise ServiceValidationError("Reward claim already approved")

        reward = self.store.get_reward(claim.reward_uid)
        if not reward:
            raise ServiceValidationError("Reward not found")

        profile = self.store.get_person_profile(claim.claimant_person)
        if not profile:
            raise ServiceValidationError("Person profile not found")

        # Update claim
        claim.approved = True
        claim.approved_by_person = approver_person_entity_id
        claim.approved_at = dt_util.now()

        # Update points
        point_cost = self._get_claim_cost(claim, reward)
        profile.points_spent += point_cost
        profile.points_pending_approval -= point_cost

        # Mark non-repeatable rewards as unavailable after approval
        if not reward.repeatable:
            reward.available = False
            await self.store.async_update_reward(reward)

        await self.store.async_update_reward_claim(claim)
        await self.store.async_update_person_profile(profile)

        _LOGGER.info(
            "Approved reward claim %s for %s (reward: %s, repeatable: %s)",
            claim_uid,
            claim.claimant_person,
            reward.name,
            reward.repeatable,
        )

        # Fire confetti event if enabled
        if (
            self.config_entry.options.get(CONF_ENABLE_CONFETTI, DEFAULT_ENABLE_CONFETTI)
            and self.config_entry.options.get(
                CONF_CONFETTI_REWARD_APPROVAL, DEFAULT_CONFETTI_REWARD_APPROVAL
            )
        ):
            self.hass.bus.async_fire(
                EVENT_CONFETTI_TRIGGER,
                {
                    "person": claim.claimant_person,
                    "type": "reward_claimed",
                    "reward_name": reward.name,
                    "points": point_cost,
                },
            )

        # Fire reward approved event
        self.hass.bus.async_fire(
            EVENT_REWARD_APPROVED,
            {
                "claim_uid": claim_uid,
                "person": claim.claimant_person,
                "reward_uid": reward.uid,
                "reward_name": reward.name,
                "points": point_cost,
            },
        )

    async def async_deny_reward(self, claim_uid: str) -> None:
        """Deny a reward claim."""
        claim = self.store.get_reward_claim(claim_uid)
        if not claim:
            raise ServiceValidationError("Reward claim not found")

        if claim.approved:
            raise ServiceValidationError("Cannot deny an approved reward claim")

        reward = self.store.get_reward(claim.reward_uid)
        if not reward:
            raise ServiceValidationError("Reward not found")

        profile = self.store.get_person_profile(claim.claimant_person)
        if not profile:
            raise ServiceValidationError("Person profile not found")

        # Release pending points
        profile.points_pending_approval -= self._get_claim_cost(claim, reward)

        await self.store.async_update_person_profile(profile)
        await self.store.async_remove_reward_claim(claim_uid)

        _LOGGER.info(
            "Denied reward claim %s for %s (reward: %s)",
            claim_uid,
            claim.claimant_person,
            reward.name,
        )

    async def async_adjust_points(
        self,
        person_entity_id: str,
        amount: int,
        reason: str | None = None,
    ) -> None:
        """Manually adjust points for a person."""
        profile = self.store.get_person_profile(person_entity_id)
        if not profile:
            raise ServiceValidationError("Person profile not found")

        profile.total_points += amount

        # Ensure points don't go negative
        profile.total_points = max(profile.total_points, 0)

        await self.store.async_update_person_profile(profile)

        _LOGGER.info(
            "Adjusted points for %s by %d (reason: %s)",
            person_entity_id,
            amount,
            reason or "Manual adjustment",
        )

    # Person profile management
    def get_person_profile(self, person_entity_id: str) -> PersonProfile | None:
        """Get a person profile."""
        return self.store.get_person_profile(person_entity_id)

    async def async_create_person_profile(
        self,
        person_entity_id: str,
        display_name: str,
    ) -> None:
        """Create a new person profile."""
        profile = PersonProfile(
            person_entity_id=person_entity_id,
            display_name=display_name,
        )
        await self.store.async_add_person_profile(profile)

    def restore_person_points(self, person_entity_id: str, total_points: int) -> None:
        """Restore points from saved state (used by sensor restoration)."""
        profile = self.store.get_person_profile(person_entity_id)
        if profile:
            profile.total_points = total_points

    # Data retrieval methods for services
    def _combine_task_data(self, item: TodoItem, meta: TaskMetadata) -> dict[str, Any]:
        """Combine TodoItem and TaskMetadata into a single dict."""
        return {
            "uid": item.uid,
            "summary": meta.name,  # Use name from metadata as source of truth
            "status": str(item.status) if item.status else "needs_action",
            "due": item.due.isoformat() if item.due else None,
            "description": item.description,
            "task_type": meta.task_type.value,
            "points": meta.points,
            "assigned_to_person": meta.assigned_to_person,
            "assigned_by_person": meta.assigned_by_person,
            "up_for_grabs": meta.up_for_grabs,
            "created_at": meta.created_at.isoformat(),
            "completed_at": meta.completed_at.isoformat() if meta.completed_at else None,
            "recurrence": meta.recurrence.to_dict() if meta.recurrence else None,
        }

    def get_task_with_metadata(self, uid: str) -> dict[str, Any] | None:
        """Get combined task data for a specific UID.

        The UID of a repeating task gives its most recent instance.
        """
        task_meta = self.store.get_task_metadata(uid)
        if task_meta and task_meta.repeats:
            uid = max(
                (
                    item.uid
                    for items in self._todo_items.values()
                    for item in items
                    if item.uid and item.uid.startswith(f"{uid}_")
                ),
                default=uid,
            )

        # Search through all person task lists
        for person_items in self._todo_items.values():
            for item in person_items:
                if item.uid == uid:
                    meta = self.store.get_task_metadata(uid)
                    if meta:
                        return self._combine_task_data(item, meta)
                    return None
        return None

    def get_task_definitions(self) -> list[dict[str, Any]]:
        """Get one-time tasks, and repeating tasks with their last instance."""
        definitions = []
        for task_meta in self.store.get_all_task_metadata():
            if self._get_instance_day(task_meta.uid):
                continue
            current: TaskMetadata | None = task_meta
            if task_meta.repeats:
                uid = self._get_last_instance_uid(task_meta)
                current = self.store.get_task_metadata(uid) if uid else None
            data = task_meta.to_dict()
            definitions.append(
                {
                    key: data[key]
                    for key in (
                        "uid",
                        "name",
                        "task_type",
                        "points",
                        "description",
                        "due",
                        "assigned_to_person",
                        "assigned_by_person",
                        "up_for_grabs",
                        "last_instance",
                        "created_at",
                    )
                }
                | {
                    "repeats": task_meta.repeats,
                    "recurrence": data["recurrence"] if task_meta.repeats else None,
                    # None when a repeating task has no instance at the moment
                    "status": current
                    and ("completed" if current.completed_at else "needs_action"),
                    # Who has the last instance of a task that is up for grabs
                    "claimed_by": (
                        current.assigned_to_person
                        if current and task_meta.up_for_grabs
                        else None
                    ),
                }
            )
        return definitions

    def get_all_tasks_filtered(
        self,
        person_entity_id: str | None = None,
        task_type: TaskType | None = None,
        status: str | None = None,
        up_for_grabs: bool | None = None,
        include_completed: bool = False,
    ) -> list[dict[str, Any]]:
        """Get all tasks with optional filters."""
        results = []

        # Determine which person lists to search
        if person_entity_id:
            person_lists = {person_entity_id: self._todo_items.get(person_entity_id, [])}
        else:
            person_lists = self._todo_items

        for person_id, items in person_lists.items():
            for item in items:
                if not item.uid:
                    continue

                meta = self.store.get_task_metadata(item.uid)
                if not meta:
                    continue

                # Apply filters
                if task_type and meta.task_type != task_type:
                    continue

                if status and str(item.status) != status:
                    continue

                if up_for_grabs is not None and meta.up_for_grabs != up_for_grabs:
                    continue

                if not include_completed and item.status == TodoItemStatus.COMPLETED:
                    continue

                results.append(self._combine_task_data(item, meta))

        return results

    async def async_claim_task(
        self,
        task_uid: str,
        person_entity_id: str,
    ) -> None:
        """Claim an up-for-grabs task for a person."""
        task_meta = self.store.get_task_metadata(task_uid)
        if not task_meta:
            raise ServiceValidationError("Task not found")

        if not task_meta.up_for_grabs:
            raise ServiceValidationError("Task is not up for grabs")

        if not self._is_listed(task_meta):
            raise ServiceValidationError("This task can not be claimed at the moment")

        if not self.store.get_person_profile(person_entity_id):
            raise ServiceValidationError("Person profile not found")

        task_meta.assigned_to_person = person_entity_id
        task_meta.up_for_grabs = False  # No longer claimable after being claimed

        await self.store.async_update_task_metadata(task_meta)
        self.refresh_person_tasks(None)
        self.refresh_person_tasks(person_entity_id)

        _LOGGER.info("Task %s claimed by %s", task_uid, person_entity_id)

    async def get_person_statistics(self, person_entity_id: str) -> dict[str, Any]:
        """Get comprehensive statistics for a person."""
        profile = self.store.get_person_profile(person_entity_id)
        if not profile:
            return {}

        # Count active tasks
        tasks = self._todo_items.get(person_entity_id, [])
        active_tasks = [t for t in tasks if t.status != TodoItemStatus.COMPLETED]
        active_count = len(active_tasks)

        # Count completed tasks today
        today = dt_util.now().date()
        completed_today = [
            t
            for t in tasks
            if t.status == TodoItemStatus.COMPLETED and self.is_task_for_today(t, today)
        ]
        completed_today_count = len(completed_today)

        # Calculate total points available from active tasks
        total_points_available = sum(
            self.store.get_task_metadata(t.uid).points
            for t in active_tasks
            if t.uid and self.store.get_task_metadata(t.uid)
        )

        # Count pending reward claims
        pending_claims = [
            claim
            for claim in self.store.get_all_reward_claims()
            if claim.claimant_person == person_entity_id and not claim.approved
        ]
        pending_claims_count = len(pending_claims)

        return {
            "person_entity_id": person_entity_id,
            "display_name": profile.display_name,
            "points": {
                "total_points": profile.total_points,
                "points_spent": profile.points_spent,
                "points_pending_approval": profile.points_pending_approval,
                "points_available": (
                    profile.total_points
                    - profile.points_spent
                    - profile.points_pending_approval
                ),
            },
            "tasks": {
                "active_count": active_count,
                "completed_today_count": completed_today_count,
                "total_points_available": total_points_available,
            },
            "pending_claims_count": pending_claims_count,
            "all_daily_tasks_complete": self._all_daily_tasks_complete(
                person_entity_id
            ),
        }
