"""
routers/note.py
Handles all operations for Notes - the structured commentary attached to a
media entry, to a collection, franchise or series, or to a studio, publisher,
person, character or identity.

A note names its owner with one of nine foreign keys - `media_id` for any of
the twelve media types, plus one column each for collection, franchise, series,
studio, publisher, person, character and identity - because no single FK spans
the twenty owner tables. The API still speaks the (owner_type, owner_id) pair:
`_owner_filters` and `_owner_columns` translate it in one place, and an owner
type is checked against NOTE_OWNER_TABLES rather than the entry-only
MEDIA_TABLES.

Every write is validated against app/utils/note_sections.NOTE_SECTIONS, which
is the authority on what a section is. That is the point of the table: the
shape used to live in seven frontend config files, where nothing could enforce
it.

Some catalogue rows carry PERSONAL values - collected, beaten, my value, the
music and mod statuses (note_sections.personal_values). Every row this router
returns carries the asking viewer's own in their place
(services/domain/note_marks.py), a catalogue write drops them, and they are
written only through PUT /{id}/mark and POST /ng-reset, under
self.personal_notes.

A MIXED section (note_sections.MIXED_SECTIONS) holds personal rows too -
`note.personal`, each one account's own - beside its catalogue rows. A
viewer reads the catalogue plus its own personal rows, after the catalogue's;
the kind a write makes is the server's, from manage.catalog
(`_authorize_write`); a personal row is edited, deleted, reordered and nested
under only by its author, and never becomes a catalogue row.
"""

import uuid
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import and_, or_
from sqlalchemy.orm import Session

from app import models, schemas
from app.database import get_taipei_now
from app.dependencies import get_db
from app.models.note import ENTITY_NOTE_COLUMNS
from app.schemas.note import (
    catalogue_empty,
    section_out,
    sections_out,
    validate_note_payload,
)
from app.services.domain.game_choice import node_of_game, parse_node_id
from app.services.domain.game_note_sections import (
    CUSTOM_SECTION_OWNERS,
    as_note_section,
    definition_of,
    hide_removed,
    removed_fields,
    resolve_section,
    sections_of_game,
    with_stored_choices,
)
from app.services.domain.highlight_group_order import (
    group_order_row,
    write_group_order,
)
from app.services.domain.note_marks import (
    FeatureRequired,
    MarkRefused,
    check_mark_values,
    features_held,
    ng_reset,
    notes_out,
    write_mark,
)
from app.services.domain.note_tags import resolve_tag_fields, tag_values
from app.services.rbac.enforcement import (
    entry_visible,
    require_visible_owner,
    tier_visible,
)
from app.services.rbac.gated_types import unseeable_gated_types
from app.services.rbac.permissions import (
    PERM_MANAGE_CATALOG,
    PERM_SELF_PERSONAL_NOTES,
)
from app.services.rbac.resolver import Viewer, get_viewer, require_permission
from app.services.rbac.shared_visibility import (
    entity_visible,
)
from app.utils.media_resolver import (
    ENTITY_TABLES,
    MEDIA_TABLES,
    NOTE_OWNER_TABLES,
    OWNER_TABLES,
    TIER_TABLES,
)
from app.utils.note_sections import (
    FIELD_CHOICE_NODE,
    FIELD_NAMES,
    GROUP_PATH_SEPARATOR,
    NOTE_SECTIONS,
    PERSONAL_SECTIONS,
    SCOPE_PERSONAL,
    UNIQUE_SYSTEMS_AFTER,
    canonical_group_path,
    field_by_key,
    personal_values,
    section_by_key,
    tag_field,
)

router = APIRouter(prefix="/api/notes", tags=["Note Management"])

# Registry position, used to sort a listing the way the page renders it.
_SECTION_ORDER = {s.key: i for i, s in enumerate(NOTE_SECTIONS)}


# ==========================================
# HELPERS
# ==========================================


def _validate_owner_type(owner_type: Optional[str]) -> None:
    """The media entries, the three grouping tiers, and the five entities."""
    if owner_type and owner_type not in NOTE_OWNER_TABLES:
        raise HTTPException(
            status_code=400, detail=f"Unknown owner_type '{owner_type}'."
        )


_TIER_COLUMNS = {
    "collection": "collection_id",
    "franchise": "franchise_id",
    "series": "series_id",
}


def _owner_filters(owner_type: str, owner_id) -> list:
    """
    The WHERE clauses selecting one owner's notes.

    A media owner is matched on `media_id`, because note.media_id points at
    media.system_id and Step 0's backfill reused each entry's own uuid; the
    three tiers are matched on their own column directly.
    """
    if owner_type in TIER_TABLES:
        return [getattr(models.Note, _TIER_COLUMNS[owner_type]) == owner_id]
    if owner_type in ENTITY_NOTE_COLUMNS:
        return [getattr(models.Note, ENTITY_NOTE_COLUMNS[owner_type]) == owner_id]
    return [models.Note.media_id == owner_id]


def _owner_columns(owner_type: str, owner_id) -> dict:
    """The column assignment writing one owner onto a new note."""
    if owner_type in TIER_TABLES:
        return {_TIER_COLUMNS[owner_type]: owner_id}
    if owner_type in ENTITY_NOTE_COLUMNS:
        return {ENTITY_NOTE_COLUMNS[owner_type]: owner_id}
    return {"media_id": owner_id}


def _entity_type_of(db: Session, owner_id) -> Optional[str]:
    """Which entity `owner_id` is, read from the tables rather than a claim."""
    for owner_type, ref in ENTITY_TABLES.items():
        if db.get(ref.model, owner_id) is not None:
            return owner_type
    return None


