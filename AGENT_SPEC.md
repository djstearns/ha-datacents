# Datacents Integration Generator Agent Specification

## Overview
This document specifies an autonomous agent that can automatically generate Home Assistant integrations for collecting and uploading data to Datacents' Snowflake data warehouse. The agent discovers devices and services in Home Assistant, determines what data products they belong to, and generates the necessary code to collect and upload that data.

## Agent Capabilities

### 1. Device Discovery
The agent must be able to:
- Scan all entities in Home Assistant
- Identify device types based on entity_id prefix, domain, and device_class
- Classify devices into data product categories:
  - **Utilities**: power, energy, water, gas sensors
  - **Content**: media players, voice assistants
  - **Security**: cameras, locks, alarm systems, network devices

### 2. Integration Generation
The agent must be able to:
- Generate platform-specific collectors (sensor, binary_sensor, etc.)
- Create data transformation logic to map HA entities to Snowflake schema
- Generate test cases for the integration
- Create documentation for the new integration

### 3. Data Product Mapping
The agent must understand the mapping between HA entities and Datacents data products:

## Data Product Detection Rules

### Utilities Data Product

#### Electric/Power Sensors
```python
ELECTRIC_SENSORS = {
    "device_class": ["power", "energy", "current", "voltage", "power_factor"],
    "entity_patterns": [
        r"^sensor\..*_power$",
        r"^sensor\..*_energy$",
        r"^sensor\..*_current$",
        r"^sensor\..*_voltage$",
        r"^sensor\..*_consumption$",
    ],
    "unit_patterns": ["W", "kW", "kWh", "MWh", "A", "V"],
    "manufacturers": ["shelly", "sonoff", "tp-link", "emporia", "sense"],
}
```

#### Zigbee Power Sensors
```python
ZIGBEE_POWER_SENSORS = {
    "integration": "zha",  # Zigbee Home Automation
    "device_class": ["power", "energy"],
    "manufacturers": [
        "LUMI",  # Aqara
        "Philips",  # Hue
        "IKEA",  # TRADFRI
        "Sengled",
        "Third Reality",
    ],
    "models": [
        "lumi.plug.maeu01",  # Aqara Smart Plug
        "lumi.switch.b1nacn02",  # Aqara Single Switch
        "TRADFRI control outlet",  # IKEA plug
    ],
}
```

#### Water Sensors
```python
WATER_SENSORS = {
    "device_class": ["water"],
    "entity_patterns": [
        r"^sensor\..*_water$",
        r"^sensor\..*_flow$",
        r"^sensor\..*_volume$",
    ],
    "unit_patterns": ["L", "gal", "m³", "L/min", "gal/min"],
    "manufacturers": ["flume", "phyn", "moen"],
}
```

### Content Consumption Data Product

#### Media Players
```python
MEDIA_PLAYERS = {
    "domain": "media_player",
    "platforms": [
        "plex",
        "spotify",
        "apple_tv",
        "roku",
        "cast",  # Google Cast/Chromecast
        "dlna_dmr",
    ],
    "attributes_to_track": [
        "media_content_type",  # movie, music, tvshow
        "media_duration",
        "media_position",
        "app_name",
        "volume_level",
    ],
}
```

#### Voice Assistants
```python
VOICE_ASSISTANTS = {
    "platforms": ["alexa_media", "google_assistant", "apple_homekit"],
    "entity_patterns": [
        r"^sensor\..*_alexa$",
        r"^sensor\..*_echo$",
        r"^sensor\..*_google_home$",
    ],
    "events_to_track": [
        "alexa_media.media_player_state_changed",
        "google_assistant_command",
    ],
}
```

### Cyber Security Data Product

#### Network Security Devices
```python
SECURITY_DEVICES = {
    "platforms": [
        "unifi",  # UniFi Network
        "synology_dsm",  # Synology Router
        "pfsense",
        "opnsense",
        "pi_hole",
        "adguard",
    ],
    "entity_patterns": [
        r"^sensor\..*_firewall$",
        r"^sensor\..*_intrusion$",
        r"^binary_sensor\..*_threat$",
    ],
}
```

