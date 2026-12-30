"""
Merging two media entries of one type, or two collections, franchises or
series: the fix for a duplicate in the catalogue, as the person, character,
studio and publisher merges are for the entities.

The survivor (`keep`) is the record the editor chose to keep; the loser
(`drop`) is deleted at the end. Before that, everything that hangs off the
loser moves onto the survivor, so the delete's ON DELETE CASCADE finds
nothing left that should have lived:

- A row that would collide with one the survivor already holds - the same
  credit, tag, source, label, cast row, relation, related record - is the
  survivor's alone: the loser's copy is dropped. A cast row is the one
  exception, absorbed the way a character merge absorbs one (absorb_casting):
  blanks filled, seiyuu added.
- Per-account rows - list rows, plan-next rows, ratings, highlight orders,
  follows - follow the same rule per account: an account that has a row only
  on the loser keeps it, moved; an account with a row on both keeps the
  survivor's row whole.
- A relation that would point the survivor at itself is dropped.
- Ordered rows go after the survivor's own.

Then the survivor's blank columns are filled from the loser's
(merge_fill.fill_blank_columns, names included, a filled column never
overwritten), the loser is recorded in Data History and deleted.

Names are not unique on media entries and groups, so a filled name equal to a
third record's is no clash.
"""

from typing import Iterable, Optional
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app import models
from app.services.domain.entity_remarks import move_notes
from app.services.domain.hierarchy import (
    SERIES_ALL_NAME_FIELDS,
    check_franchise_types,
    franchise_families,
    franchise_type_tokens,
)
from app.services.domain.image_release import release_media_entry_images
from app.services.domain.media_relation import find_duplicate, normalize_relation
from app.services.domain.merge_fill import (
    absorb_casting,
    fill_blank_columns,
    is_blank,
    merge_fill,
    rename_cover_file,
)
from app.services.domain.peer_relation import FRANCHISE_RELATIONS, SERIES_RELATIONS
from app.services.domain.user_rating import merge_user_ratings
from app.services.rbac.enforcement import (
    collection_visible,
    franchise_visible,
    series_visible,
)
from app.utils.data_control_utils import log_deleted_record
from app.utils.entity_ref import find_entity
from app.utils.name_normalize import is_alt_field, names_of, split_names


class MergeRefused(ValueError):
    """A merge the rules do not allow; the message says why."""


# --------------------------------------------------------------------------
# Moving rows
# --------------------------------------------------------------------------


def _move_rows(
    db: Session,
    model,
    column: str,
    keep_id,
    drop_id,
    key: Iterable[str] = (),
    order: Optional[str] = None,
    order_group: Iterable[str] = (),
) -> int:
    """
    Repoint `model`'s rows from `drop_id` to `keep_id` on `column`.

    `key` names the columns that, together with `column`, identify a row: a
    loser's row whose key the survivor already holds is deleted - the
    survivor's row is kept whole. With no key, every row moves.

    `order` names the position column; moved rows go after the survivor's
    rows of the same `order_group`, in their own order. Returns the number
    of rows moved. Does not commit.
    """
    key = tuple(key)
    order_group = tuple(order_group)
    col = getattr(model, column)
    kept_rows = db.query(model).filter(col == keep_id).all()
    held = {tuple(getattr(r, c) for c in key) for r in kept_rows} if key else set()

    next_position: dict[tuple, float] = {}
    if order:
        for row in kept_rows:
            group = tuple(getattr(row, c) for c in order_group)
            value = getattr(row, order)
            if value is not None:
                next_position[group] = max(next_position.get(group, value), value)
        next_position = {g: v + 1 for g, v in next_position.items()}

    query = db.query(model).filter(col == drop_id)
    if order:
        query = query.order_by(getattr(model, order))
    moved = 0
    for row in query.all():
        if key:
            row_key = tuple(getattr(row, c) for c in key)
            if row_key in held:
                db.delete(row)
                continue
            held.add(row_key)
        setattr(row, column, keep_id)
        if order:
            group = tuple(getattr(row, c) for c in order_group)
            position = next_position.get(group, 0)
            setattr(row, order, position)
            next_position[group] = position + 1
        moved += 1
    db.flush()
    return moved


