"""One on/off sensor per burner."""

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import RangeConfigEntry
from .entity import RangeEntity
from .hub import RangeHub


async def async_setup_entry(
    hass: HomeAssistant,
    entry: RangeConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the burners."""
    hub = entry.runtime_data
    async_add_entities(Burner(hub, burner) for burner in hub.burners)


class Burner(RangeEntity, BinarySensorEntity):
    """A burner."""

    _attr_icon = "mdi:gas-burner"

    def __init__(self, hub: RangeHub, burner: str) -> None:
        """Initialize."""
        super().__init__(hub, burner)
        self.burner = burner
        self._attr_name = f"Burner {int(burner.rsplit('-', 1)[-1])}"

    @property
    def is_on(self) -> bool | None:
        """Return true if the burner is on."""
        return self.hub.burners[self.burner]
