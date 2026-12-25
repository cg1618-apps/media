"""
The vocabulary of `media_credit.role`, `media_tag.field` and `character_tag.field`.

Deliberately shaped like app/utils/relation_kinds.py and MEDIA_TABLES in
app/utils/media_resolver.py: a frozen dataclass per entry, a dict keyed by the
value stored in the column, and a tuple of keys for validation.

ONE vocabulary. `media_credit.role` and `person_role.role` store the same
person keys plus the two company keys, `studio` and `publisher`; the key a
credit stores IS the person role it implies. Before the collapse these were two
lists that disagreed - 原作 and 作画 were separate credit keys sharing one
`manga_author` dropdown, while `book_author` and `comic_writer` were separate
person roles meaning the same thing.

Publishers used to be a `system_option` vocabulary rather than an entity. They
are now the `publisher` table (app/models/staff.py), reached through the
`publisher` credit role below, so `CreditRole.target` is a THREE-value axis.
That role covers all six types that credit a publisher. The `publisher_tw` and
`comic_publisher` TagFields that used to hold the anime, manga, book and comic
rows are gone: the migration moved those rows onto `media_credit` and deleted
both vocabularies. Only the sheet headers survive them, through
LEGACY_SHEET_COLUMN below.

One person role, `seiyuu`, has credits that are NOT stored in `media_credit`:
see `CreditRole.credited_via` below. Another, `cosplayer`, is credited on no
media type at all: a person is filed under it and nothing else.

What varies by media type is the LABEL, not the key: `author` reads 原作 on a
manga, Author on a book and Writer on a comic. credit_label() owns that.

Scope is the media type. `person_role.scope` holds a hyphenated media-type key,
or NULL for a person who holds the role in no media type yet. A role's legal
scopes are its `media_types` plus its `extra_scopes`: the types it is credited
on, and the types a person may be filed under before any entry of that type
carries the credit. The old anime/non_anime split and the director_scope_for()
that derived it are gone.
"""

from dataclasses import dataclass

from app.utils.note_sections import NOTE_OPTION_CATEGORIES, NOTE_SECTIONS, NOTE_TAG_CATEGORIES
from app.utils.source_fields import (
    GUIDE_CATEGORY,
    GUIDE_SOURCE_TYPES,
    PLATFORM_CATEGORY,
    REFERENCE_CATEGORY,
    SERIALIZATION_CATEGORY,
)


@dataclass(frozen=True)
class CreditRole:
    """One role a person, studio or publisher can be credited in."""

    # Value stored in media_credit.role AND, for people, person_role.role.
    key: str
    # Human label, used wherever the media type does not override it below.
    label: str
    # Which entity table the credit points at: "person", "studio" or
    # "publisher".
    target: str
    # Media type keys (hyphenated, from MEDIA_TABLES) whose entries carry this
    # credit: the entry forms, /api/credits and the sheet link columns all
    # walk it (credit_roles_for). For a person role these are legal
    # person_role.scope values too, because the scope IS the media type.
    media_types: tuple[str, ...]
    # Where this role's credits are STORED. "media_credit" for every role
    # whose rows live there; "character_casting" for seiyuu, whose casting is
    # a character-first fact - who voiced WHOM - and so cannot be a flat
    # person->entry link. See the design spec's Decision A and B.
    credited_via: str = "media_credit"
    # Further legal person_role.scope values that are NOT credit fields: a
    # person may be filed as a movie's composer before any movie carries a
    # composer credit. Kept apart from media_types so that adding one gives
    # no entry form a new field and no sheet tab a new column.
    extra_scopes: tuple[str, ...] = ()
    # Whether a person must hold this role in some media type. Set on a role
    # whose only scopes are gated types: an unscoped row names no type, so
    # it would hide from nobody, and a session that cannot see the type would
    # be shown that the role exists.
    scope_required: bool = False


