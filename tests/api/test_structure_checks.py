"""
The Control Center's catalogue-structure checks:

- Media Entries and Series Without a Franchise
  (`/check/without-franchise`): every media entry of every type, and every
  series, whose franchise_id is NULL;
- Franchises Without a Type (`/check/franchises-without-type`);
- Empty Franchises and Series (`/check/empty-groups`): those holding no
  media entry.

Each is read-only, logs nothing, is gated on manage.pipelines, and leaves out
a gated record for a session that cannot see it. Calculate All's success
report carries their counts.

Requires PostgreSQL (the run's own database). See tests/api/conftest.py.
"""

import uuid

import pytest

from app import models
from app.services.domain.gated_labels import ensure_label

WITHOUT = "/api/data-control/check/without-franchise"
UNTYPED = "/api/data-control/check/franchises-without-type"
EMPTY = "/api/data-control/check/empty-groups"


def _without_franchise(db_session, entry_id) -> None:
    """Detach a media entry from the franchise its create resolved for it,
    the way a franchise delete without cascade leaves it."""
    media = db_session.get(models.Media, uuid.UUID(entry_id))
    media.franchise_id = None
    db_session.flush()


def _ok(response) -> dict:
    assert response.status_code == 200, response.text
    return response.json()


def _ids(rows) -> set:
    return {row["system_id"] for row in rows}


# ---------------------------------------------------------------------------
# Media entries and series without a franchise
# ---------------------------------------------------------------------------


@pytest.fixture
def orphaned(owner_client, db_session):
    """One anime and one h-comic without a franchise, and one anime with;
    one series without a franchise, and one with."""
    anime = owner_client.post("/api/anime/", json={"anime_name_en": "Orphan Anime"}).json()
    h_comic = owner_client.post(
        "/api/h-comic/", json={"h_comic_name_cn": "Orphan H-Comic", "region": "KR"}
    ).json()
    kept = owner_client.post("/api/anime/", json={"anime_name_en": "Kept Anime"}).json()
    for entry in (anime, h_comic):
        _without_franchise(db_session, entry["system_id"])
    # The media entry that keeps its franchise is the mirror inside every
    # listing.
    kept_media = db_session.get(models.Media, uuid.UUID(kept["system_id"]))
    loose_series = models.Series(system_id=uuid.uuid4(), series_name_en="Loose Series")
    held_series = models.Series(
        system_id=uuid.uuid4(),
        franchise_id=kept_media.franchise_id,
        series_name_en="Held Series",
    )
    db_session.add_all([loose_series, held_series])
    db_session.flush()
    return {
        "anime": anime,
        "h-comic": h_comic,
        "kept": kept,
        "loose_series": loose_series,
        "held_series": held_series,
    }


def test_lists_every_media_entry_and_series_without_a_franchise(owner_client, orphaned):
    body = _ok(owner_client.get(WITHOUT))
    listed = {row["system_id"]: row for row in body["entries"]}

    assert listed[orphaned["anime"]["system_id"]] == {
        "system_id": orphaned["anime"]["system_id"],
        "public_id": orphaned["anime"]["public_id"],
        "media_type": "anime",
        "name": "Orphan Anime",
    }
    assert orphaned["h-comic"]["system_id"] in listed
    assert orphaned["kept"]["system_id"] not in listed
    assert body["entry_count"] == len(body["entries"]) == 2

    loose = orphaned["loose_series"]
    assert body["series"] == [
        {"system_id": str(loose.system_id), "public_id": loose.public_id, "name": "Loose Series"}
    ]
    assert body["series_count"] == 1


def test_hides_a_gated_media_entry_from_a_mode_that_cannot_see_the_type(
    mode_client, orphaned
):
    """Borderline cannot see h-comic. The h-comic carries its required label
    (its create stamped it), so the set the gate computes over is not empty."""
    listed = _ids(_ok(mode_client("borderline").get(WITHOUT))["entries"])
    assert orphaned["h-comic"]["system_id"] not in listed
    assert orphaned["anime"]["system_id"] in listed


def test_shows_the_gated_media_entry_to_a_mode_that_can(mode_client, orphaned):
    """The mirror, through the same mode-client path as the refusal."""
    listed = _ids(_ok(mode_client("unrestricted").get(WITHOUT))["entries"])
    assert orphaned["h-comic"]["system_id"] in listed


# ---------------------------------------------------------------------------
# Franchises without a type
# ---------------------------------------------------------------------------


@pytest.fixture
def untyped(db_session):
    """Two untyped franchises - one blank, one labelled h-comic - and a typed
    one, the mirror."""
    blank = models.Franchise(
        system_id=uuid.uuid4(), franchise_name_en="Blank Type", franchise_type=" , "
    )
    labelled = models.Franchise(system_id=uuid.uuid4(), franchise_name_en="Labelled")
    typed = models.Franchise(
        system_id=uuid.uuid4(), franchise_name_en="Typed", franchise_type="Game"
    )
    db_session.add_all([blank, labelled, typed])
    db_session.flush()
    db_session.add(
        models.FranchiseContentLabel(
            franchise_id=labelled.system_id,
            label_id=ensure_label(db_session, "h-comic").system_id,
        )
    )
    db_session.flush()
    return {"blank": blank, "labelled": labelled, "typed": typed}