def _move_per_account(db: Session, model, column: str, keep_id, drop_id, key=("user_id",)) -> None:
    """Per-account rows: the survivor's row kept whole where the account has both."""
    _move_rows(db, model, column, keep_id, drop_id, key=key)


def _move_whole_or_drop(db: Session, model, column: str, keep_id, drop_id) -> None:
    """
    Rows that only make sense as one set per record (a Needs Work mark, a
    game's choice graph, a book's units): the loser's set moves when the
    survivor has none, and is dropped when it has one.
    """
    col = getattr(model, column)
    if db.query(col).filter(col == keep_id).first() is not None:
        return
    db.query(model).filter(col == drop_id).update(
        {column: keep_id}, synchronize_session=False
    )
    db.flush()


def _repoint_column(db: Session, model, column: str, keep_id, drop_id) -> None:
    """A plain reference to the loser now names the survivor."""
    col = getattr(model, column)
    db.query(model).filter(col == drop_id).update(
        {column: keep_id}, synchronize_session=False
    )


# --------------------------------------------------------------------------
# Media entries
# --------------------------------------------------------------------------


def _move_castings(db: Session, keep_id, drop_id) -> None:
    """
    The loser's cast rows onto the survivor. A character cast in both with
    the same identity is one row: the survivor's, its blanks filled and the
    loser's seiyuu added (absorb_casting). The voices follow a moved row's
    entry_id by fk_casting_voice's ON UPDATE CASCADE.
    """
    keep_rows = db.query(models.CharacterCasting).filter_by(entry_id=keep_id).all()
    held = {(c.character_id, c.identity_id): c for c in keep_rows}
    position = max((c.position for c in keep_rows), default=-1) + 1
    for casting in (
        db.query(models.CharacterCasting)
        .filter_by(entry_id=drop_id)
        .order_by(models.CharacterCasting.position)
        .all()
    ):
        kept = held.get((casting.character_id, casting.identity_id))
        if kept is not None:
            absorb_casting(kept, casting)
            db.delete(casting)
            continue
        casting.entry_id = keep_id
        casting.position = position
        position += 1
    db.flush()
    # The voices' entry_id was changed by the database, not the session.
    for voice in db.query(models.CharacterCastingVoice).filter_by(entry_id=keep_id):
        db.expire(voice)


def _move_relations(db: Session, keep_id, drop_id) -> None:
    """
    Every relation the loser is on, from either side, now names the
    survivor, stored in its normal form. One the survivor already holds is
    the survivor's alone; one that would relate the survivor to itself is
    dropped.
    """
    rows = (
        db.query(models.MediaRelation)
        .filter(
            (models.MediaRelation.from_id == drop_id)
            | (models.MediaRelation.to_id == drop_id)
        )
        .all()
    )
    for row in rows:
        from_id = keep_id if row.from_id == drop_id else row.from_id
        to_id = keep_id if row.to_id == drop_id else row.to_id
        if from_id == to_id:
            db.delete(row)
            db.flush()
            continue
        from_type, from_id, kind, to_type, to_id = normalize_relation(
            row.from_type, from_id, row.relation_type, row.to_type, to_id
        )
        if find_duplicate(db, from_type, from_id, kind, to_type, to_id, exclude_id=row.system_id):
            db.delete(row)
            db.flush()
            continue
        row.from_type, row.from_id, row.relation_type = from_type, from_id, kind
        row.to_type, row.to_id = to_type, to_id
        db.flush()


