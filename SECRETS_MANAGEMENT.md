# Secrets Management for Datacents Integration

## Overview
The Datacents integration requires several sensitive credentials to function properly. This document explains how to securely manage these credentials without hardcoding them in source code.

## Required Credentials

### 1. Snowflake Credentials
- **Account**: Your Snowflake account identifier (e.g., `xy12345.us-east-1`)
- **User**: Snowflake username with write permissions
- **Private Key**: RSA private key for key-pair authentication (recommended)
- **Database**: Target database (default: `DATACENTS`)
- **Schema**: Target schema (default: `CYBERSECURITY`)
- **Pipe**: Snowpipe name for streaming

### 2. Synology Router Credentials (Optional)
- **Host**: Router IP address or hostname
- **Port**: API port (default: 5001)
- **Username**: Admin username
- **Password**: Admin password

### 3. Datacents Platform Credentials
- **Contributor ID**: Your unique contributor identifier (hashed)

## Secure Storage Methods

### Method 1: Home Assistant Secrets (Recommended)

All credentials are stored in Home Assistant's encrypted config entry system. Users configure credentials through the UI during setup.

**Setup Flow:**
1. Install the Datacents integration
2. Go to Settings > Devices & Services > Add Integration
3. Search for "Datacents"
4. Follow the configuration wizard:
   - Step 1: Enter Contributor ID
   - Step 2: Enter Snowflake credentials
   - Step 3: (Optional) Enter Synology router credentials

**Security Features:**
- Credentials encrypted at rest using Home Assistant's storage encryption
- Never logged or exposed in plain text
- Stored in `.storage/` directory with restricted permissions
- Private keys never transmitted in logs

### Method 2: Environment Variables (Development/Testing)

For development and testing, you can use environment variables:

```bash
# Snowflake credentials
export DATACENTS_SNOWFLAKE_ACCOUNT="xy12345.us-east-1"
export DATACENTS_SNOWFLAKE_USER="datacents_contributor"
export DATACENTS_SNOWFLAKE_PRIVATE_KEY="$(cat /path/to/private_key.pem)"
export DATACENTS_SNOWFLAKE_DATABASE="DATACENTS"
export DATACENTS_SNOWFLAKE_SCHEMA="CYBERSECURITY"
export DATACENTS_SNOWFLAKE_PIPE="SECURITY_EVENTS_PIPE"

# Datacents platform
export DATACENTS_CONTRIBUTOR_ID="abc123def456..."

# Synology router (optional)
export DATACENTS_SYNOLOGY_HOST="192.168.1.1"
export DATACENTS_SYNOLOGY_PORT="5001"
export DATACENTS_SYNOLOGY_USER="admin"
export DATACENTS_SYNOLOGY_PASSWORD="your_password"
```

### Method 3: Docker Secrets (Docker Deployment)

If running Home Assistant in Docker, use Docker secrets:

```yaml
# docker-compose.yml
version: '3.8'

services:
  homeassistant:
    image: homeassistant/home-assistant:latest
    secrets:
      - snowflake_private_key
      - synology_password
    environment:
      - DATACENTS_SNOWFLAKE_PRIVATE_KEY_FILE=/run/secrets/snowflake_private_key
      - DATACENTS_SYNOLOGY_PASSWORD_FILE=/run/secrets/synology_password

secrets:
  snowflake_private_key:
    file: ./secrets/snowflake_private_key.pem
  synology_password:
    file: ./secrets/synology_password.txt
```

## Generating Snowflake Private Key

Snowflake key-pair authentication is the recommended method for secure authentication.

### Step 1: Generate RSA Key Pair

```bash
# Generate private key
openssl genrsa 2048 | openssl pkcs8 -topk8 -inform PEM -out rsa_key.p8 -nocrypt

# Generate public key
openssl rsa -in rsa_key.p8 -pubout -out rsa_key.pub
```

### Step 2: Assign Public Key to Snowflake User

```sql
-- In Snowflake, assign the public key to your user
ALTER USER datacents_contributor SET RSA_PUBLIC_KEY='MIIBIjANBgkqhki...';
```

### Step 3: Store Private Key Securely

**Option A: Paste into Home Assistant UI**
- Copy the contents of `rsa_key.p8`
- Paste into the Snowflake Private Key field during setup

**Option B: Store in secrets directory**
```bash
# Create secrets directory with restricted permissions
mkdir -p ~/.homeassistant/secrets
chmod 700 ~/.homeassistant/secrets

# Move private key
mv rsa_key.p8 ~/.homeassistant/secrets/snowflake_private_key.pem
chmod 600 ~/.homeassistant/secrets/snowflake_private_key.pem
```

## Security Best Practices

### 1. Never Commit Secrets to Git

