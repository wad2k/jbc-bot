import logging
import os
import re
from datetime import datetime

import discord
from discord.ext import commands

from utils.account_store import AccountStore
from utils.r6_client import R6Client

log = logging.getLogger(__name__)

# What people type -> what the API calls it
PLATFORMS = {
    "pc": "uplay", "uplay": "uplay", "ubi": "uplay",
    "psn": "psn", "ps": "psn", "ps4": "psn", "ps5": "psn", "playstation": "psn",
    "xbox": "xbl", "xbl": "xbl",
}
PLATFORM_NAMES = {"uplay": "PC", "psn": "PlayStation", "xbl": "Xbox"}
PLATFORM_ARGS = {"uplay": "pc", "psn": "psn", "xbl": "xbox"}

FLAGS = {"pubs": "pubs", "pub": "pubs", "lifetime": "lifetime", "alltime": "lifetime"}

PUBS_MODES = ("quick-match", "standard")  # the API only takes one mode at a time

TIERS = ["Copper", "Bronze", "Silver", "Gold", "Platinum", "Emerald", "Diamond", "Champion"]
DIVISIONS = ["V", "IV", "III", "II", "I"]
RANKED_2_SEASON = 28  # Y7S4, older seasons use different rank ids
RANKED_3_SEASON = 42  # Y11S2
CHAMPION_ID = 36
LEGEND_POINTS = 5000  # Legend keeps Champion I's rank id, so only the points tell them apart

PLAYLISTS = {
    "ranked_solo": "Ranked Solo/Duo",
    "ranked": "Ranked Flex",
    "standard": "Standard",
    "casual": "Quick Match",
}


def default_platform() -> str:
    """The platform used when a command doesn't name one. Set with R6_DEFAULT_PLATFORM."""
    value = os.getenv("R6_DEFAULT_PLATFORM", "").strip().lower() or "pc"
    if value not in PLATFORMS:
        log.warning("Unknown R6_DEFAULT_PLATFORM %r, using pc", value)
        value = "pc"
    return PLATFORMS[value]


def rank_text(rank_id: int, points: int) -> str:
    """Rank ids count up from 1 (Copper V), five divisions per tier. 0 is unranked."""
    if not rank_id:
        return "Unranked"
    return f"{rank_name(rank_id, points)} — {points:,} RP"


def rank_name(rank_id: int, points: int) -> str:
    if rank_id == len(TIERS) * len(DIVISIONS) and points >= LEGEND_POINTS:
        return "Legend"
    tier, division = divmod(rank_id - 1, len(DIVISIONS))
    if not 0 <= tier < len(TIERS):
        return f"Unknown rank ({rank_id})"
    return f"{TIERS[tier]} {DIVISIONS[division]}"


def parse_siege_args(text: str):
    """
    Parses "[username | @mention] [platform]" into (name, mention_id, platform).
    Anything left out is None. Xbox names may contain spaces, so the platform is only
    read from the last word. Quote a username that is also a platform, e.g. "pc".
    """
    text = re.sub("[“”]", '"', text).strip()
    rest, _, last = text.rpartition(" ")
    platform = PLATFORMS.get(last.lower())
    if platform:
        text = rest.strip()

    if mention := re.fullmatch(r"<@!?(\d+)>", text):
        return None, int(mention.group(1)), platform
    return text.strip('"').strip() or None, None, platform


def take_flags(text: str):
    """
    Splits flags off "[player] [platform] [flags]" and returns (rest, set of flags).
    Flags go at the end, in any order and either side of the platform.
    """
    words = text.split()
    flags = set()
    platform_seen = False
    for i in reversed(range(len(words))):
        word = words[i].lower()
        if flag := FLAGS.get(word.lstrip("-")):
            flags.add(flag)
            del words[i]
        elif word in PLATFORMS and not platform_seen:
            platform_seen = True
        else:
            break
    return " ".join(words) if flags else text, flags


