# JBC Discord Bot

a discord bot (WIP) with valorant, rainbow six siege and football (currently only chelsea) integrations, running on my homelab.

- [Basics](#basics)
- [Main game](#main-game)
- [Valorant](#valorant)
- [Rainbow Six Siege](#rainbow-six-siege)
- [Football](#football)
- [Configuration](#configuration)
- [Dev setup](#dev-setup-for-those-who-want-to-contribute-)

## Basics

All commands start with `!`. Arguments in `[square brackets]` are optional, and `<angle brackets>` are required.

Save your account once and you can leave your name out of the other commands:

```
!setaccount wad2k#jbc
!rank
```

You can also @mention someone to use their saved account, e.g. `!rank @someone`. Names with spaces work as they are, e.g. `!rank Some Name#tag`.

## Main game

These commands work for both Valorant and Siege, and use whichever is your main game. It's Valorant until you change it.

| Command | What it does |
| --- | --- |
| `!setgame [val \| r6]` | Sets your main game, or shows your current one if you leave out the game |
| `!rank [player]` | Shows rank |
| `!setaccount <player>` | Saves your account |
| `!myaccount` | Shows your saved account |
| `!clearaccount` | Removes your saved account |

To use a specific game, put `val` or `r6` in front, e.g. `!valrank` or `!r6rank`. Anything with a `name#tag` always goes to Valorant.

## Valorant

| Command | What it does |
| --- | --- |
| `!valrank [name#tag] [region]` | Shows current rank and RR |
| `!todayrr [name#tag] [region]` | Shows net RR and W/L over the last 14 hours |
| `!recentgames [name#tag] [region] [count]` | Shows recent competitive games with map, agent, K/D/A, score and RR |
| `!crosshair <code>` | Renders a preview image of a crosshair code |
| `!valsetaccount <name#tag> [region]` | Saves your Riot ID, after checking it exists |
| `!valmyaccount` | Shows your saved account |
| `!valclearaccount` | Removes your saved account |

- `region` is `eu`, `na`, `ap`, `kr`, `latam` or `br`. It defaults to your saved region when using a saved account, and `eu` otherwise.
- `count` is how many games to show, from 1 to 10. The default is 5.

```
!valrank wad2k#jbc na
!recentgames 8
!recentgames wad2k#jbc eu 8
!crosshair 0;P;h;0;0l;5;0v;3;0g;1;0o;2;0a;1;0f;0;1b;0
```

## Rainbow Six Siege

| Command | What it does |
| --- | --- |
| `!r6rank [username] [platform]` | Shows rank, RP, peak rank, W/L and K/D for each ranked playlist this season |
| `!r6stats [username] [platform] [pubs] [lifetime]` | Shows level, plus W/L and K/D for each ranked playlist this season |
| `!r6ops [username] [platform] [pubs]` | Shows the five most played attackers and defenders in ranked, across all seasons |
| `!r6setaccount <username> [platform]` | Saves your username for a platform, after checking it exists |
| `!r6setdefault <platform>` | Picks which saved account is used when you leave out the username |
| `!r6myaccount` | Shows your saved accounts and which is the default |
| `!r6clearaccount [platform]` | Removes all your saved accounts, or just the one for that platform |

- `platform` is `pc`, `psn` or `xbox`. It defaults to your default saved account's platform when using a saved account, and `pc` otherwise.
- You can save one account per platform. The first one you save is your default.
- `pubs` shows unranked playlists instead of ranked.
- `lifetime` shows total matches, wins and K/D across all seasons. You can combine it with `pubs`.
- If there are no ranked games this season, `!r6rank` and `!r6stats` show the last season the player was ranked in.
- `!stats`, `!ops` and `!setdefault` are shorter versions of `!r6stats`, `!r6ops` and `!r6setdefault`, whatever your main game is.
- Results are kept for 5 minutes, as the free API plan allows 300 requests a day. If the API only has older data, the reply says how old it is.

```
!r6rank wad2k xbox
!r6stats pubs
!r6stats wad2k xbox pubs lifetime
!r6setdefault xbox
```

## Football

| Command | What it does |
| --- | --- |
| `!nextmatch` | Shows Chelsea's next scheduled match, with kickoff in UK time |
| `!lastresult` | Shows Chelsea's most recent result |

## Configuration

The bot reads these from a `.env` file:

| Variable | What it's for |
| --- | --- |
| `DISCORD_TOKEN` | Logging in to Discord (required) |
| `HENRIK_API_KEY` | Valorant commands, from [HenrikDev](https://docs.henrikdev.xyz/) |
| `R6_API_KEY` | Siege commands, from [r6.arenyze.com](https://r6.arenyze.com/) |
| `FOOTBALL_API_KEY` | Football commands, from [football-data.org](https://www.football-data.org/) |
| `R6_DEFAULT_PLATFORM` | Default Siege platform for everyone: `pc`, `psn` or `xbox` (optional, `pc` if not set) |

## Dev setup (for those who want to contribute 🤓)

Moved this stuff to the wiki.
