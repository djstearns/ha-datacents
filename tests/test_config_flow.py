"""Tests for Datacents contributor onboarding."""
from __future__ import annotations

import base64
import stat
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import AsyncMock, Mock

import pytest
from cryptography.hazmat.primitives import serialization
from homeassistant.data_entry_flow import FlowResultType

import custom_components.datacents as datacents
from custom_components.datacents.const import (
    CONF_CONTRIBUTOR_ID,
    CONF_GITHUB_WORKFLOW_COMPLETED,
    CONF_SNOWFLAKE_PRIVATE_KEY_FILE,
    CONF_SNOWFLAKE_PRIVATE_KEY_PASSPHRASE,
    DOMAIN,
)

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")


@pytest.mark.asyncio
async def test_user_flow_generates_and_saves_registered_key(hass, monkeypatch) -> None:
    """The flow exposes a public key and stores its matching private key."""
    fake_publisher = Mock()
    fake_publisher.async_close = AsyncMock()
    fake_publisher.publish_weather_reading = AsyncMock(
        return_value=Mock(dataset="weather.weather_sensor_readings")
    )
    monkeypatch.setattr(
        datacents, "SnowflakeWeatherPublisher", Mock(return_value=fake_publisher)
    )

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "user"}
    )

    assert result["type"] is FlowResultType.FORM
    placeholders = result["description_placeholders"]
    contributor_id = placeholders["contributor_id"]
    public_key = placeholders["public_key"]

    assert len(contributor_id) == 64
    assert all(character in "0123456789abcdef" for character in contributor_id)
    public_der = base64.b64decode(public_key, validate=True)

    user_input = {
        "snowflake_account": "test-account",
        "snowflake_url": "https://test-account.snowflakecomputing.com",
        "snowflake_user": f"DATACENTS_WEATHER_{contributor_id.upper()}",
        "snowflake_role": "DATACENTS_WEATHER_CONTRIBUTOR_ROLE",
        "snowflake_warehouse": "DATACENTS_WH",
        CONF_GITHUB_WORKFLOW_COMPLETED: False,
    }

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], user_input=user_input
    )

    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "registration_required"}
    assert not list(
        Path(hass.config.path(".storage", DOMAIN)).glob("weather_*.p8")
    )

    user_input[CONF_GITHUB_WORKFLOW_COMPLETED] = True
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], user_input=user_input
    )

    assert result["type"] is FlowResultType.CREATE_ENTRY
    entry = hass.config_entries.async_entries(DOMAIN)[0]
    key_path = Path(entry.data[CONF_SNOWFLAKE_PRIVATE_KEY_FILE])
    passphrase = entry.data[CONF_SNOWFLAKE_PRIVATE_KEY_PASSPHRASE]

    assert entry.data[CONF_CONTRIBUTOR_ID] == contributor_id
    assert key_path.is_file()
    assert stat.S_IMODE(key_path.stat().st_mode) == 0o600

    private_key = serialization.load_pem_private_key(
        key_path.read_bytes(), password=passphrase.encode()
    )
    derived_public_der = private_key.public_key().public_bytes(
        serialization.Encoding.DER,
        serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    assert derived_public_der == public_der
    assert CONF_GITHUB_WORKFLOW_COMPLETED not in entry.data

    now = datetime.now(timezone.utc)
    hass.states.async_set(
        "sensor.sun_next_dawn",
        (now - timedelta(seconds=1)).isoformat(),
    )
    hass.states.async_set(
        "sensor.sun_next_dawn",
        (now + timedelta(days=1)).isoformat(),
    )
    await hass.async_block_till_done()

    fake_publisher.publish_weather_reading.assert_awaited_once_with(
        contributor_id=contributor_id,
        sensor_id="sun-condition-cycle",
        measurement_type="condition",
        value="sunny",
        time_zone=hass.config.time_zone,
    )
