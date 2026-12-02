"""
The IMDb-keyed autofills - Movie, TV Show, Cartoon - and the fetch helpers
they share (app/services/integrations/imdb.py).

What these pin:
- a Cartoon of any airing type is filled; a Special (and anything that is
  neither TV nor Movie, and a TV Show's Special) is routed by what TMDB's
  Find returns: the movie path, the TV path or the episode path;
- TMDB is asked only while a field it fills is empty, OMDb only while an
  IMDb rating is empty - unless the caller is the bulk Replace;
- Fill writes a rating only where it is empty, Replace overwrites, and N/A
  never blanks a value;
- ratings_refreshed_at is stamped when OMDb answered - on the TV path only
  when the title and the season both did;
- a failed lookup, and a spent OMDb quota, are reported for the runner.

The network is patched out at the names the autofills import.
"""

import types

import pytest
from tenacity import RetryError

from app.services.domain import autofill as autofill_module
from app.services.domain.autofill import (
    autofill_cartoon_from_imdb,
    autofill_movie_from_imdb,
    autofill_tv_show_from_imdb,
)
from app.services.fetch_report import collecting
from app.services.integrations import imdb as imdb_module
from app.services.integrations import omdb, tmdb

POSTER = "https://image.tmdb.org/t/p/w500"

MOVIE_RAW = {
    "_media_type": "movie", "id": 5, "release_date": "2020-05-01",
    "runtime": 80, "poster_path": "/movie.jpg", "credits": {"crew": []},
}
TV_RAW = {"_media_type": "tv", "id": 6, "poster_path": "/show.jpg", "episode_run_time": [22]}
EPISODE_RAW = {
    "_media_type": "episode", "id": 900, "show_id": 77, "season_number": 0,
    "air_date": "2019-12-24", "runtime": 44, "still_path": "/still.jpg",
    "_show": {"id": 77, "poster_path": "/show.jpg"},
}
SEASON_RAW = {
    "air_date": "2018-01-01", "poster_path": "/season.jpg",
    "episodes": [{"runtime": 23, "air_date": "2018-01-01"}, {"runtime": 23, "air_date": "2018-01-08"}],
}
OMDB_TITLE = {"Response": "True", "imdbRating": "7.4", "totalSeasons": "3", "Type": "series"}
OMDB_SEASON = {"Episodes": [{"imdbRating": "8.0"}, {"imdbRating": "9.0"}]}


class Calls:
    def __init__(self):
        self.made: list[str] = []
        self.downloaded: list[str] = []


@pytest.fixture
def net(monkeypatch):
    """Every source answers from `answers`; `calls.made` records the order."""
    calls = Calls()
    answers = {
        "tmdb_title": MOVIE_RAW,
        "tmdb_season": SEASON_RAW,
        "omdb_title": {"Response": "True", "imdbRating": "7.4"},
        "omdb_season": OMDB_SEASON,
    }

    def source(name):
        def fetch(*args):
            calls.made.append(name)
            return answers[name]

        return fetch

    monkeypatch.setattr(autofill_module, "fetch_tmdb_title", source("tmdb_title"))
    monkeypatch.setattr(autofill_module, "fetch_tmdb_season", source("tmdb_season"))
    monkeypatch.setattr(autofill_module, "fetch_omdb_title", source("omdb_title"))
    monkeypatch.setattr(autofill_module, "fetch_omdb_season", source("omdb_season"))
    monkeypatch.setattr(
        autofill_module, "cover_needs_download", lambda key, *a: not key
    )

    def download(url, owner_type, system_id):
        calls.downloaded.append(url)
        return f"{owner_type}/{system_id}.jpg"

    monkeypatch.setattr(autofill_module, "download_cover_image", download)
    monkeypatch.setattr(autofill_module, "credit_names", lambda db, i, role: ["Someone"])
    calls.answers = answers
    return calls


def cartoon(**kwargs):
    defaults = dict(
        system_id="11111111-1111-1111-1111-111111111111", imdb_id="tt1",
        airing_type="Special", season_part=None, airing_status=None,
        release_date=None, ep_total=None, runtime_min=None, imdb_rating=None,
        imdb_series_rating=None, cover_image_file=None, ratings_refreshed_at=None,
    )
    defaults.update(kwargs)
    return types.SimpleNamespace(**defaults)


