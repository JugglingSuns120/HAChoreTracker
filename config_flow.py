"""Config flow for Chore Tracker integration."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import callback
from homeassistant.helpers import config_validation as cv

from .const import CONF_PERSONS, DOMAIN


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
        person_entities = {}
        for state in self.hass.states.async_all("person"):
            friendly_name = state.attributes.get("friendly_name", state.entity_id)
            person_entities[state.entity_id] = friendly_name

        if not person_entities:
            return self.async_abort(reason="no_persons_found")

        # Get currently selected persons
        current_persons = self.config_entry.options.get(CONF_PERSONS, [])

        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Optional(
                        CONF_PERSONS,
                        default=current_persons,
                    ): cv.multi_select(person_entities),
                }
            ),
        )
