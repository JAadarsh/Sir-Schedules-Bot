import logging

import discord
from discord.ext import commands

from backend.supabase.SupabaseDB1 import Database
from backend.supabase.SupabaseDB2 import Database2
from backend.supabase.SupabaseDB3 import Database3
from backend.supabase.SupabaseDB4 import Database4
from backend.supabase.SupabaseDB5 import Database5
from backend.supabase.SupabaseDB6 import Database6
from backend.supabase.SupabaseDB7 import Database7
from bot.cogs.access import AccessCog
from bot.cogs.ai import AICog
# from bot.cogs.messages import DailyMessagesCog, GroupMessagesCog, OneTimeMessagesCog
from bot.cogs.polling import PollingCog
from bot.cogs.privacy import PrivacyCog
# from bot.cogs.status import StatusCog
from bot.config import Config
from bot.state import AppState
from bot.tasks.scheduler import Scheduler


class GreeterBot(commands.Bot):
    def __init__(self, config: Config):
        intents = discord.Intents.all()
        super().__init__(
            command_prefix=commands.when_mentioned,
            intents=intents,
        )
        self.config = config
        self.state = AppState()
        self.db = None
        self.db2 = None
        self.db3 = None
        self.db4 = None
        self.db5 = None
        self.db6 = None
        self.db7 = None
        self.scheduler = None

    async def setup_hook(self):
        self.db = Database(self.config.supabase_url, self.config.supabase_key)
        self.db2 = Database2(self.config.supabase_url, self.config.supabase_key)
        self.db3 = Database3(self.config.supabase_url, self.config.supabase_key)
        self.db4 = Database4(self.config.supabase_url, self.config.supabase_key)
        self.db5 = Database5(self.config.supabase_url, self.config.supabase_key)
        self.db6 = Database6(self.config.supabase_url, self.config.supabase_key)
        self.db7 = Database7(self.config.supabase_url, self.config.supabase_key)
        await self._connect_database(self.db, "db1", "Database connected.")
        await self._connect_database(self.db2, "db2", "Daily schedule database connected.")
        await self._connect_database(self.db3, "db3", "Group repeated-message database connected.")
        await self._connect_database(self.db4, "db4", "Universal user data database connected.")
        await self._connect_database(self.db5, "db5", "API latency database connected.")
        await self._connect_database(self.db6, "db6", "Guild access database connected.")
        await self._connect_database(self.db7, "db7", "Poll data database connected.")

        for cog in (
            AccessCog,
            # Temporarily disabled; uncomment these cogs to restore their commands.
            # StatusCog,
            # OneTimeMessagesCog,
            # DailyMessagesCog,
            # GroupMessagesCog,
            PollingCog,
            PrivacyCog,
            AICog,
        ):
            await self.add_cog(cog(self))

        try:
            await self._sync_application_commands()
        except Exception as error:
            print(f"Command sync error: {error}")

        self.scheduler = Scheduler(self)
        self.scheduler.start()

    async def _sync_application_commands(self) -> None:
        guild_id = self.config.command_guild_id
        guild = discord.Object(id=guild_id)
        self.tree.clear_commands(guild=guild)
        self.tree.copy_global_to(guild=guild)
        synced = await self.tree.sync(guild=guild)
        self.tree.clear_commands(guild=None)
        await self.tree.sync()
        print(f"Synced {len(synced)} slash commands to guild {guild_id} and cleared global commands.")

    async def _connect_database(self, database, health_key: str, success_message: str):
        try:
            await database.connect()
            self.state.database_health[health_key] = {
                "healthy": False,
                "error": "Connection client initialized; awaiting a successful query.",
            }
            print(success_message)
        except Exception as error:
            self.state.database_health[health_key] = {"healthy": False, "error": str(error)}
            print(f"Error connecting to {health_key}: {error}")

    async def on_ready(self):
        await self.change_presence(
            status=discord.Status.online,
            activity=discord.Game(name="We are open source! Check the github!"),
        )
        print(f"Logged in as {self.user.name} (ID: {self.user.id})")


def create_bot(config: Config) -> GreeterBot:
    logging.basicConfig(
        level=logging.INFO,
        handlers=[logging.FileHandler("discord.log", encoding="utf-8", mode="w")],
    )
    return GreeterBot(config)
