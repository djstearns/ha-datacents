"""The Datacents weather publisher integration."""
from __future__ import annotations

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.helpers import config_validation as cv
import voluptuous as vol

from .const import (
    CONF_CONTRIBUTOR_ID,
    DOMAIN,
    SERVICE_SNOWFLAKE_PUBLISH,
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
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload the weather publisher."""
    publisher = hass.data[DOMAIN].pop(entry.entry_id)
    hass.services.async_remove(DOMAIN, SERVICE_SNOWFLAKE_PUBLISH)
    await publisher.async_close()
    return True
