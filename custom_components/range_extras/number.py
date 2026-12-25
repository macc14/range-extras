"""Temperature and time to send."""

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.const import UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import RangeConfigEntry
from .entity import RangeEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: RangeConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the numbers."""
    hub = entry.runtime_data
    async_add_entities(
        [CookTemperature(hub, "cook_temperature"), CookTime(hub, "cook_time")]
    )


class CookTemperature(RangeEntity, NumberEntity):
    """The temperature that Send to range will use, always in Fahrenheit."""

    _attr_name = "Cook temperature"
    _attr_icon = "mdi:thermometer"
    _attr_mode = NumberMode.BOX
    _attr_native_min_value = 175
    _attr_native_max_value = 550
    _attr_native_step = 5
    _attr_native_unit_of_measurement = "°F"

    @property
    def native_value(self) -> int:
        """Return the chosen temperature."""
        return self.hub.temperature

    async def async_set_native_value(self, value: float) -> None:
        """Choose a temperature. Nothing is sent to the range."""
        self.hub.temperature = int(value)
        self.hub.async_notify()


class CookTime(RangeEntity, NumberEntity):
    """The cook time that Send to range will use."""

    _attr_name = "Cook time"
    _attr_icon = "mdi:timer-outline"
    _attr_mode = NumberMode.BOX
    _attr_native_min_value = 1
    _attr_native_max_value = 599
    _attr_native_step = 1
    _attr_native_unit_of_measurement = UnitOfTime.MINUTES

    @property
    def native_value(self) -> int:
        """Return the chosen time."""
        return self.hub.minutes

    async def async_set_native_value(self, value: float) -> None:
        """Choose a time. Nothing is sent to the range."""
        self.hub.minutes = int(value)
        self.hub.async_notify()
