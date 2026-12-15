"""
Calculate & Review (D3): Calculate All's work steps, then every run and check
of the Control Center's Calculate & Fix block (D2) list-only - nothing
removed, set or marked - and the count each would list, for the Review
summary pop-up.

Each logic is counted by the same function its own button's pop-up lists
with, so a count is always the length of the list that count opens, gated
rows left out for a viewer who cannot see them (`viewer`) as the pop-up leaves
them out.

A logic's count is a dict of named numbers - `{"count": n}` for most, one
number per tier for Data Completeness, and so on (REVIEW_LOGICS). A logic
whose count raised is `{"error": message}` and the rest are unaffected; Clean
Orphans whose sheet could not be read is `{"unreadable": message}`.
"""

import json
from typing import Callable, Iterable, Optional

from sqlalchemy.orm import Session

from app.database import get_taipei_now
from app.services.calculation import bulk_check_cover_image, run_calculate_steps
from app.services.domain import find_all_duplicates
from app.services.domain.alone_groups import find_alone_groups
from app.services.domain.company_checks import find_companies_without_igdb_link
from app.services.domain.completeness import find_entries_by_tier
from app.services.domain.count_checks import (
    find_book_totals_over,
    find_progress_above_total,
)
from app.services.domain.game_price_checks import (
    find_bought_copies_without_list_price,
    find_free_games_with_list_price,
)
from app.services.domain.mal_unmatched import mal_names_not_matched_counts
from app.services.domain.music_review import find_flagged_music
from app.services.domain.note_section_marks import find_marked_sections_with_rows
from app.services.domain.off_list_values import find_values_not_on_list
from app.services.domain.order_checks import find_order_steps_beyond_total
from app.services.domain.relation_checks import (
    find_relations_breaking_pair_rules,
    find_sequels_not_linked,
)
from app.services.domain.seasonal import find_orphan_seasonal_rows
from app.services.domain.structure_checks import (
    find_empty_groups,
    find_franchises_without_type,
    find_without_franchise,
)
from app.services.domain.uncast_characters import find_uncast_characters
from app.services.domain.unknown_totals import find_entries_without_known_total
from app.services.pipelines import clean
from app.services.rbac.gated_types import unseeable_gated_types
from app.utils.data_control_utils import log_run

RUN_NAME = "Calculate & Review"


def _count(n: int) -> dict:
    return {"count": n}


def _completeness(db: Session, viewer) -> dict:
    return find_entries_by_tier(db, unseeable_gated_types(db, viewer))["counts"]


def _without_known_total(db: Session, viewer) -> dict:
    found = find_entries_without_known_total(db, viewer)
    return {
        "finished": len(found["finished"]),
        "not_finished": len(found["not_finished"]),
    }


def _covers(db: Session, viewer) -> dict:
    found = bulk_check_cover_image(db, viewer=viewer)
    return {
        "missing": found["missing_count"],
        "not_linked": found["should_use_count"],
        "orphaned": found["orphaned_count"],
    }


def _alone_groups(db: Session, viewer) -> dict:
    return {kind: len(rows) for kind, rows in find_alone_groups(db, viewer).items()}


def _mal_names(db: Session, viewer) -> dict:
    counts = mal_names_not_matched_counts(db, viewer)
    return {
        "none_found": counts["none_found"],
        "several_found": counts["several_found"],
    }


def _duplicates(db: Session, viewer) -> dict:
    report = find_all_duplicates(db, viewer)
    return _count(sum(len(groups) for groups in report.values()))


def _clean_orphans(db: Session, viewer) -> dict:
    counted = clean.count_orphans(db, viewer)
    if counted["status"] == "aborted":
        return {"unreadable": counted["message"]}
    return _count(counted["count"])


