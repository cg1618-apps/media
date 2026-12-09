"""
CRUD smoke tests for the six "regular" media routers (movie, tv_show, cartoon,
manga, book, comic). These capture the behavior the router factory must preserve.

A create or update fetches nothing (tests/api/test_save_fetches_nothing.py),
so no network call is made.
"""
import uuid

import pytest

import app.models as models

# (route, name_field, status_field, model, deleted_record_label)
CASES = [
    ("movies", "movie_name_en", "watching_status", models.Movies, "Movie"),
    ("tv-shows", "tv_name_en", "watching_status", models.TVShows, "TV Show"),
    ("cartoon", "cartoon_name_en", "watching_status", models.Cartoon, "Cartoon"),
    ("manga", "manga_name_en", "reading_status", models.Manga, "Manga"),
    ("book", "book_name_en", "reading_status", models.Book, "Book"),
    ("comic", "comic_name_en", "reading_status", models.Comic, "Comic"),
    ("game", "game_name_en", "playing_status", models.Game, "Game"),
    ("hentai", "hentai_name_en", "watching_status", models.Hentai, "Hentai"),
    ("h-game", "h_game_name_en", "playing_status", models.HGame, "H-Game"),
]
IDS = [c[0] for c in CASES]


@pytest.mark.parametrize("route,name_field,status_field,model,label", CASES, ids=IDS)
class TestMediaCrud:
    @pytest.fixture(autouse=True)
    def _franchise(self, franchise_for, route):
        # Every Add names its franchise; the plural routes map to their type.
        media_type = {"movies": "movie", "tv-shows": "tv-show"}.get(route, route)
        self.franchise_id = str(franchise_for(media_type).system_id)

    def _create(self, owner_client, route, name_field, name="Smoke Test"):
        return owner_client.post(
            f"/api/{route}/", json={name_field: name, "franchise_id": self.franchise_id}
        )

    def test_create_returns_201_and_echoes_name(self, owner_client, route, name_field, status_field, model, label):
        r = self._create(owner_client, route, name_field)
        assert r.status_code == 201, r.text
        assert r.json()[name_field] == "Smoke Test"

    def test_get_by_id(self, owner_client, route, name_field, status_field, model, label):
        created = self._create(owner_client, route, name_field).json()
        r = owner_client.get(f"/api/{route}/{created['system_id']}")
        assert r.status_code == 200
        assert r.json()["system_id"] == created["system_id"]

    def test_get_nonexistent_returns_404(self, owner_client, route, name_field, status_field, model, label):
        r = owner_client.get(f"/api/{route}/{uuid.uuid4()}")
        assert r.status_code == 404

    def test_list_includes_created(self, owner_client, route, name_field, status_field, model, label):
        created = self._create(owner_client, route, name_field).json()
        r = owner_client.get(f"/api/{route}/")
        assert r.status_code == 200
        assert any(e["system_id"] == created["system_id"] for e in r.json())

    def test_search_query_filters_by_name(self, owner_client, route, name_field, status_field, model, label):
        unique = f"Zephyr{uuid.uuid4().hex[:8]}"
        created = self._create(owner_client, route, name_field, name=unique).json()
        # Matching query includes the entry.
        r = owner_client.get(f"/api/{route}/?search_query={unique}")
        assert r.status_code == 200
        assert any(e["system_id"] == created["system_id"] for e in r.json())
        # Non-matching query excludes it (regression: movies used to ignore search_query).
        r2 = owner_client.get(f"/api/{route}/?search_query=ZZZNoMatch{uuid.uuid4().hex[:6]}")
        assert all(e["system_id"] != created["system_id"] for e in r2.json())

    def test_patch_updates_field(self, owner_client, route, name_field, status_field, model, label):
        created = self._create(owner_client, route, name_field).json()
        r = owner_client.patch(f"/api/{route}/{created['system_id']}", json={name_field: "Renamed"})
        assert r.status_code == 200
        assert r.json()[name_field] == "Renamed"

    def test_complete_sets_status(self, owner_client, route, name_field, status_field, model, label):
        created = self._create(owner_client, route, name_field).json()
        r = owner_client.post(f"/api/{route}/{created['system_id']}/complete")
        assert r.status_code == 200
        assert r.json()[status_field] == "Completed"
        assert r.json()["completed_at"] is not None

    def test_delete_removes_and_logs(self, owner_client, db_session, route, name_field, status_field, model, label):
        created = self._create(owner_client, route, name_field).json()
        r = owner_client.delete(f"/api/{route}/{created['system_id']}")
        assert r.status_code == 200
        assert r.json()["status"] == "success"
        assert owner_client.get(f"/api/{route}/{created['system_id']}").status_code == 404
        # The db_session transaction is isolated per test, so exactly one
        # deleted_record should have been staged by this delete.
        assert db_session.query(models.DeletedRecord).count() == 1
        # The log must actually identify what was deleted. A media type with no
        # branch in log_deleted_record still writes a row, but every name column
        # comes back NULL.
        logged = db_session.query(models.DeletedRecord).one()
        assert logged.type == label
        assert logged.name_cn == "Smoke Test"

    def test_guest_cannot_create(self, client, route, name_field, status_field, model, label):
        r = client.post(f"/api/{route}/", json={name_field: "Nope"})
        assert r.status_code == 401

    def test_guest_cannot_delete(self, owner_client, client, route, name_field, status_field, model, label):
        created = self._create(owner_client, route, name_field).json()
        r = client.delete(f"/api/{route}/{created['system_id']}")
        assert r.status_code == 401
