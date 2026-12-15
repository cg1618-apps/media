"""
routers/data_control.py - the admin Data Control actions.

Fill / Replace routes are generated from the pipeline registry
(app/services/pipelines/specs.py), one literal route per media type, so a new
type gets its endpoints by being added there. Pull takes an area from
app/services/pipelines/areas.py. Backup, Calculate and Check are single
actions and stay hand-written below.
"""

import asyncio
import json
import logging
from contextlib import contextmanager
from typing import Callable, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session
from starlette.background import BackgroundTask

from app.database import SessionLocal
from app.dependencies import get_db
from app.schemas.review import (
    AloneGroupKind,
    AloneGroupReviewed,
    AloneGroupsReport,
    MusicReviewRow,
)
from app.services.calculation import (
    bulk_check_cover_image,
    bulk_delete_orphaned_cover_images,
    bulk_download_missing_covers,
    bulk_set_cover_image_fields,
    run_calculate_all,
)
from app.services.domain import find_all_duplicates
from app.services.domain.alone_groups import (
    GroupNotFound,
    NotAlone,
    find_alone_groups,
    mark_alone_group_reviewed,
)
from app.services.domain.company_checks import find_companies_without_igdb_link
from app.services.domain.completeness import (
    LIST_TIERS,
    entry_tier_row,
    find_entries_by_tier,
)
from app.services.domain.count_checks import (
    find_book_totals_over,
    find_progress_above_total,
)
from app.services.domain.game_price_checks import (
    find_bought_copies_without_list_price,
    find_free_games_with_list_price,
    zero_free_games_list_price,
)
from app.services.domain.mal_unmatched import (
    UnmatchedNameConflict,
    UnmatchedNameNotFound,
    create_from,
    find_mal_names_not_matched,
    link_to_existing,
)
from app.services.domain.music_review import find_flagged_music
from app.services.domain.note_section_marks import (
    clear_marks,
    find_marked_sections_with_rows,
)
from app.services.domain.off_list_values import find_values_not_on_list
from app.services.domain.order_checks import find_order_steps_beyond_total
from app.services.domain.relation_checks import (
    find_relations_breaking_pair_rules,
    find_sequels_not_linked,
)
from app.services.domain.seasonal import (
    find_orphan_seasonal_rows,
    remove_orphan_seasonal_rows,
)
from app.services.domain.structure_checks import (
    find_empty_groups,
    find_franchises_without_type,
    find_without_franchise,
)
from app.services.domain.uncast_characters import (
    find_uncast_characters,
    remove_uncast_characters,
)
from app.services.domain.unknown_totals import find_entries_without_known_total
from app.services.pipelines import fill, replace
from app.services.pipelines.areas import AREAS, UnknownArea, area_tabs, is_gated
from app.services.pipelines.backup import start_backup
from app.services.pipelines.clean import CleanAborted, apply_clean, scan_orphans
from app.services.pipelines.pull import start_pull
from app.services.pipelines.runner import StreamLock, hold_lock, then_calculate
from app.services.pipelines.specs import PIPELINES
from app.services.pipelines.worker import (
    AlreadyRunning,
    Emit,
    claim_pipeline,
    refuse_while_sheet_busy,
)
from app.services.rbac.gated_types import unseeable_gated_types, visible_gated_types
from app.services.rbac.permissions import PERM_ADMIN_AUTHZ
from app.services.rbac.resolver import Viewer, require_manage_pipelines
from app.services.review_summary import (
    UnknownLogic,
    review_counts,
    run_calculate_and_review,
)
from app.utils.data_control_utils import log_data_control, outcome_status
from app.utils.media_resolver import MEDIA_TABLES

logger = logging.getLogger(__name__)


class DownloadCoversBody(BaseModel):
    system_ids: Optional[list[str]] = None


class RemoveUncastCharactersBody(BaseModel):
    system_ids: list[UUID]


class SeasonalRowKey(BaseModel):
    user_id: UUID
    seasonal: str


class RemoveOrphanSeasonalRowsBody(BaseModel):
    rows: list[SeasonalRowKey]


class ZeroFreeGamesListPriceBody(BaseModel):
    system_ids: list[UUID]


class NoteSectionMarkKey(BaseModel):
    system_id: UUID
    section: str


