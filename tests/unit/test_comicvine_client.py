"""
The Comic Vine volume fetch: telling "no such record" apart from
"unavailable".

requests.get is patched throughout - the suite makes no live calls.
"""

import pytest
import requests

from app.services.integrations import comicvine as cv


class FakeResponse:
    def __init__(self, status_code=200, payload=None):
        self.status_code = status_code
        self._payload = payload if payload is not None else {}

    def json(self):
        return self._payload

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.exceptions.HTTPError(f"{self.status_code}")


@pytest.fixture
def serve(monkeypatch):
    """Answers every request with the response given; counts the calls."""
    calls = []

    def install(response):
        def fake_get(*a, **k):
            calls.append(1)
            return response

        monkeypatch.setattr(cv.requests, "get", fake_get)

    monkeypatch.setattr(cv.comicvine_rate_limiter, "wait_if_needed", lambda: None)
    monkeypatch.setattr(cv, "_get_api_key", lambda: "key")
    install.calls = calls
    return install


class TestFetchComicvineVolume:
    def test_returns_the_results_object(self, serve):
        serve(FakeResponse(200, {"status_code": 1, "results": {"id": 2127}}))
        assert cv.fetch_comicvine_volume(2127) == {"id": 2127}

    def test_an_http_404_raises_record_not_found_without_retrying(self, serve):
        serve(FakeResponse(404, {"status_code": 101, "error": "Object Not Found"}))
        with pytest.raises(cv.RecordNotFound):
            cv.fetch_comicvine_volume(2127)
        assert len(serve.calls) == 1

    def test_an_object_not_found_envelope_raises_record_not_found(self, serve):
        """Comic Vine also reports a missing object as HTTP 200, status_code 101."""
        serve(FakeResponse(200, {"status_code": 101, "error": "Object Not Found"}))
        with pytest.raises(cv.RecordNotFound):
            cv.fetch_comicvine_volume(2127)

    def test_a_server_error_returns_none(self, serve):
        serve(FakeResponse(503, {}))
        assert cv.fetch_comicvine_volume(2127) is None
        assert len(serve.calls) == 1