def tv_show(**kwargs):
    return cartoon(airing_type="TV", season_part="Season 1", **kwargs)


def full_tv(**kwargs):
    values = dict(
        airing_status="Finished Airing", release_date="2018-01-01", ep_total=2,
        runtime_min=23, imdb_rating="8.5", imdb_series_rating="7.4",
        cover_image_file="x.jpg",
    )
    values.update(kwargs)
    return tv_show(**values)


def movie(**kwargs):
    defaults = dict(
        system_id="22222222-2222-2222-2222-222222222222", imdb_id="tt2",
        length_min=None, release_status=None, release_date_usa=None,
        imdb_rating=None, cover_image_file=None, ratings_refreshed_at=None,
    )
    defaults.update(kwargs)
    return types.SimpleNamespace(**defaults)


# ----------------------------------------------------------- Special routing


def test_a_special_tmdb_calls_a_movie_takes_the_movie_path(net):
    entry = cartoon()
    autofill_cartoon_from_imdb(entry, db=None)

    assert entry.release_date == "2020-05-01"
    assert entry.runtime_min == 80
    assert entry.airing_status == "Finished Airing"
    assert net.downloaded == [f"{POSTER}/movie.jpg"]
    assert entry.imdb_rating == "7.4"
    assert entry.imdb_series_rating is None
    assert "tmdb_season" not in net.made and "omdb_season" not in net.made


def test_a_special_tmdb_calls_a_show_takes_the_tv_path(net):
    net.answers["tmdb_title"] = TV_RAW
    net.answers["omdb_title"] = OMDB_TITLE
    entry = cartoon(season_part="Season 1")
    autofill_cartoon_from_imdb(entry, db=None)

    assert entry.release_date == "2018-01-01"
    assert entry.ep_total == 2
    assert entry.runtime_min == 23
    assert entry.imdb_rating == "8.5"
    assert entry.imdb_series_rating == "7.4"
    assert net.downloaded == [f"{POSTER}/season.jpg"]


def test_a_special_tmdb_calls_an_episode_takes_the_episode_path(net):
    net.answers["tmdb_title"] = EPISODE_RAW
    entry = cartoon()
    autofill_cartoon_from_imdb(entry, db=None)

    assert entry.release_date == "2019-12-24"
    assert entry.runtime_min == 44
    # The show's portrait poster, not the episode's landscape still.
    assert net.downloaded == [f"{POSTER}/show.jpg"]
    assert entry.imdb_rating == "7.4"  # OMDb for the episode's own id
    assert entry.imdb_series_rating is None
    assert entry.airing_status is None
    assert entry.ep_total is None
    assert "tmdb_season" not in net.made and "omdb_season" not in net.made


def test_an_episode_without_a_runtime_leaves_the_runtime_empty(net):
    net.answers["tmdb_title"] = {**EPISODE_RAW, "runtime": None}
    entry = cartoon()
    autofill_cartoon_from_imdb(entry, db=None)
    assert entry.runtime_min is None


@pytest.mark.parametrize("airing_type", [None, "OVA"])
def test_any_other_cartoon_airing_type_is_routed_as_a_special(net, airing_type):
    entry = cartoon(airing_type=airing_type)
    autofill_cartoon_from_imdb(entry, db=None)
    assert entry.release_date == "2020-05-01"


def test_a_tv_show_special_is_routed_too(net):
    net.answers["tmdb_title"] = EPISODE_RAW
    entry = cartoon(airing_type="Special")  # a TV Show's Special has the same fields
    autofill_tv_show_from_imdb(entry, db=None)
    assert entry.release_date == "2019-12-24"
    assert net.downloaded == [f"{POSTER}/show.jpg"]


def test_a_tv_show_on_tv_takes_the_tv_path_whatever_tmdb_calls_it(net):
    net.answers["tmdb_title"] = TV_RAW
    net.answers["omdb_title"] = OMDB_TITLE
    entry = tv_show()
    autofill_tv_show_from_imdb(entry, db=None)
    assert entry.imdb_series_rating == "7.4"
    assert "tmdb_season" in net.made


def test_a_movie_cartoon_fills_its_runtime(net):
    entry = cartoon(airing_type="Movie")
    autofill_cartoon_from_imdb(entry, db=None)
    assert entry.runtime_min == 80


