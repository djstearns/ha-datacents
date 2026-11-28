# Datacents Home Assistant Integration

> Secure, privacy-first data collection from Home Assistant to earn cryptocurrency for your home data

## Overview

The Datacents Home Assistant integration automatically collects anonymized data from your smart home devices and uploads it to Snowflake via Snowpipe Streaming. Contributors earn cryptocurrency (USDC) based on data usage by researchers and companies.

## Features

### 🔌 Automatic Device Discovery
- Detects electric/water sensors (including Zigbee devices)
- Discovers media players and voice assistants
- Identifies security devices (cameras, locks, routers)

### 🔒 Security First
- **No hardcoded credentials** - All secrets managed securely
- **Private key authentication** - Snowflake key-pair auth
- **Encrypted storage** - Home Assistant config entry encryption
- **Anonymized data** - IP addresses, locations anonymized

### 📊 Data Products Supported
- **Utilities**: Electric power, water usage (Zigbee compatible)
- **Content**: Media consumption, voice assistant interactions
- **Cyber Security**: Synology router security events, firewall logs

### 🚀 Easy Setup
- Configuration through Home Assistant UI
- Support for Synology routers
- Automatic Zigbee device detection (ZHA)
- Real-time data streaming to Snowflake

### 🤖 AI-Powered Integration Generator
- Agent can auto-generate collectors for new device types
- Automatically discovers and classifies devices
- Generates integration code following HA best practices

## Quick Start

### Prerequisites
- Home Assistant OS/Supervised/Container/Core
- Snowflake account with Datacents access
- (Optional) Synology router for security data collection
- (Optional) Zigbee devices for utilities monitoring

### Installation

<!-- ha-marketplace:exclude-start -->
#### Method 1: Home Assistant Marketplace (Recommended)

Install Datacents through the Home Assistant Marketplace.

1. Open your Home Assistant instance.
2. Go to **Settings > Devices & Services**.
3. Click **Add Integration**.
4. Search for **Datacents**.
5. Select **Datacents** and follow the setup wizard.

#### Method 2: Manual Installation
```bash
# Clone this repository
cd /config
git clone https://github.com/djstearns/ha-datacents.git

# Copy integration to custom_components
cp -r ha-datacents/custom_components/datacents custom_components/

# Restart Home Assistant
```
<!-- ha-marketplace:exclude-end -->

