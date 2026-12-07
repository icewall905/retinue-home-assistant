"""Availability of the Retinue backend, independent of local Assist."""

from datetime import timedelta
import logging

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity, DataUpdateCoordinator

from . import RetinueEntry
from .client import RetinueError

LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant, entry: RetinueEntry, async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async def reachable() -> bool:
        try:
            response = await entry.runtime_data.client.request("GET", "healthz", timeout=3)
        except RetinueError:
            return False
        return response.get("status") == "ok"

    coordinator = DataUpdateCoordinator[bool](
        hass, LOGGER, config_entry=entry, name=f"{entry.title} backend",
        update_interval=timedelta(seconds=30), update_method=reachable,
    )
    await coordinator.async_config_entry_first_refresh()
    async_add_entities([RetinueConnectivity(entry, coordinator)])


class RetinueConnectivity(CoordinatorEntity[DataUpdateCoordinator[bool]], BinarySensorEntity):
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY

    def __init__(self, entry, coordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_backend"
        self._attr_name = f"{entry.title} backend"

    @property
    def is_on(self) -> bool:
        return self.coordinator.data
