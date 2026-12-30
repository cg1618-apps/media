"""
The notes section registry - the single authority on what a note may be.

Notes used to be a JSONB blob whose shape lived in seven frontend config files.
The backend could not validate or query it, and the same section drifted
between media types. This module replaces those files: each entry declares one
section's shape, label, applicable owner types, ordering and dropdown values,
and both the API schema layer and the frontend read it from here.

Adding a section is one entry and no migration. Adding a new *shape* is rare
and costs one nullable column on `note`.

Each section also declares a `scope`: `catalog` sections hold one shared set of
rows written by admins and read by everyone, `personal` sections hold one set
per user and are read only by their author. That distinction lives here rather
than on the table so that changing it later stays a registry edit plus a data
reassignment - no schema change - which is the whole reason this module exists.

Sections that look similar across media types are deliberately kept distinct
(`highlights` vs `highlight_episodes` vs `highlight_passages`, `cinematography`
vs `craft`): the drift is intentional, not accidental.
"""

from dataclasses import dataclass, field

from app.utils.constants import (
    H_COMIC_USEFULNESS,
    H_GAME_ART_STYLES,
    H_GAME_AUDIO_AVAILABILITY,
    H_GAME_H_PRESENTATIONS,
    MUSIC_STATUSES,
    MUSIC_TYPE_STATUS_DEFAULT,
    MUSIC_TYPE_STATUSES,
)
from app.utils.media_resolver import ENTITY_TABLES, MEDIA_TYPE_KEYS, OWNER_TYPE_KEYS

# --- Shapes ---------------------------------------------------------------
# Each shape names which of `note`'s content columns a section uses. Columns a
# shape does not name stay null.
SHAPE_TEXT = "text"  # content
SHAPE_TEXT_LINKS = "text_links"  # content, links, optional episode
SHAPE_EPISODE_TEXT = "episode_text"  # episode, content, kind where declared, links where takes_links
# Every `links` column, whatever the shape, holds titled pairs,
# `{"text": str | None, "url": str}`: the title is optional and is what the
# link's pill reads, the host standing in when there is none. See
# `takes_links` at the end of this module.
SHAPE_NAME_LINKS = "name_links"  # title, links
# A named list whose items are each either a line of text or a labelled link,
# in one ordered array. name_links can only hold URLs, and text_links has no
# title, so neither can say "here is my Malenia plan: two notes and a video".
SHAPE_NAME_ENTRIES = "name_entries"  # title, entries
# One song of a work, whichever list it is in - OP, ED, insert song or OST:
# its name, how far tracking it has got, the episode it plays in, where to hear
# it, and a remark. OP and ED add which cut it is (`kind`, where the section
# declares a `kind_category`). The type is a property of the song and the
# status a property of my work on it, which is why `note` carries a `status`
# column alongside `kind`.
#
# Its links' titles are suggested from the "Song Source" category: a song is
# heard on several services, and "which one is this link" is the title a
# reader needs.
SHAPE_MUSIC_TRACK = "music_track"  # title, kind, status, locator, links, content
# How far tracking one whole song list of an anime has got: `kind` names the
# list (a music_track section key) and `status` says how far. One row per
# (owner, kind), and nothing else on it. Not rendered as a card of its own -
# its rows are drawn above the lists they describe (see `hidden` and
# `type_status_section`).
SHAPE_MUSIC_STATUS = "music_status"  # kind, status
# The registry-driven shape. Unlike the seven above, `structured` does not name
# a fixed set of columns: the SECTION declares an ordered `fields` spec, each
# field saying what it is called, how it is edited, and where it is stored -
# either one of `note`'s existing content columns or a key inside the `fields`
# JSONB blob. One component renders every structured section and one validator
# checks every one of them, so a section that grows a field stays a registry
# edit rather than a migration plus a new component.
#
# It exists because the game guide sections need field sets no fixed shape can
# express - a variant, an alias, a region, four stat values, and lists nested
# inside a row (a build's armour, a team's members). Those nested lists cannot
# be columns at any price, so a JSONB blob was arriving regardless; `fields`
# makes the scalars beside them registry-declared too.
SHAPE_STRUCTURED = "structured"
# Backed by its own table (quote, meme), never by a `note` row.
SHAPE_EXTERNAL = "external"

STORED_SHAPES = frozenset(
    {
        SHAPE_TEXT,
        SHAPE_TEXT_LINKS,
        SHAPE_EPISODE_TEXT,
        SHAPE_NAME_LINKS,
        SHAPE_NAME_ENTRIES,
        SHAPE_MUSIC_TRACK,
        SHAPE_MUSIC_STATUS,
        SHAPE_STRUCTURED,
    }
)

# --- Scopes ---------------------------------------------------------------
# Whose rows a section holds. The distinction lives here rather than in the
# schema because this module's own rule is "adding a section is one entry and
# no migration", and a catalogue/personal reclassification must obey it: it is
# a registry edit plus a data reassignment, never an ALTER TABLE.
SCOPE_CATALOG = "catalog"  # one shared set of rows, admin-authored
SCOPE_PERSONAL = "personal"  # one set per user

# --- Owner groups ---------------------------------------------------------
# Both derive from media_resolver rather than restating its lists: a new media
# type must not silently leave a group here stale.
ENTRY_OWNERS = MEDIA_TYPE_KEYS
ALL_OWNERS = tuple(OWNER_TYPE_KEYS)

# The five entities - studio, publisher, person, character, identity. Their
# pages carry the remark list, personal notes and 資源 Resources, and nothing
# else: the review and analysis sections are about a work, and an entity is
# not one.
ENTITY_OWNERS: tuple[str, ...] = tuple(ENTITY_TABLES)

# The owners every game-shaped section serves: game, and h-game, which reuses
# game's notes wholesale. A section written for games names this rather than
# ("game",), so a future game section reaches h-game by default; the per-owner
# maps below (labels, placeholders, groups) are built over it the same way.
GAME_OWNERS: tuple[str, ...] = ("game", "h-game")


def _for_game_owners(value) -> dict:
    """One per-owner override, given to every game owner alike."""
    return {owner: value for owner in GAME_OWNERS}

# Sections every owner shares, spelled out per section below rather than
# composed, so one section's applicability is readable in one place.
_SERIES_AND_UP = ("series", "franchise")

# The gated types. Their notes are pared down rather than inherited whole: an
# h-comic or a hentai keeps a 評論 card of public and personal reviews and
# nothing of 解析, Questions and 名言&梗, and an h-game keeps only the parts of
# game's notes that describe how it plays.
H_OWNERS: tuple[str, ...] = ("h-comic", "hentai", "h-game")
# The two of them that keep nothing of 評論 but those two lists.
_H_READ_OWNERS: tuple[str, ...] = ("h-comic", "hentai")


def _all_but(owners: tuple[str, ...], *excluded: str) -> tuple[str, ...]:
    """`owners` in their own order, less `excluded`."""
    return tuple(o for o in owners if o not in excluded)


# --- Structured fields ----------------------------------------------------
# How one field of a `structured` section is edited.
FIELD_TEXT = "text"  # one line
FIELD_TEXTAREA = "textarea"  # a body
FIELD_SELECT = "select"  # a dropdown over `options`
FIELD_LINKS = "links"  # the repeatable titled-link editor; column `links` only
FIELD_LIST = "list"  # a repeatable row of `item_fields`
# A list of free-text names, e.g. the characters a highlight is about. Always
# stored in `fields`, never in a column: no `note` column holds a list of
# strings. The editor suggests the names of the characters cast on the owner,
# but any non-empty string is accepted - these are names, not character ids,
# so renaming a character does not rewrite a row that named it.
FIELD_NAMES = "names"
# One node of the owner game's choice graph (game_choice_node), by uuid.
# Always stored in `fields`. The editor offers this game's nodes; the schema
# checks the value is a uuid, and the note router that it names a node of the
# note's own game, since that needs a query. Deleting the node removes the key
# from every note naming it.
FIELD_CHOICE_NODE = "choice_node"

# The `note` columns a structured field may claim. Anything else a section
# declares is stored under its own key in the `fields` JSONB blob.
#
# The list is deliberately the columns that already MEAN these things: a name
# is a title, a description is content, and the two dropdown columns stay the
# two dropdowns. A structured section that put its name in `fields` would hide
# it from the Google Sheets tab and from every existing reader of `title`, for
# no gain - the column is already there and already empty.
FIELD_COLUMNS = frozenset({"locator", "kind", "status", "title", "content", "links"})


@dataclass(frozen=True)
class NoteField:
    """
    One field of a `structured` section.

    `column` is the whole point of the shape. A field naming one of
    FIELD_COLUMNS reads and writes that column, so `skills` - type, name,
    description, links - needs no JSONB at all; a field naming none is stored
    at `fields[key]`. Both kinds are declared the same way and rendered by the
    same component, so which side of the line a field falls on is a storage
    decision rather than a UI one.
    """

    key: str
    label: str
    type: str = FIELD_TEXT
    # One of FIELD_COLUMNS, or None to store under `fields[key]`.
    column: str | None = None
    # Allowed values for FIELD_SELECT. A `kind`- or `status`-backed field with
    # no options is free text, which is why those two columns are no longer
    # validated against `kinds` / `statuses` for a structured section.
    options: tuple[str, ...] = ()
    required: bool = False
    # What a NEW row starts this field on. The row-level twin of
    # NoteSection.default_kind, which the structured shape does not use - a
    # structured section's dropdowns are fields, so their defaults are too.
    #
    # A defaulted field is EXCLUDED from the "is this row empty?" check, for
    # the reason music_track spells out about `default_kind`: a value that is
    # always set cannot be the thing that makes a row worth storing. Without
    # that, an untouched draft with a prefilled status would save as a row
    # saying nothing.
    default: str | None = None
    # For FIELD_LIST: the shape of one row of the nested list. Nested lists are
    # always stored in `fields` - a column cannot hold one.
    item_fields: tuple["NoteField", ...] = ()
    # Render an inline stepper beside the value, editable without opening the
    # row for edit. Used by the stat sections' "my value", which is the one
    # field of a guide that changes while playing rather than while writing.
    quick_edit: bool = False
    placeholder: str | None = None
    # The system_option category suggesting values for a free-text select -
    # the field-level twin of NoteSection.kind_category. Suggests only: the
    # value stays free text and is validated as before. Only on a FIELD_SELECT
    # declaring no `options`, where there is nothing closed to suggest over;
    # checked at import.
    option_category: str | None = None
    # The key of another section of the same owners whose rows' names (their
    # `title` column) this field suggests - the NPCs of a side quest, offered
    # from the owner's own 角色 Characters rows. Suggests only, like
    # `option_category`: any text is accepted, and the value is a name, not a
    # row id, so renaming or deleting the character rewrites nothing. The page
    # already holds the owner's rows, so the suggestions cost no request.
    # Only on a free-text `text` field or a `names` field; checked at import
    # (`_check_suggest_from`).
    suggest_from: str | None = None
    # The key of a section whose rows' types - the value of their `kind`
    # column, whatever the section calls it - this field suggests: a build's
    # weapon type, offered from the owner's 武器 Weapons rows. Naming its own
    # section offers the values its other rows carry. Suggests only, like
    # `suggest_from`, and checked with it. In a row of a `list`, picking a
    # name `suggest_from` offers also fills the field whose
    # `suggest_kind_from` names the same section.
    suggest_kind_from: str | None = None
    # The system_option category a `names` field's values are TAGS of: unlike
    # `option_category`, which only suggests, every value saved is a value of
    # the category - one the category does not hold is created inside the
    # save (app/routers/note.py, `_resolve_tag_fields`), and one it holds is
    # stored as the category spells it. The picker offers the category's
    # values ordered by how many rows of the field carry each, every
    # account's rows counted (GET /api/notes/tag-values). Only on a `names`
    # field stored in `fields`; checked at import (`_check_tag_category`).
    tag_category: str | None = None
    # A PERSONAL field on a catalogue row: the row is shared, this value is
    # each viewer's own. It is never stored on the row - a catalogue write
    # drops it - but in the viewer's `note_mark` for the row, and every read
    # puts the viewer's value back where the field lives (its column, or
    # `fields[key]`), so a row reads the same shape as before. A viewer with
    # no mark reads `default`, else null. See app/services/domain/note_marks.py.
    personal: bool = False
    # The granted feature (app/services/rbac/features.FEATURE_NAMES) a
    # personal field is behind. A viewer without it does not see the field at
    # all: it is left out of the sections listing and off every row.
    granted: str | None = None
    # Cleared by the NG reset (POST /api/notes/ng-reset), which starts a new
    # cycle of a game: on a section that has an `ng_reset` field, only on the
    # rows whose ng_reset is yes; elsewhere on every row.
    ng_resets: bool = False
    # (field key, value): the field is drawn - in the form and in the read
    # view - only while that field of the same row holds that value. Display
    # only: a hidden field keeps whatever it stores, so turning the steering
    # field back brings its value back with it. The steering field must be a
    # closed select of the same section, and the value one of its options;
    # checked at import (`_check_shown_when`).
    shown_when: tuple[str, str] | None = None
    # The read view does not draw this field. For a field that only steers
    # others, whose value the read view already shows by what it draws.
    view_hidden: bool = False
    # ((value, label), ...): the read view draws this field only while it
    # holds one of these values (a blank reading as `default`), as that label,
    # at the end of the row's line. For a field whose usual value says nothing
    # and whose exception is worth a flag. Only on a closed select, naming its
    # options; checked at import (`_check_view_labels`).
    view_labels: tuple[tuple[str, str], ...] | None = None
    # The read view's tag for this field starts with the field's label
    # ("Min 19"), for a value that does not say what it is on its own.
    view_named: bool = False
    # The read view's tag for this field is in brand ink: the one value of a
    # row that is read first.
    view_accent: bool = False


@dataclass(frozen=True)
class PersonalValue:
    """
    One personal value a row of a section carries, wherever the registry
    declares it: a personal NoteField of a structured section, or the
    section-level `status` of a section with `personal_status`.

    `key` is what a mark stores it under and what PUT /api/notes/{id}/mark
    names; `column` is where it sits on a row (None means `fields[key]`).
    """

    key: str
    column: str | None
    options: tuple[str, ...]
    default: str | None
    granted: str | None
    ng_resets: bool


@dataclass(frozen=True)
class NoteGroup:
    """A run of sections the page renders inside one collapsible card."""

    key: str
    label: str
    icon: str


