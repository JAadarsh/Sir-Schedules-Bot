"""
Access object for poll voter data in Supabase.
"""

import asyncio
import datetime
from typing import TypedDict

from supabase import AsyncClient, acreate_client


class PollResponses(TypedDict):
    question: str
    yes_user_ids: list[int]
    no_user_ids: list[int]
    show_responses: bool


class Database7:
    """Store poll responses and per-guild response visibility settings."""

    TABLE_NAME = "DB7_Poll_data"
    SETTINGS_TABLE_NAME = "DB7_Guild_Settings"
    MAX_RETENTION = datetime.timedelta(days=14, hours=12)

    def __init__(self, url: str, key: str):
        self.url = url
        self.key = key
        self.client: AsyncClient | None = None
        self._settings_lock = asyncio.Lock()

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
        question: str,
        show_responses: bool,
    ) -> None:
        """Create a poll record, with end_at serving as its DB cleanup time."""
        if not isinstance(poll_id, str) or not poll_id.strip():
            raise ValueError("poll_id must be a non-empty string")
        if not isinstance(question, str) or not question.strip():
            raise ValueError("question must be a non-empty string")
        if not isinstance(show_responses, bool):
            raise TypeError("show_responses must be a bool")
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
            "question": question,
            "user_ids": [],
            "no_user_ids": [],
            "show_responses": show_responses,
            "created_at": created_at.isoformat(),
            "end_at": end_at.isoformat(),
        }).execute()

    async def get_poll_end_at(
        self,
        poll_id: str,
        guild_id: int,
    ) -> datetime.datetime:
        """Return the persisted UTC closing time for a poll in the given guild."""
        if not isinstance(poll_id, str) or not poll_id.strip():
            raise ValueError("poll_id must be a non-empty string")
        self._validate_id(guild_id, "guild_id")

        response = await (
            self._get_client().table(self.TABLE_NAME)
            .select("end_at")
            .eq("poll_id", poll_id)
            .eq("guild_id", guild_id)
            .execute()
        )
        if not response.data:
            raise ValueError("Poll data could not be found.")

        end_at = response.data[0].get("end_at")
        if not isinstance(end_at, str):
            raise TypeError("end_at must be a timestamp string")
        try:
            parsed_end_at = datetime.datetime.fromisoformat(
                end_at.replace("Z", "+00:00")
            )
        except ValueError as error:
            raise ValueError("Stored poll end_at is not a valid ISO 8601 timestamp") from error
        return self._normalize_timestamp(parsed_end_at, "end_at")

    async def set_votes(
        self,
        poll_id: str,
        yes_user_ids: list[int],
        no_user_ids: list[int],
    ) -> None:
        """Replace the stored Yes- and No-voter IDs for a poll."""
        if not isinstance(poll_id, str) or not poll_id.strip():
            raise ValueError("poll_id must be a non-empty string")
        for field_name, user_ids in (
            ("yes_user_ids", yes_user_ids),
            ("no_user_ids", no_user_ids),
        ):
            if not isinstance(user_ids, list):
                raise TypeError(f"{field_name} must be a list of PostgreSQL int8 values")
            for user_id in user_ids:
                self._validate_id(user_id, "user_id")

        await (
            self._get_client().table(self.TABLE_NAME)
            .update({
                "user_ids": sorted(set(yes_user_ids)),
                "no_user_ids": sorted(set(no_user_ids)),
            })
            .eq("poll_id", poll_id)
            .execute()
        )

    async def get_poll_responses(
        self,
        poll_id: str,
        guild_id: int,
    ) -> PollResponses | None:
        """Return response IDs and display settings for a poll in the given guild."""
        if not isinstance(poll_id, str) or not poll_id.strip():
            raise ValueError("poll_id must be a non-empty string")
        self._validate_id(guild_id, "guild_id")

        response = await (
            self._get_client().table(self.TABLE_NAME)
            .select("question,user_ids,no_user_ids,show_responses")
            .eq("poll_id", poll_id)
            .eq("guild_id", guild_id)
            .execute()
        )
        if not response.data:
            return None

        row = response.data[0]
        question = row.get("question")
        yes_user_ids = row.get("user_ids")
        no_user_ids = row.get("no_user_ids")
        show_responses = row.get("show_responses")
        if not isinstance(question, str):
            raise TypeError("question must be a string")
        if not isinstance(yes_user_ids, list) or not isinstance(no_user_ids, list):
            raise TypeError("stored voter IDs must be PostgreSQL bigint arrays")
        for user_id in yes_user_ids + no_user_ids:
            self._validate_id(user_id, "user_id")
        if not isinstance(show_responses, bool):
            raise TypeError("show_responses must be a bool")

        return {
            "question": question or "Poll responses",
            "yes_user_ids": yes_user_ids,
            "no_user_ids": no_user_ids,
            "show_responses": show_responses,
        }

    async def get_response_default(self, guild_id: int) -> bool:
        """Return the response-name default for a guild; it is off when unset."""
        self._validate_id(guild_id, "guild_id")
        response = await (
            self._get_client().table(self.SETTINGS_TABLE_NAME)
            .select("show_responses")
            .eq("guild_id", guild_id)
            .execute()
        )
        if not response.data:
            return False

        show_responses = response.data[0].get("show_responses")
        if not isinstance(show_responses, bool):
            raise TypeError("show_responses must be a bool")
        return show_responses

    async def toggle_response_default(self, guild_id: int) -> bool:
        """Toggle the guild's response-name default and return its new value."""
        self._validate_id(guild_id, "guild_id")
        async with self._settings_lock:
            show_responses = not await self.get_response_default(guild_id)
            await (
                self._get_client().table(self.SETTINGS_TABLE_NAME)
                .upsert({
                    "guild_id": guild_id,
                    "show_responses": show_responses,
                })
                .execute()
            )
        return show_responses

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

    async def delete_poll(self, poll_id: str) -> None:
        """Delete an active poll; the database archives the row before removal."""
        if not isinstance(poll_id, str) or not poll_id.strip():
            raise ValueError("poll_id must be a non-empty string")

        await (
            self._get_client().table(self.TABLE_NAME)
            .delete()
            .eq("poll_id", poll_id)
            .execute()
        )
