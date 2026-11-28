"""Constants for the Datacents integration."""

DOMAIN = "datacents"

# Configuration keys
CONF_SNOWFLAKE_ACCOUNT = "snowflake_account"
CONF_SNOWFLAKE_USER = "snowflake_user"
CONF_SNOWFLAKE_PRIVATE_KEY = "snowflake_private_key"
CONF_SNOWFLAKE_DATABASE = "snowflake_database"
CONF_SNOWFLAKE_SCHEMA = "snowflake_schema"
CONF_SNOWFLAKE_PIPE = "snowflake_pipe"
CONF_CONTRIBUTOR_ID = "contributor_id"

# Data product types
DATA_PRODUCT_UTILITIES = "utilities"
DATA_PRODUCT_CONTENT = "content"
DATA_PRODUCT_SECURITY = "security"

# Default values
DEFAULT_SCAN_INTERVAL = 300  # 5 minutes
DEFAULT_BATCH_SIZE = 100

# Synology router constants
SYNOLOGY_API_PATH = "/webapi/entry.cgi"
SYNOLOGY_SECURITY_API = "SYNO.Core.Security.DSM"
SYNOLOGY_FIREWALL_API = "SYNO.Core.Firewall"

# Event types for cybersecurity
EVENT_TYPE_PORT_SCAN = "port_scan"
EVENT_TYPE_BRUTE_FORCE = "brute_force"
EVENT_TYPE_MALWARE_CONNECTION = "malware_connection"
EVENT_TYPE_DDOS_ATTEMPT = "ddos_attempt"
EVENT_TYPE_EXPLOIT_ATTEMPT = "exploit_attempt"
EVENT_TYPE_SUSPICIOUS_TRAFFIC = "suspicious_traffic"
EVENT_TYPE_UNAUTHORIZED_ACCESS = "unauthorized_access"

# Severity levels
SEVERITY_LOW = "low"
SEVERITY_MEDIUM = "medium"
SEVERITY_HIGH = "high"
SEVERITY_CRITICAL = "critical"

# Services
SERVICE_UPLOAD_EVENT = "upload_event"
SERVICE_SYNC_NOW = "sync_now"
SERVICE_PAUSE = "pause"
SERVICE_RESUME = "resume"