# Grouping is display-only: a grouped section is still an ordinary registry
# entry with its own rows, and `group` is the only thing that puts it inside a
# card. The page renders that card BESIDE the Notes card rather than within it,
# so a group is a peer of Notes, not a section of it. Sections sharing a group
# are kept adjacent in NOTE_SECTIONS below - the page no longer needs them to
# be, but the order is what a reader uses to see a group whole.
# The card a game's own sections render in, straight after UNIQUE_SYSTEMS_AFTER.
UNIQUE_SYSTEMS_GROUP = "unique_systems"
UNIQUE_SYSTEMS_AFTER = "gear"
# `note.section` of a row in one of them: this, then the definition's id.
CUSTOM_SECTION_PREFIX = "custom:"

NOTE_GROUPS: tuple[NoteGroup, ...] = (
    # What a game is and how it plays, read before anything is said about it:
    # 介紹, 新手 and 玩法系統, on a game and an h-game only. Every other owner
    # keeps 介紹 at the top of 評論. Keyed `intro_group` because a section
    # already owns `introduction` - the reason `analysis_group` is suffixed.
    NoteGroup(key="intro_group", label="介紹 Introduction", icon="fa-book-open"),
    NoteGroup(key="reviews", label="評論&細節 Reviews & Details", icon="fa-comments"),
    # The key is not `analysis` because a section already owns that key. The two
    # namespaces are separate dicts, but a reader scanning for "analysis" should
    # not have to work out which one a bare key means.
    NoteGroup(
        key="analysis_group",
        label="解析/解惑/討論 Analysis/Discussion",
        icon="fa-clapperboard",
    ),
    # The key `guides` is free only because the SECTION `guides` was retired
    # when this group replaced it. Group keys and section keys are separate
    # dicts, so the two could coexist - `analysis_group` above is keyed that way
    # to avoid making a reader work that out. Here the collision was removed
    # instead, which is why this key does not need the same suffix.
    NoteGroup(key="guides", label="攻略 Guides", icon="fa-map"),
    NoteGroup(key="builds", label="養成&流派 Builds & Growth", icon="fa-chart-simple"),
    # NOT keyed `items`: a SECTION owns that key. Group keys and section keys
    # are separate dicts so the two could coexist, but a reader scanning for
    # "items" should not have to work out which namespace a bare key means -
    # the same reason `analysis_group` is not `analysis`.
    NoteGroup(key="items_group", label="物品 Items", icon="fa-sack-xmark"),
    NoteGroup(key="gear", label="裝備&武器 Gear & Weapons", icon="fa-shield-halved"),
    # What only this game has: the sections it defines for itself, so none is
    # in NOTE_SECTIONS (app/services/domain/game_note_sections.py).
    NoteGroup(key=UNIQUE_SYSTEMS_GROUP, label="專屬系統 Unique Systems", icon="fa-puzzle-piece"),
    # The key stays `compendium` though the card now holds glossaries too: keys
    # are what code and tests name, and the label is the only part a reader
    # sees.
    NoteGroup(key="compendium", label="圖鑑&名詞 Compendium & Terms", icon="fa-dragon"),
    # The story as a STRUCTURE - a numbered, nestable list of the things it
    # is made of, so "chapter 3, scene 2" is two rows and a parent link rather
    # than a sentence - and the quests told alongside it, then how it ends.
    # The key stays `story_list` though the card now holds quests and endings
    # too: keys are what code and tests name, and the label is the only part
    # a reader sees - the reason `compendium` below keeps its key.
    NoteGroup(key="story_list", label="劇情列表&任務 Story & Quests", icon="fa-list-ol"),
    # The world the story happens IN: what the plot stands on rather than
    # what it does. After 劇情列表&任務, which is read first.
    NoteGroup(key="worldbuilding", label="世界觀 Worldbuilding", icon="fa-earth-asia"),
    # What happens when the game is started over: how a new cycle runs, what
    # it keeps, what it takes away, and what to finish before starting one.
    # After 世界觀 because it is read once the story has been seen through.
    NoteGroup(key="ng_plus", label="NG 多周目", icon="fa-rotate"),
    # NOT "進度 Progress": Game.jsx already renders a <Slip title="Progress">
    # (playtime and achievements) on the same page, and two cards with one name
    # is the `resources` / `builds_and_mods` collision again.
    NoteGroup(key="todo", label="待辦 Todo", icon="fa-list-check"),
    NoteGroup(key="music", label="音樂 Music", icon="fa-music"),
    # Renders near the end, beside the site-wide Resources card rather than
    # with the 攻略 run, because what it holds is not part of the guide.
    NoteGroup(key="tools", label="資源&工具 Resources & Tools", icon="fa-screwdriver-wrench"),
    NoteGroup(key="quotes_memes", label="名言&梗 Quotes and Memes", icon="fa-quote-right"),
)

_GROUPS_BY_KEY = {g.key: g for g in NOTE_GROUPS}


@dataclass(frozen=True)
class NoteSection:
    """One section of the notes page."""

    key: str
    shape: str
    label: str
    owners: tuple[str, ...]
    # catalog: one shared set of rows, written by admins, read unfiltered by
    # everyone. personal: one set per user, read only by its author.
    # None only for SHAPE_EXTERNAL sections, which store no `note` row at all.
    #
    # No default, deliberately. A default would let the next section added
    # inherit a scope by omission, and the wrong inheritance publishes one
    # person's private note to every user. A test asserts the absence.
    scope: str | None
    # Per-owner label overrides; `label` is the fallback.
    labels: dict[str, str] = field(default_factory=dict)
    # The group whose card this section renders inside. None renders flat.
    group: str | None = None
    # Per-owner group overrides; `group` is the fallback. The same shape as
    # `labels` and `kinds_by_owner` above, and for the same reason: a section
    # that means something slightly different to one owner belongs in a
    # different place for that owner, and splitting it into two sections would
    # split its rows too.
    #
    # 解析 Analysis is the one case. For a film or a series it sits beside
    # 分鏡/演出, 伏筆 and 對稱 in its own card, because those four are one
    # subject. A game has none of those three, so that card would hold exactly
    # one section - and an analysis of a game is read with the opinions rather
    # than apart from them, so for `game` it goes in 評論 Reviews. Where it
    # lands within that card is still registry order, and `analysis` is
    # declared after the review sections, so it reads last.
    groups_by_owner: dict[str, str] = field(default_factory=dict)
    # Render this section as its own top-level card instead of inside the Notes
    # card. Every shape component already draws its own SectionCard, so a
    # standalone section needs no wrapper - it is simply lifted out. This is for
    # a section that stands alone; a section that belongs with others gets a
    # `group`, and setting both is meaningless (a test forbids it).
    standalone: bool = False
    # Allowed values for note.kind. Empty means the section has no dropdown.
    kinds: tuple[str, ...] = ()
    # Which kind a new row starts on. None starts blank.
    default_kind: str | None = None
    # Allowed values for note.status - how far tracking has got. Used by the
    # music group: per song on the song lists, per list on music_status. Empty
    # means no status field.
    statuses: tuple[str, ...] = ()
    # Per-owner kind overrides; `kinds` is the fallback. A section may offer a
    # dropdown to some owners and none to others - manga highlights are always
    # 神回, so a chooser there would have one choice.
    kinds_by_owner: dict[str, tuple[str, ...]] = field(default_factory=dict)
    # The label for `note.locator` - what "where in the work" means here. None
    # means the section has no anchor and shows no field.
    locator_placeholder: str | None = None
    # Per-owner locator-placeholder overrides; `locator_placeholder` is the
    # fallback. Manga counts chapters, not episodes.
    locator_placeholders: dict[str, str] = field(default_factory=dict)
    # Sections whose whole point is the anchor: an OP change with no episode,
    # or a highlight with no episode, says nothing. Section-level rather than
    # per-owner, unlike `desc_required` - that is true of every owner the
    # section has.
    locator_required: bool = False
    # `episode_text` sections only: rows also carry any number of titled
    # links, like a text_links row's. OP/ED 變動 is the one that does -
    # where the changed OP or ED can be watched. Every other link-carrying
    # shape takes links by construction, so a test keeps this flag to
    # episode_text.
    takes_links: bool = False
    # At most one row per owner.
    singleton: bool = False
    # Owner types where `content` may not be empty.
    desc_required: tuple[str, ...] = ()
    # --- `structured` sections only -------------------------------------
    # The ordered field spec this section's rows are made of. Empty for every
    # other shape; a test asserts the two go together in both directions.
    fields: tuple[NoteField, ...] = ()
    # Groups of field keys where at least one must be filled. The story list
    # sections use it for "an entry needs an order number or a name, and may
    # have both". Distinct from `NoteField.required`, which is about one field
    # on its own.
    require_any: tuple[tuple[str, ...], ...] = ()
    # Rows may nest: a row carries `parent_id` pointing at another row of the
    # same section, to any depth. Flat sections refuse a parent outright, so a
    # section does not grow a tree by accident.
    hierarchical: bool = False
    # The key of a `names` field the read view groups rows by: one group per
    # name, and a row naming two appears under both. Display-only - rows are
    # stored and ordered exactly as in any structured section. The order of
    # the GROUPS is the viewer's, not this registry's (for h-comic and
    # h-game, the viewer's user_highlight_group_order row, served as the
    # entry's `highlight_group_order`). Checked at import.
    group_by: str | None = None
    # The key of a `select` field the reader MAY group rows by: the card gets a
    # toggle, and turned on it draws one group per value of that field, in the
    # order each value first appears, with the rows carrying none last. Unlike
    # `group_by` it is a way of reading the list rather than its layout, so the
    # flat list - the one rows are reordered in - stays one click away, and no
    # group order is stored anywhere. Checked at import.
    groupable_by: str | None = None
    # The `groupable_by` view is the only view: the card is always drawn
    # grouped and offers no toggle. Rows are still moved within their group.
    # Only beside a `groupable_by`; checked at import.
    always_grouped: bool = False
    # The groups nest: the `groupable_by` value is a path, its levels joined by
    # GROUP_PATH_SEPARATOR ("攻擊系 > 蓄力系"), and the grouped view draws each
    # group inside the one above it. A group exists only while a row is filed
    # in it or under it. The router stores every path one way
    # (canonical_group_path), and renaming a group renames those inside it.
    # Only on a `hierarchical` section with a `groupable_by`; checked at import.
    nested_groups: bool = False
    # The section's lists are one loadout (a build's gear): the read view draws
    # its type / name / remark lists as one table under a line of stats, and
    # the form keeps an unused list to a button. Display-only.
    loadout: bool = False
    # The key of a free-text `text` field (stored in `fields`) the reader may
    # group by INSTEAD of `groupable_by` - 裝備 Gear's 套裝 Set. Turned on, the
    # rows carrying no value are drawn first, grouped by `groupable_by` as
    # usual; the rows carrying one follow, one group per value; the rows
    # carrying neither come last. A way of reading the list only: nothing is
    # stored, and rows and groups are moved in the other views. Only beside a
    # `groupable_by`; checked at import.
    set_groupable_by: str | None = None
    # Owner-entry columns this section is limited to: {column: allowed
    # values}. The note router refuses (422) a row on an owner whose column
    # holds anything else, and the page renders no card for it. Empty means
    # every owner of the section's types.
    owner_where: dict[str, tuple[str, ...]] = field(default_factory=dict)
    # --- the music group --------------------------------------------------
    # `kind` is free text, suggested from this system_option category rather
    # than closed to `kinds` - the Song Type of an OP or ED. Mutually
    # exclusive with `kinds`; checked at import.
    kind_category: str | None = None
    # `kind` is a free-text group name the read view draws one heading per -
    # Resources' and 彩蛋's optional Group. The owner's own rows suggest it,
    # and so does `kind_category` when the section names one (彩蛋 does,
    # Resources does not). A group alone does not make a row worth storing.
    # Mutually exclusive with `kinds`; checked at import.
    kind_is_group: bool = False
    # The system_option category suggesting a link pair's `text`. Only
    # meaningful where the section's links are pairs.
    link_text_category: str | None = None
    # Which status a new row starts on, the twin of `default_kind`. Used by
    # music_status, whose rows are created with the anime.
    default_status: str | None = None
    # At most one row per (owner, kind): a singleton per value of `kind`.
    # The router refuses a second row (422) and Pull folds a sheet row onto
    # the local one with the same kind, as `singleton` does per owner.
    one_per_kind: bool = False
    # Not a subsection the page renders as a card. Its rows exist for the
    # sections that point at it through `type_status_section`.
    hidden: bool = False
    # The `one_per_kind` section holding this section's list-level status,
    # in the row whose `kind` is this section's key. The page draws that
    # status above this section's rows.
    type_status_section: str | None = None
    # A row may be moved straight to another `quick_move` section of the same
    # resolved group, without opening it for edit - the 待辦 buckets, where
    # "this is next now" is the commonest edit there is. The API serves the
    # targets per owner (NoteSectionOut.move_targets); the move itself is a
    # PATCH of `section`, which appends the row to the end of its new section.
    quick_move: bool = False
    # The row's `status` is PERSONAL: each viewer's own, kept in its
    # note_mark under the key "status" and put back on the row on every read
    # - NoteField.personal for the shapes that have no field spec (the song
    # lists and music_status). Its vocabulary stays `statuses` and an
    # unmarked viewer reads `default_status`, else null.
    personal_status: bool = False
    # The granted feature that personal status is behind, as
    # NoteField.granted.
    status_granted: str | None = None
    # A catalogue section that also holds personal rows: each account's own,
    # beside the catalogue rows and in the same groups (`note.personal`). A
    # viewer reads the catalogue plus its own; who writes which kind is fixed
    # by manage.catalog (routers/note.py). Catalogue sections only, never a
    # singleton; checked at import.
    mixed: bool = False
    # A mixed section whose catalogue writer also picks each row's kind:
    # a manage.catalog holder writes a personal row by default and a
    # catalogue (public) row when it asks for one, and may switch a row it
    # wrote between the two. Everyone else writes personal rows, as in any
    # mixed section. Only on a mixed section; checked at import.
    kind_choice: bool = False


OP_ED_KINDS = ("變化OP", "變化ED", "無OP", "無ED", "特殊OP", "特殊ED")

# The system_option categories the music sections draw suggestions from. Both
# are open: a value typed that is not in the list is stored as typed.
#   Song Type   - which cut of an OP or ED a row is (normal, different
#                 version, ...). Free text since it moved out of a closed
#                 `kinds` tuple, so a new cut needs an option, not a deploy.
#   Song Source - the label of a song link (YouTube, Spotify, ...).
SONG_TYPE_CATEGORY = "Song Type"
SONG_SOURCE_CATEGORY = "Song Source"
# The common names an easter egg's optional Group is suggested from -
# "Cameos", "Callbacks", "Hidden details". Suggests only: the group is stored
# as typed, so a group the list does not hold is still a group.
EASTER_EGG_GROUP_CATEGORY = "Easter Egg Group"
# The common names a 資源 Resources row's optional Group is suggested from,
# the same way: "OST", "攻略", "訪談".
RESOURCE_GROUP_CATEGORY = "Resource Group"