def test_a_typed_runtime_is_kept(net):
    entry = cartoon(airing_type="Movie", runtime_min=95)
    autofill_cartoon_from_imdb(entry, db=None)
    assert entry.runtime_min == 95


def test_a_tv_cartoon_fills_its_runtime(net):
    net.answers["tmdb_title"] = TV_RAW
    entry = cartoon(airing_type="TV", season_part="Season 1")
    autofill_cartoon_from_imdb(entry, db=None)
    assert entry.runtime_min == 23


# ------------------------------------------------------ fetch only when needed


def test_a_complete_entry_fetches_nothing(net):
    autofill_tv_show_from_imdb(full_tv(), db=None)
    assert net.made == []


def test_only_omdb_is_asked_when_only_a_rating_is_empty(net):
    net.answers["omdb_title"] = OMDB_TITLE
    entry = full_tv(imdb_series_rating=None)
    autofill_tv_show_from_imdb(entry, db=None)
    assert net.made == ["omdb_title", "omdb_season"]
    assert entry.imdb_series_rating == "7.4"


def test_only_tmdb_is_asked_when_only_a_tmdb_field_is_empty(net):
    net.answers["tmdb_title"] = TV_RAW
    entry = full_tv(runtime_min=None)
    autofill_tv_show_from_imdb(entry, db=None)
    assert net.made == ["tmdb_title", "tmdb_season"]
    assert entry.runtime_min == 23


def test_a_missing_cover_file_asks_tmdb(net):
    net.answers["tmdb_title"] = TV_RAW
    autofill_tv_show_from_imdb(full_tv(cover_image_file=None), db=None)
    assert net.made[0] == "tmdb_title"


def test_the_bulk_replace_asks_both_for_a_complete_entry(net):
    net.answers["tmdb_title"] = TV_RAW
    net.answers["omdb_title"] = OMDB_TITLE
    autofill_tv_show_from_imdb(full_tv(), db=None, always_fetch=True)
    assert net.made == ["tmdb_title", "tmdb_season", "omdb_title", "omdb_season"]


def test_a_complete_movie_fetches_nothing(net):
    entry = movie(
        length_min=100, release_status="Released", release_date_usa="2020-05-01",
        imdb_rating="7.0", cover_image_file="m.jpg",
    )
    autofill_movie_from_imdb(entry, db=None)
    assert net.made == []


def test_a_movie_with_a_not_released_status_still_asks_tmdb(net):
    entry = movie(
        length_min=100, release_status="Not Released", release_date_usa="2020-05-01",
        imdb_rating="7.0", cover_image_file="m.jpg",
    )
    autofill_movie_from_imdb(entry, db=None)
    assert net.made == ["tmdb_title"]
    assert entry.release_status == "Released"


# ------------------------------------------------------------- the ratings


def test_fill_writes_a_rating_only_where_it_is_empty(net):
    net.answers["omdb_title"] = OMDB_TITLE
    entry = full_tv(imdb_rating=None, imdb_series_rating="6.0")
    autofill_tv_show_from_imdb(entry, db=None, force_replace_ratings=False)
    assert entry.imdb_rating == "8.5"
    assert entry.imdb_series_rating == "6.0"


def test_replace_overwrites_the_ratings(net):
    net.answers["omdb_title"] = OMDB_TITLE
    entry = full_tv(imdb_rating=None, imdb_series_rating="6.0")
    autofill_tv_show_from_imdb(entry, db=None)
    assert entry.imdb_series_rating == "7.4"


def test_fill_keeps_a_movie_rating(net):
    entry = movie(imdb_rating="6.0")
    autofill_movie_from_imdb(entry, db=None, force_replace_ratings=False, always_fetch=True)
    assert entry.imdb_rating == "6.0"


def test_na_never_blanks_a_rating(net):
    net.answers["omdb_title"] = {"Response": "True", "imdbRating": "N/A"}
    entry = movie(imdb_rating="6.0")
    autofill_movie_from_imdb(entry, db=None, always_fetch=True)
    assert entry.imdb_rating == "6.0"


# ---------------------------------------------------- ratings_refreshed_at


