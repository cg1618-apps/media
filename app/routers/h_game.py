"""routers/h_game.py — endpoints built from the shared media-router factory.
Per-type config lives in app/registry.py; endpoint logic in app/routers/_factory.py.

H-Game is a gated type: every entry carries the `h-game` content label, so the
factory's ordinary visibility gate hides the whole type from a session whose
mode lacks it. Like Game, it also exposes an IGDB search for the Add-tab
picker, so the admin can pick the right entry and store its ID, which is
Fill's only handle on it. It answers in the shared ``ExternalSearchResult``
shape and turns an unreachable or unconfigured IGDB into a 502. The pick then asks
``/igdb-names/{igdb_id}`` for the CN and JP names IGDB holds, which the form
takes only where blank. Both answer 404 to a session whose mode hides h-game.
"""

from typing import Dict, List, Optional

from fastapi import APIRouter, Depends

from app.registry import MEDIA_REGISTRY
from app.routers._external_search import (
    IGDB_ID,
    SEARCH_LIMIT,
    SEARCH_QUERY,
    run_igdb_names,
    run_search,
)
from app.routers._factory import make_media_router
from app.routers._gated_type import require_manage_catalog_on
from app.schemas.external_search import ExternalSearchResult
from app.services.integrations.igdb import fetch_igdb_names, search_igdb_games
from app.services.rbac.resolver import Viewer

# A session whose mode hides h-game is answered 404, as the hentai and h-comic
# pickers are, so it is not told the type exists.
require_h_game_editor = require_manage_catalog_on("h-game")

# Declared before the factory routes are merged in: the factory registers
# GET /{entry_id}, which would otherwise swallow this literal path.
router = APIRouter(tags=["H-Game"])


@router.get("/api/h-game/search-igdb", response_model=List[ExternalSearchResult])
def search_igdb(
    q: str = SEARCH_QUERY,
    limit: int = SEARCH_LIMIT,
    admin: Viewer = Depends(require_h_game_editor),
) -> List[ExternalSearchResult]:
    """Searches IGDB games by name so the admin can identify the right entry."""
    return run_search(search_igdb_games, q, limit)


@router.get("/api/h-game/igdb-names/{igdb_id}", response_model=Dict[str, Optional[str]])
def igdb_names(
    igdb_id: int = IGDB_ID,
    admin: Viewer = Depends(require_h_game_editor),
) -> Dict[str, Optional[str]]:
    """The CN and JP names IGDB holds for a picked game, for the Add form."""
    return run_igdb_names(fetch_igdb_names, igdb_id)


router.include_router(make_media_router(MEDIA_REGISTRY["h_game"]))
