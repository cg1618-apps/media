"""
The duplicate rules that need the database (R2):

- Find Duplicates' character check: any shared name AND a franchise in
  common through the entries each is cast in.
- Find Duplicates hides a gated type's clusters from a session that cannot
  see the type.
- The Add / Modify duplicate warning's name check, POST /api/<type>/name-matches:
  every name of the form against every name of the type's other media
  entries, ignoring case, spaces and punctuation.

Requires PostgreSQL (the run's own database). See tests/api/conftest.py.
"""

import uuid

import pytest

from app import models
from app.services.domain.duplicates import (
    find_duplicate_characters,
    find_duplicate_franchises,
)

FIND = "/api/data-control/check/duplicates"


# ---------------------------------------------------------------------------
# Characters
# ---------------------------------------------------------------------------


def _franchise(db, name):
    f = models.Franchise(system_id=uuid.uuid4(), franchise_type="Anime", franchise_name_en=name)
    db.add(f)
    db.flush()
    return f


def _anime_in(db, franchise, name):
    a = models.Anime(
        system_id=uuid.uuid4(),
        franchise_id=franchise.system_id,
        anime_name_en=name,
        airing_type="TV",
    )
    db.add(a)
    db.flush()
    return a


def _character_cast_in(db, entry, **names):
    c = models.Character(system_id=uuid.uuid4(), **names)
    db.add(c)
    db.flush()
    db.add(models.CharacterCasting(character_id=c.system_id, media_type="anime", entry_id=entry.system_id))
    db.flush()
    return c


def _cluster_ids(clusters):
    return [{row["system_id"] for row in cluster} for cluster in clusters]


def test_characters_sharing_a_name_and_a_franchise_are_duplicates(db_session):
    f = _franchise(db_session, "Frieren")
    one = _anime_in(db_session, f, "Frieren S1")
    two = _anime_in(db_session, f, "Frieren S2")
    a = _character_cast_in(db_session, one, name_en="Fern")
    b = _character_cast_in(db_session, two, name_cn="菲倫", name_alt="fern, Fern-chan")

    assert _cluster_ids(find_duplicate_characters(db_session)) == [
        {str(a.system_id), str(b.system_id)}
    ]


def test_characters_sharing_a_name_but_no_franchise_are_not_duplicates(db_session):
    """The mirror: the same two names, cast in two franchises."""
    one = _anime_in(db_session, _franchise(db_session, "Frieren"), "Frieren S1")
    two = _anime_in(db_session, _franchise(db_session, "Other"), "Other S1")
    _character_cast_in(db_session, one, name_en="Fern")
    _character_cast_in(db_session, two, name_en="Fern")

    assert find_duplicate_characters(db_session) == []


def test_characters_in_one_franchise_sharing_no_name_are_not_duplicates(db_session):
    f = _franchise(db_session, "Frieren")
    entry = _anime_in(db_session, f, "Frieren S1")
    _character_cast_in(db_session, entry, name_en="Fern")
    _character_cast_in(db_session, entry, name_en="Stark")

    assert find_duplicate_characters(db_session) == []


def test_find_duplicates_reports_collections_and_characters(owner_client, db_session):
    f = _franchise(db_session, "Frieren")
    entry = _anime_in(db_session, f, "Frieren S1")
    _character_cast_in(db_session, entry, name_en="Fern")
    _character_cast_in(db_session, entry, name_en="FERN")
    for _ in range(2):
        db_session.add(models.Collection(system_id=uuid.uuid4(), collection_name_en="Gundam"))
    db_session.flush()

    body = owner_client.get(FIND).json()
    assert len(body["collection"]) == 1
    assert len(body["character"]) == 1


# ---------------------------------------------------------------------------
# Franchises
# ---------------------------------------------------------------------------


def _typed_franchise(db, name, franchise_type):
    f = models.Franchise(
        system_id=uuid.uuid4(), franchise_type=franchise_type, franchise_name_en=name
    )
    db.add(f)
    db.flush()
    return f


def _franchise_clusters(db) -> list[set]:
    return [{row["system_id"] for row in c} for c in find_duplicate_franchises(db)]


def test_an_untyped_franchise_is_compared_by_name_against_every_franchise(db_session):
    untyped = _typed_franchise(db_session, "Fate", None)
    anime = _typed_franchise(db_session, "FATE", "Anime")
    game = _typed_franchise(db_session, "fate", "Game")

    # The untyped franchise joins both typed ones, so all three are one group.
    assert _franchise_clusters(db_session) == [
        {str(untyped.system_id), str(anime.system_id), str(game.system_id)}
    ]


def test_typed_franchises_of_different_types_are_still_not_duplicates(db_session):
    # Mirror: without the untyped franchise the two typed ones never meet.
    _typed_franchise(db_session, "Fate", "Anime")
    _typed_franchise(db_session, "Fate", "Game")
    assert _franchise_clusters(db_session) == []


def test_an_untyped_franchise_sharing_no_name_is_not_a_duplicate(db_session):
    _typed_franchise(db_session, "Fate", None)
    _typed_franchise(db_session, "Tsukihime", "Anime")
    assert _franchise_clusters(db_session) == []


