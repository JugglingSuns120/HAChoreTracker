"""Config flow for Chore Tracker integration."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import callback
from homeassistant.helpers import config_validation as cv

from .const import (
    CONF_AUTO_DELETE_COMPLETED_DAYS,
    CONF_CONFETTI_DAILY_COMPLETION,
    CONF_CONFETTI_REWARD_APPROVAL,
    CONF_DEFAULT_CHORE_POINTS,
    CONF_DEFAULT_DAILY_TASK_POINTS,
    CONF_DEFAULT_REWARD_GOAL_POINTS,
    CONF_ENABLE_CONFETTI,
    CONF_PERSONS,
    CONF_REQUIRE_REWARD_APPROVAL,
    CONF_UPDATE_INTERVAL,
    DEFAULT_AUTO_DELETE_COMPLETED_DAYS,
    DEFAULT_CHORE_POINTS,
    DEFAULT_CONFETTI_DAILY_COMPLETION,
    DEFAULT_CONFETTI_REWARD_APPROVAL,
    DEFAULT_DAILY_TASK_POINTS,
    DEFAULT_ENABLE_CONFETTI,
    DEFAULT_REQUIRE_REWARD_APPROVAL,
    DEFAULT_REWARD_GOAL_POINTS,
    DEFAULT_UPDATE_INTERVAL,
    DOMAIN,
)


class ChoreTrackerConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Chore Tracker."""

    VERSION = 1
    MINOR_VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the initial step."""
        # Only allow one instance
        if self._async_current_entries():
            return self.async_abort(reason="single_instance_allowed")

        if user_input is not None:
            return self.async_create_entry(
                title="Chore Tracker",
                data={},
                options={CONF_PERSONS: []},
            )

        return self.async_show_form(step_id="user")

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle reconfiguration of the integration."""
        if user_input is not None:
            return self.async_update_reload_and_abort(
                self._get_reconfigure_entry(),
                options=user_input,
            )

        # Get current config entry being reconfigured
        entry = self._get_reconfigure_entry()
        current_options = entry.options

        # Get person entities
        person_entities = {}
        for state in self.hass.states.async_all("person"):
            friendly_name = state.attributes.get("friendly_name", state.entity_id)
            person_entities[state.entity_id] = friendly_name

        if not person_entities:
            return self.async_abort(reason="no_persons_found")

        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self._build_reconfigure_schema(current_options, person_entities),
        )

    def _build_reconfigure_schema(
        self, current_options: dict, person_entities: dict
    ) -> vol.Schema:
        """Build the reconfiguration schema."""
        return vol.Schema(
            {
                vol.Optional(
                    CONF_PERSONS,
                    default=current_options.get(CONF_PERSONS, []),
                ): cv.multi_select(person_entities),
                vol.Optional(
                    CONF_DEFAULT_DAILY_TASK_POINTS,
                    default=current_options.get(
                        CONF_DEFAULT_DAILY_TASK_POINTS, DEFAULT_DAILY_TASK_POINTS
                    ),
                ): vol.All(vol.Coerce(int), vol.Range(min=1, max=100)),
                vol.Optional(
                    CONF_DEFAULT_CHORE_POINTS,
                    default=current_options.get(
                        CONF_DEFAULT_CHORE_POINTS, DEFAULT_CHORE_POINTS
                    ),
                ): vol.All(vol.Coerce(int), vol.Range(min=1, max=100)),
                vol.Optional(
                    CONF_DEFAULT_REWARD_GOAL_POINTS,
                    default=current_options.get(
                        CONF_DEFAULT_REWARD_GOAL_POINTS, DEFAULT_REWARD_GOAL_POINTS
                    ),
                ): vol.All(vol.Coerce(int), vol.Range(min=1, max=100)),
                vol.Optional(
                    CONF_UPDATE_INTERVAL,
                    default=current_options.get(
                        CONF_UPDATE_INTERVAL, DEFAULT_UPDATE_INTERVAL
                    ),
                ): vol.All(vol.Coerce(int), vol.Range(min=1, max=60)),
                vol.Optional(
                    CONF_ENABLE_CONFETTI,
                    default=current_options.get(CONF_ENABLE_CONFETTI, DEFAULT_ENABLE_CONFETTI),
                ): cv.boolean,
                vol.Optional(
                    CONF_CONFETTI_DAILY_COMPLETION,
                    default=current_options.get(
                        CONF_CONFETTI_DAILY_COMPLETION, DEFAULT_CONFETTI_DAILY_COMPLETION
                    ),
                ): cv.boolean,
                vol.Optional(
                    CONF_CONFETTI_REWARD_APPROVAL,
                    default=current_options.get(
                        CONF_CONFETTI_REWARD_APPROVAL, DEFAULT_CONFETTI_REWARD_APPROVAL
                    ),
                ): cv.boolean,
                vol.Optional(
                    CONF_REQUIRE_REWARD_APPROVAL,
                    default=current_options.get(
                        CONF_REQUIRE_REWARD_APPROVAL, DEFAULT_REQUIRE_REWARD_APPROVAL
                    ),
                ): cv.boolean,
                vol.Optional(
                    CONF_AUTO_DELETE_COMPLETED_DAYS,
                    default=current_options.get(
                        CONF_AUTO_DELETE_COMPLETED_DAYS, DEFAULT_AUTO_DELETE_COMPLETED_DAYS
                    ),
                ): vol.All(vol.Coerce(int), vol.Range(min=0, max=365)),
            }
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> ChoreTrackerOptionsFlow:
        """Get the options flow for this handler."""
        return ChoreTrackerOptionsFlow()


class ChoreTrackerOptionsFlow(OptionsFlow):
    """Handle options flow for Chore Tracker."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Manage the options."""
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)

        # Get all person entities
        person_entities = self._get_person_entities()
        if not person_entities:
            return self.async_abort(reason="no_persons_found")

        # Get current options
        current_options = self.config_entry.options

        return self.async_show_form(
            step_id="init",
            data_schema=self._build_options_schema(current_options, person_entities),
        )

    def _get_person_entities(self) -> dict[str, str]:
        """Get all person entities as a dict of entity_id: friendly_name."""
        person_entities = {}
        for state in self.hass.states.async_all("person"):
            friendly_name = state.attributes.get("friendly_name", state.entity_id)
            person_entities[state.entity_id] = friendly_name
        return person_entities

    def _build_options_schema(
        self, current_options: dict, person_entities: dict
    ) -> vol.Schema:
        """Build the options schema."""
        return vol.Schema(
            {
                vol.Optional(
                    CONF_PERSONS,
                    default=current_options.get(CONF_PERSONS, []),
                ): cv.multi_select(person_entities),
                vol.Optional(
                    CONF_DEFAULT_DAILY_TASK_POINTS,
                    default=current_options.get(
                        CONF_DEFAULT_DAILY_TASK_POINTS, DEFAULT_DAILY_TASK_POINTS
                    ),
                ): vol.All(vol.Coerce(int), vol.Range(min=1, max=100)),
                vol.Optional(
                    CONF_DEFAULT_CHORE_POINTS,
                    default=current_options.get(
                        CONF_DEFAULT_CHORE_POINTS, DEFAULT_CHORE_POINTS
                    ),
                ): vol.All(vol.Coerce(int), vol.Range(min=1, max=100)),
                vol.Optional(
                    CONF_DEFAULT_REWARD_GOAL_POINTS,
                    default=current_options.get(
                        CONF_DEFAULT_REWARD_GOAL_POINTS, DEFAULT_REWARD_GOAL_POINTS
                    ),
                ): vol.All(vol.Coerce(int), vol.Range(min=1, max=100)),
                vol.Optional(
                    CONF_UPDATE_INTERVAL,
                    default=current_options.get(
                        CONF_UPDATE_INTERVAL, DEFAULT_UPDATE_INTERVAL
                    ),
                ): vol.All(vol.Coerce(int), vol.Range(min=1, max=60)),
                vol.Optional(
                    CONF_ENABLE_CONFETTI,
                    default=current_options.get(CONF_ENABLE_CONFETTI, DEFAULT_ENABLE_CONFETTI),
                ): cv.boolean,
                vol.Optional(
                    CONF_CONFETTI_DAILY_COMPLETION,
                    default=current_options.get(
                        CONF_CONFETTI_DAILY_COMPLETION, DEFAULT_CONFETTI_DAILY_COMPLETION
                    ),
                ): cv.boolean,
                vol.Optional(
                    CONF_CONFETTI_REWARD_APPROVAL,
                    default=current_options.get(
                        CONF_CONFETTI_REWARD_APPROVAL, DEFAULT_CONFETTI_REWARD_APPROVAL
                    ),
                ): cv.boolean,
                vol.Optional(
                    CONF_REQUIRE_REWARD_APPROVAL,
                    default=current_options.get(
                        CONF_REQUIRE_REWARD_APPROVAL, DEFAULT_REQUIRE_REWARD_APPROVAL
                    ),
                ): cv.boolean,
                vol.Optional(
                    CONF_AUTO_DELETE_COMPLETED_DAYS,
                    default=current_options.get(
                        CONF_AUTO_DELETE_COMPLETED_DAYS, DEFAULT_AUTO_DELETE_COMPLETED_DAYS
                    ),
                ): vol.All(vol.Coerce(int), vol.Range(min=0, max=365)),
            }
        )