def _require_visible_owner(
    db: Session,
    viewer: Viewer,
    owner_id,
    claimed_type: Optional[str] = None,
    detail: str = "Owner not found.",
) -> None:
    """
    The write half of the check the read at line 237 already does.

    There is deliberately no `owner_type` parameter. `Note.owner_type`
    (app/models/note.py:140-150) is a read-only property that, for a media
    owner, reads through Note.media -> Media.media_type, and update_note's
    `merged` object fills each field independently from the payload or the
    stored row - so a PATCH naming only `owner_id` would pair a NEW id with
    the OLD, stale type. `require_visible_owner` resolves the type from the id
    itself, which closes that regardless of which field(s) a caller supplied
    and regardless of what type the caller claimed.

    An owner may instead be a grouping tier, which is not a Media row at all.
    A collection, franchise or series hides by its own labels and by every
    group above it, and `tier_visible` resolves which from the id alone. A
    nonexistent id (which the caller's own validation and the FKs are
    responsible for) is never refused here. 404 and `detail` ("Owner not
    found." unless the caller names its own),
    exactly as the read answers - a 403 here is note.py's answer for writing
    SOMEBODY ELSE's note, and reusing it would confirm this entry exists.
    """
    entity_type = _entity_type_of(db, owner_id)
    # A claimed entity type is only ever used to refuse: an id that is not
    # that entity - missing, or another kind - is 404, as an unseen one is.
    if claimed_type in ENTITY_TABLES and entity_type != claimed_type:
        raise HTTPException(status_code=404, detail=detail)
    if entity_type is not None:
        if not entity_visible(db, viewer, entity_type, owner_id):
            raise HTTPException(status_code=404, detail=detail)
        return
    require_visible_owner(db, viewer, owner_id, detail)


# ---------------------------------------------------------------------------
# Two answers, and no third one
# ---------------------------------------------------------------------------
# 401 means "you may not do this KIND of thing" - a capability failure,
# matching what require_permission returns and the one error shape the SPA
# knows. 404 means "this OBJECT is not yours to see", in the same words a
# genuinely absent row gets, because a 403 confirms a row exists exactly as
# surely as a 200 does. There is deliberately no 403 left in this router:
# it used to carry five, and each one was an oracle.
#
# If you are about to add a 403 here "for clarity", that is the failure this
# comment exists to prevent. tests/api/test_note_status_codes.py asserts the
# absence.
NOTE_NOT_FOUND = "Note not found."


def _capability_refused(detail: str) -> HTTPException:
    return HTTPException(
        status_code=401, detail=detail, headers={"WWW-Authenticate": "Bearer"}
    )


def _get_or_404(db: Session, note_id: str) -> models.Note:
    db_note = db.query(models.Note).filter(models.Note.system_id == note_id).first()
    if not db_note:
        raise HTTPException(status_code=404, detail=NOTE_NOT_FOUND)
    return db_note


def _require_owner_where(db: Session, payload: schemas.NoteBase) -> None:
    """
    A section limited to some owners of its types (`owner_where`) refuses a
    row anywhere else - the KR-only h-comic highlights on a JP entry.

    Runs after the owner is known to be visible, so the 422 tells the caller
    nothing about an entry it could not already read.

    A game's own section is limited the same way, to that game.
    """
    definition = definition_of(db, payload.section)
    if definition is not None and definition.game_id != payload.owner_id:
        raise HTTPException(
            status_code=422, detail="That section belongs to another game."
        )
    section = section_by_key(payload.section or "")
    if section is None or not section.owner_where:
        return
    ref = OWNER_TABLES.get(payload.owner_type or "")
    owner = db.get(ref.model, payload.owner_id) if ref and payload.owner_id else None
    if owner is None:
        return
    for column, allowed in section.owner_where.items():
        if getattr(owner, column, None) not in allowed:
            raise HTTPException(
                status_code=422,
                detail=(
                    f"Section '{section.key}' applies only where {column} is "
                    f"{' or '.join(allowed)}."
                ),
            )


def _choice_node_keys(section_key: Optional[str]) -> list[str]:
    """The keys of a section's `choice_node` fields; none for most sections."""
    section = section_by_key(section_key or "")
    if section is None:
        return []
    return [f.key for f in section.fields if f.type == FIELD_CHOICE_NODE]


def _canonical_fields(section_key: Optional[str], fields: Optional[dict]):
    """
    `fields` with every choice_node value in canonical form - the lowercase
    hyphenated uuid, no whitespace - and a blank one removed.

    Canonical because a node's delete clears links by exact match on
    `fields->>'choice_node'`, and the page compares ids as strings: an
    uppercase or padded copy of a real id would survive the one and miss the
    other. Runs after the schema has refused anything that is not a uuid.
    """
    keys = _choice_node_keys(section_key)
    if not keys or fields is None:
        return fields
    out = dict(fields)
    for key in keys:
        if key not in out:
            continue
        node_id = parse_node_id(out[key])
        if node_id is None:
            out.pop(key)
        else:
            out[key] = str(node_id)
    return out


def _require_choice_nodes(
    db: Session,
    payload: schemas.NoteBase,
    previous: Optional[dict] = None,
) -> None:
    """
    A `choice_node` field must name a node of the note's OWN game's choice
    graph - a save cannot sit on another game's point. The schema has already
    checked the value is a uuid; this is the half that needs a query. A blank
    value clears the link and is not checked.

    `previous` is the stored row's canonical fields, on a PATCH. A value equal
    to it is not a change and is not re-checked: a save brought by Pull may
    name a node this machine does not hold, and renaming that save must not
    fail over a link nobody touched.
    """
    fields = payload.fields or {}
    for key in _choice_node_keys(payload.section):
        value = fields.get(key)
        if value is None:
            continue
        if previous is not None and previous.get(key) == value:
            continue
        if node_of_game(db, parse_node_id(value), payload.owner_id) is None:
            field = field_by_key(section_by_key(payload.section), key)
            raise HTTPException(
                status_code=422,
                detail=f"{field.label} must be a node of this game's choice graph.",
            )


def _validate_or_422(
    payload: schemas.NoteBase,
    allow_empty: bool = False,
    kept: frozenset = frozenset(),
    section=None,
) -> None:
    try:
        validate_note_payload(
            payload, allow_empty=allow_empty, kept=kept, section=section
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))


