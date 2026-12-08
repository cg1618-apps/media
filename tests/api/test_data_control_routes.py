"""
The data-control router is generated from the pipeline registry; every route
the admin page calls must still exist, and unknown types must be 404s.

Requires PostgreSQL (the run's own database). See tests/api/conftest.py.
"""

import uuid

import pytest

from app.main import app
from app.services.pipelines import replace

MEDIA = [
    "anime", "anime-movie", "movie", "tv-show", "cartoon", "manga", "book",
    "comic", "h-comic", "h-game", "hentai",
]
# The one type with no bulk Replace: comic spends an hourly quota.
NO_BULK_REPLACE = {"comic"}


def routes():
    return {(m, r.path) for r in app.routes for m in getattr(r, "methods", ())}


@pytest.mark.parametrize("media", MEDIA)
def test_fill_and_single_replace_exist_for_every_type(media):
    assert ("POST", f"/api/data-control/fill/{media}") in routes()
    assert ("POST", f"/api/data-control/replace/{media}/{{entry_id}}") in routes()


@pytest.mark.parametrize("media", [m for m in MEDIA if m not in NO_BULK_REPLACE])
def test_bulk_replace_exists_for_every_type_but_comic(media):
    assert ("POST", f"/api/data-control/replace/{media}") in routes()


@pytest.mark.parametrize("media", sorted(NO_BULK_REPLACE))
def test_no_bulk_replace_for_the_types_that_have_none(media):
    assert ("POST", f"/api/data-control/replace/{media}") not in routes()


def test_orchestrators_and_pull_routes_exist():
    r = routes()
    for path in ("/fill/all", "/replace/all", "/backup", "/pull", "/pull/areas", "/pull/areas/{area}",
                 "/calculate/all", "/check/duplicates"):
        assert ("POST", f"/api/data-control{path}") in r or ("GET", f"/api/data-control{path}") in r, path


@pytest.mark.parametrize(
    "method, path",
    [
        # Calculate All runs both syncs as its own steps; neither has a button.
        ("POST", "/calculate/sync-cast"),
        ("POST", "/calculate/sync-display-names"),
        # The remark report went with the Review Queue.
        ("GET", "/check/remarks"),
    ],
)
def test_retired_routes_are_gone(method, path):
    assert (method, f"/api/data-control{path}") not in routes()


def test_unknown_type_is_a_client_error_not_a_500(owner_client):
    # No route matches; the SPA catch-all answers 405 to a POST it does not serve.
    assert owner_client.post("/api/data-control/fill/hologram").status_code in (404, 405)
    assert owner_client.post(f"/api/data-control/replace/hologram/{uuid.uuid4()}").status_code in (404, 405)


def test_single_replace_maps_the_pipeline_status_code(owner_client, monkeypatch):
    async def missing(db, entry_id, action_type="Manual", log_action=True):
        return {"status": "error", "message": "Movie entry not found", "status_code": 404}

    monkeypatch.setattr(replace, "execute_replace_single_movie", missing)
    response = owner_client.post(f"/api/data-control/replace/movie/{uuid.uuid4()}")
    assert response.status_code == 404
    assert response.json()["detail"] == "Movie entry not found"
