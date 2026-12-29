"""Todo platform for Chore Tracker integration."""

from __future__ import annotations

import logging
import uuid
from dataclasses import replace
from typing import TYPE_CHECKING, Any

from homeassistant.components.todo import TodoItem, TodoItemStatus, TodoListEntity, TodoListEntityFeature
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import Unauthorized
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
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return the attributes that the cards use.

        The person is how they find the tracked people and their lists. The tasks
        that are up for grabs are in no list, so this tells when they change.
        """
        return {
            "person_entity_id": self._person_entity_id,
            "up_for_grabs": [
                item.summary for item in self.coordinator.get_person_tasks(None)
            ],
        }

    @property
    def todo_items(self) -> list[TodoItem]:
        """Return the todo items."""
        return self.coordinator.get_person_tasks(self._person_entity_id)

    async def _async_require_admin(self) -> None:
        """Raise if a user who is not an admin made the current call.

        Tasks pay points, so other users can only check and uncheck them.
        Automations have no user and are allowed, as for admin actions.
        """
        if self._context and self._context.user_id:
            user = await self.hass.auth.async_get_user(self._context.user_id)
            if user is None or not user.is_admin:
                raise Unauthorized(context=self._context, entity_id=self.entity_id)

    async def async_create_todo_item(self, item: TodoItem) -> None:
        """Create a todo item."""
        await self._async_require_admin()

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

        old_item = next((i for i in self.todo_items if i.uid == item.uid), None)
        if old_item is None or (
            (item.summary, item.due, item.description or None)
            != (old_item.summary, old_item.due, old_item.description or None)
        ):
            await self._async_require_admin()

        old_status = self.coordinator.get_task_status(item.uid)

        # Update the task
        await self.coordinator.async_update_task(item)

        if item.status != old_status:
            await self.coordinator.async_set_task_completed(
                item.uid, item.status == TodoItemStatus.COMPLETED
            )

        await self.coordinator.async_request_refresh()

    async def async_delete_todo_items(self, uids: list[str]) -> None:
        """Delete todo items."""
        await self._async_require_admin()

        for uid in uids:
            await self.coordinator.async_delete_task(uid)

        await self.coordinator.async_request_refresh()

    async def async_added_to_hass(self) -> None:
        """When entity is added to hass."""
        await super().async_added_to_hass()

        # Initial load of todo items
        self.coordinator.refresh_person_tasks(self._person_entity_id)

    def _handle_coordinator_update(self) -> None:
        """Handle updated data from the coordinator."""
        self.coordinator.refresh_person_tasks(self._person_entity_id)
        super()._handle_coordinator_update()