class ClearNoteSectionMarksBody(BaseModel):
    rows: list[NoteSectionMarkKey]


class LinkMalNameBody(BaseModel):
    target_id: UUID


router = APIRouter(
    prefix="/api/data-control",
    tags=["Data Control Pipelines"],
    # ONE gate: the ROLE. `manage.pipelines` answers "may this account run
    # pipelines", and nothing asks which access mode it is sitting in.
    #
    # There used to be a second gate requiring an unscoped mode (Decision 14),
    # on the grounds that a narrowed session would write a PARTIAL sheet over
    # the complete one. No pipeline is viewer-aware, so it never could:
    # execute_backup reads every row of each tab (SheetTab.rows), runner.py reads
    # db.query(spec.model).all(), and calculation.py says outright that
    # Calculate "is a pipeline with no viewer". entry_visible and
    # hidden_label_ids are called only from the entry routers. The gate
    # refused requests without changing a byte of output.
    #
    # ROUTER level, not per handler: most of this router's routes are
    # registered in a loop over PIPELINES rather than declared, so a
    # per-handler gate would miss them silently - which is exactly how the
    # Replace-one oracle survived a year.
    dependencies=[
        Depends(require_manage_pipelines),
    ],
)


def _stream(generator, background=None) -> StreamingResponse:
    return StreamingResponse(generator, media_type="text/event-stream", background=background)


def _claim_pipeline():
    """The pipeline lock (worker.claim_pipeline), or the 409 its refusal is."""
    try:
        return claim_pipeline()
    except AlreadyRunning as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@contextmanager
def pipeline_run():
    """
    Hold the pipeline lock for a request that runs to its end inside it -
    Calculate All, and Calculate & Review: 409 "already running" while a
    Fill, Replace, Calculate, Pull or Backup runs.
    """
    held = _claim_pipeline()
    try:
        yield
    finally:
        held.release()


def _locked_stream(start, then=None) -> StreamingResponse:
    """
    Claim the pipeline lock - a refusal is a 409 before the stream begins -
    then stream `start()`'s events under it. `then(events, lock)` wraps the
    events when the run hands its lock on (then_calculate); by default the
    lock is released when the stream ends.
    """
    lock = StreamLock(_claim_pipeline())
    try:
        events = start()
    except BaseException:
        lock.release()
        raise
    wrapped = then(events, lock) if then else hold_lock(events, lock)
    return _stream(wrapped, background=BackgroundTask(lock.release))


def _then_calculate(events, lock):
    return then_calculate(events, lock, SessionLocal)


def _json(result: dict) -> JSONResponse:
    """A pipeline reports failure as a status dict; map it to the HTTP error
    it names (404 for a missing entry, 400 for a bad request) instead of 200."""
    if result.get("status") == "error":
        raise HTTPException(
            status_code=result.get("status_code", 400), detail=result.get("message")
        )
    return JSONResponse(content=result)


def _attr(module, prefix: str, key: str):
    return getattr(module, f"{prefix}{key.replace('-', '_')}")


# ---------------------------------------------------------------------------
# Fill / Replace / Pull per media type
# ---------------------------------------------------------------------------

# Literal routes come first so "/fill/all" and "/pull" can never be caught by
# a parameterised sibling declared below.


@router.post("/fill/all", summary="Fill every type, then Calculate All and Backup (SSE)")
async def trigger_fill_all(request: Request, db: Session = Depends(get_db)):
    return _locked_stream(lambda: fill.execute_fill_all(db, request, action_type="Manual"))


@router.post("/replace/all", summary="Replace every type, then Calculate All and Backup (SSE)")
async def trigger_replace_all(request: Request, db: Session = Depends(get_db)):
    return _locked_stream(lambda: replace.execute_replace_all(db, request, action_type="Manual"))


def _register_fill_route(spec) -> None:
    key, label = spec.key, spec.label
    run_fill = _attr(fill, "execute_fill_", key)

    @router.post(f"/fill/{key}", summary=f"Fill {label} (SSE)", name=f"fill_{key}")
    async def trigger_fill(request: Request, db: Session = Depends(get_db)):
        return _locked_stream(
            lambda: run_fill(db, request, action_type="Manual", log_action=True),
            then=_then_calculate,
        )