CREDIT_ROLES: dict[str, CreditRole] = {
    # A game's developer IS its studio: one company that made the work, the
    # same fact the anime role records. A separate `developer` key would split
    # one studio's anime and game credits across two vocabularies.
    # h-game's only credit (its developer), filled from IGDB as game's is.
    "studio": CreditRole(
        "studio", "Studio", "studio", ("anime", "anime-movie", "game", "h-game", "hentai")
    ),
    # One role for every company that puts a work in front of a reader: a
    # games publisher, a TW licensor, a comic's original publisher. The LABEL
    # varies by media type (see _LABEL_OVERRIDES) but the vocabulary does not,
    # so one company's game and manga credits stay on one entity.
    "publisher": CreditRole(
        "publisher", "Publisher", "publisher",
        ("anime", "anime-movie", "manga", "book", "comic", "game"),
    ),
    # The extra_scopes on director, producer and composer file a person under
    # a type whose entries carry no such credit field yet.
    "director": CreditRole(
        "director", "Director", "person",
        ("anime", "anime-movie", "movie", "game", "hentai"),
        extra_scopes=("tv-show", "cartoon"),
    ),
    "producer": CreditRole(
        "producer", "Producer", "person", ("anime",),
        extra_scopes=("anime-movie", "movie", "tv-show", "cartoon"),
    ),
    "composer": CreditRole(
        "composer", "Music / Composer", "person", ("anime", "game"),
        extra_scopes=("anime-movie", "movie", "tv-show", "cartoon"),
    ),
    # hentai beside h-comic: a hentai and the h-comic it adapts name the same
    # writer, so that person's page lists both. Reads Author on both - no
    # override below - unlike manga's 原作 and comic's Writer.
    "author": CreditRole(
        "author", "Author", "person", ("manga", "book", "comic", "h-comic", "hentai")
    ),
    "illustrator": CreditRole(
        "illustrator", "Illustrator", "person",
        ("manga", "book", "comic", "h-comic"),
    ),
    # The circle an h-comic comes out of. Studio-like as an idea, an author as
    # a schema: a `person` row, so a club and its artists live in one table
    # and person_membership can link them. Its only scope is the gated type,
    # which is what hides a club created before its first credit.
    "club": CreditRole(
        "club", "Club", "person", ("h-comic",), scope_required=True
    ),
    # Stored in character_casting, NOT media_credit: a seiyuu reaches an anime
    # through the character they voice. credit_roles_for() filters this out for
    # exactly that reason.
    "seiyuu": CreditRole(
        "seiyuu", "Seiyuu 聲優", "person", ("anime", "anime-movie", "hentai", "game"),
        credited_via="character_casting",
    ),
    # A person filed as a cosplayer, credited on NO media type: no entry form
    # carries the field and no sheet tab the column, and its only legal scope
    # is none (person_role.scope NULL). An empty scope list is not "every
    # scope hidden" (gated_types.only_for), so the role hides from nobody,
    # which is right for a role naming no gated type.
    "cosplayer": CreditRole("cosplayer", "Cosplayer", "person", ()),
}

CREDIT_ROLE_KEYS: tuple[str, ...] = tuple(CREDIT_ROLES.keys())

PERSON_ROLES: tuple[str, ...] = tuple(
    key for key, role in CREDIT_ROLES.items() if role.target == "person"
)

