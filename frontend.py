"""Frontend registration for Chore Tracker Lovelace cards."""

from __future__ import annotations

import json
import logging
from pathlib import Path

from homeassistant.components.http import StaticPathConfig
from homeassistant.components.lovelace.const import LOVELACE_DATA
from homeassistant.components.lovelace.resources import ResourceStorageCollection
from homeassistant.core import HomeAssistant, callback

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

# Storage keys for tracking registered resources
DATA_FRONTEND_REGISTERED = f"{DOMAIN}_frontend_registered"
DATA_RESOURCE_IDS = f"{DOMAIN}_resource_ids"


def _get_version_from_manifest(www_path: Path) -> str:
    """Get version from manifest.json for cache busting."""
    manifest_path = www_path.parent / "manifest.json"
    try:
        manifest = json.loads(manifest_path.read_text())
        return manifest.get("version", "0.0.0")
    except (OSError, json.JSONDecodeError):
        return "0.0.0"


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

    # Get version for cache busting (use manifest version only)
    version = _get_version_from_manifest(www_path)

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


async def _async_register_lovelace_resources(
    hass: HomeAssistant,
    card_files: list[str],
    version: str,
) -> list[str]:
    """Register card files as Lovelace resources.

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

    # Ensure resources are loaded
    if not resources.loaded:
        await resources.async_load()

    # Get existing resource URLs to avoid duplicates
    existing_urls: set[str] = set()
    for item in resources.async_items():
        # Strip version param from URL for comparison
        url = item.get("url", "")
        base_url = url.split("?")[0]
        existing_urls.add(base_url)

    for card_file in card_files:
        base_url = f"{URL_BASE}/{card_file}"
        url = f"{base_url}?v={version}"

        if base_url in existing_urls:
            _LOGGER.debug("Resource already registered: %s", base_url)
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
