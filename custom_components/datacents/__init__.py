"""The Datacents integration."""
from __future__ import annotations

import logging
from datetime import timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
import voluptuous as vol

from .const import (
    DOMAIN,
    DEFAULT_SCAN_INTERVAL,
    SERVICE_UPLOAD_EVENT,
    SERVICE_SYNC_NOW,
    SERVICE_PAUSE,
    SERVICE_RESUME,
)
from .snowflake_client import SnowflakeStreamingClient
from .synology_security import SynologySecurityMonitor

_LOGGER = logging.getLogger(__name__)

PLATFORMS: list[Platform] = [Platform.SENSOR]

# Service schemas
SERVICE_UPLOAD_EVENT_SCHEMA = vol.Schema({
    vol.Required("event_type"): cv.string,
    vol.Required("event_data"): dict,
})


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    """Set up the Datacents component."""
    hass.data.setdefault(DOMAIN, {})
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Datacents from a config entry."""

    # Initialize Snowflake streaming client
    snowflake_client = SnowflakeStreamingClient(
        account=entry.data["snowflake_account"],
        user=entry.data["snowflake_user"],
        private_key=entry.data["snowflake_private_key"],
        database=entry.data["snowflake_database"],
        schema=entry.data["snowflake_schema"],
        pipe=entry.data["snowflake_pipe"],
    )

    # Initialize Synology security monitor if configured
    synology_monitor = None
    if "synology_host" in entry.data:
        synology_monitor = SynologySecurityMonitor(
            host=entry.data["synology_host"],
            port=entry.data.get("synology_port", 5001),
            username=entry.data["synology_username"],
            password=entry.data["synology_password"],
        )

    # Create coordinator for periodic updates
    coordinator = DatacentsDataUpdateCoordinator(
        hass,
        snowflake_client=snowflake_client,
        synology_monitor=synology_monitor,
        contributor_id=entry.data["contributor_id"],
    )

    # Fetch initial data
    await coordinator.async_config_entry_first_refresh()

    # Store coordinator in hass data
    hass.data[DOMAIN][entry.entry_id] = {
        "coordinator": coordinator,
        "snowflake_client": snowflake_client,
        "synology_monitor": synology_monitor,
    }

    # Set up platforms
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    # Register services
    async def handle_upload_event(call: ServiceCall) -> None:
        """Handle manual event upload service call."""
        event_type = call.data["event_type"]
        event_data = call.data["event_data"]

        await coordinator.async_upload_event(event_type, event_data)
        _LOGGER.info("Manually uploaded event: %s", event_type)

    async def handle_sync_now(call: ServiceCall) -> None:
        """Handle sync now service call."""
        await coordinator.async_request_refresh()
        _LOGGER.info("Manual sync triggered")

    async def handle_pause(call: ServiceCall) -> None:
        """Handle pause service call."""
        coordinator.update_interval = None
        _LOGGER.info("Data collection paused")

    async def handle_resume(call: ServiceCall) -> None:
        """Handle resume service call."""
        coordinator.update_interval = timedelta(seconds=DEFAULT_SCAN_INTERVAL)
        await coordinator.async_request_refresh()
        _LOGGER.info("Data collection resumed")

    # Register services
    hass.services.async_register(
        DOMAIN,
        SERVICE_UPLOAD_EVENT,
        handle_upload_event,
        schema=SERVICE_UPLOAD_EVENT_SCHEMA,
    )
    hass.services.async_register(DOMAIN, SERVICE_SYNC_NOW, handle_sync_now)
    hass.services.async_register(DOMAIN, SERVICE_PAUSE, handle_pause)
    hass.services.async_register(DOMAIN, SERVICE_RESUME, handle_resume)

    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    if unload_ok := await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        # Clean up
        data = hass.data[DOMAIN].pop(entry.entry_id)
        if snowflake_client := data.get("snowflake_client"):
            await snowflake_client.close()
        if synology_monitor := data.get("synology_monitor"):
            await synology_monitor.close()

    return unload_ok


class DatacentsDataUpdateCoordinator(DataUpdateCoordinator):
    """Class to manage fetching Datacents data."""

    def __init__(
        self,
        hass: HomeAssistant,
        snowflake_client: SnowflakeStreamingClient,
        synology_monitor: SynologySecurityMonitor | None,
        contributor_id: str,
    ) -> None:
        """Initialize."""
        self.snowflake_client = snowflake_client
        self.synology_monitor = synology_monitor
        self.contributor_id = contributor_id
        self._paused = False

        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(seconds=DEFAULT_SCAN_INTERVAL),
        )

    async def _async_update_data(self):
        """Fetch data from Synology and upload to Snowflake."""
        if self._paused:
            return {}

        try:
            events = []

            # Collect security events from Synology if configured
            if self.synology_monitor:
                security_events = await self.synology_monitor.get_security_events()
                events.extend(security_events)

            # Collect energy/water data from Home Assistant entities
            energy_events = await self._collect_energy_events()
            events.extend(energy_events)

            # Upload to Snowflake if we have events
            if events:
                await self.snowflake_client.upload_events(events)
                _LOGGER.info("Uploaded %d events to Snowflake", len(events))

            return {
                "last_sync": self.hass.helpers.template.now(),
                "events_uploaded": len(events),
            }

        except Exception as err:
            raise UpdateFailed(f"Error communicating with services: {err}") from err

    async def _collect_energy_events(self) -> list[dict]:
        """Collect energy and water usage events from Home Assistant entities."""
        events = []

        # Find all energy sensors
        for entity_id, state in self.hass.states.async_all():
            if entity_id.startswith("sensor.") and state.attributes.get("device_class") in ["energy", "power"]:
                try:
                    value = float(state.state)
                    events.append({
                        "contributor_id": self.contributor_id,
                        "event_type": "electric_usage",
                        "entity_id": entity_id,
                        "value": value,
                        "unit": state.attributes.get("unit_of_measurement"),
                        "timestamp": state.last_updated.isoformat(),
                    })
                except (ValueError, TypeError):
                    continue

        return events

    async def async_upload_event(self, event_type: str, event_data: dict) -> None:
        """Upload a single event to Snowflake."""
        event_data["contributor_id"] = self.contributor_id
        event_data["event_type"] = event_type
        await self.snowflake_client.upload_events([event_data])