# The four song lists, in display order. Each is a music_track section, and
# each has one `music_status` row per anime, keyed by this key.
MUSIC_TYPE_KEYS = ("op", "ed", "insert_songs", "ost")
MUSIC_STATUS_SECTION = "music_status"

# Every song list shares these, so the four cannot drift apart. MUSIC_STATUSES
# (Need / Pending / No Full Version / Done) is imported from constants.py, the same tuple
# /api/constants serves as `music_status`.
_SONG_LIST = dict(
    shape=SHAPE_MUSIC_TRACK,
    owners=("anime",),
    scope=SCOPE_CATALOG,
    group="music",
    statuses=MUSIC_STATUSES,
    locator_placeholder="Episode(s), e.g. ep 3",
    link_text_category=SONG_SOURCE_CATEGORY,
    type_status_section=MUSIC_STATUS_SECTION,
    # The song is catalogue; how far MY tracking of it has got is mine, and
    # only for an account granted the music status feature.
    personal_status=True,
    status_granted="music_status",
)

# How far a boss or an enemy has got. Closed, unlike the tier beside it: a
# tier is the game's vocabulary and differs per game, where this is a fact
# about my run and reads the same everywhere. "Cheesed" is deliberately not
# folded into "beaten" - it is the answer to "do I still owe this one a fair
# fight?".
ENEMY_STATUSES = ("to beat", "beaten", "cheesed", "skip")

# The viewer's own remark on a 角色 Characters or 敵人 Enemies row: how they
# read a character, how they beat a boss. Personal, so each account writes its
# own on the shared rows, and multi-line. Not cleared by the NG reset: a
# remark is about the game, not about one run of it.
MY_REMARK_FIELD = NoteField(
    key="my_remark",
    label="My Remark",
    type=FIELD_TEXTAREA,
    personal=True,
)

# How far collecting one kind of thing has got. Ordered as a progression with
# the opt-out after it, like ENEMY_STATUSES above. "collected" is a one-off
# thing that is simply had, where "enough" and "fully" are about a thing
# collected in quantity: "enough" is the state a completionist run leaves
# behind and a normal run stops at, and it is worth distinguishing from
# "fully" precisely because most things never reach "fully". "inapplicable"
# is not an opt-out but the row having nothing to collect at all - a thing
# worth noting that the game never lets you keep - so "skip" stays a decision
# and never doubles as "can't".
COLLECT_STATUSES = (
    "not collected",
    "collected",
    "enough collected",
    "fully collected",
    "skip",
    "inapplicable",
)

# How far one side quest has got, for one viewer. Closed, like the enemy and
# collect statuses: a fact about my run, the same in every game. "missed" is
# not "skip" - a missable quest that closed before I reached it is not a
# decision I made - and "in progress" is the chain I am partway through.
QUEST_STATUSES = ("to do", "in progress", "done", "missed", "skip")

# Whether an ending has been seen. "Skipped" is a decision, not an absence,
# which is why it is a value rather than leaving the field blank.
ENDING_STATUSES = ("not yet", "reached", "skipped")

# Whether a mod is installed and what it is for. 常駐 is the always-on set -
# the mods that go on every install before anything else.
MOD_STATUSES = ("常駐", "to use", "to play", "played", "won't")

# Whether a save is one to come back to. Closed: it is a fact about my run,
# the same in every game.
SAVE_CHECKPOINTS = ("regular", "main")

# What a 模組&工具 row is. Carried over from the section's old `kinds`.
MOD_KINDS = ("Mod", "Tool")

# Whether an item or gear row's collect status goes back to "not collected" when a new
# cycle starts. Closed, like the collect status itself: a fact about the game.
# The read view flags the rows that reset and says nothing on the rest.
NG_RESET_OPTIONS = ("yes", "no")
NG_RESET_VIEW_LABELS = (("yes", "Resets on NG"),)

# Whether an item or gear row is counted at all. Most are one-off things, so a row
# opens on no and its two amounts stay hidden until it says yes.
HAS_AMOUNT_OPTIONS = ("yes", "no")
HAS_AMOUNT_SHOWN = ("has_amount", "yes")

# The system_option categories the game note sections' free-text selects draw
# suggestions from, one per field (`NoteField.option_category`). All open: a
# value typed that is not in the list is stored as typed.
CHARACTER_GROUP_CATEGORY = "Character Group"
COLLECTIBLE_TYPE_CATEGORY = "Collectible Type"
ITEM_TYPE_CATEGORY = "Item Type"
GAMEPLAY_SYSTEM_TYPE_CATEGORY = "Gameplay System Type"
GEAR_TYPE_CATEGORY = "Gear Type"
WEAPON_TYPE_CATEGORY = "Weapon Type"
ACCESSORY_TYPE_CATEGORY = "Accessory Type"
ENEMY_TIER_CATEGORY = "Enemy Tier"
CONSUMABLE_GROUP_CATEGORY = "Consumable Group"
MATERIAL_TYPE_CATEGORY = "Material Type"
GUIDE_RESOURCE_GROUP_CATEGORY = "Guide Resource Group"
GEOGRAPHY_GROUP_CATEGORY = "Geography Group"
SIDE_QUEST_TYPE_CATEGORY = "Side Quest Type"

# The vocabulary an H-Comic highlight's Label is tagged from
# (`NoteField.tag_category`). A tag category, not a common option: a label
# typed that it does not hold is created by the save.
H_COMIC_HIGHLIGHT_LABEL_CATEGORY = "H-Comic Highlight Label"

# The "Resets on NG" flag of an item or gear row: see NG_RESET_OPTIONS.
NG_RESET_FLAG_FIELD = NoteField(
    key="ng_reset",
    label="NG Reset",
    type=FIELD_SELECT,
    options=NG_RESET_OPTIONS,
    default="no",
    view_labels=NG_RESET_VIEW_LABELS,
)

# What joins the levels of a `nested_groups` path. Typed with or without the
# spaces, or full-width from a Chinese input method; stored as written here.
GROUP_PATH_SEPARATOR = " > "


def canonical_group_path(value: str | None) -> str | None:
    """`value` as a group path is stored: levels trimmed, blank ones dropped,
    joined by GROUP_PATH_SEPARATOR. None when no level is left."""
    levels = (level.strip() for level in (value or "").replace("＞", ">").split(">"))
    return GROUP_PATH_SEPARATOR.join(level for level in levels if level) or None


# The armour set, weapon series or matching pieces a row belongs to. Optional
# and free text: a set is the game's name for it, and most pieces belong to
# none.
SET_FIELD = NoteField(key="set", label="套裝 Set")


def _named_thing_fields(
    variant: bool = False,
    collected: bool = False,
    type_category: str | None = None,
    ng_reset: bool = True,
    extra: tuple["NoteField", ...] = (),
) -> tuple["NoteField", ...]:
    """
    The shape seven guide sections share: a typed, named thing with a body and
    its sources.

    Skills, gear, weapons, accessories, items, materials and collectibles
    differ only in whether a row can carry a variant ("+3", "Ashes of War",
    "NG+ only") and whether collecting it is something you track, so they
    share a spec rather than repeating one seven times. The six 物品 and
    裝備&武器 sections built here take both; 技能 Skills takes neither - a skill is learned rather than collected, and a collect
    status on it would be a field nobody could answer. `extra` follows the
    variant: the 套裝 Set of 裝備 Gear, 武器 Weapons and 飾品 Accessories.

    The `type` field is a free-text select on `kind`: every one of these
    vocabularies is the game's rather than ours, so a closed list would be
    wrong by the second game. `type_category` names the system_option
    category suggesting it, where the section has one. `collected` is the
    opposite - it is a fact about my run, so it reads the same everywhere and
    is closed.

    A collected section also carries whether a row is counted at all
    (`has_amount`), how many there are (`amount_total`, text like the stat
    values - "12", "12 + DLC" - since there is no number field) and whether a
    new cycle resets it (`ng_reset`). All three describe the game rather than
    my run. `has_amount` defaults to no, since most rows are one-off things,
    and a row stored without the key reads as no; both amounts are drawn only
    while it says yes. `ng_reset` defaults to no too, and a row stored without
    the key reads as no; the read view flags only the rows that reset.

    `ng_reset=False` drops the field and leaves the collected values alone on
    a new cycle: 素材 Materials are spent and gathered again, so a cycle
    clearing them would only lose the count.
    """
    return (
        NoteField(
            key="type",
            label="Type",
            type=FIELD_SELECT,
            column="kind",
            option_category=type_category,
        ),
        NoteField(key="name", label="Name", column="title"),
        *((NoteField(key="variant", label="Variant"),) if variant else ()),
        *extra,
        NoteField(
            key="description",
            label="Description",
            type=FIELD_TEXTAREA,
            column="content",
        ),
        NoteField(key="links", label="Links", type=FIELD_LINKS, column="links"),
        *(
            (
                NoteField(
                    key="collected",
                    label="Collected",
                    type=FIELD_SELECT,
                    column="status",
                    options=COLLECT_STATUSES,
                    default="not collected",
                    personal=True,
                    ng_resets=ng_reset,
                ),
                NoteField(
                    key="has_amount",
                    label="Amount",
                    type=FIELD_SELECT,
                    options=HAS_AMOUNT_OPTIONS,
                    default="no",
                    view_hidden=True,
                ),
                NoteField(
                    key="amount_total",
                    label="Total",
                    shown_when=HAS_AMOUNT_SHOWN,
                ),
                # How many of them I have, beside how many there are. Free
                # text like the total, and personal like `collected`: never
                # stored on the row, only in a mark, so it has no column.
                NoteField(
                    key="amount_collected",
                    label="Collected amount",
                    personal=True,
                    ng_resets=ng_reset,
                    shown_when=HAS_AMOUNT_SHOWN,
                ),
                *((NG_RESET_FLAG_FIELD,) if ng_reset else ()),
            )
            if collected
            else ()
        ),
    )


def _loadout_list(key: str, label: str, source: str) -> NoteField:
    """One list of a build: rows of type, name and remark, the first two
    suggested from the owner's rows of the section `source`."""
    return NoteField(
        key=key,
        label=label,
        type=FIELD_LIST,
        item_fields=(
            NoteField(key="type", label="Type", suggest_kind_from=source),
            NoteField(key="name", label="Name", suggest_from=source),
            NoteField(key="remark", label="Remark"),
        ),
    )


def _term_fields(
    typed: bool = False, type_category: str | None = None
) -> tuple["NoteField", ...]:
    """
    The shape the four glossary sections share: a term's Chinese name, what
    else it is called, and what it means.

    遊戲名詞 Game Terms, 玩家術語 Player Terms, 劇情名詞 Story Terms and 玩法系統
    Gameplay Systems differ only in whether a row carries a type. A glossary
    term needs none; a gameplay system does, because "game mode", "gacha" and
    "upgrade system" are different KINDS of system in a way two glossary terms
    are not. The type is free text for the reason `_named_thing_fields` gives:
    the vocabulary is the game's, so a closed list would be wrong by the
    second game.

    The Chinese name is the row's name, so it is the `title` column - the one
    a structured row is headed by. The alternative name follows the entry
    tables' `*_name_alt` in both key and meaning: an English, Japanese or
    in-game spelling, whichever the game uses.

    None carries links. Each is looked up rather than sourced, and a write-up
    worth keeping belongs in 攻略資源 Guide Resources.
    """
    return (
        *(
            (
                NoteField(
                    key="type",
                    label="Type",
                    type=FIELD_SELECT,
                    column="kind",
                    option_category=type_category,
                ),
            )
            if typed
            else ()
        ),
        NoteField(key="name_cn", label="Name (CN)", column="title"),
        NoteField(key="name_alt", label="Alt Name"),
        NoteField(
            key="description",
            label="Description",
            type=FIELD_TEXTAREA,
            column="content",
        ),
    )


# A standout episode, a standout moment inside one, and a standout arc across
# several. Shared by the two episode-shaped highlight sections so they cannot
# drift apart.
HIGHLIGHT_KINDS = ("神回", "神片段", "神篇章")


def _ng_plus_fields(typed: bool = True) -> tuple["NoteField", ...]:
    """
    The three NG 多周目 sections: a named thing, a body, a list of short
    points, and its sources.

    流程 Flow is the one without a type - it is the cycle itself, told in
    order, where the other two are sets of things that fall into kinds
    (equipment, levels, flags). The type is free text for the reason
    `_named_thing_fields` gives. `points` is a list of one-line texts rather
    than a second body: "keeps weapon upgrades", "keeps money" read as a
    list, and a list keeps each one reorderable on its own.
    """
    return (
        *(
            (NoteField(key="type", label="Type", type=FIELD_SELECT, column="kind"),)
            if typed
            else ()
        ),
        NoteField(key="name", label="Name", column="title"),
        NoteField(
            key="description",
            label="Description",
            type=FIELD_TEXTAREA,
            column="content",
        ),
        NoteField(
            key="points",
            label="Points",
            type=FIELD_LIST,
            item_fields=(NoteField(key="text", label="Text"),),
        ),
        NoteField(key="links", label="Links", type=FIELD_LINKS, column="links"),
    )


# The four strands a story is listed along. Kept as data rather than four
# spelled-out entries because they differ ONLY in key and label: four copies
# of one eight-line spec is four places for them to drift apart.
STORY_LIST_STRANDS = (
    ("story_list_main", "主線 Main"),
    ("story_list_side", "支線 Side"),
    ("story_list_character", "角色 Character"),
    ("story_list_event", "事件 Event"),
)


def _story_list_sections() -> tuple["NoteSection", ...]:
    """One nestable, ordered list per strand of the story."""
    return tuple(
        NoteSection(
            key=key,
            shape=SHAPE_STRUCTURED,
            label=label,
            owners=GAME_OWNERS,
            scope=SCOPE_CATALOG,
            group="story_list",
            hierarchical=True,
            require_any=(("order", "name"),),
            fields=(
                # Free text, not a number: an entry is numbered "3", "3.2",
                # "II", "v1.4" or "Act I" depending on the work, and a
                # numeric column would refuse four of those five.
                NoteField(
                    key="order",
                    label="No.",
                    column="locator",
                    placeholder="e.g. 3.2",
                ),
                NoteField(key="name", label="Name", column="title"),
                NoteField(
                    key="description",
                    label="Description",
                    type=FIELD_TEXTAREA,
                    column="content",
                ),
                NoteField(
                    key="links", label="Links", type=FIELD_LINKS, column="links"
                ),
            ),
        )
        for key, label in STORY_LIST_STRANDS
    )


