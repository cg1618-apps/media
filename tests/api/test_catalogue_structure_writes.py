"""
The catalogue-structure rules on the write routes:

- a franchise's type names one or more of the twelve franchise types and
  nothing else, on create, PUT and PATCH (judged on the result);
- a series needs a franchise, named by id, on create, PUT and PATCH, and
  shares no name with another series of that franchise;
- a media entry's series sits within the media entry's franchise: one picked
  from another franchise is refused, a typed name is matched within the
  franchise and created there when none matches.

Every refusal is a 422. Requires PostgreSQL (the run's own database). See
tests/api/conftest.py.
"""

import uuid

import pytest

from app import models
from app.registry import MEDIA_REGISTRY
from app.services.domain.hierarchy import PullLinks, resolve_franchise

# ---------------------------------------------------------------------------
# Franchise type
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("franchise_type", ["Anime Film", "Anime, Novel", None, ""])
def test_a_franchise_created_without_one_of_the_twelve_types_is_refused(
    owner_client, db_session, franchise_type
):
    body = {"franchise_name_en": "Refused", "franchise_type": franchise_type}
    response = owner_client.post("/api/franchise/", json=body)
    assert response.status_code == 422, response.text
    assert db_session.query(models.Franchise).count() == 0


@pytest.mark.parametrize("franchise_type", ["Anime, Manga", "Anime Movie"])
def test_a_franchise_created_with_types_of_the_twelve_is_kept(owner_client, franchise_type):
    """The mirror of the refusal above, through the same route."""
    body = {"franchise_name_en": "Kept", "franchise_type": franchise_type}
    response = owner_client.post("/api/franchise/", json=body)
    assert response.status_code == 200, response.text
    assert response.json()["franchise_type"] == franchise_type


def test_an_anime_movie_creates_an_anime_movie_franchise(db_session):
    """The Pull's name search: a name matching no franchise creates one,
    typed for the media type."""
    resolve = MEDIA_REGISTRY["anime_movie"].resolve_hierarchy
    franchise_id, _ = resolve(db_session, None, None, {"en": "Brand New Film"})
    franchise = db_session.get(models.Franchise, uuid.UUID(str(franchise_id)))
    assert franchise.franchise_type == "Anime Movie"


# ---------------------------------------------------------------------------
# A franchise name matching two or more franchises
# ---------------------------------------------------------------------------


@pytest.fixture
def twins(db_session):
    """Two franchises sharing the name "Twin Saga" - the set the refusal
    computes over is not empty."""
    rows = [
        models.Franchise(
            system_id=uuid.uuid4(), franchise_name_en="Twin Saga", franchise_type="Game"
        ),
        models.Franchise(
            system_id=uuid.uuid4(), franchise_name_cn="twin saga", franchise_type="Game"
        ),
    ]
    db_session.add_all(rows)
    db_session.flush()
    return rows


def test_a_typed_franchise_name_two_franchises_share_is_refused(
    owner_client, db_session, twins, sample_franchise
):
    """A PATCH body may name the franchise by text; create bodies take an id."""
    created = owner_client.post(
        "/api/game/",
        json={"game_name_en": "Twin Game", "franchise_id": str(sample_franchise.system_id)},
    ).json()
    url = f"/api/game/{created['system_id']}"
    response = owner_client.patch(url, json={"franchise_id": "Twin Saga"})
    assert response.status_code == 422, response.text
    assert "matches 2 franchises; pick one from the list" in response.json()["detail"]
    assert db_session.query(models.Franchise).count() == 3


def test_a_franchise_found_by_the_media_entry_names_two_share_is_refused(
    db_session, twins
):
    """The Pull's name search: the link is left empty and reported."""
    links = PullLinks("Game")
    found = resolve_franchise(db_session, None, {"en": "Twin Saga"}, "game", links)
    assert found is None
    assert "matches 2 franchises" in links.empty[0]
    assert db_session.query(models.Franchise).count() == 2


