"""Pull pipeline: restore data from Google Sheets tabs."""

import json
import logging
import threading
import uuid
from typing import Callable, Optional

from sqlalchemy import Integer, Sequence, null, or_, text
from sqlalchemy import inspect as sa_inspect
from sqlalchemy.ext.associationproxy import AssociationProxyExtensionType
from sqlalchemy.orm import Session

from app.database import get_taipei_now
from app.models import (
    Anime,
    AnimeMovies,
    Cartoon,
    Collection,
    Franchise,
    Manga,
    Media,
    Meme,
    Movies,
    Note,
    OrderFollow,
    OrderList,
    Quote,
    ResourceNode,
    Role,
    Series,
    SystemConfigs,
    SystemOption,
    TVShows,
    User,
)
from app.models.group_names import GROUP_MODELS
from app.registry import MEDIA_REGISTRY
from app.services.domain.aliases import replace_alias_types
from app.services.domain.character_tags import (
    character_tag_sheet_headers,
    character_tags_from_sheet,
    replace_character_tags,
)
from app.services.domain.credits import (
    AmbiguousNameError,
    credits_from_sheet_value,
    find_person,
    find_publisher,
    find_studio,
    names_from_sheet_value,
    replace_credits,
    replace_tags,
)
from app.services.domain.display_name import is_a_name, names_after_write
from app.services.domain.entity_remarks import (
    ENTITY_TABS as ENTITY_REMARK_TABS,
)
from app.services.domain.entity_remarks import (
    convert_stashed_remarks,
    stash_legacy_remark,
)
from app.services.domain.gated_labels import enforce_gated_label_invariants
from app.services.domain.h_comic import (
    enforce_h_comic_invariants,
    normalize_group_order,
)
from app.services.domain.hierarchy import (
    FRANCHISE_NAME_COLUMNS,
    FRANCHISE_TYPE_VALUES,
    RETIRED_ACG_TYPE,
    SERIES_ALL_NAME_FIELDS,
    SERIES_NAME_COLUMNS,
    HierarchyError,
    PullLinks,
    check_franchise_types,
    find_all_by_names,
    resolve_franchise,
    resolve_series,
    series_name_clash,
    split_acg_franchise_types,
)
from app.services.domain.highlight_group_order import GROUP_ORDER_TYPES
from app.services.domain.label_tags import LABEL_FIELD_TYPES, reconcile_label_tags
from app.services.domain.legacy_personal import (
    NoInstallationOwner,
    legacy_personal_headers,
    pop_legacy_personal,
    restore_legacy_personal,
)
from app.services.domain.note_marks import clean_mark_values
from app.services.domain.user_list import installation_owner_id, no_owner_message
from app.services.integrations.sheets import (
    SheetsUnavailableError,
    get_all_raw_rows,
    read_backup_info,
)
from app.services.pipelines import auto_calculate
from app.services.pipelines.areas import (
    Area,
    area_tabs,
    get_area,
    row_selector,
)
from app.services.pipelines.legacy_names import legacy_cell_values
from app.services.pipelines.marker import IncompleteBackup, check_marker
from app.services.pipelines.tabs import (
    AUTHZ_TABS,
    TAB_BY_NAME,
    TAB_MODELS,
    TAB_NAMES,
    TAB_PARSERS,
)
from app.services.pipelines.tabs import (
    MEDIA_TYPE_FOR_TAB as _MEDIA_TYPE_FOR_TAB,
)
from app.services.pipelines.worker import (
    BACKUP_LOCK_KEY,
    PIPELINE_LOCK_KEY,
    PULL_LOCK_KEY,
    AlreadyRunning,
    Claim,
    Emit,
    Progress,
    claim,
    start_worker,
)
from app.services.rbac import cache
from app.services.rbac.gated_types import REQUIRED_LABEL_FOR_TYPE
from app.services.rbac.labels import LABEL_KEYS
from app.services.rbac.modes import check_mode_pair
from app.services.rbac.permissions import ADMIN_ROLE_NAME
from app.services.security import UNUSABLE_PASSWORD_HASH
from app.utils.constants import MUSIC_STATUSES
from app.utils.content_rating import unknown_content_rating
from app.utils.credit_roles import (
    CREDIT_ROLES,
    credit_roles_for,
    older_sheet_headers,
    sheet_column_for,
    tag_fields_for,
)
from app.utils.data_control_utils import log_data_control, log_run
from app.utils.formatter import (
    parse_from_sheet,
    parse_row_to_dict,
)
from app.utils.note_sections import (
    MUSIC_STATUS_SECTION,
    SCOPE_PERSONAL,
    section_by_key,
)

logger = logging.getLogger(__name__)


def _is_personal_note_row(tab_name: str, row: dict) -> bool:
    """Whether a pulled Note row is one account's own: a personal row of a
    mixed section, or any row of a personal section."""
    if tab_name != "Note":
        return False
    if row.get("personal"):
        return True
    section = section_by_key(row.get("section") or "")
    return section is not None and section.scope == SCOPE_PERSONAL

# The find-only half of credits.resolve_*, keyed the way CreditRole.target is.
# Used to tell "this name matched nothing and is about to be invented" from
# "this name resolved", which resolve_* alone cannot report.
_FINDERS = {
    "person": find_person,
    "studio": find_studio,
    "publisher": find_publisher,
}

# Hyphenated media_type key (app/utils/media_resolver.py's MEDIA_TABLES) for
# every entry tab that carries credit/tag link columns. Drives the pop-and-
# apply step below: a tab absent here has no link columns to restore.
MEDIA_TYPE_FOR_TAB = _MEDIA_TYPE_FOR_TAB

# Each media type's registry spec, for the entry's name columns the franchise
# lookup reads and whether the type has a series.
_SPEC_FOR_MEDIA_TYPE = {spec.owner_type: spec for spec in MEDIA_REGISTRY.values()}

# A Pull restores a franchise typed with the retired ACG type too: it is split
# once the entries are in (split_acg_franchise_types).
_PULL_FRANCHISE_TYPES = FRANCHISE_TYPE_VALUES | {RETIRED_ACG_TYPE}


def _stored_franchise_id(db: Session, payload: dict):
    """The franchise of the entry stored under the row's system_id, for a
    narrow tab that carries a series cell but no franchise cell."""
    try:
        system_id = uuid.UUID(str(payload.get("system_id")))
    except ValueError:
        return None
    return (
        db.query(Media.franchise_id).filter(Media.system_id == system_id).scalar()
    )


# Tabs after which the h-comic variant rule is re-established (see
# app/services/domain/h_comic.py): every tab that writes an h-comic row or a
# reader's counter on one.
# User Highlight Group Order is one: an order restored onto a JP entry orders
# nothing, and the rule deletes it.
H_COMIC_INVARIANT_TABS: frozenset[str] = frozenset(
    {"H-Comic", "User Media List", "User Highlight Group Order"}
)

# Tabs after which every gated type's label is re-attached (see
# app/services/domain/gated_labels.py): each gated type's entry tab, the
# franchise types, and the label tabs a sheet could have restored without a
# required label. Derived from REQUIRED_LABEL_FOR_TYPE, so a new gated type's
# tab joins by being registered.
GATED_LABEL_INVARIANT_TABS: frozenset[str] = frozenset(
    {
        tab
        for tab, media_type in _MEDIA_TYPE_FOR_TAB.items()
        if media_type in REQUIRED_LABEL_FOR_TYPE
    }
    | {
        "Franchise",
        "Content Label",
        "Media Content Label",
        "Franchise Content Label",
        "Collection Content Label",
        "Series Content Label",
    }
)

# Tabs after which an entry's Label tags are brought back in step with its
# content labels, the label winning (services/domain/label_tags.py): the
# entry tabs of the types with the Label field, which restore the tags, and
# Media Content Label, which restores the labels. The gated pass below runs
# the same reconcile after its own tabs.
LABEL_TAG_RECONCILE_TABS: frozenset[str] = frozenset(
    {
        tab
        for tab, media_type in _MEDIA_TYPE_FOR_TAB.items()
        if media_type in LABEL_FIELD_TYPES
    }
    | {"Media Content Label"}
)

# Restore order for Pull All. STRICT: parents before children (FK constraints).
TABS_IN_ORDER = TAB_NAMES


# ---------------------------------------------------------------------------
# Derived identity: rows whose system_id is minted, not carried by the source.
#
# system_option, person and studio hold no identity of their own in the
# spreadsheet - they are DERIVED, minted row by row by the credit backfill and
# by extract_system_options. Two databases that run those migrations therefore
# end up with the SAME natural keys under COMPLETELY DIFFERENT system_ids, and
# a sheet backed up from one of them is full of uuids the other has never seen.
#
# Resolving such a row by system_id alone misses every time, and the INSERT
# that follows either collides with the unique constraint the same logical row
# already occupies - which rolls back the whole tab - or, where nothing is
# unique (person, studio and publisher names), quietly adds a second copy. So
# for these tabs the sheet's uuid is only a hint; what actually identifies the
# row across databases is its natural key. Same reasoning, and the same
# keep-the-local-uuid handling, as the Note one-row block further down.
# ---------------------------------------------------------------------------

# tab -> the columns of that table's natural-key UNIQUE constraint.
DERIVED_IDENTITY_KEYS: dict[str, tuple[str, ...]] = {
    # The admin account is minted by app/main.py's lifespan on every machine,
    # so the same person holds a different uuid here and there. username is
    # UNIQUE and is what actually identifies them across databases. NOT in
    # DERIVED_IDENTITY_MINTED_PK: that set is for autoincrement integer keys,
    # where the sheet's id names an unrelated local row. A uuid that misses is
    # merely unknown, so trying it first is free and correctly follows a
    # username RENAMED in the sheet to the row that already holds it.
    "Users": ("username",),  # users.username is UNIQUE
    # uq_system_option_value_normalised; see _NORMALISED_KEY_COLUMNS
    "System Options": ("category", "value"),
    # Not unique: two people (studios, publishers) may share all four names,
    # so these are matched as twins - see NAME_IDENTITY_TABS.
    "Person": ("name_en", "name_cn", "name_jp", "name_alt"),
    "Studio": ("name_en", "name_cn", "name_jp", "name_alt"),
    "Publisher": ("name_en", "name_cn", "name_jp", "name_alt"),
    "System Option Scope": ("option_id", "scope"),  # uq_system_option_scope
    "System Option Usage": ("option_id", "usage"),  # uq_system_option_usage
    # A block's option_id is NULL, which the match compares as IS NULL - so a
    # block folds onto the local block of the same value
    # (uq_system_option_alias_blocked).
    "System Option Alias": (
        "option_id",
        "source",
        "value",
    ),  # uq_system_option_alias_normalised; see _NORMALISED_KEY_COLUMNS
    # Minted per database; media_id is an entry id, the same everywhere.
    "Source Value": (
        "media_id",
        "source",
        "kind",
        "value",
    ),  # uq_source_value_normalised; see _NORMALISED_KEY_COLUMNS
    "Content Label": ("key",),  # content_label.key is UNIQUE
    "Person Role": ("person_id", "role", "scope"),  # uq_person_role
    # Mints its own uuid; both ends are people, translated to local uuids by
    # the parent translation below before this match runs.
    "Person Membership": ("member_id", "club_id"),  # uq_person_membership
    # The same shape: both ends are studios, translated first.
    "Company Relation": (
        "studio_id",
        "publisher_id",
        "related_studio_id",
        "related_publisher_id",
    ),  # uq_company_relation
    "Person Affiliation": ("person_id", "studio_id"),  # uq_person_affiliation
    # Mints its own uuid, but both ends cite a franchise, whose uuid is the
    # same in every database, so only the row's own identity is reconciled.
    "Franchise Relation": (
        "franchise_id",
        "related_franchise_id",
    ),  # uq_franchise_relation
    # The same shape: both ends cite a series, whose uuid travels too.
    "Series Relation": (
        "series_id",
        "related_series_id",
    ),  # uq_series_relation
    # No `role` in the key: a publisher holds exactly one.
    "Publisher Scope": ("publisher_id", "scope"),  # uq_publisher_scope
    # These two mint their own uuid but cite entry ids, which the sheet does
    # carry and which are the same in every database - so only the row's own
    # identity needs reconciling, never what it points at.
    "Media Relation": (
        "from_type",
        "from_id",
        "relation_type",
        "to_type",
        "to_id",
    ),  # uq_media_relation_pair
    # user_id is part of the key: the same franchise may be queued by two
    # users, and the sheet's uuid belongs to whichever database last backed up.
    "Plan Next": (
        "kind",
        "media_type",
        "user_id",
        "media_id",
        "franchise_id",
        "series_id",
    ),  # uq_plan_next_target
    # One mark per owner (uq_needs_work_media and its three siblings): a
    # mark made on both machines under two uuids is one row, matched by the
    # owner. Three of the four columns are NULL on every row, and a NULL part
    # of the key compares as IS NULL, so the match names exactly one owner.
    "Needs Work": (
        "media_id",
        "collection_id",
        "franchise_id",
        "series_id",
    ),
    # One follow per user per group: the group's row is matched and repointed
    # at the sheet's list, rather than a second row colliding with it.
    "Order Follow": (
        "user_id",
        "franchise_id",
        "series_id",
        "collection_id",
    ),  # uq_order_follow_group
    # One row per step per follow. follow_id is resolved from the row's
    # (username, list_id) before this match runs, so it is a local uuid.
    "Order Follow Skip": (
        "follow_id",
        "item_id",
        "media_id",
    ),  # uq_order_follow_skip_step
    # Mints its own uuid but cites an entry id, which is the same in every
    # database. option_id IS part of the key (unlike the parent tabs above,
    # whose own uuid never appears in it): two "main" rows on the same entry
    # citing different platforms are two different rows even though both have
    # name=NULL, and only option_id tells them apart. It is resolved from the
    # sheet's option_category/option_value into a LOCAL option_id further
    # down, before this match runs, so by the time it is used here it is
    # already a same-database uuid, comparable the ordinary way.
    "Media Source": (
        "media_id",
        "kind",
        "bucket",
        "option_id",
        "name",
    ),  # uq_media_source_row
    # Same shape as Media Source: mints its own uuid, cites an entry id that is
    # the same everywhere, and a label_id that is NOT - but which the parent
    # translation below has already turned into a local uuid by the time this
    # match runs, so it compares the ordinary way.
    "Media Content Label": (
        "media_id",
        "label_id",
    ),  # uq_media_content_label_row
    # Same shape again, one tier up: franchise ids are the same in every
    # database and label_id has already been translated to a local uuid by the
    # parent translation below.
    "Franchise Content Label": (
        "franchise_id",
        "label_id",
    ),  # uq_franchise_content_label_row
    "Collection Content Label": (
        "collection_id",
        "label_id",
    ),  # uq_collection_content_label_row
    "Series Content Label": (
        "series_id",
        "label_id",
    ),  # uq_series_content_label_row
    # Its system_id is minted per database and the sheet carries a natural key
    # instead; resolve_user_media_list_key turns that into these two ids before
    # the match runs.
    "User Media List": ("user_id", "media_id"),  # uq_user_media
    # The same natural key, resolved the same way.
    "User Highlight Group Order": (
        "user_id",
        "media_id",
    ),  # uq_user_highlight_group_order
    # Game Copy is not here: one account may hold several copies of a game on
    # one storefront and format, so a copy has no natural key and a sheet row
    # is matched by its id only - an unknown id is a copy of its own.
    # Marks are written through the page on each machine, so the same
    # person's mark on the same item carries a different system_id here and
    # there. user_id is resolved below, as Game Copy's is, and node_id is a
    # plain uuid that travels - so the natural key is what the unique
    # constraint names.
    "Game Choice Mark": ("user_id", "node_id"),  # uq_game_choice_mark_node
    # One row per account per owner. The system_id is minted wherever the
    # rating was made, so the same person's rating carries a different one on
    # each machine; user_id is resolved from `username`, and the owner
    # columns are real uuids (a person's, studio's or publisher's translated
    # through its own tab below) - exactly one set, the rest IS NULL.
    "User Rating": (
        "user_id",
        "collection_id",
        "franchise_id",
        "series_id",
        "character_id",
        "person_id",
        "studio_id",
        "publisher_id",
        "identity_id",
    ),  # uq_user_rating_owner
    # The same shape for a reader's unit row; unit_id travels unchanged.
    "User Book Unit Rating": ("user_id", "unit_id"),  # uq_user_book_unit
    # One row per account per quote or meme, minted wherever the favourite
    # was made; user_id is resolved from `username`, and quote_id / meme_id
    # are the Quote and Meme tabs' uuids - exactly one set, the other IS NULL.
    "User Favorite": (
        "user_id",
        "quote_id",
        "meme_id",
    ),  # uq_user_favorite_quote / uq_user_favorite_meme
    # One mark per account per note. Its system_id is minted wherever the
    # mark was made; user_id is resolved from `username` and note_id is the
    # Note tab's uuid, translated through that tab when it misses here.
    "Note Mark": ("user_id", "note_id"),  # uq_note_mark_user_note
}