Add to `.gitignore`:
```
# Secrets
secrets/
*.pem
*.p8
*.key
.env
secrets.yaml
```

### 2. Rotate Credentials Regularly

- Rotate Snowflake keys every 90 days
- Rotate Synology password every 180 days
- Use Home Assistant's reconfigure flow to update credentials

### 3. Use Least Privilege Access

**Snowflake User Permissions:**
```sql
-- Create dedicated role for Datacents
CREATE ROLE DATACENTS_CONTRIBUTOR;

-- Grant only INSERT permission on specific tables
GRANT INSERT ON TABLE DATACENTS.CYBERSECURITY.NETWORK_SECURITY_EVENTS
  TO ROLE DATACENTS_CONTRIBUTOR;

GRANT INSERT ON TABLE DATACENTS.UTILITIES.ELECTRIC_USAGE_EVENTS
  TO ROLE DATACENTS_CONTRIBUTOR;

-- Assign role to user
GRANT ROLE DATACENTS_CONTRIBUTOR TO USER datacents_contributor;
```

**Synology User Permissions:**
- Create dedicated user account (not admin)
- Grant read-only access to security logs
- Enable 2FA if available

### 4. Monitor for Unauthorized Access

- Enable Snowflake query history monitoring
- Set up alerts for unusual API access patterns
- Review Home Assistant logs for authentication failures

### 5. Secure Network Communication

- Always use HTTPS/TLS for Synology API calls
- Verify SSL certificates (don't disable verification in production)
- Use VPN or secure network for remote access

## Credential Storage Architecture

```
┌─────────────────────────────────────────────────────────────┐
│  Home Assistant                                             │
│  ┌───────────────────────────────────────────────────────┐ │
│  │  Config Entry (Encrypted Storage)                     │ │
│  │  - Snowflake Account                                  │ │
│  │  - Snowflake User                                     │ │
│  │  - Snowflake Private Key (encrypted)                 │ │
│  │  - Contributor ID (hashed)                            │ │
│  │  - Synology Credentials (encrypted)                  │ │
│  └───────────────────────────────────────────────────────┘ │
│                          │                                   │
│                          ▼                                   │
│  ┌───────────────────────────────────────────────────────┐ │
│  │  Datacents Integration Runtime                        │ │
│  │  - Credentials loaded into memory                     │ │
│  │  - Never logged or persisted to disk                  │ │
│  │  - Cleared on integration unload                      │ │
│  └───────────────────────────────────────────────────────┘ │
│                          │                                   │
└──────────────────────────┼───────────────────────────────────┘
                           │
                           ▼
         ┌─────────────────────────────────┐
         │  Secure Transmission (TLS 1.3)  │
         └─────────────────────────────────┘
                           │
         ┌─────────────────┴──────────────────┐
         │                                     │
         ▼                                     ▼
  ┌──────────────┐                   ┌────────────────┐
  │  Snowflake   │                   │  Synology      │
  │  (TLS/mTLS)  │                   │  Router (HTTPS)│
  └──────────────┘                   └────────────────┘
```

## Troubleshooting

### "Invalid Private Key" Error

**Cause**: Private key format is incorrect or corrupted.

**Solution**:
1. Verify key format is PKCS#8:
   ```bash
   openssl pkcs8 -in rsa_key.p8 -nocrypt -topk8
   ```
2. Ensure no extra whitespace or newlines
3. Regenerate key pair if necessary

### "Authentication Failed" Error

**Cause**: Public key not assigned to Snowflake user.

**Solution**:
```sql
-- Verify public key is assigned
DESC USER datacents_contributor;

-- Re-assign if needed
ALTER USER datacents_contributor SET RSA_PUBLIC_KEY='...';
```

### "Cannot Connect to Synology" Error

**Causes**:
- Incorrect IP address or port
- Firewall blocking connection
- SSL certificate validation failure

**Solutions**:
1. Verify router is accessible: `ping 192.168.1.1`
2. Test API endpoint: `curl -k https://192.168.1.1:5001/webapi/query.cgi?api=SYNO.API.Info`
3. Check firewall rules on router

## Security Audit Checklist

- [ ] No credentials hardcoded in source code
- [ ] `.gitignore` includes secrets directories
- [ ] Private keys have restricted permissions (600)
- [ ] Snowflake user has least privilege access
- [ ] SSL certificate verification enabled
- [ ] Credentials rotation schedule established
- [ ] Monitoring and alerting configured
- [ ] Backup of encrypted config entry exists

## References

- [Snowflake Key-Pair Authentication](https://docs.snowflake.com/en/user-guide/key-pair-auth)
- [Home Assistant Secrets](https://www.home-assistant.io/docs/configuration/secrets/)
- [Synology DSM API Documentation](https://global.download.synology.com/download/Document/Software/DeveloperGuide/)
