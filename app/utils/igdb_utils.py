"""
igdb_utils.py
Turns a raw IGDB game object into the shape `autofill_game_from_igdb` writes.

Two deliberate non-translations live here:

* Genres, themes, game modes and platforms come through as **raw English**.
  Turning "Role-playing (RPG)" into the vocabulary value is the alias layer's
  job (`system_option_alias` / `resolve_source_value`), because an unmatched
  value must surface as a gap to fill rather than be silently invented here.
* `parent_game` is carried as a bare IGDB id. Resolving it to a `system_id`
  needs the database, which a pure mapper does not have.
"""

import logging
import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from app.utils.release_date import normalize
from app.utils.steam_utils import steam_link_for

logger = logging.getLogger(__name__)

# IGDB API URLs carry the numeric id; the public www.igdb.com URLs carry only a
# slug, so they yield nothing. Matching the API shape keeps `igdb_link` honest:
# a slug URL is a link, not an identifier.
IGDB_ID_PATTERN = re.compile(r"api\.igdb\.com/v\d+/games/(\d+)")
# The public page: `www.igdb.com/games/<slug>`. The slug is IGDB's own
# `slug` field, which a one-request lookup turns into the id.
IGDB_SLUG_PATTERN = re.compile(r"(?:^|[/.])igdb\.com/games/([a-z0-9-]+)", re.I)

# A company's page, the same two shapes: the API URL carries the id, the
# public `www.igdb.com/companies/<slug>` page only the slug.
IGDB_COMPANY_ID_PATTERN = re.compile(r"api\.igdb\.com/v\d+/companies/(\d+)")
IGDB_COMPANY_SLUG_PATTERN = re.compile(r"(?:^|[/.])igdb\.com/companies/([a-z0-9-]+)", re.I)

# IGDB serves protocol-relative cover URLs sized `t_thumb` (90x128). The size is
# a path segment, swapped for the largest 2x size IGDB publishes.
COVER_THUMB_SEGMENT = "t_thumb"
COVER_LARGE_SEGMENT = "t_cover_big_2x"


def extract_igdb_id(url: Optional[str]) -> Optional[int]:
    """
    Extracts the numeric game ID from an IGDB API URL.
    Returns None for an empty value or a slug URL, which carries no id.
    """
    if not url:
        return None
    match = IGDB_ID_PATTERN.search(str(url))
    return int(match.group(1)) if match else None


def igdb_slug(url: Optional[str]) -> Optional[str]:
    """
    The slug out of a public IGDB link (`https://www.igdb.com/games/<slug>`),
    or None for an empty value, an API URL or any other page. The slug is
    what the game is looked up by when the entry has a link and no id.
    """
    if not url:
        return None
    match = IGDB_SLUG_PATTERN.search(str(url).strip())
    return match.group(1).lower() if match else None


def extract_igdb_company_id(url: Optional[str]) -> Optional[int]:
    """The numeric company id out of an IGDB API company URL; None for an
    empty value or a public page, which carries only a slug."""
    if not url:
        return None
    match = IGDB_COMPANY_ID_PATTERN.search(str(url))
    return int(match.group(1)) if match else None


def igdb_company_slug(url: Optional[str]) -> Optional[str]:
    """The slug out of a public IGDB company page
    (`https://www.igdb.com/companies/<slug>`), or None."""
    if not url:
        return None
    match = IGDB_COMPANY_SLUG_PATTERN.search(str(url).strip())
    return match.group(1).lower() if match else None


def _localization(raw: Dict[str, Any], region: str) -> Optional[str]:
    """The name of the game's localization for one region identifier."""
    for item in raw.get("game_localizations") or []:
        if not isinstance(item, dict) or not item.get("name"):
            continue
        if ((item.get("region") or {}).get("identifier") or "") == region:
            return item["name"]
    return None


def _alternative_name(raw: Dict[str, Any], accepts) -> Optional[str]:
    """The first alternative name whose lower-cased comment `accepts`."""
    for item in raw.get("alternative_names") or []:
        if not isinstance(item, dict) or not item.get("name"):
            continue
        if accepts((item.get("comment") or "").lower()):
            return item["name"]
    return None