def _register_replace_routes(spec) -> None:
    key, label = spec.key, spec.label
    run_single = _attr(replace, "execute_replace_single_", key)

    if spec.replace_select is not None:
        run_bulk = _attr(replace, "execute_replace_", key)

        @router.post(f"/replace/{key}", summary=f"Replace {label} (SSE)", name=f"replace_{key}")
        async def trigger_replace(request: Request, db: Session = Depends(get_db)):
            return _locked_stream(
                lambda: run_bulk(db, request, action_type="Manual", log_action=True),
                then=_then_calculate,
            )

    @router.post(
        f"/replace/{key}/{{entry_id}}",
        summary=f"Replace one {label} entry",
        name=f"replace_single_{key}",
    )
    async def trigger_replace_single(entry_id: str, db: Session = Depends(get_db)):
        return _json(await run_single(db, entry_id, action_type="Manual", log_action=False))


for _spec in PIPELINES.values():
    _register_fill_route(_spec)
    # A fill_only type (Studio, both Persons, Character) has no Replace, bulk or single - see
    # PipelineSpec.fill_only.
    if not _spec.fill_only:
        _register_replace_routes(_spec)


# ---------------------------------------------------------------------------
# Backup / Pull
# ---------------------------------------------------------------------------


# Production sits behind a Cloudflare Tunnel, which answers 524 to a request
# that sends nothing for ~100 s. A tab paused on a Sheets 429 waits 60-120 s,
# so the stream says something well inside that window even when the run has
# nothing new to report.
STREAM_KEEPALIVE_SECONDS = 15.0


def _relay(start: Callable[[Emit], object]) -> StreamingResponse:
    """
    Start a worker-run pipeline and relay what it emits as SSE, until an event
    whose status is not `processing`.

    `start(emit)` claims and starts the run; a refusal (AlreadyRunning) is a
    409 and an UnknownArea a 400, both before the stream begins. Once started,
    the run finishes whether or not anyone is still listening.
    """
    loop = asyncio.get_running_loop()
    events: asyncio.Queue = asyncio.Queue()

    def emit(event: dict) -> None:
        # Never raise into the worker: a closed loop (the server shutting
        # down) means nobody is listening, not that the run failed.
        try:
            loop.call_soon_threadsafe(events.put_nowait, event)
        except RuntimeError:
            pass

    try:
        start(emit)
    except AlreadyRunning as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except UnknownArea as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    async def relay():
        while True:
            try:
                event = await asyncio.wait_for(events.get(), STREAM_KEEPALIVE_SECONDS)
            except asyncio.TimeoutError:
                yield ": keepalive\n\n"
                continue
            yield f"data: {json.dumps(event)}\n\n"
            if event["status"] != "processing":
                return

    return _stream(relay())


@router.post("/backup", summary="Back up every table to Google Sheets (SSE)")
async def trigger_backup_all():
    """
    Starts the Backup on a worker of its own and relays its progress as SSE.

    409 while another Backup, a Pull, or a Fill, Replace or Calculate runs.
    Once started, the Backup finishes
    and logs its row whether or not anyone is still listening - see
    start_backup.
    """
    return _relay(lambda emit: start_backup(SessionLocal, emit, action_type="Manual"))


def _pull(viewer: Viewer, area: Optional[str] = None) -> StreamingResponse:
    # The router-level gate already established manage.pipelines; this reads
    # the same viewer to decide whether the authorization tabs restore
    # too. See AUTHZ_TABS in tabs.py for why they are separate.
    return _relay(
        lambda emit: start_pull(
            SessionLocal,
            emit,
            area=area,
            action_type="Manual",
            may_restore_authz=viewer.has(PERM_ADMIN_AUTHZ),
        )
    )


@router.post("/pull", summary="Restore every tab from Google Sheets (SSE)")
async def trigger_pull_all(viewer: Viewer = Depends(require_manage_pipelines)):
    """
    Starts Pull All on a worker of its own and relays its progress as SSE; the
    last event is Pull All's result. 409 while another Pull, a Backup, or a
    Fill, Replace or Calculate runs.
    """
    return _pull(viewer)


def _offered_areas(db: Session, viewer: Viewer) -> list:
    """The areas this session may pull: a gated type's only when the session
    may see that type, so a session that cannot is not told it exists."""
    visible = set(visible_gated_types(db, viewer))
    return [
        area for area in AREAS.values()
        if not is_gated(area) or area.media_type in visible
    ]


