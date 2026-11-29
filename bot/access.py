import logging

import discord


logger = logging.getLogger(__name__)


async def check_server_command_access(bot, interaction: discord.Interaction) -> bool:
    """Authorize a guild administrator or allowlisted role for server commands."""
    if interaction.guild_id is None:
        await _send_access_response(
            interaction,
            "Bot commands can only be used in a server.",
        )
        return False

    user = interaction.user
    guild = interaction.guild
    permissions = getattr(user, "guild_permissions", None)
    if (
        (guild is not None and guild.owner_id == user.id)
        or bool(getattr(permissions, "administrator", False))
    ):
        return True

    database = getattr(bot, "db6", None)
    if database is None or database.client is None:
        logger.error("DB6 is unavailable while checking access for guild %s", interaction.guild_id)
        await _send_access_response(
            interaction,
            "Command access could not be verified because the access database is unavailable.",
        )
        return False

    try:
        allowed_role_ids = await database.get_allowed_role_ids(interaction.guild_id)
    except Exception:
        logger.exception("Could not check command access for guild %s", interaction.guild_id)
        await _send_access_response(
            interaction,
            "Command access could not be verified. Please try again later.",
        )
        return False

    member_role_ids = {
        role.id for role in getattr(user, "roles", ())
    }
    if member_role_ids.intersection(allowed_role_ids):
        return True

    await _send_access_response(
        interaction,
        "You need Discord Administrator permission or an authorized role to use this server command.",
    )
    return False


async def _send_access_response(
    interaction: discord.Interaction,
    message: str,
) -> None:
    if interaction.type is discord.InteractionType.autocomplete:
        await interaction.response.autocomplete([])
    else:
        await interaction.response.send_message(message, ephemeral=True)


def is_guild_administrator(interaction: discord.Interaction) -> bool:
    """Return whether the interaction user is this guild's owner or an administrator."""
    if interaction.guild_id is None:
        return False
    guild = interaction.guild
    user = interaction.user
    permissions = getattr(user, "guild_permissions", None)
    return (
        (guild is not None and guild.owner_id == user.id)
        or bool(getattr(permissions, "administrator", False))
    )