# Tabs that cite one of the above by raw uuid. The sheet carries the OTHER
# database's uuid, so it has to be translated through the parent's own tab
# before it can be stored here.
#
# A tab may cite its parent in more than one column - Person Membership names
# a person at both ends - so each tab maps to every (column, parent tab) pair.
DERIVED_IDENTITY_PARENTS: dict[str, tuple[tuple[str, str], ...]] = {
    "System Option Scope": (("option_id", "System Options"),),
    "System Option Usage": (("option_id", "System Options"),),
    "System Option Alias": (("option_id", "System Options"),),
    "Person Role": (("person_id", "Person"),),
    "Person Membership": (("member_id", "Person"), ("club_id", "Person")),
    "Company Relation": (
        ("studio_id", "Studio"),
        ("publisher_id", "Publisher"),
        ("related_studio_id", "Studio"),
        ("related_publisher_id", "Publisher"),
    ),
    "Person Affiliation": (("person_id", "Person"), ("studio_id", "Studio")),
    "Character Casting Voice": (("person_id", "Person"),),
    "Publisher Scope": (("publisher_id", "Publisher"),),
    "Media Content Label": (("label_id", "Content Label"),),
    "Franchise Content Label": (("label_id", "Content Label"),),
    "User Rating": (
        ("person_id", "Person"),
        ("studio_id", "Studio"),
        ("publisher_id", "Publisher"),
    ),
    # A note's uuid travels, but a migration-minted row (music_status, one
    # per anime per list) carries a different one on every database; the
    # Note tab's own fold is what tells which local row the sheet's is.
    "Note Mark": (("note_id", "Note"),),
    # A note on a person, studio or publisher names it by the uuid the other
    # database minted.
    "Note": (
        ("person_id", "Person"),
        ("studio_id", "Studio"),
        ("publisher_id", "Publisher"),
    ),
    "Collection Content Label": (("label_id", "Content Label"),),
    "Series Content Label": (("label_id", "Content Label"),),
}

# Tabs whose PRIMARY KEY is itself minted per database and must be ignored as
# an identity. The three parent tabs above key on a uuid: it is minted too, but
# a uuid that misses is simply unknown, so trying it first costs nothing and
# correctly follows a value RENAMED in the sheet to the row that already holds
# it. The tabs below key on an autoincrement integer instead, where the sheet's
# id=1 names a real but UNRELATED local row - a match that silently retargets
# the wrong row and then collides. Their natural key is the only identity
# they have.
DERIVED_IDENTITY_MINTED_PK: frozenset[str] = frozenset(
    {
        "System Option Scope",
        "System Option Usage",
        "System Option Alias",
        "Source Value",
        "Person Role",
        "Publisher Scope",
        # Its uuid is minted per database and the sheet carries no id at all -
        # only the natural key resolve_user_media_list_key turns into two.
        "User Media List",
        "User Highlight Group Order",
    }
)



def _primary_key_column(model) -> str:
    """The name of a sheet tab's model's single primary-key column."""
    columns = list(model.__table__.primary_key.columns)
    if len(columns) != 1:
        raise ValueError(f"{model.__tablename__} has no single-column primary key")
    return columns[0].key


def resync_id_sequence(db: Session, model) -> None:
    """
    Move the sequence behind a table's integer primary key past the restored ids.

    Postgres does not advance a sequence when an INSERT supplies the value, so
    a tab restored with the sheet's own ids leaves the table holding 1..N
    while its sequence still sits wherever it was - and the next INSERT that
    lets the sequence choose dies on the primary key, one collision at a time.

    Which tables this applies to is derived, never listed: every integer
    primary-key column of the model is asked about with pg_get_serial_sequence,
    which answers for serial and identity columns and returns NULL otherwise.
    A UUID key (system_id on most tables, system_option's included) and an
    integer key with no sequence are therefore no-ops, and a new table with a
    serial key is covered the day it gets a tab.
    """
    table = model.__table__
    for column in table.primary_key.columns:
        if not isinstance(column.type, Integer):
            continue
        sequence = db.execute(
            text("SELECT pg_get_serial_sequence(:table, :column)"),
            {"table": f'"{table.name}"', "column": column.name},
        ).scalar()
        if sequence is None:
            continue
        # COALESCE covers an empty table: max() is NULL there and setval would
        # fail. is_called=false makes the next nextval return exactly this value.
        db.execute(
            text(
                "SELECT setval(:sequence, "
                f'COALESCE((SELECT MAX("{column.name}") FROM "{table.name}"), 0) + 1, '
                "false)"
            ),
            {"sequence": sequence},
        )


def resync_public_id_sequence(db: Session, model) -> None:
    """
    Move a table's public_id sequence past the ids the restore just wrote.

    Pull inserts rows carrying their own public_id from the sheet, which the
    sequence knows nothing about. Left alone it keeps handing out values the
    restore already used, and the failure surfaces later - on the next entry
    an admin adds - as a unique-constraint error that says nothing about Pull.

    A no-op for tables with no public_id, because Pull walks every tab, and a
    no-op for `media`, which has a public_id but owns no sequence: its value is
    a copy of the detail row's, minted by that table's own sequence. The name
    therefore comes from the column's declared Sequence, never from the table's
    name - deriving it made Pull All crash on "media_public_id_seq does not
    exist" before a single tab was restored.
    """
    from app.models.media import Media
    from app.models.media_sync import MEDIA_TYPE_FOR_MODEL, PUBLIC_ID_SEQUENCE

    if model in PUBLIC_ID_SEQUENCE:
        # A media type: its ids live on `media` now, but each type still draws
        # from its own historic sequence, so existing ids and the URLs built
        # from them are unchanged.
        db.execute(
            text(
                f"SELECT setval('\"{PUBLIC_ID_SEQUENCE[model]}\"', "
                "COALESCE((SELECT MAX(public_id) FROM media "
                "WHERE media_type = :t), 0) + 1, false)"
            ),
            {"t": MEDIA_TYPE_FOR_MODEL[model]},
        )
        return
    if model is Media:
        # The Media tab itself: every type's sequence is resynced by its own
        # entry tab, which restores after it.
        return

    column = model.__table__.columns.get("public_id")
    if column is None:
        return
    table = model.__table__.name
    if not isinstance(column.default, Sequence):
        return
    sequence = column.default.name
    # COALESCE covers an empty table: max() is NULL there and setval would
    # fail. is_called=false makes the next nextval return exactly this value.
    db.execute(
        text(
            f"SELECT setval('\"{sequence}\"', "
            f'COALESCE((SELECT MAX(public_id) FROM "{table}"), 0) + 1, false)'
        )
    )


def drop_non_columns(model, payload: dict) -> dict:
    """
    Keep only keys the model can actually be given.

    A tab may carry columns for a human reader that the model cannot take -
    display_name is derived and lives on `media`. Without this, Pull passes it
    to Model(**payload) and TypeErrors the whole tab.

    "Can be given" is wider than "is a column": cover_image_file, franchise_id
    and series_id are association proxies onto the entry's media row, and
    dropping them here would silently strip the franchise this very module
    just resolved by name a few hundred lines above. Relationships and
    read-only column_properties (media_row) are NOT included - only
    columns and proxies.
    """
    allowed = {c.name for c in model.__table__.columns} | {
        name
        for name, descriptor in sa_inspect(model).all_orm_descriptors.items()
        if descriptor.extension_type
        is AssociationProxyExtensionType.ASSOCIATION_PROXY
    }
    return {k: v for k, v in payload.items() if k in allowed}


# Headers an older sheet carries for a column that has since been renamed, and
# that the tab's parser still reads into the new column. They back no column,
# but they are not stale either, so unexpected_headers does not report them.
# A renamed column: the old header, and the new columns its parser reads it
# into (formatter._renamed). Those columns are not in an old sheet's header,
# so the header filter in execute_pull_specific would drop them; they are put
# back when the sheet carries the old header and none of the new ones, so a
# current sheet is read exactly as written.
RENAMED_COLUMNS: dict[str, dict[str, tuple[str, ...]]] = {
    # One release date became the JP and the TW one; it stood for both.
    # original_or_remake (Original / Remake) became the boolean is_remake.
    "Anime": {
        "release_date": ("release_date_jp", "release_date_tw"),
        "original_or_remake": ("is_remake",),
    },
    "Cartoons": {"length_ep_min": ("runtime_min",)},
    # Novel became Book. Its one release date was the original's, so it
    # becomes the JP one and the TW one starts empty.
    "Book": {
        **{f"novel_name_{s}": (f"book_name_{s}",) for s in ("en", "cn", "roman", "jp", "alt")},
        "release_date": ("release_date_jp",),
    },
    "Book Unit": {"novel_id": ("book_id",)},
}

# A Game Choice Edge tab written while an edge could be a branch carries
# `kind` and `title` (or, older still, `option`). A branch is now an item of
# the node tab, which has already restored by then, so such a tab cannot be
# read into connections; it is refused whole rather than half restored.
STALE_EDGE_HEADERS = frozenset({"kind", "title", "option"})


def _refuse_stale_shape(tab_name: str, headers: list) -> str | None:
    """Why this tab cannot be pulled as it is, or None."""
    if tab_name == "Game Choice Edge" and STALE_EDGE_HEADERS & {
        (h or "").strip() for h in headers
    }:
        return (
            "This Game Choice Edge tab was backed up before choices and "
            "conditions became items. Back up from a machine that has the "
            "new graph first, then Pull."
        )
    return None


RENAMED_HEADERS: dict[str, frozenset[str]] = {
    # A mark on a branch named it by `edge_id`; the parser reads it as the
    # item of the same uuid.
    "Game Choice Mark": frozenset({"edge_id"}),
    # A film's `airing_status` became `release_status`; the two film parsers
    # read the old header and map its airing vocabulary onto the new one.
    "Movies": frozenset({"airing_status"}),
    "Anime Movie": frozenset({"airing_status"}),
    **{tab: frozenset(renames) for tab, renames in RENAMED_COLUMNS.items()},
}

# Headers an older sheet carries for a column that no longer exists at all and
# whose value nothing reads. Not stale in unexpected_headers' sense - the sheet
# is merely older than the drop, and the next Backup stops writing it - so
# reporting it would turn every Pull All red until then.
RETIRED_HEADERS: dict[str, frozenset[str]] = {
    # users.list_is_public: everything per user is private to its account.
    "Users": frozenset({"list_is_public"}),
    # book.read_order was dropped with its values.
    "Book": frozenset({"read_order"}),
    # h_comic.ehentai_link was dropped with its values.
    "H-Comic": frozenset({"ehentai_link"}),
    # A content label row holds its id and key only; name, description and
    # order are the code's.
    "Content Label": frozenset(
        {"label", "description", "sort_order", "created_at", "updated_at"}
    ),
}


# (option category, scope) pairs a System Option Scope row of an older sheet
# may carry and that no longer mean anything. Game Genre and Game Theme served
# h-game as well as game until h-game's genres and themes became the gated H
# Game Genre and H Game Theme vocabularies, so a sheet backed up before the
# split scopes the values h-game used to h-game. Restoring those rows would
# offer game's genres on h-game again, beside its own; the row is skipped
# instead. The value itself, its game scope and its aliases restore as usual,
# and the H-Game tab's older genre and theme columns land in the H categories
# (OLDER_SHEET_HEADERS in app/utils/credit_roles.py).
RETIRED_OPTION_SCOPES: frozenset[tuple[str, str]] = frozenset(
    {("Game Genre", "h-game"), ("Game Theme", "h-game")}
)


def _is_retired_option_scope(db: Session, row: dict) -> bool:
    """Whether a System Option Scope row, its option_id already local, is one
    RETIRED_OPTION_SCOPES names."""
    option_id = row.get("option_id")
    scope = row.get("scope")
    if option_id is None or scope is None:
        return False
    option = db.get(SystemOption, option_id)
    return option is not None and (option.category, scope) in RETIRED_OPTION_SCOPES


def unexpected_headers(tab_name: str, headers: list) -> list[str]:
    """
    The sheet headers this tab can neither store nor explain, in sheet order.

    drop_non_columns silently discards every header that is not a column, and
    silence is right for the ones the tab writes on purpose: the denormalised
    display_name, and the natural keys that stand in for a database-local id
    (username, media_type, public_id on the list tab; option_category and
    option_value on Media Source). It is wrong for a header that means "this
    sheet predates a migration" - step 1 moved watching_status, my_rating and
    the *_fin family onto user_media_list, and the sheet in Google Drive still
    carries them until the next Backup - or "this header is a typo that has
    been quietly discarding a real value". Those are named in the run's
    unresolved_refs so they reach the admin log.

    The legacy credit and tag headers (studio, director, genre_main, ...) are
    expected too: they back no column, but execute_pull_specific pops them out
    by name and applies them through replace_credits / replace_tags. So are
    the Character tab's appearance and trait, applied through
    replace_character_tags.
    """
    model = TAB_MODELS[tab_name]
    known = set(drop_non_columns(model, {h: None for h in headers if h}))
    known |= {name for name, _fn in TAB_BY_NAME[tab_name].extra_columns}
    known |= RENAMED_HEADERS.get(tab_name, frozenset())
    known |= RETIRED_HEADERS.get(tab_name, frozenset())
    known |= legacy_personal_headers(tab_name)
    # An entity's remark is no column any more, but an older tab's is read
    # and filed as a Remark row (convert_stashed_remarks).
    if tab_name in ENTITY_REMARK_TABS:
        known.add("remark")
    media_type = _MEDIA_TYPE_FOR_TAB.get(tab_name)
    if media_type:
        for role in credit_roles_for(media_type):
            known.add(sheet_column_for(media_type, role.key))
        for field in tag_fields_for(media_type):
            known.add(sheet_column_for(media_type, field.key))
            known.update(older_sheet_headers(media_type, field.key))
    if TAB_BY_NAME[tab_name].character_tags:
        known.update(character_tag_sheet_headers())

    seen: list[str] = []
    for header in headers:
        if header and header not in known and header not in seen:
            seen.append(header)
    return seen