# Labels that differ by media type. One person type, three reader-facing words:
# the same `author` is 原作 on a manga, Author on a book and Writer on a
# comic. 作畫 is the traditional form, matching the site's other Traditional
# Chinese labels; the pre-collapse label carried the Japanese 作画.
# Anything absent falls back to CreditRole.label.
_LABEL_OVERRIDES: dict[tuple[str, str], str] = {
    ("author", "manga"): "原作",
    ("illustrator", "manga"): "作畫",
    ("author", "comic"): "Writer",
    ("illustrator", "comic"): "Artist",
    ("illustrator", "h-comic"): "繪師",
    # One role, six reader-facing words. 台灣代理商 and 台灣出版社 both name a
    # TAIWANESE licensor; a comic's publisher is Marvel - the work's original
    # publisher, not a TW party - so it reads 出版商 without the 台灣. 發行商
    # is the word for a games publisher. The role's own label, "Publisher",
    # is never rendered; it survives for admin tooling holding no media type.
    ("publisher", "anime"): "台灣代理商",
    ("publisher", "anime-movie"): "台灣代理商",
    ("publisher", "manga"): "台灣出版社",
    ("publisher", "book"): "台灣出版社",
    ("publisher", "comic"): "出版商",
    ("publisher", "game"): "發行商",
}


# Credits that a person's page shows as ONE group when the person holds both
# on the same entry: a manga drawn by its own writer is listed once, under
# 原作&作畫, rather than once under 原作 and again under 作畫. Keyed by media
# type; the value is the roles, in label order, and the group's label.
COMBINED_CREDIT_GROUPS: dict[str, tuple[tuple[str, ...], str]] = {
    "manga": (("author", "illustrator"), "原作&作畫"),
}


def credit_label(role: str, media_type: str) -> str:
    """What this credit is called on this media type."""
    return _LABEL_OVERRIDES.get((role, media_type)) or CREDIT_ROLES[role].label


def legal_scopes(role: str) -> tuple[str, ...]:
    """
    The media types a person may hold this role in: the types credited with
    it, then its extra scopes. A person may also hold a role in no scope at
    all (person_role.scope NULL), which no scope list names.
    """
    credit_role = CREDIT_ROLES[role]
    return credit_role.media_types + credit_role.extra_scopes


@dataclass(frozen=True)
class TagField:
    """One vocabulary-backed field on a media entry."""

    # Value stored in media_tag.field.
    key: str
    label: str
    # system_option.category the values are drawn from.
    category: str
    media_types: tuple[str, ...]


# The eight mainstream types that carry Genre Main and Genre Sub. Game is the
# ninth ungated type and is left out on purpose: its genres come from IGDB
# into the separate Game Genre vocabulary below. One vocabulary serves all
# eight, so a value such as 奇幻 is one row however many types use it; which
# types a value is OFFERED on is its system_option_scope rows, not this tuple.
GENRE_MEDIA_TYPES: tuple[str, ...] = (
    "anime", "anime-movie", "movie", "tv-show", "cartoon", "manga", "book",
    "comic",
)

