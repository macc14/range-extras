"""Range Extras: per-burner status and Send to range for a Samsung range.

It adds no connection or token of its own. It borrows the client of the
built-in SmartThings integration, and reloads whenever that one reloads.
"""

from __future__ import annotations

from pysmartthings import SmartThingsError

from homeassistant.config_entries import (
    SIGNAL_CONFIG_ENTRY_CHANGED,
    ConfigEntry,
    ConfigEntryChange,
    ConfigEntryState,
)
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers.dispatcher import async_dispatcher_connect

from .const import SMARTTHINGS
from .hub import COOKTOP, RangeHub

PLATFORMS = [Platform.BINARY_SENSOR, Platform.BUTTON, Platform.NUMBER, Platform.SELECT]

type RangeConfigEntry = ConfigEntry[RangeHub]


async def async_setup_entry(hass: HomeAssistant, entry: RangeConfigEntry) -> bool:
    """Find the range in SmartThings and follow it."""
    for parent in hass.config_entries.async_entries(SMARTTHINGS):
        if parent.state is not ConfigEntryState.LOADED:
            continue
        data = parent.runtime_data
        for device in data.devices.values():
            burners = [
                name
                for name, capabilities in device.status.items()
                if name.startswith("burner-") and COOKTOP in capabilities
            ]
            if not burners:
                continue
            hub = RangeHub(hass, data.client, device)
            try:
                await hub.async_start(burners)
            except SmartThingsError as err:
                raise ConfigEntryNotReady(f"SmartThings did not answer: {err}") from err
            entry.runtime_data = hub
            entry.async_on_unload(hub.async_stop)

            @callback
            def _parent_changed(change: ConfigEntryChange, changed: ConfigEntry) -> None:
                if (
                    change is ConfigEntryChange.UPDATED
                    and changed.entry_id == parent.entry_id
                    and changed.state is ConfigEntryState.LOADED
                    and changed.runtime_data.client is not hub.client
                ):
                    hass.config_entries.async_schedule_reload(entry.entry_id)

            entry.async_on_unload(
                async_dispatcher_connect(
                    hass, SIGNAL_CONFIG_ENTRY_CHANGED, _parent_changed
                )
            )
            await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
            return True
    raise ConfigEntryNotReady("Waiting for SmartThings to load the range")


async def async_unload_entry(hass: HomeAssistant, entry: RangeConfigEntry) -> bool:
    """Unload."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