@router.get("/pull/areas", summary="The areas a Pull can restore on its own")
def list_pull_areas(
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(require_manage_pipelines),
):
    """[{key, label, tabs}], in the order the admin page offers them."""
    return [
        {"key": area.key, "label": area.label, "tabs": area_tabs(area)}
        for area in _offered_areas(db, viewer)
    ]


@router.post("/pull/areas/{area}", summary="Restore one area of the sheet (SSE)")
async def trigger_pull_area(
    area: str,
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(require_manage_pipelines),
):
    """
    Starts an area Pull (pipelines/areas.py) and relays it as SSE, the way
    Pull All is. 400 for an area that does not exist - a gated type's area
    included, for a session that may not see that type.
    """
    if area not in {offered.key for offered in _offered_areas(db, viewer)}:
        raise HTTPException(status_code=400, detail=f"Unknown pull area: {area}")
    return _pull(viewer, area)


# ---------------------------------------------------------------------------
# Clean (find rows the sheet has forgotten, then delete the ones an admin ticks)
# ---------------------------------------------------------------------------


class CleanItem(BaseModel):
    tab: str
    system_id: str


class CleanApplyBody(BaseModel):
    items: list[CleanItem]


@router.get("/clean/scan", summary="Find local rows the sheet no longer mentions")
def clean_scan(
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(require_manage_pipelines),
):
    """
    Read-only, and logs nothing - like check/duplicates.

    Both Clean routes are gated on `manage.pipelines` and nothing else. The
    report leaves out a media entry of a gated type the session may not see,
    as every Calculate & Fix pop-up does; apply re-scans unfiltered, since no
    action is limited by the access mode.
    """
    try:
        return JSONResponse(content=scan_orphans(db, viewer))
    except CleanAborted as exc:
        # 503, not 500: the request was fine, the sheet is unavailable or
        # untrustworthy, and retrying later is the right advice.
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.post("/clean/apply", summary="Delete the ticked orphans, after a re-scan")
def clean_apply(body: CleanApplyBody, db: Session = Depends(get_db)):
    """
    Delete the ticked rows, minus any the re-scan no longer calls orphaned.

    The re-scan is why this takes an explicit list of ids rather than a
    dry_run flag: the destructive call names exactly what it intends to remove,
    and the server independently re-derives whether each one still qualifies.

    409, deleting nothing, while a Pull or a Backup runs.
    """
    try:
        refuse_while_sheet_busy()
    except AlreadyRunning as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    try:
        return JSONResponse(
            content=apply_clean(db, [item.model_dump() for item in body.items])
        )
    except CleanAborted as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


# ---------------------------------------------------------------------------
# Calculate / Check
# ---------------------------------------------------------------------------


def _failed_step(exc: Exception) -> HTTPException:
    """A failed Calculate step as the 500 the page shows: "<step>: <error>",
    as the run's log row reads."""
    step = getattr(exc, "failed_step", None)
    if step is None:
        raise exc
    return HTTPException(status_code=500, detail=f"{step}: {exc}")


@router.post("/calculate/all")
def trigger_calculate_all(
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(require_manage_pipelines),
):
    # Every step runs over the whole database, whoever pressed the button.
    with pipeline_run():
        try:
            return JSONResponse(content=run_calculate_all(db))
        except Exception as exc:
            raise _failed_step(exc) from exc


@router.post("/calculate/review", summary="Calculate & Review")
def trigger_calculate_and_review(
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(require_manage_pipelines),
):
    """
    Calculate All's work steps, then every Calculate & Fix run and check
    list-only: `{status, counts: {logic: {name: n}}}` for the Review summary,
    each count leaving out what that logic's pop-up leaves out for this
    session. One log row, the counts in its Details. 409 while another
    pipeline, a Pull or a Backup runs, as Calculate All.
    """
    with pipeline_run():
        try:
            return JSONResponse(content=run_calculate_and_review(db, viewer))
        except Exception as exc:
            raise _failed_step(exc) from exc


