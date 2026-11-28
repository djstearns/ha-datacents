"""Config flow for Datacents integration."""
from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.core import HomeAssistant, callback
from homeassistant.data_entry_flow import FlowResult
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import config_validation as cv

from .const import (
    DOMAIN,
    CONF_SNOWFLAKE_ACCOUNT,
    CONF_SNOWFLAKE_USER,
    CONF_SNOWFLAKE_PRIVATE_KEY,
    CONF_SNOWFLAKE_DATABASE,
    CONF_SNOWFLAKE_SCHEMA,
    CONF_SNOWFLAKE_PIPE,
    CONF_CONTRIBUTOR_ID,
)

_LOGGER = logging.getLogger(__name__)

# Step 1: Datacents account configuration
STEP_USER_DATA_SCHEMA = vol.Schema({
    vol.Required(CONF_CONTRIBUTOR_ID): cv.string,
})

# Step 2: Snowflake configuration
STEP_SNOWFLAKE_DATA_SCHEMA = vol.Schema({
    vol.Required(CONF_SNOWFLAKE_ACCOUNT): cv.string,
    vol.Required(CONF_SNOWFLAKE_USER): cv.string,
    vol.Required(CONF_SNOWFLAKE_PRIVATE_KEY): cv.string,
    vol.Required(CONF_SNOWFLAKE_DATABASE, default="DATACENTS"): cv.string,
    vol.Required(CONF_SNOWFLAKE_SCHEMA, default="CYBERSECURITY"): cv.string,
    vol.Required(CONF_SNOWFLAKE_PIPE): cv.string,
})

# Step 3: Synology router configuration (optional)
STEP_SYNOLOGY_DATA_SCHEMA = vol.Schema({
    vol.Optional("synology_host"): cv.string,
    vol.Optional("synology_port", default=5001): cv.port,
    vol.Optional("synology_username"): cv.string,
    vol.Optional("synology_password"): cv.string,
    vol.Optional("synology_use_ssl", default=True): cv.boolean,
})


async def validate_snowflake_connection(
    hass: HomeAssistant, data: dict[str, Any]
) -> dict[str, Any]:
    """Validate Snowflake connection."""
    from .snowflake_client import SnowflakeStreamingClient

    try:
        client = SnowflakeStreamingClient(
            account=data[CONF_SNOWFLAKE_ACCOUNT],
            user=data[CONF_SNOWFLAKE_USER],
            private_key=data[CONF_SNOWFLAKE_PRIVATE_KEY],
            database=data[CONF_SNOWFLAKE_DATABASE],
            schema=data[CONF_SNOWFLAKE_SCHEMA],
            pipe=data[CONF_SNOWFLAKE_PIPE],
        )

        # Test connection
        await client.test_connection()
        await client.close()

        return {"title": f"Datacents ({data[CONF_CONTRIBUTOR_ID]})"}

    except Exception as err:
        _LOGGER.exception("Error connecting to Snowflake")
        raise CannotConnect from err


async def validate_synology_connection(
    hass: HomeAssistant, data: dict[str, Any]
) -> None:
    """Validate Synology router connection."""
    from .synology_security import SynologySecurityMonitor

    if not data.get("synology_host"):
        return  # Synology is optional

    try:
        monitor = SynologySecurityMonitor(
            host=data["synology_host"],
            port=data.get("synology_port", 5001),
            username=data["synology_username"],
            password=data["synology_password"],
            use_ssl=data.get("synology_use_ssl", True),
        )

        # Test connection
        await monitor.test_connection()
        await monitor.close()

    except Exception as err:
        _LOGGER.exception("Error connecting to Synology router")
        raise CannotConnect from err


class DatacentsConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Datacents."""

    VERSION = 1

    def __init__(self) -> None:
        """Initialize the config flow."""
        self.data: dict[str, Any] = {}

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Handle the initial step - Datacents account."""
        errors: dict[str, str] = {}

        if user_input is not None:
            self.data.update(user_input)
            return await self.async_step_snowflake()

        return self.async_show_form(
            step_id="user",
            data_schema=STEP_USER_DATA_SCHEMA,
            errors=errors,
            description_placeholders={
                "docs_url": "https://docs.datacents.io/setup",
            },
        )

    async def async_step_snowflake(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Handle Snowflake configuration step."""
        errors: dict[str, str] = {}

        if user_input is not None:
            self.data.update(user_input)

            try:
                info = await validate_snowflake_connection(self.hass, self.data)
            except CannotConnect:
                errors["base"] = "cannot_connect"
            except Exception:  # pylint: disable=broad-except
                _LOGGER.exception("Unexpected exception")
                errors["base"] = "unknown"
            else:
                # Snowflake connection successful, move to Synology step
                return await self.async_step_synology()

        return self.async_show_form(
            step_id="snowflake",
            data_schema=STEP_SNOWFLAKE_DATA_SCHEMA,
            errors=errors,
            description_placeholders={
                "docs_url": "https://docs.datacents.io/snowflake-setup",
            },
        )

    async def async_step_synology(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Handle Synology router configuration step (optional)."""
        errors: dict[str, str] = {}

        if user_input is not None:
            # Only validate if user provided Synology details
            if user_input.get("synology_host"):
                try:
                    await validate_synology_connection(self.hass, user_input)
                    self.data.update(user_input)
                except CannotConnect:
                    errors["base"] = "cannot_connect"
                except Exception:  # pylint: disable=broad-except
                    _LOGGER.exception("Unexpected exception")
                    errors["base"] = "unknown"

                if errors:
                    return self.async_show_form(
                        step_id="synology",
                        data_schema=STEP_SYNOLOGY_DATA_SCHEMA,
                        errors=errors,
                    )

            # Create the config entry
            return self.async_create_entry(
                title=f"Datacents ({self.data[CONF_CONTRIBUTOR_ID]})",
                data=self.data,
            )

        return self.async_show_form(
            step_id="synology",
            data_schema=STEP_SYNOLOGY_DATA_SCHEMA,
            errors=errors,
            description_placeholders={
                "note": "Synology router configuration is optional. Leave blank to skip.",
            },
        )

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> DatacentsOptionsFlowHandler:
        """Get the options flow for this handler."""
        return DatacentsOptionsFlowHandler(config_entry)


class DatacentsOptionsFlowHandler(config_entries.OptionsFlow):
    """Handle Datacents options."""

    def __init__(self, config_entry: config_entries.ConfigEntry) -> None:
        """Initialize options flow."""
        self.config_entry = config_entry

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Manage the options."""
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)

        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema({
                vol.Optional(
                    "scan_interval",
                    default=self.config_entry.options.get("scan_interval", 300),
                ): cv.positive_int,
                vol.Optional(
                    "batch_size",
                    default=self.config_entry.options.get("batch_size", 100),
                ): cv.positive_int,
            }),
        )


class CannotConnect(HomeAssistantError):
    """Error to indicate we cannot connect."""
