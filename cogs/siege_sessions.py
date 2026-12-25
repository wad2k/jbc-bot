import logging
import re
from datetime import datetime, timezone

import discord
from discord.ext import commands, tasks

from cogs.siege import PLATFORM_NAMES, PLATFORMS, board_title, season_boards, win_loss
from utils.account_store import AccountStore

log = logging.getLogger(__name__)

# The API has no match list, only running totals that it refreshes every few hours. So we
# compare the totals over time, and save each change as a session of one or more games.
CHECK_HOURS = 1
MAX_TRACKED = 10  # each one costs 24 requests a day, and the free plan allows 400
SESSIONS_KEPT = 10


def snapshot(data: dict) -> dict:
    """Returns {playlist id: this season's totals}, small enough to save."""
    totals = {}
    for board_id, season in season_boards(data).items():
        stats = season.get("season_statistics") or {}
        details = stats.get("details") or {}
        wins, losses = win_loss(season)
        rounds = [details.get("roundsWon"), details.get("roundsLost")]
        totals[board_id] = {
            "season": season.get("season_id"),
            "wins": wins,
            "losses": losses,
            "kills": stats.get("kills", 0),
            "deaths": stats.get("deaths", 0),
            "points": (season.get("profile") or {}).get("rank_points", 0),
            "rounds": rounds if details.get("complete") and None not in rounds else None,
        }
    return totals


def new_session(old: dict, new: dict):
    """Returns the games played between two totals for a playlist, or None if there are none."""
    if not old or old["season"] != new["season"]:
        old = {"wins": 0, "losses": 0, "kills": 0, "deaths": 0, "points": 0, "rounds": [0, 0]}
    session = {k: new[k] - old[k] for k in ("wins", "losses", "kills", "deaths")}
    if min(session.values()) < 0 or session["wins"] + session["losses"] == 0:
        return None

    # Points are 0 until placements are done, so there's no change to show before then
    both_ranked = old["points"] and new["points"]
    session["points"] = new["points"] - old["points"] if both_ranked else None
    session["rounds"] = None
    if old["rounds"] and new["rounds"]:
        session["rounds"] = [n - o for n, o in zip(new["rounds"], old["rounds"])]
    return session


def update_entry(entry: dict, data: dict) -> bool:
    """Adds any new games to a tracked player's entry. Returns whether the entry changed."""
    cache = (data.get("stats") or {}).get("_cache") or {}
    if cache.get("stale"):
        return False  # an old copy, but asking for it makes the API fetch a new one

    totals = snapshot(data)
    if entry["totals"] is None:
        entry["totals"] = totals  # the starting point, so earlier games aren't counted
        return True

    fetched = cache.get("fetchedAt")
    when = datetime.fromisoformat(fetched.replace("Z", "+00:00")) if fetched else datetime.now(timezone.utc)
    changed = False
    for board_id, new in totals.items():
        old = entry["totals"].get(board_id)
        session = new_session(old, new)
        if session:
            session.update(board=board_id, time=int(when.timestamp()))
            entry["sessions"] = [session, *entry["sessions"]][:SESSIONS_KEPT]
        # Also start again from the new totals if they went down, e.g. after a correction
        went_down = old and any(new[k] < old[k] for k in ("wins", "losses", "kills", "deaths"))
        if session or went_down:
            entry["totals"][board_id] = new
            changed = True
    return changed


def session_line(session: dict) -> str:
    wins, losses = session["wins"], session["losses"]
    emoji = "🟢" if wins > losses else "🔴" if losses > wins else "⬜"
    if wins + losses == 1:
        result = "Won" if wins else "Lost"
        if session["rounds"]:
            result += " {}-{}".format(*session["rounds"])
    else:
        result = f"{wins + losses} games, {wins}W {losses}L"

    kills, deaths = session["kills"], session["deaths"]
    line = (
        f"{emoji} **{board_title(session['board'])}** — {result} • "
        f"{kills / max(deaths, 1):.2f} K/D ({kills}/{deaths})"
    )
    if session["points"] is not None:
        line += f" • {session['points']:+} RP"
    return f"{line} • seen <t:{session['time']}:R>"


