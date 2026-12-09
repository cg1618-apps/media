"""
routers/_factory.py
Builds a complete CRUD router for a media type from its MediaTypeSpec.
Every media type - the six regular ones, anime and anime movie - is served by
this one router shape; what differs per type is declared in app/registry.py
(hooks, filters, whether the type has a series).
"""

import uuid
from typing import List, Optional

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Body,
    Depends,
    HTTPException,
    Query,
    Request,
)
from pydantic import create_model
from sqlalchemy import Boolean, false, or_
from sqlalchemy.orm import Session, selectinload

from app.database import get_taipei_now
from app.dependencies import get_db
from app.models.media import Media
from app.models.user_media_list import UserMediaList
from app.routers._patching import apply_column_patch, coerce_patch_dates
from app.schemas import MergeRequest
from app.schemas.duplicates import NameMatch, NameMatchRequest
from app.schemas.image_focus import coerce_image_focus
from app.schemas.record_save import EntrySaveExtras, take_extras
from app.schemas.release_date_field import release_date_fields
from app.services.domain.cast_save import download_new_portraits, save_cast
from app.services.domain.completeness import clear_filled_marks
from app.services.domain.content_label_writes import write_entry_labels
from app.services.domain.content_labels import attach_content_labels
from app.services.domain.count_limits import CountRefused, below_zero_problem
from app.services.domain.credits import attach_link_fields
from app.services.domain.display_name import is_a_name, nameless_message, names_after_write
from app.services.domain.duplicates import find_name_matches
from app.services.domain.entry_fields import attach_entry_list_fields
from app.services.domain.external_ratings import RatingRefused, normalize_patch_ratings
from app.services.domain.fixed_choices import (
    ENTRY_CHOICES,
    check_changed_or_422,
    stored_list_values,
    stored_on,
)
from app.services.domain.game_copies import attach_own_copies
from app.services.domain.h_comic import attach_animation_status
from app.services.domain.hierarchy import HierarchyError, check_entry_franchise_family
from app.services.domain.highlight_group_order import attach_group_orders
from app.services.domain.image_release import release_media_entry_images
from app.services.domain.plan_next import (
    attach_plan_flag,
    pop_plan_flag,
    set_entry_flag,
)
from app.services.domain.record_merge import merge_media_entries
from app.services.domain.record_save import (
    attach_saved_image,
    write_credits_and_tags,
    write_needs_work_mark,
)
from app.services.domain.save_derivations import run_save_derivations
from app.services.domain.seasonal import recount_user_seasonal
from app.services.domain.sources import attach_sources
from app.services.domain.user_list import (
    DEFAULT_STATUS,
    LIST_FIELDS,
    STATUS_FIELD,
    acting_user_id,
    attach_list_fields,
    attach_unit_ratings,
    ensure_list_row,
    finish_list_row,
    join_list,
    list_row,
    split_list_payload,
    write_list_payload,
)
from app.services.rbac.enforcement import apply_entry_visibility, entry_visible
from app.services.rbac.field_gate import gate
from app.services.rbac.resolver import Viewer, get_viewer, require_manage_catalog, viewer_user_id
from app.utils.data_control_utils import log_deleted_record
from app.utils.entity_ref import media_entity_ref_filter


def _patch_cover_focus(entry, payload: dict) -> None:
    """
    Write `cover_image_focus` from a PATCH body, and take it out of the body.

    The focus lives on the `media` supertable and reaches an entry through an
    association proxy, so apply_column_patch - which writes only the detail
    table's own columns - would drop it, and a focal point a PATCH sets
    would never be stored.
    A key that is absent leaves the focus alone; "" or null clears it.
    """
    if "cover_image_focus" not in payload:
        return
    try:
        entry.cover_image_focus = coerce_image_focus(payload.pop("cover_image_focus"))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

# Filter fields that live on `media`, not on the entry's own table.
MEDIA_OWNED_FIELDS = frozenset({"franchise_id", "series_id"})

FRANCHISE_REQUIRED = "Franchise is required."