@router.get("/check/review-counts", summary="Calculate & Review's counts, again")
def check_review_counts(
    logic: Optional[list[str]] = Query(None),
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(require_manage_pipelines),
):
    """
    The Review summary's counts without the work steps - every logic's, or
    each `logic` named: what the summary asks once a logic's pop-up closes.
    Read-only, logs nothing, takes no lock.
    """
    try:
        return JSONResponse(content=review_counts(db, viewer, logic))
    except UnknownLogic as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


def _logged_cover_action(
    db: Session, name: str, run: Callable[[], dict], log_fields: Callable[[dict], dict]
) -> JSONResponse:
    """
    Run one of the Check & Download Covers buttons and write its Data Control
    row: Success (or the outcome `log_fields` names) with its counts, or
    Failed with the error before the exception goes on.
    """
    try:
        result = run()
    except Exception as exc:
        db.rollback()
        log_data_control(
            db, "Calculate", name, "Manual", "Failed", error_message=str(exc)
        )
        raise
    fields = {"status": "Success", **log_fields(result)}
    log_data_control(db, "Calculate", name, "Manual", **fields)
    return JSONResponse(content=result)


@router.get("/calculate/check-cover-image")
def trigger_check_cover_image(
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(require_manage_pipelines),
    entry_type: Optional[str] = Query(None),
):
    # A gated type the session may not see is left out of the lists and
    # the count checked (bulk_check_cover_image).
    return _logged_cover_action(
        db,
        "Check Cover Images",
        lambda: bulk_check_cover_image(db, entry_type=entry_type, viewer=viewer),
        lambda r: {
            "details_json": json.dumps(
                {
                    "total_checked": r["total_checked"],
                    "missing_count": r["missing_count"],
                    "should_use_count": r["should_use_count"],
                    "orphaned_count": r["orphaned_count"],
                }
            )
        },
    )


@router.delete("/calculate/delete-orphaned-covers")
def trigger_delete_orphaned_covers(db: Session = Depends(get_db)):
    return _logged_cover_action(
        db,
        "Delete Orphaned Covers",
        lambda: bulk_delete_orphaned_cover_images(db),
        lambda r: {"rows_deleted": r["deleted_count"]},
    )


@router.post("/calculate/set-cover-image-fields")
def trigger_set_cover_image_fields(db: Session = Depends(get_db)):
    return _logged_cover_action(
        db,
        "Set Cover Image Fields",
        lambda: bulk_set_cover_image_fields(db),
        lambda r: {"rows_updated": r["updated_count"]},
    )


@router.post("/calculate/download-missing-covers")
def trigger_download_missing_covers(
    body: DownloadCoversBody = DownloadCoversBody(), db: Session = Depends(get_db)
):
    return _logged_cover_action(
        db,
        "Download Missing Covers",
        lambda: bulk_download_missing_covers(db, system_ids=body.system_ids),
        lambda r: {
            # Media entries a used-up rate limit left unfetched make the run
            # Partial, as they make a Fill Partial.
            "status": (
                "Partial"
                if r["skipped_rate_limit"] and not r["failed"]
                else outcome_status(r["downloaded"], len(r["failed"]))
            ),
            "rows_updated": r["downloaded"],
            "rows_failed": len(r["failed"]),
            "details_json": json.dumps(
                {
                    "total": r["total"],
                    "skipped_uploads": r["skipped_uploads"],
                    "skipped_no_source": r["skipped_no_source"],
                    "skipped_rate_limit": r["skipped_rate_limit"],
                    "failed": [f["name"] for f in r["failed"]],
                },
                ensure_ascii=False,
            ),
        },
    )


@router.get("/check/uncast-characters")
def check_uncast_characters(db: Session = Depends(get_db)):
    # Read-only and logs nothing, like check/duplicates.
    return JSONResponse(content=find_uncast_characters(db))


@router.post("/calculate/remove-uncast-characters")
def trigger_remove_uncast_characters(
    body: RemoveUncastCharactersBody, db: Session = Depends(get_db)
):
    """
    Delete the ticked characters, minus any cast since the list was drawn.

    Takes the explicit list rather than "all uncast" for the reason
    clean/apply does: the destructive call names exactly what it removes, and
    the server re-derives whether each one still qualifies.
    """
    try:
        result = remove_uncast_characters(db, body.system_ids)
    except Exception as exc:
        db.rollback()
        log_data_control(
            db, "Calculate", "Remove Uncast Characters", "Manual", "Failed",
            error_message=str(exc),
        )
        raise
    log_data_control(
        db, "Calculate", "Remove Uncast Characters", "Manual", "Success",
        rows_deleted=result["removed_count"],
    )
    return JSONResponse(content=result)


