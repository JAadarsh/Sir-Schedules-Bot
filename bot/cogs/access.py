import logging

import discord
from discord import app_commands
from discord.ext import commands

from bot.access import is_guild_administrator


logger = logging.getLogger(__name__)


class AccessCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(
        name="grant_command_role",
        description="Allow a role to use this bot's commands",
    )
    @app_commands.describe(role="Role to allow to use bot commands")
    async def grant_command_role(
        self,
        interaction: discord.Interaction,
        role: discord.Role,
    ) -> None:
        if not is_guild_administrator(interaction):
            await interaction.response.send_message(
                "Only this server's owner or a member with Discord Administrator permission can manage command roles.",
                ephemeral=True,
            )
            return
        guild_id = interaction.guild_id
        guild = interaction.guild
        if guild_id is None or guild is None:
            await interaction.response.send_message(
                "This command can only be used in a server.",
                ephemeral=True,
            )
            return
        if role.guild.id != guild.id:
            await interaction.response.send_message(
                "Choose a role from this server.",
                ephemeral=True,
            )
            return
        if role.is_default():
            await interaction.response.send_message(
                "The @everyone role cannot be granted command access.",
                ephemeral=True,
            )
            return

        try:
            added = await self.bot.db6.add_allowed_role(guild_id, role.id)
        except Exception:
            logger.exception(
                "Could not grant command access to role %s in guild %s",
                role.id,
                interaction.guild_id,
            )
            await interaction.response.send_message(
                "The role could not be added. Check that DB6_Guild_Details is configured and try again.",
                ephemeral=True,
            )
            return

        if added:
            message = f"{role.mention} can now use this bot's commands."
        else:
            message = f"{role.mention} already has access to this bot's commands."
        await interaction.response.send_message(message, ephemeral=True)

    @app_commands.command(
        name="revoke_command_role",
        description="Remove a role's access to this bot's commands",
    )
    @app_commands.describe(role="Role to remove from command access")
    async def revoke_command_role(
        self,
        interaction: discord.Interaction,
        role: discord.Role,
    ) -> None:
        if not is_guild_administrator(interaction):
            await interaction.response.send_message(
                "Only this server's owner or a member with Discord Administrator permission can manage command roles.",
                ephemeral=True,
            )
            return
        guild_id = interaction.guild_id
        guild = interaction.guild
        if guild_id is None or guild is None:
            await interaction.response.send_message(
                "This command can only be used in a server.",
                ephemeral=True,
            )
            return
        if role.guild.id != guild.id:
            await interaction.response.send_message(
                "Choose a role from this server.",
                ephemeral=True,
            )
            return

        try:
            removed = await self.bot.db6.remove_allowed_role(guild_id, role.id)
        except Exception:
            logger.exception(
                "Could not revoke command access from role %s in guild %s",
                role.id,
                interaction.guild_id,
            )
            await interaction.response.send_message(
                "The role could not be removed. Check that DB6_Guild_Details is configured and try again.",
                ephemeral=True,
            )
            return

        if removed:
            message = f"{role.mention} can no longer use this bot's commands."
        else:
            message = f"{role.mention} did not have command access."
        await interaction.response.send_message(message, ephemeral=True)

    @app_commands.command(
        name="list_command_roles",
        description="List roles allowed to use this bot's commands",
    )
    async def list_command_roles(self, interaction: discord.Interaction) -> None:
        if not is_guild_administrator(interaction):
            await interaction.response.send_message(
                "Only this server's owner or a member with Discord Administrator permission can view command roles.",
                ephemeral=True,
            )
            return
        guild_id = interaction.guild_id
        guild = interaction.guild
        if guild_id is None or guild is None:
            await interaction.response.send_message(
                "This command can only be used in a server.",
                ephemeral=True,
            )
            return

        try:
            role_ids = await self.bot.db6.get_allowed_role_ids(guild_id)
        except Exception:
            logger.exception(
                "Could not list command access roles for guild %s",
                interaction.guild_id,
            )
            await interaction.response.send_message(
                "The role list could not be loaded. Check that DB6_Guild_Details is configured and try again.",
                ephemeral=True,
            )
            return

        if not role_ids:
            message = "No additional roles are allowed. Discord administrators can still use all commands."
        else:
            roles = []
            for role_id in role_ids:
                role = guild.get_role(role_id)
                roles.append(role.mention if role is not None else f"Deleted role (`{role_id}`)")
            message = "Roles allowed to use commands:\n" + "\n".join(roles)
        await interaction.response.send_message(message, ephemeral=True)
