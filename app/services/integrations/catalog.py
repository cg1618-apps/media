"""
What each external API writes, per media type - as data.

The question this answers is the one a Fill or Replace run raises: I pointed
the pipeline at Tenrai, so what did it just change? Two answers, kept apart:

  * Per FIELD - the write rule. Nearly every column is fill-only, written only
    when it is empty, by Fill and Replace alike, so a pipeline never rewrites
    something a person typed by hand. Thirteen are `overwrite`: the ratings
    and ranks (mal_rating, mal_rank, imdb_rating, imdb_series_rating and
    AniList's three), the Metacritic score, the two personal-progress columns
    (hours_played, achievements_earned) and HowLongToBeat's three completion
    times. Replace rewrites those; Fill writes them only where empty. The two
    progress columns carry extra guards - see autofill_game_from_steam.
  * Per MEDIA TYPE - which pipelines exist at all. Comic, Studio, both Person
    pipelines and Character have no bulk Replace; Comic is out of Fill All
    to protect its hourly budget.

Replace is not a different set of writes: `apply_single_replace_*` in
post_processing.py calls the same `autofill_*` function Fill calls. The two
differ in which entries they select (Fill: something missing; Replace: every
entry carrying an external id or link), in the overwrite rule above, and in
the alias-resolved tags (alias-tag: Fill tags only a blank field, Replace adds
beside what is there). The remaining exceptions sit in a write's note or a
media type's note: an anime movie's release_type is never written by the bulk
Replace, and outside the bulk Replace TMDB and OMDb are asked only while they
have an empty field to fill (as-needed). When each action asks a source is
WHEN_ASKED.

Hand-authored, because the rules are imperative code in
app/services/domain/autofill.py and there is nothing to derive them from. The
pipeline flags are the exception - they are read off PIPELINES at request
time, never re-typed here. tests/api/test_external_api_catalog.py guards the
rest against drift: media keys against PIPELINES, column names against the
model, source keys against the client modules.

Served read-only to admins at GET /api/constants/external-apis and rendered by
frontend/src/pages/admin/ExternalApis.jsx. The prose version, with the mapping
rules this file omits, is docs/external-sources/.
"""

from dataclasses import dataclass

# ---------------------------------------------------------------------------
# Vocabulary
# ---------------------------------------------------------------------------

# A write's rule: when the value actually lands. Only "overwrite" can change
# something that is already there; every other rule leaves existing data alone.
WRITE_RULES: dict[str, str] = {
    "fill-only": "Written only when the column is empty, by Fill and Replace alike.",
    "overwrite": (
        "Replace rewrites it with what the source returns; Fill writes it only "
        "when empty. A source with no value never blanks a stored one."
    ),
    "conditional": "Fill-only, plus a further gate - the note says which.",
    "if-absent": (
        "A credit or source row added only when the entry has none of that "
        "kind yet. Existing rows are never edited or removed."
    ),
    "if-empty": (
        "An image downloaded only when the entry has none, or its own "
        "download is gone from disk. An upload is never replaced."
    ),
    "alias-tag": (
        "A tag resolved through the alias layer, for the entry's own media "
        "type, from the source value recorded against the entry. Fill adds it "
        "only to a field holding no tag; Replace adds it beside what is there "
        "and never removes one. A value no alias resolves is pending on Alias "
        "Review, a blocked one is dropped, and neither tags anything."
    ),
    "never": "Fetched and mapped, but deliberately not stored. The note says why.",
}

# Where a write lands.
WRITE_TARGETS: dict[str, str] = {
    "column": "a column on the entry's own table",
    "image": "a cover, photo or logo file under static/covers/, keyed on the entry",
    "credit": "a media_credit row",
    "tag": "a media_tag row",
    "source": "a media_source row",
    "none": "nothing - mapped but not stored",
}

# The targets whose `field` is a real column, and so can be checked against the
# model. A credit role or tag field is not a column and is spelled for a reader.
COLUMN_TARGETS: frozenset[str] = frozenset({"column", "image"})

# How a media type's sources relate to each other.
COMBINATIONS: dict[str, str] = {
    "single": "One source.",
    "merged": "Every source the entry has an id for is asked, and each writes its own fields.",
    "as-needed": (
        "Outside the bulk Replace, TMDB is asked only while a field it fills is "
        "empty or its genres were never recorded, and OMDb only while an IMDb "
        "rating is empty. The bulk Replace asks both for every entry, OMDb "
        "within its daily quota."
    ),
    "either-or": (
        "One or the other per entry, never both - the routing note says which."
    ),
}

# When each action asks a source, and what it does with a failure. Every
# source's own exceptions are in its media type's note and the service table.
WHEN_ASKED: tuple[tuple[str, str], ...] = (
    (
        "Save",
        "Add's create and Modify's Save write the form and fetch nothing, on "
        "every media type and on a person, character, studio or publisher.",
    ),
    (
        "Autofill & update",
        "One entry, every source: the single Replace. The Add page and "
        "Modify's Save & Replace call it after the save, so a source's credits "
        "land after the form's; a person, character, studio or publisher Add "
        "runs its own Autofill after the save when it has a source link. A "
        "failed source leaves the rest written and answers a yellow warning.",
    ),
    (
        "Fill",
        "Entries with something missing; writes only into empty fields, the "
        "overwrite fields included. A failed source counts the entry failed in "
        "the log, and the other sources' writes are kept.",
    ),
    (
        "Replace",
        "Every entry carrying the source's id or link; rewrites the overwrite "
        "fields. Failures are counted as in Fill.",
    ),
    (
        "Download missing covers",
        "Every entry with no cover file on disk, uploads aside: the cover "
        "cleared and the type's Fill run for that entry, which also fills "
        "any other blank field.",
    ),
)


@dataclass(frozen=True)
class Service:
    """One external API, as the page's reference column."""

    key: str
    label: str
    module: str
    base_url: str
    auth: str
    rate_limit: str
    docs_anchor: str


