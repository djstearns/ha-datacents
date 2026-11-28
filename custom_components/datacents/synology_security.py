"""Synology router security monitoring for Datacents."""
from __future__ import annotations

import asyncio
import hashlib
import logging
from datetime import datetime
from typing import Any
import uuid

import aiohttp

from .const import (
    SYNOLOGY_API_PATH,
    EVENT_TYPE_PORT_SCAN,
    EVENT_TYPE_BRUTE_FORCE,
    EVENT_TYPE_MALWARE_CONNECTION,
    EVENT_TYPE_SUSPICIOUS_TRAFFIC,
    SEVERITY_LOW,
    SEVERITY_MEDIUM,
    SEVERITY_HIGH,
    SEVERITY_CRITICAL,
)

_LOGGER = logging.getLogger(__name__)


class SynologySecurityMonitor:
    """Monitor security events from Synology router."""

    def __init__(
        self,
        host: str,
        port: int,
        username: str,
        password: str,
        use_ssl: bool = True,
    ) -> None:
        """Initialize the Synology security monitor."""
        self.host = host
        self.port = port
        self.username = username
        self.password = password
        self.use_ssl = use_ssl
        self.base_url = f"{'https' if use_ssl else 'http'}://{host}:{port}"
        self.session: aiohttp.ClientSession | None = None
        self._sid: str | None = None
        self._last_log_id: int = 0

    async def _get_session(self) -> aiohttp.ClientSession:
        """Get or create aiohttp session."""
        if self.session is None:
            self.session = aiohttp.ClientSession()
        return self.session

    async def _login(self) -> None:
        """Login to Synology router."""
        session = await self._get_session()

        params = {
            "api": "SYNO.API.Auth",
            "version": "3",
            "method": "login",
            "account": self.username,
            "passwd": self.password,
            "session": "HomeAssistant",
            "format": "sid",
        }

        try:
            async with session.get(
                f"{self.base_url}{SYNOLOGY_API_PATH}",
                params=params,
                ssl=False,  # TODO: Proper SSL verification
            ) as response:
                data = await response.json()

                if data.get("success"):
                    self._sid = data["data"]["sid"]
                    _LOGGER.info("Successfully logged in to Synology router")
                else:
                    error_code = data.get("error", {}).get("code")
                    raise SynologyAPIError(
                        f"Login failed with error code: {error_code}"
                    )

        except aiohttp.ClientError as err:
            _LOGGER.error("Connection error during login: %s", err)
            raise

    async def test_connection(self) -> bool:
        """Test connection to Synology router."""
        await self._login()
        return self._sid is not None

    async def get_security_events(self) -> list[dict[str, Any]]:
        """Fetch security events from Synology router."""
        if not self._sid:
            await self._login()

        events = []

        # Fetch firewall logs
        firewall_logs = await self._get_firewall_logs()
        events.extend(firewall_logs)

        # Fetch security advisor events
        security_events = await self._get_security_advisor_events()
        events.extend(security_events)

        # Fetch connection logs
        connection_logs = await self._get_connection_logs()
        events.extend(connection_logs)

        return events

    async def _get_firewall_logs(self) -> list[dict[str, Any]]:
        """Get firewall logs from Synology router."""
        session = await self._get_session()

        params = {
            "api": "SYNO.Core.Security.Firewall",
            "version": "1",
            "method": "get_logs",
            "_sid": self._sid,
            "offset": 0,
            "limit": 100,
        }

        try:
            async with session.get(
                f"{self.base_url}{SYNOLOGY_API_PATH}",
                params=params,
                ssl=False,
            ) as response:
                data = await response.json()

                if not data.get("success"):
                    _LOGGER.warning("Failed to fetch firewall logs")
                    return []

                logs = data.get("data", {}).get("logs", [])
                return [self._parse_firewall_log(log) for log in logs]

        except aiohttp.ClientError as err:
            _LOGGER.error("Error fetching firewall logs: %s", err)
            return []

    def _parse_firewall_log(self, log: dict[str, Any]) -> dict[str, Any]:
        """Parse a Synology firewall log entry."""
        # Determine event type based on log data
        event_type = EVENT_TYPE_SUSPICIOUS_TRAFFIC
        severity = SEVERITY_LOW

        action = log.get("action", "").lower()
        if action == "block":
            severity = SEVERITY_MEDIUM

        # Check for port scan patterns
        if self._is_port_scan(log):
            event_type = EVENT_TYPE_PORT_SCAN
            severity = SEVERITY_MEDIUM

        # Check for brute force patterns
        if self._is_brute_force(log):
            event_type = EVENT_TYPE_BRUTE_FORCE
            severity = SEVERITY_HIGH

        return {
            "event_id": str(uuid.uuid4()),
            "timestamp": datetime.fromtimestamp(log.get("time", 0)).isoformat(),
            "event_type": event_type,
            "severity": severity,
            "source_ip": log.get("src_ip"),
            "source_port": log.get("src_port"),
            "source_country": self._get_country_from_ip(log.get("src_ip")),
            "source_is_internal": self._is_internal_ip(log.get("src_ip")),
            "dest_ip": log.get("dst_ip"),
            "dest_port": log.get("dst_port"),
            "dest_protocol": log.get("protocol", "").upper(),
            "action_taken": "blocked" if action == "block" else "allowed",
            "detector": "synology_firewall",
            "detection_method": "signature",
            "confidence_score": 0.8,
            "raw_log": log,
        }

    async def _get_security_advisor_events(self) -> list[dict[str, Any]]:
        """Get Security Advisor events."""
        session = await self._get_session()

        params = {
            "api": "SYNO.Core.SecurityScan.Status",
            "version": "1",
            "method": "get",
            "_sid": self._sid,
        }

        try:
            async with session.get(
                f"{self.base_url}{SYNOLOGY_API_PATH}",
                params=params,
                ssl=False,
            ) as response:
                data = await response.json()

                if not data.get("success"):
                    return []

                # Parse security advisor results
                results = data.get("data", {}).get("items", [])
                events = []

                for item in results:
                    if item.get("status") in ["risk", "warning"]:
                        events.append({
                            "event_id": str(uuid.uuid4()),
                            "timestamp": datetime.utcnow().isoformat(),
                            "event_type": "security_vulnerability",
                            "severity": SEVERITY_HIGH if item["status"] == "risk" else SEVERITY_MEDIUM,
                            "vulnerability_type": item.get("type"),
                            "description": item.get("description"),
                            "detector": "synology_security_advisor",
                            "detection_method": "signature",
                        })

                return events

        except aiohttp.ClientError as err:
            _LOGGER.error("Error fetching security advisor events: %s", err)
            return []

    async def _get_connection_logs(self) -> list[dict[str, Any]]:
        """Get network connection logs."""
        session = await self._get_session()

        params = {
            "api": "SYNO.Core.Network.Router.ConnectionList",
            "version": "1",
            "method": "get",
            "_sid": self._sid,
        }

        try:
            async with session.get(
                f"{self.base_url}{SYNOLOGY_API_PATH}",
                params=params,
                ssl=False,
            ) as response:
                data = await response.json()

                if not data.get("success"):
                    return []

                connections = data.get("data", {}).get("connections", [])
                events = []

                # Analyze connections for suspicious patterns
                for conn in connections:
                    if self._is_suspicious_connection(conn):
                        events.append(self._parse_connection(conn))

                return events

        except aiohttp.ClientError as err:
            _LOGGER.error("Error fetching connection logs: %s", err)
            return []

    def _parse_connection(self, conn: dict[str, Any]) -> dict[str, Any]:
        """Parse a network connection."""
        return {
            "event_id": str(uuid.uuid4()),
            "timestamp": datetime.utcnow().isoformat(),
            "event_type": EVENT_TYPE_SUSPICIOUS_TRAFFIC,
            "severity": SEVERITY_LOW,
            "source_ip": conn.get("local_ip"),
            "source_is_internal": True,
            "dest_ip": conn.get("remote_ip"),
            "dest_port": conn.get("remote_port"),
            "dest_protocol": conn.get("protocol", "").upper(),
            "detector": "synology_connection_monitor",
            "detection_method": "behavioral",
        }

    @staticmethod
    def _is_port_scan(log: dict[str, Any]) -> bool:
        """Detect port scan patterns."""
        # Simple heuristic: multiple connection attempts to different ports
        # In a real implementation, you'd track patterns over time
        return False

    @staticmethod
    def _is_brute_force(log: dict[str, Any]) -> bool:
        """Detect brute force attack patterns."""
        # Look for repeated failed authentication attempts
        # This would require tracking state across requests
        return False

    @staticmethod
    def _is_suspicious_connection(conn: dict[str, Any]) -> bool:
        """Determine if a connection is suspicious."""
        # Check for connections to known malicious IPs, unusual ports, etc.
        suspicious_ports = [1337, 31337, 4444, 5555]
        dest_port = conn.get("remote_port")

        return dest_port in suspicious_ports

    @staticmethod
    def _is_internal_ip(ip: str | None) -> bool:
        """Check if IP is internal/private."""
        if not ip:
            return False

        parts = ip.split(".")
        if len(parts) != 4:
            return False

        # Check for private IP ranges
        first_octet = int(parts[0])
        second_octet = int(parts[1])

        # 10.0.0.0/8
        if first_octet == 10:
            return True

        # 172.16.0.0/12
        if first_octet == 172 and 16 <= second_octet <= 31:
            return True

        # 192.168.0.0/16
        if first_octet == 192 and second_octet == 168:
            return True

        return False

    @staticmethod
    def _get_country_from_ip(ip: str | None) -> str | None:
        """Get country code from IP address."""
        # TODO: Implement IP geolocation
        # Could use maxminddb or similar
        if not ip or SynologySecurityMonitor._is_internal_ip(ip):
            return None

        return "XX"  # Unknown

    async def close(self) -> None:
        """Close the connection to Synology router."""
        if self.session:
            # Logout
            if self._sid:
                try:
                    params = {
                        "api": "SYNO.API.Auth",
                        "version": "3",
                        "method": "logout",
                        "session": "HomeAssistant",
                        "_sid": self._sid,
                    }
                    await self.session.get(
                        f"{self.base_url}{SYNOLOGY_API_PATH}",
                        params=params,
                        ssl=False,
                    )
                except Exception as err:
                    _LOGGER.error("Error during logout: %s", err)

            await self.session.close()
            self.session = None
            self._sid = None


class SynologyAPIError(Exception):
    """Exception for Synology API errors."""
