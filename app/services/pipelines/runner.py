"""
The one Fill / Replace runner.

Every media type used to carry its own ~100-line copy of the same SSE loop
(seven Fill copies, seven bulk-Replace copies, eight single-Replace copies, and
two "run them all" orchestrators). The copies had already drifted: different
sleeps, one re-raising CancelledError, sub-pipelines double-logging under
"Fill All". Everything that varies per type is declared in `specs.py`; the
shape of a run is declared here, once.

External fetches are synchronous (`requests` + rate-limiter sleeps), so they
run in a worker thread: an `await` on the event loop while Tenrai/TMDB is
being waited on keeps the SSE stream and every other request alive.
"""

from __future__ import annotations

import asyncio
import json
import logging
from dataclasses import dataclass, field
from typing import Any, Callable, Optional

from fastapi import Request
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.database import get_taipei_now
from app.services.domain.aliases import clear_settled_source_values
from app.services.domain.completeness import clear_filled_marks, marked_fields_kept
from app.services.domain.completion_agreement import catalogue_editor_ids
from app.services.domain.options_extraction import (
    deferring_tag_scopes,
)
from app.services.fetch_report import FetchReport, collecting
from app.utils.data_control_utils import log_data_control, log_run, outcome_status

logger = logging.getLogger(__name__)

Step = tuple[str, Callable[[Session], None]]


@dataclass(frozen=True)
class PipelineSpec:
    key: str                     # hyphenated media type, e.g. "anime-movie"
    label: str                   # "Anime Movie" -> "Fill Anime Movie"
    model: type
    # ---- Fill -------------------------------------------------------------
    extract_id: Optional[Callable[[Any], None]]         # per entry, before queueing
    fill_eligible: Callable[[Session, Any], bool]
    fill: Callable[[Session, Any], None]                # external fetch + write
    # Runs once at the very start of a Fill or a Replace, before any entry is
    # queued or processed - for state that is scoped to a whole run rather
    # than to one entry (e.g. dropping a cache that must not outlive the run
    # that filled it). Never called per-entry and never called by the single
    # Replace (run_replace_single), which touches one entry in isolation.
    pre_run: Optional[Callable[[Session], None]] = None
    # Runs once at the very end of a Fill or a Replace, in a finally, whatever
    # the outcome - the mirror of pre_run. For state that must not outlive the
    # run that filled it: pre_run resetting at the START is not enough when
    # something reads that state BETWEEN runs, which the single-entry
    # Replace does.
    post_run: Optional[Callable[[Session], None]] = None
    # Runs once a Fill or a bulk Replace knows which entries it will touch -
    # Fill's queue, after extract_id has read ids from links and
    # fill_eligible has picked; bulk Replace's selection - with that list.
    # For fetches batched ahead of the per-entry loop (the AniList prime), so
    # they cover exactly the run's entries. Never called by the single
    # Replace.
    prime: Optional[Callable[[Session, list], None]] = None
    fill_sleep: float = 0
    # (entry, db, editors) -> None: every media entry of the type, after the
    # queue (Fill) or the fetches (Replace); editors is catalogue_editor_ids.
    post_process: Optional[Callable[..., None]] = None
    fill_after: tuple[Step, ...] = ()                   # (progress message, fn(db))
    budget: Optional[Callable[[], bool]] = None         # False -> stop, report the rest
    in_fill_all: bool = True
    # True for a type Fill is the whole story for - no Replace routes at
    # all, bulk or single. Studio, both Persons and Character: a producer,
    # people or character record carries no score or rank that drifts, so a
    # re-fetch would only rewrite what Fill already wrote.
    fill_only: bool = False
    # ---- Replace ----------------------------------------------------------
    replace_select: Optional[Callable[[Session], list]] = None   # None: no bulk Replace
    replace: Optional[Callable[[Session, Any, bool], None]] = None  # (db, entry, bulk)
    replace_sleep: float = 0
    replace_after: tuple[Step, ...] = ()
    single_after: tuple[Callable[[Session], None], ...] = field(default_factory=tuple)
    in_replace_all: bool = True


