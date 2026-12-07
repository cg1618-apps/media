"""
Companies on games without an IGDB link: every studio and publisher credited
on a Game or H-Game that has an IGDB id, where the company itself has no
igdb_id. The game's IGDB fill would give it one by name; a company listed
here is one it could not (a name IGDB spells differently, a clash, a fill
not yet run), so the link is set by hand on the company.

Read-only, logs nothing and changes nothing - the Control Center check and
Calculate All's step 10. A media entry of a gated type the viewer's mode
cannot see is left out, and not counted (gated_types.unseeable_gated_types);
a None viewer sees everything.
"""

from typing import Optional

from sqlalchemy.orm import Session

from app import models
from app.services.domain.display_name import media_sort_names, title_sort_key
from app.services.rbac.gated_types import unseeable_gated_types

# The types whose companies IGDB credits.
_IGDB_TYPES = (("game", models.Game), ("h-game", models.HGame))

_COMPANIES = (
    ("studio", models.Studio, models.MediaCredit.studio_id),
    ("publisher", models.Publisher, models.MediaCredit.publisher_id),
)


def find_companies_without_igdb_link(db: Session, viewer: Optional[object]) -> dict:
    """
    `{count, companies: [{kind, system_id, public_id, name, entries:
    [{system_id, public_id, media_type, name}]}]}`, one row per company,
    each with the media entries it is credited on, sorted by kind then
    company name; the media entries by name.
    """
    hidden = unseeable_gated_types(db, viewer)
    by_company: dict = {}
    media_ids: set = set()
    for media_type, game_model in _IGDB_TYPES:
        if media_type in hidden:
            continue
        for kind, model, column in _COMPANIES:
            rows = (
                db.query(model, models.MediaCredit.media_id)
                .join(models.MediaCredit, column == model.system_id)
                .join(game_model, game_model.system_id == models.MediaCredit.media_id)
                .filter(model.igdb_id.is_(None), game_model.igdb_id.isnot(None))
                .all()
            )
            for company, media_id in rows:
                key = (kind, company.system_id)
                by_company.setdefault(key, (company, set()))[1].add(media_id)
                media_ids.add(media_id)

    media = {
        m.system_id: m
        for m in db.query(models.Media).filter(models.Media.system_id.in_(media_ids))
    } if media_ids else {}
    sort_names = media_sort_names(db, list(media.values()))

    def entry(media_id):
        m = media[media_id]
        return {
            "system_id": str(m.system_id),
            "public_id": m.public_id,
            "media_type": m.media_type,
            "name": m.display_name,
        }

    rows = [
        {
            "kind": kind,
            "system_id": str(company.system_id),
            "public_id": company.public_id,
            "name": company.display_name,
            "entries": [
                entry(i)
                for i in sorted(ids, key=lambda i: title_sort_key(sort_names.get(i)))
            ],
        }
        for (kind, _), (company, ids) in by_company.items()
    ]
    rows.sort(key=lambda r: (r["kind"] != "studio", title_sort_key(r["name"])))
    return {"count": len(rows), "companies": rows}
