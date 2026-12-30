"""Tests for registering the cards as Lovelace resources."""

from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, Mock

from custom_components.chore_tracker.const import DOMAIN
from custom_components.chore_tracker.frontend import (
    CARD_FILES,
    URL_BASE,
    async_register_frontend,
)
import pytest

from homeassistant.components.lovelace.const import LOVELACE_DATA
from homeassistant.components.lovelace.resources import (
    RESOURCE_STORAGE_KEY,
    ResourceStorageCollection,
)
from homeassistant.core import HomeAssistant
from homeassistant.loader import async_get_integration

OTHER_CARD = {"id": "other", "type": "module", "url": "/local/other-card.js?v=1"}


@pytest.mark.parametrize(
    "stored_cards",
    [
        pytest.param([], id="first_install"),
        pytest.param(CARD_FILES, id="upgrade"),
        pytest.param(CARD_FILES[:2], id="upgrade_with_new_cards"),
    ],
)
async def test_resources_use_installed_version(
    hass: HomeAssistant, hass_storage: dict[str, Any], stored_cards: list[str]
) -> None:
    """Every card is registered once, with the version that is installed."""
    hass_storage[RESOURCE_STORAGE_KEY] = {
        "version": 1,
        "data": {
            "items": [
                OTHER_CARD,
                *(
                    {
                        "id": card,
                        "type": "module",
                        "url": f"{URL_BASE}/{card}?v=0.0.1",
                    }
                    for card in stored_cards
                ),
            ]
        },
    }
    hass.http = Mock(async_register_static_paths=AsyncMock())
    resources = ResourceStorageCollection(hass, Mock())
    hass.data[LOVELACE_DATA] = SimpleNamespace(resources=resources)

    assert await async_register_frontend(hass)

    version = (await async_get_integration(hass, DOMAIN)).version
    items = resources.async_items()
    assert OTHER_CARD in items
    assert sorted(item["url"] for item in items if item != OTHER_CARD) == sorted(
        f"{URL_BASE}/{card}?v={version}" for card in CARD_FILES
    )
    # IDs are kept, so the existing entries were updated rather than replaced
    assert set(stored_cards) <= {item["id"] for item in items}
