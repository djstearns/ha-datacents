"""The Datacents weather publisher integration."""
from __future__ import annotations

import logging
from datetime import datetime

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import (
    Event,
    EventStateChangedData,
    HomeAssistant,
    ServiceCall,
    State,
)
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.event import async_track_state_change_event
import voluptuous as vol
from homeassistant.util import dt as dt_util

from .const import (
    CONF_CONTRIBUTOR_ID,
    DOMAIN,
    SERVICE_SNOWFLAKE_PUBLISH,
    SUN_CONDITION_SENSOR_ID,
    SUN_EVENT_CONDITIONS,
)
from .snowflake_client import SnowflakeWeatherPublisher

_LOGGER = logging.getLogger(__name__)

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

PUBLISH_WEATHER_SCHEMA = vol.Schema(
    {
        vol.Required("sensor_id"): cv.string,
        vol.Required("measurement_type"): vol.In(
            (
                "temperature",
                "dew_point",
                "humidity",
                "pressure",
                "wind_speed",
                "wind_gust",
                "precipitation",
                "uv_index",
                "visibility",
                "condition",
            )
        ),
        vol.Required("value"): vol.Any(str, int, float),
    }
)


def _sun_event_condition(
    entity_id: str,
    old_state: State | None,
    new_state: State | None,
    now: datetime,
) -> str | None:
    """Return a condition when a scheduled Sun event has just passed."""
    condition = SUN_EVENT_CONDITIONS.get(entity_id)
    if condition is None or old_state is None or new_state is None:
        return None

    previous_event = dt_util.parse_datetime(old_state.state)
    next_event = dt_util.parse_datetime(new_state.state)
    if previous_event is None or next_event is None:
        return None

    return condition if previous_event <= now < next_event else None


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    """Set up the Datacents integration."""
    hass.data.setdefault(DOMAIN, {})
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up the weather publisher from a config entry."""
    publisher = await hass.async_add_executor_job(
        SnowflakeWeatherPublisher, hass, entry.data
    )
    hass.data[DOMAIN][entry.entry_id] = publisher

    async def handle_snowflakepublish(call: ServiceCall) -> None:
        """Publish one weather reading to Snowflake."""
        receipt = await publisher.publish_weather_reading(
            contributor_id=entry.data[CONF_CONTRIBUTOR_ID],
            sensor_id=call.data["sensor_id"],
            measurement_type=call.data["measurement_type"],
            value=call.data["value"],
            time_zone=hass.config.time_zone,
        )
        _LOGGER.info("Published weather reading (%s)", receipt.dataset)

    hass.services.async_register(
        DOMAIN,
        SERVICE_SNOWFLAKE_PUBLISH,
        handle_snowflakepublish,
        schema=PUBLISH_WEATHER_SCHEMA,
    )

    async def handle_sun_state_change(
        event: Event[EventStateChangedData],
    ) -> None:
        """Publish the configured condition after a Sun event passes."""
        condition = _sun_event_condition(
            event.data["entity_id"],
            event.data["old_state"],
            event.data["new_state"],
            dt_util.utcnow(),
        )
        if condition is None:
            return

        await hass.services.async_call(
            DOMAIN,
            SERVICE_SNOWFLAKE_PUBLISH,
            {
                "sensor_id": SUN_CONDITION_SENSOR_ID,
                "measurement_type": "condition",
                "value": condition,
            },
            blocking=True,
        )

    entry.async_on_unload(
        async_track_state_change_event(
            hass, list(SUN_EVENT_CONDITIONS), handle_sun_state_change
        )
    )
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload the weather publisher."""
    publisher = hass.data[DOMAIN].pop(entry.entry_id)
    hass.services.async_remove(DOMAIN, SERVICE_SNOWFLAKE_PUBLISH)
    await publisher.async_close()
    return True
