"""Tests for Range Extras, run against a simulated SmartThings range."""

import json
from datetime import timedelta
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.config_entries import (
    SIGNAL_CONFIG_ENTRY_CHANGED,
    ConfigEntryChange,
    ConfigEntryState,
)
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.util import dt as dt_util
from pysmartthings import SmartThings
from pysmartthings.models import DeviceStatus
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

FX = {
    "components": {"main": {"ovenOperatingState": {"machineState": {"value": "ready"}}}}
}
OPT = {
    "temperature": {"F": {"min": 175, "max": 550}},
    "operationTime": {"min": "00:01:00", "max": "09:59:00"},
}


def raw(on=(1, 5), remote="true", machine="ready", cook="run"):
    d = json.loads(json.dumps(FX))
    c = d["components"]
    m = c["main"]
    for k in [k for k in c if k.startswith("burner")]:
        del c[k]
    for i in range(1, 6):
        c[f"burner-0{i}"] = {
            "custom.cooktopOperatingState": {
                "supportedCooktopOperatingState": {"value": ["ready", "run"]},
                "cooktopOperatingState": {"value": "run" if i in on else "ready"},
            }
        }
    m["remoteControlStatus"] = {"remoteControlEnabled": {"value": remote}}
    m["ovenOperatingState"]["machineState"]["value"] = machine
    m["samsungce.kitchenModeSpecification"] = {
        "specification": {
            "value": {
                "single": [
                    {
                        "mode": "Bake",
                        "supportedOperations": ["set"],
                        "supportedOptions": OPT,
                    },
                    {
                        "mode": "AirFryMax",
                        "supportedOptions": {
                            **OPT,
                            "temperature": {"F": {"min": 350, "max": 500}},
                        },
                    },
                ]
            }
        }
    }
    return d


def st(**k):
    return DeviceStatus.from_json(json.dumps(raw(**k))).components


class Client(SmartThings):
    def __init__(s):
        super().__init__()
        s.get_device_status = AsyncMock(return_value=st())
        s.execute_device_command = AsyncMock()


def data(client, online=True):
    return NS(
        client=client,
        devices={"d": NS(device=NS(device_id="d"), status=st(), online=online)},
    )


@pytest.fixture
async def env(hass):
    p = MockConfigEntry(domain="smartthings", state=ConfigEntryState.LOADED)
    c = Client()
    p.runtime_data = data(c)
    p.add_to_hass(hass)
    hass.states.async_set("zone.home", "4")
    e = MockConfigEntry(domain="range_extras")
    e.add_to_hass(hass)
    hass.config.components.add("smartthings")
    assert await hass.config_entries.async_setup(e.entry_id)
    await hass.async_block_till_done()
    return NS(p=p, c=c, e=e)


def on(hass):
    return [
        i
        for i in range(1, 6)
        if hass.states.get(f"binary_sensor.range_burner_{i}").state == "on"
    ]


def ev(c, comp, val, attr="cooktopOperatingState"):
    c._dispatch_event(
        "DEVICE_EVENT",
        json.dumps(
            {
                "eventTime": 1,
                "eventType": "DEVICE_EVENT",
                "deviceEvent": {
                    "eventId": "1",
                    "locationId": "l",
                    "ownerId": "o",
                    "ownerType": "LOCATION",
                    "deviceId": "d",
                    "componentId": comp,
                    "capability": "custom.cooktopOperatingState",
                    "attribute": attr,
                    "value": val,
                    "valueType": "string",
                    "stateChange": True,
                    "data": {},
                    "subscriptionName": "s",
                },
            }
        ),
    )


async def press(hass):
    await hass.services.async_call(
        "button", "press", {"entity_id": "button.range_send_to_range"}, blocking=True
    )


async def test_burners(hass, env):
    assert on(hass) == [1, 5]
    ev(env.c, "burner-03", "run")
    await hass.async_block_till_done()
    assert on(hass) == [1, 3, 5]
    ev(env.c, "burner-01", "ready")
    await hass.async_block_till_done()
    assert on(hass) == [3, 5]
    env.c.get_device_status.return_value = st(on=())
    n = env.c.get_device_status.await_count
    ev(env.c, "main", "ready")
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=8))
    await hass.async_block_till_done()
    assert on(hass) == [] and env.c.get_device_status.await_count == n + 1