def resolve_user_media_list_key(
    db: Session, payload: dict, tab_name: str = "User Media List"
) -> Optional[str]:
    """
    Turn a User Media List row's natural key into real ids, in place. The
    User Highlight Group Order tab carries the same key and comes through
    here too, under its own `tab_name` for the reasons.

    The sheet identifies the entry by (media_type, public_id) and the person by
    username, because a uuid in the sheet belongs to whichever database last
    ran a Backup while public_id is stable and already appears in the URLs.
    This resolves both, writes `media_id` and `user_id` onto the payload and
    removes the three key columns, which are not columns of the model.

    Returns None on success, or a one-line reason when either end cannot be
    resolved. The caller skips the row and puts the reason in the run's
    `unresolved_refs`: inserting it would put a NULL in a NOT NULL foreign key
    and take the whole restore down with it, and guessing which entry was
    meant is worse than saying so. A skipped row is LOST DATA on a restore, so
    the reason has to reach the admin log, not only the server log.
    """
    media_type = payload.pop("media_type", None)
    public_id = payload.pop("public_id", None)
    username = payload.pop("username", None)

    media = None
    if media_type and public_id is not None:
        media = (
            db.query(Media)
            .filter(Media.media_type == media_type, Media.public_id == public_id)
            .first()
        )
    if media is None:
        logger.warning(
            "%s: no %s entry with public_id %s; row skipped.",
            tab_name, media_type, public_id,
        )
        return (
            f"{tab_name}: entry ({media_type}, {public_id}) is unknown "
            f"here, for user {username!r}"
        )

    user = db.query(User).filter(User.username == username).first() if username else None
    if user is None:
        logger.warning("%s: no user named %r; row skipped.", tab_name, username)
        return f"{tab_name}: user {username!r} is unknown here"

    payload["media_id"] = media.system_id
    payload["user_id"] = user.id
    return None


def _restore_owner_id(db: Session):
    """
    Which account a restored plan_next / seasonal row belongs to.

    Kept as a name local to Pull because that is where the rule is *argued*,
    but it is one line now: the installation owner, shared with Calculate and
    the Game Copy restore below. It used to be a second, private copy of the
    same query, which is how one question came to have two answers.

    Restore-time only. No request path calls this, and it is deliberately not a
    "whose rows does a visitor see" rule - a visitor sees neither table at all,
    and since the guest fallback was removed a visitor has no list either.
    """
    return installation_owner_id(db)


_NOTE_OWNER_COLUMNS = (
    "media_id", "collection_id", "franchise_id", "series_id",
    "studio_id", "publisher_id", "person_id", "character_id", "identity_id",
)

_NOTE_TIER_COLUMNS = {
    "collection": "collection_id",
    "franchise": "franchise_id",
    "series": "series_id",
}


def _owner_column_filters(model, payload: dict) -> list:
    """The WHERE clauses naming one row's owner, from whichever column is set."""
    return [
        getattr(model, name) == payload[name]
        for name in _NOTE_OWNER_COLUMNS
        if payload.get(name) is not None
    ]


def _note_owner_filters(payload: dict) -> list:
    """The WHERE clauses naming one note's owner."""
    return _owner_column_filters(Note, payload)


# What a note says, as opposed to who owns it or which id it travels under.
# Two rows agreeing on all of these are the same note.
_NOTE_CONTENT_COLUMNS = (
    "parent_id",
    "locator",
    "kind",
    "status",
    "title",
    "content",
    "links",
    "entries",
    "fields",
)


# Tabs whose rows cite another row of the same tab, through a foreign key that
# is checked at once rather than at COMMIT. Pull flushes as it goes, so a child
# row the sheet lists above its parent - a DLC above its base game - reaches
# the database first and fails the whole tab. parents_first reorders them.
# resource_node.parent_id is DEFERRABLE INITIALLY DEFERRED and needs none of
# this; Resources keeps its sheet order because it reports rows by index.
SELF_REFERENCES: dict[str, str] = {
    "Game": "base_game_id",
    "H-Game": "base_game_id",
    "Note": "parent_id",
}


def parents_first(headers: list, data_rows: list, column: str) -> list:
    """
    `data_rows` reordered so a row the tab cites through `column` comes before
    every row citing it. Rows with nothing to wait for keep the sheet's order;
    a parent the sheet does not carry is already in the database or nowhere,
    so it imposes no order. A cycle cannot be satisfied in any order, so its
    rows are left at the end, in sheet order, for the FK to report.
    """
    if "system_id" not in headers or column not in headers:
        return data_rows
    id_at, parent_at = headers.index("system_id"), headers.index(column)

    def cell(row, index):
        return row[index].strip() if index < len(row) and row[index] else ""

    in_sheet = {cell(row, id_at) for row in data_rows} - {""}
    placed: set = set()
    ordered: list = []
    pending = list(data_rows)
    while pending:
        waiting = []
        for row in pending:
            parent = cell(row, parent_at)
            if parent and parent in in_sheet and parent not in placed:
                waiting.append(row)
                continue
            ordered.append(row)
            placed.add(cell(row, id_at))
        if len(waiting) == len(pending):
            return ordered + waiting
        pending = waiting
    return ordered


def _sheet_ids(headers: list, data_rows: list) -> set:
    """Every system_id the tab carries, so a local row can be told apart from
    one that has its own copy in the sheet."""
    if "system_id" not in headers:
        return set()
    index = headers.index("system_id")
    ids = set()
    for row in data_rows:
        try:
            ids.add(uuid.UUID(str(row[index]).strip()))
        except (IndexError, ValueError):
            continue
    return ids


def _match_note_twin(
    db: Session, payload: dict, sheet_ids: set, claimed: set
) -> Optional[Note]:
    """
    The local row a sheet note is a copy of under another uuid, or None.

    A note created by a migration was minted once per database, so the same
    OP row carries a different system_id on every machine, and matching on the
    id alone inserts the sheet's copy beside the local one. This matches on
    owner, section and content instead - but only against local rows whose own
    id is absent from the sheet (a row with its own sheet copy is somebody
    else's match) and not already claimed by an earlier sheet row. That keeps
    two genuinely separate identical notes, such as two unnamed OPs, as two.

    Compared in Python rather than in SQL because a JSONB column holds either
    SQL NULL or JSON null for "empty", depending on how the row was written.

    Catalogue rows only, on both sides. A personal row of a mixed section is
    written by one account and never minted per database, so it has no twin
    under another uuid - and matching one by content would fold it onto the
    catalogue row it copies, or the catalogue row onto it.
    """
    owner = _note_owner_filters(payload)
    section = payload.get("section")
    if not owner or not section or payload.get("personal"):
        return None
    candidates = (
        db.query(Note)
        .filter(*owner, Note.section == section, Note.personal.is_(False))
        .order_by(Note.created_at, Note.system_id)
        .all()
    )
    compared = [c for c in _NOTE_CONTENT_COLUMNS if c in payload]
    for local in candidates:
        if local.system_id in sheet_ids or local.system_id in claimed:
            continue
        if all(getattr(local, c) == payload[c] for c in compared):
            return local
    return None


def _fold_one_row_ost(payload: dict) -> None:
    """
    Turn an `ost` row from a backup taken while OST was one row per anime into
    that anime's OST list status.

    Such a row is a type and a status and nothing else (o1s2tsingle3 made it
    so). The OST is a song list now, and its songs never carry a type - so a
    sheet `ost` row WITH a type can only be the old one, and what it says is
    the list's status, not a song. It becomes the music_status row for `ost`,
    which the retargeting below then folds onto the anime's own row.
    """
    if payload.get("section") != "ost" or not payload.get("kind"):
        return
    status = payload.get("status")
    payload["section"] = MUSIC_STATUS_SECTION
    payload["kind"] = "ost"
    payload["status"] = (
        status
        if status in MUSIC_STATUSES
        else section_by_key(MUSIC_STATUS_SECTION).default_status
    )


def _row_is_nameless(db: Session, model, payload: dict) -> bool:
    """
    True when restoring the row would leave the media entry or group with
    no name
    (display_name.is_a_name: a string, not blank once trimmed), judged as the
    write routes judge it (names_after_write): the row's cell for each name
    column the sheet carries, and the stored entry's value under the row's
    system_id for one it does not. Backup carries every name column, so on a
    full tab the cells decide alone; a narrow tab with no name column updates
    a stored entry, whose names stay, and is nameless only for an id stored
    nowhere.
    """
    stored = None
    if any(field not in payload for field in model._name_fields):
        try:
            system_id = uuid.UUID(str(payload.get("system_id")))
        except ValueError:
            system_id = None
        if system_id is not None:
            stored = db.query(model).filter(model.system_id == system_id).first()
    return not any(
        is_a_name(name) for name in names_after_write(model, payload, stored)
    )


def _missing_relation_endpoint(db: Session, payload: dict):
    """
    A Media Relation row whose end names no entry of that type here.

    Both ends are foreign keys onto media(system_id, media_type), so such a
    row would raise at the tab's single commit and roll back every relation
    the sheet carries. That happens to a sheet backed up from a database that
    still held relations to deleted entries, or to an entry the other machine
    has and this one does not. Returns a one-line reason, or None.
    """
    for end in ("from", "to"):
        media_type = payload.get(f"{end}_type")
        entry_id = payload.get(f"{end}_id")
        exists = (
            entry_id is not None
            and db.query(Media.system_id)
            .filter(Media.system_id == entry_id, Media.media_type == media_type)
            .first()
            is not None
        )
        if not exists:
            logger.warning(
                "Media Relation: no %s entry %s; row skipped.", media_type, entry_id
            )
            return (
                f"Media Relation: its {end} entry ({media_type}, {entry_id}) "
                "is unknown here"
            )
    return None


def _missing_cast_entry(db: Session, tab_name: str, payload: dict):
    """
    A Character Casting or Character Casting Voice row whose (media_type,
    entry_id) names no media entry here.

    A cast row's pair is a foreign key onto media(system_id, media_type)
    (fk_casting_media), and a voice's is one onto its cast row, so such a row
    would raise at the tab's single commit and roll back every row the sheet
    carries. That happens to a sheet backed up from a database that still
    held cast rows of deleted media entries, or naming a media entry the
    other machine has and this one does not. Returns a one-line reason, or
    None.
    """
    media_type = payload.get("media_type")
    entry_id = payload.get("entry_id")
    exists = (
        entry_id is not None
        and db.query(Media.system_id)
        .filter(Media.system_id == entry_id, Media.media_type == media_type)
        .first()
        is not None
    )
    if exists:
        return None
    logger.warning("%s: no %s entry %s; row skipped.", tab_name, media_type, entry_id)
    return f"{tab_name}: its media entry ({media_type}, {entry_id}) is unknown here"


def _resolve_owner_columns(db: Session, tab_name: str, payload: dict):
    """
    Turn a Note or Meme row's owner into exactly one of its four FK columns.

    A current sheet carries the columns themselves. One backed up before
    m5b1notefks / m5b2memefks carries the old (owner_type, owner_id) pair
    instead, which the parsers pass through as `_legacy_owner_type` /
    `_legacy_owner_id`; they are resolved here against `media` and the three
    tier tables and then dropped, because they are not columns.

    Returns None when the row is ready to apply, or a message when its owner
    cannot be resolved - the CHECK would reject such a row anyway, so it is
    skipped and reported rather than written.
    """
    owner_type = payload.pop("_legacy_owner_type", None)
    owner_id = payload.pop("_legacy_owner_id", None)

    if any(payload.get(name) is not None for name in _NOTE_OWNER_COLUMNS):
        return None

    if not owner_type or owner_id is None:
        return f"{tab_name}: a row names no owner; row skipped"

    if owner_type in _NOTE_TIER_COLUMNS:
        payload[_NOTE_TIER_COLUMNS[owner_type]] = owner_id
        return None

    media_row = (
        db.query(Media.system_id)
        .filter(Media.system_id == owner_id, Media.media_type == owner_type)
        .first()
    )
    if media_row is None:
        return (
            f"{tab_name}: no {owner_type} entry {owner_id} here to hang a row on; "
            "row skipped"
        )
    payload["media_id"] = owner_id
    return None


def _match_by_natural_key(db: Session, tab_name: str, payload: dict):
    """
    The local row a derived-identity sheet row denotes, or None.

    A key column the sheet header never carried makes the match impossible to
    state, so it returns None rather than matching on a partial key. A NULL
    part of the key compares as IS NULL, which is what the constraints mean:
    n1u2l3l4s5n6d made them NULLS NOT DISTINCT precisely so a person with no
    name_en still collides with themselves.
    """
    key_cols = DERIVED_IDENTITY_KEYS.get(tab_name)
    if not key_cols:
        return None
    if any(col not in payload for col in key_cols):
        return None

    Model = TAB_MODELS[tab_name]
    query = db.query(Model)
    for col in key_cols:
        if (tab_name, col) in _NORMALISED_KEY_COLUMNS:
            query = query.filter(Model.value_matches(payload[col]))
        else:
            query = query.filter(getattr(Model, col) == payload[col])
    return query.first()


# Key columns whose unique index ignores case and surrounding spaces, so the
# match must too: an exact match would miss the local row, INSERT, and the
# index would roll back the whole tab.
_NORMALISED_KEY_COLUMNS: frozenset[tuple[str, str]] = frozenset(
    {
        ("System Options", "value"),
        ("System Option Alias", "value"),
        ("Source Value", "value"),
    }
)


# The derived-identity tabs whose natural key is not unique: two people,
# studios or publishers may share all four names, here or in the sheet.
# _match_by_natural_key would hand every namesake the same local row and so
# fold two of them into one; these pair one sheet row with one local row
# instead (_match_name_twin).
NAME_IDENTITY_TABS: frozenset[str] = frozenset({"Person", "Studio", "Publisher"})


def _match_name_twin(
    db: Session, tab_name: str, payload: dict, sheet_ids: set, claimed: set
):
    """
    The local row a sheet person, studio or publisher is a copy of under
    another uuid, or None.

    The first local row (lowest public id) holding the same four names - a
    NULL compares as IS NULL - that the sheet does not carry under its own
    uuid (that row is its own sheet copy's match) and that no earlier sheet
    row has already taken. So two namesakes stay two on either side, as
    _match_note_twin keeps two identical notes, and a sheet namesake with no
    local row left to pair with is inserted under its own uuid.
    """
    key_cols = DERIVED_IDENTITY_KEYS[tab_name]
    if any(col not in payload for col in key_cols):
        return None
    Model = TAB_MODELS[tab_name]
    candidates = (
        db.query(Model)
        .filter(*(getattr(Model, col) == payload[col] for col in key_cols))
        .order_by(Model.public_id, Model.system_id)
        .all()
    )
    for local in candidates:
        if local.system_id not in sheet_ids and local.system_id not in claimed:
            return local
    return None


def _foreign_uuid_map(db: Session, parent_tab: str) -> dict[str, object]:
    """
    {uuid as the sheet spells it: uuid as this database spells it}, for one
    derived-identity parent tab.

    Built by reading the parent's OWN tab and matching each of its rows to a
    local row by natural key. Deriving it from the sheet rather than from a
    map threaded through the run is what lets a tab translate on its own -
    the parent tab need not have been pulled first.
    """
    mapping: dict[str, object] = {}
    try:
        matrix = get_all_raw_rows(parent_tab)
    except SheetsUnavailableError:
        logger.warning(
            "Could not read '%s' to translate its uuids; rows citing an "
            "unknown parent will be skipped.",
            parent_tab,
        )
        return mapping
    if not matrix or len(matrix) < 2:
        return mapping

    headers, parser = matrix[0], TAB_PARSERS[parent_tab]
    if parent_tab == "Note":
        return _note_uuid_map(db, headers, matrix[1:])
    if parent_tab in NAME_IDENTITY_TABS:
        return _name_uuid_map(db, parent_tab, headers, matrix[1:])
    for row in matrix[1:]:
        if not row or not any(row):
            continue
        raw = parse_row_to_dict(headers, row)
        payload = {k: v for k, v in parser(raw).items() if k in raw}
        sheet_uuid = payload.get("system_id")
        if not sheet_uuid:
            continue
        local = _match_by_natural_key(db, parent_tab, payload)
        if local is not None:
            mapping[str(sheet_uuid)] = local.system_id
    return mapping


