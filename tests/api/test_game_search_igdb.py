"""The admin's IGDB picker, so an entry can be linked before Fill runs."""

from app.routers import game as game_router
from app.services.integrations.external_search import ExternalSearchError

ELDEN_RING = {
    "external_id": "1029",
    "link": "https://www.igdb.com/games/elden-ring",
    "title": "Elden Ring",
    "title_alt": None,
    "year": 2022,
    "detail": "PC · PS5 · XSX",
    "cover_url": "https://images.igdb.com/igdb/image/upload/t_thumb/co4jni.jpg",
}


def test_search_requires_admin(client):
    assert client.get("/api/game/search-igdb?q=elden").status_code == 401


def test_search_returns_the_shared_result_shape(owner_client, monkeypatch):
    seen = {}

    def fake_search(q, limit):
        seen["args"] = (q, limit)
        return [ELDEN_RING]

    monkeypatch.setattr(game_router, "search_igdb_games", fake_search)
    response = owner_client.get("/api/game/search-igdb?q=elden&limit=5")
    assert response.status_code == 200
    assert response.json() == [ELDEN_RING]
    assert seen["args"] == ("elden", 5)


def test_a_search_failure_is_a_502_carrying_the_message(owner_client, monkeypatch):
    def failing(q, limit):
        raise ExternalSearchError("IGDB could not be reached.")

    monkeypatch.setattr(game_router, "search_igdb_games", failing)
    response = owner_client.get("/api/game/search-igdb?q=elden")
    assert response.status_code == 502
    assert response.json()["detail"] == "IGDB could not be reached."


def test_an_empty_query_is_a_422(owner_client):
    assert owner_client.get("/api/game/search-igdb?q=").status_code == 422


class TestIgdbNames:
    """The CN and JP names the Add page's IGDB pick fills, one request."""

    def test_requires_admin(self, client):
        assert client.get("/api/game/igdb-names/1942").status_code == 401

    def test_answers_the_two_names(self, owner_client, monkeypatch):
        from app.routers import h_game as h_game_router

        seen = []

        def fake(igdb_id):
            seen.append(igdb_id)
            return {"name_cn": "巫師3：狂獵", "name_jp": "ウィッチャー3"}

        monkeypatch.setattr(game_router, "fetch_igdb_names", fake)
        monkeypatch.setattr(h_game_router, "fetch_igdb_names", fake)
        for path in ("/api/game/igdb-names/1942", "/api/h-game/igdb-names/1942"):
            response = owner_client.get(path)
            assert response.status_code == 200, response.text
            assert response.json() == {"name_cn": "巫師3：狂獵", "name_jp": "ウィッチャー3"}
        assert seen == [1942, 1942]

    def test_an_unknown_id_is_a_404(self, owner_client, monkeypatch):
        monkeypatch.setattr(game_router, "fetch_igdb_names", lambda igdb_id: None)
        assert owner_client.get("/api/game/igdb-names/1942").status_code == 404

    def test_an_igdb_failure_is_a_502(self, owner_client, monkeypatch):
        def failing(igdb_id):
            raise ExternalSearchError("IGDB could not be reached.")

        monkeypatch.setattr(game_router, "fetch_igdb_names", failing)
        response = owner_client.get("/api/game/igdb-names/1942")
        assert response.status_code == 502
        assert response.json()["detail"] == "IGDB could not be reached."