def _reject_second_singleton(
    db: Session,
    payload: schemas.NoteBase,
    exclude_id: Optional[str] = None,
    author_id: Optional[uuid.UUID] = None,
) -> None:
    """
    A singleton section holds at most one row per owner; a `one_per_kind`
    section (music_status) at most one per owner and kind.

    Enforced here rather than in the schema layer because it needs a query.
    music_status's unique index enforces it in the database as well, but that
    refusal would surface as a 500 at commit rather than as this 422.
    """
    section = section_by_key(payload.section or "")
    if not section or not (section.singleton or section.one_per_kind):
        return
    query = db.query(models.Note).filter(
        *_owner_filters(payload.owner_type, payload.owner_id),
        models.Note.section == section.key,
    )
    if section.one_per_kind:
        query = query.filter(models.Note.kind == payload.kind)
    if section.scope == SCOPE_PERSONAL and author_id is not None:
        # A personal singleton would hold one row per owner per author.
        query = query.filter(models.Note.author_id == author_id)
    if exclude_id:
        query = query.filter(models.Note.system_id != exclude_id)
    if query.first():
        what = f" for '{payload.kind}'" if section.one_per_kind else ""
        raise HTTPException(
            status_code=422,
            detail=f"This owner already has a '{section.key}' note{what}.",
        )


def _authorize_write(
    db: Session,
    viewer: Viewer,
    section_key: Optional[str],
    requested: Optional[bool] = None,
) -> bool:
    """
    Catalogue sections are admin-only; personal sections need
    self.personal_notes. Returns whether the row this viewer writes is a
    personal row of a mixed section.

    A mixed section takes both, and the kind is decided here, never by the
    payload: a viewer holding manage.catalog writes catalogue rows - the
    admin and `super` included - and any other viewer holding
    self.personal_notes writes personal rows: whoever writes the catalogue
    keeps no personal rows beside it
    (docs/notes/decisions/2026-11-13-mixed-note-sections.md).

    A section with `kind_choice` is the exception: there a manage.catalog
    holder writes the kind it `requested`, personal when it names none, and
    every other writer is held to personal - asking for a public row without
    manage.catalog is refused rather than quietly made personal
    (docs/notes/decisions/2026-11-24-pros-and-cons-pick-their-kind.md).

    Scope is read from the registry rather than from a list here, so a section
    reclassified in note_sections.py changes who may write it with no change to
    this file - which is the whole reason scope lives there.
    """
    section = resolve_section(db, section_key)
    if section is None:
        raise HTTPException(
            status_code=400, detail=f"Unknown note section '{section_key}'."
        )
    if section.scope == SCOPE_PERSONAL:
        if viewer.user_id is None or not viewer.has(PERM_SELF_PERSONAL_NOTES):
            raise _capability_refused("You may not write personal notes.")
        return False
    if section.kind_choice:
        wants_personal = requested is not False
        if not wants_personal and not viewer.has(PERM_MANAGE_CATALOG):
            raise _capability_refused(
                "Public notes require the manage.catalog permission."
            )
        if wants_personal and (
            viewer.user_id is None or not viewer.has(PERM_SELF_PERSONAL_NOTES)
        ):
            raise _capability_refused("You may not write personal notes.")
        return wants_personal
    if section.mixed and not viewer.has(PERM_MANAGE_CATALOG):
        if viewer.user_id is None or not viewer.has(PERM_SELF_PERSONAL_NOTES):
            raise _capability_refused("You may not write notes in this section.")
        return True
    if not viewer.has(PERM_MANAGE_CATALOG):
        raise _capability_refused(
            "Catalogue notes require the manage.catalog permission."
        )
    return False


def _readable(viewer: Viewer, db_note: models.Note) -> bool:
    """
    Whether this viewer may read this row at all: a personal row - of a
    personal section or a mixed one - is its author's alone; every other row
    is everyone's (its owner's visibility is checked apart).
    """
    section = section_by_key(db_note.section or "")
    if db_note.personal or (section is not None and section.scope == SCOPE_PERSONAL):
        return viewer.user_id is not None and db_note.author_id == viewer.user_id
    return True


def _authorize_edit(viewer: Viewer, db_note: models.Note) -> None:
    """
    A personal note - a row of a personal section, or a personal row of a
    mixed one - is edited by its author and nobody else: no role is exempt,
    the admin included. A catalogue note is edited by a manage.catalog holder.
    """
    section = section_by_key(db_note.section or "")
    if db_note.personal or (section is not None and section.scope == SCOPE_PERSONAL):
        if viewer.user_id is not None and db_note.author_id == viewer.user_id:
            return
        # 404, not 403. Somebody else's note is an OBJECT this caller may not
        # reach, and saying "that belongs to someone else" confirms it exists.
        raise HTTPException(status_code=404, detail=NOTE_NOT_FOUND)
    if not viewer.has(PERM_MANAGE_CATALOG):
        # 401, not 404, and this is the one place the design's line list was
        # wrong: the caller may not edit catalogue notes AT ALL, which is a
        # capability failure and not a fact about this note. Answering 404
        # here would claim the note does not exist, which is simply false.
        raise _capability_refused(
            "Editing a catalogue note requires the manage.catalog permission."
        )


def _validate_parent(
    db: Session,
    payload: schemas.NoteBase,
    exclude_id: Optional[str] = None,
    viewer: Optional[Viewer] = None,
    personal: bool = False,
) -> None:
    """
    A nested row's parent must exist, and must be a sibling in every sense.

    Here rather than in the schema layer because every part of it needs a
    query. The schema has already refused a parent on a flat section, so this
    only runs where nesting is allowed.

    Cycles are checked by walking up from the parent: the tree is unbounded in
    depth, so "not your own parent" is not enough - A under B under A is the
    same corruption two rows further out, and it would make the page recurse
    forever.

    In a mixed section a personal row (`personal`) may sit under a catalogue
    row or under its author's own, but a catalogue row may not sit under a
    personal one - the catalogue would hang off one account's private row,
    and every other reader would see a child with no parent. Another
    account's personal row is a parent that is not there.
    """
    if payload.parent_id is None:
        return
    if exclude_id and str(payload.parent_id) == str(exclude_id):
        raise HTTPException(status_code=422, detail="A note cannot be its own parent.")

    parent = (
        db.query(models.Note)
        .filter(models.Note.system_id == payload.parent_id)
        .first()
    )
    # 422, not 404: the missing thing is a value in the payload, not the
    # resource this request addresses.
    if parent is None or (viewer is not None and not _readable(viewer, parent)):
        raise HTTPException(status_code=422, detail="Parent note not found.")
    if parent.personal and not personal:
        raise HTTPException(
            status_code=422,
            detail="A catalogue note cannot nest under a personal note.",
        )
    if parent.section != payload.section:
        raise HTTPException(
            status_code=422, detail="A note may only nest under its own section."
        )
    if parent.owner_id != payload.owner_id:
        raise HTTPException(
            status_code=422, detail="A note may only nest under its own owner."
        )

    if exclude_id:
        seen = {str(exclude_id)}
        walker = parent
        while walker is not None:
            if str(walker.system_id) in seen:
                raise HTTPException(
                    status_code=422, detail="That parent would make a loop."
                )
            seen.add(str(walker.system_id))
            if walker.parent_id is None:
                break
            walker = (
                db.query(models.Note)
                .filter(models.Note.system_id == walker.parent_id)
                .first()
            )