TAG_FIELDS: dict[str, TagField] = {
    # Only anime has a LEGACY_SHEET_COLUMN entry for these two, and it names
    # the field's own key; on the other seven types the header is the key
    # through sheet_column_for's fallback.
    "genre_main": TagField(
        "genre_main", "Genre Main", "Genre Main", GENRE_MEDIA_TYPES
    ),
    "genre_sub": TagField("genre_sub", "Genre Sub", "Genre Sub", GENRE_MEDIA_TYPES),
    # Viewing-experience tags (會跳OP, 很多福利, ...), on every type that
    # carries the genres plus game. No legacy column ever held these, so no
    # LEGACY_SHEET_COLUMN entry: the sheet header is the key. The gated types
    # carry none of the three.
    "label": TagField(
        "label", "Label", "Label", GENRE_MEDIA_TYPES + ("game",)
    ),
    # Where a work FIRST appeared. Multi-value: a film can open in cinemas and
    # on a streaming service the same day.
    "original_source": TagField(
        "original_source", "Original Source", PLATFORM_CATEGORY,
        ("tv-show", "cartoon", "movie", "h-comic"),
    ),
    # Which platform carries a work EXCLUSIVELY. Blank means not exclusive,
    # which is a fact about the work, not a missing value. Single-valued: you
    # cannot be exclusive to two platforms.
    "exclusive_source": TagField(
        "exclusive_source", "Exclusive Source", PLATFORM_CATEGORY,
        ("anime", "anime-movie"),
    ),
    # Manga's real `serialization_platform` column was dropped in Task 11, in
    # the same migration that backfilled its values into media_tag - so this
    # field can now safely cover both media types.
    "serialization_platform": TagField(
        "serialization_platform", "Serialization Platform",
        SERIALIZATION_CATEGORY, ("manga", "book"),
    ),
    "comic_imprint": TagField(
        "comic_imprint", "Imprint", "Comic Imprint", ("comic",)
    ),
    "comic_continuity": TagField(
        "comic_continuity", "Continuity", "Comic Continuity", ("comic",)
    ),
    "comic_era": TagField("comic_era", "Era", "Comic Era", ("comic",)),
    "comic_event": TagField("comic_event", "Events", "Comic Event", ("comic",)),
    # The five game vocabularies. Genre, theme, mode and platform mirror
    # IGDB's own fields, which is why each has a system_option_alias row
    # rather than an English value; combat mode (PvE/PvP) is not an IGDB field
    # and is hand-entered. All five serve game alone: h-game's genre and theme
    # are the gated h_game_genre and h_game_theme below, so no gated entry
    # shares a value - or a usage count, or a picker - with an ungated one.
    "game_genre": TagField("game_genre", "Genre", "Game Genre", ("game",)),
    "game_theme": TagField("game_theme", "Theme", "Game Theme", ("game",)),
    "game_mode": TagField("game_mode", "Mode", "Game Mode", ("game",)),
    # The one platform family a game is exclusive to - Nintendo, PlayStation,
    # Xbox, PC or Mobile (game_vocabulary.EXCLUSIVE_PLATFORMS). A game's own
    # field rather than anime's exclusive_source: that one draws from the
    # streaming Platform vocabulary and must match a main access row, and a
    # game has no access rows. Blank means not exclusive. Single-valued.
    "exclusive_platform": TagField(
        "exclusive_platform", "Exclusive Source", "Exclusive Platform", ("game",)
    ),
    "combat_mode": TagField(
        "combat_mode", "Combat Mode", "Combat Mode", ("game",)
    ),
    # WHICH platform the game is on. Not a media_source access row: a game
    # carries no availability tristate and no per-platform link, and where a
    # copy was bought is game_copy.
    "game_platform": TagField(
        "game_platform", "Platform", "Game Platform", ("game",)
    ),
    # h-game's genre and theme: gated vocabularies of their own, separate
    # from game's Game Genre and Game Theme. They serve h-game alone, so every
    # value is hidden from a session that cannot see h-game
    # (gated_tag_categories), and they carry no aliases - a gated type's
    # vocabulary is hand-entered, so IGDB fills neither and no source value
    # ever creates one. Their sheet header is the key; Pull also reads the
    # game_genre and game_theme headers of an older sheet
    # (OLDER_SHEET_HEADERS).
    "h_game_genre": TagField("h_game_genre", "Genre", "H Game Genre", ("h-game",)),
    "h_game_theme": TagField("h_game_theme", "Theme", "H Game Theme", ("h-game",)),
    # The three adult genre vocabularies, shared by the gated types h-comic,
    # h-game and hentai. They serve gated types alone, so every value is
    # hidden from a session that can see none of them (shared_visibility.py).
    "h_genre_plot": TagField(
        "h_genre_plot", "Genre Plot", "H Genre Plot", ("h-comic", "h-game", "hentai")
    ),
    "h_genre_appearance": TagField(
        "h_genre_appearance", "Genre Appearance", "H Genre Appearance",
        ("h-comic", "h-game", "hentai"),
    ),
    "h_genre_relation": TagField(
        "h_genre_relation", "Genre Relation", "H Genre Relation",
        ("h-comic", "h-game", "hentai"),
    ),
}

