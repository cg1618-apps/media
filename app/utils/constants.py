from enum import Enum


class WatchStatus(str, Enum):
    MIGHT_WATCH = "Might Watch"
    PLAN_TO_WATCH = "Plan to Watch"
    WATCH_WHEN_AIRS = "Watch When Airs"
    # WATCH_WHEN_AIRS's spelling for the two film types, movie and anime
    # movie: a film is released, not aired. The other watching types never
    # hold it, and every grouping that counts one as planned counts both.
    WATCH_WHEN_RELEASED = "Watch When Released"
    ACTIVE_WATCHING = "Active Watching"
    PASSIVE_WATCHING = "Passive Watching"
    PAUSED = "Paused"
    COMPLETED = "Completed"
    COMPLETED_EXPLAINED = "Completed (解說)"
    TEMP_DROPPED = "Temp Dropped"
    DROPPED = "Dropped"
    WONT_WATCH = "Won't Watch"


class ReadStatus(str, Enum):
    MIGHT_READ = "Might Read"
    PLAN_TO_READ = "Plan to Read"
    ACTIVE_READING = "Active Reading"
    PASSIVE_READING = "Passive Reading"
    PAUSED = "Paused"
    COMPLETED = "Completed"
    COMPLETED_EXPLAINED = "Completed (解說)"
    TEMP_DROPPED = "Temp Dropped"
    DROPPED = "Dropped"
    WONT_READ = "Won't Read"


# "Completed (解說)" means the entry was finished through a summary/commentary
# video rather than the work itself. It still counts as completed everywhere the
# plain "Completed" status does, so both live behind these sets.
COMPLETED_WATCH_STATUSES = frozenset(
    {WatchStatus.COMPLETED, WatchStatus.COMPLETED_EXPLAINED}
)
COMPLETED_READ_STATUSES = frozenset(
    {ReadStatus.COMPLETED, ReadStatus.COMPLETED_EXPLAINED}
)


class PlayStatus(str, Enum):
    MIGHT_PLAY = "Might Play"
    PLAN_TO_PLAY = "Plan to Play"
    # The analogue of WatchStatus.WATCH_WHEN_AIRS, and more load-bearing here:
    # a pre-ordered or wishlisted unreleased title is a normal state in a
    # collection organised by purchasable.
    PLAY_WHEN_RELEASED = "Play When Released"
    ACTIVE_PLAYING = "Active Playing"
    PASSIVE_PLAYING = "Passive Playing"
    # Sandbox, live-service and roguelike titles: no playthrough to resume and
    # no finish to reach, so neither PAUSED (mid-playthrough, means to finish)
    # nor TEMP_DROPPED (walked away) fits. Depth of finish stays in
    # COMPLETION_LEVELS, which is why one status covers Minecraft, Valorant and
    # Slay the Spire - what differs between them is the game, not the state.
    PLAY_ANYTIME = "Play Anytime"
    PAUSED = "Paused"
    COMPLETED = "Completed"
    TEMP_DROPPED = "Temp Dropped"
    DROPPED = "Dropped"
    WONT_PLAY = "Won't Play"


# There is no games analogue of "Completed (解說)", so this holds one value.
# Declared anyway, so it reads beside COMPLETED_WATCH_STATUSES and so a second
# completed-ish status later is a one-line change rather than a new concept.
COMPLETED_PLAY_STATUSES = frozenset({PlayStatus.COMPLETED})


class AiringStatus(str, Enum):
    NOT_YET_AIRED = "Not Yet Aired"
    AIRING = "Airing"
    FINISHED_AIRING = "Finished Airing"
    CANCELED = "Canceled"


# movies.release_status and anime_movies.release_status. A film is released
# once, so it has no Airing; the airing types keep AiringStatus.
FILM_RELEASE_STATUSES: tuple[str, ...] = ("Not Released", "Released", "Canceled")
FILM_RELEASE_STATUS_DEFAULT = "Not Released"