def _next_sort_index(db: Session, payload: schemas.NoteBase) -> float:
    """
    Append to the end of its section.

    Across every author's rows, not only the caller's: in a personal section
    that is still past the end of the caller's own, which is all ordering
    within it reads.
    """
    last = (
        db.query(models.Note.sort_index)
        .filter(
            *_owner_filters(payload.owner_type, payload.owner_id),
            models.Note.section == payload.section,
            models.Note.sort_index.isnot(None),
        )
        .order_by(models.Note.sort_index.desc())
        .first()
    )
    if not last or last[0] is None:
        return 0.0
    return float(last[0]) + 1.0


def _ordered(notes: List[models.Note]) -> List[models.Note]:
    """
    Registry order first, then sort_index within a section - the catalogue
    rows first and then the viewer's personal rows, in a mixed section.

    One flat order is enough for every grouping the page draws: it groups by
    first appearance and nests by parent_id, both keeping this order within
    a group, so a user's rows sit after the catalogue's in every group and
    under every parent. Each kind is numbered on its own (reorder_notes).
    """
    return sorted(
        notes,
        key=lambda n: (
            _SECTION_ORDER.get(n.section, len(_SECTION_ORDER)),
            bool(n.personal),
            n.sort_index if n.sort_index is not None else 0.0,
        ),
    )


# ==========================================
# PUBLIC READS
# ==========================================


@router.get("/sections", response_model=List[schemas.NoteSectionOut])
def get_sections(
    owner_type: str = Query(...),
    owner_id: Optional[uuid.UUID] = Query(None),
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(get_viewer),
):
    """
    The section registry, resolved for one owner type, in display order.

    With `owner_id`, a game's own sections (專屬系統 Unique Systems) too, after
    裝備&武器; a game the viewer may not see is 404. Any other owner type has
    none, and its `owner_id` changes nothing.

    A gated type the viewer cannot see answers exactly as an unknown one:
    its sections (the h-comic highlights) name the type as surely as an
    entry would. No other owner type lists them - their `owners` say so.
    """
    _validate_owner_type(owner_type)
    if owner_type in unseeable_gated_types(db, viewer):
        raise HTTPException(
            status_code=400, detail=f"Unknown owner_type '{owner_type}'."
        )
    features = features_held(db, viewer)
    listed = sections_out(owner_type, features)
    if owner_id is None or owner_type not in CUSTOM_SECTION_OWNERS:
        return listed
    _require_readable_owner(db, viewer, owner_type, owner_id)
    own = [
        section_out(as_note_section(row), owner_type, features)
        for row in sections_of_game(db, owner_id)
    ]
    at = max(i for i, s in enumerate(listed) if s.group == UNIQUE_SYSTEMS_AFTER) + 1
    return [*listed[:at], *own, *listed[at:]]


def _require_readable_owner(
    db: Session, viewer: Viewer, owner_type: str, owner_id
) -> None:
    """
    404 unless the viewer may see this owner. An entry owner is asked through
    entry_visible; a franchise or series owner hides with the franchise's
    labels; a collection carries none.
    """
    if owner_type in MEDIA_TABLES:
        visible = entry_visible(db, viewer, owner_type, owner_id)
    elif owner_type in ENTITY_TABLES:
        visible = entity_visible(db, viewer, owner_type, owner_id)
    else:
        visible = tier_visible(db, viewer, owner_id)
    if not visible:
        raise HTTPException(status_code=404, detail="Owner not found.")


@router.get("/tag-values", response_model=List[schemas.NoteTagValue])
def get_tag_values(
    section: str = Query(...),
    field: str = Query(...),
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(get_viewer),
):
    """
    The picker of a tag field (`NoteField.tag_category` - the H-Comic
    highlight Label): every value of its category, with how many rows of the
    field carry it, every account's rows counted, most first. Numbers only,
    never whose rows they are.

    404 for a field that is not a tag field, and for a section every owner
    type of which is a gated type this viewer cannot see - the category
    names the type as surely as its rows would. Declared before
    "/{note_id}".
    """
    spec = tag_field(section, field)
    hidden = unseeable_gated_types(db, viewer)
    if spec is None or set(section_by_key(section).owners) <= set(hidden):
        raise HTTPException(status_code=404, detail="Not a tag field.")
    return tag_values(db, viewer, section, spec)


@router.get("", response_model=List[schemas.NoteResponse])
def list_notes(
    owner_type: str = Query(...),
    owner_id: uuid.UUID = Query(...),
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(get_viewer),
):
    """Every note for one owner, ordered the way the page renders them."""
    _validate_owner_type(owner_type)
    _require_readable_owner(db, viewer, owner_type, owner_id)
    query = db.query(models.Note).filter(*_owner_filters(owner_type, owner_id))

    # Personal sections hold one set of rows per user, private to it. A viewer
    # sees their own and nobody else's - there is no way to ask for another
    # account's, the admin included - and a logged-out viewer, having no id,
    # sees none. This is the read half of the scope declared in
    # app/utils/note_sections.py; catalogue sections fall through untouched,
    # which is what "one shared set of rows, read by everyone" means.
    #
    # A personal row of a mixed section (`note.personal`) is filtered the same
    # way: its author's alone, beside the catalogue rows everyone reads.
    author_id = viewer.user_id
    personal = list(PERSONAL_SECTIONS)
    everyones = and_(
        models.Note.section.notin_(personal), models.Note.personal.is_(False)
    )
    if author_id is None:
        query = query.filter(everyones)
    else:
        query = query.filter(or_(everyones, models.Note.author_id == author_id))
    return notes_out(db, viewer, _ordered(query.all()))


