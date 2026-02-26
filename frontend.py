"""Frontend registration for Chore Tracker Lovelace card."""

from __future__ import annotations

import logging
from pathlib import Path

from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.core import HomeAssistant

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

URL_BASE = f"/{DOMAIN}_static"
CARD_FILENAME = "chore-tracker-card.js"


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

    # Register the card JS as an extra module to be loaded by frontend
    url = f"{URL_BASE}/{CARD_FILENAME}"
    add_extra_js_url(hass, url, es5=False)
    _LOGGER.info(
        "Chore Tracker card registered at %s (may require browser refresh)", url
    )

    hass.data[f"{DOMAIN}_frontend_registered"] = True