@dataclass(frozen=True)
class Write:
    field: str
    target: str
    rule: str
    note: str = ""


@dataclass(frozen=True)
class SourceBlock:
    source: str
    writes: tuple[Write, ...]


@dataclass(frozen=True)
class Coverage:
    key: str  # must be a PIPELINES key
    keyed_by: str  # the column the lookup runs on
    combination: str
    sources: tuple[SourceBlock, ...]
    requests_per_entry: str
    note: str = ""


# ---------------------------------------------------------------------------
# The services
# ---------------------------------------------------------------------------

SERVICES: dict[str, Service] = {
    "tenrai": Service(
        key="tenrai",
        label="Tenrai (MyAnimeList)",
        module="app.services.integrations.tenrai",
        base_url="https://api.tenrai.org/v1",
        auth="None - public read-only mirror",
        rate_limit="4 / second and 120 / minute; 1 s between entries",
        docs_anchor="tenrai-myanimelist",
    ),
    "anilist": Service(
        key="anilist",
        label="AniList",
        module="app.services.integrations.anilist",
        base_url="https://graphql.anilist.co",
        auth="None - public GraphQL read API",
        rate_limit="30 / minute observed (90 documented); read from "
        "X-RateLimit-Limit, 50 entries per request",
        docs_anchor="anilist",
    ),
    "tmdb": Service(
        key="tmdb",
        label="TMDB",
        module="app.services.integrations.tmdb",
        base_url="https://api.themoviedb.org/3",
        auth="TMDB_API_KEY, as a query parameter",
        rate_limit="40 / 10 seconds",
        docs_anchor="tmdb",
    ),
    "omdb": Service(
        key="omdb",
        label="OMDb",
        module="app.services.integrations.omdb",
        base_url="http://www.omdbapi.com",
        auth="OMDB_API_KEY",
        rate_limit=(
            "1000 / Taipei day, counted in the database; a spent day skips "
            "the ratings without failing the entry, and never waits"
        ),
        docs_anchor="omdb",
    ),
    "comicvine": Service(
        key="comicvine",
        label="Comic Vine",
        module="app.services.integrations.comicvine",
        base_url="https://comicvine.gamespot.com/api",
        auth="COMICVINE_API_KEY",
        rate_limit=(
            "200 / hour; Fill stops when it is spent, and a single Replace "
            "skips Comic Vine with a warning"
        ),
        docs_anchor="comic-vine",
    ),
    "openlibrary": Service(
        key="openlibrary",
        label="Open Library",
        module="app.services.integrations.openlibrary",
        base_url="https://openlibrary.org",
        auth="None - no key exists",
        rate_limit="100 / minute (politeness, not an enforced quota)",
        docs_anchor="open-library",
    ),
    "igdb": Service(
        key="igdb",
        label="IGDB",
        module="app.services.integrations.igdb",
        base_url="https://api.igdb.com/v4",
        auth=(
            "IGDB_CLIENT_ID + IGDB_CLIENT_SECRET, as a refreshed Twitch OAuth token"
        ),
        rate_limit="4 / second",
        docs_anchor="igdb",
    ),
    "steam": Service(
        key="steam",
        label="Steam",
        module="app.services.integrations.steam",
        base_url="https://store.steampowered.com/api (+ api.steampowered.com)",
        auth=(
            "none for the storefront; STEAM_API_KEY + STEAM_ID for playtime "
            "and achievements earned; STEAM_ENABLED=false stops both"
        ),
        rate_limit=(
            "~200 storefront requests / 5 minutes per IP, observed not "
            "documented; Fill and Replace stop when the window is spent, and a "
            "single Replace skips Steam with a warning"
        ),
        docs_anchor="steam",
    ),
    "dlsite": Service(
        key="dlsite",
        label="DLsite",
        module="app.services.integrations.dlsite",
        base_url="https://www.dlsite.com/maniax/api/=/product.json",
        auth="None - the storefront's own undocumented product JSON",
        rate_limit="none published; 1 s between requests as a courtesy",
        docs_anchor="dlsite",
    ),
    "hltb": Service(
        key="hltb",
        label="HowLongToBeat",
        module="app.services.integrations.hltb",
        base_url="https://howlongtobeat.com (the site's own search endpoint)",
        auth=(
            "None - an undocumented search, its path read from the site's own "
            "script and a token from its init call; HLTB_ENABLED=false stops it"
        ),
        rate_limit="none published; 1 s between requests as a courtesy",
        docs_anchor="howlongtobeat",
    ),
}

# A missing key is never fatal: the client returns nothing, and the autofill
# reports that source as unavailable while the others still write.
KEY_MISSING_BEHAVIOUR = (
    "A missing key is never fatal: the other sources still write, and the "
    'source is reported as "unavailable" - a run counts the entry failed, a '
    "single action warns. Steam's storefront needs no key; without "
    'STEAM_API_KEY and STEAM_ID it reports "Web API credentials not set" '
    "whenever it would read playtime or achievements."
)

# ---------------------------------------------------------------------------
# The coverage, per media type
# ---------------------------------------------------------------------------

# MAL's score and rank.
_MAL_SCORES = (
    Write("mal_rating", "column", "overwrite"),
    Write("mal_rank", "column", "overwrite"),
)

# Manga's and book's one link: the Twitter row, without the Official site.
_TENRAI_TWITTER = Write(
    "Twitter",
    "source",
    "if-absent",
    "a reference row: the first twitter.com or x.com link",
)

# MAL's genres, explicit genres and themes, recorded per entry and resolved
# through the alias layer into whichever field the alias points at.
_MAL_GENRE_TAGS = tuple(
    Write(
        field,
        "tag",
        "alias-tag",
        "MAL's genres, explicit genres and themes (not demographics)",
    )
    for field in ("genre_main", "genre_sub", "label")
)

