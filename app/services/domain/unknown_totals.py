"""
The Calculate & Fix run "Media entries without a known total": every media
entry of a type with a progress counter (R12) none of whose totals is known.

Reaching a known total completes a list row; with no known total nothing
happens, so these are the media entries whose list rows can never complete by
themselves. One known total is enough to leave a media entry out - a Manga
with a volume total and no chapter total is not listed.

Grouped by release status: Finished (Finished Airing, 完結, 腰斬) and Not
finished (anything else, a blank status included). Read-only, logs nothing
and changes nothing. A media entry the viewer cannot see (a gated type, a
label the mode hides) is left out. A None viewer - not a request - sees
everything.
"""

from typing import Optional

from sqlalchemy import and_
from sqlalchemy.orm import Session

from app import models
from app.services.domain.display_name import media_sort_names, title_sort_key
from app.services.rbac.enforcement import apply_media_visibility

# media type -> (its release-status column, its total columns)
TOTALS = {
    "anime": ("airing_status", ("ep_total",)),
    "tv-show": ("airing_status", ("ep_total",)),
    "cartoon": ("airing_status", ("ep_total",)),
    "hentai": ("airing_status", ("ep_total",)),
    "manga": ("serialization_status", ("vol_total", "ch_total")),
    "book": ("serialization_status", ("ch_total", "vol_total_original", "vol_total_tw")),
    "comic": ("serialization_status", ("issue_total",)),
    "h-comic": ("serialization_status", ("page_total", "ch_total")),
}

FINISHED_STATUSES = frozenset({"Finished Airing", "完結", "腰斬"})


def _model(media_type: str):
    # Imported here, as count_checks does: media_resolver imports app.models.
    from app.utils.media_resolver import MEDIA_TABLES

    return MEDIA_TABLES[media_type].model


def find_entries_without_known_total(db: Session, viewer: Optional[object]) -> dict:
    """
    `{count, finished: [...], not_finished: [...]}`, each row `{system_id,
    public_id, media_type, name, release_status}`, sorted by media type and
    then by name.
    """
    found = []
    for media_type, (status_column, total_columns) in TOTALS.items():
        model = _model(media_type)
        query = (
            db.query(models.Media, getattr(model, status_column))
            .join(model, model.system_id == models.Media.system_id)
            .filter(and_(*(getattr(model, c).is_(None) for c in total_columns)))
        )
        found.extend(apply_media_visibility(query, db, viewer).all())

    sort_names = media_sort_names(db, [media for media, _ in found])
    found.sort(key=lambda f: (f[0].media_type, title_sort_key(sort_names.get(f[0].system_id))))
    report = {"finished": [], "not_finished": []}
    for media, status in found:
        group = "finished" if status in FINISHED_STATUSES else "not_finished"
        report[group].append({
            "system_id": str(media.system_id),
            "public_id": media.public_id,
            "media_type": media.media_type,
            "name": media.display_name,
            "release_status": status,
        })
    return {"count": len(found), **report}
