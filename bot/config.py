from dataclasses import dataclass
import os

from dotenv import load_dotenv


@dataclass(frozen=True)
class Config:
    discord_token: str
    supabase_url: str
    supabase_key: str
    command_guild_id: int


def load_config() -> Config:
    load_dotenv()

    command_guild_id_value = os.getenv("COMMAND_GUILD_ID")
    values = {
        "discord_token": os.getenv("DISCORD_TOKEN"),
        "supabase_url": os.getenv("SUPABASE_URL"),
        "supabase_key": os.getenv("SUPABASE_SERVICE_KEY"),
    }
    missing = [name for name, value in values.items() if not value]
    if not command_guild_id_value:
        missing.append("COMMAND_GUILD_ID")
    if missing:
        raise RuntimeError(f"Missing required environment variables: {', '.join(missing)}")

    try:
        command_guild_id = int(command_guild_id_value)
    except ValueError as error:
        raise RuntimeError("COMMAND_GUILD_ID must be a valid integer.") from error
    if command_guild_id <= 0:
        raise RuntimeError("COMMAND_GUILD_ID must be a positive integer.")

    return Config(**values, command_guild_id=command_guild_id)
