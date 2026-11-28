"""Sensor platform for Datacents integration."""
from __future__ import annotations

from homeassistant.components.sensor import SensorEntity, SensorStateClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Datacents sensors from config entry."""
    coordinator = hass.data[DOMAIN][entry.entry_id]["coordinator"]

    sensors = [
        DatacentsLastSyncSensor(coordinator, entry),
        DatacentsEventsUploadedSensor(coordinator, entry),
    ]

    async_add_entities(sensors)


class DatacentsLastSyncSensor(CoordinatorEntity, SensorEntity):
    """Sensor for last sync timestamp."""

    def __init__(self, coordinator, entry: ConfigEntry) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_last_sync"
        self._attr_translation_key = "last_sync"
        self._attr_has_entity_name = True
        self._attr_device_class = "timestamp"
        self._entry = entry

    @property
    def native_value(self):
        """Return the state of the sensor."""
        if self.coordinator.data:
            return self.coordinator.data.get("last_sync")
        return None

    @property
    def device_info(self):
        """Return device information."""
        return {
            "identifiers": {(DOMAIN, self._entry.entry_id)},
            "name": "Datacents Integration",
            "manufacturer": "Datacents",
            "model": "Home Data Contributor",
            "sw_version": "0.1.0",
        }


class DatacentsEventsUploadedSensor(CoordinatorEntity, SensorEntity):
    """Sensor for number of events uploaded."""

    def __init__(self, coordinator, entry: ConfigEntry) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_events_uploaded"
        self._attr_translation_key = "events_uploaded"
        self._attr_has_entity_name = True
        self._attr_state_class = SensorStateClass.TOTAL_INCREASING
        self._attr_native_unit_of_measurement = "events"
        self._entry = entry
        self._total = 0

    @property
    def native_value(self):
        """Return the state of the sensor."""
        if self.coordinator.data:
            self._total += self.coordinator.data.get("events_uploaded", 0)
        return self._total

    @property
    def device_info(self):
        """Return device information."""
        return {
            "identifiers": {(DOMAIN, self._entry.entry_id)},
            "name": "Datacents Integration",
            "manufacturer": "Datacents",
            "model": "Home Data Contributor",
            "sw_version": "0.1.0",
        }
