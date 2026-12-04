"""Seasonal record creation and count syncing."""

import logging
from typing import Optional

from sqlalchemy import Integer, String, and_, case, cast, func
from sqlalchemy.orm import Session

from app.models import (
    Anime,
    Media,
    Seasonal,
    User,
    UserMediaList,
)
from app.utils.constants import (
    COMPLETED_WATCH_STATUSES,
    WatchStatus,
)

logger = logging.getLogger(__name__)


def anime_season_year(release_season: Optional[str], release_date_jp) -> Optional[int]:
    """
    The year an anime's release season belongs to: the year of
    `release_date_jp`, except that a `WIN` anime dated December belongs to the
    next year's winter - it is a winter anime that started airing early.
    `release_season` holds no year, so this is the only place the pair is
    joined. None when the JP date has no year.
    """
    text = str(release_date_jp or "")
    if len(text) < 4 or not text[:4].isdigit():
        return None
    year = int(text[:4])
    if release_season == "WIN" and text[5:7] == "12":
        return year + 1
    return year


def anime_season_label(release_season: Optional[str], release_date_jp) -> Optional[str]:
    """`"WIN 2027"` for a WIN anime dated 2026-12; None when either half is missing."""
    year = anime_season_year(release_season, release_date_jp)
    if not release_season or year is None:
        return None
    return f"{release_season} {year}"


def anime_season_year_expr():
    """`anime_season_year` as SQL over the anime table: the season year as text."""
    jp_year = func.substr(Anime.release_date_jp, 1, 4)
    december_winter = and_(
        Anime.release_season == "WIN",
        func.substr(Anime.release_date_jp, 6, 2) == "12",
    )
    return case(
        (december_winter, cast(cast(jp_year, Integer) + 1, String)),
        else_=jp_year,
    )


# Watch When Released is the film types' spelling of Watch When Airs. Only
# anime is counted here, so it never matches, but planned means both
# wherever statuses are grouped.
_PLANNED_STATUSES = {
    WatchStatus.PLAN_TO_WATCH,
    WatchStatus.WATCH_WHEN_AIRS,
    WatchStatus.WATCH_WHEN_RELEASED,
}
_WATCHING_STATUSES = {
    WatchStatus.ACTIVE_WATCHING,
    WatchStatus.PASSIVE_WATCHING,
    WatchStatus.PAUSED,
}
_DROPPED_STATUSES = {WatchStatus.TEMP_DROPPED, WatchStatus.DROPPED}

def catalogue_seasons(db: Session) -> set[str]:
    """
    Every "<CODE> <YEAR>" some anime holds, any airing type: its
    release_season and its season year (`anime_season_year`).
    """
    year_expr = anime_season_year_expr()
    combinations = (
        db.query(Anime.release_season, year_expr)
        .filter(Anime.release_season.isnot(None), Anime.release_date_jp.isnot(None))
        .distinct()
        .all()
    )
    return {f"{season} {year}" for season, year in combinations if year}


def _add_missing_rows(db: Session, user_ids, seasons: set[str]) -> int:
    """Adds the (user, season) rows that do not exist yet; returns how many."""
    if not seasons or not user_ids:
        return 0
    existing = {
        (row[0], row[1])
        for row in db.query(Seasonal.user_id, Seasonal.seasonal)
        .filter(Seasonal.user_id.in_(list(user_ids)))
        .all()
    }
    added = 0
    for user_id in user_ids:
        for label in seasons:
            if (user_id, label) in existing:
                continue
            db.add(Seasonal(user_id=user_id, seasonal=label))
            added += 1
    return added


def create_missing_seasonal(db: Session) -> None:
    """
    Ensure every user has a row for every season the catalogue mentions.

    The seasons are a CATALOGUE fact - they come from anime.release_season and
    its season year (`anime_season_year`), any airing type - but a seasonal
    row is a PER-USER fact, so it is the cross product that has to exist. A
    user with nothing in that season gets a row of zeroes, which is what the
    Seasonal page shows.
    """
    seasons = catalogue_seasons(db)
    user_ids = [row[0] for row in db.query(User.id).all()]
    added = _add_missing_rows(db, user_ids, seasons)
    if added > 0:
        db.commit()
        logger.info("Auto-created %s new seasonal entries.", added)
    else:
        logger.info("No new seasonal entries needed to be created.")


def _recount(db: Session, seasonals, user_id=None) -> None:
    """
    Zeroes the four counters of `seasonals` and recounts them from their
    users' list rows - only `user_id`'s when it is given. Every airing type
    counts.
    """
    seasonal_map = {(s.user_id, s.seasonal): s for s in seasonals}
    for s in seasonals:
        s.entry_planned = 0
        s.entry_completed = 0
        s.entry_watching = 0
        s.entry_dropped = 0

    query = (
        db.query(
            UserMediaList.user_id,
            UserMediaList.status,
            Anime.release_season,
            Anime.release_date_jp,
        )
        .join(Media, Media.system_id == UserMediaList.media_id)
        .join(Anime, Anime.system_id == Media.system_id)
        .filter(
            Media.media_type == "anime",
            Anime.release_season.isnot(None),
            Anime.release_date_jp.isnot(None),
        )
    )
    if user_id is not None:
        query = query.filter(UserMediaList.user_id == user_id)

    for row_user_id, status, release_season, release_date_jp in query.all():
        label = anime_season_label(release_season, release_date_jp)
        s = seasonal_map.get((row_user_id, label))
        if not s:
            continue
        if status in COMPLETED_WATCH_STATUSES:
            s.entry_completed += 1
        elif status in _PLANNED_STATUSES:
            s.entry_planned += 1
        elif status in _WATCHING_STATUSES:
            s.entry_watching += 1
        elif status in _DROPPED_STATUSES:
            s.entry_dropped += 1


def sync_seasonal_counts(db: Session) -> None:
    """
    Recompute entry_planned / entry_completed / entry_watching / entry_dropped
    for every seasonal row, from THAT ROW'S USER's list. Always overwrites.

    Every anime with a season and a JP date counts, whatever its airing type.
    Planned  = Plan to Watch | Watch When Airs | Watch When Released
    Watching = Active Watching | Passive Watching | Paused
    Dropped  = Temp Dropped | Dropped

    The status comes from user_media_list, not from anime: a per-user count
    cannot be read from a shared row.
    """
    seasonals = db.query(Seasonal).all()
    if not seasonals:
        return
    _recount(db, seasonals)
    db.commit()


def recount_user_seasonal(db: Session, user_id) -> None:
    """
    One person's seasonal counts, after their list changed: creates the rows
    they are missing for the seasons the catalogue holds, then recounts every
    one of their rows from their own list. Flushes; the caller commits with
    the list write that asked for it.

    An anime save that changes its season, JP date or airing type does not
    call this - only a write to a list row does.
    """
    if user_id is None:
        return
    _add_missing_rows(db, [user_id], catalogue_seasons(db))
    db.flush()
    seasonals = db.query(Seasonal).filter(Seasonal.user_id == user_id).all()
    _recount(db, seasonals, user_id=user_id)
    db.flush()


def season_some_anime_holds(db: Session, label: str) -> bool:
    """Whether `label` is a "<CODE> <YEAR>" some anime holds (`catalogue_seasons`)."""
    return label in catalogue_seasons(db)