#### IoT Security
```python
IOT_SECURITY = {
    "device_class": ["security"],
    "entity_types": [
        "camera",
        "lock",
        "alarm_control_panel",
    ],
    "attributes_to_track": [
        "failed_login_attempts",
        "unauthorized_access",
        "firmware_version",
    ],
}
```

## Agent Workflow

### Phase 1: Discovery

```python
class DatacentsIntegrationGeneratorAgent:
    """Agent that generates Datacents data collection integrations."""

    async def discover_devices(self, hass):
        """
        Discover all devices in Home Assistant and classify them.

        Returns:
            dict: Classified devices by data product
            {
                "utilities": {
                    "electric": [...],
                    "water": [...]
                },
                "content": {
                    "media_players": [...],
                    "voice_assistants": [...]
                },
                "security": {
                    "network": [...],
                    "iot": [...]
                }
            }
        """
        classified = {
            "utilities": {"electric": [], "water": []},
            "content": {"media_players": [], "voice_assistants": []},
            "security": {"network": [], "iot": []},
        }

        # Scan all entities
        for entity_id in hass.states.async_entity_ids():
            state = hass.states.get(entity_id)

            # Classify entity
            category = await self._classify_entity(entity_id, state)

            if category:
                data_product, subcategory = category
                classified[data_product][subcategory].append({
                    "entity_id": entity_id,
                    "state": state,
                    "attributes": state.attributes,
                })

        return classified

    async def _classify_entity(self, entity_id: str, state) -> tuple[str, str] | None:
        """
        Classify an entity into a data product category.

        Returns:
            tuple: (data_product, subcategory) or None
        """
        # Check device class
        device_class = state.attributes.get("device_class")

        # Electric/Power sensors
        if device_class in ["power", "energy", "current", "voltage"]:
            return ("utilities", "electric")

        # Water sensors
        if device_class == "water":
            return ("utilities", "water")

        # Media players
        if entity_id.startswith("media_player."):
            return ("content", "media_players")

        # Voice assistants
        if any(pattern in entity_id for pattern in ["alexa", "echo", "google_home"]):
            return ("content", "voice_assistants")

        # Security devices
        if entity_id.startswith(("camera.", "lock.", "alarm_control_panel.")):
            return ("security", "iot")

        # Network security
        if any(platform in entity_id for platform in ["unifi", "synology", "pfsense"]):
            return ("security", "network")

        return None
```

### Phase 2: Collector Generation

```python
    async def generate_collector(
        self,
        data_product: str,
        subcategory: str,
        devices: list[dict],
    ) -> str:
        """
        Generate a collector module for a specific category of devices.

        Args:
            data_product: "utilities", "content", or "security"
            subcategory: Specific subcategory (e.g., "electric", "water")
            devices: List of device dictionaries

        Returns:
            str: Generated Python code for the collector
        """
        template = self._get_collector_template(data_product, subcategory)

        # Fill in template with device-specific logic
        collector_code = template.format(
            devices=devices,
            entity_ids=[d["entity_id"] for d in devices],
            data_mappings=self._generate_data_mappings(data_product, subcategory),
        )

        return collector_code

    def _generate_data_mappings(
        self,
        data_product: str,
        subcategory: str,
    ) -> dict:
        """
        Generate data mappings from HA entities to Snowflake schema.

        Returns:
            dict: Mapping configuration
        """
        if data_product == "utilities" and subcategory == "electric":
            return {
                "table": "ELECTRIC_USAGE_EVENTS",
                "mappings": {
                    "power_w": lambda state: float(state.state) if state.attributes.get("unit_of_measurement") == "W" else None,
                    "energy_kwh": lambda state: float(state.state) if state.attributes.get("unit_of_measurement") == "kWh" else None,
                    "voltage_v": lambda state: state.attributes.get("voltage"),
                    "current_a": lambda state: state.attributes.get("current"),
                    "device_type": lambda state: state.attributes.get("device_type"),
                    "manufacturer": lambda state: state.attributes.get("manufacturer"),
                },
            }

        # Add other mappings...
        return {}
```

### Phase 3: Integration Assembly

