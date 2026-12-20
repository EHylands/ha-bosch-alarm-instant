"""Support for Bosch Alarm Panel outputs, doors and point bypass as switches."""

from collections.abc import Callable, Coroutine
from dataclasses import dataclass
from typing import Any, override

from bosch_alarm_mode2 import Panel, PanelFeature
from bosch_alarm_mode2.connection import NackError
from bosch_alarm_mode2.panel import Door

from homeassistant.components.switch import SwitchEntity, SwitchEntityDescription
from homeassistant.const import STATE_ON, EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity

from .const import DOMAIN
from .entity import (
    BoschAlarmAreaEntity,
    BoschAlarmDoorEntity,
    BoschAlarmOutputEntity,
    BoschAlarmPointEntity,
)
from .types import AreaArmingOptions, BoschAlarmConfigEntry


@dataclass(kw_only=True, frozen=True)
class BoschAlarmSwitchEntityDescription(SwitchEntityDescription):
    """Describes Bosch Alarm door entity."""

    value_fn: Callable[[Door], bool]
    on_fn: Callable[[Panel, int], Coroutine[Any, Any, None]]
    off_fn: Callable[[Panel, int], Coroutine[Any, Any, None]]


DOOR_SWITCH_TYPES: list[BoschAlarmSwitchEntityDescription] = [
    BoschAlarmSwitchEntityDescription(
        key="locked",
        translation_key="locked",
        value_fn=lambda door: door.is_locked(),
        on_fn=lambda panel, door_id: panel.door_relock(door_id),
        off_fn=lambda panel, door_id: panel.door_unlock(door_id),
    ),
    BoschAlarmSwitchEntityDescription(
        key="secured",
        translation_key="secured",
        value_fn=lambda door: door.is_secured(),
        on_fn=lambda panel, door_id: panel.door_secure(door_id),
        off_fn=lambda panel, door_id: panel.door_unsecure(door_id),
    ),
    BoschAlarmSwitchEntityDescription(
        key="cycling",
        translation_key="cycling",
        value_fn=lambda door: door.is_cycling(),
        on_fn=lambda panel, door_id: panel.door_cycle(door_id),
        off_fn=lambda panel, door_id: panel.door_relock(door_id),
    ),
]