def _sync_name(fn) -> str:
    """How a Sync names itself in a warning: "Sync: Anime"."""
    return getattr(fn, "sync_label", getattr(fn, "__name__", "Sync"))


def _sse(**payload) -> str:
    return f"data: {json.dumps(payload)}\n\n"


def _progress(entry: str, processed: int, total: int) -> str:
    return _sse(status="processing", current_entry=entry, processed=processed, total=total)


async def _check_alive(request: Request) -> None:
    if await request.is_disconnected():
        raise asyncio.CancelledError()


def _log(db, kind, action_specific, action_type, status, log_action, log_ids=None, **extra):
    # Under "Fill All" / "Replace All" each sub-pipeline writes its own row
    # and hands its id to the orchestrator through `log_ids`; the
    # orchestrator writes the run's row last and links them to it (log_run),
    # so the log lists one row per run and its Details popup lists these.
    # log_action=False writes nothing at all.
    if log_action:
        log_id = log_data_control(db, kind, action_specific, action_type, status, **extra)
        if log_ids is not None:
            log_ids.append(log_id)


class _Tally:
    """What a Fill or a Replace run did to its entries.

    An entry whose fetch raised, or whose sources reported a failure, is
    failed. A reported failure does not undo the entry's writes: what the
    other sources returned is committed and kept, and the entry is counted
    failed so the run says it is not finished. Warnings alone do not fail an
    entry, and neither does a source skipped for a spent daily quota: those
    entries are counted apart (
ot_refreshed) and the run says how many."""

    def __init__(self) -> None:
        self.processed = 0
        self.failed: list[str] = []
        self.reasons: dict[str, list[str]] = {}
        self.warnings: dict[str, list[str]] = {}
        self.not_refreshed: list[str] = []
        # Media entries never reached because a source's rate limit was used
        # up (the spec's `budget`): named, and the run is Partial.
        self.skipped: list[str] = []

    def crashed(self, name: str, error: Exception) -> None:
        self.failed.append(name)
        self.reasons[name] = [str(error)]

    def fetched(self, name: str, report: FetchReport) -> None:
        if report.failures:
            self.failed.append(name)
            self.reasons[name] = report.failures
        else:
            self.processed += 1
        if report.warnings:
            self.warnings[name] = report.warnings
        if report.quota_spent:
            self.not_refreshed.append(name)

    def log_columns(self) -> dict:
        """The log columns the run fills: the failed count, and in
        details_json the failed names under "failed", each one's reasons
        under "reasons", any warnings under "warnings", and the entries a
        spent quota left unrefreshed under "ratings_not_refreshed", and the
        media entries a used-up rate limit left unfetched under
        "skipped_rate_limit"."""
        details: dict = {}
        if self.failed:
            details["failed"] = self.failed
            details["reasons"] = self.reasons
        if self.warnings:
            details["warnings"] = self.warnings
        if self.not_refreshed:
            details["ratings_not_refreshed"] = self.not_refreshed
        if self.skipped:
            details["skipped_rate_limit"] = self.skipped
        columns: dict = {}
        if self.failed:
            columns["rows_failed"] = len(self.failed)
        if details:
            columns["details_json"] = json.dumps(details)
        return columns


    def status(self) -> str:
        """Success, Partial or Failed (outcome_status), and Partial too when
        a used-up rate limit skipped media entries."""
        status = outcome_status(self.processed, len(self.failed))
        if self.skipped and status == "Success":
            return "Partial"
        return status

    def skip_rest(self, spec: "PipelineSpec", rest: list) -> None:
        self.skipped = [e.display_name or f"Unknown {spec.label}" for e in rest]


def _skipped_note(skipped: list[str]) -> str:
    """The closing line's word on a used-up rate limit: how many media
    entries were skipped, and which."""
    return (
        f"{len(skipped)} entries skipped - the source's rate limit is used up"
        f" ({', '.join(skipped)}). Run again later to finish."
    )