def _move_attachments(db: Session, owner_type: str, keep_id, drop_id) -> None:
    """
    The loser's library images, except its cover (merge_fill decides that
    one with the cover column): each moves unless the survivor already has
    one in that slot (role and position). What stays is removed with the
    loser's other rows; the image itself is kept.
    """
    held = {
        (a.role, a.position)
        for a in db.query(models.ImageAttachment).filter_by(
            owner_type=owner_type, owner_id=keep_id
        )
    }
    for attachment in db.query(models.ImageAttachment).filter_by(
        owner_type=owner_type, owner_id=drop_id
    ):
        if attachment.role == "cover":
            continue
        if (attachment.role, attachment.position) in held:
            continue
        attachment.owner_id = keep_id
        held.add((attachment.role, attachment.position))
    db.flush()


def _repoint_entry_references(db: Session, keep_id, drop_id) -> None:
    """
    Plain ids naming the loser elsewhere: a franchise's or series' cover and
    reviewed-alone entry, a franchise's per-type cover choice, a DLC's base
    game.
    """
    for model in (models.Franchise, models.Series):
        _repoint_column(db, model, "cover_entry_id", keep_id, drop_id)
        _repoint_column(db, model, "alone_reviewed_media_id", keep_id, drop_id)
    for franchise in db.query(models.Franchise).filter(
        models.Franchise.type_covers.isnot(None)
    ):
        covers = franchise.type_covers
        if isinstance(covers, dict) and str(drop_id) in {str(v) for v in covers.values()}:
            franchise.type_covers = {
                k: (str(keep_id) if str(v) == str(drop_id) else v)
                for k, v in covers.items()
            }
    for model in (models.Game, models.HGame):
        # A survivor that was the loser's DLC would become its own: cleared.
        db.query(model).filter(
            model.system_id == keep_id, model.base_game_id == drop_id
        ).update({"base_game_id": None}, synchronize_session=False)
        _repoint_column(db, model, "base_game_id", keep_id, drop_id)
    db.flush()



def _fill_parent_links(keep, drop, has_series: bool) -> None:
    """
    The survivor's blank franchise and series filled from the loser's. A
    series is taken only when it sits in the survivor's franchise: an entry's
    series is always within its franchise.
    """
    if keep.franchise_id is None and drop.franchise_id is not None:
        keep.franchise_id = drop.franchise_id
    if not has_series:
        return
    if keep.series_id is None and drop.series_id is not None:
        if drop.franchise_id == keep.franchise_id:
            keep.series_id = drop.series_id