def _save_body(schema, suffix: str):
    """The Add or Modify request: the type's write schema, plus what the save
    writes beside the entry's columns (EntrySaveExtras)."""
    return create_model(
        f"{schema.__name__}{suffix}", __base__=(schema, EntrySaveExtras)
    )


def make_media_router(spec) -> APIRouter:
    router = APIRouter(prefix=f"/api/{spec.route}", tags=spec.tags)
    not_found = f"{spec.label} entry not found."

    def _get_or_404(db: Session, entry_id: str, viewer):
        # `viewer` is REQUIRED, with no default. It used to default to None,
        # and enforcement.entry_visible returns True for a None viewer - so the
        # four write routes below, which all omitted it, resolved every entry
        # as visible and never called the gate at all. A required argument
        # makes the next write route that forgets a TypeError instead of a
        # silent grant, the same way Phase A deleted the old bare-admin
        # dependency so a missed router became an ImportError.
        #
        # The SPA addresses entries by public_id (/anime/47/...); internal
        # callers still hold UUIDs. One parser decides which this is, and a
        # reference that is neither is a 404, never a 500 - a hand-mangled URL
        # must not reach the database layer.
        try:
            ref = media_entity_ref_filter(spec.model, str(entry_id))
        except ValueError:
            raise HTTPException(status_code=404, detail=not_found)
        entry = db.query(spec.model).filter(ref).first()
        if not entry:
            raise HTTPException(status_code=404, detail=not_found)
        # Same message either way: a hidden entry must be indistinguishable
        # from one that was never there.
        if not entry_visible(db, viewer, spec.owner_type, entry.system_id):
            raise HTTPException(status_code=404, detail=not_found)
        return entry

    def _check_family(db: Session, franchise_id) -> None:
        """
        A franchise named by id must be of this type's family, both ways
        (hierarchy.check_entry_franchise_family). Checked on the payload,
        before anything is applied, so a refusal leaves the entry untouched.
        """
        try:
            check_entry_franchise_family(db, franchise_id, spec.owner_type)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc))

    create_body = _save_body(spec.create_schema, "Save")
    update_body = _save_body(spec.update_schema, "Save")

    def _check_franchise(payload: dict, entry=None) -> None:
        """
        Every media entry belongs to a franchise (R1): an Add or Modify save
        that would leave it with none is a 422. Judged on the result - the
        payload's franchise where it names one, the stored one where it
        does not. Pull, which finds a franchise by the entry's names, does
        not come through here.
        """
        franchise = (
            payload["franchise_id"]
            if "franchise_id" in payload
            else getattr(entry, "franchise_id", None)
        )
        if franchise is None or franchise == "":
            raise HTTPException(status_code=422, detail=FRANCHISE_REQUIRED)

    def _write_extras(db: Session, entry, extras, viewer) -> list:
        """
        What the save carries beside the entry's columns (D5), in order: the
        cover picked before the entry existed, the credits and tags (new
        vocabulary values and typed people and companies created first), the
        cast (new characters, identities and seiyuu created first), the
        待補充 mark - and the content labels LAST, since a label can hide
        the entry from the editor's own mode. Nothing is committed; answers
        the MAL portraits to fetch once the save has.
        """
        attach_saved_image(
            db, viewer, extras.cover_image_id, spec.owner_type, entry.system_id
        )
        write_credits_and_tags(
            db, viewer, spec.owner_type, entry.system_id, extras.credits, extras.tags
        )
        portraits = save_cast(db, viewer, spec.owner_type, entry.system_id, extras.cast)
        write_needs_work_mark(
            db, viewer, spec.owner_type, entry.system_id, extras.needs_work
        )
        if extras.content_labels is not None:
            write_entry_labels(
                db, spec.owner_type, entry.system_id, extras.content_labels
            )
        return portraits

    def _set_plan_flags(db: Session, entry, plan_flags, viewer) -> None:
        for kind, planned in plan_flags:
            set_entry_flag(
                db,
                spec.owner_type,
                entry.system_id,
                bool(planned),
                kind=kind,
                user_id=viewer_user_id(viewer),
            )

    def _check_names(payload: dict, entry=None) -> None:
        """
        Every entry needs at least one name: 422 when the write would leave
        each of the type's name columns (the model's `_name_fields`) blank
        after trimming. Judged on the RESULT - the payload's value where it
        carries a column, the stored one where it does not - so a PATCH that
        does not touch the names of a named entry passes, and one that
        clears one name while filling another passes too. Checked before
        anything is applied, so a refusal leaves the entry and the hierarchy
        untouched (no franchise is resolved or created for a refused write).
        """
        names = names_after_write(spec.model, payload, entry)
        if not any(is_a_name(name) for name in names):
            raise HTTPException(status_code=422, detail=nameless_message(spec.label))

    choices = ENTRY_CHOICES[spec.owner_type]
    personal_keys = frozenset(LIST_FIELDS[spec.owner_type])
    patch_release_dates = release_date_fields(spec.update_schema)

    def _check_choices(db: Session, payload: dict, viewer, entry=None) -> None:
        """
        422 for a fixed-choice value off its list (fixed_choices.py), checked
        on the whole payload - its personal half and the nested keys a
        writer lifts out (h-comic's animation_status) included - before
        anything is applied. Add checks every value sent; Modify only a value
        that differs from the stored one: the entry's own column, or the
        acting user's list row for a personal key. The type's save_check
        runs first, on the same payload.
        """
        if spec.save_check:
            problem = spec.save_check(db, entry, payload)
            if problem:
                raise HTTPException(status_code=422, detail=problem)
        if entry is None:
            check_changed_or_422(choices, payload)
            return
        catalogue = {k: v for k, v in payload.items() if k not in personal_keys}
        personal = {k: v for k, v in payload.items() if k in personal_keys}
        check_changed_or_422(choices, catalogue, stored_on(entry))
        if personal:
            row = list_row(db, acting_user_id(db, viewer), entry.system_id)
            check_changed_or_422(
                choices, personal, stored_list_values(row, spec.owner_type)
            )

    def _parents(entry) -> tuple:
        """The (franchise_id, series_id) an entry holds before a write, so
        the save's derivations rebuild the groups it leaves as well."""
        return (entry.franchise_id, getattr(entry, "series_id", None))

    def _names(entry) -> dict:
        return {k: getattr(entry, col) for k, col in spec.hierarchy_names.items()}

    def _patch_parent_links(db: Session, entry, payload: dict) -> None:
        """
        Write `franchise_id` / `series_id` from a PATCH body, and take them
        out of the body.

        Both live on `media` and reach the entry through association proxies,
        so apply_column_patch would drop them - as it would cover_image_focus
        (_patch_cover_focus) - and a series a PATCH names would never be
        stored. A type without series leaves
        `series_id` in the body for apply_column_patch to ignore. Resolved as
        PUT resolves them, and only when the body names one.

        A PATCH body is not validated, so an id arrives as a string; the
        resolver reads a string as a name, so a UUID string is parsed first.
        A name is handed to the resolver, never written to the entry: the
        media row's columns hold ids only.
        """
        links = [f for f in MEDIA_OWNED_FIELDS if spec.has_series or f != "series_id"]
        present = [f for f in links if f in payload]
        if not present:
            return
        refs = {}
        for field in present:
            value = payload.pop(field)
            if isinstance(value, str):
                try:
                    value = uuid.UUID(value)
                except ValueError:
                    pass
            refs[field] = value
        _resolve_parents(db, entry, refs)

    def _resolve_parents(db: Session, entry, refs: Optional[dict] = None) -> None:
        """
        The entry's franchise, then its series within that franchise
        (hierarchy.py), from `refs` - a PATCH body's franchise_id / series_id
        - over the entry's own. A series of another franchise, or a series
        name the franchise cannot settle, is a 422; rolled back first, so a
        franchise or series the resolution created goes with the refused
        write.
        """
        refs = refs or {}
        franchise_ref = refs.get("franchise_id", entry.franchise_id)
        series_ref = (
            refs.get("series_id", getattr(entry, "series_id", None))
            if spec.has_series
            else None
        )
        try:
            franchise_id, series_id = spec.resolve_hierarchy(
                db, franchise_ref, series_ref, _names(entry)
            )
        except HierarchyError as exc:
            db.rollback()
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        entry.franchise_id = franchise_id
        if spec.has_series:
            entry.series_id = series_id

    def _mark_completed(entry, row) -> None:
        """Finish the entry: the work's catalogue half, and the acting user's
        own row when there is one. Used by /complete; a PATCH that carries
        the progress counter to its total finishes through _write_list."""
        spec.mark_completed(entry)
        if row is not None:
            finish_list_row(row, entry, spec)

    def _write_list(
        db: Session,
        entry,
        personal: dict,
        viewer,
        complete_on_total: bool = False,
        catalog_keys=(),
    ) -> list:
        """Apply the personal half of a payload to the acting user's row.

        Called for every write, including one with an
        empty personal half: a brand-new entry needs its default-status row to
        exist so the detail page has something to read and to edit.

        `complete_on_total` is the tracker's rule (write_list_payload), and
        only patch asks for it here. When it finishes the row, this is a
        catalogue write, so the work's catalogue half runs too - which
        PUT /api/me/list never does.

        The status these endpoints carry never stamps completed_at: they are
        the admin edit form's save (Modify, and Add's create), and saving a
        form is not finishing something. A finish is dated by the tracker's
        routes - /complete and PUT /api/me/list - and by a finish by count.

        `catalog_keys` are the catalogue keys the write carried: a total the
        write lowers below the acting user's own progress is refused (422),
        as progress sent above a total is. Rolled back before raising, as
        _check_write is.

        Returns the ids of the rows whose status the payload sent - the row
        written, when the personal half carries the status - for
        run_save_derivations: a status sent wins over the count.
        """
        user_id = acting_user_id(db, viewer)
        if user_id is None:
            return []
        before = list_row(db, user_id, entry.system_id)
        status_before = before.status if before is not None else None
        row = ensure_list_row(db, user_id, entry.system_id, spec.owner_type)
        try:
            finished = write_list_payload(
                row,
                entry,
                personal,
                spec,
                complete_on_total=complete_on_total,
                stamp_status=False,
                catalog_keys=catalog_keys,
            )
        except CountRefused as exc:
            db.rollback()
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        if finished:
            spec.mark_completed(entry)
        if row.status != status_before:
            _recount_seasonal(db, user_id)
        return [row.system_id] if STATUS_FIELD[spec.owner_type] in personal else []

    def _recount_seasonal(db: Session, user_id) -> None:
        """An anime list row's status changed: recount that person's
        seasonal counts. Only a list change recounts - a save that moves the
        anime's season, date or airing type alone does not."""
        if spec.owner_type == "anime":
            db.flush()
            recount_user_seasonal(db, user_id)

    def _finish(db: Session, entry, viewer=None):
        user_id = acting_user_id(db, viewer)
        attach_list_fields(db, spec.owner_type, entry, user_id)
        attach_unit_ratings(db, spec.owner_type, entry, user_id)
        attach_plan_flag(db, spec.owner_type, entry, user_id=viewer_user_id(viewer))
        attach_link_fields(db, spec.owner_type, entry, viewer)
        attach_sources(db, spec.owner_type, entry, viewer)
        # What restricts this entry, shown rather than enforced - the
        # enforcing is done in SQL before we get here, by
        # services.rbac.enforcement, so anything attached now is already
        # something this session may see.
        attach_content_labels(db, entry)
        # A game copy is a purchase record, so the relationship holds every
        # account's rows and the response must not. No-op for every other type.
        attach_own_copies(db, spec.owner_type, entry, user_id)
        # An h-comic's animation status is derived from its hentai
        # adaptations at read time. No-op for every other type.
        attach_animation_status(db, spec.owner_type, entry)
        # The viewer's own highlight group order, read per viewer. No-op for
        # every type but h-comic and h-game.
        attach_group_orders(db, spec.owner_type, entry, viewer_user_id(viewer))
        return entry

    def _read_gates(viewer, payload):
        """The access mode's field groups."""
        return gate(viewer, spec.owner_type, payload, spec.response_schema)

    def _pop_nested(payload: dict) -> dict:
        """Lift nested collections out of the payload; they are not columns."""
        if not spec.nested_collections:
            return {}
        return {
            key: payload.pop(key)
            for key in list(spec.nested_collections)
            if key in payload
        }

    def _write_nested(db: Session, entry, nested: dict, viewer=None) -> None:
        # The viewer travels with the write: a whole-set replace must not
        # delete rows the writer's own permissions hid from the form they
        # filled in. See services.domain.sources.replace_sources.
        for key, value in nested.items():
            spec.nested_collections[key](db, entry, value, viewer)

    def _derive(db: Session, entry) -> None:
        if spec.progress_hook:
            spec.progress_hook(db, entry)

    def _check_counts(payload: dict, nested: dict) -> None:
        """Below 0 and external ratings past their limits on PATCH, whose
        body is a raw dict that no schema checked: the catalogue keys, and
        for counts each item of a nested list (a book's units). The personal
        half is write_list_payload's to check."""
        problem = below_zero_problem(payload)
        for items in nested.values():
            for item in items or []:
                if problem is None and isinstance(item, dict):
                    problem = below_zero_problem(item)
        if problem:
            raise HTTPException(status_code=422, detail=problem)
        # External ratings and ranks, as the write schemas hold them.
        try:
            normalize_patch_ratings(payload)
        except RatingRefused as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    def _check_write(db: Session, entry, nested: dict) -> None:
        # Rolled back before raising, so a refused write leaves nothing
        # behind even on a session that outlives the request.
        if not spec.write_check:
            return
        problem = spec.write_check(db, entry, nested.keys())
        if problem:
            db.rollback()
            raise HTTPException(status_code=422, detail=problem)

    # ------------------------------------------------------------------
    # Public read
    # ------------------------------------------------------------------
    @router.get("/", response_model=List[spec.response_schema], summary=f"Get All {spec.label}")
    def list_entries(
        request: Request,
        search_query: Optional[str] = None,
        limit: int = Query(default=500, ge=1, le=2000),
        offset: int = Query(default=0, ge=0),
        db: Session = Depends(get_db),
        viewer: Viewer = Depends(get_viewer),
    ):
        query = apply_entry_visibility(
            db.query(spec.model), spec.model, spec.owner_type, db, viewer
        )
        # Only preload keys that are real ORM relationships (e.g. book's
        # "units"). "sources" has no relationship - media_source rows carry no
        # FK to the entry - and is populated separately by attach_sources().
        for name in (spec.nested_collections or {}):
            if name in spec.model.__mapper__.relationships:
                query = query.options(selectinload(getattr(spec.model, name)))
        # The viewer's personal columns live on user_media_list, so a filter
        # naming one has to go through an OUTER join rather than resolving
        # against the model.
        user_id = acting_user_id(db, viewer)
        personal = set(LIST_FIELDS[spec.owner_type])
        query = join_list(query, spec.model, user_id)
        columns = spec.model.__table__.columns
        joined_media = False
        for field in spec.list_filters:
            raw = request.query_params.get(field)
            if raw is None:
                continue
            if field in personal:
                if user_id is None:
                    # Nobody is asking, so nobody's list can match. Without
                    # this the reference to UserMediaList below is unjoined -
                    # join_list is a no-op for a None user - and SQLAlchemy
                    # turns it into an implicit CROSS JOIN that matches rows
                    # from EVERY account. A guest filtering by status would
                    # then read the whole installation's lists at once.
                    query = query.filter(false())
                    continue
                if field == STATUS_FIELD[spec.owner_type]:
                    # An entry with no list row reads as the type's default, so
                    # filtering ON that default must also return the rows that
                    # have no row at all - the OUTER join's NULL side.
                    condition = UserMediaList.status == raw
                    if raw == DEFAULT_STATUS[spec.owner_type]:
                        condition = or_(condition, UserMediaList.status.is_(None))
                    query = query.filter(condition)
                else:
                    query = query.filter(getattr(UserMediaList, field) == raw)
                continue
            if field in MEDIA_OWNED_FIELDS:
                # These live on `media` now, and an association proxy cannot
                # be used as a column expression - the filter has to go
                # through the joined row.
                if not joined_media:
                    query = query.join(spec.model.media_row)
                    joined_media = True
                query = query.filter(getattr(Media, field) == raw)
                continue
            value = raw.lower() in ("true", "1", "yes") if isinstance(columns[field].type, Boolean) else raw
            query = query.filter(getattr(spec.model, field) == value)
        if spec.extra_filters:
            query = spec.extra_filters(query, request.query_params, user_id)
        if search_query and spec.search_fields:
            q = f"%{search_query}%"
            query = query.filter(or_(*[getattr(spec.model, f).ilike(q) for f in spec.search_fields]))
        entries = query.order_by(spec.model.created_at.desc()).limit(limit).offset(offset).all()
        attach_entry_list_fields(db, spec.owner_type, entries, viewer)
        return _read_gates(viewer, entries)

    @router.get("/{entry_id}", response_model=spec.response_schema, summary=f"Get {spec.label} by ID")
    def get_one(
        entry_id: str,
        db: Session = Depends(get_db),
        viewer: Viewer = Depends(get_viewer),
    ):
        entry = _get_or_404(db, entry_id, viewer)
        return _read_gates(viewer, _finish(db, entry, viewer))

    @router.post("/name-matches", response_model=List[NameMatch],
                 summary=f"{spec.label} Entries Sharing a Name")
    def name_matches(
        payload: NameMatchRequest,
        db: Session = Depends(get_db),
        admin: Viewer = Depends(require_manage_catalog),
        viewer: Viewer = Depends(get_viewer),
    ):
        # The Add and Modify pages' duplicate warning: read-only, refuses
        # nothing, and compares names alone (duplicates.find_name_matches).
        return find_name_matches(
            db, spec.model, spec.owner_type, payload.names, viewer,
            exclude_id=payload.exclude_id,
        )

    # ------------------------------------------------------------------
    # Protected write (admin only)
    # ------------------------------------------------------------------
    @router.post("/", response_model=spec.response_schema, status_code=201, summary=f"Create {spec.label}")
    async def create(
        data: create_body,
        background_tasks: BackgroundTasks,
        db: Session = Depends(get_db),
        admin: Viewer = Depends(require_manage_catalog),
        viewer: Viewer = Depends(get_viewer),
    ):
        """
        Add: the whole form in one request and one commit (D5) - the media
        entry, its nested lists, credits and tags, cover, cast, entry flags,
        the editor's list row and the content labels, last. Any refusal
        leaves nothing saved. Nothing is fetched: Autofill is the page's
        next step.
        """
        columns, extras = take_extras(data, EntrySaveExtras)
        payload, plan_flags = pop_plan_flag(spec.owner_type, columns)
        _check_choices(db, payload, viewer)
        nested = _pop_nested(payload)
        payload, personal = split_list_payload(spec.owner_type, payload)
        _check_counts(payload, nested)
        _check_names(payload)
        _check_franchise(payload)
        _check_family(db, payload.get("franchise_id"))
        entry = spec.model(**payload)
        entry.system_id = uuid.uuid4()
        _resolve_parents(db, entry)
        db.add(entry)
        if nested or spec.progress_hook:
            db.flush()
        _write_nested(db, entry, nested, viewer)
        _derive(db, entry)
        _check_write(db, entry, nested)
        # The list row's FK points at `media`, and that row is written by
        # the entry's write path as part of the flush.
        db.flush()
        if spec.create_hook:
            spec.create_hook(db, entry, viewer)
        sent = _write_list(db, entry, personal, viewer, catalog_keys=[*payload, *nested])
        run_save_derivations(db, spec.owner_type, entry, status_sent=sent)
        _set_plan_flags(db, entry, plan_flags, viewer)
        portraits = _write_extras(db, entry, extras, viewer)
        db.commit()
        db.refresh(entry)
        background_tasks.add_task(download_new_portraits, portraits)
        return _finish(db, entry, viewer)

    @router.put("/{entry_id}", response_model=spec.response_schema, summary=f"Update {spec.label}")
    async def update(
        entry_id: str,
        data: update_body,
        background_tasks: BackgroundTasks,
        db: Session = Depends(get_db),
        admin: Viewer = Depends(require_manage_catalog),
        viewer: Viewer = Depends(get_viewer),
    ):
        """
        Modify's Save: the whole record in one request and one commit (D5),
        with the same checks as a partial update - counts, dates, names,
        fixed choices - and the franchise every media entry needs. Credits,
        tags, cast, the 待補充 mark and the content labels (last) ride in
        the same request; any refusal leaves nothing saved.
        """
        entry = _get_or_404(db, entry_id, viewer)
        parents_before = _parents(entry)
        columns, extras = take_extras(data, EntrySaveExtras, exclude_unset=True)
        payload, plan_flags = pop_plan_flag(spec.owner_type, columns)
        _check_choices(db, payload, viewer, entry)
        nested = _pop_nested(payload)
        payload, personal = split_list_payload(spec.owner_type, payload)
        _check_counts(payload, nested)
        _check_names(payload, entry)
        _check_franchise(payload, entry)
        _check_family(db, payload.get("franchise_id"))
        for key, value in payload.items():
            setattr(entry, key, value)
        _write_nested(db, entry, nested, viewer)
        _derive(db, entry)
        _check_write(db, entry, nested)
        _set_plan_flags(db, entry, plan_flags, viewer)

        sent = _write_list(db, entry, personal, viewer, catalog_keys=[*payload, *nested])
        _resolve_parents(db, entry)
        run_save_derivations(db, spec.owner_type, entry, [parents_before], sent)
        # A value typed into a field marked Does not exist clears the mark.
        clear_filled_marks(db, spec.owner_type, entry)
        portraits = _write_extras(db, entry, extras, viewer)
        entry.updated_at = get_taipei_now()
        db.commit()
        db.refresh(entry)
        background_tasks.add_task(download_new_portraits, portraits)
        return _finish(db, entry, viewer)

    @router.patch("/{entry_id}", response_model=spec.response_schema, summary=f"Patch {spec.label}")
    async def patch(
        entry_id: str,
        payload: dict = Body(...),
        db: Session = Depends(get_db),
        admin: Viewer = Depends(require_manage_catalog),
        viewer: Viewer = Depends(get_viewer),
    ):
        entry = _get_or_404(db, entry_id, viewer)
        parents_before = _parents(entry)
        payload, plan_flags = pop_plan_flag(spec.owner_type, payload)
        # The tracker's save: each field it carries is checked as Modify
        # checks it - its dates as the write schema would, its fixed choices
        # against the stored values. A field it does not carry is not.
        coerce_patch_dates(payload, patch_release_dates)
        _check_choices(db, payload, viewer, entry)
        nested = _pop_nested(payload)
        payload, personal = split_list_payload(spec.owner_type, payload)
        _check_counts(payload, nested)
        _check_names(payload, entry)
        _check_family(db, payload.get("franchise_id"))
        # A PATCH that names the franchise may not clear it; one that does
        # not leaves the stored one alone.
        if "franchise_id" in payload:
            _check_franchise(payload, entry)
        _patch_cover_focus(entry, payload)
        _patch_parent_links(db, entry, payload)
        apply_column_patch(entry, payload)
        _write_nested(db, entry, nested, viewer)
        _derive(db, entry)
        _check_write(db, entry, nested)
        _set_plan_flags(db, entry, plan_flags, viewer)

        sent = _write_list(
            db,
            entry,
            personal,
            viewer,
            complete_on_total=True,
            catalog_keys=[*payload, *nested],
        )
        run_save_derivations(db, spec.owner_type, entry, [parents_before], sent)
        clear_filled_marks(db, spec.owner_type, entry)
        entry.updated_at = get_taipei_now()
        db.commit()
        db.refresh(entry)
        return _finish(db, entry, viewer)

    @router.post("/{entry_id}/complete", response_model=spec.response_schema,
                 summary=f"Mark {spec.label} Entry as Completed")
    def complete(
        entry_id: str,
        db: Session = Depends(get_db),
        admin: Viewer = Depends(require_manage_catalog),
        viewer: Viewer = Depends(get_viewer),
    ):
        entry = _get_or_404(db, entry_id, viewer)
        # Finishing something is one person's fact: it lands on the acting
        # user's row, and the shared entry keeps only what mark_completed
        # said about the work itself.
        #
        # `viewer`, not None. This passed None until 2026-09-10, which resolved
        # through the old fallback to the lowest-username admin - so with two
        # admins, one pressing Complete wrote to the other's list.
        user_id = acting_user_id(db, viewer)
        row = (
            ensure_list_row(db, user_id, entry.system_id, spec.owner_type)
            if user_id is not None
            else None
        )
        status_before = row.status if row is not None else None
        _mark_completed(entry, row)
        if row is not None and row.status != status_before:
            _recount_seasonal(db, user_id)
        entry.updated_at = get_taipei_now()
        db.commit()
        db.refresh(entry)
        # `viewer` for the same reason the write above takes it: the response
        # echoes back the caller's own row, not the first admin's.
        return _finish(db, entry, viewer)

    @router.post("/{entry_id}/merge", summary=f"Merge Another {spec.label} Into This One")
    def merge(
        entry_id: str,
        payload: MergeRequest,
        db: Session = Depends(get_db),
        admin: Viewer = Depends(require_manage_catalog),
    ):
        """
        Merge media entry `source_id` into this one and delete it: the fix
        for a duplicate. Only two media entries of one type merge. What
        moves is app/services/domain/record_merge.py (merge_media_entries).
        400 into itself; 404 either missing or hidden from the editor; 422
        a media entry of another type.
        """
        keep = _get_or_404(db, entry_id, admin)
        if keep.system_id == payload.source_id:
            raise HTTPException(
                status_code=400, detail="Cannot merge a media entry into itself."
            )
        source = db.get(Media, payload.source_id)
        if source is None or not entry_visible(
            db, admin, source.media_type, source.system_id
        ):
            raise HTTPException(status_code=404, detail=not_found)
        if source.media_type != spec.owner_type:
            raise HTTPException(
                status_code=422,
                detail="Only two media entries of one type merge.",
            )
        drop = db.get(spec.model, payload.source_id)
        keep_id = keep.system_id
        merge_media_entries(db, spec.model, spec.owner_type, spec.label, keep, drop)
        return {"status": "success", "system_id": str(keep_id)}

    @router.delete("/{entry_id}", summary=f"Delete {spec.label}")
    def delete(
        entry_id: str,
        db: Session = Depends(get_db),
        admin: Viewer = Depends(require_manage_catalog),
    ):
        entry = _get_or_404(db, entry_id, admin)
        # The resolved row's own UUID, never entry_id: that is the raw URL
        # segment and may be a public_id, which would build a storage key no
        # file matches and orphan the cover silently. Its attachments go, the
        # images and files only while nothing else uses them.
        released = release_media_entry_images(
            db, spec.owner_type, entry.system_id, entry.cover_image_file
        )
        log_deleted_record(db, entry, spec.label)
        # plan_next, media_relation, character_casting (and its voices),
        # media_credit, media_tag and media_source need no cleanup call: each
        # has a foreign key that cascades from the media row, which the
        # entry's own AFTER DELETE trigger removes.
        db.delete(entry)
        db.commit()
        released.delete()
        return {"status": "success", "message": f"{spec.label} entry deleted successfully."}

    return router