def _name_uuid_map(
    db: Session, parent_tab: str, headers: list, data_rows: list
) -> dict[str, object]:
    """
    {sheet uuid: local uuid} for a person, studio or publisher tab's rows
    whose uuid this database does not hold, paired exactly as restoring the
    tab pairs them (_match_name_twin, in sheet order). A namesake with no
    local row left to pair with maps to nothing, so a row citing it is
    skipped and reported rather than pointed at somebody else.
    """
    parser = TAB_PARSERS[parent_tab]
    Model = TAB_MODELS[parent_tab]
    sheet_ids = _sheet_ids(headers, data_rows)
    claimed: set = set()
    mapping: dict[str, object] = {}
    for row in data_rows:
        if not row or not any(row):
            continue
        raw = parse_row_to_dict(headers, row)
        payload = {k: v for k, v in parser(raw).items() if k in raw}
        sheet_uuid = payload.get("system_id")
        if not sheet_uuid:
            continue
        if db.query(Model.system_id).filter(Model.system_id == sheet_uuid).first():
            continue
        local = _match_name_twin(db, parent_tab, payload, sheet_ids, claimed)
        if local is not None:
            claimed.add(local.system_id)
            mapping[str(sheet_uuid)] = local.system_id
    return mapping


def _note_uuid_map(db: Session, headers: list, data_rows: list) -> dict[str, object]:
    """
    {sheet note uuid: local note uuid} for the Note tab's rows whose uuid this
    database does not hold, matched exactly as restoring the tab matches them:
    a one_per_kind row (music_status) by owner, section and kind, any other by
    _match_note_twin. A personal-scope singleton is not matched, and nor is a
    personal row of a mixed section (_match_note_twin refuses it): neither is
    minted per database.
    """
    parser = TAB_PARSERS["Note"]
    sheet_ids = _sheet_ids(headers, data_rows)
    claimed: set = set()
    mapping: dict[str, object] = {}
    for row in data_rows:
        if not row or not any(row):
            continue
        raw = parse_row_to_dict(headers, row)
        payload = {k: v for k, v in parser(raw).items() if k in raw}
        sheet_uuid = payload.get("system_id")
        if not sheet_uuid or db.get(Note, sheet_uuid) is not None:
            continue
        if _resolve_owner_columns(db, "Note", payload) is not None:
            continue
        _fold_one_row_ost(payload)
        pop_legacy_personal("Note", payload)
        section = section_by_key(payload.get("section") or "")
        if section is not None and section.one_per_kind:
            owner = _note_owner_filters(payload)
            local = (
                db.query(Note)
                .filter(*owner, Note.section == section.key, Note.kind == payload.get("kind"))
                .first()
                if owner
                else None
            )
        elif section is not None and section.scope == SCOPE_PERSONAL:
            local = None
        else:
            local = _match_note_twin(db, payload, sheet_ids, claimed)
            if local is not None:
                claimed.add(local.system_id)
        if local is not None:
            mapping[str(sheet_uuid)] = local.system_id
    return mapping


def _unrestorable_resource_rows(
    db: Session, headers: list, data_rows: list
) -> dict[int, str]:
    """
    {row index: why} for the Resources rows that cannot restore.

    The tab restores in one commit, so a single bad row would roll back the
    whole page. A row is refused when its own shape breaks a CHECK (a group
    with no title or with content, an item with no content, an unknown kind),
    or when its parent is neither on the tab nor already here, or is not a
    group. Refusal propagates: a row whose parent is refused is refused too,
    because it would otherwise name a parent that never lands.

    Decided before the row loop rather than per row, because a child may
    precede its parent on the tab - parent_id is DEFERRABLE for exactly that -
    so a row cannot be judged until every row has been read.
    """
    rows: dict[int, dict] = {}
    for index, row in enumerate(data_rows):
        if not row or not any(row):
            continue
        raw = parse_row_to_dict(headers, row)
        rows[index] = TAB_PARSERS["Resources"](raw)

    kind_of_id: dict = {
        system_id: kind
        for system_id, kind in db.query(ResourceNode.system_id, ResourceNode.kind)
    }
    index_of_id: dict = {}
    for index, payload in rows.items():
        if isinstance(payload.get("system_id"), uuid.UUID):
            index_of_id[payload["system_id"]] = index
            kind_of_id[payload["system_id"]] = payload.get("kind")

    refused: dict[int, str] = {}
    for index, payload in rows.items():
        kind = payload.get("kind")
        title = (payload.get("title") or "").strip()
        content = (payload.get("content") or "").strip()
        if kind not in ("group", "item"):
            refused[index] = f"kind {kind!r} is neither group nor item"
        elif kind == "group" and (not title or payload.get("content") is not None):
            refused[index] = "a group needs a title and no content"
        elif kind == "item" and not content:
            refused[index] = "an item needs content"

    changed = True
    while changed:
        changed = False
        for index, payload in rows.items():
            parent = payload.get("parent_id")
            if index in refused or parent is None:
                continue
            if parent not in kind_of_id:
                refused[index] = f"parent {parent} is on neither the tab nor here"
            elif kind_of_id[parent] != "group":
                refused[index] = f"parent {parent} is not a group"
            elif index_of_id.get(parent) in refused:
                refused[index] = f"parent {parent} was itself refused"
            else:
                continue
            changed = True
    return refused


