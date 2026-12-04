# Datacents Weather Publisher

The Datacents Home Assistant integration provides one action for publishing a
sample weather reading to Snowflake. It uses
[`py-datacentslib`](https://pypi.org/project/py-datacentslib/) 0.0.2 and its
`SnowflakePublisher`. It does not collect or publish other data products.

## Install

Install **Datacents** from the Home Assistant Marketplace, then add it from
**Settings > Devices & Services > Add Integration**. The setup flow generates
the contributor ID and encrypted RSA key pair and displays the ID and public
key. Copy them into the GitHub **Onboard Weather Contributor** workflow and
finish setup after that workflow succeeds.

Enter the Snowflake account and URL. The provisioned user, role, and warehouse
are prefilled by the flow. The private key stays in Home Assistant's protected
storage and is not shown or sent to GitHub.

## Publish a weather reading

Use the `datacents.snowflakepublish` action:

```yaml
action: datacents.snowflakepublish
data:
  sensor_id: weather-sensor-1
  measurement_type: temperature
  value: 21.4
```

`sensor_id` must be pseudonymous; do not use a Home Assistant entity ID or
friendly name. Supported measurement types are `temperature`, `dew_point`,
`humidity`, `pressure`, `wind_speed`, `wind_gust`, `precipitation`, `uv_index`,
`visibility`, and `condition`. Numeric readings use the canonical units from
the [weather data product specification](https://github.com/djstearns/datacents/blob/main/docs/specs/weather-data-product.md).
For a text condition, pass the condition as the value:

```yaml
action: datacents.snowflakepublish
data:
  sensor_id: weather-sensor-1
  measurement_type: condition
  value: cloudy
```

The integration creates the event ID and UTC timestamp and adds the configured
contributor ID. It sends one event to
`weather.weather_sensor_readings`; Snowflake validation and publishing are
handled by `py-datacentslib`.

## Automatic Sun-cycle publishing

When a configured Sun event timestamp passes, the integration calls the same
publisher using the credentials saved during setup. Dawn, rising, and noon
publish `sunny`; dusk and setting publish `cloudy`. These are schedule-derived
labels, not observed weather conditions, and use the pseudonymous sensor ID
`sun-condition-cycle`.

## Tests

Install the test dependencies and run the integration tests:

```shell
python -m pip install -r requirements_test.txt
pytest
```

When developing from a Home Assistant Core checkout, install the library in
Core's active development environment as well:

```shell
uv pip install py-datacentslib==0.0.2
```

## Releases

Update the `version` in
[manifest.json](custom_components/datacents/manifest.json), commit and push the
change, then push a matching `vX.Y.Z` tag. The release workflow checks that the
tag matches the manifest, validates the integration, packages
`custom_components/datacents`, and publishes a GitHub Release with generated
release notes.

## Security

Snowflake settings are stored in Home Assistant's config entry. The private
key remains in the configured file path and is not included in event data or
logs. See [SECRETS_MANAGEMENT.md](SECRETS_MANAGEMENT.md) for key handling and
least-privilege guidance.

## Support

- Issues: https://github.com/djstearns/ha-datacents/issues
- Weather onboarding guide: [process_weather_events.md](process_weather_events.md)
- Main Datacents project: https://github.com/djstearns/datacents

v0.1.5 update