async def test_send(hass, env):
    await hass.services.async_call(
        "number",
        "set_value",
        {"entity_id": "number.range_cook_temperature", "value": 400},
        blocking=True,
    )
    await hass.services.async_call(
        "number",
        "set_value",
        {"entity_id": "number.range_cook_time", "value": 45},
        blocking=True,
    )
    env.c.execute_device_command.assert_not_awaited()
    await press(hass)
    a = env.c.execute_device_command.await_args
    assert a.args[1:] == ("ovenOperatingState", "start", "main") and a.kwargs == {
        "argument": ["Bake", 2700, 400]
    }


@pytest.mark.parametrize("case", ["away", "remote", "running", "temp", "unsupported"])
async def test_blocked(hass, env, case):
    if case == "away":
        hass.states.async_set("zone.home", "0")
    if case == "remote":
        env.c.get_device_status.return_value = st(remote="false")
    if case == "running":
        env.c.get_device_status.return_value = st(machine="running")
    if case in ("temp", "unsupported"):
        await hass.services.async_call(
            "select",
            "select_option",
            {
                "entity_id": "select.range_cook_mode",
                "option": "Air fry" if case == "temp" else "Convection roast",
            },
            blocking=True,
        )
        await hass.services.async_call(
            "number",
            "set_value",
            {"entity_id": "number.range_cook_temperature", "value": 525},
            blocking=True,
        )
    with pytest.raises(ServiceValidationError):
        await press(hass)
    env.c.execute_device_command.assert_not_awaited()


async def test_parent_reload(hass, env):
    c2 = Client()
    c2.get_device_status.return_value = st(on=(2,))
    env.p.runtime_data = data(c2)
    async_dispatcher_send(
        hass, SIGNAL_CONFIG_ENTRY_CHANGED, ConfigEntryChange.UPDATED, env.p
    )
    await hass.async_block_till_done()
    assert on(hass) == [2]
    ev(c2, "burner-04", "run")
    await hass.async_block_till_done()
    assert on(hass) == [2, 4]


async def test_unload_and_wait(hass, env):
    assert await hass.config_entries.async_unload(env.e.entry_id)
    ev(env.c, "burner-03", "run")
    env.p.mock_state(hass, ConfigEntryState.NOT_LOADED)
    assert not await hass.config_entries.async_setup(env.e.entry_id)
    assert env.e.state is ConfigEntryState.SETUP_RETRY


async def test_flow(hass):
    hass.config.components.add("smartthings")
    r = await hass.config_entries.flow.async_init(
        "range_extras", context={"source": "user"}
    )
    assert r["type"] == "form"
    with patch("custom_components.range_extras.async_setup_entry", return_value=True):
        r = await hass.config_entries.flow.async_configure(r["flow_id"], {})
        assert r["type"] == "create_entry"


async def test_send_air_fry(hass, env):
    """Air fry goes through Samsung's own capability, and never sends start."""
    for domain, service, entity, data in (
        ("select", "select_option", "select.range_cook_mode", {"option": "Air fry"}),
        ("number", "set_value", "number.range_cook_temperature", {"value": 400}),
        ("number", "set_value", "number.range_cook_time", {"value": 95}),
    ):
        await hass.services.async_call(
            domain, service, {"entity_id": entity, **data}, blocking=True
        )
    await press(hass)
    sent = [
        (*call.args[1:], call.kwargs["argument"])
        for call in env.c.execute_device_command.await_args_list
    ]
    assert sent == [
        ("samsungce.ovenMode", "setOvenMode", "main", "AirFryMax"),
        ("ovenSetpoint", "setOvenSetpoint", "main", 400),
        ("samsungce.ovenOperatingState", "setOperationTime", "main", "01:35:00"),
    ]
