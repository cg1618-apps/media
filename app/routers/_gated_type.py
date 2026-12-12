"""The gate on a route that exists for one gated type alone.

The factory's routes hide a gated type entry by entry, through its content
label. A route that names no entry - an Add-tab picker, a MAL prefill - has
no entry to hide, so it asks of the TYPE instead: a session whose mode hides
the type is answered 404, exactly as a route that does not exist, so it is not
told the type exists (docs/authorization.md).
"""

from fastapi import Depends, HTTPException
from sqlalchemy.orm import Session

from app.dependencies import get_db
from app.services.rbac.gated_types import can_see_gated_type
from app.services.rbac.resolver import Viewer, require_manage_catalog


def require_manage_catalog_on(media_type: str):
    """
    A dependency: `require_manage_catalog` (its 401 first), then a 404 when
    the session's mode hides gated type `media_type`. Returns the viewer.
    """

    def dependency(
        db: Session = Depends(get_db),
        viewer: Viewer = Depends(require_manage_catalog),
    ) -> Viewer:
        if not can_see_gated_type(db, viewer, media_type):
            raise HTTPException(status_code=404, detail="Not Found")
        return viewer

    return dependency
