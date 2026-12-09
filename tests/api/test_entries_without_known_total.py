"""
The run "Media entries without a known total": GET
/api/data-control/check/without-known-total lists every media entry of a type
with a progress counter (R12) none of whose totals is known, grouped Finished
(Finished Airing, 完結, 腰斬) / Not finished by its release status. One known
total is enough to leave a media entry out.

Read-only, logs nothing; a media entry the session cannot see is left out.

Requires PostgreSQL (the run's own database). See tests/api/conftest.py.
"""

import uuid

from app import models

URL = "/api/data-control/check/without-known-total"


def _ok(response) -> dict:
    assert response.status_code == 200, response.text
    return response.json()


def _add(db_session, model, franchise, **fields):
    entry = model(system_id=uuid.uuid4(), franchise_id=franchise.system_id, **fields)
    db_session.add(entry)
    db_session.flush()
    return entry


def _ids(rows) -> set:
    return {r["system_id"] for r in rows}


def test_groups_media_entries_with_no_known_total_by_release_status(
    owner_client, db_session, sample_franchise
):
    airing = _add(db_session, models.Anime, sample_franchise,
                  anime_name_en="Airing", airing_status="Currently Airing")
    finished = _add(db_session, models.Manga, sample_franchise,
                    manga_name_en="Ended", serialization_status="完結")
    axed = _add(db_session, models.Comic, sample_franchise,
                comic_name_en="Axed", serialization_status="腰斬")
    blank = _add(db_session, models.Book, sample_franchise, book_name_cn="無狀態")
    # Mirrors: a known total - one of a manga's two is enough - and a type
    # with no progress counter.
    _add(db_session, models.Anime, sample_franchise, anime_name_en="Counted",
         airing_status="Finished Airing", ep_total=12)
    _add(db_session, models.Manga, sample_franchise, manga_name_en="Volumes Only",
         serialization_status="完結", vol_total=3)
    _add(db_session, models.Movies, sample_franchise, movie_name_en="A Film")

    body = _ok(owner_client.get(URL))

    assert _ids(body["finished"]) == {str(finished.system_id), str(axed.system_id)}
    assert _ids(body["not_finished"]) == {str(airing.system_id), str(blank.system_id)}
    assert body["count"] == 4
    row = next(r for r in body["not_finished"] if r["system_id"] == str(airing.system_id))
    assert row == {
        "system_id": str(airing.system_id),
        "public_id": airing.public_id,
        "media_type": "anime",
        "name": "Airing",
        "release_status": "Currently Airing",
    }


def test_hides_a_gated_media_entry_from_a_mode_that_cannot_see_the_type(
    owner_client, mode_client, franchise_for
):
    """Borderline cannot see H-Comic; the h-comic's create stamped its label,
    so the gate has something to refuse. Unrestricted is the mirror."""
    h_comic = owner_client.post(
        "/api/h-comic/",
        json={
            "h_comic_name_cn": "No Pages",
            "region": "JP",
            "franchise_id": str(franchise_for("h-comic").system_id),
        },
    ).json()

    def listed(client):
        body = _ok(client.get(URL))
        return _ids(body["finished"]) | _ids(body["not_finished"])

    assert h_comic["system_id"] not in listed(mode_client("borderline"))
    assert h_comic["system_id"] in listed(mode_client("unrestricted"))


def test_writes_no_log_row(owner_client, db_session):
    before = db_session.query(models.DataControlLog).count()
    _ok(owner_client.get(URL))
    assert db_session.query(models.DataControlLog).count() == before


def test_needs_manage_pipelines(user_client):
    assert user_client.get(URL).status_code in (401, 403)
