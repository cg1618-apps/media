"""
Parent-hierarchy resolution: one rule for every media type. The franchise is
resolved first and the series always within it.

Requires PostgreSQL (the run's own database). See tests/api/conftest.py.
"""

import uuid

import pytest

from app import models
from app.services.domain import hierarchy as h
from app.utils.constants import FranchiseType

ENTRY_RESOLVERS = {
    "anime": (h.resolve_anime_parent_hierarchy, FranchiseType.ANIME),
    "movie": (h.resolve_movie_parent_hierarchy, FranchiseType.MOVIE),
    "tv-show": (h.resolve_tv_show_parent_hierarchy, FranchiseType.TV),
    "cartoon": (h.resolve_cartoon_parent_hierarchy, FranchiseType.CARTOON),
    "manga": (h.resolve_manga_parent_hierarchy, FranchiseType.MANGA),
    "book": (h.resolve_book_parent_hierarchy, FranchiseType.BOOK),
    "comic": (h.resolve_comic_parent_hierarchy, FranchiseType.COMIC),
}


@pytest.fixture
def existing(db_session):
    f = models.Franchise(system_id=uuid.uuid4(), franchise_name_en="Cowboy Bebop", franchise_type="Anime")
    s = models.Series(system_id=uuid.uuid4(), franchise_id=f.system_id, series_name_en="Bebop Movies")
    db_session.add_all([f, s])
    db_session.flush()
    return f, s


@pytest.mark.parametrize("key", ENTRY_RESOLVERS)
def test_a_uuid_passes_through_untouched(db_session, existing, key):
    resolve, _ = ENTRY_RESOLVERS[key]
    f, s = existing
    assert resolve(db_session, f.system_id, s.system_id, {}) == (f.system_id, s.system_id)


@pytest.mark.parametrize("key", ENTRY_RESOLVERS)
def test_a_name_in_the_franchise_cell_resolves_case_insensitively(db_session, existing, key):
    resolve, _ = ENTRY_RESOLVERS[key]
    f, _ = existing
    fid, _ = resolve(db_session, "cowboy BEBOP", None, {"en": "Something Else"})
    assert fid == f.system_id


@pytest.mark.parametrize("key", ENTRY_RESOLVERS)
def test_a_blank_franchise_falls_back_to_the_entry_names(db_session, existing, key):
    resolve, _ = ENTRY_RESOLVERS[key]
    f, _ = existing
    fid, _ = resolve(db_session, None, None, {"en": None, "cn": "cowboy bebop"})
    assert fid == f.system_id


@pytest.mark.parametrize("key", ENTRY_RESOLVERS)
def test_an_unknown_franchise_is_created_with_the_type_for_that_media(db_session, key):
    resolve, expected_type = ENTRY_RESOLVERS[key]
    fid, _ = resolve(db_session, None, None, {"en": "Brand New", "cn": "全新"})
    created = db_session.get(models.Franchise, fid)
    assert created.franchise_name_en == "Brand New"
    assert created.franchise_name_cn == "全新"
    assert created.franchise_type == expected_type


@pytest.mark.parametrize("key", ENTRY_RESOLVERS)
def test_a_series_name_resolves_within_the_franchise_or_is_created_there(
    db_session, existing, key
):
    resolve, _ = ENTRY_RESOLVERS[key]
    f, s = existing
    assert resolve(db_session, f.system_id, "bebop movies", {})[1] == s.system_id
    created_id = resolve(db_session, f.system_id, "No Such Series", {})[1]
    created = db_session.get(models.Series, created_id)
    assert created.franchise_id == f.system_id
    assert created.series_name_en == "No Such Series"


def test_a_series_name_of_another_franchise_is_not_matched(db_session, existing):
    """A series of the same name under another franchise is not the entry's:
    the name is matched within the entry's franchise, and created there."""
    _, s = existing
    other = models.Franchise(
        system_id=uuid.uuid4(), franchise_name_en="Trigun", franchise_type="Anime"
    )
    db_session.add(other)
    db_session.flush()
    _, series_id = h.resolve_anime_parent_hierarchy(
        db_session, other.system_id, "Bebop Movies", {}
    )
    assert series_id != s.system_id
    assert db_session.get(models.Series, series_id).franchise_id == other.system_id