# Order here is display order.
NOTE_SECTIONS: tuple[NoteSection, ...] = (
    NoteSection(
        # The catalogue's remarks on an entry or a group: shared, written by a
        # manage.catalog holder and read by everyone who can see the owner.
        # A list, one remark per row, each with the links it rests on. A
        # viewer's own notes go in 個人筆記 below, which is personal.
        key="remark",
        shape=SHAPE_TEXT_LINKS,
        label="備註 Remark",
        owners=ALL_OWNERS + ENTITY_OWNERS,
        scope=SCOPE_CATALOG,
    ),
    NoteSection(
        # The personal half of 備註: the same list shape, but each viewer
        # keeps their own rows and reads nobody else's. Every owner, like
        # 備註, and drawn beside it wherever 備註 appears.
        key="personal_notes",
        shape=SHAPE_TEXT_LINKS,
        label="個人筆記 Personal Notes",
        owners=ALL_OWNERS + ENTITY_OWNERS,
        scope=SCOPE_PERSONAL,
    ),
    NoteSection(
        # What the work IS, before anything is said about it: the first
        # subsection of 評論&細節 Reviews & Details, declared first so it reads
        # first. Shaped and scoped like 解析 Analysis - a body with its
        # sources, shared rather than personal - and held by the same owners.
        # An h-comic or a hentai keeps only the two reviews of 評論, so it has
        # no introduction.
        #
        # On a game and an h-game it opens a card of its own above 評論, with
        # 新手 and 玩法系統 beneath it: how a game plays is part of what it is.
        # Declared first, so that card renders first.
        key="introduction",
        shape=SHAPE_TEXT_LINKS,
        label="介紹 Introduction",
        owners=_all_but(ALL_OWNERS, *_H_READ_OWNERS),
        scope=SCOPE_CATALOG,
        group="reviews",
        groups_by_owner=_for_game_owners("intro_group"),
    ),
    # The three pros-and-cons lists hold public rows, which everyone reads,
    # beside each account's personal ones, and the catalogue writer picks
    # which each row is - personal unless asked (`kind_choice`).
    NoteSection(
        key="advantages",
        shape=SHAPE_TEXT_LINKS,
        label="優點 Advantages",
        owners=_all_but(ALL_OWNERS, *_H_READ_OWNERS),
        scope=SCOPE_CATALOG,
        group="reviews",
        mixed=True,
        kind_choice=True,
    ),
    NoteSection(
        key="disadvantages",
        shape=SHAPE_TEXT_LINKS,
        label="缺點 Disadvantages",
        owners=_all_but(ALL_OWNERS, *_H_READ_OWNERS),
        scope=SCOPE_CATALOG,
        group="reviews",
        mixed=True,
        kind_choice=True,
    ),
    NoteSection(
        key="double_edged",
        shape=SHAPE_TEXT_LINKS,
        label="優缺點",
        owners=_all_but(ALL_OWNERS, *_H_READ_OWNERS),
        scope=SCOPE_CATALOG,
        group="reviews",
        mixed=True,
        kind_choice=True,
    ),
    NoteSection(
        # Every owner, the gated types included: for an h-comic or a hentai
        # these two are the whole 評論 card.
        #
        # Every list of 評論 but 我的評價 is a body with any number of links -
        # a remark is often worth its source - while 我的評價 is the one place
        # for my own verdict and stays plain text.
        key="public_reviews",
        shape=SHAPE_TEXT_LINKS,
        label="大眾評價 Public Reviews",
        owners=ALL_OWNERS,
        scope=SCOPE_CATALOG,
        group="reviews",
    ),
    NoteSection(
        key="personal_reviews",
        shape=SHAPE_TEXT,
        label="我的評價 Personal Reviews",
        owners=ALL_OWNERS,
        scope=SCOPE_PERSONAL,
        group="reviews",
    ),
    NoteSection(
        # An episode and what I thought of it - no links: a comment is mine,
        # and a source worth keeping belongs in 大眾評價 or 解析.
        key="episode_comments",
        locator_required=True,
        shape=SHAPE_EPISODE_TEXT,
        label="各集評論 Episode Comments",
        # Not h-game: an h-game is not reviewed part by part.
        owners=("anime", "tv-show", "cartoon", "manga", "game"),
        scope=SCOPE_PERSONAL,
        # An episode with nothing said about it is not a comment.
        desc_required=("anime", "tv-show", "cartoon", "manga", "game"),
        # A manga is cut into chapters and a game into chapters or parts
        # rather than episodes, but the section is the same one: a comment on
        # one segment of the work.
        labels={"manga": "各話評論 Chapter Comments", "game": "各章評論 Part Reviews"},
        locator_placeholder="Episode, e.g. ep 1",
        locator_placeholders={
            "manga": "Chapter, e.g. ch 1",
            "game": "Chapter / Part, e.g. Ch 3",
        },
        group="reviews",
    ),
    NoteSection(
        key="highlights",
        locator_required=True,
        shape=SHAPE_EPISODE_TEXT,
        label="神回/神片段 Highlights",
        owners=("anime",),
        scope=SCOPE_PERSONAL,
        locator_placeholder="Episode(s), e.g. ep 6",
        # The stored data distinguishes a great episode from a great moment or
        # arc, so the section keeps a dropdown even though its siblings do not.
        kinds=HIGHLIGHT_KINDS,
    ),
    NoteSection(
        key="highlight_episodes",
        locator_required=True,
        shape=SHAPE_EPISODE_TEXT,
        label="神回/神片段",
        owners=("tv-show", "cartoon", "manga"),
        scope=SCOPE_PERSONAL,
        labels={"manga": "神回"},
        # TV shows and cartoons draw the same distinction anime does. Manga
        # does not, so it keeps the plain field.
        kinds_by_owner={"tv-show": HIGHLIGHT_KINDS, "cartoon": HIGHLIGHT_KINDS},
        locator_placeholder="Episode(s), e.g. ep 3",
        locator_placeholders={"manga": "Chapter(s), e.g. ch 6"},
    ),
    NoteSection(
        key="highlight_passages",
        shape=SHAPE_TEXT,
        label="神片段",
        owners=("book",),
        scope=SCOPE_PERSONAL,
    ),
    NoteSection(
        key="highlight_moments",
        locator_required=True,
        shape=SHAPE_EPISODE_TEXT,
        label="神場景 Highlights",
        # Not h-game: its highlights are h_game_highlights.
        owners=("game",),
        scope=SCOPE_PERSONAL,
        locator_placeholder="Chapter / Boss, e.g. Ch 3",
    ),
    NoteSection(
        # A KR h-comic's standout scenes, grouped by the female characters in
        # them. KR only: a JP entry is refused a row (owner_where) and renders
        # no card. Personal, like every highlight section. The group order is
        # each account's own, in user_highlight_group_order, written through
        # PUT /api/me/highlight-group-order/{media_id}.
        key="h_comic_highlights",
        shape=SHAPE_STRUCTURED,
        label="亮點 Highlights",
        owners=("h-comic",),
        scope=SCOPE_PERSONAL,
        group_by="female_characters",
        owner_where={"region": ("KR",)},
        fields=(
            NoteField(
                key="female_characters",
                label="Female Characters",
                type=FIELD_NAMES,
                required=True,
            ),
            NoteField(
                key="male_characters",
                label="Male Characters",
                type=FIELD_NAMES,
            ),
            NoteField(
                key="chapter",
                label="Chapter",
                column="locator",
                placeholder="Chapter(s), e.g. 1-5",
            ),
            NoteField(key="location", label="Location"),
            # Tags of H_COMIC_HIGHLIGHT_LABEL_CATEGORY, several per row.
            # h_game_highlights' Label stays free text in `kind`.
            NoteField(
                key="label",
                label="Label",
                type=FIELD_NAMES,
                tag_category=H_COMIC_HIGHLIGHT_LABEL_CATEGORY,
            ),
            NoteField(
                key="usefulness",
                label="Usefulness",
                type=FIELD_SELECT,
                column="status",
                options=H_COMIC_USEFULNESS,
            ),
            NoteField(
                key="description",
                label="Description",
                type=FIELD_TEXTAREA,
                column="content",
            ),
        ),
    ),
    NoteSection(
        # An h-game's standout scenes, grouped by the female characters in
        # them. h_comic_highlights' fields, except that a scene is located by
        # route rather than by chapter, and described the way the entry
        # describes the game rather than by a location: dialogue audio, H 演出形式 and
        # art style, each offering the options of the h_game column that means
        # the same thing. Single-choice where the entry's are multi-choice -
        # the entry says what the game has anywhere, a row says what one scene
        # is. Every h-game takes it, so there is no owner_where. The group
        # order is each account's own, as for h_comic_highlights.
        key="h_game_highlights",
        shape=SHAPE_STRUCTURED,
        label="亮點 Highlights",
        owners=("h-game",),
        scope=SCOPE_PERSONAL,
        group_by="female_characters",
        fields=(
            NoteField(
                key="female_characters",
                label="Female Characters",
                type=FIELD_NAMES,
                required=True,
            ),
            NoteField(
                key="male_characters",
                label="Male Characters",
                type=FIELD_NAMES,
            ),
            NoteField(
                key="route_scene",
                label="Route / Scene",
                column="locator",
                placeholder="Route / Scene, e.g. Route A, scene 3",
            ),
            NoteField(
                key="audio",
                label="Dialogue Audio",
                type=FIELD_SELECT,
                options=H_GAME_AUDIO_AVAILABILITY,
            ),
            NoteField(
                key="h_presentation",
                label="H 演出形式",
                type=FIELD_SELECT,
                options=H_GAME_H_PRESENTATIONS,
            ),
            NoteField(
                key="art_style",
                label="Art Style",
                type=FIELD_SELECT,
                options=H_GAME_ART_STYLES,
            ),
            # A `kind`-backed field with no options is free text.
            NoteField(key="label", label="Label", column="kind"),
            NoteField(
                key="usefulness",
                label="Usefulness",
                type=FIELD_SELECT,
                column="status",
                options=H_COMIC_USEFULNESS,
            ),
            NoteField(
                key="description",
                label="Description",
                type=FIELD_TEXTAREA,
                column="content",
            ),
        ),
    ),
    NoteSection(
        key="analysis",
        shape=SHAPE_TEXT_LINKS,
        label="解析/解惑/討論 Analysis/Discussion",
        owners=_all_but(ALL_OWNERS, *_H_READ_OWNERS),
        scope=SCOPE_CATALOG,
        group="analysis_group",
        # For a game, the last subsection of 評論 Reviews rather than a card
        # of its own - see `groups_by_owner`. It is the only section of
        # `analysis_group` a game has, so that card disappears for games
        # rather than being left holding one thing.
        groups_by_owner=_for_game_owners("reviews"),
    ),
    NoteSection(
        key="cinematography",
        shape=SHAPE_TEXT_LINKS,
        label="分鏡/演出/巧思/細節",
        owners=("anime", "anime-movie", "tv-show", "cartoon", "manga", "series"),
        scope=SCOPE_CATALOG,
        locator_placeholder="Episode(s), e.g. ep 3",
        group="analysis_group",
    ),
    NoteSection(
        key="craft",
        shape=SHAPE_TEXT_LINKS,
        label="巧思",
        owners=("book",),
        scope=SCOPE_CATALOG,
        group="analysis_group",
    ),
    NoteSection(
        key="foreshadowing",
        shape=SHAPE_TEXT_LINKS,
        label="伏筆/前後呼應 Foreshadowing",
        owners=(
            "anime",
            "anime-movie",
            "tv-show",
            "cartoon",
            "manga",
            "book",
        )
        + _SERIES_AND_UP,
        scope=SCOPE_CATALOG,
        locator_placeholder="Episode(s), e.g. ep 3",
        group="analysis_group",
    ),
    NoteSection(
        key="symmetry",
        shape=SHAPE_TEXT_LINKS,
        label="對稱 Symmetry",
        owners=(
            "anime",
            "anime-movie",
            "tv-show",
            "cartoon",
            "manga",
            "book",
        )
        + _SERIES_AND_UP,
        scope=SCOPE_CATALOG,
        locator_placeholder="Episode(s), e.g. ep 3",
        group="analysis_group",
    ),
    NoteSection(
        # What the work has not said yet: a guess at where the story goes or
        # what something means, with the scene it rests on and anyone else who
        # made it. Beside Foreshadowing because a guess is usually read off
        # one, and held by the same owners - the works with a story to guess
        # at. Shared like the rest of 解析, not personal.
        key="speculation",
        shape=SHAPE_TEXT_LINKS,
        label="猜測 Speculation",
        owners=(
            "anime",
            "anime-movie",
            "tv-show",
            "cartoon",
            "manga",
            "book",
        )
        + _SERIES_AND_UP,
        scope=SCOPE_CATALOG,
        locator_placeholder="Episode(s), e.g. ep 3",
        group="analysis_group",
    ),
    NoteSection(
        # A hidden reference: something planted in one scene for a reader to
        # catch, where it plays, and where somebody spotted it. Last in 解析
        # because it is the lightest of them - a find, not a reading. Shaped
        # like the rest of 解析: an episode, a description and any number of
        # URL links.
        #
        # Every entry type outside the gated ones: any work can hide a
        # reference. Series and franchise too, like Foreshadowing beside it:
        # a reference that recurs across a whole series is noted once, on the
        # series, and each entry shows it under its own rows. For a game it
        # sits in 評論 Reviews, right after 解析 Analysis, which moved there
        # for the same reason - a game has no 解析 card of its own.
        key="easter_eggs",
        shape=SHAPE_TEXT_LINKS,
        label="彩蛋/致敬/細節 Easter Eggs/References/Details",
        owners=_all_but(ENTRY_OWNERS, *H_OWNERS) + _SERIES_AND_UP,
        scope=SCOPE_CATALOG,
        locator_placeholder="Episode(s), e.g. ep 3",
        locator_placeholders={
            "anime-movie": "Scene, e.g. 1:02:30",
            "movie": "Scene, e.g. 1:02:30",
            "manga": "Chapter(s), e.g. ch 6",
            "book": "Chapter(s), e.g. ch 6",
            "comic": "Issue(s), e.g. #3",
            "game": "Chapter / Part, e.g. Ch 3",
        },
        group="analysis_group",
        groups_by_owner={"game": "reviews"},
        # An optional Group per row, drawn as one heading per group the way
        # Resources draws its own, with the names suggested from a common
        # option category rather than only from the owner's own rows.
        kind_is_group=True,
        kind_category=EASTER_EGG_GROUP_CATEGORY,
    ),
    # --- 攻略 Guides ------------------------------------------------------
    # Fifteen sections rather than one section with a kind, because each is a
    # list somebody actually keeps separately: which build to run is not the
    # same question as where the collectibles are. All game-only - 屬性&配點
    # means nothing for a book - and all catalogue: a guide is shared.
    #
    # `name_entries` where a row is one NAMED thing and what is known about it
    # (a quest, a build, a boss, an ending); `text_links` where it is advice
    # with sources and no name. Neither shape renders a locator, so "which
    # area" is written as an entry line.
    # --- 攻略 Guides ------------------------------------------------------
    # How it plays and what is worth knowing, which is what somebody opening a
    # guide for the first time wants. The four cards below it are the guide's
    # CONTENT, split by the question each answers; this one is the way in.
    #
    # 攻略 was one card holding fifteen sections, which read as a wall of
    # collapsed headers rather than as a guide. `group` is display-only, so
    # splitting it was a registry edit: no migration, no data change, and each
    # card collapses on its own when empty.
    #
    # 新手 and 玩法系統 are declared here, with the guide, but render in the
    # 介紹 card above 評論: every owner they have is a game, so their `group`
    # says so outright rather than through `groups_by_owner`.
    NoteSection(
        key="beginner",
        shape=SHAPE_TEXT_LINKS,
        label="新手 Beginner",
        owners=("game",),
        scope=SCOPE_CATALOG,
        group="intro_group",
    ),
    NoteSection(
        # What there is to play: the modes, the enhancement and upgrade
        # systems, the pull system, the stages to clear, the style of play.
        # Straight after 新手 Beginner because it is the other half of the way
        # in - Beginner is advice, this is the inventory of what the advice is
        # about. The type says which kind of system a row is.
        key="gameplay_systems",
        shape=SHAPE_STRUCTURED,
        label="玩法系統 Gameplay Systems",
        owners=GAME_OWNERS,
        scope=SCOPE_CATALOG,
        group="intro_group",
        fields=_term_fields(
            typed=True, type_category=GAMEPLAY_SYSTEM_TYPE_CATEGORY
        ),
        groupable_by="type",
    ),
    NoteSection(
        # The first structured section, and the smallest: a control is the
        # button or stick a line of advice is ABOUT, so it reads as a name
        # rather than as the first words of the description. Optional, because
        # plenty of control notes are about the scheme as a whole.
        #
        # The type is optional too, and free text for the reason
        # `_named_thing_fields` gives: movement / combat / menus is one game's
        # split, not every game's. It only matters once the list is long
        # enough to want reading a group at a time, hence `groupable_by`.
        key="controls",
        shape=SHAPE_STRUCTURED,
        label="操作 Controls",
        owners=GAME_OWNERS,
        scope=SCOPE_CATALOG,
        group="guides",
        groupable_by="type",
        fields=(
            NoteField(key="type", label="Type", type=FIELD_SELECT, column="kind"),
            NoteField(
                key="control",
                label="Control",
                column="title",
                placeholder="e.g. L2 + O",
            ),
            NoteField(
                key="description",
                label="Description",
                type=FIELD_TEXTAREA,
                column="content",
            ),
        ),
    ),
    NoteSection(
        # The overflow of the 攻略 group: a guide remark that belongs to no
        # list in particular. 新手 Beginner above it is advice for somebody
        # STARTING; this is everything else, and having it keeps a stray note
        # out of whichever list happens to be open.
        #
        # Order carries no meaning: rows are appended, and can be moved by hand
        # like any list section's.
        #
        # Plain text, no links: a guide note is a remark, and a write-up worth
        # pointing at belongs in 攻略資源 Guide Resources.
        key="guide_notes",
        shape=SHAPE_TEXT,
        label="攻略筆記 Guide Notes",
        owners=GAME_OWNERS,
        scope=SCOPE_CATALOG,
        group="guides",
    ),
    NoteSection(
        # A fact worth knowing: an optional title to find it by, what it
        # says, and where it came from. Any one of the three is a row.
        key="trivia",
        shape=SHAPE_STRUCTURED,
        label="小知識&技巧 Trivia & Tips",
        owners=("game",),
        scope=SCOPE_CATALOG,
        group="guides",
        fields=(
            NoteField(key="title", label="Title", column="title"),
            NoteField(
                key="description",
                label="Description",
                type=FIELD_TEXTAREA,
                column="content",
            ),
            NoteField(key="links", label="Links", type=FIELD_LINKS, column="links"),
        ),
    ),
    # --- 養成&流派 Builds & Growth ----------------------------------------
    # How to build: where the points go, what they unlock, what that adds up
    # to, and who else is in the party. In that order, because that is the
    # order the decisions are actually made in.
    NoteSection(
        # One row is one stat: what it is called, the three public thresholds
        # for it, and where mine currently sits. `my_value` is the only field
        # of any guide section that changes while PLAYING rather than while
        # writing, which is why it alone is quick-editable.
        key="stats_and_points",
        shape=SHAPE_STRUCTURED,
        label="屬性&配點 Stats & Points",
        owners=GAME_OWNERS,
        scope=SCOPE_CATALOG,
        group="builds",
        fields=(
            NoteField(key="name", label="Stat", column="title"),
            # Free text rather than numbers: a threshold is written "40",
            # "40/60" or "soft cap" depending on the game, and a numeric
            # column would refuse the last two.
            # Three bare numbers side by side say nothing, so each tag is
            # named, and the recommended one stands out.
            NoteField(key="min_value", label="Min", view_named=True),
            NoteField(
                key="rec_value", label="Rec", view_named=True, view_accent=True
            ),
            NoteField(key="softmax_value", label="Soft cap", view_named=True),
            NoteField(key="my_value", label="Mine", quick_edit=True, personal=True),
            NoteField(
                key="description",
                label="Description",
                type=FIELD_TEXTAREA,
                column="content",
            ),
        ),
    ),
    NoteSection(
        # What you play AS, chosen before the skills that come with it - hence
        # between 屬性&配點 and 技能. Flat and groupable by type rather than a
        # tree of advancements: most games offer classes from a menu, and a
        # prerequisite fits in 解鎖條件 as prose. Type is free text for the
        # reason `_named_thing_fields` gives (初階 / 進階 / 隱藏 are one game's
        # words); `key_stats` names the stats it scales on, which is the link
        # to 屬性&配點 above.
        key="classes",
        shape=SHAPE_STRUCTURED,
        label="職業 Classes",
        owners=GAME_OWNERS,
        scope=SCOPE_CATALOG,
        group="builds",
        fields=(
            NoteField(key="type", label="Type", type=FIELD_SELECT, column="kind"),
            NoteField(key="name", label="Name", column="title"),
            NoteField(key="role", label="定位 Role"),
            NoteField(key="unlock", label="解鎖條件 Unlock"),
            NoteField(key="key_stats", label="核心屬性 Key stats"),
            NoteField(
                key="description",
                label="Description",
                type=FIELD_TEXTAREA,
                column="content",
            ),
        ),
        groupable_by="type",
    ),
    NoteSection(
        # What is unlocked on a tree, above the 技能 used in play. A talent
        # nests under the one it needs, and a group (a branch) inside another.
        # Three fields only: a level or a cost is one game's idea of a talent,
        # and fits in the remark.
        key="talents",
        shape=SHAPE_STRUCTURED,
        label="天賦 Talents",
        owners=GAME_OWNERS,
        scope=SCOPE_CATALOG,
        group="builds",
        fields=(
            NoteField(
                key="group",
                label="Group",
                type=FIELD_SELECT,
                column="kind",
                suggest_kind_from="talents",
                placeholder="Group > Subgroup",
            ),
            NoteField(key="name", label="Name", column="title"),
            NoteField(
                key="remark", label="Remark", type=FIELD_TEXTAREA, column="content"
            ),
        ),
        require_any=(("name",),),
        hierarchical=True,
        groupable_by="group",
        nested_groups=True,
    ),
    NoteSection(
        key="skills",
        shape=SHAPE_STRUCTURED,
        label="技能 Skills",
        owners=GAME_OWNERS,
        scope=SCOPE_CATALOG,
        group="builds",
        fields=_named_thing_fields(),
        groupable_by="type",
    ),
    NoteSection(
        # One row is one whole build, and the lists inside it are what make it
        # one: a build is its stats AND its armour AND its weapons, not rows
        # that happen to share a name. Those lists are the reason the `fields`
        # blob exists - no column can hold a list of rows. Every list but the
        # stats is type / name / remark, so they read as one loadout.
        key="builds_and_styles",
        shape=SHAPE_STRUCTURED,
        label="配裝&流派 Builds & Styles",
        owners=GAME_OWNERS,
        scope=SCOPE_CATALOG,
        mixed=True,
        group="builds",
        loadout=True,
        groupable_by="style",
        fields=(
            NoteField(
                key="style",
                label="Style",
                type=FIELD_SELECT,
                column="kind",
                suggest_kind_from="builds_and_styles",
            ),
            # A list of builds with nothing to call them cannot be read.
            NoteField(key="name", label="Build", column="title"),
            NoteField(
                key="stats",
                label="Stats",
                type=FIELD_LIST,
                item_fields=(
                    NoteField(
                        key="name", label="Stat", suggest_from="stats_and_points"
                    ),
                    NoteField(key="min_value", label="Min"),
                    NoteField(key="rec_value", label="Rec"),
                ),
            ),
            _loadout_list("armor", "Armor", "equipment"),
            _loadout_list("accessories", "Accessories", "accessories"),
            _loadout_list("weapons", "Weapons", "weapons"),
            _loadout_list("consumables", "Consumables", "consumables"),
            _loadout_list("talents", "天賦", "talents"),
            _loadout_list("skills", "Skills", "skills"),
            NoteField(
                key="description",
                label="Description",
                type=FIELD_TEXTAREA,
                column="content",
            ),
            NoteField(key="links", label="Links", type=FIELD_LINKS, column="links"),
        ),
    ),
    NoteSection(
        # A party rather than a loadout: who is in it, what each one is FOR
        # (定位), and which build each runs. The build is free text and not a
        # pointer at a `builds_and_styles` row - a composition is often
        # written before those rows exist, and a reference that can dangle
        # buys nothing here.
        key="team_composition",
        shape=SHAPE_STRUCTURED,
        label="隊伍組成 Team Composition",
        owners=GAME_OWNERS,
        scope=SCOPE_CATALOG,
        mixed=True,
        group="builds",
        fields=(
            NoteField(key="name", label="Team", column="title"),
            NoteField(
                key="members",
                label="Members",
                type=FIELD_LIST,
                item_fields=(
                    NoteField(key="name", label="Name"),
                    NoteField(key="role", label="定位"),
                    NoteField(key="build", label="Build"),
                    NoteField(key="description", label="Notes"),
                ),
            ),
            NoteField(
                key="description",
                label="Description",
                type=FIELD_TEXTAREA,
                column="content",
            ),
            NoteField(key="links", label="Links", type=FIELD_LINKS, column="links"),
        ),
    ),
    # --- 物品 Items -------------------------------------------------------
    # What to get. Lists that differ in what a row IS rather than in what is
    # known about it, which is why they share one card and, all but 消耗品
    # Consumables, one spec.
    NoteSection(
        key="items",
        shape=SHAPE_STRUCTURED,
        label="道具 Items",
        owners=GAME_OWNERS,
        scope=SCOPE_CATALOG,
        mixed=True,
        group="items_group",
        fields=_named_thing_fields(
            variant=True, collected=True, type_category=ITEM_TYPE_CATEGORY
        ),
        groupable_by="type",
    ),
    NoteSection(
        # What is used up: potions, throwables, buffs. A reference list rather
        # than a checklist, so nothing on a row is the viewer's own: ng_reset
        # only flags the row, and the NG reset has nothing here to clear.
        key="consumables",
        shape=SHAPE_STRUCTURED,
        label="消耗品 Consumables",
        owners=GAME_OWNERS,
        scope=SCOPE_CATALOG,
        mixed=True,
        group="items_group",
        groupable_by="group",
        always_grouped=True,
        fields=(
            NoteField(
                key="group",
                label="Group",
                type=FIELD_SELECT,
                column="kind",
                option_category=CONSUMABLE_GROUP_CATEGORY,
            ),
            NoteField(key="name", label="Name", column="title"),
            NoteField(
                key="description",
                label="Description",
                type=FIELD_TEXTAREA,
                column="content",
            ),
            NoteField(key="links", label="Links", type=FIELD_LINKS, column="links"),
            NG_RESET_FLAG_FIELD,
        ),
    ),
    NoteSection(
        # What is gathered to craft and upgrade with: ores, hides, herbs.
        # Counted like an item, but never reset by a new cycle - see
        # `_named_thing_fields`.
        key="materials",
        shape=SHAPE_STRUCTURED,
        label="素材 Materials",
        owners=GAME_OWNERS,
        scope=SCOPE_CATALOG,
        mixed=True,
        group="items_group",
        fields=_named_thing_fields(
            variant=True,
            collected=True,
            type_category=MATERIAL_TYPE_CATEGORY,
            ng_reset=False,
        ),
        groupable_by="type",
    ),
    NoteSection(
        key="collectibles",
        shape=SHAPE_STRUCTURED,
        label="收集物 Collectibles",
        owners=GAME_OWNERS,
        scope=SCOPE_CATALOG,
        mixed=True,
        group="items_group",
        fields=_named_thing_fields(
            variant=True, collected=True, type_category=COLLECTIBLE_TYPE_CATEGORY
        ),
        groupable_by="type",
    ),
    # --- 裝備&武器 Gear & Weapons ------------------------------------------
    # What is worn and wielded, apart from 物品 because each list runs long.
    # Same spec, plus a 套裝 Set.
    NoteSection(
        # What is worn. Not keyed `gear`: the card owns that key.
        key="equipment",
        shape=SHAPE_STRUCTURED,
        label="裝備 Gear",
        owners=GAME_OWNERS,
        scope=SCOPE_CATALOG,
        mixed=True,
        group="gear",
        fields=_named_thing_fields(
            variant=True,
            collected=True,
            type_category=GEAR_TYPE_CATEGORY,
            extra=(SET_FIELD,),
        ),
        groupable_by="type",
        set_groupable_by="set",
    ),
    NoteSection(
        key="weapons",
        shape=SHAPE_STRUCTURED,
        label="武器 Weapons",
        owners=GAME_OWNERS,
        scope=SCOPE_CATALOG,
        mixed=True,
        group="gear",
        fields=_named_thing_fields(
            variant=True,
            collected=True,
            type_category=WEAPON_TYPE_CATEGORY,
            extra=(SET_FIELD,),
        ),
        groupable_by="type",
        set_groupable_by="set",
    ),
    NoteSection(
        key="accessories",
        shape=SHAPE_STRUCTURED,
        label="飾品 Accessories",
        owners=GAME_OWNERS,
        scope=SCOPE_CATALOG,
        mixed=True,
        group="gear",
        fields=_named_thing_fields(
            variant=True,
            collected=True,
            type_category=ACCESSORY_TYPE_CATEGORY,
            extra=(SET_FIELD,),
        ),
        groupable_by="type",
        set_groupable_by="set",
    ),
    # --- 圖鑑&名詞 Compendium & Terms ------------------------------------
    # Who you meet, and the words you meet: the game's own and the players'.
    # 結局 Endings is a story OUTCOME rather than a guide topic, so it sits in
    # 劇情列表&任務 Story & Quests - which leaves this card cleanly about the cast,
    # the bestiary and the two glossaries.
    NoteSection(
        # NOT `characters`: a `character` table and a /character/:id page
        # already exist, and a bare `characters` note section would read as
        # related to them.
        #
        # No links, deliberately: a character note is about who they are, and
        # the walkthrough that covers them belongs in 攻略資源 Guide Resources.
        key="characters_guide",
        shape=SHAPE_STRUCTURED,
        label="角色 Characters",
        owners=GAME_OWNERS,
        scope=SCOPE_CATALOG,
        mixed=True,
        group="compendium",
        fields=(
            # `group` is what a character belongs TO - a faction, a party, a
            # house, or a role in the story. Free text, so it declares no
            # options; suggested from its own category.
            NoteField(
                key="group",
                label="Group",
                type=FIELD_SELECT,
                column="kind",
                option_category=CHARACTER_GROUP_CATEGORY,
            ),
            NoteField(key="name", label="Name", column="title"),
            NoteField(key="alias", label="Alias"),
            NoteField(
                key="description",
                label="Description",
                type=FIELD_TEXTAREA,
                column="content",
            ),
            MY_REMARK_FIELD,
        ),
        # A cast read one faction at a time, like Skills one type at a time.
        groupable_by="group",
        always_grouped=True,
    ),
    NoteSection(
        key="enemies",
        shape=SHAPE_STRUCTURED,
        label="敵人 Enemies",
        owners=GAME_OWNERS,
        scope=SCOPE_CATALOG,
        mixed=True,
        group="compendium",
        fields=(
            # Free text: "boss", "small boss", "elite", "trash" are one game's
            # vocabulary and the next game's is a different one.
            NoteField(
                key="tier",
                label="Tier",
                type=FIELD_SELECT,
                column="kind",
                option_category=ENEMY_TIER_CATEGORY,
            ),
            NoteField(key="region", label="Region"),
            NoteField(key="name", label="Name", column="title"),
            NoteField(key="alias", label="Alias"),
            NoteField(
                key="description",
                label="Description",
                type=FIELD_TEXTAREA,
                column="content",
            ),
            # Closed, unlike tier and group: this is a fact about my run, not
            # about the game, so the four values are the same everywhere.
            NoteField(
                key="beaten",
                label="Status",
                type=FIELD_SELECT,
                column="status",
                options=ENEMY_STATUSES,
                # Every enemy worth a row is one I have not beaten yet when I
                # write it down, so that is where a viewer with no mark reads.
                default="to beat",
                personal=True,
                # Every enemy resets: 敵人 has no ng_reset field to say no.
                ng_resets=True,
            ),
            MY_REMARK_FIELD,
        ),
        # Bosses apart from the trash, without a second section for each.
        groupable_by="tier",
    ),
    NoteSection(
        # The game's own vocabulary - mechanics, currencies, jargon - as a
        # glossary. Its story counterpart is 劇情名詞 Story Terms: a word the
        # PLOT introduces is looked up while reading the story, not while
        # playing, so it sits in 世界觀 Worldbuilding.
        key="game_terms",
        shape=SHAPE_STRUCTURED,
        label="遊戲名詞 Game Terms",
        owners=GAME_OWNERS,
        scope=SCOPE_CATALOG,
        group="compendium",
        fields=_term_fields(),
    ),
    NoteSection(
        # The players' vocabulary rather than the game's: community slang,
        # abbreviations and memes ("cheese", "pity", "i-frames") that no menu
        # in the game uses. Beside 遊戲名詞 because both are looked up while
        # playing; separate because a reader who meets a word on a forum
        # wants the list the forum's words are in.
        key="player_terms",
        shape=SHAPE_STRUCTURED,
        label="玩家術語 Player Terms",
        owners=("game",),
        scope=SCOPE_CATALOG,
        group="compendium",
        fields=_term_fields(),
    ),
    # --- 劇情列表&任務 Story & Quests -----------------------------------------
    # Four sections rather than one with a kind, for the reason the 待辦
    # buckets below are four: `sort_index` orders rows within one
    # (owner, section) pair, so a kind-tagged single section could not order
    # entries within a strand.
    #
    # An entry nests under another to any depth - a chapter holding scenes
    # holding beats - which is what `note.parent_id` is for. Two or three
    # levels is the expected shape; nothing enforces a limit, because the
    # limit would be arbitrary and the router already refuses a cycle.
    #
    # `require_any` is the rule that makes an entry an entry: it needs an
    # order number OR a name. "3.2" with no name is a placeholder somebody
    # will fill in; "The Lake" with no number is an entry whose position is
    # its parent's business. Neither is worth refusing, and a row with
    # neither is nothing.
    *_story_list_sections(),
    NoteSection(
        # The quests told beside the story. Nestable like the strands above -
        # a quest chain holds its steps as child rows - but a quest is a
        # thing to DO rather than a beat to remember, so it carries where it
        # is, what it needs, who it involves and what it pays, and each
        # viewer's own done status.
        #
        # A strand row is numbered or named; a quest is always named, so the
        # name is required on its own (`require_any` of one, as 地理
        # Geography does) rather than paired with a number it does not have.
        #
        # The type groups the ROOTS: a chain is one type, and a step carrying
        # a type of its own is refused (422), as on every nestable section
        # that is groupable.
        key="side_quests",
        shape=SHAPE_STRUCTURED,
        label="支線任務 Side Quests",
        owners=GAME_OWNERS,
        scope=SCOPE_CATALOG,
        group="story_list",
        hierarchical=True,
        groupable_by="type",
        require_any=(("name",),),
        fields=(
            # Free text, like a collectible's type or an enemy's tier: what a
            # game calls its quests is that game's vocabulary.
            NoteField(
                key="type",
                label="Type",
                type=FIELD_SELECT,
                column="kind",
                option_category=SIDE_QUEST_TYPE_CATEGORY,
            ),
            NoteField(key="name", label="Name", column="title"),
            NoteField(key="region", label="Region"),
            NoteField(key="cautions", label="注意事項 Cautions", type=FIELD_TEXTAREA),
            NoteField(key="prerequisite", label="Prerequisite"),
            # Both NPC fields are names, not character ids, suggested from the
            # names of the owner's own 角色 Characters rows (`suggest_from`).
            # A quest giver nobody wrote a character row for is still named.
            NoteField(
                key="core_npc",
                label="Core NPC",
                suggest_from="characters_guide",
            ),
            NoteField(
                key="other_npcs",
                label="Other NPCs",
                type=FIELD_NAMES,
                suggest_from="characters_guide",
            ),
            # One line per reward, like NG 多周目's points: each is its own
            # item, reorderable on its own.
            NoteField(
                key="rewards",
                label="Rewards",
                type=FIELD_LIST,
                item_fields=(NoteField(key="text", label="Text"),),
            ),
            NoteField(
                key="remark",
                label="Remark",
                type=FIELD_TEXTAREA,
                column="content",
            ),
            NoteField(key="links", label="Links", type=FIELD_LINKS, column="links"),
            NoteField(
                key="done",
                label="Status",
                type=FIELD_SELECT,
                column="status",
                options=QUEST_STATUSES,
                # A quest worth a row is one still to do when it is written
                # down, so that is where a viewer with no mark reads.
                default="to do",
                personal=True,
                # Every quest resets: a new cycle replays them, and the
                # section has no ng_reset field to say otherwise.
                ng_resets=True,
            ),
        ),
    ),
    NoteSection(
        # Last of the card, after the strands and the quests: how the story
        # ends is read once the rest of it has been.
        #
        # Entry order carries no meaning here - endings are a set, not a
        # sequence - but the rows still reorder, because "the one I am going
        # for first" is a reason to move one up that the data cannot express.
        key="endings",
        shape=SHAPE_STRUCTURED,
        label="結局 Endings",
        owners=GAME_OWNERS,
        scope=SCOPE_CATALOG,
        group="story_list",
        fields=(
            NoteField(key="name", label="Name", column="title"),
            NoteField(
                key="completion",
                label="Status",
                type=FIELD_SELECT,
                column="status",
                options=ENDING_STATUSES,
                # An ending written down is one still to reach, so that is
                # where a viewer with no mark reads.
                default="not yet",
                personal=True,
            ),
            NoteField(
                key="description",
                label="Description",
                type=FIELD_TEXTAREA,
                column="content",
            ),
            NoteField(key="links", label="Links", type=FIELD_LINKS, column="links"),
        ),
    ),
    # --- 世界觀 Worldbuilding --------------------------------------------
    # The world, its words, its chronology and its open questions - what the
    # plot stands on rather than what it does.
    NoteSection(
        key="lore",
        shape=SHAPE_TEXT_LINKS,
        label="設定 Lore",
        owners=("game",),
        scope=SCOPE_CATALOG,
        group="worldbuilding",
    ),
    NoteSection(
        # The story's own vocabulary - places, factions, events, invented
        # words - beside the lore it names. 設定 is prose about the
        # world; this is the index of its terms.
        key="story_terms",
        shape=SHAPE_STRUCTURED,
        label="劇情名詞 Story Terms",
        owners=("game",),
        scope=SCOPE_CATALOG,
        group="worldbuilding",
        fields=_term_fields(),
    ),
    NoteSection(
        # Where things are: a region holding areas holding rooms, each a row
        # of its own - the `hierarchical` shape the 劇情列表&任務 lists use. For a
        # game it is part of the world the story happens in, so it sits in
        # 世界觀 above 時間線 Timeline: where, then when. An h-game has no
        # 世界觀, so for it the section is the last of 圖鑑&名詞 Compendium.
        #
        # No links: a place is described rather than sourced, and a map worth
        # keeping belongs in 攻略資源 Guide Resources.
        #
        # Groupable like the cast, but only a top-level row carries a group:
        # the rows under it belong to its group by being under it, so the
        # grouped view groups the roots and draws each one's subtree beneath
        # it. A child carrying a group of its own is refused (422).
        key="geography",
        shape=SHAPE_STRUCTURED,
        label="地理 Geography",
        owners=GAME_OWNERS,
        scope=SCOPE_CATALOG,
        mixed=True,
        group="worldbuilding",
        groups_by_owner={"h-game": "compendium"},
        hierarchical=True,
        groupable_by="group",
        always_grouped=True,
        require_any=(("name",),),
        fields=(
            NoteField(
                key="group",
                label="Group",
                type=FIELD_SELECT,
                column="kind",
                option_category=GEOGRAPHY_GROUP_CATEGORY,
            ),
            NoteField(key="name", label="Name", column="title"),
            NoteField(
                key="description",
                label="Description",
                type=FIELD_TEXTAREA,
                column="content",
            ),
        ),
    ),
    NoteSection(
        # One ordered list of dated events. It was plain `text` on the
        # reasoning that a row wanting a link would mean it should have been
        # text_links - which is exactly what happened, so it is.
        key="timeline",
        shape=SHAPE_TEXT_LINKS,
        label="時間線 Timeline",
        owners=("game",),
        scope=SCOPE_CATALOG,
        group="worldbuilding",
    ),
    NoteSection(
        key="mysteries",
        shape=SHAPE_TEXT_LINKS,
        label="未解之謎 Mysteries",
        owners=("game",),
        scope=SCOPE_CATALOG,
        group="worldbuilding",
    ),
    NoteSection(
        # The overflow that keeps a stray story observation out of Analysis.
        # Here rather than in 劇情列表&任務, whose sections are all lists of
        # named entries.
        key="story_other",
        shape=SHAPE_TEXT_LINKS,
        label="其他 Other",
        owners=("game",),
        scope=SCOPE_CATALOG,
        group="worldbuilding",
    ),
    # --- NG 多周目 --------------------------------------------------------
    # Starting the game over. Unlike 世界觀 above it describes how the game
    # PLAYS, so it reaches h-game too, where a new cycle is how the remaining
    # routes and scenes are reached.
    NoteSection(
        key="ng_flow",
        shape=SHAPE_STRUCTURED,
        label="流程 Flow",
        owners=GAME_OWNERS,
        scope=SCOPE_CATALOG,
        group="ng_plus",
        fields=_ng_plus_fields(typed=False),
    ),
    NoteSection(
        key="ng_carried_over",
        shape=SHAPE_STRUCTURED,
        label="繼承內容 Carried Over",
        owners=GAME_OWNERS,
        scope=SCOPE_CATALOG,
        group="ng_plus",
        fields=_ng_plus_fields(),
        groupable_by="type",
    ),
    NoteSection(
        key="ng_before_starting",
        shape=SHAPE_STRUCTURED,
        label="新周目前需完成 Before Starting",
        owners=GAME_OWNERS,
        scope=SCOPE_CATALOG,
        group="ng_plus",
        fields=_ng_plus_fields(),
        groupable_by="type",
    ),
    # What I mean to do on my next playthrough. Personal, like the todo
    # buckets: a plan is one person's. text_links so a goal can carry the
    # guide link it came from.
    NoteSection(
        key="ng_goals",
        shape=SHAPE_TEXT_LINKS,
        label="下周目目標 NG+ Goals",
        owners=GAME_OWNERS,
        scope=SCOPE_PERSONAL,
        group="ng_plus",
    ),
    # --- 待辦 Todo --------------------------------------------------------
    # Four sections rather than one section with a kind, because ordering is
    # PER SECTION: sort_index orders rows within one (owner, section) pair and
    # PATCH /api/notes/reorder renumbers the whole section, so a kind-tagged
    # single section could not order items within a bucket. Moving an item
    # between buckets is therefore a PATCH of `section`, which appends it to
    # the end of the bucket it lands in; `quick_move` is what offers that move
    # on each row without opening it.
    #
    # Personal, not catalogue: a backlog is one person's. text_links so an item
    # can carry the guide link that prompted it.
    NoteSection(
        key="todo_now",
        shape=SHAPE_TEXT_LINKS,
        label="現在進行 Doing now",
        owners=GAME_OWNERS,
        scope=SCOPE_PERSONAL,
        group="todo",
        quick_move=True,
    ),
    NoteSection(
        key="todo_next",
        shape=SHAPE_TEXT_LINKS,
        label="接下來 To do next",
        owners=GAME_OWNERS,
        scope=SCOPE_PERSONAL,
        group="todo",
        quick_move=True,
    ),
    NoteSection(
        key="todo_later",
        shape=SHAPE_TEXT_LINKS,
        label="未來 To do in the future",
        owners=GAME_OWNERS,
        scope=SCOPE_PERSONAL,
        group="todo",
        quick_move=True,
    ),
    NoteSection(
        key="todo_maybe",
        shape=SHAPE_TEXT_LINKS,
        label="可能 Might do",
        owners=GAME_OWNERS,
        scope=SCOPE_PERSONAL,
        group="todo",
        quick_move=True,
    ),
    # The save slots of my run: what each one is, which are the checkpoints
    # worth going back to, and which slot each was copied from. Last in 待辦,
    # and personal like the buckets above it - a save is one person's.
    NoteSection(
        key="saves",
        shape=SHAPE_STRUCTURED,
        label="存檔 Saves",
        owners=GAME_OWNERS,
        scope=SCOPE_PERSONAL,
        group="todo",
        require_any=(("number", "name"),),
        fields=(
            # Free text, like a story strand's No.: a slot is "3" in one game and
            # "Auto 2" or "Quick" in the next.
            NoteField(
                key="number",
                label="No.",
                column="locator",
                placeholder="This save's slot number",
            ),
            NoteField(key="name", label="Name", column="title"),
            NoteField(
                key="checkpoint",
                label="Checkpoint",
                type=FIELD_SELECT,
                column="kind",
                options=SAVE_CHECKPOINTS,
                default="regular",
            ),
            NoteField(
                key="note", label="Note", type=FIELD_TEXTAREA, column="content"
            ),
            # The slot this save was copied or continued from. In `fields`:
            # no `note` column means that.
            NoteField(
                key="based_on",
                label="Based on slot",
                placeholder="Slot number it was copied from",
            ),
            # Where in the choice graph this save sits. In `fields`, like
            # based_on; many saves may sit on one node.
            NoteField(key="choice_node", label="At node", type=FIELD_CHOICE_NODE),
        ),
    ),
    # --- 音樂 Music -------------------------------------------------------
    # The sections below form the music group, and the page renders that run
    # inside one card. The four song lists stay separate registry entries
    # rather than one section with an OP/ED/OST dropdown: a work has its own
    # list of OP rows, and folding the lists into one would make "which OPs do
    # I still need?" a filter rather than a section.
    #
    # Two levels of status, both kept: every song carries one of
    # MUSIC_STATUSES, and every LIST carries one of MUSIC_TYPE_STATUSES in its
    # music_status row - "All Done" is a claim about the list that no single
    # song can make.
    NoteSection(
        # One row per (anime, song list), created with the anime and keyed by
        # `kind`. Rows rather than four columns on `anime` so the status lives
        # beside the songs it describes - in the Note tab, the notes API and
        # the music card - and so a fifth list is a registry entry. Unique per
        # (media_id, kind) in the database too: ix_note_one_music_status_per_kind.
        key=MUSIC_STATUS_SECTION,
        shape=SHAPE_MUSIC_STATUS,
        label="音樂狀態 Music Status",
        owners=("anime",),
        scope=SCOPE_CATALOG,
        group="music",
        kinds=MUSIC_TYPE_KEYS,
        statuses=MUSIC_TYPE_STATUSES,
        default_status=MUSIC_TYPE_STATUS_DEFAULT,
        one_per_kind=True,
        hidden=True,
        # The row - which list - is catalogue, one per anime per list; how
        # far MY tracking of the list has got is mine (see _SONG_LIST).
        personal_status=True,
        status_granted="music_status",
    ),
    NoteSection(
        key="op",
        label="OP",
        kind_category=SONG_TYPE_CATEGORY,
        default_kind="normal",
        **_SONG_LIST,
    ),
    NoteSection(
        key="ed",
        label="ED",
        kind_category=SONG_TYPE_CATEGORY,
        default_kind="normal",
        **_SONG_LIST,
    ),
    NoteSection(
        # No Song Type: an insert song is whatever cut plays in that episode,
        # so "which version" has no answer separate from the episode itself.
        key="insert_songs",
        label="插入曲 Insert Song",
        **_SONG_LIST,
    ),
    NoteSection(
        # A list of songs like the other three, with no Song Type - an OST is
        # the soundtrack, not a cut of one theme. It was one structured row per
        # anime (a type and a status) until the list-level status moved into
        # music_status; that row's status is the OST's music_status now.
        key="ost",
        label="OST",
        **_SONG_LIST,
    ),
    NoteSection(
        key="op_ed_changes",
        locator_required=True,
        shape=SHAPE_EPISODE_TEXT,
        label="OP/ED 變動",
        owners=("anime", "tv-show", "cartoon"),
        scope=SCOPE_CATALOG,
        group="music",
        kinds=OP_ED_KINDS,
        locator_placeholder="Episode(s), e.g. ep 3",
        takes_links=True,
    ),
    NoteSection(
        key="extended_episodes",
        locator_required=True,
        shape=SHAPE_EPISODE_TEXT,
        label="加長",
        owners=("anime", "tv-show", "cartoon"),
        scope=SCOPE_CATALOG,
        locator_placeholder="Episode(s), e.g. ep 3",
    ),
    NoteSection(
        key="adaptation",
        shape=SHAPE_TEXT_LINKS,
        label="改編 Adaptation",
        owners=("anime", "anime-movie", "tv-show", "cartoon", "book")
        + _SERIES_AND_UP,
        scope=SCOPE_CATALOG,
        desc_required=("anime", "anime-movie", "book"),
    ),
    # --- 資源&工具 Resources & Tools ---------------------------------------
    # Things outside the game itself: somebody else's walkthrough, and the
    # mods and tools you run alongside it. A mod was never a guide - the
    # registry said so where `mods_and_tools` used to sit - and
    # `guide_resources` had no card of its own to be in, so pairing them gives
    # both a home.
    #
    # For a game and an h-game the card also holds the site-wide `resources`
    # section, declared right after these two. Still distinct in key AND
    # label: two subsections reading "Resources" in one card would be
    # unreadable.
    NoteSection(
        # Where `builds_and_mods`'s Mod and Tool rows went. A mod is not a
        # guide, so it is not folded into one of the sections above; Mod and
        # Tool stay one field on one section because they are the same shape.
        key="mods_and_tools",
        shape=SHAPE_STRUCTURED,
        label="模組&工具 Mods & Tools",
        owners=GAME_OWNERS,
        scope=SCOPE_CATALOG,
        group="tools",
        fields=(
            # Carried over from the section's old `kinds` dropdown, which
            # every existing row is tagged with. Dropping it would throw that
            # away, and "is this a mod or a tool" is still the first thing
            # somebody scanning the list wants to know.
            NoteField(
                key="type",
                label="Type",
                type=FIELD_SELECT,
                column="kind",
                options=MOD_KINDS,
            ),
            NoteField(key="name", label="Name", column="title"),
            NoteField(key="developer", label="Developer"),
            NoteField(
                key="description",
                label="Description",
                type=FIELD_TEXTAREA,
                column="content",
            ),
            NoteField(
                key="status",
                label="Status",
                type=FIELD_SELECT,
                column="status",
                options=MOD_STATUSES,
                personal=True,
                granted="mod_status",
            ),
        ),
        groupable_by="type",
    ),
    NoteSection(
        # A pointer to somebody else's walkthrough. It sat inside the 攻略
        # group while that group WAS the guide; now that the thirteen
        # sections above hold the guide's content, a list of other people's
        # guides is a different kind of thing - it is where the guide came
        # from, not part of it.
        #
        # So it sits in 資源&工具, immediately before the site-wide
        # `resources` section it mirrors. Deliberately NOT keyed or labelled
        # `resources`: two cards reading "Resources" on one page would be
        # unreadable, which is why the keys and the labels both differ.
        #
        # Order carries no meaning: rows are appended, and can be moved by hand
        # like any list section's.
        key="guide_resources",
        shape=SHAPE_STRUCTURED,
        label="攻略資源 Guide Resources",
        owners=GAME_OWNERS,
        scope=SCOPE_CATALOG,
        mixed=True,
        group="tools",
        # An optional group - "wikis", "videos", "one person's guides" - the
        # card is drawn grouped by. Free text, suggested from its own common
        # option category.
        groupable_by="group",
        always_grouped=True,
        fields=(
            NoteField(
                key="group",
                label="Group",
                type=FIELD_SELECT,
                column="kind",
                option_category=GUIDE_RESOURCE_GROUP_CATEGORY,
            ),
            NoteField(key="name", label="Name", column="title"),
            NoteField(
                key="description",
                label="Description",
                type=FIELD_TEXTAREA,
                column="content",
            ),
            NoteField(key="links", label="Links", type=FIELD_LINKS, column="links"),
        ),
    ),
    NoteSection(
        key="resources",
        shape=SHAPE_NAME_LINKS,
        label="資源 Resources",
        # Every entry and group, and the five entities: a studio's or a
        # seiyuu's wiki, interviews and fan sites are lists of links as much
        # as a work's are.
        owners=ALL_OWNERS + ENTITY_OWNERS,
        scope=SCOPE_CATALOG,
        mixed=True,
        # Its own card everywhere but on a game or an h-game, where it is the last
        # subsection of 資源&工具 Resources & Tools beside 攻略資源 - the two
        # lists of somebody else's material read as one. A group resolved for
        # the owner wins over `standalone` (schemas.note.section_out).
        standalone=True,
        groups_by_owner=_for_game_owners("tools"),
        # An optional Group per row; the card draws one heading per group.
        # Suggested from a common option category, as 彩蛋's is, besides the
        # owner's own groups.
        kind_is_group=True,
        kind_category=RESOURCE_GROUP_CATEGORY,
    ),
    NoteSection(
        key="questions",
        shape=SHAPE_EPISODE_TEXT,
        label="問題 Questions",
        owners=_all_but(ALL_OWNERS, *_H_READ_OWNERS),
        scope=SCOPE_PERSONAL,
        # The locator here is not an episode: it is whatever prompted the
        # question - an episode, a scene, an interview. Optional, because
        # plenty of questions are about the work as a whole.
        locator_placeholder="Source, e.g. ep 3",
        # The mirror of locator_required: a source with no question attached
        # says nothing, so the body is what cannot be missing.
        desc_required=_all_but(ALL_OWNERS, *_H_READ_OWNERS),
        standalone=True,
    ),
    NoteSection(
        key="quotes",
        shape=SHAPE_EXTERNAL,
        label="名言 Quotes",
        # A quote is said in a specific work, so it stays entry-only - see the
        # class docstring in app/models/quote.py.
        owners=_all_but(ENTRY_OWNERS, *H_OWNERS),
        # Universal: shared, unfiltered, no per-user copies. Backed by the
        # `quote` table, so there is no `note` row to scope.
        scope=None,
        group="quotes_memes",
    ),
    NoteSection(
        key="memes",
        shape=SHAPE_EXTERNAL,
        label="梗/迷因 Memes",
        # A running gag often spans a franchise, so meme already allows all ten.
        owners=_all_but(ALL_OWNERS, *H_OWNERS),
        # Universal, like quotes, and backed by the `meme` table.
        scope=None,
        group="quotes_memes",
    ),
)

