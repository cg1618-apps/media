"""
What each external API actually writes, per media type - as data.

The question this answers is the one a Fill or Replace run raises: I pointed
the pipeline at Tenrai, so what did it just change? Two different answers hide
behind that, and they are the reason the catalog exists:

  * Per FIELD - the write rule. Nearly every column is fill-only, written only
    when it is None. A few are overwritten on every run, and the set is
    deliberately small and shaped, not arbitrary: the ratings and ranks
    (mal_rating, mal_rank, imdb_rating, imdb_series_rating and AniList's
    three), the Metacritic score, the two personal-progress columns
    (hours_played, achievements_earned) and HowLongToBeat's three completion
    times. Those ARE "what gets replaced" -
    everything else stays fill-only, so a pipeline never rewrites
    something a person typed by hand. The two progress columns carry extra
    guards on top of being overwrite fields: steam_progress_sync=False skips
    both outright, and a zero or unknown value never overwrites a real one -
    see autofill_game_from_steam.
  * Per MEDIA TYPE - which pipelines exist at all. Comic, Studio, both Person
    pipelines and Character have no bulk Replace; Comic is out of Fill All
    to protect its hourly quota. Game's Replace runs every source, IGDB's
    columns fill-only - nothing in an IGDB record drifts, but it can supply
    the appid Steam keys off.

Note what Replace is NOT: a different set of writes. `apply_single_replace_*`
in post_processing.py calls the same `autofill_*` function Fill calls. Fill and
Replace differ in which entries they select - Fill takes entries with
something missing, Replace takes every entry carrying an external id - and in
two arguments: Fill writes MAL's, AniList's and IMDb's ratings and ranks,
Steam's Metacritic score and progress, and HowLongToBeat's times only where
the entry has none, and the bulk Replace never rewrites an anime movie's
release_type. Those exceptions are in each write's note, so this module still
records one rule per field. The alias-resolved tags are the one rule that is
itself two (alias-tag): Fill adds them only to a blank field, Replace beside
what is there. Movie, TV Show and Cartoon also differ in when
each source is asked at all: outside the bulk Replace, TMDB and OMDb are asked
only while they have an empty field to fill ("as-needed").

Hand-authored, because the rules are imperative code in
app/services/domain/autofill.py and there is nothing to derive them from. The
pipeline flags below are the exception - they are read off PIPELINES at
request time, never re-typed here. tests/api/test_external_api_catalog.py
guards the rest against drift: media keys against PIPELINES, column names
against the model, source keys against these client modules.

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
    "fill-only": "Written only when the column is empty. A second run changes nothing.",
    "overwrite": (
        "Rewritten whenever the API returns a value. This is what Replace is "
        "for; the note says where Fill writes it only when empty."
    ),
    "conditional": "Fill-only, plus a further gate - the note says which.",
    "if-absent": (
        "A credit, tag or source row added only when the entry has none of that "
        "kind yet. Existing rows are never edited or removed."
    ),
    "if-empty": (
        "An image downloaded only when the entry has no file yet. Done last, so "
        "a failed download cannot cost the cheap columns."
    ),
    "alias-tag": (
        "A tag resolved through the alias layer, for the entry's own media "
        "type, from the source value recorded against the entry. Fill adds it "
        "only to a field holding no tag; Replace adds it beside what is there "
        "and never removes one. A value no alias resolves is pending on Alias "
        "Review and tags nothing."
    ),
    "never": "Fetched and mapped, but deliberately not stored. The note says why.",
}

# Where a write lands.
WRITE_TARGETS: dict[str, str] = {
    "column": "a column on the entry's own table",
    "image": "a cover or logo in Google Cloud Storage, keyed on the entry",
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
    "merged": "Both are fetched for every entry and their results merged.",
    "as-needed": (
        "Each is asked only while it has an empty field to fill; the bulk "
        "Replace asks both for every entry."
    ),
    "either-or": (
        "One or the other per entry, never both - the routing note says which."
    ),
}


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
            "the ratings and never waits"
        ),
        docs_anchor="omdb",
    ),
    "comicvine": Service(
        key="comicvine",
        label="Comic Vine",
        module="app.services.integrations.comicvine",
        base_url="https://comicvine.gamespot.com/api",
        auth="COMICVINE_API_KEY",
        rate_limit="200 / hour - Fill stops when the budget is gone",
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
            "and achievements earned"
        ),
        rate_limit="~200 requests / 5 minutes per IP, observed not documented",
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

# A missing key is never fatal: the client logs and returns None, so the run
# simply fills nothing from that source.
KEY_MISSING_BEHAVIOUR = (
    "A missing key is never fatal. The client logs "
    '"<NAME> environment variable is not set." and returns nothing, so the run '
    "fills nothing from that source and moves on."
)

# ---------------------------------------------------------------------------
# The coverage, per media type
# ---------------------------------------------------------------------------

# MAL's score and rank: Replace rewrites them, Fill writes them only when
# empty.
_MAL_SCORES = (
    Write("mal_rating", "column", "overwrite", "Fill writes it only when empty"),
    Write("mal_rank", "column", "overwrite", "Fill writes it only when empty"),
)

# Manga's and book's one link: the Twitter row, without the Official site.
_TENRAI_TWITTER = Write(
    "Twitter",
    "source",
    "if-absent",
    "a reference media_source row: the first twitter.com or x.com link",
)

# Tenrai returns an anime's links in one list; the two the app keeps become
# media_source reference rows rather than columns.
# MAL's genres, explicit genres and themes, recorded per entry and resolved
# through the alias layer. They land in Genre Main on first review; an alias
# may send a value to Genre Sub or Label instead.
_MAL_GENRE_TAGS = tuple(
    Write(
        field,
        "tag",
        "alias-tag",
        "from MAL's genres, explicit_genres and themes (not demographics), "
        "through the alias layer",
    )
    for field in ("genre_main", "genre_sub", "label")
)

# TMDB's genres - the movie's or the show's - the same way.
_TMDB_GENRE_TAGS = tuple(
    Write(
        field,
        "tag",
        "alias-tag",
        "from TMDB's genres (the show's, for a season or an episode), through "
        "the alias layer; TMDB is also asked when they were never recorded",
    )
    for field in ("genre_main", "genre_sub", "label")
)

_TENRAI_LINKS = (
    Write(
        "Official site",
        "source",
        "if-absent",
        "a reference media_source row, from Tenrai's external links",
    ),
    Write(
        "Twitter",
        "source",
        "if-absent",
        "a reference media_source row; matched on twitter.com or x.com",
    ),
)

# A game's and an h-game's two review-site links, both reference
# media_source rows rather than columns.
_METACRITIC_LINK = Write(
    "Metacritic",
    "source",
    "if-absent",
    "a reference media_source row: appdetails' metacritic.url, without its "
    "tracking query and with the legacy platform segment dropped",
)
_HLTB_LINK = Write(
    "HowLongToBeat",
    "source",
    "if-absent",
    "a reference media_source row: the game page of the one search result "
    "whose name matches exactly, the release year breaking a tie; nothing "
    "when the search fails or is ambiguous. A miss is stamped on the entry "
    "(hltb_missed_at): Fill does not repeat it, a bulk Replace, Autofill and "
    "Save & Replace do",
)

# HowLongToBeat's three times, off the same search result as the link. An
# entry that already has the link takes the result with the link's id.
_HLTB_TIMES = (
    Write(
        "hltb_main",
        "column",
        "overwrite",
        "comp_main, seconds to hours; a 0 is no data and never written; Fill "
        "writes it only when empty",
    ),
    Write(
        "hltb_main_extra",
        "column",
        "overwrite",
        "comp_plus (main + extras), as hltb_main; Fill writes it only when empty",
    ),
    Write(
        "hltb_completionist",
        "column",
        "overwrite",
        "comp_100, as hltb_main; Fill writes it only when empty",
    ),
)

# Identical on all four AniList-covered types: same three columns, same
# rules, only the queried MediaType differs.
_ANILIST_WRITES = (
    Write(
        "anilist_rating",
        "column",
        "overwrite",
        "AniList averageScore, an integer 0-100; a null never blanks a value; "
        "Fill writes it only when empty",
    ),
    Write(
        "anilist_rank",
        "column",
        "overwrite",
        "the all-time RATED ranking; Fill writes it only when empty",
    ),
    Write(
        "anilist_popularity_rank",
        "column",
        "overwrite",
        "the all-time POPULAR ranking; Fill writes it only when empty",
    ),
    Write(
        "AniList",
        "source",
        "if-absent",
        "a reference media_source row, from AniList's own siteUrl - MAL does "
        "not publish an AniList link",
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
        note="Same Tenrai anime record as Anime, read for fewer columns.",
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
            "Fill selects only movies with an IMDb id. A spent OMDb quota "
            "skips the rating without failing the entry."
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
                        "the one thing TMDB does not expose; Fill writes it only "
                        "when empty, and N/A never blanks it",
                    ),
                ),
            ),
        ),
    ),
    Coverage(
        key="tv-show",
        keyed_by="imdb_id",
        combination="as-needed",
        requests_per_entry="up to 5: 3 TMDB, 2 OMDb",
        note=(
            "On TV, two more calls fetch the one season this entry is, taken "
            "from season_part: TMDB's for its dates, episodes and poster, "
            "OMDb's for its episodes' ratings. A Special is routed by what "
            "TMDB's Find returns - a movie, a show or an episode - and takes "
            "that path's writes, as a cartoon's Special does."
        ),
        sources=(
            SourceBlock(
                source="tmdb",
                writes=(
                    *_TMDB_GENRE_TAGS,
                    Write(
                        "release_date",
                        "column",
                        "fill-only",
                        "the season's air date, not the show's",
                    ),
                    Write(
                        "ep_total",
                        "column",
                        "conditional",
                        "fill-only, and skipped when the season reports zero episodes",
                    ),
                    Write(
                        "runtime_min",
                        "column",
                        "fill-only",
                        "the season's most common episode runtime, falling back to "
                        "the show's",
                    ),
                    Write(
                        "airing_status",
                        "column",
                        "fill-only",
                        "derived: a future air date is Not Yet Aired, an undated or "
                        "future episode is Airing",
                    ),
                    Write(
                        "cover_image_file",
                        "image",
                        "if-empty",
                        "the season poster, falling back to the show's",
                    ),
                ),
            ),
            SourceBlock(
                source="omdb",
                writes=(
                    Write(
                        "imdb_rating",
                        "column",
                        "overwrite",
                        "the season's own: the mean of its episodes' ratings from a "
                        "season lookup, or the show's when it has one season; "
                        "left as it is when neither applies",
                    ),
                    Write(
                        "imdb_series_rating",
                        "column",
                        "overwrite",
                        "the show's rating, every season of it alike",
                    ),
                ),
            ),
        ),
    ),
    Coverage(
        key="cartoon",
        keyed_by="imdb_id",
        combination="as-needed",
        requests_per_entry="up to 3 on the movie or episode path, 5 on the TV path",
        note=(
            "Every airing type. TV takes the season path, Movie the movie "
            "path; a Special, or any other type, is routed by what TMDB's Find "
            "returns: a movie takes the movie path, a show the season path, an "
            "episode the episode path (its air date, its runtime when TMDB has "
            "one, the show's poster, OMDb's rating for the episode)."
        ),
        sources=(
            SourceBlock(
                source="tmdb",
                writes=(
                    *_TMDB_GENRE_TAGS,
                    Write(
                        "release_date",
                        "column",
                        "fill-only",
                        "the film's release date, the season's air date, or the "
                        "episode's",
                    ),
                    Write(
                        "ep_total",
                        "column",
                        "conditional",
                        "TV path only, and skipped when the season reports zero "
                        "episodes",
                    ),
                    Write(
                        "airing_status",
                        "column",
                        "fill-only",
                        "derived on the movie and season paths; the episode path "
                        "writes none",
                    ),
                    Write(
                        "runtime_min",
                        "column",
                        "fill-only",
                        "the film's runtime, the season's most common episode "
                        "runtime (falling back to the show's), or the episode's",
                    ),
                    Write(
                        "cover_image_file",
                        "image",
                        "if-empty",
                        "the film's or season's poster; an episode takes its show's",
                    ),
                ),
            ),
            SourceBlock(
                source="omdb",
                writes=(
                    Write(
                        "imdb_rating",
                        "column",
                        "overwrite",
                        "the season's own: the mean of its episodes' ratings from a "
                        "season lookup, or the show's when it has one season; "
                        "left as it is when neither applies",
                    ),
                    Write(
                        "imdb_series_rating",
                        "column",
                        "overwrite",
                        "the show's rating, every season of it alike",
                    ),
                ),
            ),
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
            "A mal_link routes to Tenrai, which returns strictly more. Open "
            "Library covers only the books MAL does not have, and its stored "
            "work id names the entry's anchor book rather than the whole entry - "
            "which is why it writes so little. Replace routes the same way: "
            "a MAL-linked book is refetched from Tenrai and AniList, one linked "
            "only to Open Library is filled from Open Library, fill-only. "
            "AniList accompanies the Tenrai branch only - a book filled via "
            "Open Library never queries AniList. A credit name several people "
            "answer to is skipped with a warning."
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
                        "entirely when a date is already set",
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
                        "the authors call is skipped entirely when an author credit "
                        "already exists",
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
            "Fill-only throughout, and Fill Comic runs on its own: it is out of "
            "Fill All, and stops early when the hourly budget is gone. A "
            "credit name several people or publishers answer to is skipped "
            "with a warning, and the rest of the entry is still filled."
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
            "6 - the IGDB game, three Steam storefronts, one achievement "
            "call (skipped when steam_progress_sync is false) and one "
            "HowLongToBeat search; the Steam library is fetched once a run. "
            "Plus one IGDB slug lookup when the entry has an IGDB link and "
            "no id, one or two probes of Steam's image CDN when IGDB "
            "supplied no cover, and one more storefront call for the header "
            "image when the capsule is missing too. Fill skips the "
            "HowLongToBeat search for an entry whose link and three times "
            "are present or whose search missed (the first search in a "
            "process also reads the site's scripts and a token)"
        ),
        note=(
            "Two sources keyed on different columns: IGDB on igdb_id, Steam "
            "on steam_appid - supplied by IGDB's external_games, or read "
            "from a hand-typed steam_link, both written by IGDB rather than "
            "Steam itself. The tag writes go through the alias layer: IGDB "
            "speaks English and the vocabulary is Chinese, so every genre, "
            "theme, mode and platform is recorded against the game, and one "
            "no alias resolves waits on the Alias Review page, never stored "
            "raw. Steam never touches that layer: it writes "
            "columns and the Metacritic link, plus its library capsule as the "
            "cover when IGDB had none, and its landscape header image when the "
            "capsule is missing too. HowLongToBeat is searched by the game's "
            "Latin names for its page link and the three completion times. "
            "A failed fetch from any source, and a company IGDB names that "
            "matches no studio or publisher or several, is reported on the "
            "result."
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
                        "fill-only, and only when IGDB's parent game is already in "
                        "the database",
                    ),
                    Write(
                        "studio",
                        "credit",
                        "if-absent",
                        "IGDB's developer - a game's developer is its studio; "
                        "credited only when it matches exactly one existing "
                        "studio, else skipped with a warning",
                    ),
                    Write(
                        "publisher",
                        "credit",
                        "if-absent",
                        "as the studio: one existing publisher or a warning",
                    ),
                    Write("game_genre", "tag", "alias-tag", "IGDB's genres"),
                    Write("game_theme", "tag", "alias-tag", "IGDB's themes"),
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
                        "from IGDB's external_games; the appid and steam_link are "
                        "adopted as a pair, and only when the entry carries "
                        "neither - a hand-typed link with a still-blank appid is "
                        "never paired with IGDB's appid, which can name a "
                        "different app entirely",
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
                        "the critic metascore; Steam does not publish the user "
                        "score, so metacritic_user_score stays hand-typed; "
                        "Fill writes it only when empty",
                    ),
                    Write(
                        "price_original_us",
                        "column",
                        "fill-only",
                        "the undiscounted list price, not the launch price - a "
                        "permanent price cut is not chased",
                    ),
                    Write("price_original_jp", "column", "fill-only"),
                    Write("price_original_tw", "column", "fill-only"),
                    Write("achievements_total", "column", "fill-only"),
                    Write(
                        "hours_played",
                        "column",
                        "overwrite",
                        "from the Steam library, in hours; skipped entirely when "
                        "steam_progress_sync is false, and a zero never "
                        "overwrites a hand-typed figure; Fill writes it only "
                        "when empty",
                    ),
                    Write(
                        "achievements_earned",
                        "column",
                        "overwrite",
                        "same two guards as hours_played; an unknown count is "
                        "not a zero; Fill writes it only when empty",
                    ),
                    Write(
                        "cover_image_file",
                        "image",
                        "if-empty",
                        "the portrait library capsule, from Steam's image CDN, "
                        "tried only after IGDB's cover; then the storefront's "
                        "landscape header_image, the last resort for an app "
                        "whose capsule is not at the unhashed path",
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
            "h-comic has, all fill-only. Every run and the single-entry hook "
            "end in the h-comic sync, which clears the region's unused "
            "columns, and the gated label sync, which keeps the h-comic label "
            "on."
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
            "7 to 10 - one DLsite product, then as for a game: the IGDB game, "
            "three Steam storefronts, one achievement call (skipped when "
            "steam_progress_sync is false) and one HowLongToBeat search; "
            "plus one IGDB slug lookup when the entry has an IGDB link and no "
            "id, up to two Steam capsule checks, one more IGDB game request "
            "and one more Steam storefront call for the header image while "
            "the entry still has no cover"
        ),
        note=(
            "Game's fill, generalised over the table, with DLsite in front. "
            "DLsite is keyed on the product id in dlsite_link_jp, else "
            "dlsite_link_tw, and writes the release date, the circle or brand "
            "as the studio credit, and the cover; no genre. IGDB writes the "
            "studio credit and no tag at all - not the genre or theme, which "
            "are hand-entered gated vocabularies with no aliases, and not the "
            "publisher, mode or platform; Steam writes prices and achievements, not hours or a "
            "Metacritic score, which h_game has no column for. Every source "
            "is fill-only for the cover, and they run in the order DLsite, "
            "IGDB (cover held back), Steam, IGDB's cover, Steam's header - so "
            "the cover comes from DLsite, then Steam's library capsule, then "
            "IGDB, then Steam's landscape header image, and the "
            "release date and studio from DLsite before IGDB. The DLC parent "
            "is looked up among h-games only."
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
                        "of a commercial one",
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
                        "IGDB's developer; one existing studio or a warning",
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
                        "the last cover source, fetched only when neither DLsite "
                        "nor Steam supplied one",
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
                        "skipped when steam_progress_sync is false; an unknown "
                        "count is not a zero; Fill writes it only when empty",
                    ),
                    Write(
                        "cover_image_file",
                        "image",
                        "if-empty",
                        "the portrait library capsule (library_600x900_2x, then "
                        "1x), tried after DLsite and before IGDB; the "
                        "storefront's landscape header_image after IGDB, the "
                        "last resort for an app whose capsule is not at the "
                        "unhashed path",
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
            "the two reference links, all fill-only. anidb_id is still "
            "extracted from anidb_link, but nothing fetches from AniDB. Every "
            "run and the single-entry hook end in the hentai sync, which "
            "keeps the hentai label on."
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
                        "hentai takes airing status, release date, episode "
                        "count, cover and the two reference links from Tenrai "
                        "and nothing else",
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
        combination="single",
        requests_per_entry="1",
        note=(
            "MAL calls a studio a producer, and its URL is "
            "/anime/producer/<id>/<slug>, which needs its own id pattern. Strictly "
            "fill-only: a producer record carries no score or rank that drifts, so "
            "there is no Replace at all. It also runs inside the studio write "
            "request, so a failure never turns a save into a 500; the Autofill "
            "button reports it in its answer's autofill_warnings."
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
        ),
    ),
    Coverage(
        key="person-mal",
        keyed_by="mal_id",
        combination="single",
        requests_per_entry="1",
        note=(
            "Runs over every person with a MAL id, whatever role they hold - MAL "
            "serves seiyuu, directors and authors from one people endpoint. "
            "MAL's people URL is /people/<id>/<slug>, which needs its own id "
            "pattern. Strictly fill-only, with no Replace, and it runs before "
            "Person (TMDB), so MAL's values win. The names are written together "
            "or not at all: if the filled names would equal another person's, "
            "they are skipped and the photo and link still land. It runs on "
            "a create and from the Autofill button (and Modify's Save & "
            "Replace), never on a Modify save; a failure is reported in the "
            "Autofill answer's autofill_warnings."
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
            "A person's IMDb name page is /name/nm<digits>/; TMDB's Find resolves "
            "the nm id to a TMDB person, whose record is the second request. "
            "Runs after Person (MAL) and fills only what it left blank. Strictly "
            "fill-only, with no Replace. The English name obeys the same "
            "together-or-not-at-all collision check as MAL's names. It runs "
            "where Person (MAL) runs, after it."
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
            "MAL's character URL is /character/<id>/<slug>, which needs its own id "
            "pattern. Only the character row is filled: an identity has no MAL "
            "record of its own. Strictly fill-only, with no Replace, and no "
            "name-collision check - character names are not unique. It runs "
            "on a create and from the Autofill button (and Modify's Save & "
            "Replace), never on a Modify save; a failure is reported in the "
            "Autofill answer's autofill_warnings."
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