# TMDB's genres - the movie's or the show's - the same way.
_TMDB_GENRE_TAGS = tuple(
    Write(
        field,
        "tag",
        "alias-tag",
        "TMDB's genres; the show's, for a season or an episode",
    )
    for field in ("genre_main", "genre_sub", "label")
)

# Tenrai returns an anime's links in one list; the two the app keeps become
# media_source reference rows rather than columns.
_TENRAI_LINKS = (
    Write(
        "Official site",
        "source",
        "if-absent",
        "a reference row: the first link whose name contains Official",
    ),
    Write(
        "Twitter",
        "source",
        "if-absent",
        "a reference row: the first twitter.com or x.com link",
    ),
)

# A game's and an h-game's two review-site links, both reference
# media_source rows rather than columns.
_METACRITIC_LINK = Write(
    "Metacritic",
    "source",
    "if-absent",
    "a reference row: appdetails' metacritic.url, as the page it redirects to",
)
_HLTB_LINK = Write(
    "HowLongToBeat",
    "source",
    "if-absent",
    "a reference row: the one search result whose name matches exactly, the "
    "release year breaking a tie. A miss is stamped on the entry "
    "(hltb_missed_at): Fill skips it, Replace searches again",
)

# HowLongToBeat's three times, off the same search result as the link. An
# entry that already has the link takes the result with the link's id.
_HLTB_TIMES = (
    Write(
        "hltb_main",
        "column",
        "overwrite",
        "comp_main, in hours; a 0 is no data and never written",
    ),
    Write("hltb_main_extra", "column", "overwrite", "comp_plus (main + extras), as hltb_main"),
    Write("hltb_completionist", "column", "overwrite", "comp_100, as hltb_main"),
)

# Identical on all four AniList-covered types: same three columns, same
# rules, only the queried MediaType differs.
_ANILIST_WRITES = (
    Write(
        "anilist_rating",
        "column",
        "overwrite",
        "averageScore, an integer 0-100",
    ),
    Write("anilist_rank", "column", "overwrite", "the all-time RATED ranking"),
    Write(
        "anilist_popularity_rank",
        "column",
        "overwrite",
        "the all-time POPULAR ranking",
    ),
    Write(
        "AniList",
        "source",
        "if-absent",
        "a reference row, from AniList's own siteUrl",
    ),
)

# A TV show and a cartoon: one season, one film or one episode, depending on
# the path the entry takes (the media type's note says which). TMDB's writes
# are fill-only on every path.
_SEASON_ENTRY_TMDB_WRITES = (
    *_TMDB_GENRE_TAGS,
    Write(
        "release_date",
        "column",
        "fill-only",
        "the season's air date, the film's release date, or the episode's",
    ),
    Write(
        "ep_total",
        "column",
        "conditional",
        "season path only, and skipped when the season reports zero episodes",
    ),
    Write(
        "runtime_min",
        "column",
        "fill-only",
        "the season's most common episode runtime (else the show's), the "
        "film's, or the episode's when TMDB has one",
    ),
    Write(
        "airing_status",
        "column",
        "fill-only",
        "derived from the dates on the season and movie paths; the episode "
        "path writes none",
    ),
    Write(
        "cover_image_file",
        "image",
        "if-empty",
        "the season's poster (else the show's), the film's, or an episode's "
        "show's",
    ),
)

_SEASON_ENTRY_OMDB_WRITES = (
    Write(
        "imdb_rating",
        "column",
        "overwrite",
        "on the season path the season's own - the mean of its rated "
        "episodes, or with none rated the show's when it has one season; on "
        "the other paths the title's",
    ),
    Write(
        "imdb_series_rating",
        "column",
        "overwrite",
        "season path only: the show's rating, every season of it alike",
    ),
)