def _is_traditional_chinese(comment: str) -> bool:
    return "chinese" in comment and "traditional" in comment


def _is_japanese(comment: str) -> bool:
    # "Japanese title - romanization" is the title in Latin letters, not a
    # Japanese name.
    return "japanese" in comment and "romaniz" not in comment


def igdb_localized_names(raw: Optional[Dict[str, Any]]) -> Dict[str, Optional[str]]:
    """
    The CN and JP names IGDB holds for one game, for the Add page's pick.

    CN is the `zh-TW` localization's name, else the first alternative name
    whose comment says Chinese and Traditional ("Chinese title -
    traditional"). A plain "Chinese title", a simplified one and a translated
    one are not used: nothing says which script they are in, and the CN
    column holds Traditional Chinese. JP is the `ja-JP` localization's name,
    else the first alternative name whose comment says Japanese and is not a
    romanization.

    IGDB has no zh-TW region at all (its regions are ja-JP, ko-KR and EU), so
    in practice CN always comes from an alternative name; the localization is
    read first so a zh-TW region IGDB adds later wins without a change here.
    """
    raw = raw or {}
    return {
        "name_cn": _localization(raw, "zh-TW")
        or _alternative_name(raw, _is_traditional_chinese),
        "name_jp": _localization(raw, "ja-JP") or _alternative_name(raw, _is_japanese),
    }


def _names(items: Optional[List[Dict[str, Any]]]) -> List[str]:
    """The `name` of every expanded sub-object, in IGDB's own order."""
    if not items:
        return []
    return [item.get("name") for item in items if isinstance(item, dict) and item.get("name")]


def _release_day(timestamp: Any) -> Optional[str]:
    """
    IGDB's `first_release_date` is Unix seconds UTC; the column is a truncated
    ISO day. Read as UTC deliberately — IGDB dates are authored in UTC, and a
    local-time read would shift a midnight release by a day.
    """
    if timestamp is None:
        return None
    try:
        day = datetime.fromtimestamp(float(timestamp), tz=timezone.utc).date()
    except (TypeError, ValueError, OSError, OverflowError):
        logger.warning("IGDB first_release_date '%s' is not a timestamp.", timestamp)
        return None
    return normalize(day.isoformat())


def _cover_url(cover: Optional[Dict[str, Any]]) -> Optional[str]:
    """`//images.igdb.com/.../t_thumb/co4jni.jpg` -> a large https URL."""
    if not isinstance(cover, dict):
        return None
    url = cover.get("url")
    if not url:
        return None
    url = url.replace(f"/{COVER_THUMB_SEGMENT}/", f"/{COVER_LARGE_SEGMENT}/")
    if url.startswith("//"):
        url = f"https:{url}"
    return url


# IGDB's external_games category for Steam, in the legacy enum.
IGDB_EXTERNAL_STEAM = 1


def _steam_appid(rows: Optional[List[Dict[str, Any]]]) -> Optional[int]:
    """
    The Steam appid out of IGDB's external_games list.

    Accepts either spelling of the discriminator: `category` is the legacy
    enum, `external_game_source` its replacement. During IGDB's migration,
    the legacy key may be present but null — dict.get() returns null in that
    case, not the default — so we check for None explicitly and fall back only
    then. A uid that is not a plain integer is ignored - IGDB carries store
    slugs for some platforms in the same field.
    """
    for row in rows or []:
        if not isinstance(row, dict):
            continue
        source = row.get("category")
        if source is None:
            source = row.get("external_game_source")
        if source != IGDB_EXTERNAL_STEAM:
            continue
        uid = str(row.get("uid") or "")
        if uid.isdigit():
            return int(uid)
    return None