def lifetime_record(data: dict, session_types: tuple):
    """Adds up all-time totals for the given playlists. None if the API has none."""
    segments = ((data.get("seasons") or {}).get("data") or {}).get("segments") or []
    totals = dict.fromkeys(("matchesPlayed", "matchesWon", "kills", "deaths"), 0)
    for segment in segments:
        session_type = (segment.get("attributes") or {}).get("sessionType")
        if segment.get("type") == "gamemode" and session_type in session_types:
            for stat in totals:
                totals[stat] += ((segment.get("stats") or {}).get(stat) or {}).get("value") or 0

    matches, wins, kills, deaths = totals.values()
    if not matches:
        return None
    # No losses or win rate: wins and losses often don't add up to the matches played,
    # and losses are far too low for some players
    return (
        f"{matches:,} matches, {wins:,} wins\n"
        f"{kills / max(deaths, 1):.2f} K/D ({kills:,}/{deaths:,})"
    )


def is_ranked(board_id: str) -> bool:
    return "ranked" in board_id and "unranked" not in board_id


def total_operators(responses: list) -> list:
    """Adds up each operator's numbers across responses for different modes."""
    totals = {}
    for data in responses:
        for op in (data.get("operators") or {}).get("operators") or []:
            key = (op.get("operator", "Unknown").strip(), op.get("side") or "Operator")
            total = totals.setdefault(key, {"operator": key[0], "side": key[1]})
            for stat in ("roundsPlayed", "wins", "kills", "deaths"):
                total[stat] = total.get(stat, 0) + (op.get(stat) or 0)
    return [op for op in totals.values() if op["roundsPlayed"]]


def season_boards(data: dict) -> dict:
    """
    Returns {playlist id: this season's profile} for playlists the player has played.
    The API gives the last season played in each playlist, which can be an old one.
    """
    season_data = (data.get("seasons") or {}).get("data") or {}
    current = (season_data.get("metadata") or {}).get("currentSeason")
    boards = {}
    for family in (data.get("stats") or {}).get("platform_families_full_profiles") or []:
        for board in family.get("board_ids_full_profiles") or []:
            profiles = board.get("full_profiles") or []
            if profiles and any(win_loss(profiles[0])):
                boards[board.get("board_id", "unknown")] = profiles[0]

    if current is None:
        current = max((season.get("season_id", 0) for season in boards.values()), default=0)
    return {k: v for k, v in boards.items() if v.get("season_id") == current}


def last_ranked(data: dict):
    """Returns (season name, text) for the last season the player finished with a rank, or None."""
    segments = ((data.get("seasons") or {}).get("data") or {}).get("segments") or []
    seasons = {}
    for segment in segments:
        attributes = segment.get("attributes") or {}
        stats = {k: (v or {}).get("value") or 0 for k, v in (segment.get("stats") or {}).items()}
        season = attributes.get("season") or 0
        if attributes.get("sessionType") == "ranked" and stats.get("rank") and season >= RANKED_2_SEASON:
            seasons[season] = (segment.get("metadata") or {}, stats)
    if not seasons:
        return None

    season = max(seasons)
    metadata, stats = seasons[season]

    def text(rank_id, points):
        # Champion had no divisions before Ranked 3.0
        if season < RANKED_3_SEASON and rank_id == CHAMPION_ID:
            return f"Champion — {points:,} RP"
        return rank_text(rank_id, points)

    totals = {
        "kills": stats.get("kills", 0),
        "deaths": stats.get("deaths", 0),
        "match_outcomes": {"wins": stats.get("matchesWon", 0), "losses": stats.get("matchesLost", 0)},
    }
    name = f"Last ranked: {metadata.get('name', 'Unknown')} ({metadata.get('shortName', season)})"
    return name, (
        f"**{text(stats['rank'], stats.get('rankPoints', 0))}**\n"
        f"Peak: {text(stats.get('maxRank', 0), stats.get('maxRankPoints', 0))}\n"
        f"{record({'season_statistics': totals})}"
    )


