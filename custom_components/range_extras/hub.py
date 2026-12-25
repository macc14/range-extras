"""Shared range state, fed by the SmartThings integration's own connection."""

from __future__ import annotations

from collections.abc import Callable
import logging
from typing import Any

from pysmartthings import Attribute, Capability, Command, SmartThingsError
from pysmartthings.models import HealthStatus

from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.event import async_call_later

from .const import DOMAIN, MAIN, MODES, SAMSUNG_ONLY_MODES

_LOGGER = logging.getLogger(__name__)

COOKTOP = Capability.CUSTOM_COOKTOP_OPERATING_STATE
COOKTOP_STATE = Attribute.COOKTOP_OPERATING_STATE
MODE_SPEC = "samsungce.kitchenModeSpecification"


def _value(status: dict, component: str, capability: str, attribute: str) -> Any:
    """Read one value from a device status, or None."""
    try:
        return status[component][capability][attribute].value
    except KeyError:
        return None


def _seconds(text: str) -> int:
    hours, minutes, seconds = (int(part) for part in text.split(":"))
    return hours * 3600 + minutes * 60 + seconds


class RangeHub:
    """One range: its burners, and the settings waiting to be sent."""

    def __init__(self, hass: HomeAssistant, client: Any, device: Any) -> None:
        """Initialize."""
        self.hass = hass
        self.client = client
        self.device_id: str = device.device.device_id
        self.available: bool = device.online
        self.burners: dict[str, bool | None] = {}
        self.mode = "Bake"
        self.temperature = 350
        self.minutes = 60
        self._listeners: list[CALLBACK_TYPE] = []
        self._unsub: list[Callable[[], None]] = []
        self._cancel_refresh: CALLBACK_TYPE | None = None
        self.device_info = DeviceInfo(
            identifiers={(DOMAIN, self.device_id)},
            name="Range",
            manufacturer="Samsung",
        )

    async def async_start(self, components: list[str]) -> None:
        """Read the current state once, then follow live events."""
        self.burners = dict.fromkeys(sorted(components))
        self._read(await self.client.get_device_status(self.device_id))
        for burner in self.burners:
            self._unsub.append(
                self.client.add_device_capability_event_listener(
                    self.device_id, burner, COOKTOP, self._burner_event
                )
            )
        self._unsub.append(
            self.client.add_device_capability_event_listener(
                self.device_id, MAIN, COOKTOP, self._cooktop_event
            )
        )
        self._unsub.append(
            self.client.add_device_availability_event_listener(
                self.device_id, self._availability_event
            )
        )

    @callback
    def async_stop(self) -> None:
        """Stop following events."""
        while self._unsub:
            self._unsub.pop()()
        if self._cancel_refresh:
            self._cancel_refresh()
            self._cancel_refresh = None

    @callback
    def async_add_listener(self, update: CALLBACK_TYPE) -> CALLBACK_TYPE:
        """Call update whenever something changes."""
        self._listeners.append(update)
        return lambda: self._listeners.remove(update)

    @callback
    def async_notify(self) -> None:
        """Tell the entities to refresh."""
        for update in list(self._listeners):
            update()

    def _read(self, status: dict) -> None:
        for burner in self.burners:
            state = _value(status, burner, COOKTOP, COOKTOP_STATE)
            self.burners[burner] = None if state is None else state == "run"

    @callback
    def _burner_event(self, event: Any) -> None:
        if event.attribute == COOKTOP_STATE:
            self.burners[event.component_id] = event.value == "run"
            self.async_notify()

    @callback
    def _cooktop_event(self, event: Any) -> None:
        """Re-read the burners shortly after the cooktop goes on or off.

        This corrects a missed burner event, and costs one request.
        """
        if event.attribute != COOKTOP_STATE or self._cancel_refresh:
            return
        self._cancel_refresh = async_call_later(self.hass, 5, self._async_refresh)

    async def _async_refresh(self, _now: Any) -> None:
        self._cancel_refresh = None
        try:
            self._read(await self.client.get_device_status(self.device_id))
        except SmartThingsError as err:
            _LOGGER.warning("Could not re-read the burners: %s", err)
            return
        self.async_notify()

    @callback
    def _availability_event(self, event: Any) -> None:
        self.available = event.status != HealthStatus.OFFLINE
        self.async_notify()

    async def async_send_to_range(self) -> None:
        """Send mode, temperature and time to the range, after safety checks."""
        home = self.hass.states.get("zone.home")
        if home is None or not home.state.isdigit() or int(home.state) == 0:
            raise ServiceValidationError(
                "Nobody is home, so nothing was sent to the range."
            )
        try:
            status = await self.client.get_device_status(self.device_id)
        except SmartThingsError as err:
            raise HomeAssistantError(f"SmartThings did not answer: {err}") from err

        remote = _value(
            status,
            MAIN,
            Capability.REMOTE_CONTROL_STATUS,
            Attribute.REMOTE_CONTROL_ENABLED,
        )
        if str(remote).lower() != "true":
            raise ServiceValidationError(
                "Smart control is off. Close the oven door and press Smart Control "
                "on the range, then try again."
            )
        machine = _value(
            status, MAIN, Capability.OVEN_OPERATING_STATE, Attribute.MACHINE_STATE
        )
        if machine != "ready":
            raise ServiceValidationError("The oven is already on, so nothing was sent.")

        spec = _value(status, MAIN, MODE_SPEC, "specification") or {}
        options = next(
            (
                item.get("supportedOptions") or {}
                for item in spec.get("single", [])
                if item.get("mode") == self.mode
            ),
            None,
        )
        if options is None or "operationTime" not in options:
            raise ServiceValidationError(
                f"This range does not offer {MODES.get(self.mode, self.mode)}."
            )
        limits = options["temperature"]["F"]
        if not limits["min"] <= self.temperature <= limits["max"]:
            raise ServiceValidationError(
                f"{MODES.get(self.mode, self.mode)} works from {limits['min']} to "
                f"{limits['max']}°F."
            )
        seconds = self.minutes * 60
        times = options["operationTime"]
        if not _seconds(times["min"]) <= seconds <= _seconds(times["max"]):
            raise ServiceValidationError("That cook time is outside the range's limits.")

        try:
            for capability, command, argument in self._commands(seconds):
                await self.client.execute_device_command(
                    self.device_id, capability, command, MAIN, argument=argument
                )
        except SmartThingsError as err:
            raise HomeAssistantError(f"The range refused the settings: {err}") from err

    def _commands(self, seconds: int) -> list[tuple[Capability, Command, Any]]:
        """Return the commands that load the settings, in order."""
        if self.mode not in SAMSUNG_ONLY_MODES:
            return [
                (
                    Capability.OVEN_OPERATING_STATE,
                    Command.START,
                    [self.mode, seconds, self.temperature],
                )
            ]
        # SmartThings' standard oven command rejects these modes by name, so use
        # Samsung's own capability. The mode goes first: the others depend on it.
        hours, minutes = divmod(seconds // 60, 60)
        return [
            (Capability.SAMSUNG_CE_OVEN_MODE, Command.SET_OVEN_MODE, self.mode),
            (Capability.OVEN_SETPOINT, Command.SET_OVEN_SETPOINT, self.temperature),
            (
                Capability.SAMSUNG_CE_OVEN_OPERATING_STATE,
                Command.SET_OPERATION_TIME,
                f"{hours:02}:{minutes:02}:00",
            ),
        ]
