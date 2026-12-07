"""Last round-trip duration for each Retinue entry."""

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.const import UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import RetinueEntry
from .const import SIGNAL_LATENCY


async def async_setup_entry(
    hass: HomeAssistant, entry: RetinueEntry, async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([RetinueLatency(entry)])


class RetinueLatency(SensorEntity):
    _attr_device_class = SensorDeviceClass.DURATION
    _attr_native_unit_of_measurement = UnitOfTime.MILLISECONDS
    _attr_should_poll = False

    def __init__(self, entry: RetinueEntry) -> None:
        self.entry = entry
        self._attr_unique_id = f"{entry.entry_id}_latency"
        self._attr_name = f"{entry.title} last turn latency"

    @property
    def native_value(self) -> float | None:
        return self.entry.runtime_data.last_turn_ms

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(async_dispatcher_connect(
            self.hass, SIGNAL_LATENCY.format(self.entry.entry_id), self.async_write_ha_state,
        ))
