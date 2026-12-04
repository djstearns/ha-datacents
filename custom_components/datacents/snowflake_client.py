"""Weather publishing through the py-datacentslib Snowflake publisher."""
from __future__ import annotations

import math
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Any
from uuid import uuid4

from homeassistant.core import HomeAssistant

from .const import (
    CONF_SNOWFLAKE_ACCOUNT,
    CONF_SNOWFLAKE_PRIVATE_KEY_FILE,
    CONF_SNOWFLAKE_PRIVATE_KEY_PASSPHRASE,
    CONF_SNOWFLAKE_ROLE,
    CONF_SNOWFLAKE_URL,
    CONF_SNOWFLAKE_USER,
    CONF_SNOWFLAKE_WAREHOUSE,
    SNOWFLAKE_DATABASE,
    SNOWFLAKE_WEATHER_SCHEMA,
)

if TYPE_CHECKING:
    from datacentslib.snowpipe import BatchReceipt

WEATHER_DATASET = "weather.weather_sensor_readings"
WEATHER_UNITS = {
    "temperature": "C",
    "dew_point": "C",
    "humidity": "%",
    "pressure": "hPa",
    "wind_speed": "m/s",
    "wind_gust": "m/s",
    "precipitation": "mm",
    "uv_index": "index",
    "visibility": "km",
    "condition": "condition",
}


class SnowflakeWeatherPublisher:
    """Publish one weather reading with the synchronous py-datacentslib API."""

    def __init__(self, hass: HomeAssistant, config: dict[str, Any]) -> None:
        """Create a publisher from Home Assistant's protected config entry."""
        from datacentslib import SnowflakeConfig, SnowflakePublisher

        self._hass = hass
        warehouse = config[CONF_SNOWFLAKE_WAREHOUSE]
        properties: dict[str, Any] = {
            "account": config[CONF_SNOWFLAKE_ACCOUNT],
            "user": config[CONF_SNOWFLAKE_USER],
            "role": config[CONF_SNOWFLAKE_ROLE],
            "warehouse": warehouse,
            "url": config[CONF_SNOWFLAKE_URL],
            "private_key_file": config[CONF_SNOWFLAKE_PRIVATE_KEY_FILE],
            "private_key_file_pwd": config[CONF_SNOWFLAKE_PRIVATE_KEY_PASSPHRASE],
        }

        self._publisher = SnowflakePublisher(
            SnowflakeConfig(
                database=SNOWFLAKE_DATABASE,
                warehouse=warehouse,
                schemas={
                    product: SNOWFLAKE_WEATHER_SCHEMA
                    for product in (
                        "utilities",
                        "content",
                        "cybersecurity",
                        "weather",
                    )
                },
                properties=properties,
            )
        )

    async def publish_weather_reading(
        self,
        *,
        contributor_id: str,
        sensor_id: str,
        measurement_type: str,
        value: Any,
        time_zone: str | None,
    ) -> BatchReceipt:
        """Build and publish one event using the documented weather dataset."""
        if not sensor_id.strip():
            raise ValueError("sensor_id must not be empty")

        event: dict[str, Any] = {
            "event_id": str(uuid4()),
            "contributor_id": contributor_id,
            "event_timestamp": datetime.now(timezone.utc).isoformat(),
            "sensor_id": sensor_id,
            "measurement_type": measurement_type,
            "value_number": None,
            "value_text": None,
            "unit": WEATHER_UNITS[measurement_type],
        }
        if measurement_type == "condition":
            if not isinstance(value, str) or not value.strip():
                raise ValueError("condition value must be non-empty text")
            event["value_text"] = value
        else:
            if isinstance(value, bool):
                raise ValueError("weather value must be numeric")
            try:
                numeric_value = float(value)
            except (TypeError, ValueError) as err:
                raise ValueError("weather value must be numeric") from err
            if not math.isfinite(numeric_value):
                raise ValueError("weather value must be finite")
            event["value_number"] = numeric_value

        if time_zone:
            event["location"] = {"timezone": time_zone}

        return await self._hass.async_add_executor_job(
            self._publisher.publish_event,
            WEATHER_DATASET,
            event,
        )

    async def async_close(self) -> None:
        """Close the publisher outside Home Assistant's event loop."""
        await self._hass.async_add_executor_job(self._publisher.close)