@router.get("/check/orphan-seasonal-rows")
def check_orphan_seasonal_rows(db: Session = Depends(get_db)):
    # Read-only and logs nothing, like check/uncast-characters.
    return JSONResponse(content=find_orphan_seasonal_rows(db))


@router.post("/calculate/remove-orphan-seasonal-rows")
def trigger_remove_orphan_seasonal_rows(
    body: RemoveOrphanSeasonalRowsBody, db: Session = Depends(get_db)
):
    """
    Delete the ticked seasonal rows, minus any that no longer qualify - a
    season an anime now holds, a count above zero, a rating. Takes the
    explicit list for the reason remove-uncast-characters does.
    """
    try:
        result = remove_orphan_seasonal_rows(
            db, [(row.user_id, row.seasonal) for row in body.rows]
        )
    except Exception as exc:
        db.rollback()
        log_data_control(
            db, "Calculate", "Remove Seasonal Rows No Anime Holds", "Manual", "Failed",
            error_message=str(exc),
        )
        raise
    log_data_control(
        db, "Calculate", "Remove Seasonal Rows No Anime Holds", "Manual", "Success",
        rows_deleted=result["removed_count"],
    )
    return JSONResponse(content=result)


@router.get("/check/free-games-with-list-price")
def check_free_games_with_list_price(
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(require_manage_pipelines),
):
    # Read-only and logs nothing. The installation owner's Free copies,
    # whoever asks; h-games left out for a mode that cannot see them
    # (game_price_checks.py).
    return JSONResponse(content=find_free_games_with_list_price(db, viewer))


@router.post("/calculate/zero-free-games-list-price")
def trigger_zero_free_games_list_price(
    body: ZeroFreeGamesListPriceBody,
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(require_manage_pipelines),
):
    """
    Set the three list prices to 0 on the ticked games, minus any that no
    longer qualify. An explicit list, re-derived on the server, for the
    reason remove-uncast-characters takes one.
    """
    try:
        result = zero_free_games_list_price(db, body.system_ids, viewer)
    except Exception as exc:
        db.rollback()
        log_data_control(
            db, "Calculate", "Zero Free Games' List Price", "Manual", "Failed",
            error_message=str(exc),
        )
        raise
    log_data_control(
        db, "Calculate", "Zero Free Games' List Price", "Manual", "Success",
        rows_updated=result["updated_count"],
    )
    return JSONResponse(content=result)


@router.get("/check/bought-copies-without-list-price")
def check_bought_copies_without_list_price(
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(require_manage_pipelines),
):
    # Read-only and logs nothing; the installation owner's Bought copies,
    # the set the game spend page counts as having no list price.
    return JSONResponse(content=find_bought_copies_without_list_price(db, viewer))


@router.get("/check/not-needed-note-sections")
def check_not_needed_note_sections(
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(require_manage_pipelines),
):
    # Read-only and logs nothing: every game and h-game section marked Not
    # needed that still holds rows; h-games left out for a mode that cannot
    # see them (note_section_marks.py).
    return JSONResponse(content=find_marked_sections_with_rows(db, viewer))


@router.post("/calculate/clear-note-section-marks")
def trigger_clear_note_section_marks(
    body: ClearNoteSectionMarksBody,
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(require_manage_pipelines),
):
    """
    Clear the Not needed mark on each named section, minus any that is no
    longer marked or no longer holds rows - re-derived on the server, for
    the reason remove-uncast-characters takes an explicit list.
    """
    try:
        result = clear_marks(
            db, [(row.system_id, row.section) for row in body.rows], viewer
        )
    except Exception as exc:
        db.rollback()
        log_data_control(
            db, "Calculate", "Clear Not Needed Marks", "Manual", "Failed",
            error_message=str(exc),
        )
        raise
    log_data_control(
        db, "Calculate", "Clear Not Needed Marks", "Manual", "Success",
        rows_updated=result["cleared_count"],
    )
    return JSONResponse(content=result)