def _failure_note(failed: list[str]) -> str:
    return f" {len(failed)} entries failed; their names are in the log." if failed else ""


def _quota_note(not_refreshed: list[str]) -> str:
    """The run's word on a spent OMDb quota: how many entries kept their old
    ratings. Their other sources were still fetched and written."""
    if not not_refreshed:
        return ""
    return (
        f" {len(not_refreshed)} entries' ratings were not refreshed - the OMDb daily"
        " quota is spent; their names are in the log."
    )


def _keeping_marks(spec: PipelineSpec, fetch: Callable) -> Callable:
    """`fetch` (spec.fill or spec.replace) run so that it never writes a field
    the media entry marks Does not exist (completeness.marked_fields_kept)."""

    def run(db: Session, entry, *args) -> None:
        with marked_fields_kept(db, spec.key, entry):
            fetch(db, entry, *args)

    return run


def fill_one(spec: PipelineSpec, db: Session, entry) -> FetchReport:
    """Fill's per-entry fetch: the spec's fill, never writing a field the
    entry marks Does not exist, then the marks its values cleared. Returns
    what the sources reported. Does not commit - Fill and the Control
    Center's cover download commit each media entry themselves."""
    with collecting() as report:
        _keeping_marks(spec, spec.fill)(db, entry)
    clear_filled_marks(db, spec.key, entry)
    return report


async def _run_steps(
    db: Session,
    request: Request,
    steps: tuple[Step, ...],
    done: int,
    total: int,
    defer_tag_scopes: bool = False,
):
    """The after-steps, each committed on its own. Under Fill All / Replace
    All (`defer_tag_scopes`) a Sync leaves its Tag scopes part to the run,
    which adds them once after the last type (run_all)."""
    for message, fn in steps:
        await _check_alive(request)
        yield _progress(message, done, total)
        with deferring_tag_scopes(defer_tag_scopes):
            fn(db)
        db.commit()


async def _post_process_all(db: Session, request: Request, spec: PipelineSpec, entries, total: int):
    """Post-processing over every media entry of the type, not only those
    fetched; one that fails is logged and skipped."""
    if not spec.post_process:
        return
    yield _progress("Running post-processing...", total, total)
    editors = catalogue_editor_ids(db)
    for entry in entries:
        await _check_alive(request)
        try:
            spec.post_process(entry, db, editors)
        except Exception as e:
            logger.warning("Post-processing failed for %s: %s", entry.display_name, e)
    db.commit()


# ---------------------------------------------------------------------------
# Fill
# ---------------------------------------------------------------------------


