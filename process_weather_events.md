# Weather Contributor Setup

This guide covers creating a development Snowflake user and publishing one
weather reading with the Datacents Home Assistant integration. The uploader
uses Snowflake Connector key-pair authentication; contributors do not use OIDC.

## Requirements

- Home Assistant with the Datacents integration installed
- A Snowflake weather product deployed to the development account

The onboarding workflow accepts an RSA public key as base64-encoded DER. An
OpenSSH `ssh-ed25519` key is not compatible with Snowflake key-pair setup.
Do not submit a private key to GitHub.

## One-time Snowflake and GitHub setup

1. Deploy the weather schema and ensure the `DATACENTS_WH` warehouse exists.
2. As `ACCOUNTADMIN`, run
   [`scripts/setup_weather_contributors.sql`](../../scripts/setup_weather_contributors.sql)
   once in the development account. This creates:
   - `DATACENTS_WEATHER_CONTRIBUTOR_ROLE`, which can insert into the weather
     table and use the database, schema, and warehouse.
   - `DATACENTS_WEATHER_ONBOARDING_ROLE` and the
     `SVC_DATACENTS_WEATHER_ONBOARDER` service user for GitHub Actions.
3. In repository **Settings → Environments**, create
   `snowflake-development-onboarding`, restrict it to `main`, and require
   approval. Add these environment variables:
   - `SNOWFLAKE_ACCOUNT`
   - `SNOWFLAKE_ONBOARDING_USER` = `SVC_DATACENTS_WEATHER_ONBOARDER`
   - `SNOWFLAKE_ONBOARDING_ROLE` = `DATACENTS_WEATHER_ONBOARDING_ROLE`
   - `SNOWFLAKE_WAREHOUSE` = `DATACENTS_WH`
4. Configure Snowflake OIDC trust for the onboarding service user with issuer
   `https://token.actions.githubusercontent.com` and subject
   `repo:djstearns/datacents:environment:snowflake-development-onboarding`.

The onboarding workflow uses OIDC only for this restricted administrative
connection. It does not receive contributor private keys.

## Create contributor credentials

Start adding the integration from **Settings → Devices & Services → Add
Integration → Datacents**. The config flow generates the 64-character
contributor ID and encrypted RSA PKCS#8 key pair. Copy the displayed
contributor ID and base64 public key; the private key remains in protected
Home Assistant storage.

## Register the contributor

1. In GitHub, open **Actions → Onboard Weather Contributor → Run workflow** on
   `main`.
2. Enter the contributor ID and paste the public key displayed in the
   Home Assistant config flow.
3. After approval, the workflow creates the Snowflake service user
   `DATACENTS_WEATHER_<CONTRIBUTOR_ID>` and grants it
   `DATACENTS_WEATHER_CONTRIBUTOR_ROLE`.
4. Return to Home Assistant, enter the Snowflake account and URL, and confirm
   the onboarding workflow succeeded. The user, role, and warehouse are
   prefilled.

The workflow accepts only the public key. It never uploads, stores, or returns
the contributor's private key. Re-running onboarding for the same ID replaces
that user's registered public key.

## Upload a weather reading

After setup, use the `datacents.snowflakepublish` action and supply a
pseudonymous sensor ID, measurement type, and current value. For example:

```yaml
action: datacents.snowflakepublish
data:
  sensor_id: weather-sensor-1
  measurement_type: temperature
  value: 21.4
```

The sensor ID must be pseudonymous; do not use the raw Home Assistant entity
ID or friendly name. The script supports `temperature`, `dew_point`, `humidity`,
`pressure`, `wind_speed`, `wind_gust`, `precipitation`, `uv_index`,
`visibility`, and `condition`. Use `--measurement-type condition --value cloudy`
for a text condition. Numeric readings use canonical units defined in the
[weather specification](../specs/weather-data-product.md).

The action publishes one event through `SnowflakePublisher` in
`py-datacentslib`.
It does not collect readings automatically; the value is supplied when the
action runs.

## Security notes

- Never put a private key in the repository, workflow inputs, or GitHub Actions
  artifacts. The onboarding flow needs only the public key.
- Protect Home Assistant backups and the config directory; they contain the
  generated private key and passphrase.
- This direct-insert development setup does not enforce that a contributor's
  submitted `contributor_id` matches their Snowflake username. Production
  ingestion should derive the contributor ID in a trusted service.
- To revoke a contributor, use an administrator session to revoke
  `DATACENTS_WEATHER_CONTRIBUTOR_ROLE` from their Snowflake user and then drop
  the user if appropriate.
