from discord.ext import commands

from utils.account_store import AccountStore

# What people type -> the prefix on that game's own commands, e.g. !r6rank
GAMES = {
    "val": "val", "valorant": "val",
    "r6": "r6", "siege": "r6", "rainbow": "r6",
}
GAME_NAMES = {"val": "Valorant", "r6": "Rainbow Six Siege"}
DEFAULT_GAME = "val"


class Games(commands.Cog):
    """Commands shared between games. Each one runs the version for the user's main game."""

    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.main_games = AccountStore("data/main_games.json")

    async def main_game(self, user_id: int) -> str:
        saved = await self.main_games.get_account(user_id)
        return saved["game"] if saved else DEFAULT_GAME

    async def run_for_game(self, ctx: commands.Context, name: str):
        # Only Riot IDs contain a #, so those are always Valorant
        arguments = ctx.view.buffer[ctx.view.index:]
        game = "val" if "#" in arguments else await self.main_game(ctx.author.id)
        # The shared commands take no arguments themselves, so the game's own command
        # still gets to read them, and runs its usual checks
        await self.bot.get_command(f"{game}{name}").invoke(ctx)

    @commands.command(name="setgame")
    async def setgame(self, ctx: commands.Context, game: str = ""):
        """!setgame <val | r6>  e.g. !setgame r6"""
        if not game:
            current = GAME_NAMES[await self.main_game(ctx.author.id)]
            await ctx.send(f"Your main game is {current}. Change it with `!setgame val` or `!setgame r6`.")
            return

        choice = GAMES.get(game.lower())
        if not choice:
            await ctx.send("Games are `val` and `r6`.")
            return
        await self.main_games.set_account(ctx.author.id, game=choice)
        await ctx.send(
            f"✅ Your main game is now {GAME_NAMES[choice]}. "
            "`!rank`, `!recentgames`, `!setaccount`, `!myaccount` and `!clearaccount` will use it."
        )

    @commands.command(name="rank")
    async def rank(self, ctx: commands.Context):
        """!rank [player]  — shows rank in your main game"""
        await self.run_for_game(ctx, "rank")

    @commands.command(name="recentgames")
    async def recentgames(self, ctx: commands.Context):
        """!recentgames [player] [count]  — shows recent games in your main game"""
        await self.run_for_game(ctx, "recentgames")

    @commands.command(name="setaccount")
    async def setaccount(self, ctx: commands.Context):
        """!setaccount <player>  — saves your account for your main game"""
        await self.run_for_game(ctx, "setaccount")

    @commands.command(name="myaccount")
    async def myaccount(self, ctx: commands.Context):
        """!myaccount  — shows your saved account for your main game"""
        await self.run_for_game(ctx, "myaccount")

    @commands.command(name="clearaccount")
    async def clearaccount(self, ctx: commands.Context):
        """!clearaccount  — removes your saved account for your main game"""
        await self.run_for_game(ctx, "clearaccount")


async def setup(bot: commands.Bot):
    await bot.add_cog(Games(bot))
