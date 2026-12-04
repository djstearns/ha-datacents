"""Tests for weather event creation and Snowflake publishing."""
from __future__ import annotations

import sys
from datetime import datetime
from types import ModuleType
from unittest.mock import Mock
from uuid import UUID

import pytest

from custom_components.datacents import snowflake_client
from custom_components.datacents.const import (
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

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")


@pytest.fixture
def publisher(hass, monkeypatch):
    """Create the weather publisher with a mocked SDK publisher."""
    config = {
        CONF_SNOWFLAKE_ACCOUNT: "test-account",
        CONF_SNOWFLAKE_URL: "https://test-account.snowflakecomputing.com",
        CONF_SNOWFLAKE_USER: "DATACENTS_WEATHER_TEST",
        CONF_SNOWFLAKE_ROLE: "DATACENTS_WEATHER_CONTRIBUTOR_ROLE",
        CONF_SNOWFLAKE_WAREHOUSE: "DATACENTS_WH",
        CONF_SNOWFLAKE_PRIVATE_KEY_FILE: "/config/.storage/datacents/weather_test.p8",
        CONF_SNOWFLAKE_PRIVATE_KEY_PASSPHRASE: "test-passphrase",
    }
    snowflake_publisher = Mock()
    config_factory = Mock(return_value="snowflake-config")
    publisher_factory = Mock(return_value=snowflake_publisher)
    datacents_sdk = ModuleType("datacentslib")
    datacents_sdk.__dict__.update(
        SnowflakeConfig=config_factory,
        SnowflakePublisher=publisher_factory,
    )
    monkeypatch.setitem(sys.modules, "datacents", datacents_sdk)

    client = snowflake_client.SnowflakeWeatherPublisher(hass, config)

    return client, snowflake_publisher, config_factory, publisher_factory


def test_publisher_uses_weather_schema_and_config(publisher) -> None:
    """The SDK receives the configured connection and weather schema."""
    _, _, config_factory, publisher_factory = publisher

    config_factory.assert_called_once()
    config = config_factory.call_args.kwargs
    assert config["database"] == SNOWFLAKE_DATABASE
    assert config["warehouse"] == "DATACENTS_WH"
    assert config["schemas"] == {
        product: SNOWFLAKE_WEATHER_SCHEMA
        for product in ("utilities", "content", "cybersecurity", "weather")
    }
    assert config["properties"]["account"] == "test-account"
    assert config["properties"]["private_key_file"] == (
        "/config/.storage/datacents/weather_test.p8"
    )
    assert config["properties"]["private_key_file_pwd"] == "test-passphrase"
    publisher_factory.assert_called_once_with("snowflake-config")


@pytest.mark.parametrize(
    ("measurement_type", "value", "unit"),
    [
        ("temperature", 21.4, "C"),
        ("dew_point", 12.0, "C"),
        ("humidity", 50, "%"),
        ("pressure", 1013.0, "hPa"),
        ("wind_speed", 2.0, "m/s"),
        ("wind_gust", 4.0, "m/s"),
        ("precipitation", 1.2, "mm"),
        ("uv_index", 3, "index"),
        ("visibility", 10.0, "km"),
        ("condition", "cloudy", "condition"),
    ],
)
@pytest.mark.asyncio
async def test_publish_weather_reading_builds_expected_event(
    publisher, measurement_type, value, unit
) -> None:
    """Each supported weather measurement uses its canonical unit."""
    client, snowflake_publisher, _, _ = publisher
    snowflake_publisher.publish_event.return_value = "receipt"

    result = await client.publish_weather_reading(
        contributor_id="a" * 64,
        sensor_id="weather-sensor-1",
        measurement_type=measurement_type,
        value=value,
        time_zone="America/Los_Angeles",
    )

    assert result == "receipt"
    dataset, event = snowflake_publisher.publish_event.call_args.args
    assert dataset == snowflake_client.WEATHER_DATASET
    UUID(event["event_id"])
    timestamp = datetime.fromisoformat(event["event_timestamp"])
    assert timestamp.utcoffset().total_seconds() == 0
    assert event["contributor_id"] == "a" * 64
    assert event["sensor_id"] == "weather-sensor-1"
    assert event["measurement_type"] == measurement_type
    assert event["unit"] == unit
    assert event["location"] == {"timezone": "America/Los_Angeles"}

    if measurement_type == "condition":
        assert event["value_text"] == value
        assert event["value_number"] is None
    else:
        assert event["value_number"] == float(value)
        assert event["value_text"] is None


@pytest.mark.parametrize(
    ("measurement_type", "value"),
    [
        ("temperature", True),
        ("temperature", float("nan")),
        ("temperature", float("inf")),
        ("condition", ""),
        ("condition", 20),
    ],
)
@pytest.mark.asyncio
async def test_publish_weather_reading_rejects_invalid_values(
    publisher, measurement_type, value
) -> None:
    """Invalid values fail before any publish call is made."""
    client, snowflake_publisher, _, _ = publisher

    with pytest.raises(ValueError):
        await client.publish_weather_reading(
            contributor_id="a" * 64,
            sensor_id="weather-sensor-1",
            measurement_type=measurement_type,
            value=value,
            time_zone=None,
        )

    snowflake_publisher.publish_event.assert_not_called()


@pytest.mark.asyncio
async def test_publish_weather_reading_rejects_empty_sensor_id(publisher) -> None:
    """A sensor identifier is required for every event."""
    client, snowflake_publisher, _, _ = publisher

    with pytest.raises(ValueError, match="sensor_id"):
        await client.publish_weather_reading(
            contributor_id="a" * 64,
            sensor_id="  ",
            measurement_type="temperature",
            value=21.4,
            time_zone=None,
        )

    snowflake_publisher.publish_event.assert_not_called()


@pytest.mark.asyncio
async def test_async_close_runs_sdk_close(publisher) -> None:
    """Closing the integration closes its Snowflake publisher."""
    client, snowflake_publisher, _, _ = publisher

    await client.async_close()

    snowflake_publisher.close.assert_called_once_with()