def merge_media_entries(db: Session, spec_model, owner_type: str, label: str, keep, drop) -> None:
    """
    Merge media entry `drop` into `keep`, both rows of `spec_model`. The
    caller has checked the type, the visibility and that the two differ.
    Commits.
    """
    keep_id, drop_id = keep.system_id, drop.system_id
    drop_cover = drop.cover_image_file

    _move_rows(
        db, models.MediaCredit, "media_id", keep_id, drop_id,
        key=("role", "person_id", "studio_id", "publisher_id"),
        order="position", order_group=("role",),
    )
    _move_rows(
        db, models.MediaTag, "media_id", keep_id, drop_id,
        key=("field", "option_id"), order="position", order_group=("field",),
    )
    _move_rows(
        db, models.MediaSource, "media_id", keep_id, drop_id,
        key=("kind", "bucket", "option_id", "name"),
        order="position", order_group=("kind", "bucket"),
    )
    _move_rows(
        db, models.MediaContentLabel, "media_id", keep_id, drop_id,
        key=("label_id",), order="position",
    )
    _move_source_values(db, keep_id, drop_id)
    _move_castings(db, keep_id, drop_id)
    _move_relations(db, keep_id, drop_id)
    _move_attachments(db, owner_type, keep_id, drop_id)
    _move_rows(db, models.Quote, "media_id", keep_id, drop_id, order="sort_index")
    _move_rows(db, models.Meme, "media_id", keep_id, drop_id, order="sort_index")
    _move_whole_or_drop(db, models.NeedsWork, "media_id", keep_id, drop_id)
    _move_rows(
        db, models.GameCopy, "game_id", keep_id, drop_id,
        order="position", order_group=("user_id",),
    )
    _move_game_choices(db, keep_id, drop_id)
    _move_whole_or_drop(db, models.BookUnit, "book_id", keep_id, drop_id)
    # Order steps: every step naming the loser names the survivor; an order
    # may name one media entry at several steps, so none is dropped.
    _repoint_column(db, models.OrderItem, "media_id", keep_id, drop_id)
    _move_rows(db, models.OrderFollowSkip, "media_id", keep_id, drop_id, key=("follow_id",))
    _move_per_account(
        db, models.PlanNext, "media_id", keep_id, drop_id, key=("user_id", "kind")
    )
    _move_per_account(db, models.UserMediaList, "media_id", keep_id, drop_id)
    _move_per_account(db, models.UserHighlightGroupOrder, "media_id", keep_id, drop_id)
    # Before the notes, whose `section` names one by an id that does not change.
    _move_rows(
        db, models.GameNoteSection, "game_id", keep_id, drop_id, order="sort_index"
    )
    move_notes(db, "media_id", keep_id, drop_id)
    _repoint_entry_references(db, keep_id, drop_id)
    # Those updates ran in SQL, which the session has not seen yet.
    db.expire(keep)

    # The survivor's blanks, names included, filled from the loser; the cover
    # with its focus (merge_fill). Done before the delete: no column of a
    # media entry is unique, and the loser's media row is still readable.
    _fill_parent_links(keep, drop, hasattr(spec_model, "series_id"))
    rename = merge_fill(db, owner_type, keep, drop)
    # The loser may have been the survivor's DLC.
    if getattr(keep, "base_game_id", None) == keep_id:
        keep.base_game_id = None

    # Whatever image of the loser's did not move is released as a deleted
    # media entry's is (image_release): its attachments, its book units'
    # covers, and its downloaded cover file - each kept while anything else
    # uses it. The survivor's cover column is flushed first, so a picture it
    # took counts as in use; a download it took is renamed, not deleted.
    db.flush()
    released = release_media_entry_images(db, owner_type, drop_id, drop_cover)
    if rename is not None:
        released.covers = [key for key in released.covers if key != rename[0]]
    log_deleted_record(db, drop, label)
    db.flush()
    # The moved rows are no longer the loser's; reload its collections
    # before the delete so no ORM cascade takes them along.
    db.expire(drop)
    db.delete(drop)
    db.commit()
    rename_cover_file(rename)
    released.delete()


def _move_source_values(db: Session, keep_id, drop_id) -> None:
    """The values each source returned for either entry: the union."""
    held = {
        (v.source, v.kind, (v.value or "").strip().lower())
        for v in db.query(models.SourceValue).filter_by(media_id=keep_id)
    }
    for value in db.query(models.SourceValue).filter_by(media_id=drop_id).all():
        key = (value.source, value.kind, (value.value or "").strip().lower())
        if key in held:
            db.delete(value)
            continue
        held.add(key)
        value.media_id = keep_id
    db.flush()


def _move_game_choices(db: Session, keep_id, drop_id) -> None:
    """
    A game's choice graph is one whole: the loser's - groups, items,
    connections and every account's marks - moves to a survivor that has none, and is dropped when
    the survivor has its own.
    """
    has_graph = (
        db.query(models.GameChoiceNode.system_id).filter_by(game_id=keep_id).first()
        is not None
    )
    if has_graph:
        return
    for model in (
        models.GameChoiceGroup,
        models.GameChoiceNode,
        models.GameChoiceEdge,
        models.GameChoiceMark,
    ):
        db.query(model).filter_by(game_id=drop_id).update(
            {"game_id": keep_id}, synchronize_session=False
        )
    db.flush()


# --------------------------------------------------------------------------
# Collections, franchises and series
# --------------------------------------------------------------------------

GROUP_MODELS = {
    "collection": models.Collection,
    "franchise": models.Franchise,
    "series": models.Series,
}

GROUP_LABELS = {"collection": "Collection", "franchise": "Franchise", "series": "Series"}