def _one_out(db: Session, viewer: Viewer, db_note: models.Note):
    """One row as the asking viewer reads it, its own values overlaid."""
    return notes_out(db, viewer, [db_note])[0]


# ==========================================
# ADMIN CRUD
# ==========================================


@router.post("", response_model=schemas.NoteResponse, status_code=201)
def create_note(
    payload: schemas.NoteCreate,
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(get_viewer),
):
    personal = _authorize_write(db, viewer, payload.section, payload.personal)
    _validate_or_422(payload, section=resolve_section(db, payload.section))
    _require_visible_owner(db, viewer, payload.owner_id, payload.owner_type)
    _require_owner_where(db, payload)
    if payload.fields is not None:
        payload.fields = _canonical_fields(payload.section, payload.fields)
    if payload.kind is not None:
        payload.kind = _canonical_kind(payload.section, payload.kind)
    _require_choice_nodes(db, payload)
    _reject_second_singleton(db, payload, author_id=viewer.user_id)
    _validate_parent(db, payload, viewer=viewer, personal=personal)

    data = payload.model_dump(exclude_unset=True)
    data.pop("personal", None)
    if data.get("sort_index") is None:
        data["sort_index"] = _next_sort_index(db, payload)
    # Never taken from the payload: the author is who is asking, not who says
    # they are. NoteBase has no author_id field, so nothing can supply one.
    data.pop("author_id", None)
    # The API still speaks (owner_type, owner_id); the table speaks four FKs.
    data.pop("owner_type", None)
    data.pop("owner_id", None)
    data.update(_owner_columns(payload.owner_type, payload.owner_id))
    # Last, after every check: a label the category does not hold is created
    # here, inside the save, and a refused save creates none.
    if data.get("fields") is not None:
        data["fields"] = resolve_tag_fields(db, payload.section, data["fields"])

    # The kind is the server's, like the author: _authorize_write decided it,
    # reading the payload's `personal` only where the section lets the
    # catalogue writer choose.
    db_note = models.Note(
        system_id=uuid.uuid4(), author_id=viewer.user_id, personal=personal, **data
    )
    db.add(db_note)
    db.commit()
    db.refresh(db_note)
    return _one_out(db, viewer, db_note)


# Declared before "/{note_id}" on purpose: FastAPI matches in declaration order,
# so the dynamic route would otherwise swallow "reorder" as a note id.
#
# The notes page calls this (frontend/src/pages/notes/api.js `reorderNotes`)
# whenever a structured section's rows are dragged into a new order.
@router.patch("/reorder")
def reorder_notes(
    payload: schemas.NoteReorder,
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(get_viewer),
):
    """
    Rewrite sort_index for one section of one owner, in the order given.

    A mixed section is renumbered one kind at a time: a manage.catalog holder
    sends exactly the catalogue rows, any other writer exactly its own
    personal rows. The two kinds never share an order - a user's rows sit
    after the catalogue's - so one list naming both means nothing.
    """
    _validate_owner_type(payload.owner_type)
    section = resolve_section(db, payload.section)
    if section is None:
        raise HTTPException(
            status_code=400, detail=f"Unknown note section '{payload.section}'."
        )
    personal = _authorize_write(db, viewer, payload.section, payload.personal)
    _require_visible_owner(db, viewer, payload.owner_id, payload.owner_type)

    query = db.query(models.Note).filter(
        *_owner_filters(payload.owner_type, payload.owner_id),
        models.Note.section == payload.section,
    )
    if section.mixed:
        query = query.filter(models.Note.personal.is_(personal))
    if section.scope == SCOPE_PERSONAL or personal:
        # Reordering somebody else's list is a write to their rows, so a
        # personal section reorders only the caller's own.
        query = query.filter(models.Note.author_id == viewer.user_id)
    rows = query.all()
    by_id = {r.system_id: r for r in rows}
    # Set equality alone would accept an id named twice (`[a, a, b]` for a
    # section of `a, b`), and the later position would silently win.
    if len(set(payload.ordered_ids)) != len(payload.ordered_ids):
        raise HTTPException(
            status_code=400, detail="ordered_ids must not name a note twice."
        )
    if set(payload.ordered_ids) != set(by_id):
        raise HTTPException(
            status_code=400,
            detail="ordered_ids must name exactly the notes in this section.",
        )

    for position, note_id in enumerate(payload.ordered_ids):
        by_id[note_id].sort_index = float(position)
    db.commit()
    return {"status": "success", "reordered": len(payload.ordered_ids)}


def _canonical_kind(section_key: str, kind: str) -> Optional[str]:
    """`kind` as it is stored: a section whose groups nest keeps its group as
    a path written one way; every other section keeps what was typed."""
    section = section_by_key(section_key)
    if section is None or not section.nested_groups:
        return kind
    return canonical_group_path(kind)


def _renamed_group(section, value: str, old: str, new: str) -> Optional[str]:
    """What a row filed under `value` is filed under once group `old` is
    `new`, or None if the rename does not reach it. Where groups nest, a row
    in a group inside `old` keeps the rest of its path."""
    if value == old:
        return new
    inside = old + GROUP_PATH_SEPARATOR
    if section.nested_groups and value.startswith(inside):
        return new + GROUP_PATH_SEPARATOR + value[len(inside) :]
    return None


def _group_field(section) -> tuple[Optional[str], Optional[str], tuple[str, ...]]:
    """
    Where a section's group name is stored: (column, names-field key, closed
    options). A column for a `groupable_by` select and for Resources'
    `kind_is_group`; a key under `fields` for a `group_by` names list, and for
    the field a game's own section groups by, which holds one name.
    (None, None, ()) for a section with no groups.
    """
    if section.kind_is_group:
        return "kind", None, ()
    key = section.groupable_by or section.group_by
    field = field_by_key(section, key) if key else None
    if field is None:
        return None, None, ()
    if field.column:
        return field.column, None, field.options
    return None, field.key, field.options


