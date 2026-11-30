"""
Access object for poll voter data in Supabase.
"""

import datetime

from supabase import AsyncClient, acreate_client


class Database7:
    """Store poll Yes-voter IDs in DB7_Poll_data."""

    TABLE_NAME = "DB7_Poll_data"
    MAX_RETENTION = datetime.timedelta(days=14, hours=12)

    def __init__(self, url: str, key: str):
        self.url = url
        self.key = key
        self.client: AsyncClient | None = None

    async def connect(self):
        """Establish the asynchronous Supabase client."""
        self.client = await acreate_client(self.url, self.key)

    def _get_client(self) -> AsyncClient:
        if self.client is None:
            raise RuntimeError("DB7 Supabase client is not connected")
        return self.client

    @staticmethod
    def _validate_id(value: int, field_name: str) -> None:
        if (
            isinstance(value, bool)
            or not isinstance(value, int)
            or not 0 < value <= 2**63 - 1
        ):
            raise ValueError(f"{field_name} must be a positive PostgreSQL int8")

    @staticmethod
    def _normalize_timestamp(
        value: datetime.datetime,
        field_name: str,
    ) -> datetime.datetime:
        if not isinstance(value, datetime.datetime):
            raise TypeError(f"{field_name} must be a datetime")
        if value.tzinfo is None or value.utcoffset() is None:
            return value.replace(tzinfo=datetime.timezone.utc)
        return value.astimezone(datetime.timezone.utc)

    async def create_poll(
        self,
        poll_id: str,
        guild_id: int,
        created_at: datetime.datetime,
        end_at: datetime.datetime,
    ) -> None:
        """Create a poll record, with end_at serving as its DB cleanup time."""
        if not isinstance(poll_id, str) or not poll_id.strip():
            raise ValueError("poll_id must be a non-empty string")
        self._validate_id(guild_id, "guild_id")

        created_at = self._normalize_timestamp(created_at, "created_at")
        end_at = self._normalize_timestamp(end_at, "end_at")
        retention = end_at - created_at
        if retention < datetime.timedelta(0):
            raise ValueError("end_at cannot be earlier than created_at")
        if retention > self.MAX_RETENTION:
            raise ValueError("Poll data must expire within 14 days and 12 hours of creation")

        await self._get_client().table(self.TABLE_NAME).insert({
            "poll_id": poll_id,
            "guild_id": guild_id,
            "user_ids": [],
            "created_at": created_at.isoformat(),
            "end_at": end_at.isoformat(),
        }).execute()

    async def set_yes_user_ids(self, poll_id: str, user_ids: list[int]) -> None:
        """Replace the stored Yes-voter IDs for a poll."""
        if not isinstance(poll_id, str) or not poll_id.strip():
            raise ValueError("poll_id must be a non-empty string")
        if not isinstance(user_ids, list):
            raise TypeError("user_ids must be a list of PostgreSQL int8 values")
        for user_id in user_ids:
            self._validate_id(user_id, "user_id")

        await (
            self._get_client().table(self.TABLE_NAME)
            .update({"user_ids": sorted(set(user_ids))})
            .eq("poll_id", poll_id)
            .execute()
        )

    async def delete_expired_polls(
        self,
        now: datetime.datetime | None = None,
    ) -> None:
        """Delete poll data whose DB cleanup time has passed."""
        now = self._normalize_timestamp(
            now or datetime.datetime.now(datetime.timezone.utc),
            "now",
        )
        await (
            self._get_client().table(self.TABLE_NAME)
            .delete()
            .lte("end_at", now.isoformat())
            .execute()
        )
