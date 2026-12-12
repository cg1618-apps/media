"""
GET /api/<type>/mal-prefill/{mal_id}: what a MAL pick on the Add page fills.

Read-only by contract: the answer names studios and people the form will
resolve on save, and it never creates or links a row itself.

Hentai and h-comic are gated types: their prefills answer 404, as a route
that does not exist, to a catalogue editor whose mode hides the type. Each
refusal first asserts the type's content label exists, so the mode has a label
to hide, and pairs with the same editor in `unrestricted`.
"""

import re

import pytest

from app import models
from app.routers import anime, anime_movie, book, h_comic, hentai, manga
from app.services.domain import mal_prefill as prefill_module
from app.services.integrations.external_search import ExternalSearchError

ANIME_RAW = {
    "type": "TV",
    "status": "Finished Airing",
    "season": "fall",
    "aired": {
        "prop": {"from": {"day": 29, "month": 9, "year": 2023}},
        "string": "Sep 29, 2023 to Mar 22, 2024",
    },
    "score": 9.3,
    "rank": 1,
    "episodes": 28,
    "title": "Sousou no Frieren",
    "title_english": "Frieren: Beyond Journey's End",
    "title_japanese": "葬送のフリーレン",
    "title_synonyms": ["Frieren at the Funeral", "Frieren The Slayer"],
    "external": [{"name": "Official Site", "url": "https://frieren.test"}],
    "images": {"jpg": {"large_image_url": "https://cdn.test/frieren.jpg"}},
    "studios": [
        {
            "mal_id": 11,
            "type": "anime",
            "name": "Madhouse",
            "url": "https://myanimelist.net/anime/producer/11/Madhouse",
        }
    ],
}

MANGA_RAW = {
    "status": "Finished",
    "published": {
        "prop": {
            "from": {"day": 1, "month": 12, "year": 2003},
            "to": {"day": 15, "month": 5, "year": 2006},
        }
    },
    "score": 8.6,
    "rank": 50,
    "volumes": 12,
    "chapters": 108,
    "title": "Death Note",
    "title_english": "Death Note",
    "title_japanese": "デスノート",
    "title_synonyms": ["DN"],
    "images": {"jpg": {"large_image_url": "https://cdn.test/dn.jpg"}},
    "authors": [
        {
            "mal_id": 2619,
            "name": "Ohba, Tsugumi",
            "url": "https://myanimelist.net/people/2619/Tsugumi_Ohba",
            "role": "Story",
        },
        {
            "mal_id": 1893,
            "name": "Obata, Takeshi",
            "url": "https://myanimelist.net/people/1893/Takeshi_Obata",
            "role": "Art",
        },
    ],
}

PATHS = {
    "anime": "/api/anime/mal-prefill",
    "anime-movie": "/api/anime-movie/mal-prefill",
    "manga": "/api/manga/mal-prefill",
    "book": "/api/book/mal-prefill",
    "hentai": "/api/hentai/mal-prefill",
    "h-comic": "/api/h-comic/mal-prefill",
}
MODULES = {
    "anime": anime,
    "anime-movie": anime_movie,
    "manga": manga,
    "book": book,
    "hentai": hentai,
    "h-comic": h_comic,
}
ID_ROUTE = re.compile(r"/\{\w+\}$")


@pytest.fixture
def tenrai(monkeypatch):
    """Both lookups answer the fixtures above; records the ids asked for."""
    calls = []

    def anime_lookup(mal_id):
        calls.append(("anime", mal_id))
        return ANIME_RAW

    def manga_lookup(mal_id):
        calls.append(("manga", mal_id))
        return MANGA_RAW

    monkeypatch.setattr(prefill_module, "lookup_mal_anime", anime_lookup)
    monkeypatch.setattr(prefill_module, "lookup_mal_manga", manga_lookup)
    return calls


def _counts(db):
    return (db.query(models.Studio).count(), db.query(models.Person).count())


