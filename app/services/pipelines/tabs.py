"""
The one registry of Google Sheets tabs.

Backup writes tabs and Pull restores them from this list, so the tab name,
the model, the parser and the restore order are declared exactly once. They
used to live in three hand-maintained places (Backup's 26 blocks, Pull's
MODEL_MAP/PARSER_MAP, Pull's order list) that had already drifted.

Order is the RESTORE order and is STRICT. It used to be strict by convention:
most references were FK-less (media_type, entry_id) pairs, so an out-of-order
restore produced quiet orphans. Steps 0-2 of the multi-user work replaced
those with real foreign keys, so the same mistake now raises a
ForeignKeyViolation at the tab's commit and rolls back every row on that tab -
for User Media List, every user's entire list.

The chains that must hold, all pinned by tests/api/test_sheet_restore_order.py:

    Users            -> User Media List      (user_media_list.user_id)
    Media            -> User Media List      (user_media_list.media_id)
    Media            -> the media tabs       (detail.system_id -> media)
    Collection -> Franchise -> Series -> Media
    Order List -> Section -> Item
    Person / Studio / Publisher / Character / Content Label -> the media tabs
    Character -> Character Identity -> Character Casting
    Users, the three tiers, Character / Person / Studio / Publisher
                     -> User Rating
    Users, Book Unit -> User Book Unit Rating
    Users, H-Comic, H-Game -> User Highlight Group Order
    Users, Note      -> Note Mark
    Users, Quote, Meme -> User Favorite
    Collection, Franchise, Series, Media -> Needs Work

Users is first because nothing points at it and Plan Next, Seasonal and Game
Copy all carry a NOT NULL user_id.
"""

from dataclasses import dataclass
from typing import Any, Callable, Optional

from sqlalchemy.orm import Session

from app import models
from app.models.system import USER_STATUS_PENDING
from app.utils import formatter as f
from app.utils.credit_roles import credit_roles_for, tag_fields_for
from app.utils.name_normalize import sheet_list_cell


@dataclass(frozen=True)
class Link:
    """
    One way a tab's rows cite another tab's rows, as the SHEET spells it.

    `columns` are the citing tab's headers and `parent_columns` the cited
    tab's, matched cell for cell: most links are one uuid column onto the
    parent's system_id, but a per-user tab cites Users by `username`, and a
    list row cites Media by (media_type, public_id). A link with no columns
    is a dependency the sheet does not spell as a column - an entry tab's
    credit and tag cells name people, companies and options by name.

    The declarations serve two readers. tests/api/test_sheet_restore_order.py
    checks them against the models' foreign keys and against the restore
    order. The area Pull (pipelines/areas.py) pulls a tab's parents and
    filters a child tab to the rows that cite the area's rows.
    """

    columns: tuple[str, ...]
    parent: str
    parent_columns: tuple[str, ...] = ("system_id",)


def L(column: str, parent: str, parent_column: str = "system_id") -> Link:
    """A one-column link: `column` holds the parent row's `parent_column`."""
    return Link((column,), parent, (parent_column,))


def CELL_LINK(parent: str) -> Link:
    """A link named inside a cell rather than by a column of its own."""
    return Link((), parent, ())


# Every per-user tab names its account by username; users.id is minted per
# database.
BY_USERNAME = Link(("username",), "Users", ("username",))
TIER_LINKS = (
    L("collection_id", "Collection"),
    L("franchise_id", "Franchise"),
    L("series_id", "Series"),
)
# A list row names its entry as the URL does, by (media_type, public_id).
BY_NATURAL_MEDIA_KEY = (
    BY_USERNAME,
    Link(("media_type", "public_id"), "Media", ("media_type", "public_id")),
)

# The tab a credit role's target lives on.
_CREDIT_TARGET_TABS = {"person": "Person", "studio": "Studio", "publisher": "Publisher"}


def entry_parents(media_type: str) -> tuple[Link, ...]:
    """
    An entry tab's parents: its `media` row, and - named inside its credit
    and tag cells - the Person / Studio / Publisher tab of each credit role
    it carries, and System Options when it carries a tag field.
    """
    targets = {role.target for role in credit_roles_for(media_type)}
    cells = [
        CELL_LINK(tab)
        for target, tab in _CREDIT_TARGET_TABS.items()
        if target in targets
    ]
    if tag_fields_for(media_type):
        cells.append(CELL_LINK("System Options"))
    return (L("system_id", "Media"), *cells)


