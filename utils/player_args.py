import re
from typing import NamedTuple, Optional

REGIONS = ("eu", "na", "ap", "kr", "latam", "br")
DEFAULT_REGION = "eu"


class PlayerArgs(NamedTuple):
    name: Optional[str] = None
    tag: Optional[str] = None
    mention_id: Optional[int] = None
    region: Optional[str] = None  # None if the user didn't pass one
    count: Optional[int] = None


def parse_player_args(text: str, allow_count: bool = False) -> PlayerArgs:
    """
    Parses "[name#tag | @mention] [region] [count]", where every part is optional.
    Names may contain spaces, with or without quotes around the Riot ID.
    Raises ValueError with a user-facing message if the text doesn't fit.
    """
    text = re.sub("[“”]", '"', text).strip()  # phones like to send curly quotes
    name = tag = mention_id = None

    if mention := re.match(r"<@!?(\d+)>", text):
        mention_id = int(mention.group(1))
        rest = text[mention.end():].split()
    elif "#" in text:
        if quoted := re.fullmatch(r'"([^"]*#[^"]*)"(.*)', text, re.DOTALL):
            name, tag = quoted.group(1).split("#", 1)
            rest = quoted.group(2).split()
        else:
            name, after = text.split("#", 1)
            tag, *rest = after.split() or [""]
        name, tag = name.strip(), tag.strip()
        if not name or not tag:
            raise ValueError("Please use the format `name#tag`, e.g. `wad2k#jbc`.")
    else:
        rest = text.split()

    region = count = None
    for token in rest:
        if region is None and token.lower() in REGIONS:
            region = token.lower()
        elif allow_count and count is None and re.fullmatch(r"-?[0-9]{1,4}", token):
            count = int(token)
        elif name is None and mention_id is None:
            raise ValueError("Please use the format `name#tag`, e.g. `wad2k#jbc`.")
        else:
            raise ValueError(
                "I didn't understand what came after the player. "
                f"Regions are {', '.join(f'`{r}`' for r in REGIONS)}."
            )

    return PlayerArgs(name, tag, mention_id, region, count)
