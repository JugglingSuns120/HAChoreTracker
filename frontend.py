"""Frontend registration for Chore Tracker Lovelace cards."""

from __future__ import annotations

import hashlib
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
]

# Storage key for tracking registered resources
DATA_FRONTEND_REGISTERED = f"{DOMAIN}_frontend_registered"
DATA_EXTRA_JS_URLS = f"{DOMAIN}_extra_js_urls"


def _get_file_hash(file_path: Path) -> str:
    """Generate a short hash of file contents for cache busting."""
    try:
        content = file_path.read_bytes()
        return hashlib.md5(content, usedforsecurity=False).hexdigest()[:8]
    except OSError:
        # Fallback to modification time if file can't be read
        try:
            return str(int(file_path.stat().st_mtime))
        except OSError:
            return "0"


def _get_version_from_manifest(www_path: Path) -> str:
    """Get version from manifest.json for cache busting."""
    import json

    manifest_path = www_path.parent / "manifest.json"
    try:
        manifest = json.loads(manifest_path.read_text())
        return manifest.get("version", "0.0.0")
    except (OSError, json.JSONDecodeError):
        return "0.0.0"


async def async_register_frontend(hass: HomeAssistant) -> None:
    """Register the Lovelace card frontend resources.

    This function handles:
    1. Static path registration for serving JS files
    2. Adding JS URLs to the frontend with cache-busting query params
    3. Preventing duplicate registration across restarts
    """
    # Get the www folder path relative to this file
    www_path = Path(__file__).parent / "www"

    if not www_path.exists():
        _LOGGER.error("Frontend www folder not found at %s", www_path)
        return

    # Check which files actually exist
    existing_files = []
    for card_file in CARD_FILES:
        file_path = www_path / card_file
        if file_path.exists():
            existing_files.append(card_file)
        else:
            _LOGGER.warning("Card file not found: %s", file_path)

    if not existing_files:
        _LOGGER.error("No card files found in %s", www_path)
        return

    # Register static path if not already done
    # Static paths persist across frontend reloads, so we only need to do this once
    if not hass.data.get(DATA_FRONTEND_REGISTERED):
        try:
            await hass.http.async_register_static_paths(
                [StaticPathConfig(URL_BASE, str(www_path), cache_headers=False)]
            )
            _LOGGER.debug("Registered static path: %s -> %s", URL_BASE, www_path)
        except ValueError:
            # Path already registered (can happen on reload)
            _LOGGER.debug("Static path already registered: %s", URL_BASE)

    # Get version for cache busting
    version = _get_version_from_manifest(www_path)

    # Build URLs with cache-busting query parameters
    # Use both version and file hash to ensure updates are picked up
    new_urls: set[str] = set()
    for card_file in existing_files:
        file_path = www_path / card_file
        file_hash = await hass.async_add_executor_job(_get_file_hash, file_path)
        url = f"{URL_BASE}/{card_file}?v={version}&h={file_hash}"
        new_urls.add(url)

    # Get previously registered URLs
    old_urls: set[str] = hass.data.get(DATA_EXTRA_JS_URLS, set())

    # Only register new URLs that weren't registered before
    # This handles the case where file content changed (different hash)
    urls_to_register = new_urls - old_urls

    if urls_to_register:
        for url in urls_to_register:
            add_extra_js_url(hass, url, es5=False)
            _LOGGER.info("Registered Lovelace card: %s", url)

        # Update stored URLs
        hass.data[DATA_EXTRA_JS_URLS] = new_urls
    else:
        _LOGGER.debug("All card URLs already registered")

    hass.data[DATA_FRONTEND_REGISTERED] = True

    # Log summary
    _LOGGER.info(
        "Chore Tracker frontend registered: %d cards (version %s)",
        len(existing_files),
        version,
    )


@callback
def async_unregister_frontend(hass: HomeAssistant) -> None:
    """Clean up frontend registration data.

    Note: There's no way to unregister extra JS URLs or static paths
    in Home Assistant, so this just cleans up our tracking data.
    A full restart is needed to fully remove the resources.
    """
    hass.data.pop(DATA_FRONTEND_REGISTERED, None)
    hass.data.pop(DATA_EXTRA_JS_URLS, None)
    _LOGGER.debug("Cleaned up frontend registration data")