TAG_FIELD_KEYS: tuple[str, ...] = tuple(TAG_FIELDS.keys())

# The categories a tag value may be moved between, media entries and all
# (app/services/domain/option_move.py). A value never crosses two groups. Label
# is in both the mainstream and the game group because both carry it.
TAG_MOVE_GROUPS: tuple[tuple[str, ...], ...] = (
    ("Genre Main", "Genre Sub", "Label"),
    ("Game Genre", "Game Theme", "Label"),
    ("H Game Genre", "H Game Theme"),
    ("H Genre Plot", "H Genre Appearance", "H Genre Relation"),
)

# {category: tag field} for the movable categories, each of which backs exactly
# one field.
TAG_FIELD_FOR_CATEGORY: dict[str, str] = {
    f.category: f.key
    for f in TAG_FIELDS.values()
    if any(f.category in group for group in TAG_MOVE_GROUPS)
}


def tag_move_targets(category: str) -> tuple[str, ...]:
    """The categories a value of `category` may be moved to, in group order."""
    return tuple(
        dict.fromkeys(
            other
            for group in TAG_MOVE_GROUPS
            if category in group
            for other in group
            if other != category
        )
    )


@dataclass(frozen=True)
class CharacterTagField:
    """One vocabulary-backed list on a character."""

    # Value stored in character_tag.field, and the character's API key and
    # Character-tab sheet header.
    key: str
    label: str
    # system_option.category the values are drawn from.
    category: str


# A character's tags. Kept OUT of TAG_FIELDS on purpose: that dict is keyed by
# entry media types, and gated_tag_categories, extract_system_options and the
# entry tabs' sheet columns all walk it. A character belongs to no media type,
# so these vocabularies are one list each for every character - never gated,
# never scoped.
CHARACTER_TAG_FIELDS: dict[str, CharacterTagField] = {
    "appearance": CharacterTagField(
        "appearance", "Appearance", "Character Appearance"
    ),
    "trait": CharacterTagField("trait", "Trait", "Character Trait"),
}

CHARACTER_TAG_FIELD_KEYS: tuple[str, ...] = tuple(CHARACTER_TAG_FIELDS.keys())

CHARACTER_OPTION_CATEGORIES: tuple[str, ...] = tuple(
    f.category for f in CHARACTER_TAG_FIELDS.values()
)

# Categories that exist as vocabularies but back no entry column - they drive
# list-page filters only, so no TagField names them.
FILTER_ONLY_CATEGORIES: tuple[str, ...] = (
    # Drawn on by media_source rows rather than by a TagField: the main
    # reference rows.
    REFERENCE_CATEGORY,
)

# The common notes a 待補充 Needs Work mark is given ("續集未補", "官方名稱未出"),
# offered as one-click picks and suggestions beside the note field. Unscoped
# and suggestions only: the note stays free text, and a value not in the
# list is stored as typed.
NEEDS_WORK_NOTE_CATEGORY = "Needs Work Note"

# A studio's countries and a publisher's country are free text; this common
# option category is what both fields suggest. A country typed that is not in the list is stored as typed
# and never added to it, as with the 待補充 note.
COUNTRY_CATEGORY = "Country"

# The categories the admin Add / Modify / Delete pages offer under their
# "Tags" sub-tab instead of "Options". Both sub-tabs are the same form over
# the same system_option rows - the split is navigational, nothing in the
# data or the API distinguishes a tag category from any other.
#
# Listed, not derived. What puts a category here is that its values read as
# tags ON the thing they are attached to: the genres and labels every
# mainstream type shares, a game's genres and themes, an h-game's genres and
# themes, the three gated H Genre vocabularies, and a character's appearance
# and trait lists. Platform and
# the Comic vocabularies name an outside party, and Game Mode, Combat Mode,
# Game Platform and Exclusive Platform say how or where a game is played, so
# they stay under Options. A new category is not automatically a tag, so it
# must be added here deliberately. The H Game two and the H Genre three are
# withheld from a session that can see none of their types, like every gated
# category (hidden_option_categories).
TAG_CATEGORIES: tuple[str, ...] = (
    "Genre Main",
    "Genre Sub",
    "Label",
    "Game Genre",
    "Game Theme",
    "H Game Genre",
    "H Game Theme",
    "H Genre Plot",
    "H Genre Appearance",
    "H Genre Relation",
    "Character Appearance",
    "Character Trait",
    # Note tag fields' categories (NoteField.tag_category): the H-Comic
    # highlight Label.
    *NOTE_TAG_CATEGORIES,
)

