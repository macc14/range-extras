"""Cooking mode to send."""

from homeassistant.components.select import SelectEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import RangeConfigEntry
from .const import MODES
from .entity import RangeEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: RangeConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the mode."""
    async_add_entities([CookMode(entry.runtime_data, "cook_mode")])


class CookMode(RangeEntity, SelectEntity):
    """The mode that Send to range will use."""

    _attr_name = "Cook mode"
    _attr_icon = "mdi:stove"
    _attr_options = list(MODES.values())

    @property
    def current_option(self) -> str:
        """Return the chosen mode."""
        return MODES[self.hub.mode]

    async def async_select_option(self, option: str) -> None:
        """Choose a mode. Nothing is sent to the range."""
        self.hub.mode = next(key for key, name in MODES.items() if name == option)
        self.hub.async_notify()
