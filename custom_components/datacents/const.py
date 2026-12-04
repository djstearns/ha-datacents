"""Constants for the Datacents weather publisher."""

DOMAIN = "datacents"
SERVICE_SNOWFLAKE_PUBLISH = "snowflakepublish"

SUN_EVENT_CONDITIONS = {
    "sensor.sun_next_dawn": "sunny",
    "sensor.sun_next_rising": "sunny",
    "sensor.sun_next_noon": "sunny",
    "sensor.sun_next_dusk": "cloudy",
    "sensor.sun_next_setting": "cloudy",
}
SUN_CONDITION_SENSOR_ID = "sun-condition-cycle"

CONF_CONTRIBUTOR_ID = "contributor_id"
CONF_GITHUB_WORKFLOW_COMPLETED = "github_workflow_completed"
CONF_SNOWFLAKE_ACCOUNT = "snowflake_account"
CONF_SNOWFLAKE_URL = "snowflake_url"
CONF_SNOWFLAKE_USER = "snowflake_user"
CONF_SNOWFLAKE_ROLE = "snowflake_role"
CONF_SNOWFLAKE_WAREHOUSE = "snowflake_warehouse"
CONF_SNOWFLAKE_PRIVATE_KEY_FILE = "snowflake_private_key_file"
CONF_SNOWFLAKE_PRIVATE_KEY_PASSPHRASE = "snowflake_private_key_passphrase"

SNOWFLAKE_DATABASE = "DATACENTS"
SNOWFLAKE_WEATHER_SCHEMA = "WEATHER"
SNOWFLAKE_WEATHER_ROLE = "DATACENTS_WEATHER_CONTRIBUTOR_ROLE"
SNOWFLAKE_WEATHER_WAREHOUSE = "DATACENTS_WH"
