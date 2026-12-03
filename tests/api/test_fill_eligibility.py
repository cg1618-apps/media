"""
Fill eligibility must read credit/tag links, not dropped columns.

MOVIE_FIELDS_TO_FILL / COMIC_FIELDS_TO_FILL used to name `director`,
`publisher`, `writer`, `artist` - columns that no longer exist since credits
moved to media_credit / media_tag. `getattr(entry, "director", None)` is then
always None, so every movie and every comic was queued on every Fill run.

Requires PostgreSQL (the run's own database). See tests/api/conftest.py.
"""

from datetime import datetime

import pytest

from app import models
from app.services.domain.checking import (
    has_missing_values_cartoon,
    has_missing_values_comic,
    has_missing_values_movie,
    has_missing_values_tv_show,
)
from app.services.domain.credits import replace_credits
from app.services.pipelines.specs import PIPELINES


def make_movie(db):
    m = models.Movies(
        movie_name_en="Fight Club",
        length_min=139,
        release_status="Released",
        release_date_usa="1999-10-15",
        imdb_rating="8.8",
        cover_image_file="fc.jpg",
    )
    db.add(m)
    db.flush()
    return m


def make_comic(db):
    c = models.Comic(
        comic_name_en="The Amazing Spider-Man",
        comicvine_id=2127,
        release_date="1963",
        issue_total=441,
        cover_image_file="asm.jpg",
    )
    db.add(c)
    db.flush()
    return c


def test_a_complete_movie_with_a_director_credit_needs_no_fill(db_session):
    m = make_movie(db_session)
    replace_credits(db_session, "movie", m.system_id, "director", ["David Fincher"])
    assert has_missing_values_movie(db_session, m) is False


def test_a_movie_without_a_director_credit_needs_a_fill(db_session):
    m = make_movie(db_session)
    assert has_missing_values_movie(db_session, m) is True


def test_a_movie_missing_a_real_column_needs_a_fill(db_session):
    m = make_movie(db_session)
    replace_credits(db_session, "movie", m.system_id, "director", ["David Fincher"])
    m.imdb_rating = None
    assert has_missing_values_movie(db_session, m) is True


def test_a_complete_comic_with_links_needs_no_fill(db_session):
    c = make_comic(db_session)
    replace_credits(db_session, "comic", c.system_id, "author", ["Stan Lee"])
    replace_credits(db_session, "comic", c.system_id, "illustrator", ["Steve Ditko"])
    replace_credits(db_session, "comic", c.system_id, "publisher", ["Marvel"])
    assert has_missing_values_comic(db_session, c) is False


def test_a_comic_without_a_publisher_credit_needs_a_fill(db_session):
    c = make_comic(db_session)
    replace_credits(db_session, "comic", c.system_id, "author", ["Stan Lee"])
    replace_credits(db_session, "comic", c.system_id, "illustrator", ["Steve Ditko"])
    assert has_missing_values_comic(db_session, c) is True


def test_issue_total_of_zero_is_a_real_value_not_a_blank(db_session):
    c = make_comic(db_session)
    c.issue_total = 0
    replace_credits(db_session, "comic", c.system_id, "author", ["Stan Lee"])
    replace_credits(db_session, "comic", c.system_id, "illustrator", ["Steve Ditko"])
    replace_credits(db_session, "comic", c.system_id, "publisher", ["Marvel"])
    assert has_missing_values_comic(db_session, c) is False


# ------------------------------------------- the IMDb-keyed types' Fill / Replace

def _cartoon(db, **kwargs):
    values = dict(
        cartoon_name_en="Toon", imdb_id="tt9000001", airing_status="Finished Airing",
        release_date="2020-01-01", ep_total=1, runtime_min=22, imdb_rating="7.0",
        imdb_series_rating="7.0", cover_image_file="c.jpg",
    )
    values.update(kwargs)
    c = models.Cartoon(**values)
    db.add(c)
    db.flush()
    return c


def test_a_special_cartoon_is_checked_on_the_fields_every_path_fills(db_session):
    c = _cartoon(
        db_session, airing_type="Special", airing_status=None, ep_total=None,
        runtime_min=None, imdb_series_rating=None,
    )
    assert has_missing_values_cartoon(c) is False
    c.release_date = None
    assert has_missing_values_cartoon(c) is True


@pytest.mark.parametrize("airing_type", ["TV", "Movie"])
def test_a_tv_or_movie_cartoon_needs_its_runtime(db_session, airing_type):
    c = _cartoon(db_session, airing_type=airing_type)
    assert has_missing_values_cartoon(c) is False
    c.runtime_min = None
    assert has_missing_values_cartoon(c) is True


def test_a_tv_show_special_is_checked_on_the_common_fields(db_session):
    show = models.TVShows(
        tv_name_en="Show", airing_type="Special", release_date="2020-01-01",
        imdb_rating="7.0", cover_image_file="s.jpg",
    )
    db_session.add(show)
    db_session.flush()
    assert has_missing_values_tv_show(show) is False


@pytest.mark.parametrize("key", ["movie", "tv-show", "cartoon"])
def test_fill_selects_only_entries_with_an_imdb_id(db_session, key):
    model = PIPELINES[key].model
    name = {"movie": "movie_name_en", "tv-show": "tv_name_en", "cartoon": "cartoon_name_en"}[key]
    entry = model(**{name: "No id"}, airing_type="TV") if key != "movie" else model(**{name: "No id"})
    db_session.add(entry)
    db_session.flush()
    assert PIPELINES[key].fill_eligible(db_session, entry) is False
    entry.imdb_id = "tt9000002"
    assert PIPELINES[key].fill_eligible(db_session, entry) is True


def test_cartoon_fill_takes_every_airing_type(db_session):
    c = _cartoon(db_session, airing_type="Special", release_date=None)
    assert PIPELINES["cartoon"].fill_eligible(db_session, c) is True


@pytest.mark.parametrize("key", ["movie", "tv-show", "cartoon"])
def test_bulk_replace_takes_the_oldest_refreshed_first_never_refreshed_before_all(
    db_session, key
):
    model = PIPELINES[key].model
    name = {"movie": "movie_name_en", "tv-show": "tv_name_en", "cartoon": "cartoon_name_en"}[key]
    extra = {} if key == "movie" else {"airing_type": "Special"}
    rows = [
        model(**{name: "Recent"}, imdb_id="tt9100001", ratings_refreshed_at=datetime(2026, 11, 30), **extra),
        model(**{name: "Never"}, imdb_id="tt9100002", **extra),
        model(**{name: "Old"}, imdb_id="tt9100003", ratings_refreshed_at=datetime(2026, 1, 1), **extra),
    ]
    db_session.add_all(rows)
    db_session.flush()

    picked = [
        getattr(e, name) for e in PIPELINES[key].replace_select(db_session)
        if getattr(e, name) in ("Recent", "Never", "Old")
    ]
    assert picked == ["Never", "Old", "Recent"]