# The two film types, which carry release_status and Watch When Released
# where the other watching types carry airing_status and Watch When Airs.
FILM_MEDIA_TYPES: tuple[str, ...] = ("movie", "anime-movie")

# anime_movies.release_type. An ONA streams on one date everywhere, so it has
# one release date, held in both release_date_jp and release_date_tw; a
# Cinema release keeps the two apart, and so does Other - a film MAL types as
# anything but Movie or ONA (a TV special, an OVA, a music video).
ANIME_MOVIE_RELEASE_TYPES: tuple[str, ...] = ("Cinema", "ONA", "Other")
ANIME_MOVIE_RELEASE_TYPE_DEFAULT = "Cinema"
ANIME_MOVIE_ONA = "ONA"


class AnimeAiringType(str, Enum):
    TV = "TV"
    ONA = "ONA"
    OVA = "OVA"
    OAD = "OAD"
    SPECIAL = "Special"
    MOVIE = "Movie"


class FranchiseType(str, Enum):
    MOVIE = "Movie"
    TV = "TV"
    CARTOON = "Cartoon"
    COMIC = "Comic"
    # The anime franchise type: an anime auto-creates its franchise as Anime.
    ANIME = "Anime"
    # The anime movie franchise type: an anime movie auto-creates its
    # franchise as Anime Movie.
    ANIME_MOVIE = "Anime Movie"
    # The manga franchise type: a manga auto-creates its franchise as Manga.
    # Anime and Manga together are the AniManga group, which the statistics
    # and the favourite grid count as one (ANIMANGA_FRANCHISE_TYPES in
    # frontend/src/config/fieldOptions.js); it is not a franchise type.
    MANGA = "Manga"
    BOOK = "Book"
    GAME = "Game"
    # The franchise type of the adult comics type. An h-comic only ever sits
    # in a franchise of the restricted family (FRANCHISE_FAMILY_FOR_TYPE
    # below), and every franchise of this type carries the `h-comic` content
    # label - see app/services/domain/h_comic.py.
    H_COMIC = "H-Comic"
    # The franchise type of adult anime. A hentai only ever sits in a
    # franchise of the restricted family (FRANCHISE_FAMILY_FOR_TYPE below),
    # and every franchise of this type carries the `hentai` content label.
    HENTAI = "Hentai"
    # The franchise type of the adult games type, of the restricted family
    # (FRANCHISE_FAMILY_FOR_TYPE below) - see app/services/domain/h_game.py.
    H_GAME = "H-Game"


# ---------------------------------------------------------------------------
# Tier 1 closed enums that had no Python home. Values are copied verbatim from
# frontend/src/config/fieldOptions.js and weekdays.js, which were the source
# until app/routers/constants.py took over. Do not "fix" a value here: several
# differ from docs/options.md, and reconciling them is deliberately out of
# scope for the options redesign.
# ---------------------------------------------------------------------------

MY_RATINGS: tuple[str, ...] = ("S", "A+", "A", "B", "C", "D", "E", "F")

# A character's (and a character identity's) gender. NULL means not set; it
# is not a sixth value. Enforced by the character schemas, and by the Sheets
# Pull through app/utils/entity_vocab.py.
GENDERS: tuple[str, ...] = ("男", "女", "中性/無性", "雙性混和", "其他")

# A person's gender - seiyuu included - is narrower: 男, 女 or NULL. The
# other three values describe characters, not the people credited on an
# entry. Studios and publishers have no gender at all.
PERSON_GENDERS: tuple[str, ...] = ("男", "女")

FRANCHISE_EXPECTATIONS: tuple[str, ...] = ("Highest", "High", "Medium", "Low")

# Formerly the "Main / Spinoff" system option category.
IS_MAIN: tuple[str, ...] = ("本傳", "外傳", "前傳", "後傳", "總集篇")

MOVIE_TYPES: tuple[str, ...] = ("Reality", "Animation")

