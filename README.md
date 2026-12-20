# Bosch Alarm (Instant Arm)

A copy of Home Assistant's built-in [Bosch Alarm](https://www.home-assistant.io/integrations/bosch_alarm) integration that adds two switches to every area, so Home Assistant can arm the area **instantly** instead of with the panel's entry delay.

It uses the same [bosch-alarm-mode2](https://github.com/mag1024/bosch-alarm-mode2) library and the same `bosch_alarm` domain as the built-in integration. Installing it replaces the built-in one: your existing panel, devices, entities and automations keep working unchanged.

## Instant arming switches

Each area device gets two switches in its **Configuration** section:

| Switch | When on, the area's alarm panel entity… |
| --- | --- |
| Instant arm away (`switch.<area>_instant_arm_away`) | arms away with the panel's *All On Instant* arm type |
| Instant arm home (`switch.<area>_instant_arm_home`) | arms home with the panel's *Part On Instant* arm type |

With instant arming, entry-delay points trip the alarm immediately instead of starting the entry delay. With a switch off, that arming mode works exactly like the built-in integration.

- The switches are settings, not actions. Turning one on doesn't arm anything; it changes how the next **Arm away** or **Arm home** is sent. Changing a switch while the area is armed doesn't change the current arming.
- Each switch only affects its own mode: *Instant arm away* leaves *Arm home* delayed, and the other way round.
- Home Assistant remembers the switches across restarts. They stay usable while the panel is offline.
- They appear only on B Series, G Series and GV4 panels. Solution and AMAX panels have no instant arm types, so they don't get the switches.

Example: arm away instantly from an automation, then go back to delayed arming:

```yaml
actions:
  - action: switch.turn_on
    target:
      entity_id: switch.area1_instant_arm_away
  - action: alarm_control_panel.alarm_arm_away
    target:
      entity_id: alarm_control_panel.area1
  - action: switch.turn_off
    target:
      entity_id: switch.area1_instant_arm_away
```

## Installation

Requires Home Assistant 2026.12 or newer.

### HACS

1. In HACS, open the menu → **Custom repositories**, and add `https://github.com/EHylands/ha-bosch-alarm-instant` as an **Integration**.
2. Download **Bosch Alarm (Instant Arm)**.
3. Restart Home Assistant.

### Manual

1. Copy `custom_components/bosch_alarm` into your Home Assistant `config/custom_components/` folder.
2. Restart Home Assistant.

At startup Home Assistant logs a warning that it found a custom integration `bosch_alarm` which has not been tested by Home Assistant. That's expected for any custom integration.

If you don't have the panel set up yet, add it under **Settings → Devices & services → Add integration → Bosch Alarm**, as in the [built-in integration's docs](https://www.home-assistant.io/integrations/bosch_alarm).

### Going back to the built-in integration

Remove the `custom_components/bosch_alarm` folder (or uninstall it in HACS) and restart. Your panel stays set up; the instant arming switches become unavailable, and you can delete them.

## Staying in sync with Home Assistant

Updates to the built-in integration won't reach you while this copy is installed. The code is Home Assistant core's `homeassistant/components/bosch_alarm` as of December 19, 2026, with these changes:

- `types.py`: the config entry's runtime data holds the panel plus each area's arming options.
- `switch.py`: the two instant arming switches.
- `alarm_control_panel.py`: arm away and arm home send `delay=False` when the area's switch is on.
- `strings.json`, `icons.json`: names and icons for the switches.
- `manifest.json`: custom integration fields (`version`, `documentation`, `issue_tracker`).
- `translations/en.json`: generated from `strings.json` (see below).

## Development

```sh
python3.14 -m venv .venv
.venv/bin/pip install -r requirements_test.txt
.venv/bin/python -m pytest
```

The tests are Home Assistant core's Bosch Alarm tests plus tests for the instant arming switches, run with the official [`pytest-homeassistant`](https://pypi.org/project/pytest-homeassistant/) package.

Home Assistant only resolves `[%key:...]` references in `strings.json` for built-in integrations. After editing `strings.json`, regenerate the translations:

```sh
.venv/bin/python script/translations.py
```

## License

Apache License 2.0, like the Home Assistant code this is derived from. See [LICENSE](LICENSE).
