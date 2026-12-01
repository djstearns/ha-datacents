# Secrets Management

The integration creates and stores the Datacents contributor credentials during
its Home Assistant setup flow.

## Generated credentials

The setup flow generates a random 64-character hexadecimal contributor ID and
an encrypted RSA PKCS#8 key pair. It displays the contributor ID and the
base64-encoded DER public key. Copy both into the GitHub **Onboard Weather
Contributor** workflow; never paste or upload the private key.

After the workflow succeeds, confirm this in the setup flow. Home Assistant
saves the encrypted private key under `.storage/datacents/` with restricted
file permissions. Its generated passphrase is kept in the config entry and is
used by the Snowflake connector; users do not need to generate keys or run
OpenSSL themselves.

Snowflake account and URL are entered in the flow. The contributor user, role,
and warehouse are prefilled from the weather onboarding configuration.

## Least privilege

Use the provisioned weather contributor role. It should have only the
permissions required to use the configured warehouse, database, weather
schema, and insert into `WEATHER_SENSOR_READINGS`.

## Security checklist

- Keep Home Assistant backups and the config directory protected; they contain
  the private key and its passphrase.
- Never put a private key in the repository, workflow inputs, or GitHub Actions
  artifacts. The onboarding workflow needs only the public key.
- Use a unique key per contributor and rotate it if exposed.
- Do not use a raw entity ID or friendly name as the published sensor ID.
- Review Snowflake query history for unexpected inserts.

See the [weather onboarding guide](process_weather_events.md)
and [Snowflake key-pair authentication documentation](https://docs.snowflake.com/en/user-guide/key-pair-auth).