def execute_pull_specific(
    db: Session,
    tab_name: str,
    action_type: str = "Manual",
    log_action: bool = True,
    may_restore_authz: bool = False,
    split_acg_types: bool = True,
    log_ids: Optional[list] = None,
    select_rows: Optional[Callable[[list, list], list]] = None,
    kept: Optional[list] = None,
) -> dict:
    """
    Pulls data from a specific Google Sheet tab and gracefully Upserts it into PostgreSQL.
    Tracks exact rows added vs updated for logging.

    `split_acg_types` says whether pulling the Franchise tab splits a retired
    ACG franchise type straight away (split_acg_franchise_types), against the
    entries already in this database. Pull All passes False and splits once
    after every tab, because its Franchise tab restores before the entries
    the split decides by.

    `may_restore_authz` says whether the caller holds `admin.authz`. The tabs
    in AUTHZ_TABS carry authorization rather than catalogue data - Users,
    Content Label, and the Media, Collection, Franchise and Series Content
    Label tabs - and Pull writes the sheet INTO this database. Since the sheet is editable by anyone with Google access, a
    caller without that permission must not be able to restore them: otherwise
    typing `admin` into the Users tab's role column and running Pull is a
    promotion. Those tabs are skipped and reported rather than refused, so the
    rest of the restore still lands.

    It defaults to False - least access, not most, the same direction
    role_for_user takes when a role row has vanished. A caller that should be
    able to restore them says so explicitly; the permissive case is therefore
    visible at every call site instead of inherited by accident.

    `log_ids`, when given, receives the id of the row this tab logs, so Pull
    All can link each tab's row to its own.

    `select_rows(headers, data_rows)`, when given, narrows the tab to the rows
    it returns - an area Pull's filter (pipelines/areas.py) - and `kept`, when
    given, receives each restored-or-attempted row as {header: cell}, so the
    area can filter the tabs after this one by it.
    """

    started_at = get_taipei_now()

    def _log(*args, **kwargs):
        log_id = log_data_control(*args, started_at=started_at, **kwargs)
        if log_ids is not None:
            log_ids.append(log_id)

    MODEL_MAP = TAB_MODELS
    PARSER_MAP = TAB_PARSERS

    if tab_name not in MODEL_MAP:
        return {"status": "error", "message": f"Unknown tab: {tab_name}"}

    if tab_name in AUTHZ_TABS and not may_restore_authz:
        message = (
            f"{tab_name}: skipped - restoring it needs admin.authz, because "
            "the sheet decides accounts, roles and content labels."
        )
        logger.warning(message)
        # Its own row, Skipped, so the run's Details name the tab beside the
        # ones that restored.
        if log_action:
            _log(db, "Pull", f"Pull {tab_name}", action_type, "Skipped",
                 error_message=message)
        return {
            "status": "skipped",
            "message": message,
            "processed": 0,
            "rows_added": 0,
            "rows_updated": 0,
            "rows_skipped": 0,
            "credit_conflicts": [],
            "created_entities": [],
            # Deliberately NOT unresolved_refs. That list means "a row that
            # should have restored and did not", and it turns the audit row
            # red. This skip is policy working as intended, and for an account
            # without admin.authz it would happen on EVERY run - a permanently
            # red status is noise that teaches people to ignore red.
            "unresolved_refs": [],
            "skipped_tabs": [message],
        }

    logger.info("Starting Pull Pipeline for '%s'...", tab_name)

    try:
        raw_matrix = get_all_raw_rows(tab_name)
    except SheetsUnavailableError as e:
        # A tab we could not read is not a tab with nothing in it. Reporting
        # this as "no data / Success" is how a Google outage used to slip
        # through a full Pull with the tab silently skipped.
        logger.error("Pull aborted for '%s': %s", tab_name, e)
        if log_action:
            _log(
                db,
                "Pull",
                f"Pull {tab_name}",
                action_type,
                "Failed",
                error_message=str(e),
            )
        return {
            "status": "error",
            "message": str(e),
            "reason": "sheet_unavailable",
        }

    if not raw_matrix or len(raw_matrix) < 2:
        logger.info("No data found in '%s' to pull.", tab_name)
        if log_action:
            _log(db, "Pull", f"Pull {tab_name}", action_type, "Success")
        return {"status": "success", "processed": 0, "rows_added": 0, "rows_updated": 0}

    headers = raw_matrix[0]
    data_rows = raw_matrix[1:]
    refusal = _refuse_stale_shape(tab_name, headers)
    if refusal:
        logger.error("Pull refused for '%s': %s", tab_name, refusal)
        if log_action:
            _log(
                db, "Pull", f"Pull {tab_name}", action_type, "Failed",
                error_message=refusal,
            )
        return {"status": "error", "message": refusal, "reason": "stale_shape"}
    if select_rows is not None:
        data_rows = select_rows(headers, data_rows)
    if kept is not None:
        kept.extend(
            legacy_cell_values(tab_name, parse_row_to_dict(headers, row))
            for row in data_rows
            if row and any(row)
        )
    if tab_name in SELF_REFERENCES:
        data_rows = parents_first(headers, data_rows, SELF_REFERENCES[tab_name])

    Model = MODEL_MAP[tab_name]
    parser = PARSER_MAP[tab_name]

    processed = 0
    rows_added = 0
    rows_updated = 0
    # Rows whose natural key names an entry or a user this database does
    # not have. Reported rather than inserted with a null foreign key.
    rows_skipped = 0
    # Ambiguous link names, collected rather than raised. An admin resolves
    # these with the merge endpoint, and can only merge what the run reports -
    # so every row is attempted and every collision is kept.
    credit_conflicts: list[str] = []
    # Names that matched no stored entity, so find-or-create is about to mint
    # one. Not an error - a genuinely new studio typed into a sheet cell must
    # still be created - but a silent mint is how 45 duplicate studios grew
    # here unnoticed, so the run reports them.
    created_entities: list[str] = []
    # References the sheet names that this database cannot resolve - an
    # unknown role, an unknown username, an entry no media row matches, a
    # header that is not a column any more. The row is skipped rather than
    # allowed to fail the whole tab, but a skipped row is LOST DATA on a
    # restore, so it is reported rather than only logged. execute_pull_all
    # folds these into the Pull All audit row.
    unresolved_refs: list[str] = []
    # What the franchise, series and collection lookups did: each group
    # created from a name that matched none (reported with created_entities)
    # and each link left empty - a name matching none or several records, a
    # series the entry's franchise cannot hold - reported as a warning.
    links = PullLinks(tab_name)
    # Rows whose content rating none of the three reads as, restored as
    # `unrestricted` (content_rating.normalize_content_rating): one line per
    # row, naming it, for the tab's log row and the run's details.
    rating_notes: list[str] = []
    # Rows that had to be filed under the installation owner while there is
    # none (installation_owner_id() answered None). Counted apart from
    # rows_skipped and reported by name, so "nobody to file under" is never
    # read as an ordinary bad row.
    owner_missing = 0
    # A header this tab cannot store and does not mean to carry. Decided once
    # from the header row rather than per row, because it is a property of the
    # sheet, not of any one entry: a tab with a thousand stale rows must not
    # write a thousand lines into the audit row.
    for stale in unexpected_headers(tab_name, headers):
        unresolved_refs.append(
            f"{tab_name}: column {stale!r} is not on this model any more"
        )

    # Resources rows that would break the tab's single commit, decided up front
    # because a child row may come before its parent. Empty for every other tab.
    refused_resources = (
        _unrestorable_resource_rows(db, headers, data_rows)
        if tab_name == "Resources"
        else {}
    )

    # Built on first use, and only for the two tabs that need it: reading the
    # parent tab costs a Sheets round trip, so a tab that cites no derived
    # identity never pays for one.
    parent_refs = DERIVED_IDENTITY_PARENTS.get(tab_name, ())
    # One map per parent tab, however many columns cite it.
    foreign_uuids: dict[str, dict[str, object]] = {}

    # For the Note tab's twin match (see _match_note_twin): which ids the sheet
    # carries, and which local rows an earlier sheet row has already claimed.
    note_sheet_ids = _sheet_ids(headers, data_rows) if tab_name == "Note" else set()
    claimed_note_twins: set = set()
    # The same pair for a person, studio or publisher (see _match_name_twin).
    name_sheet_ids = (
        _sheet_ids(headers, data_rows) if tab_name in NAME_IDENTITY_TABS else set()
    )
    claimed_name_twins: set = set()

    for row_index, row in enumerate(data_rows):
        if not row or not any(row):
            continue

        if row_index in refused_resources:
            unresolved_refs.append(
                f"Resources: row {row_index + 2} skipped - "
                f"{refused_resources[row_index]}"
            )
            rows_skipped += 1
            continue

        raw_header_dict = legacy_cell_values(
            tab_name, parse_row_to_dict(headers, row)
        )
        clean_header_dict = parser(raw_header_dict)
        if unknown_content_rating(raw_header_dict.get("content_rating")):
            rating_notes.append(
                _content_rating_note(tab_name, row_index, raw_header_dict)
            )

        # Keep only the columns the sheet header actually carried. Every parser
        # emits its full key set regardless of the incoming header, so a tab
        # whose header row predates a migration would otherwise arrive as
        # {"new_col": None} and the setattr loop below would null a perfectly
        # good DB value on every Pull. parse_row_to_dict builds raw_header_dict
        # purely from the header row, so membership in it is an exact "was this
        # column in the sheet?" test.
        #
        # A blank cell is deliberately NOT filtered: the column is present, it
        # parses to None, and that still means "clear this value".
        parsed_all = clean_header_dict
        clean_header_dict = {
            key: value
            for key, value in clean_header_dict.items()
            if key in raw_header_dict
        }

        # The Plan Next tab's header carries the human-readable (scope,
        # target_id) pair, and parse_plan_next_from_sheet translates it into
        # the three owner columns. Those columns are not in the header, so the
        # filter above would drop exactly what the row is about - put them
        # back. All three are written, because "no owner at all" is what the
        # CHECK constraint rejects and what should reject the row.
        if tab_name == "Plan Next" and "target_id" in raw_header_dict:
            for column in ("media_id", "franchise_id", "series_id"):
                clean_header_dict[column] = parsed_all[column]

        # The same shape for Note and Meme. Their parsers rename a pre-
        # m5b1notefks sheet's (owner_type, owner_id) pair to `_legacy_*`, and
        # those names are not in the header either, so the filter above would
        # drop the row's only statement of its owner.
        if tab_name in ("Note", "Meme"):
            for key in ("_legacy_owner_type", "_legacy_owner_id"):
                if key in parsed_all:
                    clean_header_dict[key] = parsed_all[key]

        # And for a tab written before a column was renamed (RENAMED_COLUMNS).
        for legacy, columns in RENAMED_COLUMNS.get(tab_name, {}).items():
            if legacy in raw_header_dict and not any(
                column in raw_header_dict for column in columns
            ):
                for column in columns:
                    clean_header_dict[column] = parsed_all[column]

        # And for a Movies or Anime Movie tab written before a film's
        # airing_status became release_status: the parser reads the old
        # column into the new one, which the header does not name. Only when
        # the sheet carries no release_status, so a current tab is read
        # exactly as written.
        if (
            tab_name in ("Movies", "Anime Movie")
            and "airing_status" in raw_header_dict
            and "release_status" not in raw_header_dict
        ):
            clean_header_dict["release_status"] = parsed_all["release_status"]

        # The list tab carries a natural key and never the three ids, so this
        # has to run before ANYTHING tries to match the row: the natural-key
        # match itself is on (user_id, media_id), which do not exist in the
        # payload until this resolves them.
        # Labels are defined in code (app/services/rbac/labels.py). The tab
        # still travels because its uuids are what Media and Franchise Content
        # Label cite, and DERIVED_IDENTITY_PARENTS translates them by key. A
        # row whose key the code does not name is not a label here: skipped
        # and reported, never minted. The row holds only its id and key; name,
        # description and order are read from the code.
        if tab_name == "Content Label":
            label_key = clean_header_dict.get("key")
            if label_key not in LABEL_KEYS:
                unresolved_refs.append(
                    f"Content Label: {label_key!r} is not a content label here"
                )
                rows_skipped += 1
                continue

        if tab_name == "User Media List":
            unresolved = resolve_user_media_list_key(db, clean_header_dict)
            if unresolved is not None:
                unresolved_refs.append(unresolved)
                rows_skipped += 1
                continue

        # A highlight group order: the same natural key, then the value as
        # the write path stores it. A cell that is not a list of names is
        # reported rather than guessed at, and an empty order is not stored.
        if tab_name == "User Highlight Group Order":
            if clean_header_dict.get("media_type") not in GROUP_ORDER_TYPES:
                unresolved = (
                    f"{tab_name}: a {clean_header_dict.get('media_type')!r} "
                    "entry has no highlight groups"
                )
            else:
                unresolved = resolve_user_media_list_key(
                    db, clean_header_dict, tab_name=tab_name
                )
            if unresolved is None:
                try:
                    clean_header_dict["group_order"] = normalize_group_order(
                        clean_header_dict.get("group_order")
                    )
                except ValueError:
                    unresolved = (
                        f"{tab_name}: the order for user "
                        f"{raw_header_dict.get('username')!r} is not a list "
                        "of names"
                    )
                else:
                    if clean_header_dict["group_order"] is None:
                        rows_skipped += 1
                        continue
            if unresolved is not None:
                unresolved_refs.append(unresolved)
                rows_skipped += 1
                continue

        # plan_next.user_id and seasonal.user_id are NOT NULL. Both tabs carry
        # `username` since Step 4, and it is resolved here - before the
        # natural-key match below, because user_id is part of both tables'
        # keys, and before the Seasonal upsert, whose primary key IS the pair.
        #
        # The fallback is for a sheet written before Step 4, which has no
        # username header at all: everything in it belonged to one account,
        # and _restore_owner_id names the one the Step 3 migrations backfilled
        # to. A header that IS present and names nobody is a different thing -
        # that row's owner is unknown, so it is skipped and reported rather
        # than quietly filed under the admin.
        #
        # Order Follow, User Rating, User Book Unit Rating, Note Mark
        # and User Favorite have carried `username` from their first day, so
        # they reach the fallback only for a hand-built sheet; they share the
        # block for the resolution.
        if tab_name in (
            "Plan Next",
            "Seasonal",
            "Order Follow",
            "Order Follow Skip",
            "User Rating",
            "User Book Unit Rating",
            "Note Mark",
            "User Favorite",
        ):
            username = parse_from_sheet(raw_header_dict.get("username"), str)
            if username:
                owner_row = (
                    db.query(User).filter(User.username == username).first()
                )
                if owner_row is None:
                    logger.warning(
                        "%s: no user named %r; row skipped.", tab_name, username
                    )
                    unresolved_refs.append(
                        f"{tab_name}: user {username!r} is unknown here"
                    )
                    rows_skipped += 1
                    continue
                owner = owner_row.id
            else:
                owner = _restore_owner_id(db)
            if owner is None:
                logger.warning(
                    "No installation owner; skipping the %s row.", tab_name
                )
                owner_missing += 1
                rows_skipped += 1
                continue
            clean_header_dict["user_id"] = owner

        # A skip names its follow by (user, list), resolved just above and
        # carried in the sheet; neither is a column of the skip row. A row
        # whose follow is not here - the follow was not restored, or names an
        # order this database lacks - is skipped and reported.
        if tab_name == "Order Follow Skip":
            user_id = clean_header_dict.pop("user_id")
            list_id = clean_header_dict.pop("list_id", None)
            follow = (
                db.query(OrderFollow)
                .filter(
                    OrderFollow.user_id == user_id,
                    OrderFollow.list_id == list_id,
                )
                .first()
                if list_id is not None
                else None
            )
            if follow is None:
                unresolved_refs.append(
                    f"Order Follow Skip: no follow of order {list_id} by "
                    f"{raw_header_dict.get('username')!r} here; row skipped"
                )
                rows_skipped += 1
                continue
            clean_header_dict["follow_id"] = follow.system_id

        # A mark is stored only while it holds something, as the write path
        # keeps it (note_marks.write_mark): a cell that is not an object of
        # values, or holds none, is not a mark.
        if tab_name == "Note Mark" and "values" in clean_header_dict:
            values = clean_mark_values(clean_header_dict.get("values"))
            if values is None:
                rows_skipped += 1
                continue
            clean_header_dict["values"] = values

        # A relation to an entry this database does not hold is skipped and
        # reported, rather than failing every relation at the commit.
        if tab_name == "Media Relation":
            unresolved = _missing_relation_endpoint(db, clean_header_dict)
            if unresolved is not None:
                unresolved_refs.append(unresolved)
                rows_skipped += 1
                continue

        # So is a cast row, or a voice, of a media entry this database does
        # not hold.
        if tab_name in ("Character Casting", "Character Casting Voice"):
            unresolved = _missing_cast_entry(db, tab_name, clean_header_dict)
            if unresolved is not None:
                unresolved_refs.append(unresolved)
                rows_skipped += 1
                continue

        # Note and Meme alone carry the pre-m5b1notefks (owner_type, owner_id)
        # pair their parsers rename to _legacy_*; Quote never had one.
        if tab_name in ("Note", "Meme"):
            unresolved = _resolve_owner_columns(db, tab_name, clean_header_dict)
            if unresolved is not None:
                unresolved_refs.append(unresolved)
                rows_skipped += 1
                continue

        # The tabs carry the author of a note, meme or quote as `username`
        # rather than as the uuid: users.id is minted per database - the
        # `admin` account above all, which app/main.py mints on every machine
        # - so the sheet's uuid would name nobody here. The same resolution
        # Plan Next's username gets above.
        #
        # A blank `username` cell is an unattributed row - its author's
        # account was deleted - and stays unattributed, except a personal
        # note, which belongs to somebody by definition.
        #
        # What differs is a miss. A name nobody here holds, a blank cell on a
        # personal note, or a sheet written before the column existed - which
        # carries author_id as a uuid, tried first - falls back to the
        # installation owner rather than skipping the row: a line whose author
        # is uncertain is still the line, and the sheet is its only copy.
        # Without the fallback the FK raises at the tab's commit and rolls
        # back every row on it, which is how Pull All once lost the whole
        # Quote tab.
        if tab_name in ("Note", "Meme", "Quote"):
            author_name = parse_from_sheet(raw_header_dict.get("username"), str)
            author = clean_header_dict.get("author_id")
            unattributed = (
                not author_name
                and author is None
                and "username" in raw_header_dict
                and not _is_personal_note_row(tab_name, clean_header_dict)
            )
            if unattributed:
                clean_header_dict["author_id"] = None
            else:
                if author_name:
                    known = (
                        db.query(User)
                        .filter(User.username == author_name)
                        .first()
                    )
                    if known is None:
                        logger.warning(
                            "%s: no user named %r; row filed under the "
                            "installation owner.",
                            tab_name,
                            author_name,
                        )
                else:
                    known = (
                        db.query(User).filter(User.id == author).first()
                        if author is not None
                        else None
                    )
                author_id = (
                    known.id if known is not None else _restore_owner_id(db)
                )
                if author_id is None:
                    # With no owner to fall back to, the row is skipped here
                    # rather than filed under nobody.
                    logger.warning(
                        "No installation owner; skipping the %s row.", tab_name
                    )
                    owner_missing += 1
                    rows_skipped += 1
                    continue
                clean_header_dict["author_id"] = author_id

        # A copy row belongs to whoever bought it. The sheet holds one
        # person's collection, so every row it restores is filed under the
        # installation owner (installation_owner_id - not whoever runs the
        # Pull) - and a stale user_id that a Backup did write is ignored
        # rather than trusted, because it names a uuid from whichever database
        # wrote it.
        #
        # A Game Choice Mark is personal in the same way and restored the same
        # way: the installation owner holds every mark the sheet carries.
        # Runs before the mark's natural-key match, which keys on user_id.
        if tab_name in ("Game Copy", "Game Choice Mark"):
            owner = installation_owner_id(db)
            if owner is None:
                owner_missing += 1
                rows_skipped += 1
                continue
            clean_header_dict["user_id"] = owner

        # Credit/tag columns (studio, director, genre_main, ...) back no
        # column on the entry model: media_credit and media_tag hold them.
        # Read straight from the raw row - every header sheet_link_headers
        # names, whatever the tab's parser emits - and popped from the
        # payload so neither the setattr loop nor Model(**...) below sees
        # them; applied via replace_credits/replace_tags once the row itself
        # exists, further down. Only a header the sheet carries is applied:
        # an absent one leaves the links as they are, a present but empty
        # cell clears them.
        media_type = MEDIA_TYPE_FOR_TAB.get(tab_name)

        # Every media entry, collection, franchise and series needs at least
        # one name, and Pull is not lenient about it: a row that would leave
        # its record with no name (_row_is_nameless) is skipped and reported -
        # never inserted (the flush would refuse it and roll back the whole
        # tab) and never allowed to blank the names of a record stored under
        # its id. Checked here, before the parent hierarchy below resolves -
        # and may create - a franchise for a row that is not going to be
        # stored.
        if (media_type or Model in GROUP_MODELS) and _row_is_nameless(
            db, Model, clean_header_dict
        ):
            unresolved_refs.append(
                f"{tab_name}: row {row_index + 2} "
                f"({clean_header_dict.get('system_id') or 'no system_id'}) "
                "has no name; row skipped"
            )
            rows_skipped += 1
            continue

        pending_credits: list[tuple[str, object]] = []
        pending_tags: list[tuple[str, object]] = []
        if media_type:
            for role in credit_roles_for(media_type):
                header = sheet_column_for(media_type, role.key)
                clean_header_dict.pop(header, None)
                if header in raw_header_dict:
                    pending_credits.append((role.key, raw_header_dict[header]))
            for field in tag_fields_for(media_type):
                header = sheet_column_for(media_type, field.key)
                older = older_sheet_headers(media_type, field.key)
                for name in (header, *older):
                    clean_header_dict.pop(name, None)
                # The current header wins; an older sheet's header is read
                # only when the current one is absent (OLDER_SHEET_HEADERS).
                present = next(
                    (name for name in (header, *older) if name in raw_header_dict),
                    None,
                )
                if present is not None:
                    pending_tags.append((field.key, raw_header_dict[present]))

        # The Character tab's appearance and trait cells, the same idea. The
        # parser does not carry them, so they are read from the raw row - and
        # only when the header is there: a sheet written before the columns
        # existed leaves a character's tags as they are, while a present but
        # empty cell clears them, the rule every other column follows.
        pending_character_tags: list[tuple[str, object]] = []
        if TAB_BY_NAME[tab_name].character_tags:
            for header in character_tag_sheet_headers():
                if header in raw_header_dict:
                    pending_character_tags.append((header, raw_header_dict[header]))

        # An alias row's media types, the same idea: one JSON-list cell
        # backing system_option_alias_type, applied once the row has its local
        # id. A sheet written before the column existed leaves the row's types
        # as they are.
        pending_alias_types = None
        if tab_name == "System Option Alias":
            clean_header_dict.pop("media_types", None)
            if "media_types" in raw_header_dict:
                pending_alias_types = names_from_sheet_value(
                    raw_header_dict["media_types"]
                )

        # A child of a derived-identity tab cites its parent by the uuid the
        # OTHER database minted. Translate it to the local one before anything
        # stores it; a reference that survives untranslated is dangling, and
        # the FK violation it raises at commit rolls back the whole tab.
        unresolved_parent = False
        for fk_column, parent_tab in parent_refs:
            sheet_ref = clean_header_dict.get(fk_column)
            if sheet_ref is None:
                continue
            known_locally = (
                db.query(TAB_MODELS[parent_tab])
                .filter(TAB_MODELS[parent_tab].system_id == sheet_ref)
                .first()
            )
            if known_locally is not None:
                continue
            if parent_tab not in foreign_uuids:
                foreign_uuids[parent_tab] = _foreign_uuid_map(db, parent_tab)
            local_ref = foreign_uuids[parent_tab].get(str(sheet_ref))
            if local_ref is None:
                logger.warning(
                    "Could not resolve %s %s for the %s tab. Skipping row.",
                    fk_column,
                    sheet_ref,
                    tab_name,
                )
                unresolved_refs.append(
                    f"{tab_name}: {fk_column} {sheet_ref} names no {parent_tab} "
                    "row here; row skipped"
                )
                unresolved_parent = True
                break
            clean_header_dict[fk_column] = local_ref
        if unresolved_parent:
            rows_skipped += 1
            continue

        # An h-game scope on a Game Genre or Game Theme value, from a sheet
        # older than the split (RETIRED_OPTION_SCOPES). Skipped quietly: it is
        # the sheet being older than the code, not a fault to report.
        if tab_name == "System Option Scope" and _is_retired_option_scope(
            db, clean_header_dict
        ):
            rows_skipped += 1
            continue

        # Resolve the group cells -> UUIDs, by the one rule of hierarchy.py.
        # An entry tab's franchise cell is a name in the entry's family (blank:
        # the entry's own names), created typed for the media type when none
        # matches; its series cell a name within that franchise, created under
        # it when none matches. A name matching two or more records leaves the
        # link empty, and every created group and empty link is reported
        # (`links`). Anime movie has no series.
        if media_type and (
            "franchise_id" in clean_header_dict or "series_id" in clean_header_dict
        ):
            spec = _SPEC_FOR_MEDIA_TYPE[media_type]
            # The row's own names: a franchise or series created for it is
            # named from them.
            names = {
                key: clean_header_dict.get(column)
                for key, column in spec.hierarchy_names.items()
            }
            if "franchise_id" in clean_header_dict:
                franchise_id = resolve_franchise(
                    db, clean_header_dict["franchise_id"], names, media_type, links
                )
                clean_header_dict["franchise_id"] = franchise_id
            else:
                franchise_id = _stored_franchise_id(db, clean_header_dict)
            if spec.has_series and "series_id" in clean_header_dict:
                try:
                    clean_header_dict["series_id"] = resolve_series(
                        db, clean_header_dict["series_id"], franchise_id, links, names
                    )
                except HierarchyError as exc:
                    links.add_empty(
                        f"row {row_index + 2}: {exc} Series left empty"
                    )
                    clean_header_dict["series_id"] = None
        elif tab_name == "Series" and "franchise_id" in clean_header_dict:
            # A series keeps its row when its franchise cannot be found: it
            # stays without one, listed by the Media Entries and Series Without a
            # franchise check, and no franchise is created for it.
            cell = clean_header_dict["franchise_id"]
            if cell is None or (isinstance(cell, str) and not cell.strip()):
                links.add_empty(
                    f"row {row_index + 2}: blank franchise; series kept without one"
                )
                clean_header_dict["franchise_id"] = None
            elif isinstance(cell, str):
                found = find_all_by_names(db, Franchise, FRANCHISE_NAME_COLUMNS, [cell])
                if len(found) == 1:
                    clean_header_dict["franchise_id"] = found[0].system_id
                else:
                    links.add_empty(
                        f"row {row_index + 2}: franchise {cell.strip()!r} "
                        + (
                            f"matches {len(found)} franchises"
                            if found
                            else "is unknown here"
                        )
                        + "; series kept without one"
                    )
                    clean_header_dict["franchise_id"] = None
        elif "franchise_id" in clean_header_dict and isinstance(
            clean_header_dict["franchise_id"], str
        ):
            fname = clean_header_dict["franchise_id"]
            if fname.strip():
                found = find_all_by_names(db, Franchise, FRANCHISE_NAME_COLUMNS, [fname])
                if len(found) == 1:
                    clean_header_dict["franchise_id"] = found[0].system_id
                else:
                    problem = (
                        f"matches {len(found)} franchises" if found else "is unknown here"
                    )
                    logger.warning(
                        "Could not resolve franchise FK for: %s (%s). Skipping row.",
                        fname,
                        problem,
                    )
                    unresolved_refs.append(
                        f"{tab_name}: franchise {fname!r} {problem}; row skipped"
                    )
                    rows_skipped += 1
                    continue

        if "collection_id" in clean_header_dict and isinstance(
            clean_header_dict["collection_id"], str
        ):
            cname = clean_header_dict["collection_id"].strip()
            found = []
            if cname:
                found = find_all_by_names(
                    db,
                    Collection,
                    (
                        Collection.collection_name_en,
                        Collection.collection_name_cn,
                        Collection.collection_name_roman,
                        Collection.collection_name_jp,
                        Collection.collection_name_alt,
                    ),
                    [cname],
                )
                if len(found) != 1:
                    links.add_empty(
                        f"row {row_index + 2}: collection {cname!r} "
                        + (
                            f"matches {len(found)} collections"
                            if found
                            else "is unknown here"
                        )
                        + "; kept with no collection"
                    )
            # Deliberately does NOT skip the row: Collection is an optional tier,
            # so an unknown name must not drop an otherwise valid franchise.
            clean_header_dict["collection_id"] = (
                found[0].system_id if len(found) == 1 else None
            )

        if "series_id" in clean_header_dict and isinstance(
            clean_header_dict["series_id"], str
        ):
            sname = clean_header_dict["series_id"]
            if sname.strip():
                found = find_all_by_names(db, Series, SERIES_NAME_COLUMNS, [sname])
                if len(found) == 1:
                    clean_header_dict["series_id"] = found[0].system_id
                else:
                    problem = (
                        f"matches {len(found)} series" if found else "is unknown here"
                    )
                    logger.warning(
                        "Could not resolve series FK for: %s (%s). Skipping row.",
                        sname,
                        problem,
                    )
                    unresolved_refs.append(
                        f"{tab_name}: series {sname!r} {problem}; row skipped"
                    )
                    rows_skipped += 1
                    continue

        # Media Source carries the option it targets as (category, value),
        # not as a raw option_id - system_option mints a different uuid in
        # every database (see DERIVED_IDENTITY_KEYS). Resolve it into a LOCAL
        # option_id here, before the natural-key match below runs, so that
        # match compares option_id the ordinary way. option_category/
        # option_value are not real columns on the model (they never reach
        # clean_header_dict, which parse_media_source_from_sheet never
        # emits them into), so they are read straight out of the raw sheet
        # row - the same source pending_credits/pending_tags read from above.
        if tab_name == "Media Source":
            if "option_category" in raw_header_dict or "option_value" in raw_header_dict:
                category = parse_from_sheet(raw_header_dict.get("option_category"), str)
                value = parse_from_sheet(raw_header_dict.get("option_value"), str)
                option = None
                if category and value:
                    option = (
                        db.query(SystemOption)
                        .filter(
                            SystemOption.category == category,
                            SystemOption.value_matches(value),
                        )
                        .first()
                    )
                    if option is None:
                        # Skipping the row, not blanking option_id: a `main`
                        # row with neither option_id nor name violates
                        # ck_media_source_one_target and rolls the WHOLE tab
                        # back, so one value renamed on the other machine
                        # would lose every source. Same treatment as an
                        # unresolvable series FK above.
                        logger.warning(
                            "Could not resolve system_option (%s, %s) for the "
                            "Media Source tab. Skipping row.",
                            category,
                            value,
                        )
                        unresolved_refs.append(
                            f"Media Source: option ({category}, {value}) is "
                            "unknown here; row skipped"
                        )
                        rows_skipped += 1
                        continue
                clean_header_dict["option_id"] = option.system_id if option else None

        # The Users tab carries the role NAME, not role_id: role.system_id is
        # minted per database by ensure_rbac_seed. Resolve it locally.
        # role_id is NOT NULL with ondelete="RESTRICT", so a row with no
        # resolvable role cannot be stored at all - skip it and report, the
        # way an unresolvable series FK above is handled.
        if tab_name == "Users":
            role_name = parse_from_sheet(raw_header_dict.get("role"), str)
            role = None
            if role_name:
                role = db.query(Role).filter(Role.name == role_name).first()
            if role is None:
                logger.warning(
                    "Could not resolve role %r for user %r on the Users tab. "
                    "Skipping row.",
                    role_name,
                    clean_header_dict.get("username"),
                )
                unresolved_refs.append(
                    f"Users: role {role_name!r} for user "
                    f"{clean_header_dict.get('username')!r} is unknown here"
                )
                rows_skipped += 1
                continue
            clean_header_dict["role_id"] = role.system_id

            # No admin account is ever the installation owner. The row is
            # restored - role and all - without the flag, and reported, the
            # way a bad mode pair below is dropped: refusing the whole row
            # would leave the account's other columns stale, and raising
            # would roll back every account on the tab. Dropping it before the
            # flag-clearing below also keeps the local owner's flag in place.
            if role.name == ADMIN_ROLE_NAME and clean_header_dict.get(
                "is_installation_owner"
            ):
                username = clean_header_dict.get("username")
                logger.warning(
                    "Users: %r holds the admin role; restoring it without "
                    "is_installation_owner.",
                    username,
                )
                unresolved_refs.append(
                    f"Users: {username!r} is an admin account and cannot be the "
                    "installation owner; restored without the flag"
                )
                clean_header_dict["is_installation_owner"] = False

            # The mode pair travels together and must satisfy the three
            # ck_users_mode_* constraints, or the tab's commit raises and
            # rolls back every account. A bad pair - one half missing, an
            # unknown key, a default above the ceiling - is dropped and
            # reported, and the account keeps its local pair (or, if new, the
            # columns' default).
            if "mode_ceiling" in clean_header_dict or "mode_default" in clean_header_dict:
                ceiling = clean_header_dict.pop("mode_ceiling", None)
                default = clean_header_dict.pop("mode_default", None)
                try:
                    check_mode_pair(ceiling, default)
                    if not {"mode_ceiling", "mode_default"} <= raw_header_dict.keys():
                        raise ValueError("the tab carries only one of the two columns")
                except ValueError as exc:
                    logger.warning(
                        "Users: ignoring mode pair (%r, %r) for user %r: %s",
                        ceiling,
                        default,
                        clean_header_dict.get("username"),
                        exc,
                    )
                    unresolved_refs.append(
                        f"Users: mode pair ({ceiling!r}, {default!r}) for user "
                        f"{clean_header_dict.get('username')!r} is invalid ({exc}); "
                        "kept the local one"
                    )
                else:
                    # null(), not None: an INSERT omits a None attribute and
                    # the columns' `normal` default fires, so a parked account
                    # would arrive with a mode.
                    clean_header_dict["mode_ceiling"] = (
                        null() if ceiling is None else ceiling
                    )
                    clean_header_dict["mode_default"] = (
                        null() if default is None else default
                    )

            # ix_one_installation_owner is a PARTIAL UNIQUE index over the
            # whole table, so restoring the sheet's owner while a different
            # local account still holds the flag raises at the tab's commit
            # and rolls back every user - the failure shape that killed the
            # whole Quote tab in 709f9f00. The sheet is the authority on whose
            # collection this is, so clear the flag locally first and let this
            # row set it. Flushed, not merely staged: the index is checked per
            # statement, not at commit. Only OTHER accounts are cleared: the
            # row's own account (matched by username, the identity a Users
            # row travels on) may already hold it, and clearing it there too
            # would leave the row's update seeing no change and the flag gone.
            if clean_header_dict.get("is_installation_owner"):
                db.query(User).filter(
                    User.is_installation_owner,
                    User.username != clean_header_dict.get("username"),
                ).update({"is_installation_owner": False}, synchronize_session=False)
                db.flush()

        # The tab's primary-key column, read off its model rather than listed:
        # `id` on the autoincrement integer tables and on users, `seasonal`
        # on Seasonal, `system_id` everywhere else. A list here once left out
        # System Option Alias, so its sheet `id` was never treated as the key,
        # survived DERIVED_IDENTITY_MINTED_PK's pop and was written onto
        # whichever local row the natural key matched - colliding with the
        # local row that already held that id.
        # Seasonal's key is (user_id, seasonal); its sheet rows are matched
        # on `seasonal` and the user is resolved separately.
        pk_field = "seasonal" if tab_name == "Seasonal" else _primary_key_column(Model)
        pk_value = clean_header_dict.get(pk_field)

        # Smart Primary Key Logic (Upsert vs Insert)
        if not pk_value or (isinstance(pk_value, str) and not pk_value.strip()):
            existing_record = None
            if tab_name == "Franchise":
                name = clean_header_dict.get(
                    "franchise_name_en"
                ) or clean_header_dict.get("franchise_name_cn")
                if name:
                    existing_record = (
                        db.query(Franchise)
                        .filter(
                            or_(
                                Franchise.franchise_name_en == name,
                                Franchise.franchise_name_cn == name,
                            )
                        )
                        .first()
                    )
            elif tab_name == "Collection":
                name = clean_header_dict.get(
                    "collection_name_en"
                ) or clean_header_dict.get("collection_name_cn")
                if name:
                    existing_record = (
                        db.query(Collection)
                        .filter(
                            or_(
                                Collection.collection_name_en == name,
                                Collection.collection_name_cn == name,
                            )
                        )
                        .first()
                    )
            elif tab_name == "System Configs":
                # config_key is UNIQUE, so an id-less row whose key already
                # exists locally would fail the INSERT and roll back the whole
                # tab. Match on the key instead and update it in place.
                config_key = clean_header_dict.get("config_key")
                if config_key:
                    existing_record = (
                        db.query(SystemConfigs)
                        .filter(SystemConfigs.config_key == config_key)
                        .first()
                    )
            elif tab_name == "Order List":
                # An id-less row is matched on owner + name. Items have no
                # natural key at all, so an id-less item row always inserts.
                name = clean_header_dict.get("list_name")
                owner_franchise = clean_header_dict.get("franchise_id")
                owner_collection = clean_header_dict.get("collection_id")
                if name and (owner_franchise or owner_collection):
                    existing_record = (
                        db.query(OrderList)
                        .filter(
                            OrderList.list_name == name,
                            OrderList.franchise_id == owner_franchise,
                            OrderList.collection_id == owner_collection,
                        )
                        .first()
                    )
            elif tab_name == "Meme":
                # An id-less row is matched on the owner plus its text, so
                # re-importing the same sheet updates rather than duplicating.
                # Memes have no name of their own to match on.
                m_owner = _owner_column_filters(Meme, clean_header_dict)
                m_text = clean_header_dict.get("text")
                if m_owner and m_text:
                    existing_record = (
                        db.query(Meme)
                        .filter(*m_owner, Meme.text == m_text)
                        .first()
                    )
            elif tab_name == "Note":
                # An id-less row is matched on owner + section + content, so
                # re-importing the same sheet updates rather than duplicating.
                # Notes have no name of their own to match on.
                n_owner = _note_owner_filters(clean_header_dict)
                n_section = clean_header_dict.get("section")
                n_content = clean_header_dict.get("content")
                # Deliberately not guarded on n_content like the other three:
                # a blank cell parses to None (parse_note_from_sheet blanks
                # empty strings before typing), and SQLAlchemy renders
                # `Note.content == None` as IS NULL, so a content-less note
                # still matches its existing row instead of duplicating on
                # every pull. Guarding on it here would make every blank-
                # content row skip the match and insert fresh each time.
                if n_owner and n_section:
                    existing_record = (
                        db.query(Note)
                        .filter(
                            *n_owner,
                            Note.section == n_section,
                            Note.content == n_content,
                        )
                        .first()
                    )
            elif tab_name == "Quote":
                # An id-less row is matched on the entry it belongs to plus its
                # text, so re-importing the same sheet updates rather than
                # duplicating. Quotes have no name of their own to match on.
                q_media_id = clean_header_dict.get("media_id")
                q_text = clean_header_dict.get("text")
                if q_media_id and q_text:
                    existing_record = (
                        db.query(Quote)
                        .filter(
                            Quote.media_id == q_media_id,
                            Quote.text == q_text,
                        )
                        .first()
                    )
            elif tab_name == "Series":
                name = clean_header_dict.get("series_name_en") or clean_header_dict.get(
                    "series_name_cn"
                )
                if name:
                    existing_record = (
                        db.query(Series)
                        .filter(
                            or_(
                                Series.series_name_en == name,
                                Series.series_name_cn == name,
                            )
                        )
                        .first()
                    )
            elif tab_name == "Anime":
                name = clean_header_dict.get("anime_name_en") or clean_header_dict.get(
                    "anime_name_cn"
                )
                if name:
                    existing_record = (
                        db.query(Anime)
                        .filter(
                            or_(
                                Anime.anime_name_en == name, Anime.anime_name_cn == name
                            )
                        )
                        .first()
                    )
            elif tab_name == "Anime Movie":
                name = clean_header_dict.get(
                    "anime_movie_name_en"
                ) or clean_header_dict.get("anime_movie_name_cn")
                if name:
                    existing_record = (
                        db.query(AnimeMovies)
                        .filter(
                            or_(
                                AnimeMovies.anime_movie_name_en == name,
                                AnimeMovies.anime_movie_name_cn == name,
                            )
                        )
                        .first()
                    )
            elif tab_name == "Movies":
                name = clean_header_dict.get("movie_name_en") or clean_header_dict.get(
                    "movie_name_cn"
                )
                if name:
                    existing_record = (
                        db.query(Movies)
                        .filter(
                            or_(
                                Movies.movie_name_en == name,
                                Movies.movie_name_cn == name,
                            )
                        )
                        .first()
                    )
            elif tab_name == "TV Shows":
                name = clean_header_dict.get("tv_name_en") or clean_header_dict.get(
                    "tv_name_cn"
                )
                if name:
                    existing_record = (
                        db.query(TVShows)
                        .filter(
                            or_(
                                TVShows.tv_name_en == name,
                                TVShows.tv_name_cn == name,
                            )
                        )
                        .first()
                    )
            elif tab_name == "Cartoons":
                name = clean_header_dict.get(
                    "cartoon_name_en"
                ) or clean_header_dict.get("cartoon_name_cn")
                if name:
                    existing_record = (
                        db.query(Cartoon)
                        .filter(
                            or_(
                                Cartoon.cartoon_name_en == name,
                                Cartoon.cartoon_name_cn == name,
                            )
                        )
                        .first()
                    )
            elif tab_name == "Manga":
                name = clean_header_dict.get("manga_name_en") or clean_header_dict.get(
                    "manga_name_cn"
                )
                if name:
                    existing_record = (
                        db.query(Manga)
                        .filter(
                            or_(
                                Manga.manga_name_en == name,
                                Manga.manga_name_cn == name,
                            )
                        )
                        .first()
                    )

            if existing_record:
                pk_value = getattr(existing_record, pk_field)
                clean_header_dict[pk_field] = pk_value
            else:
                clean_header_dict.pop(pk_field, None)
                pk_value = None

        # A section that holds one row per owner (`singleton`) or per owner
        # and kind (`one_per_kind`) cannot take a blind INSERT of a sheet row
        # whose system_id is missing locally: a unique index forbids the second
        # row, and the IntegrityError at db.commit() below rolls back the WHOLE
        # tab. So such a row is retargeted at the row the owner already has and
        # updates it in place, keeping the local system_id (popped from the
        # payload so it is not overwritten).
        #
        # music_status holds one row per anime per song list
        # (ix_note_one_music_status_per_kind), and its revision minted those
        # rows separately on every database, so the sheet's copy of a list's
        # status folds onto the local row for that list.
        if tab_name == "Note":
            _fold_one_row_ost(clean_header_dict)
        # An old sheet's personal values on a Note row, held aside BEFORE the
        # row is matched to a local one: the matches below compare content,
        # and the local row no longer carries them. Filed under the
        # installation owner once the row exists (restore_legacy_personal).
        legacy_note_values = (
            pop_legacy_personal(tab_name, clean_header_dict)
            if tab_name == "Note"
            else {}
        )
        singleton = section_by_key(clean_header_dict.get("section") or "")
        if (
            tab_name == "Note"
            and singleton
            and (singleton.singleton or singleton.one_per_kind)
        ):
            rk_owner = _note_owner_filters(clean_header_dict)
            if rk_owner:
                rk_filters = [*rk_owner, Note.section == singleton.key]
                # A personal-scope singleton would be one row per owner per
                # author, so the fold must not land one account's row on
                # another's.
                if singleton.scope == SCOPE_PERSONAL:
                    rk_filters.append(
                        Note.author_id == clean_header_dict.get("author_id")
                    )
                if singleton.one_per_kind:
                    rk_filters.append(Note.kind == clean_header_dict.get("kind"))
                local_row = db.query(Note).filter(*rk_filters).first()
                if local_row is not None:
                    clean_header_dict.pop(pk_field, None)
                    pk_value = local_row.system_id

        # Resolve the target row BEFORE sanitizing. The defaults below exist to
        # make an INSERT valid, so applying them to an UPDATE would overwrite a
        # good DB value with a default every time the sheet omits that column -
        # the same silent wipe the header filter above prevents for every other
        # column. A missing PK, or a PK with no local row, means INSERT.
        existing = None
        if pk_value:
            existing = (
                db.query(Model).filter(getattr(Model, pk_field) == pk_value).first()
            )

        # seasonal's primary key is (user_id, seasonal); matching on the season
        # string alone would update whichever user's row happened to be first.
        if tab_name == "Seasonal" and pk_value:
            existing = (
                db.query(Model)
                .filter(
                    Model.user_id == clean_header_dict["user_id"],
                    Model.seasonal == pk_value,
                )
                .first()
            )

        # A note whose uuid is unknown here may be this database's own row
        # under a uuid each database minted separately - the OP and ED rows
        # are. Retarget it and keep the LOCAL uuid, as below.
        if tab_name == "Note" and existing is None and pk_value:
            twin = _match_note_twin(
                db, clean_header_dict, note_sheet_ids, claimed_note_twins
            )
            if twin is not None:
                clean_header_dict.pop(pk_field, None)
                claimed_note_twins.add(twin.system_id)
                existing = twin

        # A derived-identity row whose uuid is unknown here is almost never a
        # new row - it is this database's own copy under a locally minted uuid
        # (see DERIVED_IDENTITY_KEYS). Retarget it by natural key and keep the
        # LOCAL uuid: media_credit, media_tag, person_role and
        # system_option_scope all point at it, and the sheet's uuid belongs to
        # whichever database last ran a Backup. Popping the PK from the payload
        # is what stops the setattr loop below from overwriting it.
        if tab_name in DERIVED_IDENTITY_MINTED_PK:
            # The sheet's id is meaningless here, including when it "matches".
            clean_header_dict.pop(pk_field, None)
            existing = _match_by_natural_key(db, tab_name, clean_header_dict)
        elif existing is None and tab_name in NAME_IDENTITY_TABS:
            twin = _match_name_twin(
                db, tab_name, clean_header_dict, name_sheet_ids, claimed_name_twins
            )
            if twin is not None:
                clean_header_dict.pop(pk_field, None)
                claimed_name_twins.add(twin.system_id)
                existing = twin
        elif existing is None and tab_name in DERIVED_IDENTITY_KEYS:
            local_row = _match_by_natural_key(db, tab_name, clean_header_dict)
            if local_row is not None:
                clean_header_dict.pop(pk_field, None)
                existing = local_row

        # Data Sanitization (Prevent Pydantic Schema 500 Validation Errors).
        # INSERT-only: an UPDATE keeps whatever the row already holds.
        if existing is None:
            # Blank airing_status / release_status / airing_type stay NULL: "" is in no
            # vocabulary and defeats every `airing_type in {...}` check.
            #
            # The watching/reading/playing status defaults that used to live
            # here are gone: status is on user_media_list now, and Pull
            # restoring a media tab must not touch anybody's list. The User
            # Media List tab carries them, and an entry with no list row reads
            # back as user_list.DEFAULT_STATUS anyway.
            #
            # These ten tabs are the ones that had a status default to lose,
            # unchanged. Book and Comic were never in this branch and are not
            # added here - whether they need a timestamp stamp is a separate
            # question from confining the pipelines.
            if tab_name in (
                "Anime", "Movies", "Anime Movie", "TV Shows", "Cartoons",
                "Game", "Manga", "H-Comic", "Hentai", "H-Game",
            ):
                if clean_header_dict.get("created_at") is None:
                    clean_header_dict["created_at"] = get_taipei_now()
                if clean_header_dict.get("updated_at") is None:
                    clean_header_dict["updated_at"] = get_taipei_now()
            elif tab_name == "Users":
                # hashed_password does not travel (see tabs.py). A restored
                # account gets a hash nothing can verify against; an admin
                # sets a real password through PUT /api/users/{id} here.
                # INSERT-only by construction: an UPDATE that touched this
                # would lock the admin out of their own machine on every
                # Pull All.
                clean_header_dict["hashed_password"] = UNUSABLE_PASSWORD_HASH
            elif tab_name in ("Collection", "Franchise", "Series"):
                # created_at/updated_at are non-nullable on these models, so a
                # tier tab that never carried them still needs a stamp to
                # insert at all.
                if clean_header_dict.get("created_at") is None:
                    clean_header_dict["created_at"] = get_taipei_now()
                if clean_header_dict.get("updated_at") is None:
                    clean_header_dict["updated_at"] = get_taipei_now()

        # Drop any header the sheet carries that is not a column of this
        # model. Placed before the branch, not inside the insert arm: the
        # insert arm would raise TypeError, but the update arm setattr()s
        # silently onto the instance and the row appears to update while
        # nothing is persisted. Only a guard here catches both.
        #
        # The sheet outlives the schema: a Backup taken before a migration
        # keeps its old headers until the next Backup overwrites them. Step 0
        # added this for the denormalised display_name it writes on purpose;
        # step 1's move of the personal columns (watching_status, my_rating,
        # ep_fin, ...) off the detail models is the second wave. Which
        # of those headers are UNEXPECTED is decided once per tab, above -
        # see unexpected_headers.
        # An old sheet's rating / expectation / unit remark, held aside: they
        # are not columns any more, and are filed under the installation
        # owner once the row exists (restore_legacy_personal below).
        legacy_personal = (
            pop_legacy_personal(tab_name, clean_header_dict) or legacy_note_values
        )
        # An entity tab backed up before e1n2tremark3 still carries `remark`:
        # held aside, and stashed under the row's own id once it exists, to
        # become a Remark row after the tabs are in (convert_stashed_remarks).
        legacy_remark = (
            clean_header_dict.get("remark") if tab_name in ENTITY_REMARK_TABS else None
        )

        clean_header_dict = drop_non_columns(Model, clean_header_dict)

        # A franchise's types: the twelve franchise types only, of one family
        # (hierarchy.check_franchise_types). Blank is allowed here alone - the
        # row restores untyped and shows in the Franchises without a type
        # check - and so is the retired ACG type, split after the entries.
        if tab_name == "Franchise" and "franchise_type" in clean_header_dict:
            try:
                check_franchise_types(
                    clean_header_dict["franchise_type"],
                    required=False,
                    allowed=_PULL_FRANCHISE_TYPES,
                )
            except ValueError as exc:
                unresolved_refs.append(
                    f"Franchise: row {row_index + 2}: {exc} Row skipped"
                )
                rows_skipped += 1
                continue

        # A series shares no name with another series of its franchise
        # (hierarchy.series_name_clash), judged on the row as it will be
        # stored. Flushed first, so the series this tab restored before it
        # count.
        if tab_name == "Series":
            db.flush()
            after = {
                field: clean_header_dict[field]
                if field in clean_header_dict
                else getattr(existing, field, None)
                for field in ("franchise_id", *SERIES_ALL_NAME_FIELDS)
            }
            after["system_id"] = (
                existing.system_id
                if existing is not None
                else clean_header_dict.get("system_id")
            )
            clash = series_name_clash(db, after)
            if clash:
                unresolved_refs.append(
                    f"Series: row {row_index + 2}: {clash} Row skipped"
                )
                rows_skipped += 1
                continue

        # UPSERT LOGIC
        if existing is not None:
            # Update existing record
            for key, value in clean_header_dict.items():
                setattr(existing, key, value)
            rows_updated += 1
            entry = existing
        else:
            # Create new record (PK missing, or provided but absent locally)
            new_record = Model(**clean_header_dict)
            db.add(new_record)
            rows_added += 1
            entry = new_record

        # Apply the credit/tag columns popped out above, now that the row
        # exists. A fresh insert needs a flush first: system_id is a
        # server/Python-side default that is not guaranteed to be populated
        # on the instance until the row actually goes to the database, and
        # media_credit/media_tag rows need a real entry_id to point at.
        if media_type and (pending_credits or pending_tags):
            if entry.system_id is None:
                db.flush()
            for role_key, raw_value in pending_credits:
                # A duplicate entity is a data fault, not a reason to lose the
                # restore: skip this one link, leaving it unset rather than
                # guessing which row was meant, and keep the rest of the row.
                items = credits_from_sheet_value(raw_value)
                names = [name for name, _remark in items]
                try:
                    # Looked up before the write, because resolve_* creates on
                    # a miss and afterwards the two cases are indistinguishable.
                    # Held aside until the write succeeds: an ambiguous name
                    # later in the list skips the whole call, and nothing is
                    # created then.
                    finder = _FINDERS[CREDIT_ROLES[role_key].target]
                    minted = [n for n in names if finder(db, n) is None]
                    replace_credits(
                        db, media_type, entry.system_id, role_key,
                        names,
                        remarks=[remark for _name, remark in items],
                    )
                except AmbiguousNameError as e:
                    credit_conflicts.append(f"{tab_name} [{role_key}]: {e}")
                    logger.warning("Ambiguous %s on '%s' row: %s", role_key, tab_name, e)
                else:
                    for name in minted:
                        created_entities.append(
                            f"{tab_name} [{role_key}]: created {name!r}"
                        )
                        logger.warning(
                            "Pull created a new %s for '%s' [%s]: %r",
                            CREDIT_ROLES[role_key].target,
                            tab_name,
                            role_key,
                            name,
                        )
            for field_key, raw_value in pending_tags:
                try:
                    replace_tags(
                        db, entry.system_id, field_key,
                        names_from_sheet_value(raw_value),
                    )
                except AmbiguousNameError as e:
                    credit_conflicts.append(f"{tab_name} [{field_key}]: {e}")
                    logger.warning("Ambiguous %s on '%s' row: %s", field_key, tab_name, e)

        if legacy_remark:
            if entry.system_id is None:
                db.flush()
            stash_legacy_remark(
                db, tab_name, {"system_id": entry.system_id, "remark": legacy_remark}
            )

        if legacy_personal:
            if entry.system_id is None:
                db.flush()
            try:
                unresolved = restore_legacy_personal(
                    db, tab_name, entry.system_id, legacy_personal
                )
            except NoInstallationOwner:
                # The row is restored; only its personal values are skipped,
                # counted into the tab's no_owner_message line below.
                owner_missing += 1
            else:
                if unresolved is not None:
                    unresolved_refs.append(unresolved)

        if pending_character_tags:
            if entry.system_id is None:
                db.flush()
            for field_key, raw_value in pending_character_tags:
                replace_character_tags(
                    db, entry.system_id, field_key, character_tags_from_sheet(raw_value)
                )

        if pending_alias_types is not None:
            if entry.id is None:
                db.flush()
            replace_alias_types(db, entry.id, pending_alias_types)

        processed += 1

        # Flush periodically so DB generates new UUIDs immediately for Foreign Key references
        if processed % 50 == 0:
            db.flush()

    created_entities.extend(links.created)
    if owner_missing:
        # Named rather than folded into rows_skipped: these rows are fine and
        # will restore once an owner exists (the Users tab's
        # is_installation_owner, or an active member account).
        unresolved_refs.append(f"{tab_name}: {no_owner_message(owner_missing)}")

    try:
        db.commit()
    except Exception as e:
        db.rollback()
        logger.error("Error committing batch for %s: %s", tab_name, e)
        if log_action:
            _log(
                db,
                "Pull",
                f"Pull {tab_name}",
                action_type,
                "Failed",
                error_message=str(e),
            )
        return {"status": "error", "message": str(e)}

    # A restore writes users and content labels straight to their tables, so
    # no router's bump() ran; every RBAC cache - the cover route's viewers
    # included - would otherwise keep the pre-Pull answer.
    cache.bump()

    # Rows restore with the sheet's own integer primary key, which the
    # table's sequence knows nothing about. Runs after the commit above so
    # MAX() reads the rows that landed.
    resync_id_sequence(db, Model)
    db.commit()

    # The same hazard for public_id, which every entity tab restores from the
    # sheet.
    resync_public_id_sequence(db, Model)
    db.commit()

    # A restore writes rows straight to the tables, so no write hook ran.
    # Re-establish the h-comic variant rule - the region's unused columns
    # cleared - after the entries and the list rows holding their counters.
    if tab_name in H_COMIC_INVARIANT_TABS:
        enforce_h_comic_invariants(db)
        db.commit()
    # And every gated type's label on every entry and every franchise of its
    # franchise type, after every tab that can break it: the entries, the
    # franchises, and the label tabs.
    if tab_name in GATED_LABEL_INVARIANT_TABS:
        enforce_gated_label_invariants(db)
        db.commit()
    # A Franchise tab backed up before the AniManga split may still type a
    # franchise ACG; split it against the entries this database holds.
    if tab_name == "Franchise" and split_acg_types:
        split_acg_franchise_types(db)
        db.commit()
    elif tab_name in LABEL_TAG_RECONCILE_TABS:
        reconcile_label_tags(db)
        db.commit()
    # An older entity tab's remarks, as Remark rows of entities whose list is
    # still empty. Pull All runs it again after the Note tab (which restores
    # the lists themselves), so either order ends with each remark once.
    if tab_name in ENTITY_REMARK_TABS:
        convert_stashed_remarks(db)
        db.commit()

    logger.info("Successfully pulled and upserted %s records from '%s'.", processed, tab_name)
    if log_action:
        tab_warnings = unresolved_refs + credit_conflicts + links.empty + rating_notes
        _log(
            db,
            "Pull",
            f"Pull {tab_name}",
            action_type,
            "Partial" if tab_warnings else "Success",
            rows_added=rows_added,
            rows_updated=rows_updated,
            error_message="; ".join(tab_warnings) if tab_warnings else None,
        )

    return {
        "status": "success",
        "processed": processed,
        "rows_added": rows_added,
        "rows_updated": rows_updated,
        "rows_skipped": rows_skipped,
        "owner_missing": owner_missing,
        "credit_conflicts": credit_conflicts,
        "created_entities": created_entities,
        "unresolved_refs": unresolved_refs,
        "empty_links": links.empty,
        "unknown_content_ratings": rating_notes,
    }