_BY_KEY = {s.key: s for s in NOTE_SECTIONS}


def _check_group_by(section: NoteSection) -> None:
    """A section's `group_by` must name one of its own `names` fields."""
    if section.group_by is None:
        return
    target = next((f for f in section.fields if f.key == section.group_by), None)
    if target is None or target.type != FIELD_NAMES or target.column:
        raise ValueError(
            f"Section '{section.key}' groups by '{section.group_by}', which is "
            "not one of its `names` fields."
        )


def _check_always_grouped(section: NoteSection) -> None:
    """`always_grouped` fixes the `groupable_by` view, so it needs one."""
    if section.always_grouped and not section.groupable_by:
        raise ValueError(
            f"Section '{section.key}' is always_grouped with no groupable_by."
        )


def _check_set_groupable_by(section: NoteSection) -> None:
    """
    `set_groupable_by` is the alternative to a `groupable_by` view, so it needs
    one and a toggle to reach it, and names one of the section's own free-text
    `text` fields stored in `fields`.
    """
    if section.set_groupable_by is None:
        return
    if not section.groupable_by or section.always_grouped or section.hierarchical:
        raise ValueError(
            f"Section '{section.key}' is set_groupable_by without a toggled, "
            "flat groupable_by."
        )
    target = next(
        (f for f in section.fields if f.key == section.set_groupable_by), None
    )
    if target is None or target.type != FIELD_TEXT or target.column or target.personal:
        raise ValueError(
            f"Section '{section.key}' is set_groupable_by "
            f"'{section.set_groupable_by}', which is not one of its free-text "
            "`text` fields stored in `fields`."
        )