async def run_fill(
    spec: PipelineSpec,
    db: Session,
    request: Request,
    action_specific: Optional[str] = None,
    action_type: str = "Manual",
    log_action: bool = True,
    log_ids: Optional[list] = None,
    defer_tag_scopes: bool = False,
):
    """SSE generator: fill every eligible entry of one type, then post-process."""
    action_specific = action_specific or f"Fill {spec.label}"
    logger.info("Starting %s pipeline", action_specific)
    started_at = get_taipei_now()
    total = 0
    tally = _Tally()

    try:
        if spec.pre_run:
            await run_in_threadpool(spec.pre_run, db)
        entries = db.query(spec.model).all()
        if spec.extract_id:
            for entry in entries:
                spec.extract_id(entry)
            db.commit()

        # Before selecting: a media entry whose recorded values are all
        # mapped or blocked by now has them cleared, so its tag fields alone
        # decide whether its source is asked again (needs_source_values).
        clear_settled_source_values(db, spec.key)
        db.commit()

        queue = [e for e in entries if spec.fill_eligible(db, e)]
        total = len(queue)
        if spec.prime and queue:
            await run_in_threadpool(spec.prime, db, queue)

        if not queue:
            yield _progress("No entries need filling.", 0, 0)
        for index, entry in enumerate(queue, start=1):
            await _check_alive(request)
            if spec.budget and not spec.budget():
                tally.skip_rest(spec, queue[index - 1:])
                logger.warning(
                    "%s: rate limit used up, %d entries skipped.",
                    action_specific, len(tally.skipped),
                )
                break

            name = entry.display_name or f"Unknown {spec.label}"
            yield _progress(name, index, total)
            try:
                report = await run_in_threadpool(fill_one, spec, db, entry)
                db.commit()
                tally.fetched(name, report)
            except Exception as e:  # one bad entry must not end the run
                db.rollback()
                tally.crashed(name, e)
                logger.error("%s: autofill failed for %s: %s", action_specific, name, e)
            if spec.fill_sleep:
                await asyncio.sleep(spec.fill_sleep)

        async for message in _post_process_all(db, request, spec, entries, total):
            yield message

        async for message in _run_steps(
            db, request, spec.fill_after, total, total, defer_tag_scopes
        ):
            yield message

        _log(db, "Fill", action_specific, action_type, tally.status(),
             log_action, log_ids, rows_updated=tally.processed, started_at=started_at,
             **tally.log_columns())
        message = f"{action_specific} complete."
        if tally.skipped:
            message += " " + _skipped_note(tally.skipped)
        message += _failure_note(tally.failed)
        message += _quota_note(tally.not_refreshed)
        yield _sse(status="success", message=message, total=total, processed=tally.processed,
                   failed=len(tally.failed))

    except asyncio.CancelledError:
        db.rollback()
        logger.info("Client disconnected. Aborting %s.", action_specific)
        _log(db, "Fill", action_specific, action_type, "Aborted", log_action, log_ids,
             rows_updated=tally.processed, started_at=started_at, **tally.log_columns())
        return
    except Exception as e:
        db.rollback()
        logger.exception("%s crashed", action_specific)
        _log(db, "Fill", action_specific, action_type, "Failed", log_action, log_ids,
             rows_updated=tally.processed, error_message=str(e), started_at=started_at,
             **tally.log_columns())
        yield _sse(status="error", message=str(e))
    finally:
        if spec.post_run:
            # Synchronous, not run_in_threadpool: this finally can fire while
            # the generator is being torn down on a client disconnect
            # (GeneratorExit thrown by StreamingResponse's aclose()), where
            # scheduling a fresh awaitable is fragile. Every post_run today
            # (reset_anilist_cache) is two dict/set .clear() calls and never
            # blocks, so running it inline costs nothing.
            spec.post_run(db)


# ---------------------------------------------------------------------------
# Replace
# ---------------------------------------------------------------------------


