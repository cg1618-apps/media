"""
Pull and the catalogue structure: one name-lookup rule for the franchise,
series and collection cells, and nothing done silently.

- An entry tab's franchise cell (Anime's too) names a franchise of the media
  entry's family; none matching -> one is created, typed for the media type.
- Its series cell names a series within that franchise; none matching -> one
  is created under the franchise.
- The Series tab's franchise cell: blank, unknown or ambiguous -> the series
  restores without a franchise, and none is created.
- A name matching two or more records leaves the link empty.
- A Franchise row typed outside the twelve types is skipped; a blank type
  restores untyped. A Series row sharing a name in its franchise is skipped.

Every created group goes into created_entities, every empty link into
empty_links (a warning), every skipped row into unresolved_refs.

Requires PostgreSQL (the run's own database). See tests/api/conftest.py.
"""

import uuid

import pytest

from app import models
from app.services.pipelines import pull


@pytest.fixture
def sheet(monkeypatch):
    def _install(headers, rows):
        monkeypatch.setattr(pull, "get_all_raw_rows", lambda tab: [headers] + rows)

    return _install


@pytest.fixture
def bebop(db_session):
    f = models.Franchise(
        system_id=uuid.uuid4(), franchise_name_en="Cowboy Bebop", franchise_type="Anime"
    )
    db_session.add(f)
    db_session.flush()
    s = models.Series(
        system_id=uuid.uuid4(), franchise_id=f.system_id, series_name_en="Bebop TV"
    )
    db_session.add(s)
    db_session.flush()
    return f, s


def _anime(db_session, name):
    return db_session.query(models.Anime).filter_by(anime_name_en=name).one()


ANIME = ["anime_name_en", "franchise_id", "series_id"]


def test_an_anime_row_naming_an_unknown_franchise_creates_it(db_session, sheet):
    sheet(ANIME, [["Trigun TV", "Trigun", ""]])
    result = pull.execute_pull_specific(db_session, "Anime", log_action=False)

    assert result["rows_skipped"] == 0, result
    franchise = db_session.get(models.Franchise, _anime(db_session, "Trigun TV").franchise_id)
    assert franchise.franchise_name_en == "Trigun"
    assert franchise.franchise_type == "Anime"
    assert "Anime: franchise 'Trigun' created (Anime)" in result["created_entities"]
    assert result["empty_links"] == []


def test_an_anime_row_naming_a_known_franchise_joins_it(db_session, sheet, bebop):
    """The mirror: nothing created, nothing reported."""
    franchise, _ = bebop
    sheet(ANIME, [["Bebop Movie", "cowboy bebop", ""]])
    result = pull.execute_pull_specific(db_session, "Anime", log_action=False)
    assert _anime(db_session, "Bebop Movie").franchise_id == franchise.system_id
    assert result["created_entities"] == []
    assert db_session.query(models.Franchise).count() == 1


def test_a_franchise_name_two_franchises_share_leaves_the_link_empty(
    db_session, sheet, bebop
):
    db_session.add(
        models.Franchise(
            system_id=uuid.uuid4(), franchise_name_cn="Cowboy Bebop", franchise_type="Anime"
        )
    )
    db_session.flush()
    sheet(ANIME, [["Bebop Movie", "Cowboy Bebop", ""]])
    result = pull.execute_pull_specific(db_session, "Anime", log_action=False)

    assert _anime(db_session, "Bebop Movie").franchise_id is None
    assert result["empty_links"] == [
        "Anime: franchise name 'Cowboy Bebop' matches 2 franchises; franchise left empty"
    ]
    assert db_session.query(models.Franchise).count() == 2


def test_a_series_name_is_matched_within_the_franchise(db_session, sheet, bebop):
    franchise, series = bebop
    sheet(ANIME, [["Session 1", "Cowboy Bebop", "bebop tv"]])
    result = pull.execute_pull_specific(db_session, "Anime", log_action=False)
    assert _anime(db_session, "Session 1").series_id == series.system_id
    assert result["created_entities"] == []


