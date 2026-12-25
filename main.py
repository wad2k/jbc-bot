import asyncio
import logging
import os

import discord
from discord.ext import commands
from dotenv import load_dotenv
from easterEggs import RESPONSES

load_dotenv()

log = logging.getLogger(__name__)

intents = discord.Intents.default()
intents.message_content = True

bot = commands.Bot(command_prefix="!", intents=intents)

INITIAL_EXTENSIONS = [
    "cogs.valorant",
    "cogs.football",
    "cogs.siege",
    "cogs.siege_sessions",
    "cogs.games",
]

@bot.event
async def on_ready():
    print(f"Logged in as {bot.user}")


@bot.event
async def on_message(message):
    if message.author == bot.user:
        return

    content = message.content.strip().lower()
    reply = RESPONSES.get(content)
    if reply:
        await message.channel.send(reply)

    await bot.process_commands(message)


@bot.event
async def on_command_error(ctx, error):
    if isinstance(error, commands.CommandNotFound):
        return

    # Bad or missing arguments: the command's docstring doubles as its usage text
    if isinstance(error, commands.UserInputError):
        await ctx.send(f"Usage: {ctx.command.help}")
        return

    # Raised on purpose by a check, with a message meant for the user
    if isinstance(error, commands.CheckFailure):
        await ctx.send(str(error))
        return

    # Anything else is a bug or an API problem: keep the traceback, tell the user
    log.error("Error in !%s", ctx.command, exc_info=error)
    await ctx.send("Something went wrong running that command. Try again in a bit.")


async def main():
    async with bot:
        for extension in INITIAL_EXTENSIONS:
            await bot.load_extension(extension)
        await bot.start(os.getenv("DISCORD_TOKEN"))


if __name__ == "__main__":
    asyncio.run(main())