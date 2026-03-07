"""Sensor platform for Chore Tracker integration."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
import logging
from typing import TYPE_CHECKING, Any

from homeassistant.components.sensor import (
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import CONF_PERSONS
from .coordinator import ChoreTrackerCoordinator
from .models import PersonProfile

if TYPE_CHECKING:
    from . import ChoreTrackerConfigEntry

_LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True, kw_only=True)
class ChoreTrackerSensorEntityDescription(SensorEntityDescription):
    """Describes a Chore Tracker sensor entity."""

    value_fn: Callable[[PersonProfile], int]
    is_primary: bool = False  # Primary sensor gets extra attributes and state restore


SENSOR_DESCRIPTIONS: tuple[ChoreTrackerSensorEntityDescription, ...] = (
    ChoreTrackerSensorEntityDescription(
        key="total_points",
        translation_key="total_points",
        icon="mdi:star",
        state_class=SensorStateClass.TOTAL_INCREASING,
        native_unit_of_measurement="points",
        value_fn=lambda profile: profile.total_points,
        is_primary=True,
    ),
    ChoreTrackerSensorEntityDescription(
        key="points_available",
        translation_key="points_available",
        icon="mdi:star-check",
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement="points",
        value_fn=lambda profile: (
            profile.total_points
            - profile.points_spent
            - profile.points_pending_approval
        ),
    ),
    ChoreTrackerSensorEntityDescription(
        key="points_spent",
        translation_key="points_spent",
        icon="mdi:star-minus",
        state_class=SensorStateClass.TOTAL_INCREASING,
        native_unit_of_measurement="points",
        value_fn=lambda profile: profile.points_spent,
    ),
    ChoreTrackerSensorEntityDescription(
        key="points_pending",
        translation_key="points_pending",
        icon="mdi:star-half-full",
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement="points",
        value_fn=lambda profile: profile.points_pending_approval,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ChoreTrackerConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Chore Tracker sensor platform."""
    coordinator = entry.runtime_data

    # Get selected persons from options
    selected_persons = entry.options.get(CONF_PERSONS, [])

    # Create all sensor types for each person
    entities = [
        ChoreTrackerPointsSensor(coordinator, person_entity_id, description)
        for person_entity_id in selected_persons
        for description in SENSOR_DESCRIPTIONS
    ]

    async_add_entities(entities)


class ChoreTrackerPointsSensor(
    CoordinatorEntity[ChoreTrackerCoordinator], RestoreEntity, SensorEntity
):
    """Sensor tracking a person's points metrics."""

    _attr_has_entity_name = True
    _attr_suggested_display_precision = 0
    entity_description: ChoreTrackerSensorEntityDescription

    def __init__(
        self,
        coordinator: ChoreTrackerCoordinator,
        person_entity_id: str,
        description: ChoreTrackerSensorEntityDescription,
    ) -> None:
        """Initialize the points sensor."""
        super().__init__(coordinator)
        self.entity_description = description
        self._person_entity_id = person_entity_id
        self._attr_unique_id = (
            f"{coordinator.config_entry.entry_id}_{person_entity_id}_{description.key}"
        )

        # Get person name for entity naming
        person_state = coordinator.hass.states.get(person_entity_id)
        if person_state:
            self._person_name = person_state.attributes.get(
                "friendly_name", person_entity_id
            )
        else:
            self._person_name = person_entity_id

        # Set entity name based on description key
        self._attr_name = f"{self._person_name} {description.key.replace('_', ' ')}"

    @property
    def native_value(self) -> int | None:
        """Return the sensor value."""
        profile = self.coordinator.get_person_profile(self._person_entity_id)
        if not profile:
            return 0
        return self.entity_description.value_fn(profile)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return additional state attributes (only for primary sensor)."""
        if not self.entity_description.is_primary:
            return {"person_entity_id": self._person_entity_id}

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
        return (
            super().available
            and self.coordinator.get_person_profile(self._person_entity_id) is not None
        )

    async def async_added_to_hass(self) -> None:
        """Handle entity added to hass."""
        await super().async_added_to_hass()

        # Only restore state for the primary (total_points) sensor
        if not self.entity_description.is_primary:
            return

        if (last_state := await self.async_get_last_state()) is not None:
            if last_state.state not in (STATE_UNKNOWN, STATE_UNAVAILABLE):
                try:
                    restored_points = int(last_state.state)
                    _LOGGER.debug(
                        "Restoring points for %s: %d",
                        self._person_entity_id,
                        restored_points,
                    )

                    profile = self.coordinator.get_person_profile(self._person_entity_id)
                    if profile and profile.total_points < restored_points:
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
                    if last_state.attributes and profile:
                        if "points_spent" in last_state.attributes:
                            profile.points_spent = int(
                                last_state.attributes["points_spent"]
                            )
                        if "points_pending_approval" in last_state.attributes:
                            profile.points_pending_approval = int(
                                last_state.attributes["points_pending_approval"]
                            )
                        await self.coordinator.store.async_update_person_profile(
                            profile
                        )

                except (ValueError, TypeError) as err:
                    _LOGGER.warning(
                        "Could not restore points for %s: %s",
                        self._person_entity_id,
                        err,
                    )
