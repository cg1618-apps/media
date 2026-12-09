"""
A create or an update fetches nothing from an external source, for every
media type. The fetch is the Autofill route's (the single-entry Replace),
which the Add and Modify pages call after the save.

Every source the autofills reach is replaced by a recorder. Each entry is
saved with a link its type's sources key off, so a save that still fetched
would be recorded - and the mirror test runs the Autofill route on the same
entry, to prove the recorder catches a fetch when there is one.

Requires PostgreSQL (the run's own database). See tests/api/conftest.py.
"""

import pytest

from app.registry import MEDIA_REGISTRY
from app.services.domain import autofill as autofill_module

FETCHERS = (
    "anilist_record",
    "fetch_comicvine_volume",
    "fetch_dlsite_product",
    "fetch_igdb_game",
    "fetch_igdb_id_by_slug",
    "fetch_omdb_season",
    "fetch_omdb_title",
    "fetch_openlibrary_work",
    "fetch_owned_games",
    "fetch_player_achievements",
    "fetch_steam_appdetails",
    "fetch_steam_library_capsule_url",
    "fetch_tenrai_anime_data",
    "fetch_tenrai_manga_novel_data",
    "fetch_tmdb_season",
    "fetch_tmdb_title",
    "find_hltb_game",
)

# (registry key, payload carrying the link the type's sources key off). The
# ids are given beside the links: only anime derives its id on save.
TYPES = {
    "anime": {"anime_name_en": "Zvornik", "mal_id": 1,
              "mal_link": "https://myanimelist.net/anime/1/X"},
    "anime_movie": {"anime_movie_name_en": "Zvornik", "mal_id": 2,
                    "mal_link": "https://myanimelist.net/anime/2/X"},
    "movie": {"movie_name_en": "Zvornik", "imdb_id": "tt0000003",
              "imdb_link": "https://www.imdb.com/title/tt0000003/"},
    "tv_show": {"tv_name_en": "Zvornik", "imdb_id": "tt0000004",
                "imdb_link": "https://www.imdb.com/title/tt0000004/"},
    "cartoon": {"cartoon_name_en": "Zvornik", "airing_type": "TV", "imdb_id": "tt0000005",
                "imdb_link": "https://www.imdb.com/title/tt0000005/"},
    "manga": {"manga_name_en": "Zvornik", "mal_id": 6,
              "mal_link": "https://myanimelist.net/manga/6/X"},
    "book": {"book_name_en": "Zvornik", "mal_id": 7,
             "mal_link": "https://myanimelist.net/manga/7/X"},
    "comic": {"comic_name_en": "Zvornik", "comicvine_id": 8,
              "comicvine_link": "https://comicvine.gamespot.com/x/4050-8/"},
    "game": {"game_name_en": "Zvornik", "igdb_id": 9,
             "igdb_link": "https://www.igdb.com/games/zvornik"},
    "h_comic": {"h_comic_name_cn": "Zvornik", "region": "KR", "mal_id": 10,
                "mal_link": "https://myanimelist.net/manga/10/X"},
    "hentai": {"hentai_name_cn": "Zvornik", "mal_id": 11,
               "mal_link": "https://myanimelist.net/anime/11/X"},
    "h_game": {"h_game_name_cn": "Zvornik", "igdb_id": 12,
               "igdb_link": "https://www.igdb.com/games/zvornik-h"},
}


@pytest.fixture
def fetched(monkeypatch):
    """Every source replaced by a recorder that answers nothing."""
    calls: list[str] = []

    def recorder(name):
        def record(*args, **kwargs):
            calls.append(name)
            return None

        return record

    for name in FETCHERS:
        monkeypatch.setattr(autofill_module, name, recorder(name))
    return calls


def _path(key: str) -> str:
    return f"/api/{MEDIA_REGISTRY[key].route}"


@pytest.mark.parametrize("key", TYPES)
def test_create_and_update_fetch_nothing(owner_client, fetched, franchise_for, key):
    payload = {**TYPES[key], "franchise_id": str(franchise_for(key).system_id)}
    created = owner_client.post(f"{_path(key)}/", json=payload)
    assert created.status_code == 201, created.text
    system_id = created.json()["system_id"]

    updated = owner_client.put(f"{_path(key)}/{system_id}", json=payload)
    assert updated.status_code == 200, updated.text

    patched = owner_client.patch(f"{_path(key)}/{system_id}", json=payload)
    assert patched.status_code == 200, patched.text

    assert fetched == []


@pytest.mark.parametrize("key", TYPES)
def test_the_autofill_route_does_fetch_the_same_entry(owner_client, fetched, franchise_for, key):
    """The mirror: the recorder sees a fetch when there is one, so the empty
    record above is the save's doing."""
    payload = {**TYPES[key], "franchise_id": str(franchise_for(key).system_id)}
    created = owner_client.post(f"{_path(key)}/", json=payload)
    assert created.status_code == 201, created.text
    system_id = created.json()["system_id"]

    owner_type = MEDIA_REGISTRY[key].owner_type
    response = owner_client.post(f"/api/data-control/replace/{owner_type}/{system_id}")
    assert response.status_code == 200, response.text
    assert fetched != []