def _check_groupable_by(section: NoteSection) -> None:
    """
    A section's `groupable_by` must name one of its own `select` fields - and,
    on a hierarchical section, a column-backed one.

    A hierarchical section groups its ROOTS and draws each subtree under its
    root, and only a root may carry the value - a rule the schema layer
    enforces by reading the field. A column keeps that value readable from
    the row alone, the same way for every reader of the tree.
    """
    if section.groupable_by is None:
        return
    target = next(
        (f for f in section.fields if f.key == section.groupable_by), None
    )
    if target is None or target.type != FIELD_SELECT:
        raise ValueError(
            f"Section '{section.key}' is groupable by '{section.groupable_by}', "
            "which is not one of its `select` fields."
        )
    if section.hierarchical and not target.column:
        raise ValueError(
            f"Section '{section.key}' nests, so the field it is groupable by "
            f"('{section.groupable_by}') must be stored in a column."
        )


def _check_nested_groups(section: NoteSection) -> None:
    """Nested groups group a tree's roots by a path, so they need both."""
    if section.nested_groups and not (section.hierarchical and section.groupable_by):
        raise ValueError(
            f"Section '{section.key}' has nested groups but is not both "
            "hierarchical and groupable."
        )


def _check_option_categories(section: NoteSection) -> None:
    """A field's `option_category` suggests over free text, so it sits only on
    a `select` that declares no closed `options`."""
    for f in section.fields:
        if f.option_category and (f.type != FIELD_SELECT or f.options):
            raise ValueError(
                f"Section '{section.key}' field '{f.key}' declares an "
                "option_category but is not a free-text select."
            )