@dataclass(frozen=True)
class SheetTab:
    name: str
    model: type
    parser: Callable
    # Hyphenated media_type key (app/utils/media_resolver.MEDIA_TABLES) for
    # entry tabs; they carry credit/tag link columns after the plain columns.
    media_type: Optional[str] = None
    # Columns to drop from the derived header/value list (backup.py), and
    # (header, fn) pairs to append after them. fn receives (row_instance, db)
    # and returns a raw Python value, formatted the same way a plain column
    # would be. Used by Media Source: option_id is database-local (see
    # DERIVED_IDENTITY_KEYS in pull.py), so it is dropped and the option's
    # (category, value) - resolved by db - travel in its place.
    drop_columns: tuple[str, ...] = ()
    extra_columns: tuple[tuple[str, Callable[[Any, Session], Any]], ...] = ()
    # True for a tab that carries AUTHORIZATION, not catalogue data: who holds
    # which role, which content labels exist, and which entries carry them.
    # Pull writes the sheet INTO this database, and the sheet is an ordinary
    # Google Sheet that anyone with access can edit - so without a gate, an
    # account holding manage.pipelines but not admin.authz could type `admin`
    # into the Users tab's role column, run Pull All, and be promoted. These
    # tabs therefore need admin.authz; Pull skips and reports them for anyone
    # else. Backup is deliberately NOT gated: it writes local -> sheet and
    # cannot change this database. Decision 10 in the authorization spec.
    requires_authz: bool = False
    # True for the Character tab: it carries one comma-joined cell per
    # character tag field (appearance, trait - credit_roles.CHARACTER_TAG_FIELDS),
    # headed by the field key, after the plain and extra columns. The entry
    # tabs' credit/tag columns are the same idea, keyed by media_type instead.
    character_tags: bool = False
    # Narrows which rows Backup writes, given the model's query. None is
    # every row. Used by Users: a pending registration is not an account yet
    # and belongs to this machine's approval queue, not to the other machine.
    row_filter: Optional[Callable[[Any], Any]] = None
    # The tabs this tab's rows cite (Link above). Every one of them restores
    # before this tab; the restore-order test holds both to the models.
    parents: tuple[Link, ...] = ()

    def rows(self, db: Session) -> list:
        """The rows Backup writes for this tab."""
        query = db.query(self.model)
        if self.row_filter is not None:
            query = self.row_filter(query)
        return query.all()


def _resolved_option(row: Any, db: Session) -> Optional["models.SystemOption"]:
    """The system_option a Media Source row's option_id points at, if any."""
    if row.option_id is None:
        return None
    return db.get(models.SystemOption, row.option_id)


def _plan_scope(row: Any, db: Session) -> Optional[str]:
    """The owner kind, for the sheet's human reader. See models/plan_next.py."""
    return row.scope or None


def _plan_target_id(row: Any, db: Session) -> Optional[object]:
    """The owner's id, whichever of the three columns holds it."""
    return row.target_id


def _option_category(row: Any, db: Session) -> Optional[str]:
    option = _resolved_option(row, db)
    return option.category if option else None


def _option_value(row: Any, db: Session) -> Optional[str]:
    option = _resolved_option(row, db)
    return option.value if option else None


def _alias_types_cell(row: Any, db: Session) -> str:
    """An alias row's media types as a JSON list - [] for every type."""
    return sheet_list_cell(row.media_types)


def _media_display_name(row: Any, db: Session) -> str:
    """
    The entry's name as `media` stores it, for the human reading the sheet.

    The nine entry tabs lose their cover, parents and public_id to `media` in
    Phase C, which makes their rows hard to identify by eye. This appends the
    one derived column that names the row. It is written on Backup and dropped
    on Pull (drop_non_columns in pull.py) - display_name is not a column of any
    entry model.
    """
    media = db.get(models.Media, row.system_id)
    return media.display_name if media else ""


# media_type is the constant discriminator half of each entry table's FK up to
# `media` (app/models/media_sync.py). It is the same value for every row on the
# tab and is re-supplied by the column's server_default on restore, so it would
# only add a column of noise for the human reading the sheet.
def _list_row_media(row: Any, db: Session) -> Optional["models.Media"]:
    return db.get(models.Media, row.media_id)


def _list_row_media_type(row: Any, db: Session) -> Optional[str]:
    media = _list_row_media(row, db)
    return media.media_type if media else None


def _list_row_public_id(row: Any, db: Session) -> Optional[int]:
    media = _list_row_media(row, db)
    return media.public_id if media else None


def _skip_follow(row: Any, db: Session) -> Optional["models.OrderFollow"]:
    return db.get(models.OrderFollow, row.follow_id)


def _skip_row_username(row: Any, db: Session) -> Optional[str]:
    """A skip's owner by name, read through its follow."""
    follow = _skip_follow(row, db)
    return _row_username(follow, db) if follow else None


