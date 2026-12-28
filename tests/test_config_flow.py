"""Test the config and options flow."""

from custom_components.chore_tracker.const import CONF_PERSONS, DOMAIN
from pytest_homeassistant.common import MockConfigEntry

from homeassistant.config_entries import SOURCE_USER, ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.loader import async_get_integration

from . import PERSON  # noqa: TID251


async def test_user_flow(hass: HomeAssistant) -> None:
    """Test setting up the integration."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM

    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Chore Tracker"


async def test_single_instance(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    """Test only one entry can be added."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "single_instance_allowed"


async def test_options_flow(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    """Test changing options."""
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.FORM

    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_PERSONS: [PERSON], "update_interval": 10}
    )
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options["update_interval"] == 10
    assert entry.state is ConfigEntryState.LOADED


async def test_reconfigure_flow(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    """Test reconfiguring the entry."""
    result = await entry.start_reconfigure_flow(hass)
    assert result["type"] is FlowResultType.FORM

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_PERSONS: [PERSON], "update_interval": 10}
    )
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert entry.options["update_interval"] == 10


async def test_listed_as_integration(hass: HomeAssistant) -> None:
    """Test the integration is not listed as a helper."""
    integration = await async_get_integration(hass, DOMAIN)
    assert integration.integration_type == "service"