EXTERNAL_APIS: tuple[Coverage, ...] = (
    Coverage(
        key="anime",
        keyed_by="mal_id",
        combination="merged",
        requests_per_entry="1 Tenrai + a 1/50 share of an AniList batch",
        sources=(
            SourceBlock(
                source="tenrai",
                writes=(
                    *_MAL_GENRE_TAGS,
                    Write(
                        "airing_type",
                        "column",
                        "fill-only",
                        "anything outside TV/Movie/ONA/OVA/Special becomes Other",
                    ),
                    Write("airing_status", "column", "fill-only"),
                    Write(
                        "release_season",
                        "column",
                        "fill-only",
                        "winter/spring/summer/fall to WIN/SPR/SUM/FAL",
                    ),
                    Write(
                        "release_date_jp",
                        "column",
                        "fill-only",
                        "precision taken from MAL's own aired string, never padded",
                    ),
                    Write(
                        "release_date_tw",
                        "column",
                        "fill-only",
                        "the same date as JP, except on an entry typed Movie",
                    ),
                    Write("ep_total", "column", "fill-only"),
                    Write(
                        "runtime_min",
                        "column",
                        "fill-only",
                        "MAL's duration per episode in whole minutes; 22 to 26 is "
                        "stored as 24",
                    ),
                    *_TENRAI_LINKS,
                    Write(
                        "studio",
                        "credit",
                        "if-absent",
                        "MAL's studios, matched by MAL id then name, created with "
                        "MAL's id and link when new",
                    ),
                    *_MAL_SCORES,
                    Write("cover_image_file", "image", "if-empty"),
                ),
            ),
            SourceBlock(source="anilist", writes=_ANILIST_WRITES),
        ),
    ),
    Coverage(
        key="anime-movie",
        keyed_by="mal_id",
        combination="merged",
        requests_per_entry="1 Tenrai + a 1/50 share of an AniList batch",
        note="The same Tenrai anime record as Anime, read for fewer columns.",
        sources=(
            SourceBlock(
                source="tenrai",
                writes=(
                    *_MAL_GENRE_TAGS,
                    Write(
                        "release_status",
                        "column",
                        "fill-only",
                        "MAL's Airing and Finished Airing are Released; Not "
                        "Released counts as unfilled",
                    ),
                    Write(
                        "release_date_jp",
                        "column",
                        "fill-only",
                        "an ONA's release_date_tw follows it",
                    ),
                    Write(
                        "length_min",
                        "column",
                        "fill-only",
                        "MAL's duration in whole minutes, with no TV band",
                    ),
                    Write(
                        "release_type",
                        "column",
                        "conditional",
                        "MAL's Movie is Cinema, ONA is ONA, any other type Other; "
                        "written only while the stored value is Cinema (the "
                        "default), by Fill and the single Replace - never by the "
                        "bulk Replace. A change to ONA carries the JP date to TW",
                    ),
                    *_TENRAI_LINKS,
                    Write(
                        "studio",
                        "credit",
                        "if-absent",
                        "MAL's studios, matched by MAL id then name, created with "
                        "MAL's id and link when new",
                    ),
                    *_MAL_SCORES,
                    Write("cover_image_file", "image", "if-empty"),
                    Write(
                        "ep_total",
                        "none",
                        "never",
                        "mapped by the shared anime mapper; a movie has no episode "
                        "count worth storing",
                    ),
                ),
            ),
            SourceBlock(source="anilist", writes=_ANILIST_WRITES),
        ),
    ),
    Coverage(
        key="movie",
        keyed_by="imdb_id",
        combination="as-needed",
        requests_per_entry="up to 3: 2 TMDB, 1 OMDb",
        note=(
            "Keyed on the IMDb id, through TMDB's Find. A spent OMDb quota skips "
            "the rating without failing the entry."
        ),
        sources=(
            SourceBlock(
                source="tmdb",
                writes=(
                    *_TMDB_GENRE_TAGS,
                    Write("length_min", "column", "fill-only"),
                    Write("release_date_usa", "column", "fill-only"),
                    Write(
                        "release_status",
                        "column",
                        "fill-only",
                        "derived, not fetched: a release date on or before today "
                        "is Released; Not Released counts as unfilled",
                    ),
                    Write(
                        "director",
                        "credit",
                        "if-absent",
                        "the first crew member with job Director; movies has no "
                        "director column",
                    ),
                    Write("cover_image_file", "image", "if-empty"),
                ),
            ),
            SourceBlock(
                source="omdb",
                writes=(
                    Write(
                        "imdb_rating",
                        "column",
                        "overwrite",
                        "the title's IMDb rating, which TMDB does not carry; "
                        "N/A is no value",
                    ),
                ),
            ),
        ),
    ),
    Coverage(
        key="tv-show",
        keyed_by="imdb_id",
        combination="as-needed",
        requests_per_entry="up to 5 on the season path, 3 on the movie or episode path",
        note=(
            "TV, or no airing type: the season path - TMDB's season (from "
            "season_part) for its dates, episodes and poster, OMDb's season "
            "listing for its episodes' ratings. A Special is routed by what "
            "TMDB's Find returns: a movie takes the movie path, a show the "
            "season path, an episode the episode path."
        ),
        sources=(
            SourceBlock(source="tmdb", writes=_SEASON_ENTRY_TMDB_WRITES),
            SourceBlock(source="omdb", writes=_SEASON_ENTRY_OMDB_WRITES),
        ),
    ),
    Coverage(
        key="cartoon",
        keyed_by="imdb_id",
        combination="as-needed",
        requests_per_entry="up to 5 on the season path, 3 on the movie or episode path",
        note=(
            "TV takes the season path, as a TV show's does; Movie the movie "
            "path. A Special, or any other airing type, is routed by what "
            "TMDB's Find returns: a movie takes the movie path, a show the "
            "season path, an episode the episode path."
        ),
        sources=(
            SourceBlock(source="tmdb", writes=_SEASON_ENTRY_TMDB_WRITES),
            SourceBlock(source="omdb", writes=_SEASON_ENTRY_OMDB_WRITES),
        ),
    ),
    Coverage(
        key="manga",
        keyed_by="mal_id",
        combination="merged",
        requests_per_entry="1 Tenrai + a 1/50 share of an AniList batch",
        sources=(
            SourceBlock(
                source="tenrai",
                writes=(
                    *_MAL_GENRE_TAGS,
                    Write(
                        "serialization_status",
                        "column",
                        "fill-only",
                        "Finished/Publishing/On Hiatus/Discontinued/Not yet "
                        "published become 完結/連載中/停更/腰斬/未出",
                    ),
                    Write("release_date", "column", "fill-only"),
                    Write("end_date", "column", "fill-only"),
                    _TENRAI_TWITTER,
                    Write(
                        "vol_total",
                        "column",
                        "conditional",
                        "only once serialization_status is 完結 - a running series' "
                        "totals stay blank",
                    ),
                    Write(
                        "ch_total",
                        "column",
                        "conditional",
                        "only once serialization_status is 完結",
                    ),
                    Write(
                        "author",
                        "credit",
                        "if-absent",
                        "MAL's Story and Story & Art people, matched by MAL id "
                        "then name, created with MAL's id and link when new",
                    ),
                    Write(
                        "illustrator",
                        "credit",
                        "if-absent",
                        "MAL's Art and Story & Art people",
                    ),
                    *_MAL_SCORES,
                    Write("cover_image_file", "image", "if-empty"),
                ),
            ),
            SourceBlock(source="anilist", writes=_ANILIST_WRITES),
        ),
    ),
    Coverage(
        key="book",
        keyed_by="mal_id",
        combination="either-or",
        requests_per_entry=(
            "1 Tenrai + a 1/50 share of an AniList batch via the mal_link "
            "branch; 1 to 3 via Open Library"
        ),
        note=(
            "A mal_link routes to Tenrai and AniList; a book with no mal_link "
            "and an Open Library work to Open Library alone - in Fill and "
            "Replace alike. The work id names the entry's first book, not the "
            "whole entry, so Open Library writes only its date, author and "
            "cover."
        ),
        sources=(
            SourceBlock(
                source="tenrai",
                writes=(
                    *_MAL_GENRE_TAGS,
                    Write(
                        "serialization_status",
                        "column",
                        "fill-only",
                        "Finished/Publishing/On Hiatus/Discontinued/Not yet "
                        "published become 完結/連載中/停更/腰斬/未出",
                    ),
                    Write("release_date_jp", "column", "fill-only"),
                    Write("end_date", "column", "fill-only"),
                    _TENRAI_TWITTER,
                    Write(
                        "vol_total_original",
                        "column",
                        "conditional",
                        "only once serialization_status is 完結",
                    ),
                    Write(
                        "ch_total",
                        "column",
                        "conditional",
                        "only once serialization_status is 完結",
                    ),
                    Write(
                        "author",
                        "credit",
                        "if-absent",
                        "MAL's Story and Story & Art people, matched by MAL id "
                        "then name, created with MAL's id and link when new",
                    ),
                    Write(
                        "illustrator",
                        "credit",
                        "if-absent",
                        "MAL's Art and Story & Art people",
                    ),
                    *_MAL_SCORES,
                    Write("cover_image_file", "image", "if-empty"),
                ),
            ),
            SourceBlock(source="anilist", writes=_ANILIST_WRITES),
            SourceBlock(
                source="openlibrary",
                writes=(
                    Write(
                        "release_date_jp",
                        "column",
                        "fill-only",
                        "the earliest edition year; the editions call is skipped "
                        "when a date is already set",
                    ),
                    Write(
                        "release_date_tw",
                        "column",
                        "fill-only",
                        "copies the JP date when blank, typed or just filled",
                    ),
                    Write(
                        "author",
                        "credit",
                        "if-absent",
                        "matched by name, created when new; a name several "
                        "people answer to is skipped with a warning. Not asked "
                        "when an author credit exists",
                    ),
                    Write("cover_image_file", "image", "if-empty"),
                ),
            ),
        ),
    ),
    Coverage(
        key="comic",
        keyed_by="comicvine_id",
        combination="single",
        requests_per_entry="1",
        note=(
            "Fill-only throughout. Out of Fill All, and Fill Comic stops when "
            "the hourly budget is spent; a single Replace with none left saves "
            "the entry and warns. A credit name several people or publishers "
            "answer to is skipped with a warning."
        ),
        sources=(
            SourceBlock(
                source="comicvine",
                writes=(
                    Write(
                        "release_date",
                        "column",
                        "fill-only",
                        "the volume's start year, at year precision",
                    ),
                    Write("issue_total", "column", "fill-only"),
                    Write(
                        "volume_label",
                        "column",
                        "fill-only",
                        "the start year in brackets, e.g. (2018)",
                    ),
                    Write(
                        "author",
                        "credit",
                        "if-absent",
                        "Comic Vine's writer credits",
                    ),
                    Write(
                        "illustrator",
                        "credit",
                        "if-absent",
                        "Comic Vine's penciler / penciller / artist credits; inker "
                        "never matches",
                    ),
                    Write("publisher", "credit", "if-absent"),
                    Write(
                        "cover_image_file",
                        "image",
                        "if-empty",
                        "Comic Vine's stock placeholder images are recognised and "
                        "rejected",
                    ),
                    Write(
                        "comic_name_en",
                        "none",
                        "never",
                        "the name is the entry's identity, and often a deliberate "
                        "shorthand",
                    ),
                ),
            ),
        ),
    ),
    Coverage(
        key="game",
        keyed_by="igdb_id",
        combination="merged",
        requests_per_entry=(
            "up to 6 (1 IGDB, 3 Steam storefront, 1 Steam achievements, 1 "
            "HowLongToBeat), the Steam library once a run; more only for an "
            "IGDB link with no id or a cover still missing after IGDB"
        ),
        note=(
            "IGDB is keyed on igdb_id (looked up by the link's slug when only "
            "a link is held); Steam on the steam_appid IGDB supplies or a typed "
            "steam_link; HowLongToBeat on the game's Latin names. Replace runs "
            "IGDB too, fill-only, for the appid it hands Steam. The cover comes "
            "from IGDB, else Steam's library capsule, else Steam's header "
            "image."
        ),
        sources=(
            SourceBlock(
                source="igdb",
                writes=(
                    Write(
                        "release_date",
                        "column",
                        "fill-only",
                        "Unix seconds read as UTC, so a midnight release does not "
                        "shift a day",
                    ),
                    Write("igdb_link", "column", "fill-only"),
                    Write(
                        "igdb_id",
                        "column",
                        "conditional",
                        "only when the entry has an IGDB link and no id: looked "
                        "up by the link's slug, one request",
                    ),
                    Write(
                        "base_game_id",
                        "column",
                        "conditional",
                        "fill-only, only when IGDB's parent game is already in "
                        "the database and the entry is not a Base Game",
                    ),
                    Write(
                        "studio",
                        "credit",
                        "if-absent",
                        "IGDB's developers - a game's developer is its studio; "
                        "found by IGDB id, then name, created when new; a role "
                        "with credits only has IGDB's ids added to its companies",
                    ),
                    Write(
                        "publisher",
                        "credit",
                        "if-absent",
                        "IGDB's publishers, as the studio",
                    ),
                    Write(
                        "game_genre",
                        "tag",
                        "alias-tag",
                        "IGDB's genres; an alias may send one to Game Theme or Label",
                    ),
                    Write(
                        "game_theme",
                        "tag",
                        "alias-tag",
                        "IGDB's themes; an alias may send one to Game Genre or Label",
                    ),
                    Write(
                        "label",
                        "tag",
                        "alias-tag",
                        "an IGDB genre or theme whose alias points at Label",
                    ),
                    Write(
                        "game_mode",
                        "tag",
                        "alias-tag",
                        "IGDB's game modes, which land in Game Mode alone",
                    ),
                    Write(
                        "game_platform",
                        "tag",
                        "alias-tag",
                        "IGDB's platforms, which land in Game Platform alone; "
                        "each tags its console and its family, and a family two "
                        "consoles share is kept once",
                    ),
                    Write("cover_image_file", "image", "if-empty"),
                    Write(
                        "game_name_en",
                        "none",
                        "never",
                        "the name is the entry's identity, and often a deliberate "
                        "shorthand",
                    ),
                    Write(
                        "summary",
                        "none",
                        "never",
                        "games has no summary column by design; a synopsis belongs "
                        "in the entry's notes",
                    ),
                    Write(
                        "steam_appid",
                        "column",
                        "fill-only",
                        "from IGDB's external_games, adopted with steam_link as "
                        "a pair and only when the entry carries neither",
                    ),
                    Write("steam_link", "column", "fill-only"),
                ),
            ),
            SourceBlock(
                source="steam",
                writes=(
                    Write(
                        "metacritic_score",
                        "column",
                        "overwrite",
                        "the critic metascore",
                    ),
                    Write(
                        "price_original_us",
                        "column",
                        "fill-only",
                        "the undiscounted list price, not a sale price",
                    ),
                    Write("price_original_jp", "column", "fill-only"),
                    Write("price_original_tw", "column", "fill-only"),
                    Write("achievements_total", "column", "fill-only"),
                    Write(
                        "hours_played",
                        "column",
                        "overwrite",
                        "from the Steam library, in hours; skipped when "
                        "steam_progress_sync is false, and a 0 is never written",
                    ),
                    Write(
                        "achievements_earned",
                        "column",
                        "overwrite",
                        "the same two guards; not asked for an app the Steam "
                        "library does not list",
                    ),
                    Write(
                        "cover_image_file",
                        "image",
                        "if-empty",
                        "after IGDB's: the portrait library capsule from Steam's "
                        "image CDN, then the storefront's landscape header image",
                    ),
                    Write(
                        "metacritic_user_score",
                        "none",
                        "never",
                        "Steam does not publish it",
                    ),
                    Write(
                        "genres",
                        "none",
                        "never",
                        "IGDB already owns the game vocabulary through the "
                        "alias layer; a second one would fight it",
                    ),
                    _METACRITIC_LINK,
                ),
            ),
            SourceBlock(source="hltb", writes=(_HLTB_LINK, *_HLTB_TIMES)),
        ),
    ),
    # Manga's Tenrai record, for the columns h_comic has.
    Coverage(
        key="h-comic",
        keyed_by="mal_id",
        combination="single",
        requests_per_entry="1",
        note=(
            "The same Tenrai manga record as Manga, read for the columns an "
            "h-comic has, all fill-only. A gated type: MAL's genres and themes "
            "are not recorded, and no AniList."
        ),
        sources=(
            SourceBlock(
                source="tenrai",
                writes=(
                    Write(
                        "serialization_status",
                        "column",
                        "fill-only",
                        "Finished/Publishing/On Hiatus/Discontinued/Not yet "
                        "published become 完結/連載中/停更/腰斬/未出",
                    ),
                    Write("release_date", "column", "fill-only"),
                    Write("end_date", "column", "fill-only"),
                    Write(
                        "ch_total",
                        "column",
                        "conditional",
                        "KR only, and only once serialization_status is 完結",
                    ),
                    Write(
                        "Twitter",
                        "none",
                        "never",
                        "an h-comic keeps no reference links from MAL",
                    ),
                    Write("cover_image_file", "image", "if-empty"),
                    Write(
                        "page_total",
                        "none",
                        "never",
                        "MAL counts chapters and volumes, not pages",
                    ),
                    Write(
                        "mal_rating",
                        "none",
                        "never",
                        "h_comic has no rating column",
                    ),
                ),
            ),
        ),
    ),
    # Game's two sources on the h-game table, writing only what the table has,
    # with DLsite in front.
    Coverage(
        key="h-game",
        keyed_by="igdb_id",
        combination="merged",
        requests_per_entry=(
            "up to 7 (1 DLsite, then as for a game); more only for an IGDB "
            "link with no id or a cover still missing after Steam's capsule"
        ),
        note=(
            "Game's sources on the h-game table, with DLsite in front, keyed "
            "on the product id in dlsite_link_jp, else dlsite_link_tw. Every "
            "write is fill-only except Steam's achievements_earned and "
            "HowLongToBeat's times, so the order is the priority: the release "
            "date and studio come from DLsite before IGDB, and the cover from "
            "DLsite, else Steam's library capsule, else IGDB, else Steam's "
            "header image. A gated type: no source tags it. h_game has no "
            "hours_played or Metacritic score column."
        ),
        sources=(
            SourceBlock(
                source="dlsite",
                writes=(
                    Write(
                        "release_date",
                        "column",
                        "fill-only",
                        "regist_date, the day the work went on sale",
                    ),
                    Write(
                        "studio",
                        "credit",
                        "if-absent",
                        "maker_name - the circle of a doujin work, the brand "
                        "of a commercial one; created when new",
                    ),
                    Write(
                        "cover_image_file",
                        "image",
                        "if-empty",
                        "the work's main image; the first cover source",
                    ),
                ),
            ),
            SourceBlock(
                source="igdb",
                writes=(
                    Write("release_date", "column", "fill-only"),
                    Write("igdb_link", "column", "fill-only"),
                    Write(
                        "igdb_id",
                        "column",
                        "conditional",
                        "looked up by the IGDB link's slug, as for a game",
                    ),
                    Write(
                        "base_game_id",
                        "column",
                        "conditional",
                        "fill-only, and only when IGDB's parent game is already an "
                        "h-game in the database",
                    ),
                    Write(
                        "studio",
                        "credit",
                        "if-absent",
                        "IGDB's developers, as on a game",
                    ),
                    Write(
                        "h_game_genre",
                        "tag",
                        "never",
                        "hand-entered: H Game Genre is a gated vocabulary with "
                        "no aliases, so IGDB's genres tag nothing and create "
                        "no value",
                    ),
                    Write(
                        "h_game_theme",
                        "tag",
                        "never",
                        "hand-entered, as the genre: H Game Theme carries no "
                        "aliases",
                    ),
                    Write(
                        "cover_image_file",
                        "image",
                        "if-empty",
                        "one more request, made only when neither DLsite nor "
                        "Steam's capsule supplied a cover",
                    ),
                    Write("steam_appid", "column", "fill-only", "adopted as a pair, as for a game"),
                    Write("steam_link", "column", "fill-only"),
                    Write(
                        "platform",
                        "none",
                        "never",
                        "where the game is sold is hand-set; IGDB's platforms "
                        "name hardware",
                    ),
                    Write("publisher", "none", "never", "h-game credits the studio only"),
                ),
            ),
            SourceBlock(
                source="steam",
                writes=(
                    Write("price_original_us", "column", "fill-only"),
                    Write("price_original_jp", "column", "fill-only"),
                    Write("price_original_tw", "column", "fill-only"),
                    Write("achievements_total", "column", "fill-only"),
                    Write(
                        "achievements_earned",
                        "column",
                        "overwrite",
                        "skipped when steam_progress_sync is false, and a 0 is "
                        "never written; not asked for an app the Steam library "
                        "does not list",
                    ),
                    Write(
                        "cover_image_file",
                        "image",
                        "if-empty",
                        "the portrait library capsule after DLsite's cover; the "
                        "landscape header image after IGDB's",
                    ),
                    _METACRITIC_LINK,
                ),
            ),
            SourceBlock(source="hltb", writes=(_HLTB_LINK, *_HLTB_TIMES)),
        ),
    ),
    Coverage(
        key="hentai",
        keyed_by="mal_id",
        combination="single",
        requests_per_entry="1",
        note=(
            "The same Tenrai anime record as Anime, read for four fields and "
            "the two reference links, all fill-only. A gated type: MAL's genres "
            "and themes are not recorded, and no AniList."
        ),
        sources=(
            SourceBlock(
                source="tenrai",
                writes=(
                    Write("airing_status", "column", "fill-only"),
                    Write(
                        "release_date",
                        "column",
                        "fill-only",
                        "precision taken from MAL's own aired string, never padded",
                    ),
                    Write("ep_total", "column", "fill-only"),
                    Write("cover_image_file", "image", "if-empty"),
                    *_TENRAI_LINKS,
                    Write(
                        "mal_rating",
                        "none",
                        "never",
                        "no score, rank or AniList on a hentai",
                    ),
                    Write(
                        "studio",
                        "none",
                        "never",
                        "credited by hand; Tenrai's studios are not read here",
                    ),
                ),
            ),
        ),
    ),
    Coverage(
        key="studio",
        keyed_by="mal_id",
        combination="merged",
        requests_per_entry="1 Tenrai + 1 IGDB",
        note=(
            "MAL's producer record, from the /anime/producer/<id> link, then "
            "IGDB's company record for what MAL left blank, from the IGDB id or "
            "a page link's slug. Runs from Autofill & update (the Add page runs "
            "it after the save) and in Fill; a save fetches nothing. No Replace "
            "- a company carries nothing that drifts. Autofill & update answers "
            "a failure as a warning."
        ),
        sources=(
            SourceBlock(
                source="tenrai",
                writes=(
                    Write("mal_link", "column", "fill-only"),
                    Write(
                        "founded_date",
                        "column",
                        "fill-only",
                        "a producer carries no precision block and MAL pads a "
                        "year it knows alone to January 1st, so a YYYY-01-01 is "
                        "stored as YYYY",
                    ),
                    Write(
                        "name_jp",
                        "column",
                        "fill-only",
                        "the Japanese title only; the Default title and the Synonym "
                        "are dropped",
                    ),
                    Write(
                        "website_url",
                        "column",
                        "fill-only",
                        "the first link that is not a social host - a studio's site "
                        "is listed under its own domain",
                    ),
                    Write("logo_file", "image", "if-empty"),
                ),
            ),
            SourceBlock(
                source="igdb",
                writes=(
                    Write("igdb_link", "column", "fill-only"),
                    Write(
                        "founded_date",
                        "column",
                        "fill-only",
                        "start_date cut to what IGDB knows: a day, a month (YYYY-MM) "
                        "or a year (YYYY)",
                    ),
                    Write("website_url", "column", "fill-only", "the official site only"),
                    Write(
                        "countries",
                        "column",
                        "fill-only",
                        "IGDB's ISO country code as the stored name (Japan, USA, ...); "
                        "a code the fixed table lacks fills nothing, and only while the studio holds none",
                    ),
                    Write("logo_file", "image", "if-empty"),
                ),
            ),
        ),
    ),
    Coverage(
        key="publisher",
        keyed_by="igdb_id",
        combination="single",
        requests_per_entry="1",
        note=(
            "IGDB's company record, from the IGDB id or a page link's slug. "
            "Runs from Autofill & update (the Add page runs it after the save) "
            "and in Fill, right after Studio; a save fetches nothing. No "
            "Replace. Autofill & update answers a failure as a warning."
        ),
        sources=(
            SourceBlock(
                source="igdb",
                writes=(
                    Write("igdb_link", "column", "fill-only"),
                    Write(
                        "founded_date",
                        "column",
                        "fill-only",
                        "start_date cut to what IGDB knows: a day, a month (YYYY-MM) "
                        "or a year (YYYY)",
                    ),
                    Write("website_url", "column", "fill-only", "the official site only"),
                    Write(
                        "country",
                        "column",
                        "fill-only",
                        "IGDB's ISO country code as the stored name (Japan, USA, ...); "
                        "a code the fixed table lacks fills nothing",
                    ),
                    Write("logo_file", "image", "if-empty"),
                ),
            ),
        ),
    ),
    Coverage(
        key="person-mal",
        keyed_by="mal_id",
        combination="single",
        requests_per_entry="1",
        note=(
            "Every person with a MAL id, whatever role they hold. Runs from "
            "Autofill & update (the Add page after the save, and Modify's Save "
            "& Replace) and in Fill; a save fetches nothing. No Replace. Runs before "
            "Person (TMDB), so MAL's values win. The names are written together "
            "or not at all: if they would equal another person's, they are "
            "skipped with a warning and the photo and link still land."
        ),
        sources=(
            SourceBlock(
                source="tenrai",
                writes=(
                    Write("mal_link", "column", "fill-only"),
                    Write(
                        "name_en",
                        "column",
                        "conditional",
                        "MAL's name with a single \"Family, Given\" turned to "
                        "\"Given Family\"; skipped when the names would collide",
                    ),
                    Write(
                        "name_jp",
                        "column",
                        "conditional",
                        "family name then given name, no space; skipped when the "
                        "names would collide",
                    ),
                    Write(
                        "name_alt",
                        "column",
                        "conditional",
                        "the alternate names joined with \", \"; skipped when the "
                        "names would collide",
                    ),
                    Write("birthday", "none", "never", "the person table has no column for it"),
                    Write("website_url", "none", "never", "the person table has no column for it"),
                    Write(
                        "photo_file",
                        "image",
                        "if-empty",
                        "not MAL's question-mark placeholder",
                    ),
                ),
            ),
        ),
    ),
    Coverage(
        key="person-tmdb",
        keyed_by="imdb_id",
        combination="single",
        requests_per_entry="2",
        note=(
            "Keyed on the IMDb name id, which TMDB's Find resolves to a TMDB "
            "person. Runs where Person (MAL) runs, after it, so it fills only "
            "what MAL left blank. No Replace. The English name takes the same "
            "collision check as MAL's names."
        ),
        sources=(
            SourceBlock(
                source="tmdb",
                writes=(
                    Write(
                        "name_en",
                        "column",
                        "conditional",
                        "TMDB's name; skipped when the names would collide",
                    ),
                    Write(
                        "gender",
                        "column",
                        "conditional",
                        "only male (2) as 男 and female (1) as 女; unknown (0) and "
                        "non-binary (3) leave it empty",
                    ),
                    Write("photo_file", "image", "if-empty", "the profile_path image"),
                    Write(
                        "biography",
                        "none",
                        "never",
                        "the person table has no column for it",
                    ),
                ),
            ),
        ),
    ),
    Coverage(
        key="character",
        keyed_by="mal_id",
        combination="single",
        requests_per_entry="1",
        note=(
            "Runs from Autofill & update (the Add page after the save, and "
            "Modify's Save & Replace) and in Fill; a save fetches nothing. No "
            "Replace. "
            "An identity has no MAL record and is never filled. No "
            "name-collision check: character names are not unique."
        ),
        sources=(
            SourceBlock(
                source="tenrai",
                writes=(
                    Write("mal_link", "column", "fill-only"),
                    Write(
                        "name_en",
                        "column",
                        "fill-only",
                        "MAL's name with a single \"Family, Given\" turned to "
                        "\"Given Family\"",
                    ),
                    Write(
                        "name_jp",
                        "column",
                        "fill-only",
                        "the kanji name with every space removed",
                    ),
                    Write(
                        "name_alt",
                        "column",
                        "fill-only",
                        "the nicknames joined with \", \"",
                    ),
                    Write("about", "none", "never", "the character table has no column for it"),
                    Write(
                        "photo_file",
                        "image",
                        "if-empty",
                        "not MAL's question-mark placeholder",
                    ),
                ),
            ),
        ),
    ),
)


