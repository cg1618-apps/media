"""
Single-Entry Groups, a Calculate & Fix run: franchises whose one media entry
is a Movie or Anime Movie, series holding exactly one media entry of any
type, and collections holding exactly one franchise.

GET  /api/data-control/check/alone-groups
POST /api/data-control/check/alone-groups/{kind}/{system_id}/reviewed

Some groups are legitimately single, so a group can be marked reviewed: its
`alone_reviewed_media_id` (a collection's `alone_reviewed_franchise_id`)
records WHICH lone member was reviewed, and the group stays hidden only while
that same member is still its only one.

Requires PostgreSQL (the run's own database). See tests/api/conftest.py.
"""

import uuid

from app import models

URL = "/api/data-control/check/alone-groups"


def _franchise(db_session, name):
    f = models.Franchise(system_id=uuid.uuid4(), franchise_type="Anime", franchise_name_en=name)
    db_session.add(f)
    db_session.flush()
    return f


def _series(db_session, franchise, name):
    s = models.Series(system_id=uuid.uuid4(), franchise_id=franchise.system_id, series_name_en=name)
    db_session.add(s)
    db_session.flush()
    return s


def _movie(db_session, franchise, name):
    m = models.Movies(system_id=uuid.uuid4(), movie_name_en=name, franchise_id=franchise.system_id)
    db_session.add(m)
    db_session.flush()
    return m


def _collection(db_session, name, *franchises):
    c = models.Collection(system_id=uuid.uuid4(), collection_name_en=name)
    db_session.add(c)
    db_session.flush()
    for franchise in franchises:
        franchise.collection_id = c.system_id
    db_session.flush()
    return c


def _anime(db_session, franchise, name, series=None):
    a = models.Anime(system_id=uuid.uuid4(), anime_name_en=name, franchise_id=franchise.system_id)
    if series is not None:
        a.series_id = series.system_id
    db_session.add(a)
    db_session.flush()
    return a


def _listed(owner_client, kind):
    res = owner_client.get(URL)
    assert res.status_code == 200, res.text
    return {g["system_id"]: g for g in res.json()[kind]}


def test_a_franchise_whose_lone_entry_is_a_movie_is_listed(owner_client, db_session):
    franchise = _franchise(db_session, "Lonely")
    movie = _movie(db_session, franchise, "Only Child")

    group = _listed(owner_client, "franchise")[str(franchise.system_id)]
    assert group["public_id"] == franchise.public_id
    assert group["display_name"] == "Lonely"
    assert group["entry"] == {
        "system_id": str(movie.system_id),
        "media_type": "movie",
        "public_id": movie.public_id,
        "display_name": "Only Child",
    }


def test_a_franchise_whose_lone_entry_is_an_anime_movie_is_listed(owner_client, db_session):
    franchise = _franchise(db_session, "Film Only")
    film = models.AnimeMovies(system_id=uuid.uuid4(), anime_movie_name_en="Solo Film",
                             franchise_id=franchise.system_id)
    db_session.add(film)
    db_session.flush()

    group = _listed(owner_client, "franchise")[str(franchise.system_id)]
    assert group["entry"]["media_type"] == "anime-movie"


def test_a_franchise_whose_lone_entry_is_another_type_is_not_listed(owner_client, db_session):
    # Mirror in the same response: the movie franchise IS listed, so the
    # anime franchise's absence is the type rule, not an empty report.
    anime_only = _franchise(db_session, "Anime Only")
    series = _series(db_session, anime_only, "Anime Only Series")
    _anime(db_session, anime_only, "Lone Anime", series=series)
    movie_only = _franchise(db_session, "Movie Only")
    _movie(db_session, movie_only, "Lone Movie")

    listed = _listed(owner_client, "franchise")
    assert str(anime_only.system_id) not in listed
    assert str(movie_only.system_id) in listed
    # The series rule takes any type.
    assert str(series.system_id) in _listed(owner_client, "series")


def test_the_lone_entry_of_a_series_may_be_of_any_type(owner_client, db_session):
    franchise = _franchise(db_session, "Gamey")
    series = _series(db_session, franchise, "Game Series")
    game = models.Game(system_id=uuid.uuid4(), game_name_en="Solo Game",
                       franchise_id=franchise.system_id, series_id=series.system_id)
    db_session.add(game)
    db_session.flush()

    group = _listed(owner_client, "series")[str(series.system_id)]
    assert group["entry"]["media_type"] == "game"


def test_a_group_with_two_entries_is_not_listed(owner_client, db_session):
    # Mirror case in the same response: `single` IS listed, so the absence of
    # `pair` is the count working, not an empty table.
    pair = _franchise(db_session, "Pair")
    _movie(db_session, pair, "First")
    _movie(db_session, pair, "Second")
    single = _franchise(db_session, "Single")
    _movie(db_session, single, "Alone")

    listed = _listed(owner_client, "franchise")
    assert str(pair.system_id) not in listed
    assert str(single.system_id) in listed


def test_a_collection_with_one_franchise_is_listed(owner_client, db_session):
    lone = _franchise(db_session, "Lone Member")
    collection = _collection(db_session, "Umbrella", lone)
    pair = _collection(
        db_session, "Pair Umbrella",
        _franchise(db_session, "Member A"), _franchise(db_session, "Member B"),
    )

    listed = _listed(owner_client, "collection")
    group = listed[str(collection.system_id)]
    assert group["public_id"] == collection.public_id
    assert group["display_name"] == "Umbrella"
    assert group["franchise"] == {
        "system_id": str(lone.system_id),
        "public_id": lone.public_id,
        "display_name": "Lone Member",
    }
    assert str(pair.system_id) not in listed


