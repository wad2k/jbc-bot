# JBC Discord Bot

a discord bot (WIP) with valorant, rainbow six siege and football (currently only chelsea) integrations, running on my homelab.

## Commands
 
All commands use the `!` prefix. Arguments in `[square brackets]` are optional, and `<angle brackets>` are required.
 
Wherever a command takes `[name#tag]`, you can leave it out if you've saved an account with `!setaccount`. `[region]` defaults to `eu` (other options are `na`, `ap`, `kr`, `latam` and `br`).

Names with spaces work as they are: `!rank Some Name#tag`. You can also @mention someone to use their saved account: `!rank @someone`.
 
### Quick reference
 
| Command | What it does |
| --- | --- |
| `!setgame [val \| r6]` | Picks your main game, which `!rank`, `!recentgames` and the account commands use |
| `!rank [name#tag] [region]` | Shows current rank and RR |
| `!todayrr [name#tag] [region]` | Shows net RR and W/L over the last 14 hours |
| `!recentgames [name#tag] [region] [count]` | Shows recent competitive games with agent, K/D/A and RR |
| `!crosshair <code>` | Renders a preview image of a crosshair code |
| `!setaccount <name#tag> [region]` | Saves your Riot ID so you can skip it in other commands |
| `!myaccount` | Shows your saved account |
| `!clearaccount` | Removes your saved account |
| `!r6rank [username] [platform]` | Shows R6 rank, RP and W/L for each ranked playlist |
| `!r6stats [username] [platform] [pubs] [lifetime]` | Shows R6 level, W/L and K/D for ranked this season, or pubs or lifetime |
| `!r6ops [username] [platform] [pubs]` | Shows most played R6 operators in ranked, or pubs |
| `!r6track <on \| off> [platform]` | Starts or stops saving your R6 games |
| `!r6recentgames [@mention] [count]` | Shows R6 games saved since you turned tracking on |
| `!r6setaccount <username> [platform]` | Saves your R6 username so you can skip it in other R6 commands |
| `!r6setdefault <platform>` | Picks which of your saved R6 accounts is used by default |
| `!r6myaccount` | Shows your saved R6 accounts |
| `!r6clearaccount [platform]` | Removes your saved R6 accounts, or just one |
 
### Main game

**`!setgame [val | r6]`**
Picks which game `!rank`, `!recentgames`, `!setaccount`, `!myaccount` and `!clearaccount` use for you. It's Valorant until you change it. Leave out the game to see your current one.
```
!setgame r6
!rank
```

To use a game that isn't your main one, put `val` or `r6` in front, e.g. `!valrank` or `!r6rank`. Anything with a `name#tag` always goes to Valorant.

### Stats
 
**`!rank [name#tag] [region]`**
Shows the player's current rank and RR, with the rank icon.
```
!rank wad2k#jbc
!rank wad2k#jbc na
!rank
```
 
**`!todayrr [name#tag] [region]`**
Shows net RR gained or lost, and the win/loss count, for games played in the last 14 hours.
```
!todayrr wad2k#jbc
!todayrr
```
 
**`!recentgames [name#tag] [region] [count]`**
Lists recent competitive games. Each game shows the map, agent, K/D/A (with KDA ratio), round score, RR change and how long ago it was played. The footer shows your W/L record, overall K/D and net RR.
`count` is how many games to show: 1-10, default 5.
```
!recentgames
!recentgames wad2k#jbc
!recentgames wad2k#jbc eu 8
!recentgames 8
```
 
### Crosshair
 
**`!crosshair <code>`**
Renders a preview image from a Valorant crosshair code.
```
!crosshair 0;P;h;0;0l;5;0v;3;0g;1;0o;2;0a;1;0f;0;1b;0
```
 
### Saved account
 
**`!setaccount <name#tag> [region]`**
Saves your Riot ID (and region) to your Discord user. The bot checks the account exists before saving it. Once set, you can run `!rank`, `!todayrr` and `!recentgames` with no arguments.
```
!setaccount wad2k#jbc
!setaccount wad2k#jbc na
```
 
**`!myaccount`**
Shows the account you currently have saved.
 
**`!clearaccount`**
Removes your saved account.

### Rainbow Six Siege

These need an `R6_API_KEY` in the bot's `.env` (from [r6.arenyze.com](https://r6.arenyze.com/)).

`[platform]` defaults to `pc` (other options are `psn` and `xbox`). To change the default for everyone, set `R6_DEFAULT_PLATFORM` in the `.env`, e.g. `R6_DEFAULT_PLATFORM=psn`. R6 accounts are saved separately from Valorant ones, and you can @mention someone here too. `!stats`, `!ops` and `!setdefault` work as shorter versions of `!r6stats`, `!r6ops` and `!r6setdefault`, whatever your main game is. Results are kept for 5 minutes, as the free API plan allows 400 stats requests a day. If the API only has older data, the reply says how old it is.

**`!r6rank [username] [platform]`**
Shows current rank, RP, peak rank, W/L and K/D for each ranked playlist (Solo/Duo and Flex) played this season. If there are none, it shows the last season the player was ranked in.
```
!r6rank wad2k
!r6rank wad2k xbox
!r6rank
```

**`!r6stats [username] [platform] [pubs] [lifetime]`**
Shows level, plus W/L and K/D for each ranked playlist played this season. If there are none, it shows the last season the player was ranked in. Add `pubs` for the unranked playlists instead, and `lifetime` for total matches, wins and K/D across all seasons. You can use both.
```
!r6stats wad2k
!r6stats
!r6stats pubs
!r6stats lifetime
!r6stats wad2k xbox pubs lifetime
```

**`!r6ops [username] [platform] [pubs]`**
Lists the five most played attackers and defenders in ranked, with rounds played, K/D and round win rate, across all seasons. Add `pubs` for Quick Match and Standard instead.
```
!r6ops wad2k
!r6ops
!r6ops pubs
```

**`!r6track <on | off> [platform]`**
Starts saving games for your saved R6 account. The API has no match history, so the bot checks your totals every hour and saves what changed. Turning it off deletes the saved games. Up to 10 people can be tracked at once.
```
!r6track on
!r6track on xbox
!r6track off
```

**`!r6recentgames [@mention] [count]`**
Lists the games saved since tracking was turned on, with W/L, K/D and RP change. The API only updates every few hours, so games played close together show up as one entry. "Seen" is when the bot noticed them, not when they were played. A single ranked game also shows the round score, when the API has it.
`count` is how many entries to show: 1-10, default 5.
```
!r6recentgames
!r6recentgames 8
!r6recentgames @someone
```

**`!r6setaccount <username> [platform]`**
Saves your R6 username for a platform to your Discord user. The bot checks the account exists before saving it. You can save one per platform, and the first one is your default.
```
!r6setaccount wad2k
!r6setaccount wad2k xbox
```

**`!r6setdefault <platform>`**
Picks which saved account is used when you leave out the username. Add a platform to use another one, e.g. `!r6rank pc`.
```
!r6setdefault xbox
```

**`!r6myaccount`**
Shows the R6 accounts you currently have saved, and which is the default.

**`!r6clearaccount [platform]`**
Removes all your saved R6 accounts, or just the one for that platform.
```
!r6clearaccount
!r6clearaccount xbox
```


## Dev Setup (for those who want to contribute 🤓)

Moved this stuff to the wiki.
