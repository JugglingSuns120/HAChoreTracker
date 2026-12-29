"""Fixtures for the Chore Tracker tests."""

from collections.abc import Generator
from typing import Any
from unittest.mock import patch

from custom_components.chore_tracker.const import CONF_PERSONS, DOMAIN
from freezegun.api import FrozenDateTimeFactory
import pytest
from pytest_homeassistant.common import MockConfigEntry

from homeassistant.auth.models import User
from homeassistant.core import Context, HomeAssistant

from . import PERSON, TODAY  # noqa: TID251


@pytest.fixture(autouse=True)
def frozen_time(freezer: FrozenDateTimeFactory) -> None:
    """Freeze time, so tests do not depend on the day they run."""
    freezer.move_to(f"{TODAY} 12:00:00+00:00")


@pytest.fixture(autouse=True)
def mock_dependencies(hass: HomeAssistant) -> Generator[None]:
    """Skip setting up the frontend, which needs packages the tests do not."""
    for component in ("frontend", "http", "lovelace", "panel_custom", "person"):
        hass.config.components.add(component)
    with patch("custom_components.chore_tracker.async_register_frontend"):
        yield


@pytest.fixture
async def entry(hass: HomeAssistant, hass_storage: dict[str, Any]) -> MockConfigEntry:
    """Set up the integration with one tracked person."""
    hass.states.async_set(PERSON, "home", {"friendly_name": "Kid"})
    config_entry = MockConfigEntry(domain=DOMAIN, options={CONF_PERSONS: [PERSON]})
    config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    return config_entry


@pytest.fixture
def admin_context(hass_admin_user: User) -> Context:
    """Return the context of an admin."""
    return Context(user_id=hass_admin_user.id)


@pytest.fixture
async def kid_context(hass: HomeAssistant, hass_admin_user: User) -> Context:
    """Return the context of a user who is not an admin."""
    # The first user becomes the owner, so this needs the admin to exist
    user = await hass.auth.async_create_user("Kid", group_ids=["system-users"])
    assert not user.is_admin
    return Context(user_id=user.id)