def _renamed_names(names, old: str, new: str) -> Optional[list]:
    """`names` with `old` replaced by `new`, repeats dropped; None if `old`
    is not among them."""
    if not isinstance(names, list):
        return None
    if not any(isinstance(n, str) and n.strip() == old for n in names):
        return None
    out: list = []
    for name in names:
        value = new if isinstance(name, str) and name.strip() == old else name
        if value not in out:
            out.append(value)
    return out


# Declared before "/{note_id}" for the same reason as /reorder. The notes
# page calls it (frontend/src/pages/notes/api.js `renameGroup`) from a group
# header's rename control.
@router.post("/rename-group", response_model=schemas.NoteGroupRenameResult)
def rename_group(
    payload: schemas.NoteGroupRename,
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(get_viewer),
):
    """
    Rename one group of one section of one owner, in one transaction: every
    row filed under `from` is filed under `to` instead. Renaming onto a group
    that already exists merges the two.

    Only the rows the caller could edit one by one are renamed: every row of
    a catalogue section (manage.catalog); in a mixed section the catalogue
    rows if the caller holds manage.catalog, plus the caller's own personal
    rows; in a personal section the caller's own rows. On a hierarchical
    section only a top-level row carries the group, so only roots are
    renamed. Where groups nest, `from` and `to` are whole paths, and the
    groups inside `from` move with it. A `group_by` section's group is one name of a names list:
    it is replaced in each row's list (a repeat dropped), and in the caller's
    own stored group order (user_highlight_group_order).

    400 for an unknown owner type or section; 401 for a caller who may not
    write the section; 404 for an owner it may not see; 422 for a section
    with no groups, a blank name, or a name outside a closed vocabulary.
    `from` equal to `to` changes nothing. Returns how many rows changed.
    """
    _validate_owner_type(payload.owner_type)
    section = resolve_section(db, payload.section)
    if section is None:
        raise HTTPException(
            status_code=400, detail=f"Unknown note section '{payload.section}'."
        )
    _authorize_write(db, viewer, section.key)
    column, names_key, options = _group_field(section)
    if column is None and names_key is None:
        raise HTTPException(
            status_code=422,
            detail=f"Section '{section.key}' has no groups to rename.",
        )
    old = payload.from_.strip()
    new = payload.to.strip()
    if section.nested_groups:
        old = canonical_group_path(old) or ""
        new = canonical_group_path(new) or ""
    if not old:
        raise HTTPException(
            status_code=422, detail="The group with no name cannot be renamed."
        )
    if not new:
        raise HTTPException(status_code=422, detail="A group name cannot be blank.")
    if options and new not in options:
        raise HTTPException(
            status_code=422,
            detail=f"'{new}' is not one of {', '.join(options)}.",
        )
    _require_visible_owner(db, viewer, payload.owner_id, payload.owner_type)
    if old == new:
        return {"renamed": 0}

    query = db.query(models.Note).filter(
        *_owner_filters(payload.owner_type, payload.owner_id),
        models.Note.section == section.key,
    )
    own = models.Note.author_id == viewer.user_id
    if section.scope == SCOPE_PERSONAL:
        query = query.filter(own)
    elif section.mixed:
        # The rows each kind of writer could edit one by one (_authorize_edit):
        # the catalogue's for a manage.catalog holder, and anyone's own.
        mine = and_(models.Note.personal.is_(True), own)
        if viewer.has(PERM_MANAGE_CATALOG):
            query = query.filter(or_(models.Note.personal.is_(False), mine))
        else:
            query = query.filter(mine)
    if section.hierarchical:
        query = query.filter(models.Note.parent_id.is_(None))

    renamed = 0
    now = get_taipei_now()
    for row in query.all():
        if column is not None:
            value = _renamed_group(section, (getattr(row, column) or "").strip(), old, new)
            if value is None:
                continue
            setattr(row, column, value)
        else:
            fields = row.fields or {}
            stored_name = fields.get(names_key)
            if field_by_key(section, names_key).type == FIELD_NAMES:
                names = _renamed_names(stored_name, old, new)
            else:
                names = _renamed_group(section, (stored_name or "").strip(), old, new)
            if names is None:
                continue
            # A fresh dict, so the JSONB column sees the change.
            row.fields = {**fields, names_key: names}
        row.updated_at = now
        renamed += 1

    if names_key is not None and viewer.user_id is not None:
        stored = group_order_row(db, viewer.user_id, payload.owner_id)
        if stored is not None and old in (stored.group_order or []):
            write_group_order(
                db,
                viewer.user_id,
                payload.owner_id,
                [new if name == old else name for name in stored.group_order],
            )
    db.commit()
    return {"renamed": renamed}


# Declared before the plain PATCH for readability; the paths differ, so the
# order does not decide the match.
@router.patch("/{note_id}/kind", response_model=schemas.NoteResponse)
def switch_note_kind(
    note_id: str,
    payload: schemas.NoteKindUpdate,
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(get_viewer),
):
    """
    Switch a row between personal and public, in a section with
    `kind_choice`. The catalogue writer's own rows only: making a row public
    is a catalogue write (manage.catalog), and making a public row personal
    hands it to one account, so the row must already be the caller's - a
    row somebody else wrote is never taken out of the catalogue into the
    caller's own list. The row moves to the end of its new kind.
    """
    db_note = _get_or_404(db, note_id)
    _authorize_edit(viewer, db_note)
    section = section_by_key(db_note.section or "")
    if section is None or not section.kind_choice:
        raise HTTPException(
            status_code=422, detail="This section's rows do not switch kind."
        )
    if not viewer.has(PERM_MANAGE_CATALOG):
        raise _capability_refused(
            "Public notes require the manage.catalog permission."
        )
    if db_note.author_id != viewer.user_id:
        # 422, not 403: this router answers 401 or 404 for access
        # (test_note_status_codes). The row is readable and the caller may
        # write the catalogue; what it may not do is take this row.
        raise HTTPException(
            status_code=422, detail="Only the row's author may switch its kind."
        )
    _authorize_write(db, viewer, db_note.section, payload.personal)
    if db_note.personal != payload.personal:
        db_note.personal = payload.personal
        db_note.sort_index = _next_sort_index(db, db_note)
        db_note.updated_at = get_taipei_now()
        db.commit()
        db.refresh(db_note)
    return _one_out(db, viewer, db_note)


