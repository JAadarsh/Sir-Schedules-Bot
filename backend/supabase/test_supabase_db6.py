import unittest
from types import SimpleNamespace

from backend.supabase.SupabaseDB6 import Database6


class FakeTable:
    def __init__(self, client):
        self.client = client
        self.operation = None
        self.filters = {}
        self.payload = None
        self.selected_columns = None

    def select(self, columns):
        self.operation = "select"
        self.selected_columns = columns
        return self

    def eq(self, column, value):
        self.filters[column] = value
        return self

    def upsert(self, payload):
        self.operation = "upsert"
        self.payload = payload
        return self

    async def execute(self):
        if self.operation == "select":
            row = self.client.row
            if row is not None and row["guild_id"] == self.filters["guild_id"]:
                return SimpleNamespace(data=[row.copy()])
            return SimpleNamespace(data=[])

        self.client.row = {**(self.client.row or {}), **self.payload}
        return SimpleNamespace(data=[self.client.row])


class FakeClient:
    def __init__(self):
        self.row = None
        self.table_name = None

    def table(self, table_name):
        self.table_name = table_name
        return FakeTable(self)


class Database6Tests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.client = FakeClient()
        self.database = Database6("https://example.supabase.co", "key")
        self.database.client = self.client

    async def test_missing_guild_has_no_extra_allowed_roles(self):
        self.assertEqual(await self.database.get_allowed_role_ids(123), [])
        self.assertEqual(self.client.table_name, "DB6_Guild_Details")

    async def test_add_and_remove_role_updates_guild_allowlist(self):
        self.assertTrue(await self.database.add_allowed_role(123, 456))
        self.assertFalse(await self.database.add_allowed_role(123, 456))
        self.assertTrue(await self.database.add_allowed_role(123, 789))
        self.assertEqual(await self.database.get_allowed_role_ids(123), [456, 789])

        self.assertTrue(await self.database.remove_allowed_role(123, 456))
        self.assertFalse(await self.database.remove_allowed_role(123, 456))
        self.assertEqual(await self.database.get_allowed_role_ids(123), [789])
        self.assertEqual(self.client.row["guild_id"], 123)
        self.assertIn("updated_at", self.client.row)

    async def test_rejects_non_positive_or_non_integer_ids(self):
        with self.assertRaises(ValueError):
            await self.database.get_allowed_role_ids(0)
        with self.assertRaises(ValueError):
            await self.database.add_allowed_role(123, True)


if __name__ == "__main__":
    unittest.main()
