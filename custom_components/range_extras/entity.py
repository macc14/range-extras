"""Base entity for Range Extras."""

from homeassistant.helpers.entity import Entity

from .hub import RangeHub


class RangeEntity(Entity):
    """An entity that belongs to the range."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, hub: RangeHub, key: str) -> None:
        """Initialize."""
        self.hub = hub
        self._attr_unique_id = f"{hub.device_id}_{key}"
        self._attr_device_info = hub.device_info

    @property
    def available(self) -> bool:
        """Return if the range is online."""
        return self.hub.available

    async def async_added_to_hass(self) -> None:
        """Follow the hub."""
        await super().async_added_to_hass()
        self.async_on_remove(self.hub.async_add_listener(self.async_write_ha_state))