@router.patch("/{note_id}", response_model=schemas.NoteResponse)
def update_note(
    note_id: str,
    payload: schemas.NoteUpdate,
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(get_viewer),
):
    db_note = _get_or_404(db, note_id)
    _authorize_edit(viewer, db_note)
    data = payload.model_dump(exclude_unset=True)
    # A removed field's values stay on the row but are no part of it: they are
    # set aside here, so the checks below never see them, and put back when
    # the row's `fields` are written.
    definition = definition_of(db, db_note.section)
    gone_keys, gone_links = removed_fields(definition)
    if gone_links:
        data.pop("links", None)

    # Validate the row as it WILL be, before mutating anything - a partial
    # update can still land on an invalid combination, and a check that runs
    # after the mutation lets autoflush write the unvalidated row into the
    # open transaction. This also preserves the existing behavior that a PATCH
    # may change owner_type/owner_id: data.get(..., current) picks up an
    # incoming owner if one is supplied, so section-applicability is checked
    # against the NEW owner.
    # Built from NoteUpdate's own field list rather than a hand-written one:
    # every field of the schema is also a column of `note`, so a field added to
    # the shape (the `status` dropdown was the first) is merged here without
    # this function being touched. The hand-written list silently dropped
    # `status`, which made a PATCH on a status-only music row - every row the
    # op/ed/insert/ost migration created - validate as empty and 422.
    merged = schemas.NoteUpdate(
        **{
            name: data.get(name, getattr(db_note, name))
            for name in schemas.NoteUpdate.model_fields
        }
    )
    # A row that is already empty in the catalogue - a song or a stat whose
    # only value was its status or "my value", which now sit in somebody's
    # mark - may still be edited; the PATCH must not refuse it for an
    # emptiness it did not cause. A row that says something still cannot be
    # emptied.
    stored = schemas.NoteUpdate(
        **{name: getattr(db_note, name) for name in schemas.NoteUpdate.model_fields}
    )
    hide_removed(definition, merged)
    hide_removed(definition, stored)
    section = resolve_section(db, merged.section)
    if definition is not None and section is not None:
        section = with_stored_choices(section, db_note.fields)
    # A kind or status the PATCH leaves as stored is not checked against its
    # list again (fixed_choices.py's rule: only what a save changes).
    kept = frozenset(
        column
        for column in ("kind", "status")
        if getattr(merged, column) == getattr(db_note, column)
        and merged.section == db_note.section
        and merged.owner_type == db_note.owner_type
    )
    _validate_or_422(
        merged,
        allow_empty=catalogue_empty(stored, resolve_section(db, stored.section)),
        kept=kept,
        section=section,
    )
    # The validation dropped the row's personal values from `merged`; drop
    # them from what is written too. A key the PATCH named is cleared rather
    # than stored, so no viewer's value is ever kept on the shared row.
    for value in personal_values(section):
        if value.column and value.column in data:
            data[value.column] = None
    if "fields" in data:
        data["fields"] = merged.fields
    # After the merge, so a PATCH cannot move a row into a section the caller
    # may not write. A personal row is its author's wherever it goes (checked
    # above), and may go only where personal rows live: it is never turned
    # into a catalogue row.
    if db_note.personal:
        target = section_by_key(merged.section or "")
        if target is None:
            raise HTTPException(
                status_code=400, detail=f"Unknown note section '{merged.section}'."
            )
        if not target.mixed:
            raise HTTPException(
                status_code=422,
                detail="A personal note may move only to a section that takes them.",
            )
    else:
        _authorize_write(db, viewer, merged.section)
    _require_visible_owner(db, viewer, merged.owner_id, merged.owner_type)
    _require_owner_where(db, merged)
    if data.get("kind") is not None:
        data["kind"] = _canonical_kind(merged.section, data["kind"])
    # Only a PATCH that sends `fields` can change a link, and only a value
    # that differs from the stored one is checked - unless the owner moved,
    # when every link has to name a node of the new game.
    if "fields" in data:
        data["fields"] = _canonical_fields(merged.section, data["fields"])
        merged.fields = data["fields"]
        owner_moved = merged.owner_id != db_note.owner_id
        _require_choice_nodes(
            db,
            merged,
            previous=None
            if owner_moved
            else _canonical_fields(db_note.section, db_note.fields) or {},
        )
    elif merged.owner_id != db_note.owner_id:
        _require_choice_nodes(db, merged)
    _reject_second_singleton(
        db, merged, exclude_id=note_id, author_id=db_note.author_id
    )
    _validate_parent(
        db, merged, exclude_id=note_id, viewer=viewer, personal=db_note.personal
    )

    # owner_type / owner_id are read-only properties now, so a PATCH that
    # names them is translated into the four columns - clearing the other three
    # so the CHECK still sees exactly one.
    if "owner_type" in data or "owner_id" in data:
        columns = _owner_columns(merged.owner_type, merged.owner_id)
        for column in (
            "media_id", "collection_id", "franchise_id", "series_id",
            *ENTITY_NOTE_COLUMNS.values(),
        ):
            setattr(db_note, column, columns.get(column))
    data.pop("owner_type", None)
    data.pop("owner_id", None)

    # A row moved to another section lands at the end of it - the 待辦 quick
    # move - unless the caller placed it. Its old sort_index orders it among
    # rows it is no longer with.
    if merged.section != db_note.section and data.get("sort_index") is None:
        data["sort_index"] = _next_sort_index(db, merged)

    # Last, after every check, as on create.
    if data.get("fields") is not None:
        data["fields"] = resolve_tag_fields(db, merged.section, data["fields"])

    if "fields" in data and merged.section == db_note.section:
        set_aside = {k: v for k, v in (db_note.fields or {}).items() if k in gone_keys}
        if set_aside:
            data["fields"] = {**(data["fields"] or {}), **set_aside}

    for key, value in data.items():
        setattr(db_note, key, value)
    db_note.updated_at = get_taipei_now()
    db.commit()
    db.refresh(db_note)
    return _one_out(db, viewer, db_note)