@router.get("/check/duplicates")
def check_duplicates(
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(require_manage_pipelines),
):
    # Read-only and logs nothing. A gated type the caller's mode cannot see
    # is left out of the report whole (find_all_duplicates).
    return JSONResponse(content=find_all_duplicates(db, viewer))


# The catalogue-structure checks (services/domain/structure_checks.py).
# Read-only and log nothing, like check/duplicates; a gated record is left out
# for a session that cannot see it.


@router.get("/check/without-franchise")
def check_without_franchise(
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(require_manage_pipelines),
):
    return JSONResponse(content=find_without_franchise(db, viewer))


@router.get("/check/franchises-without-type")
def check_franchises_without_type(
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(require_manage_pipelines),
):
    return JSONResponse(content=find_franchises_without_type(db, viewer))


@router.get("/check/empty-groups")
def check_empty_groups(
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(require_manage_pipelines),
):
    return JSONResponse(content=find_empty_groups(db, viewer))


# Every stored fixed-choice value its list does not offer
# (services/domain/off_list_values.py). Read-only, logs nothing; a record of
# a media entry the session cannot see is left out.
@router.get("/check/values-not-on-list")
def check_values_not_on_list(
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(require_manage_pipelines),
):
    return JSONResponse(content=find_values_not_on_list(db, viewer))


# The count checks (services/domain/count_checks.py). Read-only, log nothing
# and change nothing; also Calculate All's steps 7 and 9.


@router.get("/check/progress-above-total")
def check_progress_above_total(
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(require_manage_pipelines),
):
    return JSONResponse(content=find_progress_above_total(db, viewer))


@router.get("/check/book-totals")
def check_book_totals(
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(require_manage_pipelines),
):
    return JSONResponse(content=find_book_totals_over(db, viewer))


# Order steps whose range ends beyond the media entry's known total
# (services/domain/order_checks.py). Read-only, logs nothing; a step whose
# media entry the session cannot see is left out.
@router.get("/check/order-steps-beyond-total")
def check_order_steps_beyond_total(
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(require_manage_pipelines),
):
    return JSONResponse(content=find_order_steps_beyond_total(db, viewer))


# Media entries of a counter type with none of their totals known
# (services/domain/unknown_totals.py). Read-only, logs nothing; a media entry
# the session cannot see is left out.
@router.get("/check/without-known-total")
def check_without_known_total(
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(require_manage_pipelines),
):
    return JSONResponse(content=find_entries_without_known_total(db, viewer))


# The relation checks (services/domain/relation_checks.py). Read-only, log
# nothing and change nothing; also Calculate All's last two steps.


@router.get("/check/sequels-not-linked")
def check_sequels_not_linked(
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(require_manage_pipelines),
):
    return JSONResponse(content=find_sequels_not_linked(db, viewer))


@router.get("/check/relation-pair-rules")
def check_relation_pair_rules(
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(require_manage_pipelines),
):
    return JSONResponse(content=find_relations_breaking_pair_rules(db, viewer))


# The Data Completeness list's page size, per tier section.
COMPLETENESS_PAGE_SIZE = 50


def _known_media_type(media_type: Optional[str]) -> None:
    if media_type is not None and media_type not in MEDIA_TABLES:
        raise HTTPException(status_code=422, detail=f"Unknown media type: {media_type}")


@router.get("/check/completeness")
def check_completeness(
    media_type: Optional[str] = Query(None),
    tier: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(require_manage_pipelines),
):
    # Read-only and logs nothing. Every media entry - of `media_type` alone
    # when given - by its data completeness tier: the count of every tier,
    # and one page of rows of `tier`, or of every tier when none is asked
    # for. A gated type's media entries are left out, and not counted, for a
    # session that cannot see the type.
    _known_media_type(media_type)
    if tier is not None and tier not in LIST_TIERS:
        raise HTTPException(status_code=422, detail=f"Unknown tier: {tier}")
    found = find_entries_by_tier(db, unseeable_gated_types(db, viewer), media_type)
    start = (page - 1) * COMPLETENESS_PAGE_SIZE
    return JSONResponse(content={
        "media_type": media_type,
        "page_size": COMPLETENESS_PAGE_SIZE,
        "counts": found["counts"],
        "sections": [
            {
                "tier": t,
                "page": page,
                "entries": found["tiers"][t][start:start + COMPLETENESS_PAGE_SIZE],
            }
            for t in ([tier] if tier else LIST_TIERS)
        ],
    })