def stale_note(block: dict):
    """The API may serve an old copy while it fetches a new one. Says how old, if so."""
    cache = (block or {}).get("_cache") or {}
    if not cache.get("stale") or not cache.get("fetchedAt"):
        return None
    fetched = datetime.fromisoformat(cache["fetchedAt"].replace("Z", "+00:00"))
    return f"-# Data from <t:{int(fetched.timestamp())}:R>, try again in a minute for an update"


def win_loss(season: dict):
    outcomes = (season.get("season_statistics") or {}).get("match_outcomes") or {}
    return outcomes.get("wins", 0), outcomes.get("losses", 0)


def record(season: dict) -> str:
    stats = season.get("season_statistics") or {}
    wins, losses = win_loss(season)
    kills, deaths = stats.get("kills", 0), stats.get("deaths", 0)
    return (
        f"{wins}W {losses}L ({wins / max(wins + losses, 1):.0%})\n"
        f"{kills / max(deaths, 1):.2f} K/D ({kills}/{deaths})"
    )


def board_title(board_id: str) -> str:
    return PLAYLISTS.get(board_id) or re.sub(r"[_-]+", " ", board_id).title()


class Siege(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.client = R6Client()
        self.accounts = AccountStore("data/r6_accounts.json")
        self.default_platform = default_platform()

    async def cog_check(self, ctx: commands.Context):
        if not self.client.api_key:
            raise commands.CheckFailure(
                "R6 commands aren't set up yet: the bot needs an `R6_API_KEY`."
            )
        return True

    async def resolve_player(self, ctx: commands.Context, text: str):
        """Returns (name, platform), or None if it already sent an error message."""
        name, mention_id, platform = parse_siege_args(text)
        if name:
            return name, platform or self.default_platform

        # Saved as {"default": platform, "names": {platform: username}}
        saved = await self.accounts.get_account(mention_id or ctx.author.id)
        if saved:
            platform = platform or saved["default"]
            if platform in saved["names"]:
                return saved["names"][platform], platform

        kind = f"{PLATFORM_NAMES[platform]} account" if saved else "R6 account"
        example = f"!r6setaccount username {PLATFORM_ARGS[platform]}" if saved else "!r6setaccount username"
        if mention_id:
            await ctx.send(f"They haven't saved their {kind} yet. They can use `{example}`.")
        else:
            await ctx.send(
                f"You haven't saved your {kind} yet. Use `{example}` first, "
                "or pass one directly, e.g. `!r6rank username pc`."
            )
        return None

    async def send_api_error(self, ctx: commands.Context, status: int, name: str, platform: str):
        if status == 404:
            message = f"Couldn't find `{name}` on {PLATFORM_NAMES[platform]}."
        elif status in (401, 403):
            message = "The R6 API rejected the bot's API key."
        elif status == 429:
            message = "The bot has hit the R6 API's rate limit. Try again later."
        else:
            message = f"Couldn't fetch R6 stats for `{name}` (status {status})."
        await ctx.send(message)

    def embed(self, name: str, platform: str, title: str, data: dict) -> discord.Embed:
        embed = discord.Embed(
            title=f"{discord.utils.escape_markdown(name)} — {title}", color=discord.Color.orange()
        )
        embed.set_footer(text=PLATFORM_NAMES[platform])
        picture = (data.get("account") or {}).get("profilePicture")
        if picture:
            embed.set_thumbnail(url=picture)
        return embed

    @commands.command(name="r6rank")
    async def r6rank(self, ctx: commands.Context, *, args: str = ""):
        """!r6rank [username] [platform]  e.g. !r6rank wad2k pc  |  or just !r6rank if you've set an account"""
        player = await self.resolve_player(ctx, args)
        if player is None:
            return
        name, platform = player

        status, data = await self.client.get_profile(name, platform)
        if status != 200:
            await self.send_api_error(ctx, status, name, platform)
            return

        # Ranked is split into more than one playlist (Solo/Duo and Flex), so show each
        embed = self.embed(name, platform, "Ranked", data)
        for board_id, season in season_boards(data).items():
            if not is_ranked(board_id):
                continue
            profile = season.get("profile") or {}
            embed.add_field(
                name=board_title(board_id),
                value=(
                    f"**{rank_text(profile.get('rank', 0), profile.get('rank_points', 0))}**\n"
                    f"Peak: {rank_text(profile.get('max_rank', 0), profile.get('max_rank_points', 0))}\n"
                    f"{record(season)}"
                ),
            )
        notes = [None if embed.fields else "No ranked games this season.", stale_note(data.get("stats"))]
        embed.description = "\n".join(filter(None, notes))
        if not embed.fields and (last := last_ranked(data)):
            embed.add_field(name=last[0], value=last[1])
        await ctx.send(embed=embed)

    @commands.command(name="r6stats", aliases=["stats"])
    async def r6stats(self, ctx: commands.Context, *, args: str = ""):
        """!r6stats [username] [platform] [pubs] [lifetime]  e.g. !r6stats wad2k pc pubs  |  or just !r6stats if you've set an account"""
        args, flags = take_flags(args)
        pubs, lifetime = "pubs" in flags, "lifetime" in flags
        player = await self.resolve_player(ctx, args)
        if player is None:
            return
        name, platform = player

        status, data = await self.client.get_profile(name, platform)
        if status != 200:
            await self.send_api_error(ctx, status, name, platform)
            return

        kind, period = "Pubs" if pubs else "Ranked", "Lifetime" if lifetime else "This Season"
        embed = self.embed(name, platform, f"{kind} {period}", data)
        level = (data.get("account") or {}).get("level")
        if lifetime:
            total = lifetime_record(data, ("quickplay",) if pubs else ("ranked", "ranked-solo"))
            if total:
                embed.add_field(name=kind, value=total)
        else:
            for board_id, season in season_boards(data).items():
                if is_ranked(board_id) != pubs:
                    embed.add_field(name=board_title(board_id), value=record(season))
        notes = [
            f"Level {level}" if level else None,
            None if embed.fields else f"No {'pubs' if pubs else 'ranked games'} {'found' if lifetime else 'this season'}.",
            stale_note(data.get("stats")),
        ]
        embed.description = "\n".join(filter(None, notes))
        if not (pubs or lifetime or embed.fields) and (last := last_ranked(data)):
            embed.add_field(name=last[0], value=last[1])
        await ctx.send(embed=embed)

    @commands.command(name="r6ops", aliases=["ops"])
    async def r6ops(self, ctx: commands.Context, *, args: str = ""):
        """!r6ops [username] [platform] [pubs]  e.g. !r6ops wad2k pc pubs  |  or just !r6ops if you've set an account"""
        args, flags = take_flags(args)  # always covers all seasons, so lifetime changes nothing
        pubs = "pubs" in flags
        player = await self.resolve_player(ctx, args)
        if player is None:
            return
        name, platform = player

        responses = []
        for mode in PUBS_MODES if pubs else ("ranked",):
            status, data = await self.client.get_operators(name, platform, mode)
            if status != 200:
                await self.send_api_error(ctx, status, name, platform)
                return
            responses.append(data)

        operators = total_operators(responses)
        if not operators:
            await ctx.send(f"No {'pubs' if pubs else 'ranked'} operator stats found for `{name}`.")
            return

        embed = self.embed(name, platform, f"Top {'Pubs' if pubs else 'Ranked'} Operators", data)
        # Attackers and defenders separately, most played first
        sides = {}
        for op in sorted(operators, key=lambda op: op["roundsPlayed"], reverse=True):
            sides.setdefault(op["side"].title(), []).append(op)
        for side, ops in sorted(sides.items()):  # attackers first
            lines = [
                f"**{op['operator'].title()}** — {op['roundsPlayed']} rounds"
                f" • {op['kills'] / max(op['deaths'], 1):.2f} K/D"
                f" • {op['wins'] / op['roundsPlayed']:.0%} of rounds won"
                for op in ops[:5]
            ]
            embed.add_field(name=f"{side}s", value="\n".join(lines), inline=False)

        embed.set_footer(text=f"{PLATFORM_NAMES[platform]} • All seasons")
        embed.description = next(filter(None, (stale_note(data) for data in responses)), None)
        await ctx.send(embed=embed)

    @commands.command(name="r6setaccount")
    async def r6setaccount(self, ctx: commands.Context, *, args: str):
        """!r6setaccount <username> [platform]  e.g. !r6setaccount wad2k pc"""
        name, _, platform = parse_siege_args(args)
        if not name:
            await ctx.send("Please include your username, e.g. `!r6setaccount wad2k pc`.")
            return
        platform = platform or self.default_platform

        status, _ = await self.client.get_profile(name, platform)
        if status != 200:
            await self.send_api_error(ctx, status, name, platform)
            return

        saved = await self.accounts.get_account(ctx.author.id) or {"default": platform, "names": {}}
        saved["names"][platform] = name
        await self.accounts.set_account(ctx.author.id, **saved)

        message = f"✅ {PLATFORM_NAMES[platform]} account set to `{name}`."
        if saved["default"] != platform:
            message += (
                f" Your default is still {PLATFORM_NAMES[saved['default']]}. "
                f"Use `!r6setdefault {PLATFORM_ARGS[platform]}` to change it."
            )
        await ctx.send(message)

    @commands.command(name="r6setdefault", aliases=["setdefault"])
    async def r6setdefault(self, ctx: commands.Context, platform: str):
        """!r6setdefault <platform>  e.g. !r6setdefault xbox"""
        platform = PLATFORMS.get(platform.lower())
        if not platform:
            await ctx.send("Platforms are `pc`, `psn` and `xbox`.")
            return

        saved = await self.accounts.get_account(ctx.author.id)
        if not saved or platform not in saved["names"]:
            await ctx.send(
                f"You haven't saved your {PLATFORM_NAMES[platform]} account yet. "
                f"Use `!r6setaccount username {PLATFORM_ARGS[platform]}` first."
            )
            return

        saved["default"] = platform
        await self.accounts.set_account(ctx.author.id, **saved)
        await ctx.send(f"✅ Your default is now {PLATFORM_NAMES[platform]} (`{saved['names'][platform]}`).")

    @commands.command(name="r6myaccount")
    async def r6myaccount(self, ctx: commands.Context):
        """!r6myaccount  — shows the R6 accounts you've saved"""
        saved = await self.accounts.get_account(ctx.author.id)
        if not saved:
            await ctx.send("You haven't set an R6 account yet. Use `!r6setaccount username`.")
            return
        lines = [
            f"{PLATFORM_NAMES[platform]}: `{name}`{' (default)' if platform == saved['default'] else ''}"
            for platform, name in saved["names"].items()
        ]
        await ctx.send("Your saved R6 accounts:\n" + "\n".join(lines))

    @commands.command(name="r6clearaccount")
    async def r6clearaccount(self, ctx: commands.Context, platform: str = ""):
        """!r6clearaccount [platform]  e.g. !r6clearaccount xbox  |  or just !r6clearaccount to remove all of them"""
        saved = await self.accounts.get_account(ctx.author.id)
        if not saved:
            await ctx.send("You don't have an R6 account set.")
            return
        if not platform:
            await self.accounts.clear_account(ctx.author.id)
            await ctx.send("Your saved R6 accounts have been removed.")
            return

        platform = PLATFORMS.get(platform.lower())
        if not platform:
            await ctx.send("Platforms are `pc`, `psn` and `xbox`.")
            return
        if platform not in saved["names"]:
            await ctx.send(f"You don't have a saved {PLATFORM_NAMES[platform]} account.")
            return

        message = f"Your saved {PLATFORM_NAMES[platform]} account has been removed."
        del saved["names"][platform]
        if not saved["names"]:
            await self.accounts.clear_account(ctx.author.id)
        else:
            if saved["default"] == platform:
                saved["default"] = next(iter(saved["names"]))
                message += f" Your default is now {PLATFORM_NAMES[saved['default']]}."
            await self.accounts.set_account(ctx.author.id, **saved)
        await ctx.send(message)


async def setup(bot: commands.Bot):
    await bot.add_cog(Siege(bot))