# Formerly the "Region (TV Show)" / "Region (Manga)" option categories.
TV_REGIONS: tuple[str, ...] = ("歐美劇", "韓劇", "日劇", "陸劇", "台劇", "動畫")
MANGA_REGIONS: tuple[str, ...] = ("日漫", "韓漫", "國漫", "台漫", "其他")
# Named in Chinese (b1o2okregion3 renamed the English codes in the data).
BOOK_REGIONS: tuple[str, ...] = ("歐美", "日本", "中國", "韓國", "台灣")

# A book's `type`. The three kinds of novel and 短篇集 are what the statistics
# count as their Novel section; a guide or setting book, and 其他, are books
# that are not novels.
BOOK_TYPES: tuple[str, ...] = ("小說", "輕小說", "網路小說", "短篇集", "指南/設定集", "其他")

# Unit kinds a book can hold. A plain map rather than a system_option
# category: code branches on these (which kinds the editor offers, which
# counter pair the tracker renders), and docs/options.md reserves
# system_option for values nothing branches on.
BOOK_UNIT_KINDS = ("volume", "arc", "story", "chapter")

BOOK_UNIT_KINDS_BY_TYPE = {
    "輕小說": ("volume",),
    "小說": ("volume",),
    "網路小說": ("arc",),
    "短篇集": ("volume", "story", "chapter"),
    "指南/設定集": ("volume", "story", "chapter"),
    "其他": ("volume", "story", "chapter"),
}

# Types that count volumes and nothing else: chapter and arc columns are not
# merely empty on them, they are meaningless. Derived from the map above so the
# two cannot drift - a type that may only hold volume rows may only count
# volumes. derive_book_catalog() clears the other columns for these types.
BOOK_VOLUME_ONLY_TYPES: tuple[str, ...] = tuple(
    t for t, kinds in BOOK_UNIT_KINDS_BY_TYPE.items() if kinds == ("volume",)
)

# Prefix used when a unit has no unit_key of its own.
BOOK_UNIT_KEY_PREFIX = {
    "volume": "Vol",
    "arc": "Arc",
    "story": "Story",
    "chapter": "Ch",
}

COMIC_TYPES: tuple[str, ...] = ("Ongoing", "Limited", "One-Shot", "Annual")

# Comic's serialization statuses. Manga does not use this list any more: it
# shares book's, below.
MANGA_SERIALIZATION_STATUSES: tuple[str, ...] = ("連載中", "停更", "腰斬", "完結")
# H-comic's: comic's with 未出 in front, the status MAL's "Not yet published"
# maps to.
H_COMIC_SERIALIZATION_STATUSES: tuple[str, ...] = ("未出", *MANGA_SERIALIZATION_STATUSES)
# Book's and manga's, in the order a run moves through them. The forms and the
# library filters both read it in this order.
BOOK_SERIALIZATION_STATUSES: tuple[str, ...] = (
    "未出",
    "連載中",
    "連載中 (不穩定)",
    "連載中 (有生之年)",
    "停更",
    "可能更多",
    "完結",
    "腰斬",
)

CARTOON_AIRING_TYPES: tuple[str, ...] = ("TV", "Movie", "Special")

# tv_shows.airing_type. TV is the default: an ordinary season of a show.
TV_SHOW_AIRING_TYPES: tuple[str, ...] = ("TV", "Special")

WEEKDAYS: tuple[str, ...] = (
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday",
)

# How far tracking one song has got. The note registry's song lists
# (app/utils/note_sections.py) read this tuple rather than restating it.
# "No Full Version" is a song whose full-length cut has not been released, so
# it cannot reach "Done" yet and has to be looked at again later.
MUSIC_STATUSES: tuple[str, ...] = ("Need", "Pending", "No Full Version", "Done")
# How far tracking a whole song list of one anime has got - its OPs, its EDs,
# its insert songs, its OST - held by the `music_status` note rows. A separate
# vocabulary from MUSIC_STATUSES because it answers about the list, not one
# song: "All Done" (every song there is) is not the same claim as "Done", and
# "Not Done" (nothing started) is what every new anime begins on. "No Full
# Version" is a list held up by a song whose full-length cut is not out yet.
MUSIC_TYPE_STATUSES: tuple[str, ...] = (
    "All Done",
    "Done",
    "Need",
    "Pending",
    "No Full Version",
    "Not Done",
)
MUSIC_TYPE_STATUS_DEFAULT = "Not Done"

