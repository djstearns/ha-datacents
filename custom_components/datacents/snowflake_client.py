"""Snowflake Snowpipe Streaming client for Datacents."""
from __future__ import annotations

import asyncio
import json
import logging
from datetime import datetime
from typing import Any
import uuid

from cryptography.hazmat.backends import default_backend
from cryptography.hazmat.primitives import serialization
import snowflake.connector
from snowflake.connector import SnowflakeConnection
from snowflake.connector.errors import DatabaseError, ProgrammingError

_LOGGER = logging.getLogger(__name__)


class SnowflakeStreamingClient:
    """Client for Snowflake Snowpipe Streaming."""

    def __init__(
        self,
        account: str,
        user: str,
        private_key: str,
        database: str,
        schema: str,
        pipe: str,
    ) -> None:
        """Initialize the Snowflake client."""
        self.account = account
        self.user = user
        self.private_key_data = private_key
        self.database = database
        self.schema = schema
        self.pipe = pipe
        self.connection: SnowflakeConnection | None = None
        self._batch: list[dict[str, Any]] = []
        self._batch_lock = asyncio.Lock()

    async def connect(self) -> None:
        """Establish connection to Snowflake."""
        try:
            # Parse private key
            private_key = serialization.load_pem_private_key(
                self.private_key_data.encode(),
                password=None,
                backend=default_backend(),
            )

            pkb = private_key.private_bytes(
                encoding=serialization.Encoding.DER,
                format=serialization.PrivateFormat.PKCS8,
                encryption_algorithm=serialization.NoEncryption(),
            )

            # Connect to Snowflake
            self.connection = snowflake.connector.connect(
                account=self.account,
                user=self.user,
                private_key=pkb,
                database=self.database,
                schema=self.schema,
                warehouse="DATACENTS_WH",  # TODO: Make configurable
            )

            _LOGGER.info("Successfully connected to Snowflake")

        except Exception as err:
            _LOGGER.error("Failed to connect to Snowflake: %s", err)
            raise

    async def test_connection(self) -> bool:
        """Test the Snowflake connection."""
        await self.connect()

        try:
            cursor = self.connection.cursor()
            cursor.execute("SELECT CURRENT_VERSION()")
            version = cursor.fetchone()
            _LOGGER.info("Snowflake version: %s", version[0])
            cursor.close()
            return True

        except Exception as err:
            _LOGGER.error("Connection test failed: %s", err)
            raise

    async def upload_events(self, events: list[dict[str, Any]]) -> None:
        """
        Upload events to Snowflake using Snowpipe Streaming.

        Note: Snowpipe Streaming requires the Snowflake Ingest SDK.
        For now, we'll use INSERT statements, but in production,
        you should use the Snowpipe Streaming API for better performance.
        """
        if not events:
            return

        async with self._batch_lock:
            self._batch.extend(events)

            # Upload if batch is large enough
            if len(self._batch) >= 100:
                await self._flush_batch()

    async def _flush_batch(self) -> None:
        """Flush the current batch to Snowflake."""
        if not self._batch:
            return

        if not self.connection:
            await self.connect()

        try:
            # Prepare events for insertion
            events_to_upload = self._batch[:]
            self._batch.clear()

            # Determine target table based on event type
            # For now, assume cybersecurity events
            await self._insert_security_events(events_to_upload)

            _LOGGER.info("Successfully uploaded %d events", len(events_to_upload))

        except Exception as err:
            _LOGGER.error("Failed to upload events: %s", err)
            # Put events back in batch for retry
            self._batch.extend(events_to_upload)
            raise

    async def _insert_security_events(self, events: list[dict[str, Any]]) -> None:
        """Insert cybersecurity events into Snowflake."""
        # Prepare INSERT statement
        insert_query = """
        INSERT INTO NETWORK_SECURITY_EVENTS (
            EVENT_ID,
            CONTRIBUTOR_ID,
            EVENT_TIMESTAMP,
            EVENT_TYPE,
            SEVERITY,
            SOURCE_IP_PREFIX,
            SOURCE_COUNTRY,
            SOURCE_IS_INTERNAL,
            SOURCE_DEVICE_TYPE,
            DEST_PORT,
            DEST_PROTOCOL,
            ATTACK_TYPE,
            DETECTION_METHOD,
            DETECTOR,
            CONFIDENCE_SCORE,
            ACTION_TAKEN,
            COUNTRY,
            TIMEZONE,
            NETWORK_TYPE
        ) VALUES (
            %(event_id)s,
            %(contributor_id)s,
            %(event_timestamp)s,
            %(event_type)s,
            %(severity)s,
            %(source_ip_prefix)s,
            %(source_country)s,
            %(source_is_internal)s,
            %(source_device_type)s,
            %(dest_port)s,
            %(dest_protocol)s,
            %(attack_type)s,
            %(detection_method)s,
            %(detector)s,
            %(confidence_score)s,
            %(action_taken)s,
            %(country)s,
            %(timezone)s,
            %(network_type)s
        )
        """

        cursor = self.connection.cursor()

        try:
            for event in events:
                # Normalize event data
                normalized_event = self._normalize_security_event(event)

                # Execute insert
                cursor.execute(insert_query, normalized_event)

            self.connection.commit()

        except (DatabaseError, ProgrammingError) as err:
            self.connection.rollback()
            _LOGGER.error("Database error during insert: %s", err)
            raise

        finally:
            cursor.close()

    def _normalize_security_event(self, event: dict[str, Any]) -> dict[str, Any]:
        """Normalize a security event for insertion."""
        return {
            "event_id": event.get("event_id", str(uuid.uuid4())),
            "contributor_id": event["contributor_id"],
            "event_timestamp": event.get("timestamp", datetime.utcnow().isoformat()),
            "event_type": event.get("event_type", "suspicious_traffic"),
            "severity": event.get("severity", "medium"),
            "source_ip_prefix": self._anonymize_ip(event.get("source_ip")),
            "source_country": event.get("source_country"),
            "source_is_internal": event.get("source_is_internal", False),
            "source_device_type": event.get("source_device_type"),
            "dest_port": event.get("dest_port"),
            "dest_protocol": event.get("dest_protocol"),
            "attack_type": event.get("attack_type"),
            "detection_method": event.get("detection_method", "behavioral"),
            "detector": event.get("detector", "home_assistant"),
            "confidence_score": event.get("confidence_score", 0.5),
            "action_taken": event.get("action_taken", "logged"),
            "country": event.get("country", "US"),
            "timezone": event.get("timezone", "UTC"),
            "network_type": event.get("network_type", "residential"),
        }

    @staticmethod
    def _anonymize_ip(ip_address: str | None) -> str | None:
        """Anonymize IP address to first 2 octets."""
        if not ip_address:
            return None

        parts = ip_address.split(".")
        if len(parts) == 4:
            return f"{parts[0]}.{parts[1]}.x.x"

        return None

    async def close(self) -> None:
        """Close the Snowflake connection."""
        # Flush any remaining events
        if self._batch:
            await self._flush_batch()

        if self.connection:
            self.connection.close()
            self.connection = None
            _LOGGER.info("Closed Snowflake connection")