# ---------------------------------------------------------------------------
# Payload
# ---------------------------------------------------------------------------


def catalog_payload() -> dict:
    """
    The catalog as plain JSON, with the pipeline flags read off PIPELINES.

    Those flags are derived rather than declared above precisely because they
    are the part most likely to be edited elsewhere: flipping `in_replace_all`
    on a spec must light the page up without anyone remembering this file.
    """
    # Imported here rather than at module scope: specs.py pulls in the whole
    # domain/autofill layer, and this module is imported by a router.
    from app.services.pipelines.specs import PIPELINES

    return {
        "services": [
            {
                "key": s.key,
                "label": s.label,
                "base_url": s.base_url,
                "auth": s.auth,
                "rate_limit": s.rate_limit,
                "docs_anchor": s.docs_anchor,
                "feeds": [
                    c.key
                    for c in EXTERNAL_APIS
                    if any(b.source == s.key for b in c.sources)
                ],
            }
            for s in SERVICES.values()
        ],
        "rules": [{"key": k, "description": v} for k, v in WRITE_RULES.items()],
        "targets": [{"key": k, "description": v} for k, v in WRITE_TARGETS.items()],
        "combinations": [
            {"key": k, "description": v} for k, v in COMBINATIONS.items()
        ],
        "when_asked": [{"key": k, "description": v} for k, v in WHEN_ASKED],
        "key_missing_behaviour": KEY_MISSING_BEHAVIOUR,
        "media": [
            {
                "key": c.key,
                "label": PIPELINES[c.key].label,
                "keyed_by": c.keyed_by,
                "combination": c.combination,
                "requests_per_entry": c.requests_per_entry,
                "note": c.note,
                # Derived, never declared - see the docstring.
                "in_fill_all": PIPELINES[c.key].in_fill_all,
                "has_bulk_replace": PIPELINES[c.key].replace_select is not None,
                "fill_only": PIPELINES[c.key].fill_only,
                "budget_limited": PIPELINES[c.key].budget is not None,
                "sources": [
                    {
                        "source": b.source,
                        "label": SERVICES[b.source].label,
                        "writes": [
                            {
                                "field": w.field,
                                "target": w.target,
                                "rule": w.rule,
                                "note": w.note,
                            }
                            for w in b.writes
                        ],
                    }
                    for b in c.sources
                ],
            }
            for c in EXTERNAL_APIS
        ],
    }