def _skip_row_list_id(row: Any, db: Session) -> Optional[str]:
    """The followed order a skip belongs to; its uuid travels."""
    follow = _skip_follow(row, db)
    return str(follow.list_id) if follow else None


def _row_username(row: Any, db: Session) -> Optional[str]:
    """
    Whose row this is, by name.

    Every per-user table drops its raw user_id: the uuid belongs to whichever
    database last ran a Backup, and users.id is minted per machine by the
    lifespan. username is UNIQUE and is what identifies a person across
    databases - the same arrangement the Users tab itself uses.
    """
    if getattr(row, "user_id", None) is None:
        return None
    user = db.get(models.User, row.user_id)
    return user.username if user else None


def _row_author_username(row: Any, db: Session) -> Optional[str]:
    """
    Who wrote this note, meme or quote, by name.

    _row_username for the three tables whose user column is author_id: the
    uuid is minted per database for the same reason users.id is, so it would
    name nobody on the other machine.
    """
    if getattr(row, "author_id", None) is None:
        return None
    user = db.get(models.User, row.author_id)
    return user.username if user else None


AUTHOR_BY_USERNAME: dict[str, Any] = {
    "drop_columns": ("author_id",),
    "extra_columns": (("username", _row_author_username),),
}


def _user_role_name(row: Any, db: Session) -> Optional[str]:
    """
    The NAME of the role a user holds.

    role.system_id is minted per database by ensure_rbac_seed, so the raw
    role_id would be a dangling reference on the other machine - and
    users.role_id is NOT NULL with ondelete="RESTRICT", so the violation would
    roll the whole tab back. Same shape as Media Source's option columns.
    """
    if row.role_id is None:
        return None
    role = db.get(models.Role, row.role_id)
    return role.name if role else None


MEDIA_TYPE_ONLY: tuple[str, ...] = ("media_type",)


DISPLAY_NAME_EXTRA: tuple[tuple[str, Callable[[Any, Session], Any]], ...] = (
    ("display_name", _media_display_name),
)