def test_an_unknown_series_name_is_created_under_the_franchise(db_session, sheet, bebop):
    franchise, series = bebop
    sheet(
        ["anime_name_en", "anime_name_cn", "franchise_id", "series_id"],
        [["Movie 1", "電影一", "Cowboy Bebop", "Bebop Films"]],
    )
    result = pull.execute_pull_specific(db_session, "Anime", log_action=False)

    created = db_session.get(models.Series, _anime(db_session, "Movie 1").series_id)
    assert created.system_id != series.system_id
    assert created.franchise_id == franchise.system_id
    # Named from the media entry, the way a new franchise is.
    assert (created.series_name_en, created.series_name_cn) == ("Movie 1", "電影一")
    assert (
        "Anime: series 'Movie 1' created for 'Bebop Films'" in result["created_entities"]
    )


def test_a_series_of_another_franchise_is_left_empty(db_session, sheet, bebop):
    """A series cell naming, by id, a series of another franchise."""
    _, series = bebop
    sheet(ANIME, [["Trigun TV", "Trigun", str(series.system_id)]])
    result = pull.execute_pull_specific(db_session, "Anime", log_action=False)

    assert _anime(db_session, "Trigun TV").series_id is None
    assert len(result["empty_links"]) == 1
    assert "another franchise" in result["empty_links"][0]


SERIES = ["series_name_en", "franchise_id"]


@pytest.mark.parametrize("cell, said", [("", "blank franchise"), ("Nowhere", "unknown")])
def test_a_series_row_without_a_found_franchise_restores_without_one(
    db_session, sheet, cell, said
):
    sheet(SERIES, [["Drifting", cell]])
    result = pull.execute_pull_specific(db_session, "Series", log_action=False)

    series = db_session.query(models.Series).filter_by(series_name_en="Drifting").one()
    assert series.franchise_id is None
    assert db_session.query(models.Franchise).count() == 0
    assert len(result["empty_links"]) == 1
    assert said in result["empty_links"][0]
    assert result["rows_skipped"] == 0


def test_a_series_row_sharing_a_name_in_its_franchise_is_skipped(db_session, sheet, bebop):
    franchise, _ = bebop
    sheet(SERIES, [["BEBOP TV", str(franchise.system_id)], ["Bebop Films", str(franchise.system_id)]])
    result = pull.execute_pull_specific(db_session, "Series", log_action=False)

    assert result["rows_skipped"] == 1, result
    assert any("already named" in ref for ref in result["unresolved_refs"])
    # The mirror: the other row, with a name of its own, restores.
    names = {s.series_name_en for s in db_session.query(models.Series)}
    assert names == {"Bebop TV", "Bebop Films"}


FRANCHISE = ["franchise_name_en", "franchise_type"]


def test_a_franchise_row_typed_outside_the_twelve_is_skipped(db_session, sheet):
    sheet(
        FRANCHISE,
        [
            ["Film Saga", "Anime Film"],
            ["Typed Saga", "Movie, TV"],
            ["Movie Saga", "Anime, Anime Movie"],
            ["Bare Saga", ""],
        ],
    )
    result = pull.execute_pull_specific(db_session, "Franchise", log_action=False)

    assert result["rows_skipped"] == 1, result
    assert any("'Anime Film' is not a franchise type" in r for r in result["unresolved_refs"])
    names = {
        f.franchise_name_en: f.franchise_type for f in db_session.query(models.Franchise)
    }
    # The mirror rows: valid types, and a blank one - restored untyped.
    assert names == {
        "Typed Saga": "Movie, TV",
        "Movie Saga": "Anime, Anime Movie",
        "Bare Saga": None,
    }


def test_an_unknown_collection_is_reported(db_session, sheet):
    sheet(
        ["franchise_name_en", "franchise_type", "collection_id"],
        [["Gundam", "Anime", "No Such Collection"]],
    )
    result = pull.execute_pull_specific(db_session, "Franchise", log_action=False)

    gundam = db_session.query(models.Franchise).filter_by(franchise_name_en="Gundam").one()
    assert gundam.collection_id is None
    assert result["empty_links"] == [
        "Franchise: row 2: collection 'No Such Collection' is unknown here; "
        "kept with no collection"
    ]


def test_pull_all_counts_the_empty_links_as_a_warning(monkeypatch):
    lines = pull._warning_lines(None, [], [], [], ["Series: row 2: blank franchise"])
    assert lines == [
        "1 franchise, series or collection link(s) left empty; those rows "
        "restored without them"
    ]
    # The mirror: nothing left empty, no line.
    assert pull._warning_lines(None, [], [], [], []) == []
