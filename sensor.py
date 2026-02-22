"""Sensor platform for Chore Tracker integration."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

from homeassistant.components.sensor import SensorEntity, SensorStateClass
from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import CONF_PERSONS
from .coordinator import ChoreTrackerCoordinator

if TYPE_CHECKING:
    from . import ChoreTrackerConfigEntry

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ChoreTrackerConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Chore Tracker sensor platform."""
    coordinator = entry.runtime_data

    # Get selected persons from options
    selected_persons = entry.options.get(CONF_PERSONS, [])

    # Create one points sensor per person
    entities = [
        ChoreTrackerPointsSensor(coordinator, person_entity_id)
        for person_entity_id in selected_persons
    ]

    async_add_entities(entities)


class ChoreTrackerPointsSensor(
    CoordinatorEntity[ChoreTrackerCoordinator], RestoreEntity, SensorEntity
):
    """Sensor tracking a person's points."""

    _attr_has_entity_name = True
    _attr_state_class = SensorStateClass.TOTAL_INCREASING
    _attr_native_unit_of_measurement = "points"
    _attr_icon = "mdi:star"
    _attr_device_class = None  # No standard device class for points
    _attr_suggested_display_precision = 0

    def __init__(
        self,
        coordinator: ChoreTrackerCoordinator,
        person_entity_id: str,
    ) -> None:
        """Initialize the points sensor."""
        super().__init__(coordinator)
        self._person_entity_id = person_entity_id
        self._attr_unique_id = f"{coordinator.config_entry.entry_id}_{person_entity_id}_points"

        # Get person name for entity
        person_state = coordinator.hass.states.get(person_entity_id)
        if person_state:
            person_name = person_state.attributes.get("friendly_name", person_entity_id)
        else:
            person_name = person_entity_id

        self._attr_name = f"{person_name} points"

    @property
    def native_value(self) -> int | None:
        """Return the current total points."""
        profile = self.coordinator.get_person_profile(self._person_entity_id)
        return profile.total_points if profile else 0

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return additional state attributes."""
        profile = self.coordinator.get_person_profile(self._person_entity_id)
        if not profile:
            return {}

        points_available = (
            profile.total_points
            - profile.points_spent
            - profile.points_pending_approval
        )

        return {
            "points_spent": profile.points_spent,
            "points_pending_approval": profile.points_pending_approval,
            "points_available": points_available,
            "person_entity_id": self._person_entity_id,
        }

    @property
    def available(self) -> bool:
        """Return if entity is available."""
        # Entity is available if coordinator is available and person profile exists
        return (
            super().available
            and self.coordinator.get_person_profile(self._person_entity_id) is not None
        )

    async def async_added_to_hass(self) -> None:
        """Handle entity added to hass."""
        await super().async_added_to_hass()

        # Restore previous state
        if (last_state := await self.async_get_last_state()) is not None:
            if last_state.state not in (STATE_UNKNOWN, STATE_UNAVAILABLE):
                try:
                    restored_points = int(last_state.state)
                    _LOGGER.debug(
                        "Restoring points for %s: %d",
                        self._person_entity_id,
                        restored_points,
                    )

                    # Get current profile
                    profile = self.coordinator.get_person_profile(self._person_entity_id)
                    if profile and profile.total_points < restored_points:
                        # Only restore if current value is less than saved
                        # (prevents data loss if points were awarded while HA was down)
                        self.coordinator.restore_person_points(
                            self._person_entity_id,
                            restored_points,
                        )
                        _LOGGER.info(
                            "Restored points for %s from %d to %d",
                            self._person_entity_id,
                            profile.total_points,
                            restored_points,
                        )

                    # Also restore other attributes if available
                    if last_state.attributes:
                        if profile:
                            if "points_spent" in last_state.attributes:
                                profile.points_spent = int(
                                    last_state.attributes["points_spent"]
                                )
                            if "points_pending_approval" in last_state.attributes:
                                profile.points_pending_approval = int(
                                    last_state.attributes["points_pending_approval"]
                                )
                            # Save the updated profile
                            await self.coordinator.store.async_update_person_profile(profile)

                except (ValueError, TypeError) as err:
                    _LOGGER.warning(
                        "Could not restore points for %s: %s",
                        self._person_entity_id,
                        err,
                    )