def _content_rating_note(tab_name: str, row_index: int, raw: dict) -> str:
    """The details line for a row whose content rating was read as
    unrestricted: the tab, the sheet row, the record's first name."""
    name = next(
        (
            str(raw[column]).strip()
            for column in ("name_cn", "name_en", "name_jp", "name_alt")
            if raw.get(column) not in (None, "") and str(raw[column]).strip()
        ),
        None,
    )
    named = f" ({name})" if name else ""
    return (
        f"{tab_name}: row {row_index + 2}{named} - content rating "
        f"{str(raw.get('content_rating')).strip()!r} is not normal, borderline "
        "or unrestricted; restored as unrestricted"
    )


def execute_pull_all(
    db: Session,
    action_type: str = "Manual",
    may_restore_authz: bool = False,
    on_progress: Optional[Progress] = None,
) -> dict:
    """
    Pulls ALL tabs from Google Sheets into the database, in TABS_IN_ORDER -
    STRICT, to satisfy the foreign keys. See _run_pull for what it reports.

    `on_progress(tab, n, total)` is called before each tab, the way Backup
    reports its own. `may_restore_authz` is passed straight through to every
    tab; see execute_pull_specific.
    """
    logger.info("Starting Full Pull Pipeline (All Tabs)...")
    return _run_pull(
        db,
        "Pull All",
        list(TABS_IN_ORDER),
        lambda tab, kept: None,
        action_type,
        may_restore_authz,
        on_progress,
    )