# Every logic Calculate & Review counts, in the Control Center's order: the
# first group's, the other runs, then the checks.
REVIEW_LOGICS: dict[str, Callable[[Session, Optional[object]], dict]] = {
    "data_completeness": _completeness,
    "music_to_track": lambda db, v: _count(len(find_flagged_music(db, v))),
    "uncast_characters": lambda db, v: _count(find_uncast_characters(db)["count"]),
    "orphan_seasonal_rows": lambda db, v: _count(find_orphan_seasonal_rows(db)["count"]),
    "covers": _covers,
    "alone_groups": _alone_groups,
    "without_known_total": _without_known_total,
    "mal_names_not_matched": _mal_names,
    "free_games_with_list_price": lambda db, v: _count(
        find_free_games_with_list_price(db, v)["count"]
    ),
    "bought_copies_without_list_price": lambda db, v: _count(
        find_bought_copies_without_list_price(db, v)["count"]
    ),
    "not_needed_note_sections": lambda db, v: _count(
        find_marked_sections_with_rows(db, v)["count"]
    ),
    "duplicates": _duplicates,
    "clean_orphans": _clean_orphans,
    "without_franchise": lambda db, v: _count(
        (found := find_without_franchise(db, v))["entry_count"] + found["series_count"]
    ),
    "franchises_without_type": lambda db, v: _count(
        find_franchises_without_type(db, v)["count"]
    ),
    "empty_groups": lambda db, v: _count(
        (found := find_empty_groups(db, v))["franchise_count"] + found["series_count"]
    ),
    "progress_above_total": lambda db, v: _count(find_progress_above_total(db, v)["count"]),
    "book_totals": lambda db, v: _count(find_book_totals_over(db, v)["count"]),
    "values_not_on_list": lambda db, v: _count(find_values_not_on_list(db, v)["count"]),
    "companies_without_igdb_link": lambda db, v: _count(
        find_companies_without_igdb_link(db, v)["count"]
    ),
    "relation_pair_rules": lambda db, v: _count(
        find_relations_breaking_pair_rules(db, v)["count"]
    ),
    "order_steps_beyond_total": lambda db, v: _count(
        find_order_steps_beyond_total(db, v)["count"]
    ),
    "sequels_not_linked": lambda db, v: _count(find_sequels_not_linked(db, v)["count"]),
}


class UnknownLogic(ValueError):
    """A logic name REVIEW_LOGICS does not hold."""


def review_counts(
    db: Session, viewer: Optional[object], logics: Optional[Iterable[str]] = None
) -> dict:
    """
    `{logic: counts}` for every logic, or for those named in `logics` (what
    the summary re-counts once a logic's pop-up closes). Read-only: each
    logic's own list function, nothing it would remove, set or mark acted on.
    """
    names = list(REVIEW_LOGICS) if logics is None else list(logics)
    unknown = [name for name in names if name not in REVIEW_LOGICS]
    if unknown:
        raise UnknownLogic(f"Unknown review logic: {', '.join(unknown)}")
    counts = {}
    for name in names:
        try:
            counts[name] = REVIEW_LOGICS[name](db, viewer)
        except Exception as exc:  # one logic failing leaves the rest counted
            db.rollback()
            counts[name] = {"error": str(exc)}
    return counts


def run_calculate_and_review(
    db: Session, viewer: Optional[object], action_type: str = "Manual"
) -> dict:
    """
    Calculate All's work steps (calculation.run_calculate_steps), each an
    operation with its own log row under the run's, then every logic's count.
    One log row "Calculate & Review", its Details the counts; Partial when a
    logic could not be counted. A failed step fails the run as it fails
    Calculate All - logged "<step>: <error>" and re-raised - and nothing is
    counted.
    """
    started_at = get_taipei_now()
    try:
        _results, child_ids = run_calculate_steps(db, "Calculate", action_type)
    except Exception as e:
        log_run(
            db, getattr(e, "child_ids", []), "Calculate", RUN_NAME, action_type,
            "Failed",
            error_message=f"{getattr(e, 'failed_step', RUN_NAME)}: {e}",
            started_at=started_at,
        )
        raise

    counts = review_counts(db, viewer)
    failed = [name for name, found in counts.items() if "error" in found]
    log_run(
        db, child_ids, "Calculate", RUN_NAME, action_type,
        "Partial" if failed else "Success",
        rows_failed=len(failed),
        details_json=json.dumps(counts, ensure_ascii=False),
        started_at=started_at,
    )
    return {"status": "success", "counts": counts}