async def run_replace(
    spec: PipelineSpec,
    db: Session,
    request: Request,
    action_specific: Optional[str] = None,
    action_type: str = "Manual",
    log_action: bool = True,
    log_ids: Optional[list] = None,
    defer_tag_scopes: bool = False,
):
    """SSE generator: re-fetch every linked entry of one type, overwriting,
    then post-process every media entry of the type and run its after-steps
    - also when no entry has a link."""
    action_specific = action_specific or f"Replace {spec.label}"
    if spec.replace_select is None or spec.replace is None:
        raise ValueError(f"{spec.label} has no bulk Replace pipeline")
    logger.info("Starting %s pipeline", action_specific)
    started_at = get_taipei_now()
    total = 0
    tally = _Tally()

    try:
        if spec.pre_run:
            await run_in_threadpool(spec.pre_run, db)
        entries = spec.replace_select(db)
        total = len(entries)
        if total == 0:
            yield _progress(f"No {spec.label.lower()} entries found to replace", 0, 0)
        elif spec.prime:
            await run_in_threadpool(spec.prime, db, entries)

        for index, entry in enumerate(entries, start=1):
            await _check_alive(request)
            # Same budget hook as run_fill: replace_select for a Steam-backed
            # type like Game pulls in every linked entry regardless of how
            # much window is left, so without this check a bulk Replace would
            # run the storefront limiter's per-call sleep (up to 5 minutes)
            # for every remaining entry instead of stopping cleanly here.
            if spec.budget and not spec.budget():
                tally.skip_rest(spec, entries[index - 1:])
                logger.warning(
                    "%s: rate limit used up, %d entries skipped.",
                    action_specific, len(tally.skipped),
                )
                break

            name = entry.display_name or f"Unknown {spec.label}"
            yield _progress(name, index, total)
            try:
                with collecting() as report:
                    await run_in_threadpool(
                        _keeping_marks(spec, spec.replace), db, entry, True
                    )
                clear_filled_marks(db, spec.key, entry)
                db.commit()
                tally.fetched(name, report)
            except Exception as e:
                db.rollback()
                tally.crashed(name, e)
                logger.error("%s: failed to replace %s: %s", action_specific, name, e)
            if spec.replace_sleep:
                await asyncio.sleep(spec.replace_sleep)

        async for message in _post_process_all(
            db, request, spec, db.query(spec.model).all(), total
        ):
            yield message

        async for message in _run_steps(
            db, request, spec.replace_after, total, total, defer_tag_scopes
        ):
            yield message

        _log(db, "Replace", action_specific, action_type, tally.status(),
             log_action, log_ids, rows_updated=tally.processed, started_at=started_at,
             **tally.log_columns())
        message = f"{action_specific} complete"
        if tally.skipped or tally.failed or tally.not_refreshed:
            message += "."
        if tally.skipped:
            message += " " + _skipped_note(tally.skipped)
        message += _failure_note(tally.failed) + _quota_note(tally.not_refreshed)
        yield _sse(status="success", message=message, total=total, processed=tally.processed,
                   failed=len(tally.failed))

    except asyncio.CancelledError:
        db.rollback()
        logger.info("Client disconnected. Aborting %s.", action_specific)
        _log(db, "Replace", action_specific, action_type, "Aborted", log_action, log_ids,
             rows_updated=tally.processed, started_at=started_at, **tally.log_columns())
        return
    except Exception as e:
        db.rollback()
        logger.exception("%s crashed", action_specific)
        _log(db, "Replace", action_specific, action_type, "Failed", log_action, log_ids,
             rows_updated=tally.processed, error_message=str(e), started_at=started_at,
             **tally.log_columns())
        yield _sse(status="error", message=str(e))
    finally:
        if spec.post_run:
            # See run_fill's matching finally: synchronous and cheap, so it
            # is safe to call however this generator ends, including a
            # client disconnect that tears it down via GeneratorExit.
            spec.post_run(db)


async def run_replace_single(
    spec: PipelineSpec,
    db: Session,
    entry_id: str,
    action_type: str = "Manual",
    log_action: bool = True,
) -> dict:
    """Re-fetch one entry: the single Replace route behind the Autofill
    button, which the Add and Modify pages also call after a save. Returns a
    status dict rather than raising.

    A source that failed or warned does not undo the others: the entry is
    saved with what did come back, and the answer is a warning naming each
    source's reason. An error is only a missing entry (404) or a replace
    that crashed (500).

    The fetch runs in the threadpool, never on the event loop: every
    `replace` is synchronous network I/O."""
    action_specific = f"Replace for single {spec.label.lower()} entry"
    started_at = get_taipei_now()
    try:
        entry = db.query(spec.model).filter(spec.model.system_id == entry_id).first()
        if not entry:
            _log(db, "Replace", action_specific, action_type, "Failed", log_action,
                 error_message=f"{spec.label} not found 404", started_at=started_at)
            return {"status": "error", "message": f"{spec.label} entry not found", "status_code": 404}

        with collecting() as report:
            if spec.replace:
                await run_in_threadpool(
                    _keeping_marks(spec, spec.replace), db, entry, False
                )
        clear_filled_marks(db, spec.key, entry)
        db.commit()
        name = entry.display_name
        # The type's Sync, after the save: a failure keeps what was fetched
        # and becomes a warning naming the Sync, not an error.
        for fn in spec.single_after:
            try:
                fn(db)
                db.commit()
            except Exception as e:
                db.rollback()
                logger.exception("%s failed after saving %s", _sync_name(fn), name)
                report.warnings.append(f"{_sync_name(fn)} failed: {e}")

        if report.reasons:
            _log(db, "Replace", action_specific, action_type,
                 "Partial" if report.failures else "Success", log_action, rows_updated=1,
                 details_json=json.dumps({"reasons": {name: report.reasons}}),
                 started_at=started_at)
            return {
                "status": "warning",
                "message": f"{name} saved, but: {'; '.join(report.reasons)}",
                "warnings": report.reasons,
            }

        _log(db, "Replace", action_specific, action_type, "Success", log_action, rows_updated=1,
             started_at=started_at)
        return {"status": "success", "message": f"Successfully updated {name}."}
    except Exception as e:
        db.rollback()
        logger.exception("Single replace failed for %s %s", spec.label, entry_id)
        _log(db, "Replace", action_specific, action_type, "Failed", log_action, error_message=str(e),
             started_at=started_at)
        return {"status": "error", "message": str(e), "status_code": 500}