[![Open your Home Assistant instance and start setting up Datacents.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=datacents)

### Configuration

1. **Go to Settings > Devices & Services**
2. **Click "+ Add Integration"**
3. **Search for "Datacents"**
4. **Follow the setup wizard:**

#### Step 1: Contributor ID
```
Enter your Datacents contributor ID (from datacents.io dashboard)
```

#### Step 2: Snowflake Configuration
```
Snowflake Account: xy12345.us-east-1
Snowflake User: datacents_contributor
Private Key: <paste your RSA private key>
Database: DATACENTS
Schema: CYBERSECURITY
Pipe: SECURITY_EVENTS_PIPE
```

#### Step 3: Synology Router (Optional)
```
Host: 192.168.1.1
Port: 5001
Username: admin
Password: ********
Use SSL: Yes
```

5. **Click Submit** - Integration will start collecting data!

## Supported Devices

### Utilities (Electric & Water)

#### Zigbee Power Monitors (via ZHA)
- ✅ Aqara Smart Plugs (lumi.plug.*)
- ✅ Aqara Switches (lumi.switch.*)
- ✅ IKEA TRADFRI outlets
- ✅ Sengled Smart Plugs
- ✅ Philips Hue Smart Plugs
- ✅ Third Reality Smart Plugs

#### Wi-Fi Power Monitors
- ✅ Shelly Plug/EM/3EM
- ✅ Sonoff Pow
- ✅ TP-Link Kasa smart plugs
- ✅ Emporia Vue
- ✅ Sense Energy Monitor

#### Water Monitors
- ✅ Flume Water Monitor
- ✅ Phyn Plus Smart Water Assistant
- ✅ Moen Flo

### Content Consumption

#### Media Players
- ✅ Plex Media Server
- ✅ Spotify
- ✅ Apple TV
- ✅ Roku
- ✅ Google Cast/Chromecast
- ✅ DLNA/UPnP

#### Voice Assistants
- ✅ Amazon Alexa/Echo (via alexa_media)
- ✅ Google Home (via Google Assistant SDK)
- ✅ Apple HomeKit (via HomeKit Controller)

### Cyber Security

#### Network Security
- ✅ Synology Router (DSM 6/7)
- ✅ UniFi Network
- ✅ pfSense
- ✅ OPNsense
- ✅ Pi-hole
- ✅ AdGuard Home

#### IoT Security
- ✅ Security cameras (any platform)
- ✅ Smart locks
- ✅ Alarm systems

## Data Collection Examples

### Electric Usage (Zigbee)
```json
{
  "event_id": "uuid",
  "contributor_id": "hashed_id",
  "timestamp": "2024-11-28T12:00:00Z",
  "reading_type": "instantaneous",
  "power_w": 150.5,
  "device_type": "zigbee_aqara",
  "manufacturer": "LUMI",
  "country": "US",
  "timezone": "America/New_York"
}
```

### Security Event (Synology)
```json
{
  "event_id": "uuid",
  "contributor_id": "hashed_id",
  "timestamp": "2024-11-28T12:00:00Z",
  "event_type": "port_scan",
  "severity": "medium",
  "source_ip_prefix": "192.168.x.x",
  "source_is_internal": false,
  "dest_port": 22,
  "dest_protocol": "TCP",
  "action_taken": "blocked",
  "detector": "synology_firewall"
}
```

## Security & Privacy

### What Data is Collected?
- ✅ Power/energy readings (anonymized device IDs)
- ✅ Water flow/volume
- ✅ Media playback patterns (no titles/artists)
- ✅ Security events (anonymized IPs)

### What Data is NOT Collected?
- ❌ Personally Identifiable Information (PII)
- ❌ Full IP addresses (only first 2 octets)
- ❌ Exact locations (only country/state)
- ❌ Content titles, artist names, show names
- ❌ Voice recordings or transcripts
- ❌ Camera footage or images

### Credential Storage
- All credentials stored in Home Assistant's encrypted config entry
- Private keys never logged or transmitted in plain text
- Synology passwords encrypted at rest
- See [SECRETS_MANAGEMENT.md](SECRETS_MANAGEMENT.md) for details

## Services

The integration provides several services for controlling data collection:

### datacents.upload_event
Manually upload a custom event.
```yaml
service: datacents.upload_event
data:
  event_type: "custom_event"
  event_data:
    custom_field: "value"
```

### datacents.sync_now
Trigger immediate data sync.
```yaml
service: datacents.sync_now
```

### datacents.pause
Pause data collection.
```yaml
service: datacents.pause
```

### datacents.resume
Resume data collection.
```yaml
service: datacents.resume
```

## Automation Examples

### Upload Security Events
```yaml
automation:
  - alias: "Upload Security Event on Camera Motion"
    trigger:
      - platform: state
        entity_id: binary_sensor.front_door_camera_motion
        to: "on"
    action:
      - service: datacents.upload_event
        data:
          event_type: "motion_detected"
          event_data:
            camera: "front_door"
            timestamp: "{{ now().isoformat() }}"
```

### Pause During Night
```yaml
automation:
  - alias: "Pause Datacents at Night"
    trigger:
      - platform: time
        at: "23:00:00"
    action:
      - service: datacents.pause

  - alias: "Resume Datacents in Morning"
    trigger:
      - platform: time
        at: "07:00:00"
    action:
      - service: datacents.resume
```

## AI Agent for Auto-Generation

This integration includes specifications for an AI agent that can automatically generate new data collectors. See [AGENT_SPEC.md](AGENT_SPEC.md) for details.

### Agent Capabilities
- 🔍 Discovers all devices in Home Assistant
- 🏷️ Classifies devices by data product category
- 🤖 Generates collector code automatically
- 📝 Creates complete integration with tests and docs
- ⚡ Supports Zigbee, Z-Wave, Wi-Fi, and cloud devices

## Project Structure

```
ha-datacents/
├── custom_components/
│   └── datacents/
│       ├── __init__.py              # Main integration entry
│       ├── manifest.json            # Integration metadata
│       ├── const.py                 # Constants
│       ├── config_flow.py           # Configuration UI
│       ├── sensor.py                # Sensor platform
│       ├── snowflake_client.py      # Snowpipe Streaming client
│       └── synology_security.py     # Synology router collector
├── AGENT_SPEC.md                    # AI agent specification
├── SECRETS_MANAGEMENT.md            # Security documentation
└── README.md                        # This file
```

## Troubleshooting

### "Cannot Connect to Snowflake"
- Verify account name is correct (e.g., `xy12345.us-east-1`)
- Check that private key is in PKCS#8 format
- Ensure public key is assigned to Snowflake user:
  ```sql
  ALTER USER datacents_contributor SET RSA_PUBLIC_KEY='...';
  ```

### "Cannot Connect to Synology Router"
- Verify router IP address and port
- Check that API access is enabled in DSM
- Ensure firewall allows connections from Home Assistant

### "No Zigbee Devices Found"
- Verify ZHA integration is installed and configured
- Check that devices are paired and showing in ZHA
- Ensure devices have power monitoring capabilities

### "Events Not Uploading"
- Check Snowflake permissions (INSERT on target tables)
- Verify Snowpipe is running: `SHOW PIPES;`
- Check integration logs: Settings > System > Logs

## Development

### Running Tests
```bash
pytest custom_components/datacents/
```

### Code Quality
```bash
# Type checking
mypy custom_components/datacents/

# Linting
pylint custom_components/datacents/

# Formatting
black custom_components/datacents/
```

## Contributing

Contributions welcome! Please:
1. Fork the repository
2. Create a feature branch
3. Write tests for new functionality
4. Submit a pull request

## Earnings

Contributors typically earn:
- **Utilities data**: $15-40/month
- **Content data**: $20-50/month
- **Security data**: $30-100/month

Payments made in USDC via Nevermined protocol. See [datacents.io](https://datacents.io) for current rates.

## License

MIT License - See [LICENSE](LICENSE)

## Support

- 📧 Email: support@datacents.io
- 💬 Discord: https://discord.gg/datacents
- 📖 Documentation: https://docs.datacents.io
- 🐛 Issues: https://github.com/djstearns/ha-datacents/issues

## Related Projects

- [datacents](https://github.com/datacents/datacents) - Main Datacents platform repository
- [datacents-web](https://github.com/datacents/datacents-web) - Contributor dashboard

---

**Made with ❤️ for the smart home community**