def execute_pull_area(
    db: Session,
    area_key: str,
    action_type: str = "Manual",
    may_restore_authz: bool = False,
    on_progress: Optional[Progress] = None,
) -> dict:
    """
    Pulls one area (pipelines/areas.py): its parent tabs whole, then its own
    tabs, then its child tabs filtered to the rows that cite the area's rows,
    in restore order. Raises UnknownArea for a key that names no area.
    """
    area: Area = get_area(area_key)
    logger.info("Starting Pull of the %s area...", area.label)
    return _run_pull(
        db,
        f"Pull {area.label}",
        area_tabs(area),
        lambda tab, kept: row_selector(area, tab, kept),
        action_type,
        may_restore_authz,
        on_progress,
    )


def _warning_lines(
    marker_warning: Optional[str],
    unresolved_refs: list[str],
    credit_conflicts: list[str],
    skipped_tabs: list[str],
    empty_links: tuple = (),
    unknown_ratings: tuple = (),
) -> list[str]:
    """One line per kind of warning, counted."""
    lines = []
    if marker_warning:
        lines.append(marker_warning)
    if unresolved_refs:
        lines.append(
            f"{len(unresolved_refs)} unresolved reference(s); those rows did "
            "not restore"
        )
    if empty_links:
        lines.append(
            f"{len(empty_links)} franchise, series or collection link(s) left "
            "empty; those rows restored without them"
        )
    if credit_conflicts:
        lines.append(
            f"{len(credit_conflicts)} ambiguous link(s) skipped; merge the "
            "duplicate entities, then pull again"
        )
    if unknown_ratings:
        lines.append(
            f"{len(unknown_ratings)} content rating(s) not on their list "
            "restored as unrestricted"
        )
    if skipped_tabs:
        lines.append(
            f"{len(skipped_tabs)} tab(s) skipped: restoring them needs admin.authz"
        )
    return lines