# ---------------------------------------------------------------------------
# Fill All / Replace All
# ---------------------------------------------------------------------------


async def run_all(
    kind: str,
    specs: list[PipelineSpec],
    db: Session,
    request: Request,
    action_type: str = "Manual",
):
    """
    Run every spec's pipeline in order, then Calculate All, then Backup. A
    crashed type skips both.

    Each pipeline, and the Backup, logs its own row; the run's row is written
    last, once the outcome is known, and those rows are linked to it.
    Calculate All logs a run of its own, trigger Auto.
    """
    action_specific = f"{kind} All"
    logger.info("Starting %s pipeline", action_specific)
    started_at = get_taipei_now()
    total_processed = 0
    total_failed = 0
    sub_errors: list[str] = []
    child_ids: list = []
    runner = run_fill if kind == "Fill" else run_replace

    try:
        for spec in specs:
            sub_name = f"{kind} {spec.label}"
            async for message in runner(
                spec, db, request, action_specific=sub_name, action_type=action_type,
                log_ids=child_ids, defer_tag_scopes=True,
            ):
                if message.startswith("data: "):
                    data = json.loads(message[6:])
                    if data.get("status") == "success":
                        total_processed += data.get("processed", 0)
                        total_failed += data.get("failed", 0)
                    elif data.get("status") == "error":
                        sub_errors.append(data.get("message", f"{sub_name} failed"))
                yield message
            await _check_alive(request)

        if sub_errors:
            summary = "; ".join(sub_errors)
            log_run(db, child_ids, kind, action_specific, action_type, "Failed",
                    rows_updated=total_processed, rows_failed=total_failed,
                    error_message=summary, started_at=started_at)
            yield _sse(status="error", message=f"{action_specific} completed with errors: {summary}",
                       total=1, processed=total_processed)
            return

        # Local import: backup imports nothing from here, but keeping the
        # pipelines package free of import-order coupling is cheap.
        from app.services.pipelines import auto_calculate
        from app.services.pipelines.backup import execute_backup

        # Calculate All, its own Auto run. Each type's Sync above left its Tag
        # scopes part to the run; Calculate All's Sync adds them once, after
        # the last type's. This run holds the pipeline lock it would
        # otherwise be refused by. A failed
        # Calculate fails the run and skips the Backup, as a crashed type
        # does: the sheet would get half-derived values.
        yield _progress("Calculating...", 1, 1)
        try:
            await run_in_threadpool(auto_calculate.run_auto_calculate, db)
        except Exception as e:
            raise RuntimeError(f"Calculate All: {e}") from e

        yield _progress("Synchronizing to Google Sheets...", 1, 1)
        # Part of this run: the pipeline lock it holds does not refuse it.
        execute_backup(db, action_type="Auto", log_ids=child_ids, part_of_run=True)

        # Partial when an operation lost some entries: the run finished and
        # backed up, but not everything it tried landed. Which entries is on
        # each operation's own row.
        log_run(db, child_ids, kind, action_specific, action_type,
                outcome_status(total_processed, total_failed),
                rows_updated=total_processed, rows_failed=total_failed,
                started_at=started_at)
        message = f"{action_specific} and Backup completed."
        if total_failed:
            message += f" {total_failed} entries failed; their names are in the log."
        yield _sse(status="success", message=message, total=1, processed=1)

    except asyncio.CancelledError:
        log_run(db, child_ids, kind, action_specific, action_type, "Aborted",
                rows_updated=total_processed, rows_failed=total_failed,
                started_at=started_at)
        return
    except Exception as e:
        logger.exception("%s crashed", action_specific)
        log_run(db, child_ids, kind, action_specific, action_type, "Failed",
                rows_updated=total_processed, rows_failed=total_failed,
                error_message=str(e), started_at=started_at)
        yield _sse(status="error", message=str(e))


