# Range Extras for Home Assistant

A small custom integration that adds two things Home Assistant's built-in SmartThings integration doesn't offer for my Samsung range:

- **Per-burner status:** an on/off sensor for each burner, instead of one for the whole cooktop.
- **Send to range:** pick a mode, temperature and time in Home Assistant and send them to the oven. **Someone still has to press Start on the range.**

It reuses the SmartThings connection you already have, so there is no extra login, token or polling.

> This is an unofficial personal project. It is not affiliated with Samsung, SmartThings or Home Assistant. It has been used with one range, a model that SmartThings reports as `OS70H30G`.

## Why I built it

When a burner was on, my dashboard said the oven was running. SmartThings gives the range two similar states, and on mine they mean different things:

| Sensor | What it tracks on my range |
| --- | --- |
| Operating state | The cooktop burners |
| Machine state | The oven |

After switching my dashboard to the right sensor, I looked at what else the range reports. Each burner has its own status in the SmartThings data, but Home Assistant only created an entity for the whole cooktop.

## Entities

| Entity | What it does |
| --- | --- |
| `binary_sensor.range_burner_1` to `_5` | On or off for each burner |
| `select.range_cook_mode` | Bake, Convection bake, Convection roast or Air fry |
| `number.range_cook_temperature` | 175 to 550°F in steps of 5 |
| `number.range_cook_time` | 1 to 599 minutes |
| `button.range_send_to_range` | Sends the chosen settings to the range |

Changing the mode, temperature or time sends nothing. Only the button does.

## Requirements

- Home Assistant with the [SmartThings integration](https://www.home-assistant.io/integrations/smartthings) set up and your range added to it
- A range that reports components named `burner-…` with the `custom.cooktopOperatingState` capability
- Smart Control turned on at the range, for sending settings

It runs on Home Assistant 2026.12.2, and the tests run on 2026.10.4.

## Install

1. Copy `custom_components/range_extras` into the `custom_components` folder of your Home Assistant configuration.
2. Restart Home Assistant.
3. Go to **Settings > Devices & services > Add integration** and choose **Range Extras**. There is nothing to fill in.

### Match your burners

SmartThings numbers the burners but doesn't say where they are. Turn on one at a time and see which sensor changes. On my range:

| | Left | Center | Right |
| --- | --- | --- | --- |
| **Back** | 2 | 3 | 4 |
| **Front** | 1 | 3 | 5 |

Burner 3 is the long one in the center.

### Dashboard card

[`examples/cooktop-card.yaml`](examples/cooktop-card.yaml) draws the cooktop and lights up the burners in use. It needs [button-card](https://github.com/custom-cards/button-card).

## How it works

**Connection.** The integration finds the loaded SmartThings entry and borrows its `pysmartthings` client. If SmartThings reloads with a new client, this reloads too. If SmartThings isn't ready, setup retries.

**Burner status.** It reads the range once at startup, then follows live events for each burner. When the whole cooktop turns on or off, it reads the range once more 5 seconds later, in case an event was missed.

**Sending settings.** The button reads the range again and refuses to send if:

- nobody is home, according to `zone.home`
- remote control (Smart Control) is off
- the oven is already on
- the range doesn't offer the chosen mode
- the temperature or time is outside the limits the range reports for that mode

If everything passes, it sends the `start` command of the `ovenOperatingState` capability with `[mode, seconds, temperature]`.

Air fry is different. SmartThings' standard command rejects my range's name for it (`AirFryMax`), so that mode is sent through Samsung's own `samsungce.ovenMode` capability, followed by the temperature and time. This works on my range.

## Limitations

- **It can't start my oven.** The command is named `start`, but my range only loads the settings. Its modes list `set` as a supported operation, not `start`. **Another model might behave differently and start heating, so test with an empty oven while you're standing next to it.**
- Burners are on or off only. I found no heat level in the data.
- Burners can't be controlled, only watched.
- Temperatures are in Fahrenheit.
- The chosen settings return to Bake, 350°F and 60 minutes after a restart.
- It relies on internals of the SmartThings integration, so a Home Assistant update could break it.
- It uses the first range it finds. More than one isn't supported.

This is not a safety device. Don't rely on it to tell you that a burner or the oven is off.

## Development

The tests use a simulated range, so they never touch a real one. They need Python 3.14.

```bash
python3.14 -m venv .venv
source .venv/bin/activate
pip install -r requirements_test.txt
pytest
```

## Credits

Claude, Anthropic's AI assistant, helped me understand the SmartThings API. And it wrote this readme, cuz i wasnt doing all that lol

## License

[MIT](LICENSE)