# ---------------------------------------------------------------------------
# Gated types
# ---------------------------------------------------------------------------


@pytest.fixture
def h_comic_pair(owner_client, franchise_for):
    """Two h-comics that are duplicates: their create stamps the type's
    required label, so the set the gate computes over is not empty."""
    franchise_id = str(franchise_for("h-comic").system_id)
    for _ in range(2):
        r = owner_client.post(
            "/api/h-comic/",
            json={"h_comic_name_cn": "同名", "region": "JP", "franchise_id": franchise_id},
        )
        assert r.status_code == 201, r.text


def test_find_duplicates_hides_a_gated_type_from_a_mode_that_cannot_see_it(
    mode_client, h_comic_pair
):
    body = mode_client("borderline").get(FIND).json()
    assert "h_comic" not in body
    assert "anime" in body


def test_find_duplicates_shows_the_gated_type_to_a_mode_that_can(mode_client, h_comic_pair):
    """The mirror, through the same mode-client path."""
    body = mode_client("unrestricted").get(FIND).json()
    assert len(body["h_comic"]) == 1


# ---------------------------------------------------------------------------
# The Add / Modify name check
# ---------------------------------------------------------------------------


def _post(client, route, franchise, payload):
    r = client.post(
        f"/api/{route}/", json={**payload, "franchise_id": str(franchise.system_id)}
    )
    assert r.status_code == 201, r.text
    return r.json()


def _matches(client, route, names, exclude_id=None):
    body = {"names": names}
    if exclude_id:
        body["exclude_id"] = exclude_id
    r = client.post(f"/api/{route}/name-matches", json=body)
    assert r.status_code == 200, r.text
    return r.json()


def test_any_name_matches_any_name_ignoring_case_spaces_and_punctuation(
    owner_client, franchise_for
):
    tv = franchise_for("tv-show")
    stored = _post(owner_client, "tv-shows", tv, {
        "tv_name_en": "Breaking Bad",
        "tv_name_alt": "Bad Breaking, 絕命毒師!",
        "season_part": "S2",
    })
    _post(owner_client, "tv-shows", tv, {"tv_name_en": "Better Call Saul"})

    # The typed CN name meets one piece of the stored Alt list.
    [match] = _matches(owner_client, "tv-shows", {"tv_name_cn": "絕命 毒師", "tv_name_en": "New"})
    assert match["system_id"] == stored["system_id"]
    assert match["public_id"] == stored["public_id"]
    assert match["name"] == "Breaking Bad"
    assert match["season"] == "S2"
    assert match["franchise"]

    # An Alt piece typed in the form meets the stored EN name.
    [match] = _matches(owner_client, "tv-shows", {"tv_name_alt": "Other, breaking-bad"})
    assert match["system_id"] == stored["system_id"]


def test_no_shared_name_is_no_match(owner_client, franchise_for):
    """The mirror: names that only overlap, never equal once folded."""
    _post(
        owner_client,
        "tv-shows",
        franchise_for("tv-show"),
        {"tv_name_en": "Breaking Bad", "tv_name_alt": "Bad Breaking"},
    )
    assert _matches(owner_client, "tv-shows", {"tv_name_en": "Breaking Bad 2", "tv_name_alt": "Bad"}) == []


def test_modify_leaves_the_media_entry_itself_out(owner_client, franchise_for):
    manga = franchise_for("manga")
    one = _post(owner_client, "manga", manga, {"manga_name_en": "Berserk"})
    names = {"manga_name_en": "Berserk"}
    assert [m["system_id"] for m in _matches(owner_client, "manga", names)] == [one["system_id"]]
    assert _matches(owner_client, "manga", names, exclude_id=one["system_id"]) == []

    two = _post(owner_client, "manga", manga, {"manga_name_en": "berserk"})
    assert [m["system_id"] for m in _matches(owner_client, "manga", names, exclude_id=one["system_id"])] == [
        two["system_id"]
    ]


def test_only_the_same_type_is_compared(owner_client, franchise_for):
    _post(owner_client, "movies", franchise_for("movie"), {"movie_name_en": "Dune"})
    assert _matches(owner_client, "book", {"book_name_en": "Dune"}) == []
    assert len(_matches(owner_client, "movies", {"movie_name_en": "Dune"})) == 1


def test_a_blank_form_matches_nothing(owner_client, franchise_for):
    _post(owner_client, "movies", franchise_for("movie"), {"movie_name_en": "!!!"})
    assert _matches(owner_client, "movies", {"movie_name_en": "???", "movie_name_cn": ""}) == []


def test_name_check_hides_a_gated_type_from_a_mode_that_cannot_see_it(mode_client, h_comic_pair):
    names = {"h_comic_name_cn": "同名"}
    assert _matches(mode_client("borderline"), "h-comic", names) == []
    # The mirror, through the same path.
    assert len(_matches(mode_client("unrestricted"), "h-comic", names)) == 2


def test_name_check_needs_manage_catalog(user_client):
    r = user_client.post("/api/movies/name-matches", json={"names": {"movie_name_en": "Dune"}})
    assert r.status_code in (401, 403)
