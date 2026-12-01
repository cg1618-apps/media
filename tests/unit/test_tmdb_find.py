"""
TMDB's Find routing (app/services/integrations/tmdb.py).

An IMDb id is resolved through /find, which answers in three lists. The
movie wins over a show or an episode, a show over an episode; an episode is
followed by one more request, the show's details, for its poster. Nothing
found is RecordNotFound, which the autofills report as "no such record".
HTTP is patched out: every request is answered from a table keyed by path.
"""

import pytest
from tenacity import RetryError

from app.services.integrations import tmdb


class FakeResponse:
    def __init__(self, status_code=200, payload=None):
        self.status_code = status_code
        self._payload = payload or {}

    def json(self):
        return self._payload

    def raise_for_status(self):
        if self.status_code >= 400:
            raise AssertionError(f"unexpected status {self.status_code}")


@pytest.fixture
def tmdb_http(monkeypatch):
    """Answers requests by URL path; records the paths asked for."""
    answers: dict[str, FakeResponse] = {}
    asked: list[str] = []

    def get(url, params=None, timeout=None):
        path = url.removeprefix(tmdb.TMDB_BASE_URL)
        asked.append(path)
        return answers.get(path, FakeResponse(404))

    monkeypatch.setattr(tmdb.requests, "get", get)
    monkeypatch.setattr(tmdb.settings, "tmdb_api_key", "test-key")
    monkeypatch.setattr(tmdb.tmdb_rate_limiter, "wait_if_needed", lambda: None)
    # The retry policy's waits, so a test that spends the retries is instant.
    monkeypatch.setattr(tmdb.fetch_tmdb_data.retry, "sleep", lambda s: None)
    return answers, asked


def find(movie=(), tv=(), episode=()):
    return FakeResponse(
        200,
        {
            "movie_results": list(movie),
            "tv_results": list(tv),
            "tv_episode_results": list(episode),
            "person_results": [],
        },
    )


EPISODE = {
    "id": 900, "show_id": 77, "season_number": 0, "episode_number": 3,
    "air_date": "2019-12-24", "runtime": 44, "still_path": "/still.jpg",
}


def test_a_movie_result_is_the_movie_path(tmdb_http):
    answers, asked = tmdb_http
    answers["/find/tt1"] = find(movie=[{"id": 5}])
    answers["/movie/5"] = FakeResponse(200, {"id": 5, "runtime": 90})

    data = tmdb.fetch_tmdb_data("tt1")

    assert data["_media_type"] == "movie"
    assert data["runtime"] == 90
    assert asked == ["/find/tt1", "/movie/5"]


def test_the_movie_wins_when_an_episode_also_comes_back(tmdb_http):
    answers, _ = tmdb_http
    answers["/find/tt1"] = find(movie=[{"id": 5}], tv=[{"id": 6}], episode=[EPISODE])
    answers["/movie/5"] = FakeResponse(200, {"id": 5})

    assert tmdb.fetch_tmdb_data("tt1")["_media_type"] == "movie"


def test_a_show_result_is_the_tv_path_and_wins_over_an_episode(tmdb_http):
    answers, asked = tmdb_http
    answers["/find/tt2"] = find(tv=[{"id": 6}], episode=[EPISODE])
    answers["/tv/6"] = FakeResponse(200, {"id": 6, "poster_path": "/show.jpg"})

    data = tmdb.fetch_tmdb_data("tt2")

    assert data["_media_type"] == "tv"
    assert asked == ["/find/tt2", "/tv/6"]


def test_an_episode_result_fetches_its_show_for_the_poster(tmdb_http):
    answers, asked = tmdb_http
    answers["/find/tt3"] = find(episode=[EPISODE])
    answers["/tv/77"] = FakeResponse(200, {"id": 77, "poster_path": "/show.jpg"})

    data = tmdb.fetch_tmdb_data("tt3")

    assert data["_media_type"] == "episode"
    assert data["air_date"] == "2019-12-24"
    assert data["runtime"] == 44
    assert data["_show"]["poster_path"] == "/show.jpg"
    assert asked == ["/find/tt3", "/tv/77"]


def test_nothing_found_is_record_not_found(tmdb_http):
    answers, _ = tmdb_http
    answers["/find/tt4"] = find()
    with pytest.raises(tmdb.RecordNotFound):
        tmdb.fetch_tmdb_data("tt4")


def test_a_404_on_find_is_record_not_found(tmdb_http):
    with pytest.raises(tmdb.RecordNotFound):
        tmdb.fetch_tmdb_data("tt5")


def test_a_server_error_is_none_not_a_missing_record(tmdb_http):
    answers, asked = tmdb_http
    answers["/find/tt6"] = FakeResponse(503)
    assert tmdb.fetch_tmdb_data("tt6") is None
    assert asked == ["/find/tt6"]  # a struggling server is not asked again


def test_a_rate_limit_retries_and_then_gives_up(tmdb_http):
    answers, asked = tmdb_http
    answers["/find/tt7"] = FakeResponse(429)
    with pytest.raises(RetryError):
        tmdb.fetch_tmdb_data("tt7")
    assert len(asked) == 5