def _companies(raw: Dict[str, Any]) -> Dict[str, List[Dict[str, Any]]]:
    """
    Partitions `involved_companies` on its two booleans, each company as
    {"igdb_id", "name", "url"}. A company that is neither - a porting or
    supporting studio - is dropped: it is not a credit this project keeps,
    and crediting it as a developer would be wrong.
    """
    developers: List[Dict[str, Any]] = []
    publishers: List[Dict[str, Any]] = []
    for involved in raw.get("involved_companies") or []:
        if not isinstance(involved, dict):
            continue
        company = involved.get("company") or {}
        if not isinstance(company, dict) or not company.get("name"):
            continue
        item = {
            "igdb_id": company.get("id"),
            "name": company["name"],
            "url": company.get("url"),
        }
        if involved.get("developer"):
            developers.append(item)
        if involved.get("publisher"):
            publishers.append(item)
    return {"developers": developers, "publishers": publishers}


def map_igdb_to_game_data(raw: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """Maps one raw IGDB game object onto the columns and credits Fill writes."""
    raw = raw or {}
    companies = _companies(raw)
    steam_appid = _steam_appid(raw.get("external_games"))

    return {
        "igdb_id": raw.get("id"),
        "name": raw.get("name"),
        "summary": raw.get("summary"),
        "release_date": _release_day(raw.get("first_release_date")),
        "igdb_link": raw.get("url"),
        "cover_image_url": _cover_url(raw.get("cover")),
        "developers": companies["developers"],
        "publishers": companies["publishers"],
        "genres": _names(raw.get("genres")),
        "themes": _names(raw.get("themes")),
        "game_modes": _names(raw.get("game_modes")),
        "platforms": _names(raw.get("platforms")),
        "parent_igdb_id": raw.get("parent_game"),
        "steam_appid": steam_appid,
        "steam_link": steam_link_for(steam_appid) if steam_appid else None,
    }


# A company's start_date_category: how much of start_date is known. 0 is a
# full day, 1 a month, 2 a year, 3-6 a year's quarter (kept as the year),
# 7 "to be decided" - nothing.
_DATE_PRECISION = {0: 10, 1: 7, 2: 4, 3: 4, 4: 4, 5: 4, 6: 4}

# The website category / type of a company's official site.
IGDB_WEBSITE_OFFICIAL = 1


def _founded_date(raw: Dict[str, Any]) -> Optional[str]:
    """start_date (Unix seconds, UTC) cut to the precision IGDB knows:
    YYYY-MM-DD, YYYY-MM or YYYY. A missing precision is a full day."""
    seconds = raw.get("start_date")
    if seconds is None:
        return None
    category = raw.get("start_date_category")
    length = _DATE_PRECISION.get(0 if category is None else category)
    if length is None:
        return None
    try:
        day = datetime.fromtimestamp(float(seconds), tz=timezone.utc).date()
    except (TypeError, ValueError, OSError, OverflowError):
        logger.warning("IGDB start_date '%s' is not a timestamp.", seconds)
        return None
    return normalize(day.isoformat()[:length])


def _official_website(rows: Optional[List[Dict[str, Any]]]) -> Optional[str]:
    """The company's official website: the first whose `category` (the
    legacy enum) or `type` (its replacement) is official."""
    for row in rows or []:
        if not isinstance(row, dict) or not row.get("url"):
            continue
        kind = row.get("category")
        if kind is None:
            kind = row.get("type")
        if isinstance(kind, dict):
            kind = kind.get("id")
        if kind == IGDB_WEBSITE_OFFICIAL:
            return row["url"]
    return None


def map_igdb_to_company_data(raw: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """
    One raw IGDB company onto what the studio and publisher fills write: its
    page link, the logo URL (sized as a game cover), the country as the name
    this collection stores (countries.country_for_iso_numeric; None for a
    code the table lacks), the founding date and the official website.
    """
    from app.utils.countries import country_for_iso_numeric

    raw = raw or {}
    return {
        "igdb_id": raw.get("id"),
        "igdb_link": raw.get("url"),
        "logo_url": _cover_url(raw.get("logo")),
        "country": country_for_iso_numeric(raw.get("country")),
        "founded_date": _founded_date(raw),
        "website_url": _official_website(raw.get("websites")),
    }
