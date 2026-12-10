"""
The closed vocabulary behind media_source.

Shaped like credit_roles.py: constants that code branches on live here, not in
system_option, so they cannot be renamed out from under the logic. The values
inside a category - Netflix, Bahamut, Wikipedia - are open vocabulary and do
live in system_option, managed on the admin Options page.
"""

# media_source.kind: where to watch, read or play the work; where to look it
# up; and, on a game or an h-game, its Guides and Notes.
SOURCE_KINDS: tuple[str, ...] = ("access", "reference", "guide")

# The `guide` kind, the media types that carry it, and the name it is shown
# under. A write of `sources` putting a guide row on any other type is refused
# (services.domain.sources.guide_sources_problem).
GUIDE_KIND = "guide"
GUIDE_SOURCE_TYPES: tuple[str, ...] = ("game", "h-game")
GUIDE_LABEL = "Guides and Notes"

# media_source.bucket
SOURCE_BUCKETS: tuple[str, ...] = ("main", "other", "restricted")

# The buckets whose rows carry a typed name instead of an option_id. These are
# the gated ones - see FIELD_GROUPS in app/services/rbac/field_groups.py.
FREE_FORM_BUCKETS: tuple[str, ...] = ("other", "restricted")

# system_option_usage.usage. A value with no usage rows serves both.
OPTION_USAGES: tuple[str, ...] = ("watch", "origin")

# system_option_alias.source and source_value.source. The external APIs whose
# values are recorded per entry and resolved back to a vocabulary value on the
# way in: IGDB for a game, MAL (through Tenrai) for anime, anime movie, manga
# and book, TMDB for movie, TV show and cartoon. Closed, because a source is
# asked for by name - each autofill records under its own - so a value not on
# this list can never be matched by anything and would sit in the table doing
# nothing.
ALIAS_SOURCES: tuple[str, ...] = ("igdb", "mal", "tmdb")

# system_option_alias.source only: an alias row naming no source in particular,
# matched for a value of any source. Never a source_value.source - nothing is
# fetched from "all". A row of the value's own source covering the media
# entry's type is the whole answer for that type; only where the source has
# none do the All rows apply (resolve_rows in app/services/domain/aliases.py).
ALL_SOURCE = "all"

# Every value system_option_alias.source may hold: All, then the sources.
ALIAS_ROW_SOURCES: tuple[str, ...] = (ALL_SOURCE,) + ALIAS_SOURCES

# The sources each alias category takes, in the order the alias editor offers
# them; the first is the editor's default. The game categories are IGDB's
# alone - only a game has them, and only IGDB fills a game. Genre Main and
# Genre Sub take every source but IGDB, which fills no type with those fields.
# Label is on every type, so every source may alias into it.
ALIAS_CATEGORY_SOURCES: dict[str, tuple[str, ...]] = {
    "Game Genre": ("igdb",),
    "Game Theme": ("igdb",),
    "Game Mode": ("igdb",),
    "Game Platform": ("igdb",),
    "Genre Main": (ALL_SOURCE, "mal", "tmdb"),
    "Genre Sub": (ALL_SOURCE, "mal", "tmdb"),
    "Label": (ALL_SOURCE, "igdb", "mal", "tmdb"),
}

# source_value.kind: which list of the source's record a value came from.
# MAL's genres and explicit genres are both "genre", its themes "theme"; IGDB
# has all four; TMDB has genres alone.
SOURCE_VALUE_KINDS: tuple[str, ...] = ("genre", "theme", "mode", "platform")

# The system_option categories that may carry alias rows at all.
#
# Deliberately a constant rather than an admin-editable setting. An alias is
# only useful where a pipeline actually asks for one, so opening a category to
# aliases means teaching a pipeline to read it, which is a code change by
# definition. Left open, an admin could alias a value into Song Type and watch
# it do nothing forever, with nothing anywhere to say why.
#
# The four game fields IGDB fills, and the three tag fields every mainstream
# type shares: MAL's and TMDB's genres and themes land in Genre Main on first
# review, and may be moved to Genre Sub or Label later. Combat Mode is the
# game category NOT here: PvE/PvP is a hand-made classification IGDB does not
# model, so it carries no aliases at all. Nothing gated is here either - a
# gated type's vocabulary is hand-entered and no source value is recorded for
# a gated entry.
#
# Game Platform is the odd one. Its values are brand names at two grains, a
# family and a console, and every console's IGDB name is an alias of both -
# "PlayStation 4" resolves to PlayStation and to PS4 - so its rows are
# many-to-many where the others are mostly one-to-one. game_vocabulary.py
# seeds them; editing them by hand is allowed, because a new console
# generation is exactly the case where waiting for a code change would be
# silly.
ALIAS_CATEGORIES: tuple[str, ...] = (
    "Game Genre",
    "Game Theme",
    "Game Mode",
    "Game Platform",
    "Genre Main",
    "Genre Sub",
    "Label",
)