SHEET_TABS: tuple[SheetTab, ...] = (
    # Accounts first. Nothing in the sheet points at users, and every
    # per-user tab does: user_media_list.user_id is a real FK, and steps 3
    # and 5 add user_id to plan_next, seasonal, note, meme and quote. The
    # roles a user cites need no tab of their own - ensure_rbac_seed creates
    # guest/admin/user on every machine at startup.
    #
    # hashed_password is dropped ON PURPOSE and is the one column in the whole
    # registry that does not round-trip: it is credential material for other
    # people's accounts, and a Backup writes the sheet outside this database's
    # trust boundary. Pull stamps UNUSABLE_PASSWORD_HASH on an account it
    # creates; an admin sets the real password on the arriving machine.
    SheetTab(
        "Users",
        models.User,
        f.parse_user_from_sheet,
        # session_version is this machine's revocation counter: carried to
        # the other machine it would sign people out there for nothing, or
        # roll a counter back and revive a token revoked here.
        drop_columns=("hashed_password", "role_id", "session_version"),
        extra_columns=(("role", _user_role_name),),
        requires_authz=True,
        row_filter=lambda query: query.filter(
            models.User.status != USER_STATUS_PENDING
        ),
        parents=(),
    ),
    # Vocabulary next; scopes point at options via option_id.
    SheetTab("System Options", models.SystemOption, f.parse_system_option_from_sheet, parents=()),
    SheetTab("System Option Scope", models.SystemOptionScope, f.parse_system_option_scope_from_sheet, parents=(L("option_id", "System Options"),)),
    SheetTab("System Option Usage", models.SystemOptionUsage, f.parse_system_option_usage_from_sheet, parents=(L("option_id", "System Options"),)),
    # A block is a row with a blank option_id. Its types, and a mapped row's,
    # travel as one JSON-list cell (media_types), applied by pull.py after the
    # row is written - their own table's alias_id is minted per database.
    SheetTab(
        "System Option Alias",
        models.SystemOptionAlias,
        f.parse_system_option_alias_from_sheet,
        extra_columns=(("media_types", _alias_types_cell),),
        parents=(L("option_id", "System Options"),),
    ),
    # Restriction labels. A vocabulary like the options above, but the one
    # whose absence fails OPEN: with no tab, a Pull restored every entry
    # unlabelled and therefore visible. Deliberately NOT system_option - see
    # models/content_label.py.
    SheetTab(
        "Content Label",
        models.ContentLabel,
        f.parse_content_label_from_sheet,
        requires_authz=True,
        parents=(),
    ),
    # People and studios before every media tab: credits resolve against them.
    SheetTab("Person", models.Person, f.parse_person_from_sheet, parents=()),
    SheetTab("Person Role", models.PersonRole, f.parse_person_role_from_sheet, parents=(L("person_id", "Person"),)),
    # After Person: both ends are people, cited by uuid and translated through
    # the Person tab (DERIVED_IDENTITY_PARENTS in pull.py).
    SheetTab(
        "Person Membership",
        models.PersonMembership,
        f.parse_person_membership_from_sheet,
        parents=(L("member_id", "Person"), L("club_id", "Person")),
    ),
    SheetTab("Studio", models.Studio, f.parse_studio_from_sheet, parents=()),
    SheetTab("Publisher", models.Publisher, f.parse_publisher_from_sheet, parents=()),
    # After Studio and Publisher: each end is one of the two, cited by uuid
    # and translated through its own tab (DERIVED_IDENTITY_PARENTS in pull.py).
    SheetTab(
        "Company Relation",
        models.CompanyRelation,
        f.parse_company_relation_from_sheet,
        parents=(
            L("studio_id", "Studio"),
            L("publisher_id", "Publisher"),
            L("related_studio_id", "Studio"),
            L("related_publisher_id", "Publisher"),
        ),
    ),
    # After Person and Studio, for the same reason.
    SheetTab(
        "Person Affiliation",
        models.PersonAffiliation,
        f.parse_person_affiliation_from_sheet,
        parents=(L("person_id", "Person"), L("studio_id", "Studio")),
    ),
    # After Publisher (real FK) and before every media tab: zero scope rows
    # means a publisher is offered NOWHERE, so a scope that fails to restore
    # hides the publisher from every picker. Credits re-add a scope additively
    # on the entry tabs, but only for a publisher that is actually credited -
    # this tab is what carries the ones that are not.
    SheetTab("Publisher Scope", models.PublisherScope, f.parse_publisher_scope_from_sheet, parents=(L("publisher_id", "Publisher"),)),
    # Also before every media tab: Character Casting rows point at characters.
    # After System Options, so its appearance and trait cells resolve onto the
    # restored vocabulary rather than minting values of their own.
    SheetTab(
        "Character",
        models.Character,
        f.parse_character_from_sheet,
        character_tags=True,
        parents=(CELL_LINK("System Options"),),
    ),
    # After Character (character_identity.character_id is a real FK) and
    # before Character Casting, whose identity_id must find its identity.
    SheetTab(
        "Character Identity",
        models.CharacterIdentity,
        f.parse_character_identity_from_sheet,
        parents=(L("character_id", "Character"),),
    ),
    # Key/value rows (announcements, form defaults) nothing else references.
    SheetTab("System Configs", models.SystemConfigs, f.parse_system_config_from_sheet, parents=()),
    # Grouping tiers, parent first. A collection's cover_franchise_id is the
    # one foreign key that points FORWARD in this list (collection and
    # franchise cite each other), so it is not declared as a parent: no order
    # satisfies a cycle.
    SheetTab("Collection", models.Collection, f.parse_collection_from_sheet, parents=()),
    SheetTab("Franchise", models.Franchise, f.parse_franchise_from_sheet, parents=(L("collection_id", "Collection"),)),
    # After Franchise: both ends cite a franchise, whose uuid travels.
    SheetTab(
        "Franchise Relation",
        models.FranchiseRelation,
        f.parse_franchise_relation_from_sheet,
        parents=(L("franchise_id", "Franchise"), L("related_franchise_id", "Franchise")),
    ),
    SheetTab("Series", models.Series, f.parse_series_from_sheet, parents=(L("franchise_id", "Franchise"),)),
    # After Series: both ends cite a series, whose uuid travels.
    SheetTab(
        "Series Relation",
        models.SeriesRelation,
        f.parse_series_relation_from_sheet,
        parents=(L("series_id", "Series"), L("related_series_id", "Series")),
    ),
    # Per-user, like Order Follow: user_id is dropped for `username`.
    # After the three tiers and the five entities its owner columns name -
    # person_id, studio_id and publisher_id are translated through their own
    # tabs (DERIVED_IDENTITY_PARENTS in pull.py), since those uuids are
    # minted per database; the tiers', characters' and identities' travel.
    SheetTab(
        "User Rating",
        models.UserRating,
        f.parse_user_rating_from_sheet,
        drop_columns=("user_id",),
        extra_columns=(("username", _row_username),),
        parents=(
            BY_USERNAME,
            *TIER_LINKS,
            L("character_id", "Character"),
            L("identity_id", "Character Identity"),
            L("person_id", "Person"),
            L("studio_id", "Studio"),
            L("publisher_id", "Publisher"),
        ),
    ),
    # Before every media tab: each entry table FKs (system_id, media_type) up
    # to `media`. The constraint is deferred, but Pull commits tab by tab, so
    # an entry tab restored before Media would fail at its own commit. This tab
    # is also the only home of an entry's cover, parents and public_id once
    # Phase C of the media supertable plan drops them from the entry tables.
    SheetTab("Media", models.Media, f.parse_media_from_sheet, parents=(L("franchise_id", "Franchise"), L("series_id", "Series"))),
    # Media entries. The sheet tab for anime_movies is named "Anime Movie".
    SheetTab("Anime", models.Anime, f.parse_anime_from_sheet, "anime", drop_columns=MEDIA_TYPE_ONLY, extra_columns=DISPLAY_NAME_EXTRA, parents=entry_parents("anime")),
    SheetTab("Anime Movie", models.AnimeMovies, f.parse_anime_movie_from_sheet, "anime-movie", drop_columns=MEDIA_TYPE_ONLY, extra_columns=DISPLAY_NAME_EXTRA, parents=entry_parents("anime-movie")),
    SheetTab("Movies", models.Movies, f.parse_movie_from_sheet, "movie", drop_columns=MEDIA_TYPE_ONLY, extra_columns=DISPLAY_NAME_EXTRA, parents=entry_parents("movie")),
    SheetTab("TV Shows", models.TVShows, f.parse_tv_show_from_sheet, "tv-show", drop_columns=MEDIA_TYPE_ONLY, extra_columns=DISPLAY_NAME_EXTRA, parents=entry_parents("tv-show")),
    SheetTab("Cartoons", models.Cartoon, f.parse_cartoon_from_sheet, "cartoon", drop_columns=MEDIA_TYPE_ONLY, extra_columns=DISPLAY_NAME_EXTRA, parents=entry_parents("cartoon")),
    SheetTab("Manga", models.Manga, f.parse_manga_from_sheet, "manga", drop_columns=MEDIA_TYPE_ONLY, extra_columns=DISPLAY_NAME_EXTRA, parents=entry_parents("manga")),
    SheetTab("Book", models.Book, f.parse_book_from_sheet, "book", drop_columns=MEDIA_TYPE_ONLY, extra_columns=DISPLAY_NAME_EXTRA, parents=entry_parents("book")),
    # After Book: book_id is a real FK, so the parent rows must exist first.
    SheetTab("Book Unit", models.BookUnit, f.parse_book_unit_from_sheet, parents=(L("book_id", "Book"),)),
    # A reader's rating of and remark on a unit, per user. After Book Unit,
    # whose uuid unit_id names and which travels unchanged.
    SheetTab(
        "User Book Unit Rating",
        models.UserBookUnitRating,
        f.parse_user_book_unit_rating_from_sheet,
        drop_columns=("user_id",),
        extra_columns=(("username", _row_username),),
        parents=(BY_USERNAME, L("unit_id", "Book Unit")),
    ),
    SheetTab("Comic", models.Comic, f.parse_comic_from_sheet, "comic", drop_columns=MEDIA_TYPE_ONLY, extra_columns=DISPLAY_NAME_EXTRA, parents=entry_parents("comic")),
    SheetTab("Game", models.Game, f.parse_game_from_sheet, "game", drop_columns=MEDIA_TYPE_ONLY, extra_columns=DISPLAY_NAME_EXTRA, parents=entry_parents("game") + (L("base_game_id", "Game"),)),
    # After Game. game_id is a real FK onto `media` - a copy may belong to a
    # game or an h-game - so the Media tab is what must exist first; the
    # entry tab only has to have landed for a copy to name a restored entry.
    SheetTab("Game Copy", models.GameCopy, f.parse_game_copy_from_sheet, parents=(L("user_id", "Users", "id"), L("game_id", "Media"))),
    # The choice graph, right after Game Copy for the same reason: game_id is
    # a real FK onto `media`. Nodes before edges, which name two of them, and
    # marks last, which name one of either. Nodes and edges travel with their
    # uuid; marks are personal and Pull files them under the installation
    # owner, as it does Game Copy (see pull.py).
    SheetTab("Game Choice Node", models.GameChoiceNode, f.parse_game_choice_node_from_sheet, parents=(L("game_id", "Media"),)),
    SheetTab("Game Choice Edge", models.GameChoiceEdge, f.parse_game_choice_edge_from_sheet, parents=(
            L("game_id", "Media"),
            L("from_node_id", "Game Choice Node"),
            L("to_node_id", "Game Choice Node"),
        )),
    SheetTab("Game Choice Mark", models.GameChoiceMark, f.parse_game_choice_mark_from_sheet, parents=(
            L("user_id", "Users", "id"),
            L("game_id", "Media"),
            L("node_id", "Game Choice Node"),
            L("edge_id", "Game Choice Edge"),
        )),
    # The gated type. Its rows travel like every entry tab - the sheet is
    # private - and Pull re-attaches the h-comic label after the tab lands.
    SheetTab("H-Comic", models.HComic, f.parse_h_comic_from_sheet, "h-comic", drop_columns=MEDIA_TYPE_ONLY, extra_columns=DISPLAY_NAME_EXTRA, parents=entry_parents("h-comic")),
    # The second gated type, the same way: Pull re-attaches the hentai label.
    SheetTab("Hentai", models.Hentai, f.parse_hentai_from_sheet, "hentai", drop_columns=MEDIA_TYPE_ONLY, extra_columns=DISPLAY_NAME_EXTRA, parents=entry_parents("hentai")),
    # The second gated type, the same way; Pull re-attaches the h-game label.
    SheetTab("H-Game", models.HGame, f.parse_h_game_from_sheet, "h-game", drop_columns=MEDIA_TYPE_ONLY, extra_columns=DISPLAY_NAME_EXTRA, parents=entry_parents("h-game") + (L("base_game_id", "H-Game"),)),
    # Personal list rows. After every media tab: media_id resolves through
    # media_type + public_id, and user_id through username, so both must
    # already be restored. Backup drops the three database-local ids and
    # writes the natural key in their place.
    SheetTab(
        "User Media List",
        models.UserMediaList,
        f.parse_user_media_list_from_sheet,
        drop_columns=("system_id", "user_id", "media_id"),
        extra_columns=(
            ("media_type", _list_row_media_type),
            ("public_id", _list_row_public_id),
            ("username", _row_username),
        ),
        parents=BY_NATURAL_MEDIA_KEY,
    ),
    # One account's order of the highlight groups on an h-comic or h-game.
    # After Users and every media tab (H-Comic and H-Game above all), keyed
    # naturally exactly as User Media List is.
    SheetTab(
        "User Highlight Group Order",
        models.UserHighlightGroupOrder,
        f.parse_user_highlight_group_order_from_sheet,
        drop_columns=("system_id", "user_id", "media_id"),
        extra_columns=(
            ("media_type", _list_row_media_type),
            ("public_id", _list_row_public_id),
            ("username", _row_username),
        ),
        parents=BY_NATURAL_MEDIA_KEY,
    ),
    # Lists -> Sections -> Items (FK chain), all after the media rows they cite.
    SheetTab("Order List", models.OrderList, f.parse_order_list_from_sheet, parents=TIER_LINKS),
    SheetTab("Order Section", models.OrderSection, f.parse_order_section_from_sheet, parents=(L("list_id", "Order List"),)),
    SheetTab("Order Item", models.OrderItem, f.parse_order_item_from_sheet, parents=(
            L("list_id", "Order List"),
            L("section_id", "Order Section"),
            L("media_id", "Media"),
        )),
    # Per-user, like Plan Next: user_id is dropped for `username`. After
    # Order List, which list_id names, and after the three tiers the
    # copied owner columns name.
    SheetTab(
        "Order Follow",
        models.OrderFollow,
        f.parse_order_follow_from_sheet,
        drop_columns=("user_id",),
        extra_columns=(("username", _row_username),),
        parents=(BY_USERNAME, L("list_id", "Order List"), *TIER_LINKS),
    ),
    # Right after Order Follow, which every row hangs off. The follow is named
    # by (username, list_id) rather than by follow_id: Order Follow matches by
    # its natural key, so the follow's uuid may differ here and there.
    SheetTab(
        "Order Follow Skip",
        models.OrderFollowSkip,
        f.parse_order_follow_skip_from_sheet,
        drop_columns=("follow_id",),
        extra_columns=(
            ("username", _skip_row_username),
            ("list_id", _skip_row_list_id),
        ),
        parents=(
            Link(("username", "list_id"), "Order Follow", ("username", "list_id")),
            L("item_id", "Order Item"),
            L("media_id", "Media"),
        ),
    ),
    # FK-less (media_type, id) pairs: both endpoints must already exist.
    SheetTab("Media Relation", models.MediaRelation, f.parse_media_relation_from_sheet, parents=(L("from_id", "Media"), L("to_id", "Media"))),
    # The sheet keeps the (scope, target_id) pair a human reads during an
    # environment switch; the table stores three foreign keys. user_id is
    # dropped for `username`, the way every other per-user tab drops it: the
    # uuid belongs to whichever database wrote the sheet. Pull falls back to
    # the restore owner (_restore_owner_id) only for a sheet written before
    # Step 4, which carries no username header at all.
    SheetTab(
        "Plan Next",
        models.PlanNext,
        f.parse_plan_next_from_sheet,
        drop_columns=("user_id", "media_id", "franchise_id", "series_id"),
        extra_columns=(
            ("scope", _plan_scope),
            ("target_id", _plan_target_id),
            ("username", _row_username),
        ),
        parents=(
            BY_USERNAME,
            L("target_id", "Media"),
            L("target_id", "Franchise"),
            L("target_id", "Series"),
        ),
    ),
    # author_id is dropped for `username`, the way the per-user tabs drop
    # user_id; Pull resolves it back (pull.py). Same for Meme and Note.
    SheetTab("Quote", models.Quote, f.parse_quote_from_sheet, **AUTHOR_BY_USERNAME, parents=(BY_USERNAME, L("media_id", "Media"))),
    # After every media tab: a casting reaches its entry by the composite
    # (media_type, entry_id) key fk_casting_media, so each entry must exist.
    SheetTab(
        "Character Casting",
        models.CharacterCasting,
        f.parse_character_casting_from_sheet,
        parents=(
            L("character_id", "Character"),
            L("identity_id", "Character Identity"),
            L("entry_id", "Media"),
        ),
    ),
    # A voice cites its casting by system_id, so after Character Casting.
    SheetTab(
        "Character Casting Voice",
        models.CharacterCastingVoice,
        f.parse_character_casting_voice_from_sheet,
        parents=(L("casting_id", "Character Casting"), L("person_id", "Person")),
    ),
    # Memes name quotes, so after them.
    SheetTab("Meme", models.Meme, f.parse_meme_from_sheet, **AUTHOR_BY_USERNAME, parents=(
            BY_USERNAME,
            L("media_id", "Media"),
            *TIER_LINKS,
            L("quote_id", "Quote"),
        )),
    # One account's favourite quote or meme. After Users, Quote and Meme:
    # user_id is dropped for `username`, the way every per-user tab drops it,
    # and quote_id / meme_id name the Quote and Meme tabs' rows by the uuid
    # those tabs carry.
    SheetTab(
        "User Favorite",
        models.UserFavorite,
        f.parse_user_favorite_from_sheet,
        drop_columns=("user_id",),
        extra_columns=(("username", _row_username),),
        parents=(BY_USERNAME, L("quote_id", "Quote"), L("meme_id", "Meme")),
    ),
    SheetTab(
        "Note",
        models.Note,
        f.parse_note_from_sheet,
        drop_columns=AUTHOR_BY_USERNAME["drop_columns"],
        # `public` carries the kind of a row whose section lets its writer
        # pick it, which an older sheet's `personal` cannot be trusted for.
        extra_columns=(
            *AUTHOR_BY_USERNAME["extra_columns"],
            ("public", f.note_public_cell),
        ),
        parents=(
            BY_USERNAME,
            L("media_id", "Media"),
            *TIER_LINKS,
            L("studio_id", "Studio"),
            L("publisher_id", "Publisher"),
            L("person_id", "Person"),
            L("character_id", "Character"),
            L("identity_id", "Character Identity"),
            L("parent_id", "Note"),
        ),
    ),
    # One account's personal values on one catalogue note row. After Users
    # and Note: user_id is dropped for `username`, the way every per-user tab
    # drops it, and note_id names the Note tab's row by its uuid - translated
    # through that tab when this database holds the row under its own (a
    # music_status row, minted per database).
    SheetTab(
        "Note Mark",
        models.NoteMark,
        f.parse_note_mark_from_sheet,
        drop_columns=("user_id",),
        extra_columns=(("username", _row_username),),
        parents=(BY_USERNAME, L("note_id", "Note")),
    ),
    # 待補充 Needs Work marks. After every media tab and the three tiers: the
    # four owner columns are real foreign keys, and the uuids they carry are
    # the same in every database, so they travel as they are. One mark per
    # owner, so a row the sheet carries under another uuid is matched by its
    # owner (DERIVED_IDENTITY_KEYS in pull.py).
    SheetTab("Needs Work", models.NeedsWork, f.parse_needs_work_from_sheet, parents=(L("media_id", "Media"), *TIER_LINKS)),
    # The Resources page. Cites nothing outside itself; its only reference is
    # its own parent_id, which is DEFERRABLE, so a child row may precede its
    # parent on the tab and still restore.
    SheetTab("Resources", models.ResourceNode, f.parse_resource_node_from_sheet, parents=(L("parent_id", "Resources"),)),
    # After every media tab and after System Options: cites an entry by id and
    # an option by (category, value) rather than by option_id, which is
    # database-local (see pull.py's DERIVED_IDENTITY_KEYS).
    SheetTab(
        "Media Source",
        models.MediaSource,
        f.parse_media_source_from_sheet,
        drop_columns=("option_id",),
        extra_columns=(
            ("option_category", _option_category),
            ("option_value", _option_value),
        ),
        parents=(
            L("media_id", "Media"),
            Link(
                ("option_category", "option_value"),
                "System Options",
                ("category", "value"),
            ),
        ),
    ),
    # After every media tab: what an external source said about an entry
    # (app/services/domain/aliases.py). Cites the entry by media_id, which is
    # the same in every database; its own integer id is minted per database,
    # so a row is matched by (media_id, source, kind, value ignoring case).
    SheetTab(
        "Source Value",
        models.SourceValue,
        f.parse_source_value_from_sheet,
        parents=(L("media_id", "Media"),),
    ),
    # After Content Label and after every media tab: cites a label by uuid
    # (translated in pull.py, the label's own uuid being database-local) and an
    # entry by the FK-less (media_type, entry_id) pair.
    SheetTab(
        "Media Content Label",
        models.MediaContentLabel,
        f.parse_media_content_label_from_sheet,
        requires_authz=True,
        parents=(L("media_id", "Media"), L("label_id", "Content Label")),
    ),
    # The same row for the grouping tier. After Content Label and after
    # Franchise: it cites a label by uuid (translated in pull.py, the label's
    # own uuid being database-local) and a franchise by a real FK, so the
    # franchise must already be restored. Its absence fails OPEN exactly as
    # Media Content Label's does - a Pull with no tab restores every franchise
    # unlabelled, and therefore visible along with every entry under it.
    SheetTab(
        "Franchise Content Label",
        models.FranchiseContentLabel,
        f.parse_franchise_content_label_from_sheet,
        requires_authz=True,
        parents=(L("franchise_id", "Franchise"), L("label_id", "Content Label")),
    ),
    # The same row for the other two grouping tiers, after Collection and
    # Series, and failing open the same way: a Pull without the tab restores
    # every collection or series unlabelled.
    SheetTab(
        "Collection Content Label",
        models.CollectionContentLabel,
        f.parse_collection_content_label_from_sheet,
        requires_authz=True,
        parents=(L("collection_id", "Collection"), L("label_id", "Content Label")),
    ),
    SheetTab(
        "Series Content Label",
        models.SeriesContentLabel,
        f.parse_series_content_label_from_sheet,
        requires_authz=True,
        parents=(L("series_id", "Series"), L("label_id", "Content Label")),
    ),
    # The same row for a person, after Content Label and Person. A person's
    # uuid is minted per database, so person_id is translated through the
    # Person tab as label_id is through Content Label (pull.py). Fails open
    # like the others: a Pull without the tab restores every person
    # unlabelled.
    SheetTab(
        "Person Content Label",
        models.PersonContentLabel,
        f.parse_person_content_label_from_sheet,
        requires_authz=True,
        parents=(L("person_id", "Person"), L("label_id", "Content Label")),
    ),
    # user_id is dropped for `username` for the same reason the Plan Next tab
    # drops it. seasonal's primary key is the (user_id, seasonal) pair, so the
    # user is not decoration here - without it a Pull updates whichever user's
    # row for that season happens to be first.
    SheetTab(
        "Seasonal",
        models.Seasonal,
        f.parse_seasonal_from_sheet,
        drop_columns=("user_id",),
        extra_columns=(("username", _row_username),),
        parents=(BY_USERNAME,),
    ),
)

TAB_BY_NAME: dict[str, SheetTab] = {tab.name: tab for tab in SHEET_TABS}
# The tabs a Pull may not restore without admin.authz. Derived, so marking
# a tab above is the only edit another one needs.
AUTHZ_TABS: frozenset[str] = frozenset(
    tab.name for tab in SHEET_TABS if tab.requires_authz
)
TAB_NAMES: list[str] = [tab.name for tab in SHEET_TABS]
TAB_MODELS: dict[str, type] = {tab.name: tab.model for tab in SHEET_TABS}
TAB_PARSERS: dict[str, Callable] = {tab.name: tab.parser for tab in SHEET_TABS}
MEDIA_TYPE_FOR_TAB: dict[str, str] = {
    tab.name: tab.media_type for tab in SHEET_TABS if tab.media_type
}

assert len(TAB_BY_NAME) == len(SHEET_TABS), "duplicate sheet tab name"