def test_a_franchise_name_one_franchise_has_is_used(
    owner_client, db_session, twins, sample_franchise
):
    """The mirror: one of the twins renamed, the name matches one."""
    twins[1].franchise_name_cn = "Other Saga"
    db_session.flush()
    created = owner_client.post(
        "/api/game/",
        json={"game_name_en": "Twin Game", "franchise_id": str(sample_franchise.system_id)},
    ).json()
    url = f"/api/game/{created['system_id']}"
    response = owner_client.patch(url, json={"franchise_id": "Twin Saga"})
    assert response.status_code == 200, response.text
    assert response.json()["franchise_id"] == str(twins[0].system_id)


# ---------------------------------------------------------------------------
# A series needs a franchise
# ---------------------------------------------------------------------------


def test_a_series_created_without_a_franchise_is_refused(owner_client, db_session):
    response = owner_client.post("/api/series/", json={"series_name_en": "Orphan"})
    assert response.status_code == 422, response.text
    assert "needs a franchise" in response.json()["detail"]
    # Nothing was found or created for it by its own names.
    assert db_session.query(models.Franchise).count() == 0
    assert db_session.query(models.Series).count() == 0


def test_a_series_naming_an_unknown_franchise_is_refused(owner_client):
    body = {"series_name_en": "Lost", "franchise_id": str(uuid.uuid4())}
    response = owner_client.post("/api/series/", json=body)
    assert response.status_code == 422, response.text


def test_a_series_patch_naming_a_franchise_by_name_is_refused(
    owner_client, sample_series, sample_franchise
):
    url = f"/api/series/{sample_series.system_id}"
    response = owner_client.patch(url, json={"franchise_id": "Test Franchise"})
    assert response.status_code == 422, response.text
    # The mirror: the same franchise by id.
    response = owner_client.patch(url, json={"franchise_id": str(sample_franchise.system_id)})
    assert response.status_code == 200, response.text


def test_a_series_patch_clearing_its_franchise_is_refused(owner_client, sample_series):
    url = f"/api/series/{sample_series.system_id}"
    response = owner_client.patch(url, json={"franchise_id": None})
    assert response.status_code == 422, response.text


def test_a_franchise_less_series_is_fixed_by_a_save_that_names_one(
    owner_client, db_session, sample_franchise
):
    orphan = models.Series(system_id=uuid.uuid4(), series_name_en="Orphan")
    db_session.add(orphan)
    db_session.flush()
    url = f"/api/series/{orphan.system_id}"
    assert owner_client.patch(url, json={"series_name_cn": "孤兒"}).status_code == 422
    response = owner_client.patch(url, json={"franchise_id": str(sample_franchise.system_id)})
    assert response.status_code == 200, response.text
    assert response.json()["franchise_id"] == str(sample_franchise.system_id)


# ---------------------------------------------------------------------------
# A series name is unique within its franchise
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "names",
    [
        {"series_name_en": "test series"},
        {"series_name_cn": "Test Series"},
        {"series_name_en": "Other", "series_name_alt": "Spin-off, TEST SERIES"},
    ],
)
def test_a_series_sharing_a_name_in_its_franchise_is_refused(
    owner_client, db_session, sample_series, sample_franchise, names
):
    body = {"franchise_id": str(sample_franchise.system_id), **names}
    response = owner_client.post("/api/series/", json=body)
    assert response.status_code == 422, response.text
    assert "already named" in response.json()["detail"]
    assert db_session.query(models.Series).count() == 1


def test_the_same_series_name_in_another_franchise_is_kept(
    owner_client, db_session, sample_series
):
    """The mirror: the name clashes only within one franchise."""
    other = models.Franchise(
        system_id=uuid.uuid4(), franchise_name_en="Other", franchise_type="Anime"
    )
    db_session.add(other)
    db_session.flush()
    body = {"franchise_id": str(other.system_id), "series_name_en": "Test Series"}
    response = owner_client.post("/api/series/", json=body)
    assert response.status_code == 201, response.text