def _check_tag_category(section: NoteSection) -> None:
    """A field's `tag_category` makes its values tags, so it sits only on a
    `names` field stored in `fields`, and never beside `option_category`."""
    for f in section.fields:
        if f.tag_category and (
            f.type != FIELD_NAMES or f.column or f.option_category or f.suggest_from
        ):
            raise ValueError(
                f"Section '{section.key}' field '{f.key}' names a "
                "tag_category but is not a names field of its own."
            )


def _check_suggest_from(section: NoteSection) -> None:
    """
    A field's `suggest_from` names a section whose rows are named, held by
    every owner this section is, so the suggestions exist wherever the field
    does; and the field itself is free text - a `text` field or a `names`
    list - since a closed select has nothing to suggest over.

    `suggest_kind_from` is held to the same, over the section's types: its
    source needs a `kind`-backed field, and the field itself may also be a
    free-text select, which is what a type usually is. Both may sit on a
    field of a nested list.
    """
    nested = [item for f in section.fields for item in f.item_fields]
    for f in (*section.fields, *nested):
        if f.suggest_kind_from is None:
            continue
        source = _BY_KEY.get(f.suggest_kind_from)
        if f.type not in (FIELD_TEXT, FIELD_SELECT) or f.options or f.option_category:
            raise ValueError(
                f"Section '{section.key}' field '{f.key}' suggests from a "
                "section's types but is not a free-text field."
            )
        if (
            source is None
            or not any(g.column == "kind" for g in source.fields)
            or not set(section.owners) <= set(source.owners)
        ):
            raise ValueError(
                f"Section '{section.key}' field '{f.key}' suggests from "
                f"'{f.suggest_kind_from}', which holds no types for its owners."
            )
    for f in (*section.fields, *nested):
        if f.suggest_from is None:
            continue
        source = _BY_KEY.get(f.suggest_from)
        if f.type not in (FIELD_TEXT, FIELD_NAMES) or f.column:
            raise ValueError(
                f"Section '{section.key}' field '{f.key}' suggests from a "
                "section but is not a free-text field of its own."
            )
        if (
            source is None
            or not any(g.column == "title" for g in source.fields)
            or not set(section.owners) <= set(source.owners)
        ):
            raise ValueError(
                f"Section '{section.key}' field '{f.key}' suggests from "
                f"'{f.suggest_from}', which holds no named rows for its owners."
            )


