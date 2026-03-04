"""Frontend registration for Chore Tracker Lovelace cards."""

from __future__ import annotations

import json
import logging
from pathlib import Path

from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.core import HomeAssistant, callback

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

URL_BASE = "/chore_tracker_static"
CARD_FILES = [
    "chore-tracker-card.js",
    "chore-tracker-task-list-card.js",
    "chore-tracker-assign-card.js",
    "chore-tracker-reward-claim-card.js",
]

# Storage keys for tracking registered resources
DATA_FRONTEND_REGISTERED = f"{DOMAIN}_frontend_registered"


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
    2. Adding JS URLs to the frontend with version-based cache busting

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

    # Register each card JS file with the frontend
    # Use simple version-based cache busting - the version in manifest.json
    # should be updated when card files change
    for card_file in existing_files:
        url = f"{URL_BASE}/{card_file}?v={version}"
        add_extra_js_url(hass, url, es5=False)
        _LOGGER.debug("Registered Lovelace card URL: %s", url)

    # Mark as registered
    hass.data[DATA_FRONTEND_REGISTERED] = True

    _LOGGER.info(
        "Chore Tracker frontend registered: %d cards (version %s)",
        len(existing_files),
        version,
    )

    return True


@callback
def async_unregister_frontend(hass: HomeAssistant) -> None:
    """Clean up frontend registration data.

    Note: There's no way to unregister extra JS URLs or static paths
    in Home Assistant, so this just cleans up our tracking data.
    A full restart is needed to fully remove the resources.
    """
    hass.data.pop(DATA_FRONTEND_REGISTERED, None)
    _LOGGER.debug("Cleaned up frontend registration data")
