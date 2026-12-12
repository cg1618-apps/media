"""routers/h_comic.py — endpoints built from the shared media-router factory.
Per-type config lives in app/registry.py; endpoint logic in app/routers/_factory.py.

H-Comic is a gated type: every entry carries the `h-comic` content label, so
the factory's ordinary visibility gate hides the whole type from a session
whose mode lacks it. Nothing here widens or narrows that.

Like manga, it also exposes a MyAnimeList search for the Add-tab picker -
MAL's Hentai genre, without novels - which writes the pick's `mal_link`, and
the picked record's form prefill (app/routers/_mal_prefill.py). Both name no
entry, so they are gated on the type itself (app/routers/_gated_type.py).
"""

from typing import Any, Dict, List

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.dependencies import get_db
from app.registry import MEDIA_REGISTRY
from app.routers._external_search import SEARCH_LIMIT, SEARCH_QUERY, run_search
from app.routers._factory import make_media_router
from app.routers._gated_type import require_manage_catalog_on
from app.routers._mal_prefill import MAL_ID, run_mal_prefill
from app.schemas.external_search import ExternalSearchResult
from app.services.integrations.tenrai import search_mal_h_comic
from app.services.rbac.resolver import Viewer

require_h_comic_editor = require_manage_catalog_on("h-comic")

# Declared before the factory routes are merged in: the factory registers
# GET /{entry_id}, which would otherwise swallow this literal path.
router = APIRouter(tags=["H-Comic"])


@router.get("/api/h-comic/search-mal", response_model=List[ExternalSearchResult])
def search_mal(
    q: str = SEARCH_QUERY,
    limit: int = SEARCH_LIMIT,
    admin: Viewer = Depends(require_h_comic_editor),
):
    """Searches MAL manga in the Hentai genre by title, leaving out novels."""
    return run_search(search_mal_h_comic, q, limit)


@router.get("/api/h-comic/mal-prefill/{mal_id}", response_model=Dict[str, Any])
def mal_prefill(
    mal_id: int = MAL_ID,
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_h_comic_editor),
):
    """The Add form's fields from one MAL record; see app/services/domain/mal_prefill.py."""
    return run_mal_prefill(db, "h-comic", mal_id)


router.include_router(make_media_router(MEDIA_REGISTRY["h_comic"]))