def test_lists_every_franchise_without_a_type(owner_client, untyped):
    body = _ok(owner_client.get(UNTYPED))
    listed = _ids(body["franchises"])
    assert listed == {str(untyped["blank"].system_id), str(untyped["labelled"].system_id)}
    assert body["count"] == 2


def test_hides_a_labelled_franchise_without_a_type_from_a_mode_that_cannot_see_it(
    mode_client, untyped
):
    listed = _ids(_ok(mode_client("borderline").get(UNTYPED))["franchises"])
    assert str(untyped["labelled"].system_id) not in listed
    assert str(untyped["blank"].system_id) in listed
    # The mirror.
    listed = _ids(_ok(mode_client("unrestricted").get(UNTYPED))["franchises"])
    assert str(untyped["labelled"].system_id) in listed


# ---------------------------------------------------------------------------
# Empty franchises and series
# ---------------------------------------------------------------------------


@pytest.fixture
def groups(owner_client, db_session):
    """A franchise holding a media entry, one holding none, an empty H-Comic
    franchise (labelled on its create), and two series of the first
    franchise, one holding the media entry and one empty."""
    anime = owner_client.post("/api/anime/", json={"anime_name_en": "Held"}).json()
    held = db_session.get(models.Media, uuid.UUID(anime["system_id"])).franchise_id
    empty = owner_client.post(
        "/api/franchise/", json={"franchise_name_en": "Empty", "franchise_type": "Anime"}
    ).json()
    gated = owner_client.post(
        "/api/franchise/",
        json={"franchise_name_en": "Empty Gated", "franchise_type": "H-Comic"},
    ).json()
    full_series = owner_client.post(
        "/api/series/", json={"franchise_id": str(held), "series_name_en": "Full"}
    ).json()
    empty_series = owner_client.post(
        "/api/series/", json={"franchise_id": str(held), "series_name_en": "Hollow"}
    ).json()
    owner_client.patch(
        f"/api/anime/{anime['system_id']}", json={"series_id": full_series["system_id"]}
    )
    return {
        "held": str(held),
        "empty": empty["system_id"],
        "gated": gated["system_id"],
        "full_series": full_series["system_id"],
        "empty_series": empty_series["system_id"],
    }


def test_lists_every_franchise_and_series_with_no_media_entry(owner_client, groups):
    body = _ok(owner_client.get(EMPTY))
    franchises = _ids(body["franchises"])
    assert {groups["empty"], groups["gated"]} <= franchises
    assert groups["held"] not in franchises
    series = _ids(body["series"])
    assert groups["empty_series"] in series
    assert groups["full_series"] not in series
    assert body["franchise_count"] == len(body["franchises"])
    assert body["series_count"] == len(body["series"])


def test_hides_an_empty_gated_franchise_from_a_mode_that_cannot_see_it(
    mode_client, groups
):
    listed = _ids(_ok(mode_client("borderline").get(EMPTY))["franchises"])
    assert groups["gated"] not in listed
    assert groups["empty"] in listed
    # The mirror.
    listed = _ids(_ok(mode_client("unrestricted").get(EMPTY))["franchises"])
    assert groups["gated"] in listed


def test_nothing_is_deleted(owner_client, db_session, groups):
    franchises = db_session.query(models.Franchise).count()
    series = db_session.query(models.Series).count()
    owner_client.get(EMPTY)
    assert db_session.query(models.Franchise).count() == franchises
    assert db_session.query(models.Series).count() == series


# ---------------------------------------------------------------------------
# Every check
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("route", [WITHOUT, UNTYPED, EMPTY])
def test_writes_no_log_row(owner_client, db_session, route):
    before = db_session.query(models.DataControlLog).count()
    _ok(owner_client.get(route))
    assert db_session.query(models.DataControlLog).count() == before


@pytest.mark.parametrize("route", [WITHOUT, UNTYPED, EMPTY])
def test_needs_manage_pipelines(user_client, owner_client, route):
    assert user_client.get(route).status_code in (401, 403)
    assert owner_client.get(route).status_code == 200


def test_calculate_all_reports_the_counts(owner_client, orphaned, untyped):
    body = owner_client.post("/api/data-control/calculate/all").json()
    assert body["entries_without_franchise"] == 2
    assert body["series_without_franchise"] == 1
    assert body["franchises_without_type"] == 2
    # The untyped franchises hold nothing, and neither do the two series;
    # the franchises the orphaned media entries left are empty too.
    assert body["empty_franchises"] >= 2
    assert body["empty_series"] == 2
    assert "2 media entries and 1 series without a franchise" in body["message"]
    assert "2 franchises without a type" in body["message"]
    assert "with no media entry" in body["message"]


def test_calculate_all_reports_none_when_the_structure_is_whole(owner_client):
    """The mirror: one media entry in its own franchise - nothing to report,
    and the message says nothing about it."""
    owner_client.post("/api/anime/", json={"anime_name_en": "Kept Anime"})
    body = owner_client.post("/api/data-control/calculate/all").json()
    for key in (
        "entries_without_franchise",
        "series_without_franchise",
        "franchises_without_type",
        "empty_franchises",
        "empty_series",
    ):
        assert body[key] == 0, key
    assert "without a franchise" not in body["message"]
    assert "without a type" not in body["message"]
    assert "with no media entry" not in body["message"]