def test_anime(owner_client, tenrai):
    response = owner_client.get(f"{PATHS['anime']}/52991")
    assert response.status_code == 200
    assert response.json() == {
        "anime_name_en": "Frieren: Beyond Journey's End",
        "anime_name_jp": "葬送のフリーレン",
        "anime_name_alt": "Frieren at the Funeral, Frieren The Slayer",
        "airing_type": "TV",
        "airing_status": "Finished Airing",
        "release_season": "FAL",
        "release_date_jp": "2023-09-29",
        "release_date_tw": "2023-09-29",
        "ep_total": 28,
        "mal_rating": 9.3,
        "mal_rank": "1",
        "studio": "Madhouse",
    }
    assert tenrai == [("anime", 52991)]


def test_anime_movie_takes_only_what_its_autofill_writes(owner_client, tenrai):
    response = owner_client.get(f"{PATHS['anime-movie']}/52991")
    assert response.status_code == 200
    assert response.json() == {
        "anime_movie_name_en": "Frieren: Beyond Journey's End",
        "anime_movie_name_jp": "葬送のフリーレン",
        "anime_movie_name_alt": "Frieren at the Funeral, Frieren The Slayer",
        "release_status": "Released",
        "release_type": "Other",
        "release_date_jp": "2023-09-29",
        "mal_rating": 9.3,
        "mal_rank": "1",
        "studio": "Madhouse",
    }


def test_anime_movie_takes_its_length_from_mal(owner_client, monkeypatch):
    raw = {**ANIME_RAW, "type": "Movie", "duration": "1 hr 54 min"}
    monkeypatch.setattr(prefill_module, "lookup_mal_anime", lambda mal_id: raw)
    data = owner_client.get(f"{PATHS['anime-movie']}/52991").json()
    assert data["length_min"] == 114


@pytest.mark.parametrize("mal_type, release_type", [("Movie", "Cinema"), ("ONA", "ONA")])
def test_anime_movie_takes_its_release_type_from_mal(owner_client, monkeypatch, mal_type, release_type):
    raw = {**ANIME_RAW, "type": mal_type}
    monkeypatch.setattr(prefill_module, "lookup_mal_anime", lambda mal_id: raw)
    data = owner_client.get(f"{PATHS['anime-movie']}/52991").json()
    assert data["release_type"] == release_type


def test_an_ona_prefill_holds_its_one_date_in_both_columns(owner_client, monkeypatch):
    raw = {**ANIME_RAW, "type": "ONA"}
    monkeypatch.setattr(prefill_module, "lookup_mal_anime", lambda mal_id: raw)
    data = owner_client.get(f"{PATHS['anime-movie']}/52991").json()
    assert data["release_date_jp"] == data["release_date_tw"] == "2023-09-29"


def test_a_cinema_prefill_leaves_the_tw_date_to_the_admin(owner_client, monkeypatch):
    raw = {**ANIME_RAW, "type": "Movie"}
    monkeypatch.setattr(prefill_module, "lookup_mal_anime", lambda mal_id: raw)
    data = owner_client.get(f"{PATHS['anime-movie']}/52991").json()
    assert "release_date_tw" not in data


def test_any_other_mal_type_is_other(owner_client, tenrai):
    """ANIME_RAW is a TV record: neither Cinema nor ONA."""
    data = owner_client.get(f"{PATHS['anime-movie']}/52991").json()
    assert data["release_type"] == "Other"


def test_manga(owner_client, tenrai):
    response = owner_client.get(f"{PATHS['manga']}/21")
    assert response.status_code == 200
    assert response.json() == {
        "manga_name_en": "Death Note",
        "manga_name_jp": "デスノート",
        "manga_name_alt": "DN",
        "serialization_status": "完結",
        "release_date": "2003-12-01",
        "end_date": "2006-05-15",
        "vol_total": 12,
        "ch_total": 108,
        "mal_rating": 8.6,
        "mal_rank": "50",
        "author_plot": "Tsugumi Ohba",
        "author_draw": "Takeshi Obata",
    }
    assert tenrai == [("manga", 21)]


def test_book(owner_client, tenrai):
    response = owner_client.get(f"{PATHS['book']}/21")
    assert response.status_code == 200
    assert response.json() == {
        "book_name_en": "Death Note",
        "book_name_jp": "デスノート",
        "book_name_alt": "DN",
        "serialization_status": "完結",
        "release_date_jp": "2003-12-01",
        "end_date": "2006-05-15",
        "vol_total_original": 12.0,
        "ch_total": 108.0,
        "mal_rating": 8.6,
        "mal_rank": "50",
        "author": "Tsugumi Ohba",
        "illustrator": "Takeshi Obata",
    }


