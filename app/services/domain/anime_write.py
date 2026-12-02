"""
What an anime create/update does before its row is committed.

Everything here is derived from the row itself; nothing is fetched. The MAL
and AniList fetch is the Autofill route's (the single-entry Replace), which
the Add and Modify pages call after the save. Before the commit: the MAL id
from its link, anime_post_processing (episode clamp, Bahamut verdict, season
from the release month and the title, Season 1), ep_previous for the entry's
franchise/series, and any seasonal bucket the row now needs.
"""

import logging

from sqlalchemy.orm import Session

from app.services.domain.derivation import derive_ep_previous_anime
from app.services.domain.post_processing import apply_local_derivations_anime
from app.services.domain.seasonal import create_missing_seasonal

logger = logging.getLogger(__name__)


def prepare_anime_write(db: Session, anime) -> None:
    apply_local_derivations_anime(db, anime)
    db.flush()
    derive_ep_previous_anime(db, anime.franchise_id, anime.series_id)
    db.flush()
    try:
        create_missing_seasonal(db)
    except Exception as e:  # a missing seasonal bucket must not block the write
        logger.warning("Auto create seasonal failed: %s", e)
