"""
A used-up rate limit is never waited out (D4): the Comic Vine and Steam
storefront limiters refuse the request with LimitUsedUp instead of sleeping
for the rest of their window, and the autofills turn that into a warning.
"""

import time

import pytest

from app.services.domain import autofill as autofill_module
from app.services.fetch_report import collecting
from app.services.integrations import comicvine, steam


@pytest.fixture
def no_sleep(monkeypatch):
    def refuse(seconds):
        raise AssertionError(f"slept {seconds}s on a used-up limit")

    monkeypatch.setattr(comicvine.time, "sleep", refuse)
    monkeypatch.setattr(steam.time, "sleep", refuse)


def test_a_full_comicvine_window_raises_instead_of_sleeping(no_sleep):
    limiter = comicvine.ComicVineRateLimiter(max_requests=2, time_window=3600)
    limiter.request_timestamps = [time.time()] * 2
    with pytest.raises(comicvine.LimitUsedUp):
        limiter.wait_if_needed()


def test_a_comicvine_window_with_room_counts_the_request(no_sleep):
    limiter = comicvine.ComicVineRateLimiter(max_requests=2, time_window=3600)
    limiter.wait_if_needed()
    assert len(limiter.request_timestamps) == 1


def test_a_full_steam_window_raises_instead_of_sleeping(no_sleep):
    limiter = steam.SteamStoreRateLimiter(limits=((2, 300),))
    limiter.request_timestamps = [time.time()] * 2
    with pytest.raises(steam.LimitUsedUp):
        limiter.wait_if_needed()


def test_a_steam_window_with_room_counts_the_request(no_sleep):
    limiter = steam.SteamStoreRateLimiter(limits=((2, 300),))
    limiter.wait_if_needed()
    assert len(limiter.request_timestamps) == 1


class _Comic:
    comicvine_id = 1
    system_id = "c"


def test_the_comic_autofill_warns_when_the_limit_is_used_up(monkeypatch):
    def used_up(volume_id):
        raise comicvine.LimitUsedUp("Comic Vine")

    monkeypatch.setattr(autofill_module, "fetch_comicvine_volume", used_up)
    with collecting() as report:
        autofill_module.autofill_comic_from_comicvine(_Comic(), db=None)
    assert report.failures == []
    assert report.warnings == ["Comic Vine: hourly request limit used up; skipped"]


class _Game:
    steam_appid = 10
    system_id = "g"
    cover_image_file = None
    steam_progress_sync = None


def test_the_steam_autofill_warns_when_the_limit_is_used_up(monkeypatch):
    monkeypatch.setattr(autofill_module.settings, "steam_enabled", True)

    def used_up(appid, cc="us"):
        raise steam.LimitUsedUp("Steam")

    monkeypatch.setattr(autofill_module, "fetch_steam_appdetails", used_up)
    with collecting() as report:
        autofill_module.autofill_game_from_steam(_Game(), db=None)
    assert report.failures == []
    assert report.warnings == ["Steam: storefront limit used up; skipped"]
