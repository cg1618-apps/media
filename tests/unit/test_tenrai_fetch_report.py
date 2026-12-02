"""
Every Tenrai autofill reports a failed MAL fetch.

An entry with a mal_id whose record does not come back is a failure the run
counts and names - "no such record" for a 404, "unavailable" for a server
error or spent retries - not a quiet no-op. The fetch is patched out.
"""

import types

import pytest
from tenacity import RetryError

from app.services.domain import autofill as autofill_module
from app.services.fetch_report import collecting
from app.services.integrations.tenrai import RecordNotFound


def _entry(**extra):
    return types.SimpleNamespace(
        system_id="11111111-1111-1111-1111-111111111111", mal_id=1, **extra
    )


# (autofill, the fetcher it calls, how to call it)
AUTOFILLS = [
    ("fetch_tenrai_anime_data", lambda e: autofill_module.autofill_anime_from_mal(e)),
    ("fetch_tenrai_anime_data", lambda e: autofill_module.autofill_anime_movie_from_mal(e)),
    ("fetch_tenrai_anime_data", lambda e: autofill_module.autofill_hentai_from_mal(e)),
    ("fetch_tenrai_manga_novel_data", lambda e: autofill_module.autofill_manga_from_mal(e)),
    ("fetch_tenrai_manga_novel_data", lambda e: autofill_module.autofill_book_from_mal(e)),
    ("fetch_tenrai_manga_novel_data", lambda e: autofill_module.autofill_h_comic_from_mal(e)),
    ("fetch_tenrai_producer_data", lambda e: autofill_module.autofill_studio_from_mal(e)),
    ("fetch_tenrai_person_data", lambda e: autofill_module.autofill_person_from_mal(e, None)),
    ("fetch_tenrai_character_data", lambda e: autofill_module.autofill_character_from_mal(e)),
]


def _raise(exc):
    def fetch(mal_id):
        raise exc

    return fetch


@pytest.mark.parametrize("fetcher,call", AUTOFILLS)
class TestAFailedMalFetchIsReported:
    def test_no_such_record(self, monkeypatch, fetcher, call):
        monkeypatch.setattr(autofill_module, fetcher, _raise(RecordNotFound("x 1")))
        with collecting() as report:
            call(_entry())
        assert report.failures == ["MAL: fetch failed (no such record)"]

    def test_a_server_error_is_unavailable(self, monkeypatch, fetcher, call):
        monkeypatch.setattr(autofill_module, fetcher, lambda mal_id: None)
        with collecting() as report:
            call(_entry())
        assert report.failures == ["MAL: fetch failed (unavailable)"]

    def test_spent_retries_are_unavailable(self, monkeypatch, fetcher, call):
        monkeypatch.setattr(autofill_module, fetcher, _raise(RetryError(None)))
        with collecting() as report:
            call(_entry())
        assert report.failures == ["MAL: fetch failed (unavailable)"]

    def test_no_mal_id_reports_nothing(self, monkeypatch, fetcher, call):
        monkeypatch.setattr(autofill_module, fetcher, lambda mal_id: None)
        entry = _entry()
        entry.mal_id = None
        with collecting() as report:
            call(entry)
        assert report.failures == []
