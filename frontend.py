"""Frontend registration for Chore Tracker Lovelace cards."""

from __future__ import annotations

import logging
from pathlib import Path

from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.core import HomeAssistant

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

URL_BASE = f"/chore_tracker_static"
CARD_FILES = [
    "chore-tracker-card.js",
    "chore-tracker-task-list-card.js",
]


async def async_register_frontend(hass: HomeAssistant) -> None:
    """Register the Lovelace card frontend resources."""
    # Check if already registered using hass.data
    if hass.data.get(f"{DOMAIN}_frontend_registered"):
        return

    # Get the www folder path relative to this file
    www_path = Path(__file__).parent / "www"

    if not www_path.exists():
        _LOGGER.error("Frontend www folder not found at %s", www_path)
        return

    # Register static path for serving JS files
    await hass.http.async_register_static_paths(
        [StaticPathConfig(URL_BASE, str(www_path), cache_headers=False)]
    )
    _LOGGER.debug("Registered static path: %s -> %s", URL_BASE, www_path)

    # Register all card JS files as extra modules to be loaded by frontend
    for card_file in CARD_FILES:
        url = f"{URL_BASE}/{card_file}"
        add_extra_js_url(hass, url, es5=False)
        _LOGGER.info("Registered Lovelace card: %s", url)

    hass.data[f"{DOMAIN}_frontend_registered"] = True