def test_a_series_renamed_onto_a_sibling_is_refused(
    owner_client, db_session, sample_series, sample_franchise
):
    sibling = models.Series(
        system_id=uuid.uuid4(),
        franchise_id=sample_franchise.system_id,
        series_name_en="Sibling",
    )
    db_session.add(sibling)
    db_session.flush()
    url = f"/api/series/{sibling.system_id}"
    response = owner_client.patch(url, json={"series_name_alt": "x, Test Series"})
    assert response.status_code == 422, response.text
    response = owner_client.put(
        url,
        json={"franchise_id": str(sample_franchise.system_id), "series_name_en": "TEST SERIES"},
    )
    assert response.status_code == 422, response.text
    # Saving a series under its own names is not a clash with itself.
    response = owner_client.patch(
        f"/api/series/{sample_series.system_id}", json={"series_name_en": "Test Series"}
    )
    assert response.status_code == 200, response.text


# ---------------------------------------------------------------------------
# A media entry's series sits within its franchise
# ---------------------------------------------------------------------------


@pytest.fixture
def other_franchise(db_session):
    f = models.Franchise(
        system_id=uuid.uuid4(), franchise_name_en="Elsewhere", franchise_type="Anime"
    )
    db_session.add(f)
    db_session.flush()
    return f


def test_a_series_of_another_franchise_is_refused_on_create(
    owner_client, db_session, sample_series, other_franchise
):
    body = {
        "anime_name_en": "Misplaced",
        "franchise_id": str(other_franchise.system_id),
        "series_id": str(sample_series.system_id),
    }
    response = owner_client.post("/api/anime/", json=body)
    assert response.status_code == 422, response.text
    assert "another franchise" in response.json()["detail"]
    assert db_session.query(models.Anime).count() == 0


def test_a_series_of_its_own_franchise_is_kept(
    owner_client, sample_series, sample_franchise
):
    """The mirror, through the same route."""
    body = {
        "anime_name_en": "Placed",
        "franchise_id": str(sample_franchise.system_id),
        "series_id": str(sample_series.system_id),
    }
    response = owner_client.post("/api/anime/", json=body)
    assert response.status_code == 201, response.text
    assert response.json()["series_id"] == str(sample_series.system_id)


def test_a_series_picked_from_another_franchise_is_refused_on_patch(
    owner_client, sample_series, other_franchise
):
    created = owner_client.post(
        "/api/manga/",
        json={"manga_name_en": "Moved", "franchise_id": str(other_franchise.system_id)},
    ).json()
    response = owner_client.patch(
        f"/api/manga/{created['system_id']}",
        json={"series_id": str(sample_series.system_id)},
    )
    assert response.status_code == 422, response.text


def test_a_typed_series_name_is_matched_within_the_franchise(
    owner_client, sample_series, sample_franchise
):
    created = owner_client.post(
        "/api/movies/",
        json={"movie_name_en": "Typed", "franchise_id": str(sample_franchise.system_id)},
    ).json()
    response = owner_client.patch(
        f"/api/movies/{created['system_id']}", json={"series_id": "TEST series"}
    )
    assert response.status_code == 200, response.text
    assert response.json()["series_id"] == str(sample_series.system_id)


def test_a_typed_series_name_nothing_matches_is_created_under_the_franchise(
    owner_client, db_session, sample_series, other_franchise
):
    """sample_series is named "Test Series" but sits in another franchise, so
    the name makes a new series under the media entry's own - every name
    field filled from the media entry's names, the way a new franchise is."""
    created = owner_client.post(
        "/api/anime/",
        json={
            "anime_name_en": "Typed",
            "anime_name_cn": "打字",
            "anime_name_roman": "Taipu",
            "anime_name_jp": "タイプ",
            "anime_name_alt": "T1, T2",
            "franchise_id": str(other_franchise.system_id),
        },
    ).json()
    response = owner_client.patch(
        f"/api/anime/{created['system_id']}", json={"series_id": "Test Series"}
    )
    assert response.status_code == 200, response.text
    series = db_session.get(models.Series, uuid.UUID(response.json()["series_id"]))
    assert series.system_id != sample_series.system_id
    assert series.franchise_id == other_franchise.system_id
    assert (
        series.series_name_en,
        series.series_name_cn,
        series.series_name_roman,
        series.series_name_jp,
        series.series_name_alt,
    ) == ("Typed", "打字", "Taipu", "タイプ", "T1, T2")
