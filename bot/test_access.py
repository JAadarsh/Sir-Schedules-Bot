import discord
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock

from bot.access import check_function_access


def make_interaction(
    *,
    guild_id=123,
    owner_id=999,
    user_id=1,
    role_ids=(),
    administrator=False,
):
    response = SimpleNamespace(
        send_message=AsyncMock(),
        autocomplete=AsyncMock(),
    )
    user = SimpleNamespace(
        id=user_id,
        roles=[SimpleNamespace(id=role_id) for role_id in role_ids],
        guild_permissions=SimpleNamespace(administrator=administrator),
    )
    guild = SimpleNamespace(owner_id=owner_id)
    return SimpleNamespace(
        guild_id=guild_id,
        guild=guild,
        user=user,
        type=discord.InteractionType.application_command,
        response=response,
    )


class FunctionAccessTests(unittest.IsolatedAsyncioTestCase):
    async def test_discord_administrator_is_allowed_without_db6(self):
        interaction = make_interaction(administrator=True)

        allowed = await check_function_access(SimpleNamespace(db6=None), interaction)

        self.assertTrue(allowed)
        interaction.response.send_message.assert_not_awaited()

    async def test_member_with_allowlisted_role_is_allowed(self):
        get_allowed_role_ids = AsyncMock(return_value=[456])
        database = SimpleNamespace(client=object(), get_allowed_role_ids=get_allowed_role_ids)
        interaction = make_interaction(role_ids=[456, 789])

        allowed = await check_function_access(SimpleNamespace(db6=database), interaction)

        self.assertTrue(allowed)
        get_allowed_role_ids.assert_awaited_once_with(123)

    async def test_member_without_access_is_denied_ephemerally(self):
        database = SimpleNamespace(
            client=object(),
            get_allowed_role_ids=AsyncMock(return_value=[456]),
        )
        interaction = make_interaction(role_ids=[789])

        allowed = await check_function_access(SimpleNamespace(db6=database), interaction)

        self.assertFalse(allowed)
        interaction.response.send_message.assert_awaited_once()
        self.assertTrue(interaction.response.send_message.await_args.kwargs["ephemeral"])

    async def test_database_failure_fails_closed(self):
        database = SimpleNamespace(
            client=object(),
            get_allowed_role_ids=AsyncMock(side_effect=RuntimeError("DB unavailable")),
        )
        interaction = make_interaction()

        with self.assertLogs("bot.access", level="ERROR"):
            allowed = await check_function_access(SimpleNamespace(db6=database), interaction)

        self.assertFalse(allowed)
        interaction.response.send_message.assert_awaited_once()


if __name__ == "__main__":
    unittest.main()