_GROUP_LABEL_MODELS = {
    "collection": models.CollectionContentLabel,
    "franchise": models.FranchiseContentLabel,
    "series": models.SeriesContentLabel,
}


def _series_names(series) -> set[str]:
    """Every name a series answers to, each Alt piece, lowercased."""
    return {name.lower() for name in names_of(series, SERIES_ALL_NAME_FIELDS)}


def series_name_clashes(db: Session, keep_id, drop_id) -> list[str]:
    """
    One sentence per pair of a loser franchise's series and a survivor
    franchise's series that share a name (hierarchy.series_name_clash's
    rule: any name, each Alt piece, ignoring case).
    """
    kept = [
        (s, _series_names(s))
        for s in db.query(models.Series).filter_by(franchise_id=keep_id).all()
    ]
    clashes = []
    for moving in db.query(models.Series).filter_by(franchise_id=drop_id).all():
        names = _series_names(moving)
        for other, other_names in kept:
            if names & other_names:
                clashes.append(
                    f"Series '{moving.display_name}' (loser) and "
                    f"'{other.display_name}' (survivor) share a name; "
                    "merge those series first."
                )
    return clashes


def _fill_series_names(db: Session, keep, drop) -> None:
    """
    A series merge's name fill: each name the survivor leaves blank is filled
    from the loser's unless another series of the franchise already holds it
    (an Alt list keeps the pieces nobody else holds). The rest of the fill is
    fill_blank_columns'.
    """
    taken = set()
    for other in db.query(models.Series).filter(
        models.Series.franchise_id == keep.franchise_id,
        models.Series.system_id.notin_([keep.system_id, drop.system_id]),
    ):
        taken |= _series_names(other)
    if keep.franchise_id is None:
        taken = set()
    for field in SERIES_ALL_NAME_FIELDS:
        value = getattr(drop, field)
        if not is_blank(getattr(keep, field)) or is_blank(value):
            continue
        if is_alt_field(field):
            pieces = [p for p in split_names(value) if p.lower() not in taken]
            setattr(keep, field, ", ".join(pieces) or None)
        elif value.strip().lower() not in taken:
            setattr(keep, field, value)


def check_group_merge(db: Session, tier: str, keep, drop) -> None:
    """
    MergeRefused when the two groups may not merge: a franchise only into
    one of the same family (R1), with franchise types only, and no series of
    the loser sharing a name with one of the survivor's; a series only within
    one franchise.
    """
    if tier == "franchise":
        if franchise_families(keep.franchise_type) != franchise_families(drop.franchise_type):
            raise MergeRefused(
                "A franchise merges only into a franchise of the same family."
            )
        try:
            check_franchise_types(combined_franchise_type(keep, drop), required=False)
        except ValueError as exc:
            raise MergeRefused(str(exc)) from exc
        clashes = series_name_clashes(db, keep.system_id, drop.system_id)
        if clashes:
            raise MergeRefused(" ".join(clashes))
    if tier == "series" and keep.franchise_id != drop.franchise_id:
        raise MergeRefused("A series merges only into a series of the same franchise.")


def combined_franchise_type(keep, drop) -> Optional[str]:
    """
    Both franchises' types as one list: the survivor's in its order, then
    each of the loser's it lacks. None when neither has a type.
    """
    tokens = franchise_type_tokens(keep.franchise_type)
    tokens += [t for t in franchise_type_tokens(drop.franchise_type) if t not in tokens]
    return ", ".join(tokens) or None


def _move_order_lists(db: Session, column: str, keep_id, drop_id) -> None:
    """
    The loser's orders, after the survivor's. The survivor's default and
    most-recommended order stay so; a moved order loses either flag when the
    survivor already has an order holding it.
    """
    kept = db.query(models.OrderList).filter(getattr(models.OrderList, column) == keep_id).all()
    has_default = any(o.is_default for o in kept)
    has_recommended = any(o.is_most_recommended for o in kept)
    for order in db.query(models.OrderList).filter(getattr(models.OrderList, column) == drop_id):
        if has_default and order.is_default:
            order.is_default = False
        if has_recommended and order.is_most_recommended:
            order.is_most_recommended = False
    _move_rows(db, models.OrderList, column, keep_id, drop_id, order="sort_index")


