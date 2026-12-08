"""
Fill writes a MAL or AniList score and rank only where the entry has none;
Replace, the Autofill button and Save & Replace overwrite them. The specs'
fill helpers are what Fill calls, so they are what this pins.
"""

import types

import pytest

from app.services.domain import post_processing
from app.services.pipelines import specs


def _record(monkeypatch, module, mal_name):
    calls = {}
    monkeypatch.setattr(
        module,
        mal_name,
        lambda e, force_replace_ratings=True, db=None, **kw: calls.update(mal=force_replace_ratings),
    )
    monkeypatch.setattr(
        module,
        "autofill_from_anilist",
        lambda e, t, db=None, overwrite=True: calls.update(anilist=overwrite),
    )
    return calls


@pytest.mark.parametrize(
    "fill,mal_name",
    [
        (specs._fill_anime, "autofill_anime_from_mal"),
        (specs._fill_anime_movie, "autofill_anime_movie_from_mal"),
        (specs._fill_manga, "autofill_manga_from_mal"),
        (specs._fill_book, "autofill_book_from_mal"),
    ],
)
def test_fill_does_not_overwrite_ratings(monkeypatch, fill, mal_name):
    calls = _record(monkeypatch, specs, mal_name)
    fill(None, types.SimpleNamespace(mal_link="https://myanimelist.net/manga/1"))
    assert calls == {"mal": False, "anilist": False}


@pytest.mark.parametrize(
    "replace,mal_name",
    [
        (post_processing.apply_single_replace_anime, "autofill_anime_from_mal"),
        (post_processing.apply_single_replace_anime_movie, "autofill_anime_movie_from_mal"),
        (post_processing.apply_single_replace_manga, "autofill_manga_from_mal"),
        (post_processing.apply_single_replace_book, "autofill_book_from_mal"),
    ],
)
def test_replace_overwrites_ratings(monkeypatch, replace, mal_name):
    calls = _record(monkeypatch, post_processing, mal_name)
    for name in (
        "apply_extract_mal_id_anime",
        "apply_extract_mal_id_manga_book",
        "apply_extract_book_ids",
        "anime_post_processing",
        "anime_movie_post_processing",
        "manga_post_processing",
        "book_post_processing",
        "derive_ep_previous_all_anime",
    ):
        monkeypatch.setattr(post_processing, name, lambda *a, **k: None)
    replace(None, types.SimpleNamespace(mal_link="https://myanimelist.net/manga/1"))
    assert calls == {"mal": True, "anilist": True}
