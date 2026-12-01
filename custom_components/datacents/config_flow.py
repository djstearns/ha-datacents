"""Config flow for the Datacents weather publisher."""
from __future__ import annotations

import base64
import logging
import os
import secrets
import tempfile
from pathlib import Path
from typing import Any

import voluptuous as vol
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from homeassistant import config_entries
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers import config_validation as cv

from .const import (
    CONF_CONTRIBUTOR_ID,
    CONF_GITHUB_WORKFLOW_COMPLETED,
    CONF_SNOWFLAKE_ACCOUNT,
    CONF_SNOWFLAKE_PRIVATE_KEY_FILE,
    CONF_SNOWFLAKE_PRIVATE_KEY_PASSPHRASE,
    CONF_SNOWFLAKE_ROLE,
    CONF_SNOWFLAKE_URL,
    CONF_SNOWFLAKE_USER,
    CONF_SNOWFLAKE_WAREHOUSE,
    DOMAIN,
    SNOWFLAKE_WEATHER_ROLE,
    SNOWFLAKE_WEATHER_WAREHOUSE,
)

_LOGGER = logging.getLogger(__name__)


def _generate_credentials() -> tuple[str, bytes, str, str]:
    """Generate an encrypted PKCS#8 private key and its workflow public key."""
    contributor_id = secrets.token_hex(32)
    passphrase = secrets.token_urlsafe(32)
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    private_key_pem = private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.BestAvailableEncryption(
            passphrase.encode()
        ),
    )
    public_key = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.DER,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    return (
        contributor_id,
        private_key_pem,
        passphrase,
        base64.b64encode(public_key).decode("ascii"),
    )


def _save_private_key(directory: str, contributor_id: str, key: bytes) -> str:
    """Persist the encrypted private key with restrictive filesystem permissions."""
    key_directory = Path(directory)
    key_directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    os.chmod(key_directory, 0o700)
    key_path = key_directory / f"weather_{contributor_id}.p8"
    descriptor, temporary_path = tempfile.mkstemp(
        dir=key_directory, prefix=".weather-key-"
    )
    try:
        with os.fdopen(descriptor, "wb") as key_file:
            key_file.write(key)
            key_file.flush()
            os.fsync(key_file.fileno())
        os.replace(temporary_path, key_path)
    finally:
        Path(temporary_path).unlink(missing_ok=True)
    return str(key_path)


class DatacentsConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Configure one Snowflake weather contributor."""

    VERSION = 1

    def __init__(self) -> None:
        """Initialize generated credentials for this flow."""
        super().__init__()
        self._credentials: tuple[str, bytes, str, str] | None = None

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Generate contributor credentials and collect Snowflake settings."""
        await self.async_set_unique_id(DOMAIN)
        self._abort_if_unique_id_configured()

        if self._credentials is None:
            self._credentials = await self.hass.async_add_executor_job(
                _generate_credentials
            )

        contributor_id, private_key, passphrase, public_key = self._credentials
        errors: dict[str, str] = {}
        if user_input is not None:
            if not user_input[CONF_GITHUB_WORKFLOW_COMPLETED]:
                errors["base"] = "registration_required"
            else:
                try:
                    private_key_file = await self.hass.async_add_executor_job(
                        _save_private_key,
                        self.hass.config.path(".storage", DOMAIN),
                        contributor_id,
                        private_key,
                    )
                except OSError:
                    _LOGGER.exception("Unable to save the generated private key")
                    errors["base"] = "cannot_save_key"
                else:
                    data = {
                        key: value
                        for key, value in user_input.items()
                        if key != CONF_GITHUB_WORKFLOW_COMPLETED
                    }
                    data[CONF_CONTRIBUTOR_ID] = contributor_id
                    data[CONF_SNOWFLAKE_PRIVATE_KEY_FILE] = private_key_file
                    data[CONF_SNOWFLAKE_PRIVATE_KEY_PASSPHRASE] = passphrase
                    return self.async_create_entry(
                        title="Datacents Weather",
                        data=data,
                    )

        schema = vol.Schema(
            {
                vol.Required(CONF_SNOWFLAKE_ACCOUNT): cv.string,
                vol.Required(CONF_SNOWFLAKE_URL): cv.string,
                vol.Required(
                    CONF_SNOWFLAKE_USER,
                    default=f"DATACENTS_WEATHER_{contributor_id.upper()}",
                ): cv.string,
                vol.Required(
                    CONF_SNOWFLAKE_ROLE, default=SNOWFLAKE_WEATHER_ROLE
                ): cv.string,
                vol.Required(
                    CONF_SNOWFLAKE_WAREHOUSE,
                    default=SNOWFLAKE_WEATHER_WAREHOUSE,
                ): cv.string,
                vol.Required(
                    CONF_GITHUB_WORKFLOW_COMPLETED, default=False
                ): cv.boolean,
            }
        )
        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(
                schema, user_input or {}
            ),
            errors=errors,
            description_placeholders={
                "contributor_id": contributor_id,
                "public_key": public_key,
            },
        )