def test_a_series_picked_from_another_franchise_is_refused(db_session, existing):
    f, s = existing
    other = models.Franchise(
        system_id=uuid.uuid4(), franchise_name_en="Trigun", franchise_type="Anime"
    )
    db_session.add(other)
    db_session.flush()
    with pytest.raises(h.HierarchyError, match="another franchise"):
        h.resolve_anime_parent_hierarchy(db_session, other.system_id, s.system_id, {})
    # The mirror: the same id under its own franchise.
    assert h.resolve_anime_parent_hierarchy(
        db_session, f.system_id, s.system_id, {}
    ) == (f.system_id, s.system_id)


def test_a_blank_series_is_no_series(db_session, existing):
    f, _ = existing
    assert h.resolve_anime_parent_hierarchy(db_session, f.system_id, "  ", {})[1] is None
    assert db_session.query(models.Series).count() == 1


def test_a_series_name_two_series_share_is_refused(db_session, existing):
    """Older data can hold two series of one name in a franchise; the name
    settles neither."""
    f, _ = existing
    db_session.add(
        models.Series(
            system_id=uuid.uuid4(), franchise_id=f.system_id, series_name_cn="Bebop Movies"
        )
    )
    db_session.flush()
    with pytest.raises(h.HierarchyError, match="matches 2 series"):
        h.resolve_anime_parent_hierarchy(db_session, f.system_id, "bebop movies", {})


def test_anime_movie_resolver_has_no_series(db_session, existing):
    f, _ = existing
    assert h.resolve_anime_movie_parent_hierarchy(db_session, "COWBOY bebop", {}) == f.system_id


def test_an_anime_movie_creates_an_anime_movie_franchise(db_session):
    fid = h.resolve_anime_movie_parent_hierarchy(db_session, None, {"en": "Brand New Film"})
    assert db_session.get(models.Franchise, fid).franchise_type == "Anime Movie"


def test_a_franchise_name_two_franchises_share(db_session, existing):
    """A write route refuses it; a Pull (given its PullLinks) takes none and
    reports the name."""
    twin = models.Franchise(
        system_id=uuid.uuid4(), franchise_name_cn="Cowboy Bebop", franchise_type="Anime"
    )
    db_session.add(twin)
    db_session.flush()
    with pytest.raises(h.HierarchyError, match="matches 2 franchises; pick one"):
        h.resolve_franchise(db_session, "cowboy bebop", {}, "anime")
    # The entry's own names, when the cell is blank, are judged the same way.
    with pytest.raises(h.HierarchyError, match="matches 2 franchises"):
        h.resolve_franchise(db_session, None, {"en": "Cowboy Bebop"}, "anime")
    links = h.PullLinks("Anime")
    assert h.resolve_franchise(db_session, "cowboy bebop", {}, "anime", links) is None
    assert links.empty == [
        "Anime: franchise name 'cowboy bebop' matches 2 franchises; franchise left empty"
    ]
    assert db_session.query(models.Franchise).count() == 2


def test_a_pull_reports_the_groups_it_creates(db_session, existing):
    f, _ = existing
    links = h.PullLinks("Anime")
    fid, _ = h.resolve_anime_parent_hierarchy(
        db_session, "Brand New", "Season One", {}, links
    )
    assert links.created == [
        "Anime: franchise 'Brand New' created (Anime)",
        "Anime: series 'Season One' created",
    ]
    assert fid != f.system_id


def test_acg_is_not_a_franchise_type():
    """ACG split into Anime and Manga, matching the media types."""
    assert "ACG" not in {t.value for t in FranchiseType}
    assert h.FRANCHISE_TYPE_FOR["anime"] is FranchiseType.ANIME
    assert h.FRANCHISE_TYPE_FOR["anime-movie"] is FranchiseType.ANIME_MOVIE
    assert h.FRANCHISE_TYPE_FOR["manga"] is FranchiseType.MANGA


def test_the_dropdown_offers_exactly_the_twelve_franchise_types():
    """Every stamped type is one the dropdown offers, and the dropdown offers
    nothing the writes refuse."""
    from app.utils.constants import FRANCHISE_TYPES

    assert {t.value for t in h.FRANCHISE_TYPE_FOR.values()} <= set(FRANCHISE_TYPES)
    assert set(FRANCHISE_TYPES) == h.FRANCHISE_TYPE_VALUES
    assert len(FRANCHISE_TYPES) == 12
    assert "Anime Movie" in FRANCHISE_TYPES