```python
    async def generate_full_integration(
        self,
        integration_name: str,
        classified_devices: dict,
    ) -> dict[str, str]:
        """
        Generate a complete Home Assistant integration.

        Args:
            integration_name: Name of the integration (e.g., "datacents_zigbee_power")
            classified_devices: Output from discover_devices()

        Returns:
            dict: Mapping of file paths to file contents
        """
        files = {}

        # Generate manifest.json
        files["manifest.json"] = self._generate_manifest(integration_name)

        # Generate __init__.py
        files["__init__.py"] = self._generate_init(classified_devices)

        # Generate const.py
        files["const.py"] = self._generate_const(classified_devices)

        # Generate collectors for each category
        for data_product, categories in classified_devices.items():
            for subcategory, devices in categories.items():
                if devices:
                    collector_file = f"{data_product}_{subcategory}_collector.py"
                    files[collector_file] = await self.generate_collector(
                        data_product, subcategory, devices
                    )

        # Generate config_flow.py
        files["config_flow.py"] = self._generate_config_flow()

        # Generate README.md
        files["README.md"] = self._generate_readme(integration_name, classified_devices)

        return files
```

## Zigbee Device Detection

### ZHA Integration Monitoring

```python
class ZigbeeDeviceMonitor:
    """Monitor Zigbee devices for utilities data."""

    def __init__(self, hass):
        """Initialize the Zigbee monitor."""
        self.hass = hass
        self._discovered_devices = {}

    async def discover_zigbee_power_devices(self):
        """
        Discover Zigbee devices with power monitoring capabilities.

        Returns:
            list: Zigbee devices with power/energy sensors
        """
        devices = []

        # Get ZHA integration
        zha_config_entry = self._get_zha_config_entry()
        if not zha_config_entry:
            return devices

        # Get device registry
        device_registry = self.hass.helpers.device_registry.async_get(self.hass)

        # Scan all devices in ZHA
        for device in device_registry.devices.values():
            if ("zha", zha_config_entry.entry_id) not in device.identifiers:
                continue

            # Check if device has power/energy entities
            power_entities = await self._get_power_entities_for_device(device)

            if power_entities:
                devices.append({
                    "device": device,
                    "entities": power_entities,
                    "manufacturer": device.manufacturer,
                    "model": device.model,
                })

        return devices

    async def _get_power_entities_for_device(self, device):
        """Get power/energy entities for a device."""
        entity_registry = self.hass.helpers.entity_registry.async_get(self.hass)

        power_entities = []

        for entity_entry in entity_registry.entities.values():
            if entity_entry.device_id != device.id:
                continue

            # Check if it's a power/energy sensor
            if entity_entry.domain == "sensor":
                state = self.hass.states.get(entity_entry.entity_id)
                if state and state.attributes.get("device_class") in ["power", "energy"]:
                    power_entities.append({
                        "entity_id": entity_entry.entity_id,
                        "device_class": state.attributes.get("device_class"),
                        "unit": state.attributes.get("unit_of_measurement"),
                    })

        return power_entities

    def _get_zha_config_entry(self):
        """Get the ZHA config entry."""
        for entry in self.hass.config_entries.async_entries():
            if entry.domain == "zha":
                return entry
        return None
```

### Zigbee Data Collection

```python
class ZigbeeUtilitiesCollector:
    """Collect utilities data from Zigbee devices."""

    def __init__(self, hass, snowflake_client, contributor_id):
        """Initialize the collector."""
        self.hass = hass
        self.snowflake_client = snowflake_client
        self.contributor_id = contributor_id
        self.monitor = ZigbeeDeviceMonitor(hass)

    async def collect_data(self):
        """Collect data from all Zigbee power devices."""
        devices = await self.monitor.discover_zigbee_power_devices()

        events = []

        for device_info in devices:
            for entity in device_info["entities"]:
                state = self.hass.states.get(entity["entity_id"])

                if state and state.state not in ["unknown", "unavailable"]:
                    try:
                        value = float(state.state)

                        event = {
                            "event_id": str(uuid.uuid4()),
                            "contributor_id": self.contributor_id,
                            "timestamp": datetime.utcnow().isoformat(),
                            "reading_type": "instantaneous",
                            "device_type": f"zigbee_{device_info['manufacturer']}",
                            "manufacturer": device_info["manufacturer"],
                            "model": device_info["model"],
                            "entity_id": entity["entity_id"],
                        }

                        # Add power or energy field
                        if entity["device_class"] == "power":
                            event["power_w"] = value
                        elif entity["device_class"] == "energy":
                            event["energy_kwh"] = value

                        events.append(event)

                    except ValueError:
                        continue

        # Upload to Snowflake
        if events:
            await self.snowflake_client.upload_utilities_events(events)

        return len(events)
```

