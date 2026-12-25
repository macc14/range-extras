"""Send to range."""

from homeassistant.components.button import ButtonEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import RangeConfigEntry
from .entity import RangeEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: RangeConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the button."""
    async_add_entities([SendToRange(entry.runtime_data, "send_to_range")])


class SendToRange(RangeEntity, ButtonEntity):
    """Send the chosen mode, temperature and time to the range."""

    _attr_name = "Send to range"
    _attr_icon = "mdi:send"

    async def async_press(self) -> None:
        """Send the settings."""
        await self.hub.async_send_to_range()
