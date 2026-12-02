"""
Entries that belong to no franchise - the Control Center's "Entries without a
franchise" check, and the count Calculate All reports.

Every entry belongs to a franchise. The write routes resolve one for every
create and update (the hierarchy resolvers find one by name or create it), and
Pull does the same for every entry-tab row, so the only way an entry ends up
without one is a franchise deleted with Cascade Delete unticked: its entries
are kept, and media.franchise_id's ON DELETE SET NULL clears their link (a
series keeps its entries, and is itself left without a franchise the same
way). This module lists the entries so each can be given a franchise again on
its Modify page.

franchise_id lives on `media`, so one query over the supertable covers all
twelve types.
"""

from typing import Optional

from sqlalchemy.orm import Session

from app import models
from app.services.rbac.gated_types import unseeable_gated_types


def find_entries_without_franchise(db: Session, viewer: Optional[object]) -> dict:
    """
    Every entry whose franchise_id is NULL, sorted by type and then by name.

    Read-only and logs nothing. A gated type's entries are left out for a
    `viewer` that cannot see the type (gated_types.unseeable_gated_types), so
    the list and its count never say that such an entry exists; a None viewer
    - not a request - sees every type. Each row carries what the SPA needs to
    name the entry and to link to its Modify page: system_id, public_id,
    media_type (the hyphenated owner type) and name (media.display_name).
    """
    query = db.query(models.Media).filter(models.Media.franchise_id.is_(None))
    hidden = unseeable_gated_types(db, viewer)
    if hidden:
        query = query.filter(models.Media.media_type.notin_(sorted(hidden)))
    rows = sorted(
        query.all(), key=lambda m: (m.media_type, m.display_name.casefold())
    )
    entries = [
        {
            "system_id": str(m.system_id),
            "public_id": m.public_id,
            "media_type": m.media_type,
            "name": m.display_name,
        }
        for m in rows
    ]
    return {"count": len(entries), "entries": entries}