@router.get("/check/completeness/{media_type}/{entry_id}")
def check_completeness_entry(
    media_type: str,
    entry_id: UUID,
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(require_manage_pipelines),
):
    # One row of the Data Completeness list, recomputed: what the list asks
    # for after a mark moves a media entry to another tier. A gated type the
    # session cannot see answers as a missing media entry does (404).
    _known_media_type(media_type)
    entry = db.get(MEDIA_TABLES[media_type].model, entry_id)
    if entry is None or media_type in unseeable_gated_types(db, viewer):
        raise HTTPException(status_code=404, detail="Media entry not found.")
    return JSONResponse(content=entry_tier_row(db, media_type, entry))


# Studios and publishers credited on an IGDB-linked game with no IGDB id of
# their own (services/domain/company_checks.py). Read-only, logs nothing; a
# gated type's media entries are left out for a session that cannot see it.
# Also Calculate All's step 10.
@router.get("/check/companies-without-igdb-link")
def check_companies_without_igdb_link(
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(require_manage_pipelines),
):
    return JSONResponse(content=find_companies_without_igdb_link(db, viewer))


@router.get("/check/music", response_model=list[MusicReviewRow])
def check_music(
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(require_manage_pipelines),
):
    # Every anime with a song list or a song the CALLER has on Need, Pending
    # or No Full Version. Per caller: the songs and lists are catalogue rows,
    # but each status on them is the caller's own note mark (music_review.py),
    # so the queue is the caller's own.
    return find_flagged_music(db, viewer)


@router.get("/check/alone-groups", response_model=AloneGroupsReport)
def check_alone_groups(
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(require_manage_pipelines),
):
    # Single-Entry Groups: franchises whose one media entry is a Movie or
    # Anime Movie, series holding exactly one media entry, collections
    # holding exactly one franchise - less those whose lone member is the one
    # recorded as reviewed, and those the caller cannot see (alone_groups.py).
    return find_alone_groups(db, viewer)


@router.post(
    "/check/alone-groups/{kind}/{system_id}/reviewed",
    response_model=AloneGroupReviewed,
)
def review_alone_group(
    kind: AloneGroupKind, system_id: UUID, db: Session = Depends(get_db)
):
    # Records the group's CURRENT lone member, so the group returns by itself
    # once that member is replaced. 409 when the group no longer holds exactly
    # one member: the pop-up was showing something that has since changed.
    try:
        return mark_alone_group_reviewed(db, kind, system_id)
    except GroupNotFound:
        raise HTTPException(status_code=404, detail=f"No such {kind}.")
    except NotAlone:
        member = "franchise" if kind == "collection" else "media entry"
        raise HTTPException(
            status_code=409,
            detail=f"This {kind} no longer holds exactly one {member}.",
        )


# MAL names not matched (services/domain/mal_unmatched.py): the studios,
# authors and illustrators a MAL fetch held instead of creating. The list is
# read-only; Link and Create settle one row each. None of the three logs; a
# gated type's rows are left out (and 404) for a session that cannot see it.


@router.get("/check/mal-names-not-matched")
def check_mal_names_not_matched(
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(require_manage_pipelines),
):
    return JSONResponse(content=find_mal_names_not_matched(db, viewer))


def _settle_mal_name(db: Session, settle: Callable[[], dict]) -> JSONResponse:
    try:
        result = settle()
    except UnmatchedNameNotFound as e:
        db.rollback()
        raise HTTPException(status_code=404, detail=str(e))
    except UnmatchedNameConflict as e:
        db.rollback()
        raise HTTPException(status_code=409, detail=str(e))
    db.commit()
    return JSONResponse(content=result)


@router.post("/mal-names-not-matched/{row_id}/link")
def link_mal_name(
    row_id: UUID,
    body: LinkMalNameBody,
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(require_manage_pipelines),
):
    return _settle_mal_name(
        db, lambda: link_to_existing(db, row_id, body.target_id, viewer)
    )


@router.post("/mal-names-not-matched/{row_id}/create")
def create_from_mal_name(
    row_id: UUID,
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(require_manage_pipelines),
):
    return _settle_mal_name(db, lambda: create_from(db, row_id, viewer))
