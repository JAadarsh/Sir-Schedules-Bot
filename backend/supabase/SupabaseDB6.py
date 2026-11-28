"""
Access object for per-guild command permissions in Supabase.
"""

import asyncio
import datetime

from supabase import AsyncClient, acreate_client


class Database6:
    """Store command-access role IDs in DB6_Guild_Details."""

    TABLE_NAME = "DB6_Guild_Details"

    def __init__(self, url: str, key: str):
        self.url = url
        self.key = key
        self.client: AsyncClient | None = None
        self._update_lock = asyncio.Lock()

    async def connect(self):
        """Establish the asynchronous Supabase client."""
        self.client = await acreate_client(self.url, self.key)

    def _get_client(self) -> AsyncClient:
        if self.client is None:
            raise RuntimeError("DB6 Supabase client is not connected")
        return self.client

    @staticmethod
    def _validate_id(value: int, field_name: str):
        if (
            isinstance(value, bool)
            or not isinstance(value, int)
            or not 0 < value <= 2**63 - 1
        ):
            raise ValueError(f"{field_name} must be a positive PostgreSQL int8")

    async def get_allowed_role_ids(self, guild_id: int) -> list[int]:
        """Return the allowed role IDs for a guild, or an empty list if unset."""
        self._validate_id(guild_id, "guild_id")
        response = (
            await self._get_client().table(self.TABLE_NAME)
            .select("allowed_role_ids")
            .eq("guild_id", guild_id)
            .execute()
        )
        if not response.data:
            return []

        role_ids = response.data[0].get("allowed_role_ids")
        if not isinstance(role_ids, list):
            raise TypeError("allowed_role_ids must be a PostgreSQL bigint array")
        for role_id in role_ids:
            self._validate_id(role_id, "role_id")
        return role_ids

    async def add_allowed_role(self, guild_id: int, role_id: int) -> bool:
        """Add a role to the guild allowlist; return False if it was already present."""
        self._validate_id(guild_id, "guild_id")
        self._validate_id(role_id, "role_id")

        async with self._update_lock:
            role_ids = await self.get_allowed_role_ids(guild_id)
            if role_id in role_ids:
                return False
            role_ids.append(role_id)
            await self._save_allowed_role_ids(guild_id, role_ids)
        return True

    async def remove_allowed_role(self, guild_id: int, role_id: int) -> bool:
        """Remove a role from the guild allowlist; return False if it was absent."""
        self._validate_id(guild_id, "guild_id")
        self._validate_id(role_id, "role_id")

        async with self._update_lock:
            role_ids = await self.get_allowed_role_ids(guild_id)
            if role_id not in role_ids:
                return False
            role_ids.remove(role_id)
            await self._save_allowed_role_ids(guild_id, role_ids)
        return True

    async def _save_allowed_role_ids(self, guild_id: int, role_ids: list[int]):
        await self._get_client().table(self.TABLE_NAME).upsert({
            "guild_id": guild_id,
            "allowed_role_ids": sorted(role_ids),
            "updated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        }).execute()