# ---------------------------------------------------------------------------
# Holding the pipeline lock across a streamed run
# ---------------------------------------------------------------------------

# A Calculate run after a Fill sends nothing while it works; the Cloudflare
# Tunnel answers 524 to a stream silent for ~100 s (see data_control._relay).
KEEPALIVE_SECONDS = 15.0


class StreamLock:
    """
    The pipeline lock a streamed Fill or Replace holds, released when the
    stream ends however it ends - unless it was handed to the Calculate All
    the run started, which then releases it itself.

    release() is idempotent and is also the StreamingResponse's background
    task, so a stream torn down before its generator ever ran still lets go.
    """

    def __init__(self, held):
        self._held = held
        self._handed_over = False

    def hand_over(self):
        self._handed_over = True
        return self._held

    def release(self) -> None:
        if not self._handed_over:
            self._held.release()


async def hold_lock(events, lock: StreamLock):
    """Relay `events`, then release `lock` (Fill All, Replace All)."""
    try:
        async for message in events:
            yield message
    finally:
        lock.release()


def _ended_well(event: Optional[dict]) -> bool:
    """A one-type run that logged Success or Partial: a `success` event with
    any entry processed or none failed, or Replace's `info` (nothing linked,
    logged Success with 0 rows)."""
    if event is None:
        return False
    if event.get("status") == "info":
        return True
    return outcome_status(event.get("processed", 0), event.get("failed", 0)) != "Failed"


async def then_calculate(events, lock: StreamLock, session_factory: Callable[[], Session]):
    """
    Relay a one-type Fill or Replace, then - when it ended Success or Partial
    - run Calculate All (trigger Auto) on a worker of its own that inherits
    the run's pipeline lock.

    The stream says `calculating` when it starts and `calculated` (with
    Calculate All's message) or `calculate_error` when it ends. The worker
    never waits on the stream: leaving the page or Force Stop drops only the
    events, and the Calculate runs on and releases the lock at its end.
    """
    from app.services.pipelines import auto_calculate
    from app.services.pipelines.worker import start_worker

    try:
        ended = None
        async for message in events:
            if message.startswith("data: "):
                data = json.loads(message[6:])
                if data.get("status") in ("success", "info"):
                    ended = data
            yield message
        if not _ended_well(ended):
            return

        loop = asyncio.get_running_loop()
        outcome: asyncio.Queue = asyncio.Queue()

        def report(event: dict) -> None:
            try:
                loop.call_soon_threadsafe(outcome.put_nowait, event)
            except RuntimeError:  # the loop is gone: nobody is listening
                pass

        def calculate() -> None:
            db = session_factory()
            try:
                result = auto_calculate.run_auto_calculate(db)
                report({"status": "calculated", "message": result.get("message")})
            except Exception as e:  # logged by Calculate All itself
                logger.exception("Calculate All after a Fill or Replace failed")
                db.rollback()
                report({"status": "calculate_error", "message": str(e)})
            finally:
                db.close()

        start_worker("calculate", lock.hand_over(), calculate)
        yield _sse(status="calculating", message="Calculating...")
        while True:
            try:
                event = await asyncio.wait_for(outcome.get(), KEEPALIVE_SECONDS)
            except asyncio.TimeoutError:
                yield ": keepalive\n\n"
                continue
            yield _sse(**event)
            return
    finally:
        lock.release()
