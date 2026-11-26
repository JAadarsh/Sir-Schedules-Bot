"""
Access object for per-request API latency data in Supabase.
"""

import datetime

from supabase import AsyncClient, acreate_client


class Database5:
    """Store API latency measurements in DB5_API_Latency."""

    TABLE_NAME = "DB5_API_Latency"

    def __init__(self, url: str, key: str):
        self.url = url
        self.key = key
        self.client: AsyncClient = None

    async def connect(self):
        """Establish the asynchronous Supabase client."""
        self.client = await acreate_client(self.url, self.key)

    @staticmethod
    def _validate_int8(
        value: int,
        field_name: str,
        non_negative: bool = False,
    ):
        if (
            isinstance(value, bool)
            or not isinstance(value, int)
            or not -(2**63) <= value <= 2**63 - 1
            or (non_negative and value < 0)
        ):
            qualifier = "non-negative " if non_negative else ""
            raise ValueError(f"{field_name} must fit in a {qualifier}PostgreSQL int8")

    @staticmethod
    def _serialize_created_at(
        created_at: datetime.datetime | None,
    ) -> str:
        if created_at is None:
            created_at = datetime.datetime.now(datetime.timezone.utc)
        elif not isinstance(created_at, datetime.datetime):
            raise TypeError("created_at must be a datetime or None")
        elif created_at.tzinfo is None:
            created_at = created_at.replace(tzinfo=datetime.timezone.utc)
        else:
            created_at = created_at.astimezone(datetime.timezone.utc)
        return created_at.isoformat()

    async def record_call(
        self,
        guild_id: int,
        latency: int,
        token_use: int | None = None,
        created_at: datetime.datetime | None = None,
    ):
        """Insert one API-call measurement; latency is recorded in milliseconds."""
        self._validate_int8(guild_id, "guild_id")
        self._validate_int8(latency, "latency", non_negative=True)
        if token_use is not None:
            self._validate_int8(token_use, "token_use", non_negative=True)

        payload = {
            "guild_id": guild_id,
            "latency": latency,
            "created_at": self._serialize_created_at(created_at),
        }
        if token_use is not None:
            payload["token_use"] = token_use

        await self.client.table(self.TABLE_NAME).insert(payload).execute()