# The categories a mode or a platform value may land in: their own and no
# other. A genre or theme value may land in any other alias category
# (alias_categories_for_kind).
KIND_ONLY_CATEGORIES: dict[str, tuple[str, ...]] = {
    "mode": ("Game Mode",),
    "platform": ("Game Platform",),
}


# The categories whose fields Fill reads before it asks a source for a media
# entry's genres (needs_source_values in app/services/domain/aliases.py): a
# game's four IGDB fields, and every other type's three. Label is on a game
# too, but a game's labels (3A, GOTY, indie) are hand-set rather than what
# IGDB returns, so they do not count there.
SOURCE_VALUE_FILL_CATEGORIES: tuple[str, ...] = ("Genre Main", "Genre Sub", "Label")
GAME_SOURCE_VALUE_FILL_CATEGORIES: tuple[str, ...] = (
    "Game Genre",
    "Game Theme",
    "Game Mode",
    "Game Platform",
)


def alias_categories_for_kind(kind: str) -> tuple[str, ...]:
    """The alias categories a source value of `kind` may resolve into."""
    if kind in KIND_ONLY_CATEGORIES:
        return KIND_ONLY_CATEGORIES[kind]
    reserved = {c for cats in KIND_ONLY_CATEGORIES.values() for c in cats}
    return tuple(c for c in ALIAS_CATEGORIES if c not in reserved)

# system_option categories.
PLATFORM_CATEGORY = "Platform"

# The system_option categories that may carry usage rows. Platform is the only
# category that feeds two pickers - media_source access rows (watch) and the
# original_source/exclusive_source tag fields (origin) - so it is the only one
# a usage can narrow. Anywhere else a usage would save and do nothing.
USAGE_CATEGORIES: tuple[str, ...] = (PLATFORM_CATEGORY,)
REFERENCE_CATEGORY = "Reference Source"
GUIDE_CATEGORY = "Guide Source"
SERIALIZATION_CATEGORY = "Serialization Platform"

# The one Platform value code branches on: Check derives a Bahamut row's
# `available` from its url the way it used to derive source_baha from
# baha_link. Every other platform is pure vocabulary.
BAHAMUT_VALUE = "動畫瘋"

# Reference Source values a pipeline writes rows for: the two links Tenrai
# returns, AniList's own page, and a game's two: SteamDB - which is alone in
# being derived from a column rather than fetched, since games.steam_appid is
# the whole of a SteamDB URL - and Metacritic, whose url rides on the Steam
# storefront answer.
OFFICIAL_SITE_VALUE = "Official site"
TWITTER_VALUE = "Twitter"
ANILIST_VALUE = "AniList"
STEAMDB_VALUE = "SteamDB"
METACRITIC_VALUE = "Metacritic"

_CATEGORY_BY_KIND: dict[str, str] = {
    "access": PLATFORM_CATEGORY,
    "reference": REFERENCE_CATEGORY,
    GUIDE_KIND: GUIDE_CATEGORY,
}


# The media types whose "where to read" is where the work is serialized: their
# main access rows draw from Serialization Platform - the vocabulary their
# serialization_platform tag field reads - rather than from Platform, which
# holds streaming services and no magazine.
SERIALIZATION_ACCESS_TYPES: tuple[str, ...] = ("manga", "book")


def category_for_kind(kind: str, media_type: str | None = None) -> str:
    """The system_option category a main row of this kind draws from."""
    if kind == "access" and media_type in SERIALIZATION_ACCESS_TYPES:
        return SERIALIZATION_CATEGORY
    return _CATEGORY_BY_KIND[kind]
