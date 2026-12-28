"""Todo platform for Chore Tracker integration."""

from __future__ import annotations

import logging
import uuid
from dataclasses import replace
from typing import TYPE_CHECKING

from homeassistant.components.todo import TodoItem, TodoItemStatus, TodoListEntity, TodoListEntityFeature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import CONF_PERSONS, TaskType
from .coordinator import ChoreTrackerCoordinator

if TYPE_CHECKING:
    from . import ChoreTrackerConfigEntry

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ChoreTrackerConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Chore Tracker todo platform."""
    coordinator = entry.runtime_data

    # Get selected persons from options
    selected_persons = entry.options.get(CONF_PERSONS, [])

    # Create one todo list entity per person
    entities = [
        ChoreTrackerTodoList(coordinator, person_entity_id)
        for person_entity_id in selected_persons
    ]

    async_add_entities(entities)


class ChoreTrackerTodoList(CoordinatorEntity[ChoreTrackerCoordinator], TodoListEntity):
    """Todo list entity for a person's tasks and chores."""

    _attr_has_entity_name = True
    _attr_supported_features = (
        TodoListEntityFeature.CREATE_TODO_ITEM
        | TodoListEntityFeature.UPDATE_TODO_ITEM
        | TodoListEntityFeature.DELETE_TODO_ITEM
        | TodoListEntityFeature.SET_DUE_DATE_ON_ITEM
        | TodoListEntityFeature.SET_DESCRIPTION_ON_ITEM
    )

    def __init__(
        self,
        coordinator: ChoreTrackerCoordinator,
        person_entity_id: str,
    ) -> None:
        """Initialize the todo list."""
        super().__init__(coordinator)
        self._person_entity_id = person_entity_id
        self._attr_unique_id = f"{coordinator.config_entry.entry_id}_{person_entity_id}_todo"

        # Get person name for entity
        person_state = coordinator.hass.states.get(person_entity_id)
        if person_state:
            person_name = person_state.attributes.get("friendly_name", person_entity_id)
        else:
            person_name = person_entity_id

        self._attr_name = f"{person_name} tasks and chores"

    @property
    def todo_items(self) -> list[TodoItem]:
        """Return the todo items."""
        return self.coordinator.get_person_tasks(self._person_entity_id)

    async def async_create_todo_item(self, item: TodoItem) -> None:
        """Create a todo item."""
        # Create task with default values
        # Note: Extended metadata (points, recurrence) should be added via services
        await self.coordinator.async_create_task(
            person_entity_id=self._person_entity_id,
            item=replace(item, uid=str(uuid.uuid4())),
            task_type=TaskType.CHORE,  # Default to chore
            points=1,  # Default points
        )

        await self.coordinator.async_request_refresh()

    async def async_update_todo_item(self, item: TodoItem) -> None:
        """Update a todo item."""
        if not item.uid:
            _LOGGER.warning("Cannot update todo item without UID")
            return

        old_status = self.coordinator.get_task_status(item.uid)

        # Update the task
        await self.coordinator.async_update_task(item)

        # Award points if task was completed
        if old_status != TodoItemStatus.COMPLETED and item.status == TodoItemStatus.COMPLETED:
            await self.coordinator.async_award_points(item.uid, self._person_entity_id)

        await self.coordinator.async_request_refresh()

    async def async_delete_todo_items(self, uids: list[str]) -> None:
        """Delete todo items."""
        for uid in uids:
            await self.coordinator.async_delete_task(uid)

        await self.coordinator.async_request_refresh()

    async def async_added_to_hass(self) -> None:
        """When entity is added to hass."""
        await super().async_added_to_hass()

        # Initial load of todo items
        self._async_update_todo_items()

    def _handle_coordinator_update(self) -> None:
        """Handle updated data from the coordinator."""
        self._async_update_todo_items()
        super()._handle_coordinator_update()

    def _async_update_todo_items(self) -> None:
        """Update todo items from task metadata."""
        # Get all task metadata for this person
        task_metas = self.coordinator.store.get_person_task_metadata(self._person_entity_id)

        # Build todo items
        todo_items = []
        for task_meta in task_metas:
            # Check if we already have this task in coordinator's cache
            existing_tasks = self.coordinator.get_person_tasks(self._person_entity_id)
            existing_item = None
            for item in existing_tasks:
                if item.uid == task_meta.uid:
                    existing_item = item
                    break

            if not existing_item:
                # Create new TodoItem from metadata
                # Determine status based on completion
                status = (
                    TodoItemStatus.COMPLETED
                    if task_meta.completed_at
                    else TodoItemStatus.NEEDS_ACTION
                )

                # Build description with metadata
                description_parts = [f"Type: {task_meta.task_type}", f"Points: {task_meta.points}"]

                if task_meta.recurrence:
                    description_parts.append(f"Recurrence: {task_meta.recurrence.frequency}")

                if task_meta.assigned_by_person:
                    description_parts.append(f"Assigned by: {task_meta.assigned_by_person}")

                if task_meta.up_for_grabs:
                    description_parts.append("Up for grabs!")

                item = TodoItem(
                    uid=task_meta.uid,
                    summary=task_meta.name,  # Use stored name from metadata
                    status=status,
                    description=" | ".join(description_parts),
                )
                todo_items.append(item)
            else:
                todo_items.append(existing_item)

        # Update coordinator's cache
        self.coordinator.set_person_tasks(self._person_entity_id, todo_items)