def _run_pull(
    db: Session,
    label: str,
    tabs: list[str],
    selector_for: Callable[[str, dict], Optional[Callable[[list, list], list]]],
    action_type: str,
    may_restore_authz: bool,
    on_progress: Optional[Progress],
) -> dict:
    """
    Pull `tabs` in order, each narrowed by `selector_for(tab, kept)` (None
    pulls it whole), and log the run as `label`.

    Before anything is read, the sheet's Backup Info marker is checked
    (marker.check_marker): a Backup that started and did not complete is
    refused with IncompleteBackup, and a sheet with no marker is pulled with
    a warning.

    Answers status "success", or "warning" - "completed with warnings" -
    when the marker could not vouch for the sheet, a row did not restore
    (unresolved_refs), a franchise, series or collection link was left empty
    (empty_links), a content rating was not on its list and restored as
    unrestricted (unknown_content_ratings), a link was ambiguous
    (credit_conflicts) or a tab was skipped for want of admin.authz
    (skipped_tabs). The log row says Success
    or Partial accordingly. A tab that could not be read, or any other error,
    fails the run: the row says Failed and the error is raised.

    A name a credit cell creates because it matched nothing, and a franchise
    or series a group cell creates the same way (created_entities), is
    reported but is not a warning: creating what the sheet names is the
    restore working.
    """
    started_at = get_taipei_now()
    # The id of the row each tab logs, linked to the run's own row once it
    # is written (log_run), so the Data Control log opens them as its
    # operations.
    child_ids: list = []

    try:
        marker_warning = check_marker(read_backup_info())
    except (IncompleteBackup, SheetsUnavailableError) as e:
        logger.error("%s refused: %s", label, e)
        log_run(
            db, child_ids, "Pull", label, action_type, "Failed",
            error_message=str(e), started_at=started_at,
        )
        raise

    results: dict[str, int] = {}
    unread_tabs: dict[str, str] = {}
    total_added = 0
    total_updated = 0
    credit_conflicts: list[str] = []
    created_entities: list[str] = []
    unresolved_refs: list[str] = []
    empty_links: list[str] = []
    unknown_ratings: list[str] = []
    skipped_tabs: list[str] = []
    # The rows each tab kept, for the area filters of the tabs after it.
    kept: dict[str, list[dict]] = {}

    try:
        for index, tab in enumerate(tabs, start=1):
            if on_progress:
                on_progress(tab, index, len(tabs))
            kept[tab] = []
            res = execute_pull_specific(
                db,
                tab,
                action_type="Manual",
                log_action=True,
                may_restore_authz=may_restore_authz,
                split_acg_types=False,
                log_ids=child_ids,
                select_rows=selector_for(tab, kept),
                kept=kept[tab],
            )

            if res.get("status") == "error":
                # A Sheets outage on one tab says nothing about the next one,
                # so carry on and report the gap at the end rather than losing
                # a twenty-tab restore to a blip. Any other error is about the
                # data or the DB and stops the run where it stands.
                if res.get("reason") == "sheet_unavailable":
                    logger.error("Tab '%s' could not be read: %s", tab, res.get('message'))
                    unread_tabs[tab] = res.get("message")
                    continue

                raise Exception(f"Pull failed on tab {tab}: {res.get('message')}")

            total_added += res.get("rows_added", 0)
            total_updated += res.get("rows_updated", 0)
            results[tab] = res.get("processed", 0)
            credit_conflicts.extend(res.get("credit_conflicts", []))
            created_entities.extend(res.get("created_entities", []))
            unresolved_refs.extend(res.get("unresolved_refs", []))
            empty_links.extend(res.get("empty_links", []))
            unknown_ratings.extend(res.get("unknown_content_ratings", []))
            skipped_tabs.extend(res.get("skipped_tabs", []))

        # A sheet backed up before the AniManga split may still type a
        # franchise ACG. Split it now that every entry tab has restored -
        # the split decides by the entries, which the Franchise tab precedes.
        # A tab that could not be read is re-pulled later, and its Franchise
        # tab brings the ACG back to be split again.
        split_acg_franchise_types(db)
        db.commit()
        # Any older entity remark the entity tabs stashed and their own pass
        # could not file yet.
        convert_stashed_remarks(db)
        db.commit()

    except Exception as e:
        logger.error("%s crashed: %s", label, e)
        # A flush that failed inside a tab's loop leaves the session needing a
        # rollback, and an audit row added to it would be lost with it. The
        # tab's own rows are discarded either way: its commit never ran.
        db.rollback()
        log_run(
            db, child_ids, "Pull", label, action_type, "Failed",
            error_message=str(e), started_at=started_at,
        )
        raise e

    if unread_tabs:
        summary = f"{label} incomplete. Tabs not pulled: {', '.join(unread_tabs)}"
        logger.error(summary)
        log_run(
            db,
            child_ids,
            "Pull",
            label,
            action_type,
            "Failed",
            started_at=started_at,
            rows_added=total_added,
            rows_updated=total_updated,
            error_message=summary,
            details_json=json.dumps({"pulled": results, "unread": unread_tabs}),
        )
        raise SheetsUnavailableError(summary)

    warnings = _warning_lines(
        marker_warning,
        unresolved_refs,
        credit_conflicts,
        skipped_tabs,
        empty_links,
        unknown_ratings,
    )
    details = {
        "pulled": results,
        "warnings": warnings,
        "unresolved_refs": unresolved_refs,
        "empty_links": empty_links,
        "unknown_content_ratings": unknown_ratings,
        "credit_conflicts": credit_conflicts,
        "skipped_tabs": skipped_tabs,
        "created_entities": created_entities,
    }
    error_message = None
    if warnings:
        message = "Pull completed with warnings: " + "; ".join(warnings) + "."
        # The audit row is where the individual rows reach a human.
        error_message = "; ".join(
            [
                message,
                *unresolved_refs,
                *empty_links,
                *unknown_ratings,
                *credit_conflicts,
                *skipped_tabs,
            ]
        )
        logger.warning(error_message)
    else:
        message = "Pull complete."
        logger.info("%s completed successfully.", label)
    if created_entities:
        logger.warning(
            f"{label} created {len(created_entities)} new entit(ies) from "
            "names that matched nothing: " + "; ".join(created_entities)
        )
    log_run(
        db,
        child_ids,
        "Pull",
        label,
        action_type,
        "Partial" if warnings else "Success",
        started_at=started_at,
        rows_added=total_added,
        rows_updated=total_updated,
        error_message=error_message,
        details_json=json.dumps(details),
    )
    return {
        "status": "warning" if warnings else "success",
        "message": message,
        "tabs": list(results),
        "details": results,
        "warnings": warnings,
        "credit_conflicts": credit_conflicts,
        "created_entities": created_entities,
        "unresolved_refs": unresolved_refs,
        "empty_links": empty_links,
        "unknown_content_ratings": unknown_ratings,
        "skipped_tabs": skipped_tabs,
    }


# ---------------------------------------------------------------------------
# Running a Pull from the admin page
# ---------------------------------------------------------------------------

# One Pull at a time: a second restore of the same sheet only repeats the
# first, in a session contending for the same rows. Nor while a Backup runs: it rewrites the sheet
# tab by tab, and a Pull reading it then restores from a sheet half old and
# half new. Nor while a Fill, Replace or Calculate runs: it would write over
# rows the Pull is restoring. The Calculate a Pull starts is part of the Pull
# and holds no lock of its own. See worker.py, and claim_backup for the other
# direction.


class PullAlreadyRunning(AlreadyRunning):
    """Another Pull, a Backup, or a Fill, Replace or Calculate is running; this
    one was refused before reading."""


def claim_pull() -> Claim:
    return claim(
        PULL_LOCK_KEY,
        PullAlreadyRunning,
        "A pull is already running. Its result will appear in the Data Control log.",
        excludes=[
            (BACKUP_LOCK_KEY, "A backup is running. Pull once it has finished."),
            (PIPELINE_LOCK_KEY,
             "A fill, replace or calculation is running. Pull once it has finished."),
        ],
    )


def start_pull(
    session_factory: Callable[[], Session],
    emit: Emit,
    area: Optional[str] = None,
    action_type: str = "Manual",
    may_restore_authz: bool = False,
) -> threading.Thread:
    """
    Claim the Pull, then run Pull All (`area` None) or one area on a thread of
    its own, reporting through `emit`: a `processing` event per tab, then the
    pipeline's own result dict unchanged - `status` `success` or `warning` -
    or `{"status": "error", "message"}` if it raised.

    A Pull that returned - neither crashed nor left a tab unread, whatever
    it warned about - is followed by Calculate All (trigger Auto) on the same
    thread, still under the Pull's lock: part of this run, so never refused by
    it. One more `processing` event, "Calculate All", says it started; the
    result comes after it. A failed Calculate turns the result into a warning
    that names it.

    An unknown area raises UnknownArea, and a refusal PullAlreadyRunning,
    HERE, before anything starts. Like start_backup, the thread opens its own
    session and never waits on its listener: a dropped connection must not
    stop a restore halfway.
    """
    if area is not None:
        get_area(area)
    held = claim_pull()
    tabs_total = 0

    def progress(tab: str, done: int, total: int) -> None:
        nonlocal tabs_total
        tabs_total = total
        emit({"status": "processing", "current_entry": tab,
              "processed": done, "total": total})

    def run() -> None:
        db = session_factory()
        try:
            if area is None:
                result = execute_pull_all(
                    db, action_type, may_restore_authz=may_restore_authz,
                    on_progress=progress,
                )
            else:
                result = execute_pull_area(
                    db, area, action_type, may_restore_authz=may_restore_authz,
                    on_progress=progress,
                )
        except Exception as e:
            # The run has logged and recorded its own failure - a crash, or a
            # tab left unread - and derived values wait for the next
            # Calculate All.
            logger.exception("Pull failed")
            db.rollback()
            emit({"status": "error", "message": str(e)})
            db.close()
            return
        try:
            emit({"status": "processing", "current_entry": "Calculate All",
                  "processed": tabs_total, "total": tabs_total})
            try:
                auto_calculate.run_auto_calculate(db)
            except Exception as e:  # logged by Calculate All itself
                logger.exception("Calculate All after a Pull failed")
                db.rollback()
                result = {
                    **result,
                    "status": "warning",
                    "message": f"{result['message']} Calculate All failed: {e}",
                }
            emit(result)
        finally:
            db.close()

    return start_worker("pull", held, run)
