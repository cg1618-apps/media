"""
What every save of a media entry derives, after the entry is written and
before the commit - Add, Modify (PUT) and the partial update (PATCH: the
tracker, inline edits, the Seasonal page's bulk edits), every media type.

In order:

1. Ids read from links (link_ids)
2. The type's post-processing (post_processing.POST_PROCESSORS), Completion
   agreement last
3. Built-in orders of its franchise, series and collection - and of the
   franchise and series it left, when it moved (built_in_orders)
4. Size groups of its franchise and series: Anime, Movie, TV Show, Cartoon,
   Comic (plan_next.derive_size_groups)
5. Anime: empty previous-episode counts filled for its franchise and series
   group, and the missing seasonal rows. A failure in these two is logged
   and does not block the save.

Nothing is fetched and nothing is committed: the router owns the one
transaction the save is.
"""

import logging
from typing import Iterable

from sqlalchemy.orm import Session

from app.services.domain.built_in_orders import sync_built_in_orders_for_entry
from app.services.domain.completion_agreement import keeping_sent_status
from app.services.domain.derivation import derive_ep_previous_anime
from app.services.domain.link_ids import read_ids_from_links
from app.services.domain.plan_next import derive_size_groups
from app.services.domain.post_processing import post_process_entry
from app.services.domain.seasonal import create_missing_seasonal

logger = logging.getLogger(__name__)

# The types whose franchise and series carry a size group (R12).
SIZE_GROUP_TYPES = frozenset({"anime", "movie", "tv-show", "cartoon", "comic"})


def _not_blocking(db: Session, what: str, fn) -> None:
    """Run `fn` inside a savepoint: a failure is rolled back to it, logged,
    and the save goes on."""
    try:
        with db.begin_nested():
            fn()
    except Exception as exc:  # a derived extra must not cost the save
        logger.warning("%s failed on save: %s", what, exc)


def run_save_derivations(
    db: Session,
    media_type: str,
    entry,
    previous_parents: Iterable[tuple] = (),
    status_sent: Iterable = (),
) -> None:
    """
    The save's derivations for one media entry of `media_type` (hyphenated
    key). `previous_parents` are the (franchise_id, series_id) it held
    before this save, so the groups it left are rebuilt too. `status_sent`
    holds the list row whose status this save sent: that status wins over
    the row's count in Completion agreement.
    """
    read_ids_from_links(media_type, entry)
    with keeping_sent_status(status_sent):
        post_process_entry(db, media_type, entry)
    db.flush()
    previous = [p for p in previous_parents if p != (entry.franchise_id, getattr(entry, "series_id", None))]
    sync_built_in_orders_for_entry(db, entry, previous)
    if media_type in SIZE_GROUP_TYPES:
        pairs = [(entry.franchise_id, getattr(entry, "series_id", None)), *previous]
        derive_size_groups(
            db,
            franchise_ids=[f for f, _ in pairs],
            series_ids=[s for _, s in pairs],
        )
    if media_type == "anime":
        _not_blocking(
            db,
            "Previous-episode counts",
            lambda: derive_ep_previous_anime(db, entry.franchise_id, entry.series_id),
        )
        _not_blocking(db, "Seasonal rows", lambda: create_missing_seasonal(db))
    db.flush()
