"""
The Tenrai record fetchers: telling "no such record" apart from
"unavailable".

requests.get is patched throughout - the suite makes no live calls.
"""

import pytest
import requests

from app.services.integrations import tenrai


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

        monkeypatch.setattr(tenrai.requests, "get", fake_get)

    monkeypatch.setattr(tenrai.tenrai_rate_limiter, "wait_if_needed", lambda: None)
    install.calls = calls
    return install


FETCHERS = [
    tenrai.fetch_tenrai_anime_data,
    tenrai.fetch_tenrai_manga_novel_data,
    tenrai.fetch_tenrai_producer_data,
    tenrai.fetch_tenrai_person_data,
    tenrai.fetch_tenrai_character_data,
]


@pytest.mark.parametrize("fetch", FETCHERS)
class TestRecordFetchers:
    def test_returns_the_data_object(self, serve, fetch):
        serve(FakeResponse(200, {"data": {"mal_id": 1}}))
        assert fetch(1) == {"mal_id": 1}

    def test_a_404_raises_record_not_found_without_retrying(self, serve, fetch):
        serve(FakeResponse(404))
        with pytest.raises(tenrai.RecordNotFound):
            fetch(1)
        assert len(serve.calls) == 1

    def test_a_server_error_returns_none_without_retrying(self, serve, fetch):
        serve(FakeResponse(503))
        assert fetch(1) is None
        assert len(serve.calls) == 1


def test_the_cast_fetch_reads_a_404_as_no_cast(serve):
    serve(FakeResponse(404))
    assert tenrai.fetch_tenrai_cast("anime", 1) is None