# ---------------------------------------------------------------------------
# The franchise types in the order the dropdowns show them, and the anime
# airing types with the trailing "Other" AnimeAiringType lacks. The
# /api/constants endpoint serves these tuples rather than the enums (Ruling
# R10 of the options redesign); backend logic keeps using the enums.
# FRANCHISE_TYPES holds exactly the twelve FranchiseType values - a type
# outside them is refused on every write (hierarchy.check_franchise_types).
FRANCHISE_TYPES: tuple[str, ...] = (
    "Anime",
    "Manga",
    "Anime Movie",
    "TV",
    "Movie",
    "Cartoon",
    "Comic",
    "Book",
    "Game",
    "H-Comic",
    "Hentai",
    "H-Game",
)

# Franchise FAMILIES: which franchise types may share one franchise, and which
# franchise an entry may sit in. A type not listed here is MAINSTREAM_FAMILY.
# A franchise whose types span two families is refused, and an entry sits only
# in a franchise of its own family - matched by name or named by id
# (app/services/domain/hierarchy.py). Keyed on the franchise type, so a gated
# media type joins by naming its franchise type here. The three restricted
# franchise types are one family, so an h-comic and its hentai adaptation share
# a franchise the way a manga and its anime do, and one doujin franchise can
# hold fan-made h-comics, hentai and h-games together.
RESTRICTED_FAMILY = "restricted"
FRANCHISE_FAMILY_FOR_TYPE: dict[str, str] = {
    "H-Comic": RESTRICTED_FAMILY,
    "Hentai": RESTRICTED_FAMILY,
    "H-Game": RESTRICTED_FAMILY,
}
MAINSTREAM_FAMILY = "mainstream"

ANIME_AIRING_TYPES: tuple[str, ...] = (
    "TV",
    "Movie",
    "ONA",
    "OVA",
    "OAD",
    "Special",
    "Other",
)


GAME_TYPES: tuple[str, ...] = ("Base Game", "DLC", "Expansion", "Bundle")

# games.is_main and h_game.is_main: whether this entry is the main release or a
# remake or remaster of one. The game types' own vocabulary, not IS_MAIN - the
# 本傳 / 外傳 question the other types answer is not the one a game asks. Like
# game_type it is a plain label: nothing derives it from, or syncs it to, the
# remake / remaster relation kinds.
GAME_IS_MAIN: tuple[str, ...] = ("Main", "Remake", "Remaster")

# anime.original_or_remake: whether the entry is the original work or a remake
# of one. A column of its own rather than a reading of is_main, which already
# answers 本傳 / 外傳 / 前傳 / 後傳 / 總集篇 for anime. Never empty: the first
# value is the column's default, so a row that says nothing is the original.
# Anime only - anime movies and the other types do not carry it. Like
# GAME_IS_MAIN it is a plain label, with no tie to the `remake` relation kind.
ANIME_ORIGINAL_OR_REMAKE: tuple[str, ...] = ("Original", "Remake")

# How deep a finish went. Deliberately a ladder of content depth only: whether
# every ending was seen, every achievement earned and every collectible found
# (games.all_endings / all_achievements / all_collected, which carry
# GAME_COMPLETION_FLAGS and GAME_ACHIEVEMENT_FLAGS below) and how many achievements were earned
# (games.achievements_*) are separate axes, because they move independently of
# this one. Speedrun and glitch categories are out of scope.
COMPLETION_LEVELS: tuple[str, ...] = (
    "Main Story",
    "Main + Extras",
    "Post-game",
    "Completionist",
)