@pytest.mark.parametrize(
    "value, problem",
    [
        ("Anime Film", "not a franchise type"),
        ("Anime, ACG", "not a franchise type"),
        ("Anime, H-Comic", "one family"),
        ("", "at least one type"),
        (None, "at least one type"),
    ],
)
def test_a_franchise_type_outside_the_twelve_or_none_is_refused(value, problem):
    with pytest.raises(ValueError, match=problem):
        h.check_franchise_types(value)


def test_the_twelve_franchise_types_pass():
    """The mirror: every type alone, two of one family together, and an
    untyped franchise where none is required (a Pull)."""
    for franchise_type in h.FRANCHISE_TYPE_VALUES:
        h.check_franchise_types(franchise_type)
    h.check_franchise_types("Anime, Manga, Game")
    h.check_franchise_types(None, required=False)


# ---------------------------------------------------------------------------
# franchise_name_alt / series_name_alt are comma-separated lists
# ---------------------------------------------------------------------------


@pytest.fixture
def listed(db_session):
    f = models.Franchise(
        system_id=uuid.uuid4(),
        franchise_name_en="Cowboy Bebop",
        franchise_name_alt="CB, Space Cowboys",
        franchise_type="Anime",
    )
    s = models.Series(
        system_id=uuid.uuid4(),
        franchise_id=f.system_id,
        series_name_en="Bebop Movies",
        series_name_alt="BM, Bebop Films",
    )
    db_session.add_all([f, s])
    db_session.flush()
    return f, s


@pytest.mark.parametrize("key", ENTRY_RESOLVERS)
def test_a_franchise_name_matching_one_alt_fragment_resolves(db_session, listed, key):
    resolve, _ = ENTRY_RESOLVERS[key]
    f, _ = listed
    assert resolve(db_session, "space COWBOYS", None, {})[0] == f.system_id
    assert resolve(db_session, None, None, {"en": "cb"})[0] == f.system_id


@pytest.mark.parametrize("key", ENTRY_RESOLVERS)
def test_a_name_no_alt_fragment_holds_still_creates_a_franchise(db_session, listed, key):
    # Mirror. "Space" is inside a fragment and "CB, Space Cowboys" is the
    # whole stored value; neither is one of its names.
    resolve, _ = ENTRY_RESOLVERS[key]
    f, _ = listed
    for name in ("Space", "CB, Space Cowboys"):
        fid, _ = resolve(db_session, name, None, {})
        assert fid != f.system_id
    assert db_session.query(models.Franchise).count() == 3


def test_a_like_wildcard_in_a_name_is_literal(db_session, listed):
    f, _ = listed
    fid = h.resolve_anime_parent_hierarchy(db_session, "Cowboy%", None, {})[0]
    assert fid != f.system_id


@pytest.mark.parametrize("key", ENTRY_RESOLVERS)
def test_a_series_name_matching_one_alt_fragment_resolves(db_session, listed, key):
    resolve, _ = ENTRY_RESOLVERS[key]
    f, s = listed
    assert resolve(db_session, f.system_id, "bebop films", {})[1] == s.system_id
    # Mirror: a fragment of the franchise's list is not one of the series'.
    assert resolve(db_session, f.system_id, "Space Cowboys", {})[1] != s.system_id


def test_an_anime_saved_under_an_alt_fragment_joins_that_franchise(owner_client, listed):
    """The write path the Add form takes, end to end: no franchise picked, so
    the entry's own names are looked up - and its alt list is split too."""
    f, _ = listed
    response = owner_client.post(
        "/api/anime/", json={"anime_name_en": "Bebop TV", "anime_name_alt": "Bebop 1998, CB"}
    )
    assert response.status_code == 201, response.text
    assert response.json()["franchise_id"] == str(f.system_id)


def test_an_anime_whose_names_hold_no_fragment_gets_a_new_franchise(
    owner_client, db_session, listed
):
    # Mirror: "Space" sits inside one of the franchise's fragments, and the
    # entry's one alt name is two of the franchise's run together.
    f, _ = listed
    response = owner_client.post(
        "/api/anime/", json={"anime_name_en": "Space", "anime_name_alt": "Space Cowboys CB"}
    )
    assert response.status_code == 201, response.text
    assert response.json()["franchise_id"] != str(f.system_id)
    assert db_session.query(models.Franchise).count() == 2
