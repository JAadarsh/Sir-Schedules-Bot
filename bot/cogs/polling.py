import logging
from pathlib import Path
from uuid import uuid4

import discord
from discord import app_commands
from discord.ext import commands


logger = logging.getLogger(__name__)
POLL_VOTES_PATH = Path(__file__).resolve().parents[2] / "poll_yes_votes.txt"


class PollView(discord.ui.View):
    def __init__(self, poll_id: str, duration_minutes: int):
        super().__init__(timeout=duration_minutes * 60)
        self.poll_id = poll_id
        self.votes: dict[int, bool] = {}
        self.message: discord.Message | None = None

        self.yes_button = discord.ui.Button(
            label="Yes (0)",
            style=discord.ButtonStyle.success,
        )
        self.no_button = discord.ui.Button(
            label="No (0)",
            style=discord.ButtonStyle.danger,
        )
        self.yes_button.callback = self.vote_yes
        self.no_button.callback = self.vote_no
        self.add_item(self.yes_button)
        self.add_item(self.no_button)

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.bot:
            await interaction.response.send_message("Bots cannot vote in this poll.", ephemeral=True)
            return False
        return True

    async def vote_yes(self, interaction: discord.Interaction) -> None:
        await self._record_vote(interaction, True)

    async def vote_no(self, interaction: discord.Interaction) -> None:
        await self._record_vote(interaction, False)

    async def _record_vote(self, interaction: discord.Interaction, vote: bool) -> None:
        user_id = interaction.user.id
        previous_vote = self.votes.get(user_id)
        self.votes[user_id] = vote

        try:
            self._save_yes_votes()
        except OSError:
            if previous_vote is None:
                self.votes.pop(user_id)
            else:
                self.votes[user_id] = previous_vote
            logger.exception("Could not save yes votes for poll %s", self.poll_id)
            await interaction.response.send_message(
                "Your vote could not be saved. Please try again.",
                ephemeral=True,
            )
            return

        self.yes_button.label = f"Yes ({sum(self.votes.values())})"
        self.no_button.label = f"No ({len(self.votes) - sum(self.votes.values())})"
        await interaction.response.edit_message(view=self)

    def _save_yes_votes(self) -> None:
        existing_lines = []
        if POLL_VOTES_PATH.exists():
            existing_lines = [
                line
                for line in POLL_VOTES_PATH.read_text(encoding="utf-8").splitlines()
                if line.partition(":")[0] != self.poll_id
            ]

        yes_vote_lines = [
            f"{self.poll_id}: {user_id}"
            for user_id, vote in sorted(self.votes.items())
            if vote
        ]
        lines = [*existing_lines, *yes_vote_lines]
        POLL_VOTES_PATH.write_text(
            "\n".join(lines) + ("\n" if lines else ""),
            encoding="utf-8",
        )

    async def on_timeout(self) -> None:
        for item in self.children:
            if isinstance(item, discord.ui.Button):
                item.disabled = True

        if self.message is None:
            return

        try:
            await self.message.edit(view=self)
        except discord.NotFound:
            logger.info("Poll message %s was deleted before its timeout", self.poll_id)
        except discord.HTTPException:
            logger.exception("Could not close poll %s", self.poll_id)


class PollingCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="createpoll", description="Create a Yes/No poll")
    @app_commands.guild_only()
    @app_commands.describe(
        time="How long voting stays open, in minutes (1-10080)",
        ping_role="Role to notify about the poll",
        message="The question or prompt",
        channel="Text channel for the poll (defaults to this channel)",
    )
    async def create_poll(
        self,
        interaction: discord.Interaction,
        time: app_commands.Range[int, 1, 10080],
        ping_role: discord.Role,
        message: str,
        channel: discord.TextChannel | None = None,
    ) -> None:
        message = message.strip()
        if not message:
            await interaction.response.send_message(
                "Poll message cannot be empty.",
                ephemeral=True,
            )
            return

        guild = interaction.guild
        if guild is None:
            await interaction.response.send_message(
                "This command can only be used in a server.",
                ephemeral=True,
            ) # no idea how this can even happen
            return # test for EVERY edge case lol

        role = guild.get_role(ping_role.id)
        if role is None:
            await interaction.response.send_message(
                "That role does not exist in this server.",
                ephemeral=True,
            )
            return

        if channel is None:
            target_channel = interaction.channel
            if not isinstance(target_channel, (discord.TextChannel, discord.Thread)):
                await interaction.response.send_message(
                    "This command must be used in a text channel when no channel is selected.",
                    ephemeral=True,
                )
                return
        else:
            target_channel = guild.get_channel(channel.id)
            if not isinstance(target_channel, discord.TextChannel):
                await interaction.response.send_message(
                    "That text channel does not exist in this server.",
                    ephemeral=True,
                )
                return

        await interaction.response.defer(ephemeral=True)
        poll_view = PollView(uuid4().hex, time)
        duration_label = "minute" if time == 1 else "minutes"
        poll_content = (
            f"{role.mention} **{message}**\n"
            f"Voting closes in {time} {duration_label}. "
            "Select a button to vote; you can change your vote while the poll is open."
        )
        if len(poll_content) > 2000:
            await interaction.followup.send(
                "Poll message is too long. Please shorten it and try again.",
                ephemeral=True,
            )
            return

        try:
            poll_message = await target_channel.send(
                content=poll_content,
                view=poll_view,
                allowed_mentions=discord.AllowedMentions(
                    everyone=False,
                    users=False,
                    roles=[role],
                    replied_user=False,
                ),
            )
        except discord.Forbidden:
            logger.warning("Missing permission to create a poll in channel %s", target_channel.id)
            await interaction.followup.send(
                "I do not have permission to post in that channel.",
                ephemeral=True,
            )
            return
        except discord.HTTPException:
            logger.exception("Could not create a poll in channel %s", target_channel.id)
            await interaction.followup.send(
                "I could not create the poll. Please try again later.",
                ephemeral=True,
            )
            return

        poll_view.message = poll_message
        await interaction.followup.send(
            f"Poll created in {target_channel.mention}: {poll_message.jump_url}",
            ephemeral=True,
        )