def _check_kind_category(section: NoteSection) -> None:
    """Free-text kinds and a closed `kinds` list are two answers to one
    question; a section declares one or the other."""
    if section.kind_category and (section.kinds or section.kinds_by_owner):
        raise ValueError(
            f"Section '{section.key}' declares both a kind_category and kinds."
        )
    # A kind_category beside a group is the group's suggestions, not a
    # second meaning of kind, so the two combine.
    if section.kind_is_group and (section.kinds or section.kinds_by_owner):
        raise ValueError(
            f"Section '{section.key}' makes kind a group and also declares kinds."
        )


def _check_type_status(section: NoteSection) -> None:
    """A section's `type_status_section` must be a `one_per_kind` section
    whose kinds include this section's key."""
    if section.type_status_section is None:
        return
    target = _BY_KEY.get(section.type_status_section)
    if target is None or not target.one_per_kind or section.key not in target.kinds:
        raise ValueError(
            f"Section '{section.key}' points at type status section "
            f"'{section.type_status_section}', which holds no row for it."
        )


PERSONAL_STATUS_KEY = "status"


def personal_values(section: NoteSection) -> tuple[PersonalValue, ...]:
    """
    Every personal value a row of `section` carries, in field order and the
    section-level status last. Empty for a section that is catalogue through
    and through - which is every section but the eleven that split into a
    catalogue row and personal values
    (docs/notes/decisions/2026-11-13-note-marks.md), and every personal-scope section (its rows are already one
    account's).
    """
    found = [
        PersonalValue(
            key=f.key,
            column=f.column,
            options=f.options,
            default=f.default,
            granted=f.granted,
            ng_resets=f.ng_resets,
        )
        for f in section.fields
        if f.personal
    ]
    if section.personal_status:
        found.append(
            PersonalValue(
                key=PERSONAL_STATUS_KEY,
                column="status",
                options=section.statuses,
                default=section.default_status,
                granted=section.status_granted,
                ng_resets=False,
            )
        )
    return tuple(found)


def _check_personal(section: NoteSection) -> None:
    """
    A personal value is only ever a plain value on a catalogue row: never
    required (a catalogue write cannot carry it), never what the row is
    grouped or keyed by, never inside a nested list, and a section-level
    personal status needs a status vocabulary and no field spec claiming the
    same column. `granted` and `ng_resets` mean nothing off a personal field.
    """
    def refuse(what: str):
        raise ValueError(f"Section '{section.key}': {what}.")

    for f in section.fields:
        if (f.granted or f.ng_resets) and not f.personal:
            refuse(f"field '{f.key}' is granted or NG-reset but not personal")
        for item in f.item_fields:
            if item.personal or item.granted or item.ng_resets:
                refuse(f"a nested field of '{f.key}' cannot be personal")
        if not f.personal:
            continue
        if f.required:
            refuse(f"personal field '{f.key}' cannot be required")
        if f.type not in (FIELD_TEXT, FIELD_TEXTAREA, FIELD_SELECT):
            refuse(f"personal field '{f.key}' must be text, a textarea or a select")
        if f.key in (section.group_by, section.groupable_by) or any(
            f.key in group for group in section.require_any
        ):
            refuse(f"personal field '{f.key}' cannot group or carry a row")
    if section.status_granted and not section.personal_status:
        refuse("status_granted without personal_status")
    if section.personal_status and (not section.statuses or section.fields):
        refuse("a personal status needs `statuses` and no field spec")
    if personal_values(section) and section.scope != SCOPE_CATALOG:
        refuse("personal values sit on catalogue rows only")


def _check_shown_when(section: NoteSection) -> None:
    """
    A `shown_when` names a closed select of the same section and one of its
    options, so the page can always answer it from the row it is drawing.
    """
    for f in section.fields:
        if f.shown_when is None:
            continue
        key, value = f.shown_when
        # Not field_by_key: it is defined below this module's import checks.
        steer = next((g for g in section.fields if g.key == key), None)
        if steer is None or steer.type != FIELD_SELECT or not steer.options:
            raise ValueError(
                f"Section '{section.key}': field '{f.key}' has a shown_when "
                f"naming '{key}', which is not a closed select of the section."
            )
        if value not in steer.options:
            raise ValueError(
                f"Section '{section.key}': field '{f.key}' has a shown_when "
                f"value '{value}' that '{key}' does not offer."
            )


def _check_view_labels(section: NoteSection) -> None:
    """`view_labels` relabels values of a closed select, so it names them."""
    for f in section.fields:
        if f.view_labels is None:
            continue
        if f.type != FIELD_SELECT or not f.options:
            raise ValueError(
                f"Section '{section.key}': field '{f.key}' has view_labels "
                "but is not a closed select."
            )
        for value, _label in f.view_labels:
            if value not in f.options:
                raise ValueError(
                    f"Section '{section.key}': field '{f.key}' has view_labels "
                    f"naming '{value}', which it does not offer."
                )


def _check_mixed(section: NoteSection) -> None:
    """
    `mixed` sits on catalogue sections only - a personal section's rows are
    already one account's, and an external one stores no `note` row - and
    never on a singleton or a `one_per_kind` section, whose one row per owner
    (per kind) has no room for a second kind of row.
    """
    if section.kind_choice and not section.mixed:
        raise ValueError(f"Section '{section.key}' has a kind choice but is not mixed.")
    if not section.mixed:
        return
    if section.scope != SCOPE_CATALOG:
        raise ValueError(f"Section '{section.key}' is mixed but not catalogue.")
    if section.singleton or section.one_per_kind:
        raise ValueError(f"Section '{section.key}' is mixed and holds one row.")


for _section in NOTE_SECTIONS:
    _check_group_by(_section)
    _check_mixed(_section)
    _check_groupable_by(_section)
    _check_always_grouped(_section)
    _check_set_groupable_by(_section)
    _check_nested_groups(_section)
    _check_option_categories(_section)
    _check_suggest_from(_section)
    _check_tag_category(_section)
    _check_kind_category(_section)
    _check_type_status(_section)
    _check_personal(_section)
    _check_shown_when(_section)
    _check_view_labels(_section)

# The music_status kinds and the lists pointing at it must be the same set:
# a list with no status row would show no bar, a status with no list a stray.
if set(_BY_KEY[MUSIC_STATUS_SECTION].kinds) != {
    s.key for s in NOTE_SECTIONS if s.type_status_section == MUSIC_STATUS_SECTION
}:
    raise ValueError("music_status kinds and the song lists disagree.")


def _check_links_field(section: NoteSection) -> None:
    """A links field is the `links` column: one place a row's links live."""
    for f in section.fields:
        if f.type == FIELD_LINKS and f.column != "links":
            raise ValueError(
                f"Section '{section.key}' field '{f.key}' is a links field "
                "not stored in the `links` column."
            )


for _section in NOTE_SECTIONS:
    _check_links_field(_section)


def takes_links(section: NoteSection) -> bool:
    """
    Whether rows of this section carry links at all. Every one that does
    holds them as titled pairs, `{"text": str | None, "url": str}` - one shape
    for every section, so no reader has to ask which a row is in.

    text_links, name_links and music_track take links by construction; an
    episode_text section takes them where it says `takes_links`, and a
    structured one where its spec has a links field.
    """
    if section.shape in (SHAPE_TEXT_LINKS, SHAPE_NAME_LINKS, SHAPE_MUSIC_TRACK):
        return True
    if section.shape == SHAPE_EPISODE_TEXT:
        return section.takes_links
    if section.shape == SHAPE_STRUCTURED:
        return any(f.type == FIELD_LINKS for f in section.fields)
    return False


def as_link_pairs(links: list | None) -> list | None:
    """
    URL strings as pairs with no text; pairs and None pass through. What a
    link written before every link was a pair reads as - a Google Sheet
    backed up before then, or a page still running the older bundle.
    """
    if not links:
        return links
    return [{"text": None, "url": l} if isinstance(l, str) else l for l in links]

# The field-level suggestion categories (`NoteField.option_category`), in
# registry order - the "Note Suggestion" group of the common options (see
# COMMON_OPTION_CATEGORIES in credit_roles.py). A category with no value yet
# is still listed: the constant, not a row, is what puts it in a picker.
NOTE_SUGGESTION_CATEGORIES: tuple[str, ...] = tuple(
    dict.fromkeys(
        f.option_category
        for s in NOTE_SECTIONS
        for f in s.fields
        if f.option_category
    )
)

# The tag categories of note fields (`NoteField.tag_category`): {category:
# the owner types of the sections whose fields name it}, in registry order.
# Tag categories, so credit_roles puts them in TAG_CATEGORIES and not among
# the common options, and gated_types withholds one whose owners are all
# gated types a session cannot see.
NOTE_TAG_CATEGORIES: dict[str, tuple[str, ...]] = {}
for _s in NOTE_SECTIONS:
    for _f in _s.fields:
        if _f.tag_category:
            NOTE_TAG_CATEGORIES[_f.tag_category] = tuple(
                dict.fromkeys(NOTE_TAG_CATEGORIES.get(_f.tag_category, ()) + _s.owners)
            )


def tag_field(section_key: str, field_key: str) -> "NoteField | None":
    """The field `field_key` of `section_key` when it is a tag field."""
    section = section_by_key(section_key)
    if section is None:
        return None
    field = field_by_key(section, field_key)
    return field if field is not None and field.tag_category else None


# Every system_option category the registry draws suggestions from - the
# field-level ones above and the section-level kind_category and
# link_text_category - in registry order. Unioned into
# credit_roles.OPTION_CATEGORIES so the Options form offers them before any
# has a value.
NOTE_OPTION_CATEGORIES: tuple[str, ...] = tuple(
    dict.fromkeys(
        category
        for s in NOTE_SECTIONS
        for category in (
            s.kind_category,
            s.link_text_category,
            *(f.option_category for f in s.fields),
        )
        if category
    )
)

PERSONAL_SECTIONS: frozenset[str] = frozenset(
    s.key for s in NOTE_SECTIONS if s.scope == SCOPE_PERSONAL
)
CATALOG_SECTIONS: frozenset[str] = frozenset(
    s.key for s in NOTE_SECTIONS if s.scope == SCOPE_CATALOG
)
# The catalogue sections that also hold personal rows (`mixed`).
MIXED_SECTIONS: frozenset[str] = frozenset(s.key for s in NOTE_SECTIONS if s.mixed)

def sections_by_scope(scope: str) -> list[NoteSection]:
    """Every section of one scope, in display order."""
    return [s for s in NOTE_SECTIONS if s.scope == scope]


def section_by_key(key: str) -> NoteSection | None:
    """The section with this key, or None if it is not a known section."""
    return _BY_KEY.get(key)


def sections_for(owner_type: str) -> list[NoteSection]:
    """Every section that applies to this owner type, in display order."""
    return [s for s in NOTE_SECTIONS if owner_type in s.owners]


def label_for(section: NoteSection, owner_type: str) -> str:
    """This section's label for this owner, falling back to the default."""
    return section.labels.get(owner_type, section.label)


def kinds_for(section: NoteSection, owner_type: str) -> tuple[str, ...]:
    """This section's allowed kinds for this owner, falling back to the default."""
    return section.kinds_by_owner.get(owner_type, section.kinds)


def group_for(section: NoteSection, owner_type: str) -> str | None:
    """This section's group for this owner, falling back to the default."""
    return section.groups_by_owner.get(owner_type, section.group)


def group_by_key(key: str) -> NoteGroup | None:
    """The group with this key, or None if it is not a known group."""
    return _GROUPS_BY_KEY.get(key)


def locator_for(section: NoteSection, owner_type: str) -> str | None:
    """This section's locator label for this owner, else the default."""
    return section.locator_placeholders.get(owner_type, section.locator_placeholder)


def fields_for(section: NoteSection) -> tuple[NoteField, ...]:
    """This section's field spec, empty for every non-structured shape."""
    return section.fields


def field_by_key(section: NoteSection, key: str) -> NoteField | None:
    """One field of a structured section, or None if it declares no such field."""
    for f in section.fields:
        if f.key == key:
            return f
    return None


def column_field_map(section: NoteSection) -> dict[str, NoteField]:
    """The section's column-backed fields, keyed by the column they claim."""
    return {f.column: f for f in section.fields if f.column}


def json_fields(section: NoteSection) -> tuple[NoteField, ...]:
    """The section's fields stored inside the `fields` JSONB blob."""
    return tuple(f for f in section.fields if not f.column)
