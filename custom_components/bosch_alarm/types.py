"""Types for the Bosch Alarm integration."""

from dataclasses import dataclass

from bosch_alarm_mode2 import Panel

from homeassistant.config_entries import ConfigEntry


@dataclass
class AreaArmingOptions:
    """How Home Assistant arms an area, set by the area's switches."""

    instant_away: bool = False
    instant_home: bool = False


@dataclass
class BoschAlarmData:
    """Runtime data for a Bosch Alarm config entry."""

    panel: Panel
    arming_options: dict[int, AreaArmingOptions]


type BoschAlarmConfigEntry = ConfigEntry[BoschAlarmData]