def merge_groups(db: Session, tier: str, keep, drop) -> None:
    """
    Merge group `drop` into `keep`, both of `tier`. The caller has checked
    visibility, that the two differ and check_group_merge. Commits.
    """
    keep_id, drop_id = keep.system_id, drop.system_id
    column = f"{tier}_id"

    # Its children.
    if tier == "collection":
        _repoint_column(db, models.Franchise, "collection_id", keep_id, drop_id)
    elif tier == "franchise":
        _repoint_column(db, models.Series, "franchise_id", keep_id, drop_id)
        _repoint_column(db, models.Media, "franchise_id", keep_id, drop_id)
        _repoint_column(db, models.Collection, "cover_franchise_id", keep_id, drop_id)
    else:
        _repoint_column(db, models.Media, "series_id", keep_id, drop_id)
    db.flush()

    _move_rows(
        db, _GROUP_LABEL_MODELS[tier], column, keep_id, drop_id,
        key=("label_id",), order="position",
    )
    if tier == "franchise":
        FRANCHISE_RELATIONS.merge_relations(db, "franchise", keep_id, drop_id)
    elif tier == "series":
        SERIES_RELATIONS.merge_relations(db, "series", keep_id, drop_id)

    _move_rows(db, models.Meme, column, keep_id, drop_id, order="sort_index")
    _move_whole_or_drop(db, models.NeedsWork, column, keep_id, drop_id)
    _move_order_lists(db, column, keep_id, drop_id)
    _move_per_account(db, models.OrderFollow, column, keep_id, drop_id)
    if tier != "collection":
        _move_per_account(
            db, models.PlanNext, column, keep_id, drop_id,
            key=("user_id", "kind", "media_type"),
        )
    merge_user_ratings(db, tier, keep_id, drop_id)
    move_notes(db, column, keep_id, drop_id)

    # The survivor's blanks, names included, filled from the loser. A
    # franchise's collection is a blank like any other; its types are the
    # one field combined rather than filled.
    if tier == "franchise":
        keep.franchise_type = combined_franchise_type(keep, drop)
    if tier == "series":
        _fill_series_names(db, keep, drop)
    fill_blank_columns(keep, drop, skip=SERIES_ALL_NAME_FIELDS if tier == "series" else ())
    log_deleted_record(db, drop, GROUP_LABELS[tier])
    db.flush()
    db.expire(drop)
    db.delete(drop)
    db.commit()


_GROUP_VISIBLE = {
    "collection": collection_visible,
    "franchise": franchise_visible,
    "series": series_visible,
}


def merge_group_request(db: Session, viewer, tier: str, keep_ref, source_id: UUID) -> dict:
    """
    POST /api/<tier>/{keep}/merge: the checks, then merge_groups.

    400 into itself; 404 either group missing or hidden from the editor (the
    same answer, so a hidden one is indistinguishable from none); 422 a merge
    check_group_merge refuses, nothing changed.
    """
    label = GROUP_LABELS[tier]
    not_found = f"{label} not found."
    model = GROUP_MODELS[tier]
    keep = find_entity(db, model, str(keep_ref))
    if keep is not None and keep.system_id == source_id:
        raise HTTPException(status_code=400, detail=f"Cannot merge a {tier} into itself.")
    drop = db.get(model, source_id)
    visible = _GROUP_VISIBLE[tier]
    for record in (keep, drop):
        if record is None or not visible(db, viewer, record.system_id):
            raise HTTPException(status_code=404, detail=not_found)
    try:
        check_group_merge(db, tier, keep, drop)
    except MergeRefused as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    keep_id = keep.system_id
    merge_groups(db, tier, keep, drop)
    return {"status": "success", "system_id": str(keep_id)}