def test_a_reviewed_collection_is_hidden_until_its_franchise_is_swapped(
    owner_client, db_session
):
    first = _franchise(db_session, "First Member")
    collection = _collection(db_session, "Reviewed Umbrella", first)

    res = owner_client.post(f"{URL}/collection/{collection.system_id}/reviewed")
    assert res.status_code == 200, res.text
    db_session.refresh(collection)
    assert collection.alone_reviewed_franchise_id == first.system_id
    assert str(collection.system_id) not in _listed(owner_client, "collection")

    first.collection_id = None
    second = _franchise(db_session, "Second Member")
    second.collection_id = collection.system_id
    db_session.flush()

    group = _listed(owner_client, "collection")[str(collection.system_id)]
    assert group["franchise"]["system_id"] == str(second.system_id)


def test_reviewing_a_collection_without_exactly_one_franchise_is_refused(
    owner_client, db_session
):
    collection = _collection(
        db_session, "Two Members",
        _franchise(db_session, "Member One"), _franchise(db_session, "Member Two"),
    )
    res = owner_client.post(f"{URL}/collection/{collection.system_id}/reviewed")
    assert res.status_code == 409
    db_session.refresh(collection)
    assert collection.alone_reviewed_franchise_id is None


def test_a_series_whose_lone_entry_is_hidden_is_left_out_for_that_mode(
    owner_client, mode_client, db_session, franchise_for
):
    """Borderline cannot see H-Comic. The h-comic carries its required label
    (its create stamped it), so the gate has something to refuse; the mirror
    is the same series listed for unrestricted."""
    h_comic = owner_client.post(
        "/api/h-comic/",
        json={
            "h_comic_name_cn": "Lone H-Comic",
            "region": "KR",
            "franchise_id": str(franchise_for("h-comic").system_id),
        },
    ).json()
    media = db_session.get(models.Media, uuid.UUID(h_comic["system_id"]))
    series = _series(db_session, db_session.get(models.Franchise, media.franchise_id), "H Series")
    media.series_id = series.system_id
    db_session.flush()

    hidden = mode_client("borderline").get(URL).json()["series"]
    assert str(series.system_id) not in {g["system_id"] for g in hidden}
    shown = mode_client("unrestricted").get(URL).json()["series"]
    assert str(series.system_id) in {g["system_id"] for g in shown}


def test_an_empty_group_is_not_listed(owner_client, db_session):
    empty = _franchise(db_session, "Empty")
    assert str(empty.system_id) not in _listed(owner_client, "franchise")


def test_a_reviewed_group_is_hidden(owner_client, db_session):
    franchise = _franchise(db_session, "Reviewed")
    anime = _movie(db_session, franchise, "Kept Alone")

    res = owner_client.post(f"{URL}/franchise/{franchise.system_id}/reviewed")
    assert res.status_code == 200, res.text
    db_session.refresh(franchise)
    assert franchise.alone_reviewed_media_id == anime.system_id
    assert str(franchise.system_id) not in _listed(owner_client, "franchise")


def test_a_reviewed_group_returns_when_its_lone_entry_is_swapped(owner_client, db_session):
    franchise = _franchise(db_session, "Swapped")
    first = _movie(db_session, franchise, "First Child")
    assert owner_client.post(f"{URL}/franchise/{franchise.system_id}/reviewed").status_code == 200
    assert str(franchise.system_id) not in _listed(owner_client, "franchise")

    # The reviewed entry leaves and another takes its place: still one entry,
    # but not the one that was reviewed.
    first.franchise_id = None
    db_session.flush()
    second = _movie(db_session, franchise, "Second Child")

    group = _listed(owner_client, "franchise")[str(franchise.system_id)]
    assert group["entry"]["system_id"] == str(second.system_id)


def test_reviewing_a_series(owner_client, db_session):
    franchise = _franchise(db_session, "Has Series")
    series = _series(db_session, franchise, "Single Series")
    _anime(db_session, franchise, "In Series", series=series)
    _anime(db_session, franchise, "Outside Series")

    assert str(series.system_id) in _listed(owner_client, "series")
    assert owner_client.post(f"{URL}/series/{series.system_id}/reviewed").status_code == 200
    assert str(series.system_id) not in _listed(owner_client, "series")


def test_reviewing_a_group_without_exactly_one_entry_is_refused(owner_client, db_session):
    franchise = _franchise(db_session, "Two Now")
    _anime(db_session, franchise, "A")
    _anime(db_session, franchise, "B")
    res = owner_client.post(f"{URL}/franchise/{franchise.system_id}/reviewed")
    assert res.status_code == 409
    db_session.refresh(franchise)
    assert franchise.alone_reviewed_media_id is None


def test_reviewing_an_unknown_group_or_kind(owner_client, db_session):
    assert owner_client.post(f"{URL}/franchise/{uuid.uuid4()}/reviewed").status_code == 404
    assert owner_client.post(f"{URL}/collection/{uuid.uuid4()}/reviewed").status_code == 404
    assert owner_client.post(f"{URL}/universe/{uuid.uuid4()}/reviewed").status_code == 422


def test_needs_manage_pipelines(user_client, db_session):
    franchise = _franchise(db_session, "Guarded")
    assert user_client.get(URL).status_code in (401, 403)
    res = user_client.post(f"{URL}/franchise/{franchise.system_id}/reviewed")
    assert res.status_code in (401, 403)