# Each key names the AreaArmingOptions field the switch controls.
INSTANT_ARMING_SWITCH_TYPES: list[SwitchEntityDescription] = [
    SwitchEntityDescription(key="instant_away", translation_key="instant_away"),
    SwitchEntityDescription(key="instant_home", translation_key="instant_home"),
]


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: BoschAlarmConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up switch entities for outputs."""

    panel = config_entry.runtime_data.panel
    unique_id = config_entry.unique_id or config_entry.entry_id
    entities: list[SwitchEntity] = [
        PanelOutputEntity(hass, panel, output_id, unique_id, config_entry.entry_id)
        for output_id in panel.outputs
    ]

    entities.extend(
        PanelDoorEntity(
            hass,
            panel,
            door_id,
            unique_id,
            config_entry.entry_id,
            entity_description,
        )
        for door_id in panel.doors
        for entity_description in DOOR_SWITCH_TYPES
    )

    entities.extend(
        PanelPointBypassEntity(hass, panel, point_id, unique_id, config_entry.entry_id)
        for point_id, point in panel.points.items()
        if point.is_bypassable()
    )

    # Solution and AMAX panels have no instant arming types, and the library
    # silently arms them with delay instead. PART_ARM_INSTANT marks the panels
    # that support both instant part and instant all arming.
    if PanelFeature.PART_ARM_INSTANT in panel.supported_features:
        entities.extend(
            AreaInstantArmingSwitch(
                hass,
                panel,
                area_id,
                unique_id,
                config_entry.entry_id,
                config_entry.runtime_data.arming_options[area_id],
                entity_description,
            )
            for area_id in panel.areas
            for entity_description in INSTANT_ARMING_SWITCH_TYPES
        )

    async_add_entities(entities)


PARALLEL_UPDATES = 0


class PanelDoorEntity(BoschAlarmDoorEntity, SwitchEntity):
    """A switch entity for a door on a bosch alarm panel."""

    entity_description: BoschAlarmSwitchEntityDescription

    def __init__(
        self,
        hass: HomeAssistant,
        panel: Panel,
        door_id: int,
        unique_id: str,
        config_entry_id: str,
        entity_description: BoschAlarmSwitchEntityDescription,
    ) -> None:
        """Set up a switch entity for a door on a bosch alarm panel."""
        super().__init__(hass, panel, door_id, unique_id, config_entry_id)
        self.entity_description = entity_description
        self._attr_unique_id = f"{self._door_unique_id}_{entity_description.key}"

    @property
    @override
    def is_on(self) -> bool:
        """Return the value function."""
        return self.entity_description.value_fn(self._door)

    @override
    async def async_turn_on(self, **kwargs: Any) -> None:
        """Run the on function."""
        # If the door is currently cycling, we can't send it
        # any other commands until it is done
        if self._door.is_cycling():
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="incorrect_door_state"
            )
        await self.entity_description.on_fn(self.panel, self._door_id)

    @override
    async def async_turn_off(self, **kwargs: Any) -> None:
        """Run the off function."""
        # If the door is currently cycling, we can't send it
        # any other commands until it is done
        if self._door.is_cycling():
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="incorrect_door_state"
            )
        await self.entity_description.off_fn(self.panel, self._door_id)


class PanelOutputEntity(BoschAlarmOutputEntity, SwitchEntity):
    """An output entity for a bosch alarm panel."""

    _attr_name = None

    def __init__(
        self,
        hass: HomeAssistant,
        panel: Panel,
        output_id: int,
        unique_id: str,
        config_entry_id: str,
    ) -> None:
        """Set up an output entity for a bosch alarm panel."""
        super().__init__(hass, panel, output_id, unique_id, config_entry_id)
        self._attr_unique_id = self._output_unique_id

    @property
    @override
    def is_on(self) -> bool:
        """Check if this entity is on."""
        return self._output.is_active()

    @override
    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn on this output."""
        await self.panel.set_output_active(self._output_id)

    @override
    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn off this output."""
        await self.panel.set_output_inactive(self._output_id)


class PanelPointBypassEntity(BoschAlarmPointEntity, SwitchEntity):
    """A switch entity to bypass a point on a bosch alarm panel."""

    _attr_entity_category = EntityCategory.CONFIG
    _attr_translation_key = "bypassed"

    def __init__(
        self,
        hass: HomeAssistant,
        panel: Panel,
        point_id: int,
        unique_id: str,
        config_entry_id: str,
    ) -> None:
        """Set up a bypass switch entity for a point on a bosch alarm panel."""
        super().__init__(hass, panel, point_id, unique_id, config_entry_id)
        self._attr_unique_id = f"{self._point_unique_id}_bypassed"

    @property
    @override
    def is_on(self) -> bool:
        """Return if this point is bypassed."""
        return self._point.is_bypassed()

    @override
    async def async_turn_on(self, **kwargs: Any) -> None:
        """Bypass this point."""
        try:
            await self.panel.point_bypass(self._point_id)
        except NackError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="bypass_failed"
            ) from err

    @override
    async def async_turn_off(self, **kwargs: Any) -> None:
        """Unbypass this point."""
        try:
            await self.panel.point_unbypass(self._point_id)
        except NackError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="unbypass_failed"
            ) from err


class AreaInstantArmingSwitch(BoschAlarmAreaEntity, SwitchEntity, RestoreEntity):
    """A switch that makes Home Assistant arm an area without entry delay."""

    _attr_entity_category = EntityCategory.CONFIG

    def __init__(
        self,
        hass: HomeAssistant,
        panel: Panel,
        area_id: int,
        unique_id: str,
        config_entry_id: str,
        arming_options: AreaArmingOptions,
        entity_description: SwitchEntityDescription,
    ) -> None:
        """Set up an instant arming switch for an area on a bosch alarm panel."""
        super().__init__(hass, panel, area_id, unique_id, config_entry_id)
        self.entity_description = entity_description
        self._arming_options = arming_options
        self._attr_unique_id = f"{self._area_unique_id}_{entity_description.key}"

    @property
    @override
    def available(self) -> bool:
        """Return True, as this option is kept by Home Assistant, not the panel."""
        # Staying available while the panel is offline also stops the option
        # from being saved, and later restored, as unavailable.
        return True

    @override
    async def async_added_to_hass(self) -> None:
        """Restore the option from before Home Assistant restarted."""
        await super().async_added_to_hass()
        if (last_state := await self.async_get_last_state()) is not None:
            self._set_option(last_state.state == STATE_ON)

    def _set_option(self, value: bool) -> None:
        setattr(self._arming_options, self.entity_description.key, value)

    @property
    @override
    def is_on(self) -> bool:
        """Return if Home Assistant arms this area instantly."""
        return getattr(self._arming_options, self.entity_description.key)

    @override
    async def async_turn_on(self, **kwargs: Any) -> None:
        """Arm this area instantly from now on."""
        self._set_option(True)
        self.async_write_ha_state()

    @override
    async def async_turn_off(self, **kwargs: Any) -> None:
        """Arm this area with the panel's delays from now on."""
        self._set_option(False)
        self.async_write_ha_state()