def test_hentai_takes_only_what_its_autofill_writes(owner_client, tenrai):
    """No type, season, TW date, runtime, rating, rank or studio: the hentai
    autofill writes none of them, and the date is the type's one date."""
    response = owner_client.get(f"{PATHS['hentai']}/52991")
    assert response.status_code == 200
    assert response.json() == {
        "hentai_name_en": "Frieren: Beyond Journey's End",
        "hentai_name_jp": "葬送のフリーレン",
        "hentai_name_alt": "Frieren at the Funeral, Frieren The Slayer",
        "airing_status": "Finished Airing",
        "release_date": "2023-09-29",
        "ep_total": 28,
    }
    assert tenrai == [("anime", 52991)]


def test_h_comic_takes_only_what_its_autofill_writes(owner_client, tenrai):
    """No totals, rating, rank or authors: the chapter count waits for the
    save's autofill, which fills it on KR alone, and the form has no region
    until the admin picks one."""
    response = owner_client.get(f"{PATHS['h-comic']}/21")
    assert response.status_code == 200
    assert response.json() == {
        "h_comic_name_en": "Death Note",
        "h_comic_name_jp": "デスノート",
        "h_comic_name_alt": "DN",
        "serialization_status": "完結",
        "release_date": "2003-12-01",
        "end_date": "2006-05-15",
    }
    assert tenrai == [("manga", 21)]


def test_totals_only_once_the_serialization_is_finished(owner_client, monkeypatch):
    publishing = {**MANGA_RAW, "status": "Publishing"}
    monkeypatch.setattr(prefill_module, "lookup_mal_manga", lambda mal_id: publishing)
    for media_type, totals in (("manga", ("vol_total", "ch_total")),
                               ("book", ("vol_total_original", "ch_total"))):
        body = owner_client.get(f"{PATHS[media_type]}/21").json()
        assert body["serialization_status"] == "連載中"
        for field in totals:
            assert field not in body


def test_nulls_are_omitted(owner_client, monkeypatch):
    bare = {"title": "Bare", "studios": []}
    monkeypatch.setattr(prefill_module, "lookup_mal_anime", lambda mal_id: bare)
    assert owner_client.get(f"{PATHS['anime']}/1").json() == {}


def test_a_matched_studio_is_named_as_the_row_knows_itself(owner_client, db_session, tenrai):
    # `impostor` holds MAL's name; the MAL id is what decides, so the form
    # gets `linked`'s own name - which resolves back to `linked` on save.
    db_session.add(models.Studio(name_en="Madhouse", name_jp="ニセ"))
    db_session.add(models.Studio(name_en="Madhouse Inc.", mal_id=11))
    db_session.flush()

    assert owner_client.get(f"{PATHS['anime']}/52991").json()["studio"] == "Madhouse Inc."


def test_a_matched_name_that_would_resolve_elsewhere_is_not_used(owner_client, db_session, tenrai):
    # `linked` shows "MH", but "MH" is also another studio's name, so saving
    # "MH" would be ambiguous. Its other name resolves back to it alone.
    db_session.add(models.Studio(name_en="MH"))
    db_session.add(
        models.Studio(name_en="Madhouse Ltd", name_cn="MH", display_name_field="cn", mal_id=11)
    )
    db_session.flush()

    assert owner_client.get(f"{PATHS['anime']}/52991").json()["studio"] == "Madhouse Ltd"


def test_a_matched_person_is_named_as_the_row_knows_itself(owner_client, db_session, tenrai):
    db_session.add(models.Person(name_jp="大場つぐみ", mal_id=2619))
    db_session.add(models.Person(name_en="Tsugumi Ohba", name_cn="同名"))
    db_session.flush()

    body = owner_client.get(f"{PATHS['manga']}/21").json()
    assert body["author_plot"] == "大場つぐみ"
    assert body["author_draw"] == "Takeshi Obata"


def test_an_ambiguous_name_falls_back_to_mals_name(owner_client, db_session, tenrai):
    db_session.add(models.Studio(name_en="Madhouse"))
    db_session.add(models.Studio(name_jp="Madhouse"))
    db_session.flush()

    response = owner_client.get(f"{PATHS['anime']}/52991")
    assert response.status_code == 200
    assert response.json()["studio"] == "Madhouse"