## Agent Execution Flow

```
┌─────────────────────────────────────────────────────────────┐
│  1. Agent Initialization                                    │
│     - Connect to Home Assistant                             │
│     - Load data product specifications                      │
└──────────────────┬──────────────────────────────────────────┘
                   │
                   ▼
┌─────────────────────────────────────────────────────────────┐
│  2. Device Discovery                                        │
│     - Scan all entities                                     │
│     - Classify by data product                              │
│     - Detect Zigbee devices via ZHA                         │
│     - Identify media players, security devices              │
└──────────────────┬──────────────────────────────────────────┘
                   │
                   ▼
┌─────────────────────────────────────────────────────────────┐
│  3. Integration Generation                                  │
│     For each data product:                                  │
│       - Generate collector modules                          │
│       - Create data transformation logic                    │
│       - Generate config flow                                │
│       - Create manifest and documentation                   │
└──────────────────┬──────────────────────────────────────────┘
                   │
                   ▼
┌─────────────────────────────────────────────────────────────┐
│  4. Code Generation                                         │
│     - Write files to custom_components directory            │
│     - Generate tests                                        │
│     - Create configuration examples                         │
└──────────────────┬──────────────────────────────────────────┘
                   │
                   ▼
┌─────────────────────────────────────────────────────────────┐
│  5. Validation & Testing                                    │
│     - Run syntax checks                                     │
│     - Validate against HA integration requirements          │
│     - Test data collection                                  │
│     - Test Snowflake upload                                 │
└──────────────────┬──────────────────────────────────────────┘
                   │
                   ▼
┌─────────────────────────────────────────────────────────────┐
│  6. Deployment                                              │
│     - Install integration in HA                             │
│     - Configure via UI                                      │
│     - Start data collection                                 │
└─────────────────────────────────────────────────────────────┘
```

## Usage Example

```python
# Initialize agent
agent = DatacentsIntegrationGeneratorAgent(hass)

# Discover devices
classified_devices = await agent.discover_devices(hass)

# Generate integration
integration_files = await agent.generate_full_integration(
    integration_name="datacents_auto_generated",
    classified_devices=classified_devices,
)

# Write files
output_dir = "/config/custom_components/datacents_auto_generated"
for filepath, content in integration_files.items():
    full_path = os.path.join(output_dir, filepath)
    os.makedirs(os.path.dirname(full_path), exist_ok=True)
    with open(full_path, "w") as f:
        f.write(content)

# Reload Home Assistant to load new integration
await hass.services.async_call("homeassistant", "reload_config_entry")
```

## Agent Configuration

```yaml
# agent_config.yaml
datacents_integration_generator:
  # Data products to monitor
  data_products:
    utilities:
      enabled: true
      scan_interval: 300  # 5 minutes
      categories:
        - electric
        - water
        - gas

    content:
      enabled: true
      scan_interval: 60  # 1 minute
      categories:
        - media_players
        - voice_assistants

    security:
      enabled: true
      scan_interval: 60  # 1 minute
      categories:
        - network
        - iot

  # Device filters
  filters:
    include_manufacturers:
      - shelly
      - sonoff
      - aqara
      - tp-link
    exclude_entity_patterns:
      - "sensor.*_battery"
      - "sensor.*_signal"

  # Integration templates
  templates:
    base_path: "/config/custom_components/templates"

  # Snowflake configuration
  snowflake:
    auto_create_tables: false
    batch_size: 100
    flush_interval: 300
```

## References

- [Home Assistant Integration Development](https://developers.home-assistant.io/)
- [ZHA Integration](https://www.home-assistant.io/integrations/zha/)
- [Datacents Data Product Specifications](../datacents/docs/specs/)