# The completion axes - games.all_endings / all_collected, h_game.all_endings
# / all_cg. NULL is the fourth state and stays out of the vocabulary: it means
# "not recorded yet", which is what an unanswered question looks like.
# "Inapplicable" is the answer itself - the game ships no endings, hides no
# collectibles - and is why these are not booleans.
#
# games.steam_progress_sync is NOT one of these. It reads as a boolean lock on
# Steam writes (autofill.py tests it with `is False`) and keeps its own shape.
GAME_COMPLETION_FLAGS: tuple[str, ...] = ("Yes", "No", "Inapplicable")

# games.all_achievements, which answers one question more than the axes above:
# whether the hidden achievements were earned too. "Fully" is every
# achievement including the hidden ones, "Yes" every one except them. "No",
# "Inapplicable" (the game publishes no achievements) and NULL ("not recorded
# yet") mean what they mean on GAME_COMPLETION_FLAGS. h_game has no
# all_achievements column.
GAME_ACHIEVEMENT_FLAGS: tuple[str, ...] = ("Fully", "Yes", "No", "Inapplicable")

# A lifecycle ladder, ordered from "does not exist yet" to "over". "Released"
# is out and static; "Ongoing" is out and still receiving content or running
# servers, and it is the one that later becomes "Discontinued" (關服: servers
# shut down, or support and sales ended). "Cancelled" is death before release,
# "Discontinued" death after it.
GAME_RELEASE_STATUSES: tuple[str, ...] = (
    "Unreleased",
    "Early Access",
    "Released",
    "Ongoing",
    "Discontinued",
    "Cancelled",
)

GAME_STOREFRONTS: tuple[str, ...] = (
    "Steam",
    "Nintendo eShop",
    "PlayStation Store",
    "Xbox Store",
    "GOG",
    "Epic Games Store",
    "Physical Store",
    "Other",
)
# Whether I have the game, not how I got it: a copy claimed for nothing is
# Owned, and "Free" is its acquisition (GAME_ACQUISITION_KINDS).
GAME_OWNERSHIP_KINDS: tuple[str, ...] = (
    "Owned",
    "Wishlist",
    "Subscription",
    "Not Owned",
)
# "Key Card" is a boxed copy that holds only a download code - physical in
# the hand, digital in what it delivers, so it is neither of the other two.
GAME_COPY_FORMATS: tuple[str, ...] = ("Digital", "Physical", "Key Card")
GAME_ACQUISITION_KINDS: tuple[str, ...] = (
    "Bought",
    "Gifted",
    "Free",
    "Bundled",
    "Subscription",
)
# The currencies a copy's price_paid and sell_price are recorded in. The three
# the game list prices use lead it.
PRICE_CURRENCIES: tuple[str, ...] = ("USD", "JPY", "TWD", "EUR", "GBP", "KRW", "CNY")


# ---------------------------------------------------------------------------
# h-comic. One type with two variants keyed on `region`, the same pattern as
# book's `type`: the columns a region does not use are cleared on every write
# path (H_COMIC_REGION_CLEARS in app/services/domain/h_comic.py), not merely
# hidden by the form.
# ---------------------------------------------------------------------------

H_COMIC_REGIONS: tuple[str, ...] = ("JP", "KR")
H_COMIC_REGION_JP = "JP"
H_COMIC_REGION_KR = "KR"

# 原版 is an original work, 同人 a derivative one. JP only.
H_COMIC_ORIGINALITY: tuple[str, ...] = ("原版", "同人")
# hentai.originality reuses it.

# Hand-set, JP only. Whether the work has been adapted into a hentai entry.
H_COMIC_ANIMATION_STATUSES: tuple[str, ...] = (
    "Not Animated",
    "Announced",
    "Animated",
)

# How useful a work was to the reader - h-comic, h-game and hentai. PERSONAL - it lives on
# user_media_list beside my_rating, not on the entry - and it is also the
# vocabulary of the highlight rows' `status` dropdown.
H_COMIC_USEFULNESS: tuple[str, ...] = ("非常實用", "實用", "特定情況實用", "不實用")