def test_the_prefill_writes_nothing(owner_client, db_session, tenrai):
    # Rows that WOULD be linked or created by the save path, so a prefill
    # that wrote would show here.
    studio = models.Studio(name_en="Madhouse")
    person = models.Person(name_en="Tsugumi Ohba")
    db_session.add_all([studio, person])
    db_session.flush()
    before = _counts(db_session)

    for media_type in PATHS:
        assert owner_client.get(f"{PATHS[media_type]}/21").status_code == 200

    # No expire_all: it would discard an unflushed write, which is exactly
    # what this has to see. The request shares this session.
    assert _counts(db_session) == before
    assert studio.mal_id is None
    assert person.mal_id is None
    assert db_session.query(models.PersonRole).count() == 0


@pytest.mark.parametrize("media_type", list(PATHS))
def test_an_unknown_id_is_a_404(owner_client, monkeypatch, media_type):
    monkeypatch.setattr(prefill_module, "lookup_mal_anime", lambda mal_id: None)
    monkeypatch.setattr(prefill_module, "lookup_mal_manga", lambda mal_id: None)
    assert owner_client.get(f"{PATHS[media_type]}/999999").status_code == 404


@pytest.mark.parametrize("media_type", list(PATHS))
def test_tenrai_unreachable_is_a_502(owner_client, monkeypatch, media_type):
    def failing(mal_id):
        raise ExternalSearchError("MyAnimeList (Tenrai) is unreachable.")

    monkeypatch.setattr(prefill_module, "lookup_mal_anime", failing)
    monkeypatch.setattr(prefill_module, "lookup_mal_manga", failing)
    response = owner_client.get(f"{PATHS[media_type]}/1")
    assert response.status_code == 502
    assert response.json()["detail"] == "MyAnimeList (Tenrai) is unreachable."


@pytest.mark.parametrize("media_type", list(PATHS))
def test_a_user_without_manage_catalog_is_refused(user_client, tenrai, media_type):
    # Mirror of the admin cases: the same stub would answer.
    assert user_client.get(f"{PATHS[media_type]}/1").status_code == 401
    assert tenrai == []


@pytest.mark.parametrize("media_type", list(PATHS))
def test_the_path_is_not_swallowed_by_the_id_route(owner_client, tenrai, media_type):
    assert owner_client.get(f"{PATHS[media_type]}/1").status_code == 200
    module = MODULES[media_type]
    path = f"{PATHS[media_type]}/{{mal_id}}"
    literal = next(
        i for i, route in enumerate(module.router.routes) if getattr(route, "path", None) == path
    )
    catch_all = [
        i
        for i, route in enumerate(module.router.routes)
        if "GET" in getattr(route, "methods", set()) and ID_ROUTE.search(getattr(route, "path", ""))
        and getattr(route, "path", "") != path
    ]
    assert catch_all
    assert literal < min(catch_all)


# (media type, the content label every entry of the type carries)
GATED = [("hentai", "hentai"), ("h-comic", "h-comic")]


@pytest.mark.parametrize("mode_key", ["safe", "normal", "borderline"])
@pytest.mark.parametrize("media_type, label", GATED)
def test_a_gated_prefill_is_404_to_an_editor_whose_mode_hides_the_type(
    db_session, mode_client, tenrai, media_type, label, mode_key
):
    # Load-bearing: with no label row there is nothing for the mode to hide.
    assert db_session.query(models.ContentLabel).filter_by(key=label).count() == 1
    editor = mode_client(mode_key)
    assert editor.get(f"{PATHS[media_type]}/1").status_code == 404
    assert tenrai == []


@pytest.mark.parametrize("media_type, label", GATED)
def test_a_gated_prefill_answers_the_same_editor_in_unrestricted(
    db_session, mode_client, tenrai, media_type, label
):
    """The mirror: the same account and stub, in the one mode that shows the type."""
    assert db_session.query(models.ContentLabel).filter_by(key=label).count() == 1
    editor = mode_client("unrestricted")
    assert editor.get(f"{PATHS[media_type]}/1").status_code == 200
    assert len(tenrai) == 1