def test_an_answer_stamps_the_entry_even_with_na(net):
    net.answers["omdb_title"] = {"Response": "True", "imdbRating": "N/A"}
    entry = movie()
    autofill_movie_from_imdb(entry, db=None)
    assert entry.ratings_refreshed_at is not None


def test_no_answer_leaves_the_stamp_alone(net):
    net.answers["omdb_title"] = None
    entry = movie()
    autofill_movie_from_imdb(entry, db=None)
    assert entry.ratings_refreshed_at is None


def test_the_tv_path_stamps_only_when_title_and_season_both_answered(net):
    net.answers["omdb_title"] = OMDB_TITLE
    net.answers["omdb_season"] = None
    entry = full_tv(imdb_rating=None)
    autofill_tv_show_from_imdb(entry, db=None)
    assert entry.ratings_refreshed_at is None

    net.answers["omdb_season"] = {}  # OMDb answered: no such season
    autofill_tv_show_from_imdb(entry, db=None)
    assert entry.ratings_refreshed_at is not None


def test_a_fill_stamps_too(net):
    entry = movie()
    autofill_movie_from_imdb(entry, db=None, force_replace_ratings=False)
    assert entry.ratings_refreshed_at is not None


# ------------------------------------------------- the shared fetch helpers


@pytest.fixture
def raw(monkeypatch):
    """The clients behind imdb.py's helpers, each answering `outcome`."""
    outcomes = {}

    def client(name):
        def call(*args):
            outcome = outcomes[name]
            if isinstance(outcome, BaseException):
                raise outcome
            return outcome

        return call

    for name in ("fetch_tmdb_data", "fetch_tmdb_tv_season_data", "fetch_omdb_data",
                 "fetch_omdb_season_data"):
        monkeypatch.setattr(imdb_module, name, client(name))
    return outcomes


def _retry_error():
    return RetryError(last_attempt=None)


@pytest.mark.parametrize(
    "outcome, reason",
    [
        (tmdb.RecordNotFound("tt1"), "TMDB: fetch failed (no such record)"),
        (None, "TMDB: fetch failed (unavailable)"),
    ],
)
def test_a_failed_tmdb_lookup_is_reported(raw, outcome, reason):
    raw["fetch_tmdb_data"] = outcome
    with collecting() as report:
        assert imdb_module.fetch_tmdb_title("tt1") is None
    assert report.failures == [reason]


def test_tmdb_retries_spent_is_unavailable(raw):
    raw["fetch_tmdb_data"] = _retry_error()
    with collecting() as report:
        assert imdb_module.fetch_tmdb_title("tt1") is None
    assert report.failures == ["TMDB: fetch failed (unavailable)"]


@pytest.mark.parametrize(
    "outcome, reason",
    [
        (omdb.RecordNotFound("tt1"), "OMDb: fetch failed (no such record)"),
        (None, "OMDb: fetch failed (unavailable)"),
        (omdb.KeyRejected("Invalid API key!"), "OMDb: fetch failed (API key rejected)"),
    ],
)
def test_a_failed_omdb_lookup_is_reported(raw, outcome, reason):
    raw["fetch_omdb_data"] = outcome
    with collecting() as report:
        assert imdb_module.fetch_omdb_title("tt1") is None
    assert report.failures == [reason]


def test_a_spent_quota_is_not_a_failure(raw):
    raw["fetch_omdb_data"] = omdb.QuotaSpent()
    raw["fetch_omdb_season_data"] = omdb.QuotaSpent()
    with collecting() as report:
        assert imdb_module.fetch_omdb_title("tt1") is None
        assert imdb_module.fetch_omdb_season("tt1", 1) is None
    assert report.failures == []
    assert report.quota_spent == ["OMDb: daily quota spent; ratings not refreshed"]


def test_a_season_omdb_does_not_have_is_an_empty_answer(raw):
    raw["fetch_omdb_season_data"] = omdb.RecordNotFound("tt1 season 9")
    with collecting() as report:
        assert imdb_module.fetch_omdb_season("tt1", 9) == {}
    assert report.reasons == []


def test_a_season_tmdb_cannot_reach_is_reported(raw):
    raw["fetch_tmdb_tv_season_data"] = _retry_error()
    with collecting() as report:
        assert imdb_module.fetch_tmdb_season(6, 1) is None
    assert report.failures == ["TMDB: fetch failed (unavailable)"]