# ==========================================
# PERSONAL VALUES ON CATALOGUE ROWS
# ==========================================
# Both routes write the CALLER's own note_mark rows and nothing else, behind
# self.personal_notes - the permission personal notes are kept under. 401
# for an account without it, and for the admin, whose root flag never passes
# a self.* permission: it keeps no personal data.


@router.put("/{note_id}/mark", response_model=schemas.NoteResponse)
def write_note_mark(
    note_id: uuid.UUID,
    payload: schemas.NoteMarkWrite,
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(require_permission(PERM_SELF_PERSONAL_NOTES)),
):
    """
    Set or clear the caller's own personal values on one catalogue row.

    404 for a note that does not exist or whose owner the caller may not
    see, in the words a missing note gets. 422 for a key that is not one of
    the row's personal values, and for a value outside its vocabulary. 401
    for a value granted by a feature the caller does not hold. Returns the
    row as the caller now reads it.
    """
    if viewer.user_id is None:
        # A guard: a self.* permission held by no account.
        raise _capability_refused("You may not mark notes.")
    db_note = _get_or_404(db, str(note_id))
    # Entry, group and entity owners alike, and before any 422 below.
    _require_visible_owner(db, viewer, db_note.owner_id, detail=NOTE_NOT_FOUND)
    # Another account's personal row is not there, in the same words.
    if not _readable(viewer, db_note):
        raise HTTPException(status_code=404, detail=NOTE_NOT_FOUND)
    section = resolve_section(db, db_note.section)
    held = features_held(db, viewer)
    try:
        check_mark_values(section, payload.values, held)
    except FeatureRequired as exc:
        raise _capability_refused(
            f"This value needs the {exc.feature} feature, which this account "
            "has not been granted."
        )
    except MarkRefused as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    write_mark(db, viewer.user_id, db_note.system_id, payload.values)
    db.commit()
    return _one_out(db, viewer, db_note)


@router.post("/ng-reset", response_model=schemas.NgResetResult)
def reset_for_new_game(
    payload: schemas.NgResetRequest,
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(require_permission(PERM_SELF_PERSONAL_NOTES)),
):
    """
    Start a new cycle of one owner for the caller: clear the caller's own
    collected status and amount collected on every item and gear row whose NG Reset is
    yes (a row without one reads yes), and every beaten on 敵人 - on the
    catalogue rows and the caller's own personal rows alike. Other accounts'
    marks, rows marked no and every other value stay. Returns how many of the
    caller's marks changed.
    """
    if viewer.user_id is None:
        raise _capability_refused("You may not mark notes.")
    _validate_owner_type(payload.owner_type)
    # Entry, group and entity owners alike; an entity named as the wrong
    # kind is 404 as a hidden one is.
    _require_visible_owner(db, viewer, payload.owner_id, payload.owner_type)
    notes = (
        db.query(models.Note)
        .filter(*_owner_filters(payload.owner_type, payload.owner_id))
        .all()
    )
    cleared = ng_reset(db, viewer.user_id, notes)
    db.commit()
    return {"cleared": cleared}


def _rehome_personal_descendants(db: Session, db_note: models.Note) -> None:
    """
    Move every member's row nested under a catalogue row being deleted to the
    section's top level, so the parent_id CASCADE takes only catalogue rows.

    The deleted row's catalogue subtree is walked in listing order (catalogue
    children first, then by sort_index). A personal row met under it is
    re-homed with its own subtree intact - a member's row nested under its own
    row keeps that parent - and is not descended into. Each author's re-homed
    rows land after that author's existing top-level rows in the section, in
    the order they were met, so they keep their order relative to each other.

    The database cannot do this: an ON DELETE rule cannot tell a personal
    child from a catalogue one. A personal row being deleted takes its own
    subtree, which is all that author's, so nothing is re-homed then.
    """
    if db_note.personal:
        return
    section = section_by_key(db_note.section or "")
    if section is None or not section.mixed:
        return

    def children(parent_id):
        return (
            db.query(models.Note)
            .filter(models.Note.parent_id == parent_id)
            .order_by(
                models.Note.personal,
                models.Note.sort_index.is_(None),
                models.Note.sort_index,
                models.Note.created_at,
            )
            .all()
        )

    rehomed: list[models.Note] = []
    stack = [db_note.system_id]
    while stack:
        parent_id = stack.pop(0)
        catalogue_children = []
        for child in children(parent_id):
            if child.personal:
                rehomed.append(child)
            else:
                catalogue_children.append(child.system_id)
        # Depth-first, in listing order: the catalogue children's subtrees are
        # visited before this level's siblings further along.
        stack[0:0] = catalogue_children
    if not rehomed:
        return

    next_index: dict = {}
    for row in rehomed:
        if row.author_id not in next_index:
            top = (
                db.query(models.Note.sort_index)
                .filter(
                    *_owner_filters(db_note.owner_type, db_note.owner_id),
                    models.Note.section == db_note.section,
                    models.Note.parent_id.is_(None),
                    models.Note.personal.is_(True),
                    models.Note.author_id == row.author_id,
                )
                .all()
            )
            next_index[row.author_id] = (
                max((s for (s,) in top if s is not None), default=-1) + 1
            )
        row.parent_id = None
        row.sort_index = next_index[row.author_id]
        next_index[row.author_id] += 1
    db.flush()


@router.delete("/{note_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_note(
    note_id: str,
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(get_viewer),
):
    db_note = _get_or_404(db, note_id)
    _authorize_edit(viewer, db_note)
    # The same capability a PATCH asks after its merge: deleting a note is
    # writing its section. Only for a section the registry knows - a row in
    # a retired section stays deletable by a manage.catalog holder, which
    # _authorize_edit has already required.
    if section_by_key(db_note.section or "") is not None:
        _authorize_write(db, viewer, db_note.section)
    _require_visible_owner(db, viewer, db_note.owner_id)

    # Members' rows nested under a catalogue row outlive it: they move to the
    # section's top level before the parent_id CASCADE takes the catalogue
    # subtree.
    _rehome_personal_descendants(db, db_note)

    db.delete(db_note)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