class SiegeSessions(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.siege = bot.get_cog("Siege")
        self.tracked = AccountStore("data/r6_tracked.json")

    async def cog_load(self):
        self.check_all.start()

    async def cog_unload(self):
        self.check_all.cancel()

    async def cog_check(self, ctx: commands.Context):
        return await self.siege.cog_check(ctx)

    @tasks.loop(hours=CHECK_HOURS)
    async def check_all(self):
        if not self.siege.client.api_key:
            return
        for user_id in await self.tracked.all_accounts():
            try:
                await self.check(int(user_id))
            except Exception:
                # One bad reply mustn't stop the loop for everyone
                log.exception("Couldn't check R6 games for user %s", user_id)

    async def check(self, user_id: int):
        entry = await self.tracked.get_account(user_id)
        if not entry:
            return
        status, data = await self.siege.client.get_profile(entry["name"], entry["platform"])
        if status != 200:
            log.warning("R6 API returned %s while checking for new games", status)
            return

        # They may have stopped or switched account while we waited for the API
        current = await self.tracked.get_account(user_id)
        if not current or current["since"] != entry["since"]:
            return
        if update_entry(current, data):
            await self.tracked.set_account(user_id, **current)

    @commands.command(name="r6track", aliases=["track"])
    async def r6track(self, ctx: commands.Context, action: str = "", platform: str = ""):
        """!r6track <on | off> [platform]  e.g. !r6track on xbox"""
        entry = await self.tracked.get_account(ctx.author.id)
        action = action.lower()
        if action == "off":
            if entry:
                await self.tracked.clear_account(ctx.author.id)
                await ctx.send("Stopped tracking your R6 games and deleted the ones saved so far.")
            else:
                await ctx.send("Your R6 games aren't being tracked.")
            return
        if action != "on":
            if entry:
                await ctx.send(
                    f"Tracking R6 games for `{entry['name']}` ({PLATFORM_NAMES[entry['platform']]}) "
                    f"since <t:{entry['since']}:f>. Use `!r6track off` to stop."
                )
            else:
                await ctx.send("Your R6 games aren't being tracked. Use `!r6track on` to start.")
            return

        if platform and platform.lower() not in PLATFORMS:
            await ctx.send("Platforms are `pc`, `psn` and `xbox`.")
            return
        player = await self.siege.resolve_player(ctx, platform)
        if player is None:
            return
        name, platform = player
        if entry and (entry["name"], entry["platform"]) == (name, platform):
            await ctx.send(f"Already tracking `{name}` ({PLATFORM_NAMES[platform]}).")
            return
        if not entry and len(await self.tracked.all_accounts()) >= MAX_TRACKED:
            await ctx.send(f"The bot can only track {MAX_TRACKED} people, and it's full.")
            return

        now = int(datetime.now(timezone.utc).timestamp())
        await self.tracked.set_account(
            ctx.author.id, name=name, platform=platform, since=now, totals=None, sessions=[]
        )
        await self.check(ctx.author.id)
        message = (
            f"✅ Tracking R6 games for `{name}` ({PLATFORM_NAMES[platform]}) from now on. "
            "New games can take a few hours to show up in `!r6recentgames`, and games played "
            "close together are shown as one entry."
        )
        if entry:
            message += f" This replaces `{entry['name']}` ({PLATFORM_NAMES[entry['platform']]})."
        await ctx.send(message)

    @commands.command(name="r6recentgames")
    async def r6recentgames(self, ctx: commands.Context, *args: str):
        """!r6recentgames [@mention] [count]  e.g. !r6recentgames 8  |  or just !r6recentgames"""
        user_id, count = ctx.author.id, 5
        for arg in args:
            if mention := re.fullmatch(r"<@!?(\d+)>", arg):
                user_id = int(mention.group(1))
            elif re.fullmatch(r"[0-9]{1,4}", arg):
                count = max(1, min(int(arg), SESSIONS_KEPT))
            else:
                await ctx.send(
                    "R6 games are only saved for people who use `!r6track on`, so this takes "
                    "an @mention, not a username."
                )
                return

        entry = await self.tracked.get_account(user_id)
        if not entry:
            if user_id == ctx.author.id:
                await ctx.send("Your R6 games aren't being tracked. Use `!r6track on` to start.")
            else:
                await ctx.send("Their R6 games aren't being tracked. They can use `!r6track on`.")
            return

        sessions = entry["sessions"][:count]
        embed = discord.Embed(
            title=f"{discord.utils.escape_markdown(entry['name'])} — Recent Games",
            color=discord.Color.orange(),
        )
        if not sessions:
            embed.description = (
                f"No new games yet. Tracking started <t:{entry['since']}:R>, "
                "and games can take a few hours to show up."
            )
            embed.set_footer(text=PLATFORM_NAMES[entry["platform"]])
        else:
            wins, losses, kills, deaths = (
                sum(s[k] for s in sessions) for k in ("wins", "losses", "kills", "deaths")
            )
            embed.description = "\n".join(session_line(s) for s in sessions)
            embed.set_footer(
                text=f"{PLATFORM_NAMES[entry['platform']]} • {wins}W {losses}L • "
                f"{kills / max(deaths, 1):.2f} K/D"
            )
        await ctx.send(embed=embed)


async def setup(bot: commands.Bot):
    await bot.add_cog(SiegeSessions(bot))