# Five sources, each declared where its readers live: the entry tag fields
# above, the character tag fields, the filter-only vocabularies, the
# categories the note registry draws suggestions from (Song Type, Song Source
# - see NOTE_OPTION_CATEGORIES), and the common options no section names. The
# note categories are derived from NOTE_SECTIONS rather than listed here, so a
# section that names a new category offers it without a second edit.
OPTION_CATEGORIES: tuple[str, ...] = tuple(
    dict.fromkeys(
        [f.category for f in TAG_FIELDS.values()]
        + list(CHARACTER_OPTION_CATEGORIES)
        + list(FILTER_ONLY_CATEGORIES)
        + list(NOTE_OPTION_CATEGORIES)
        + list(NOTE_TAG_CATEGORIES)
        + [GUIDE_CATEGORY, NEEDS_WORK_NOTE_CATEGORY, COUNTRY_CATEGORY]
    )
)

# The common options: the suggestion-only vocabularies, which the admin Add /
# Modify / Delete pages offer under their "Common Options" sub-tab. A value
# in one is added on the Add page and edited on the Modify page, and nothing
# creates one from what was typed into the field it suggests for - a note
# field stores its text as typed whether or not the list holds it. That is
# what separates these from a tag category, whose values resolve_option
# creates on save. Four sources: every category the note registry suggests
# from (the game guide fields, Song Type, Song Source), the names of a game's
# and an h-game's Guides and Notes rows, the 待補充 note's common values, and
# the common countries of a studio and a publisher. The
# category, not the form, decides a value's scope (COMMON_OPTION_SCOPES
# below), so unlike TAG_CATEGORIES this is not navigation only.
COMMON_OPTION_CATEGORIES: tuple[str, ...] = tuple(
    dict.fromkeys(
        list(NOTE_OPTION_CATEGORIES)
        + [GUIDE_CATEGORY, NEEDS_WORK_NOTE_CATEGORY, COUNTRY_CATEGORY]
    )
)


def _note_category_readers(category: str) -> tuple[str, ...]:
    """The owner types of every note section that suggests from `category`."""
    return tuple(
        dict.fromkeys(
            owner
            for s in NOTE_SECTIONS
            if category
            in (
                s.kind_category,
                s.link_text_category,
                *(f.option_category for f in s.fields),
            )
            for owner in s.owners
        )
    )


# The scope every value of a common option category carries: the media types
# its field is read on. A note category's readers are the owners of the
# sections that name it (Song Type and Song Source are anime's, the game guide
# categories game's and h-game's); Guide Source's are the two types that carry
# guide rows. The 待補充 note is read on every type and a
# country belongs to a studio or publisher, not to a media type, so those two
# are unscoped. The Add and Modify forms show no scope picker for a common
# option: the options router applies this on create and leaves a value's scope
# rows alone on update.
COMMON_OPTION_SCOPES: dict[str, tuple[str, ...]] = {
    category: (
        GUIDE_SOURCE_TYPES
        if category == GUIDE_CATEGORY
        else _note_category_readers(category)
    )
    for category in COMMON_OPTION_CATEGORIES
}