# ---------------------------------------------------------------------------
# hentai. Adult anime, one entry per episode. Its originality reuses
# H_COMIC_ORIGINALITY, its usefulness H_COMIC_USEFULNESS, and its airing
# status AiringStatus.
# ---------------------------------------------------------------------------

# What the episode is adapted from, or Original. MAL records no source
# material for a hentai, so nothing fills it: it is always hand-set.
HENTAI_SOURCE_MATERIALS: tuple[str, ...] = ("Original", "Manga", "Novel", "Game")


# ---------------------------------------------------------------------------
# h-game. Fixed vocabularies rather than system options: they are closed, and
# the write schemas, the tracker PATCH hook and the Sheets parser all check
# them (app/services/domain/h_game.py). The multi-choice ones are stored as
# JSONB lists kept in the order given here.
# ---------------------------------------------------------------------------

# How the game is played. Single choice.
H_GAME_PLAYSTYLES: tuple[str, ...] = ("ADV", "VN", "RPG", "SLG", "ACT", "Other")

# Whether it can be played in Chinese: officially, in a Chinese edition the
# developer did not make, through a fan patch, or not at all. Single choice.
H_GAME_LANGUAGE_AVAILABILITY: tuple[str, ...] = ("官方中文", "非官方中文", "中文補丁", "無中文")

# Which parts of the game carry a sound: dialogue_audio (voiced) and
# sound_effect both answer over this list. Multi-choice.
H_GAME_AUDIO_AVAILABILITY: tuple[str, ...] = ("一般對話", "H場景")

# H 演出形式 - how the H scenes are presented, from a still picture to scenes
# the player acts on directly. Multi-choice. "null" and "unknown" are answers
# the owner picks, stored as the strings; they are not the column's NULL.
H_GAME_H_PRESENTATIONS: tuple[str, ...] = ("靜態", "動態", "間接互動", "直接互動", "null", "unknown")

# H 演出 art style - what the H scenes look like, recorded beside
# H_GAME_ART_STYLES, which is the whole game's look. Multi-choice, with
# "null" and "unknown" as on H_GAME_H_PRESENTATIONS.
H_GAME_H_ART_STYLES: tuple[str, ...] = (
    "2D",
    "Live2D",
    "2.5D",
    "3D模型",
    "Pixel",
    "Live-action-like",
    "Live-action",
    "null",
    "unknown",
)

# What the game looks like - independent of H_GAME_H_PRESENTATIONS, which is
# how the H scenes are delivered. Multi-choice.
H_GAME_ART_STYLES: tuple[str, ...] = (
    "2D",
    "2.5D",
    "3D",
    "Pixel",
    "Live2D",
    "Live-action-like",
    "Live-action",
)

# Where it is sold. Multi-choice, hand-set, never filled from IGDB - not
# Game's game_platform tag field, which names hardware.
H_GAME_PLATFORMS: tuple[str, ...] = ("Steam", "DLsite", "Nintendo", "Other")


# Requests and reports (app/services/domain/requests.py). What a member files:
# a missing entry, wrong data, incomplete data, a bug in the site, anything
# else. CHECK-constrained on user_request.kind, so a value added here needs a
# migration too.
REQUEST_KINDS: tuple[str, ...] = (
    "new_entry",
    "data_error",
    "incomplete_data",
    "bug",
    "other",
)

# A request is open until a handler marks it done or declined; a handler may
# set it back to open. Only open requests count against a member's limit, and
# only an open request may be edited by its author. CHECK-constrained on
# user_request.status.
REQUEST_STATUS_OPEN = "open"
REQUEST_STATUS_DONE = "done"
REQUEST_STATUS_DECLINED = "declined"
REQUEST_STATUSES: tuple[str, ...] = (
    REQUEST_STATUS_OPEN,
    REQUEST_STATUS_DONE,
    REQUEST_STATUS_DECLINED,
)