class SnowpipeStreamingClient:
    """
    Advanced Snowpipe Streaming client using the Snowflake Ingest SDK.

    This is a more efficient implementation that uses Snowpipe Streaming
    for real-time, low-latency data ingestion.

    Note: Requires snowflake-ingest-sdk package.
    """

    def __init__(
        self,
        account: str,
        user: str,
        private_key: str,
        database: str,
        schema: str,
        table: str,
    ) -> None:
        """Initialize the Snowpipe Streaming client."""
        self.account = account
        self.user = user
        self.private_key_data = private_key
        self.database = database
        self.schema = schema
        self.table = table
        self.channel = None

    async def connect(self) -> None:
        """Establish streaming channel to Snowflake."""
        # TODO: Implement Snowpipe Streaming using snowflake-ingest-sdk
        # This requires the Snowflake Ingest SDK which provides better
        # performance than INSERT statements.
        #
        # from snowflake.ingest import SimpleIngestManager, StagedFile
        #
        # self.ingest_manager = SimpleIngestManager(
        #     account=self.account,
        #     user=self.user,
        #     private_key=self.private_key_data,
        # )
        pass

    async def insert_rows(self, rows: list[dict[str, Any]]) -> None:
        """Insert rows using Snowpipe Streaming."""
        # TODO: Implement streaming insert
        # channel.insert_rows(rows)
        pass

    async def close(self) -> None:
        """Close the streaming channel."""
        if self.channel:
            # Flush and close channel
            pass