# The sheet header each (media_type, role/field key) pair has always been
# written under, back when the value lived in a plain string column on the
# entry table. Keyed by the pair, not by the key alone, because the same key
# can carry a different legacy header per media type - the one `publisher`
# credit writes under "distributor_tw" on anime, "publisher_tw" on manga and
# book, and "publisher" on comic and game, because that is what each tab's
# column has always been called. The sheets predate this design and must keep
# reading the same; only what sits behind the column changed. A pair absent
# here (for example movie/original_source, which never had a legacy column)
# falls back to its own key as the header - see credits.sheet_link_headers.
#
# The five publisher pairs replaced the four `publisher_tw` tag pairs and the
# comic `comic_publisher` pair when those vocabularies were retired. anime-movie
# is the one genuinely new column: it never carried a distributor before.
LEGACY_SHEET_COLUMN: dict[tuple[str, str], str] = {
    ("anime", "studio"): "studio",
    ("anime", "director"): "director",
    ("anime", "producer"): "producer",
    ("anime", "composer"): "music",
    ("anime", "publisher"): "distributor_tw",
    ("anime", "genre_main"): "genre_main",
    ("anime", "genre_sub"): "genre_sub",
    ("anime-movie", "studio"): "studio",
    ("anime-movie", "director"): "director",
    ("anime-movie", "publisher"): "distributor_tw",
    ("movie", "director"): "director",
    ("tv-show", "original_source"): "source_official",
    ("cartoon", "original_source"): "source_official",
    ("manga", "author"): "author_plot",
    ("manga", "illustrator"): "author_draw",
    ("manga", "publisher"): "publisher_tw",
    ("book", "author"): "author",
    ("book", "illustrator"): "illustrator",
    ("book", "publisher"): "publisher_tw",
    ("comic", "author"): "writer",
    ("comic", "illustrator"): "artist",
    ("comic", "publisher"): "publisher",
    ("comic", "comic_imprint"): "imprint",
    ("comic", "comic_continuity"): "continuity",
    ("comic", "comic_era"): "era",
    ("comic", "comic_event"): "events",
}


def sheet_column_for(media_type: str, key: str) -> str:
    """The sheet header a credit role or tag field key has always used."""
    return LEGACY_SHEET_COLUMN.get((media_type, key), key)


# Headers an OLDER sheet carried a tag field under, read by Pull when the
# current header (sheet_column_for) is absent and never written by Backup.
# Unlike LEGACY_SHEET_COLUMN these change neither the sheet's current header
# nor the API attribute. h-game's genre and theme were the game_genre and
# game_theme fields, drawn from game's vocabularies, until gated and ungated
# vocabularies were separated; a sheet backed up before that carries them
# under those headers, and Pull files them under h_game_genre and
# h_game_theme, in H Game Genre and H Game Theme.
OLDER_SHEET_HEADERS: dict[tuple[str, str], tuple[str, ...]] = {
    ("h-game", "h_game_genre"): ("game_genre",),
    ("h-game", "h_game_theme"): ("game_theme",),
}


def older_sheet_headers(media_type: str, key: str) -> tuple[str, ...]:
    """The headers an older sheet may carry this field under (Pull only)."""
    return OLDER_SHEET_HEADERS.get((media_type, key), ())


def credit_roles_for(media_type: str) -> tuple[CreditRole, ...]:
    """
    Every credit role usable on entries of this media type whose rows live in
    `media_credit`.

    The credited_via filter is not cosmetic: /api/credits and the sheet
    link-column builder both walk this, and seiyuu has no media_credit rows to
    find. A seiyuu's work is read through /api/casting instead.
    """
    return tuple(
        r
        for r in CREDIT_ROLES.values()
        if media_type in r.media_types and r.credited_via == "media_credit"
    )


def tag_fields_for(media_type: str) -> tuple[TagField, ...]:
    """Every vocabulary-backed field on entries of this media type."""
    return tuple(f for f in TAG_FIELDS.values() if media_type in f.media_types)
