"""Frontend registration for Chore Tracker Lovelace cards."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from homeassistant.components import frontend, panel_custom
from homeassistant.components.http import StaticPathConfig
from homeassistant.components.lovelace.const import LOVELACE_DATA
from homeassistant.components.lovelace.resources import ResourceStorageCollection
from homeassistant.core import HomeAssistant, callback
from homeassistant.loader import async_get_integration

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

URL_BASE = "/chore_tracker_static"
CARD_FILES = [
    "chore-tracker-card.js",
    "chore-tracker-task-list-card.js",
    "chore-tracker-assign-card.js",
    "chore-tracker-reward-claim-card.js",
    "chore-tracker-reward-approval-card.js",
]

PANEL_FILE = "chore-tracker-panel.js"
PANEL_URL_PATH = "chore-tracker"

# Storage keys for tracking registered resources
DATA_FRONTEND_REGISTERED = f"{DOMAIN}_frontend_registered"
DATA_RESOURCE_IDS = f"{DOMAIN}_resource_ids"


async def async_register_frontend(hass: HomeAssistant) -> bool:
    """Register the Lovelace card frontend resources.

    This function handles:
    1. Static path registration for serving JS files
    2. Registering card URLs as Lovelace resources

    This should be called from async_setup (not async_setup_entry) to ensure
    frontend resources are registered as early as possible.

    Returns True if registration was successful, False otherwise.
    """
    # Check if already registered - this makes the function idempotent
    if hass.data.get(DATA_FRONTEND_REGISTERED):
        _LOGGER.debug("Frontend already registered, skipping")
        return True

    # Get the www folder path relative to this file
    www_path = Path(__file__).parent / "www"

    if not www_path.exists():
        _LOGGER.error("Frontend www folder not found at %s", www_path)
        return False

    # Check which files actually exist
    existing_files: list[str] = []
    for card_file in CARD_FILES:
        file_path = www_path / card_file
        if file_path.exists():
            existing_files.append(card_file)
        else:
            _LOGGER.warning("Card file not found: %s", file_path)

    if not existing_files:
        _LOGGER.error("No card files found in %s", www_path)
        return False

    integration = await async_get_integration(hass, DOMAIN)
    version = str(integration.version)

    # Register static path for serving files
    try:
        await hass.http.async_register_static_paths(
            [StaticPathConfig(URL_BASE, str(www_path), cache_headers=False)]
        )
        _LOGGER.debug("Registered static path: %s -> %s", URL_BASE, www_path)
    except ValueError:
        # Path already registered (can happen on reload or after restart)
        _LOGGER.debug("Static path already registered: %s", URL_BASE)

    # Register as Lovelace resources
    resource_ids = await _async_register_lovelace_resources(
        hass, existing_files, version
    )

    # Store resource IDs for potential cleanup
    hass.data[DATA_RESOURCE_IDS] = resource_ids
    hass.data[DATA_FRONTEND_REGISTERED] = True

    _LOGGER.info(
        "Chore Tracker frontend registered: %d cards (version %s)",
        len(existing_files),
        version,
    )

    return True


async def async_register_panel(hass: HomeAssistant) -> None:
    """Add the page where admins manage tasks and rewards to the sidebar."""
    integration = await async_get_integration(hass, DOMAIN)
    await panel_custom.async_register_panel(
        hass,
        frontend_url_path=PANEL_URL_PATH,
        webcomponent_name="chore-tracker-panel",
        sidebar_title="Chore Tracker",
        sidebar_icon="mdi:broom",
        module_url=f"{URL_BASE}/{PANEL_FILE}?v={integration.version}",
        require_admin=True,
    )


@callback
def async_remove_panel(hass: HomeAssistant) -> None:
    """Remove the page from the sidebar."""
    frontend.async_remove_panel(hass, PANEL_URL_PATH)


async def _async_register_lovelace_resources(
    hass: HomeAssistant,
    card_files: list[str],
    version: str,
) -> list[str]:
    """Register card files as Lovelace resources, or update their version.

    Returns list of resource IDs that were created.
    """
    resource_ids: list[str] = []

    # Get the Lovelace data
    lovelace_data = hass.data.get(LOVELACE_DATA)
    if lovelace_data is None:
        _LOGGER.warning(
            "Lovelace not initialized yet; resources may need manual registration"
        )
        return resource_ids

    resources = lovelace_data.resources

    # Check if we're in storage mode (only ResourceStorageCollection supports creating)
    if not isinstance(resources, ResourceStorageCollection):
        _LOGGER.info(
            "Lovelace is in YAML mode; add resources manually to configuration.yaml"
        )
        return resource_ids

    # Loads the collection and marks it as loaded, which async_load does not
    await resources.async_get_info()

    # Group by URL without the version, so resources from older versions match
    existing: dict[str, list[dict[str, Any]]] = {}
    for item in resources.async_items():
        existing.setdefault(item["url"].split("?")[0], []).append(item)

    for card_file in card_files:
        base_url = f"{URL_BASE}/{card_file}"
        url = f"{base_url}?v={version}"

        if base_url in existing:
            for item in existing[base_url]:
                if item["url"] != url:
                    # Browsers keep using their cached card until the URL changes
                    await resources.async_update_item(item["id"], {"url": url})
                    _LOGGER.debug("Updated Lovelace resource: %s", url)
            continue

        try:
            item = await resources.async_create_item({
                "res_type": "module",
                "url": url,
            })
            resource_ids.append(item["id"])
            _LOGGER.debug("Registered Lovelace resource: %s", url)
        except (ValueError, KeyError, TypeError) as err:
            _LOGGER.warning("Failed to register resource %s: %s", url, err)

    return resource_ids


@callback
def async_unregister_frontend(hass: HomeAssistant) -> None:
    """Clean up frontend registration data.

    Note: We intentionally don't remove the Lovelace resources on unload
    because that would break dashboards until HA restarts. Resources
    persist in Lovelace storage and can be managed via the UI.
    """
    hass.data.pop(DATA_FRONTEND_REGISTERED, None)
    hass.data.pop(DATA_RESOURCE_IDS, None)
    _LOGGER.debug("Cleaned up frontend registration data")
