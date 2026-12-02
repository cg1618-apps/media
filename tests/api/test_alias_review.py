"""
The Alias Review page's API (/api/aliases): the pending list and its count,
and the three actions - map, new option, block - each with a preview that
writes nothing.

Requires PostgreSQL (the run's own database). See tests/api/conftest.py.
"""

import uuid

import pytest

from app import models
from app.services.domain.aliases import record_source_values
from app.services.domain.credits import replace_tags, tag_values
from app.services.rbac.permissions import PERM_MANAGE_CATALOG
from app.services.rbac.seed import default_user_permissions
from tests.api.conftest import make_viewer


def _entry(db, model, **fields):
    entry = model(system_id=uuid.uuid4(), **fields)
    db.add(entry)
    db.flush()
    return entry


def _record(db, entry, media_type, values, source="mal", additive=False):
    record_source_values(db, entry, media_type, source, values, additive=additive)


def _option(db, category, value, scopes=()):
    option = models.SystemOption(category=category, value=value)
    db.add(option)
    db.flush()
    for scope in scopes:
        db.add(models.SystemOptionScope(option_id=option.system_id, scope=scope))
    db.flush()
    return option


@pytest.fixture
def recorded(db_session):
    """Fantasy recorded on an anime and a manga, Isekai on the anime."""
    anime = _entry(db_session, models.Anime, anime_name_en="Frieren", mal_id=1)
    manga = _entry(db_session, models.Manga, manga_name_en="Berserk", mal_id=2)
    _record(db_session, anime, "anime", {"genre": ["Fantasy", "Isekai"]})
    _record(db_session, manga, "manga", {"genre": ["fantasy"]})
    db_session.commit()
    return anime, manga


def _pending(client):
    response = client.get("/api/aliases/pending")
    assert response.status_code == 200, response.text
    return {(g["source"], g["kind"], g["value"]): g for g in response.json()}


# ------------------------------------------------------------- pending


def test_pending_groups_values_ignoring_case_with_their_entries(owner_client, recorded):
    anime, manga = recorded
    groups = _pending(owner_client)
    fantasy = groups[("mal", "genre", "Fantasy")]
    assert fantasy["entry_count"] == 2
    assert fantasy["media_types"] == ["anime", "manga"]
    assert {e["nav_path"] for e in fantasy["entries"]} == {
        f"/anime/{anime.system_id}",
        f"/manga/{manga.system_id}",
    }
    assert {e["display_name"] for e in fantasy["entries"]} == {"Frieren", "Berserk"}
    assert owner_client.get("/api/aliases/pending/count").json() == {"count": 2}


def test_a_value_mapped_on_one_type_is_pending_only_on_the_other(
    owner_client, db_session, recorded
):
    option = _option(db_session, "Genre Main", "奇幻")
    alias = models.SystemOptionAlias(option_id=option.system_id, source="mal", value="Fantasy")
    db_session.add(alias)
    db_session.flush()
    db_session.add(models.SystemOptionAliasType(alias_id=alias.id, media_type="manga"))
    db_session.commit()
    fantasy = _pending(owner_client)[("mal", "genre", "Fantasy")]
    assert fantasy["media_types"] == ["anime"]
    assert fantasy["entry_count"] == 1


def test_the_review_api_asks_manage_options(client, db_session, recorded):
    """A catalogue editor without the page key is refused, against recorded
    values that are there. The mirror is the next test: the admin, holding
    the key and no manage.catalog, is let in."""
    editor = make_viewer(
        db_session, client, "cat-editor", default_user_permissions() | {PERM_MANAGE_CATALOG}
    )
    assert editor.get("/api/aliases/pending").status_code in (401, 403)
    assert editor.get("/api/aliases/pending/count").status_code in (401, 403)
    assert (
        editor.post(
            "/api/aliases/block",
            json={"source": "mal", "value": "Fantasy", "media_types": ["anime"]},
        ).status_code
        in (401, 403)
    )


def test_the_admin_reads_the_pending_list(admin_client, recorded):
    response = admin_client.get("/api/aliases/pending/count")
    assert response.status_code == 200
    assert response.json()["count"] == 2


# ------------------------------------------------------------- map


def test_map_previews_then_tags_and_widens_the_scope(owner_client, db_session, recorded):
    anime, manga = recorded
    option = _option(db_session, "Genre Main", "奇幻", scopes=["anime"])
    db_session.commit()
    body = {
        "source": "mal",
        "kind": "genre",
        "value": "Fantasy",
        "option_ids": [str(option.system_id)],
    }

    preview = owner_client.post("/api/aliases/map", json={**body, "preview": True})
    assert preview.status_code == 200, preview.text
    assert preview.json()["tags_added"] == 2
    assert preview.json()["scope_additions"] == [
        {
            "option_id": str(option.system_id),
            "category": "Genre Main",
            "value": "奇幻",
            "media_types": ["manga"],
        }
    ]
    assert db_session.query(models.SystemOptionAlias).filter_by(source="mal").count() == 0
    assert tag_values(db_session, anime.system_id, "genre_main") == []

    done = owner_client.post("/api/aliases/map", json=body)
    assert done.status_code == 200, done.text
    assert tag_values(db_session, anime.system_id, "genre_main") == ["奇幻"]
    assert tag_values(db_session, manga.system_id, "genre_main") == ["奇幻"]
    scopes = {
        s.scope
        for s in db_session.query(models.SystemOptionScope).filter_by(option_id=option.system_id)
    }
    assert scopes == {"anime", "manga"}
    assert ("mal", "genre", "Fantasy") not in _pending(owner_client)


def test_map_adds_beside_a_hand_set_tag(owner_client, db_session, recorded):
    anime, _manga = recorded
    replace_tags(db_session, anime.system_id, "genre_main", ["科幻"])
    option = _option(db_session, "Genre Main", "奇幻")
    db_session.commit()
    owner_client.post(
        "/api/aliases/map",
        json={
            "source": "mal", "kind": "genre", "value": "Fantasy",
            "option_ids": [str(option.system_id)],
        },
    )
    assert tag_values(db_session, anime.system_id, "genre_main") == ["科幻", "奇幻"]


def test_map_limited_to_a_type_tags_that_type_alone(owner_client, db_session, recorded):
    anime, manga = recorded
    option = _option(db_session, "Genre Sub", "奇幻")
    db_session.commit()
    response = owner_client.post(
        "/api/aliases/map",
        json={
            "source": "mal", "kind": "genre", "value": "Fantasy",
            "option_ids": [str(option.system_id)], "media_types": ["manga"],
        },
    )
    assert response.status_code == 200, response.text
    assert tag_values(db_session, manga.system_id, "genre_sub") == ["奇幻"]
    assert tag_values(db_session, anime.system_id, "genre_sub") == []


def test_a_mode_cannot_be_mapped_into_another_category(owner_client, db_session):
    label = _option(db_session, "Label", "單人向")
    db_session.commit()
    response = owner_client.post(
        "/api/aliases/map",
        json={
            "source": "igdb", "kind": "mode", "value": "Single player",
            "option_ids": [str(label.system_id)],
        },
    )
    assert response.status_code == 422
    assert "Game Mode" in response.text


def test_map_onto_a_blocked_type_is_refused(owner_client, db_session, recorded):
    option = _option(db_session, "Genre Main", "奇幻")
    db_session.commit()
    owner_client.post(
        "/api/aliases/block",
        json={"source": "mal", "value": "Fantasy", "media_types": ["manga"]},
    )
    body = {
        "source": "mal", "kind": "genre", "value": "Fantasy",
        "option_ids": [str(option.system_id)],
    }
    refused = owner_client.post("/api/aliases/map", json=body)
    assert refused.status_code == 422
    assert "blocked on manga" in refused.text
    allowed = owner_client.post("/api/aliases/map", json={**body, "media_types": ["anime"]})
    assert allowed.status_code == 200, allowed.text


# ------------------------------------------------------------- new option


def test_new_option_is_created_scoped_to_the_recorded_types(owner_client, db_session, recorded):
    anime, manga = recorded
    body = {
        "source": "mal", "kind": "genre", "value": "Isekai",
        "category": "Genre Main", "option_value": "異世界",
    }
    preview = owner_client.post("/api/aliases/new-option", json={**body, "preview": True})
    assert preview.status_code == 200, preview.text
    assert preview.json()["new_option_scopes"] == ["anime"]
    assert (
        db_session.query(models.SystemOption).filter_by(category="Genre Main", value="異世界").count()
        == 0
    )

    done = owner_client.post("/api/aliases/new-option", json=body)
    assert done.status_code == 200, done.text
    option = db_session.query(models.SystemOption).filter_by(
        category="Genre Main", value="異世界"
    ).one()
    assert [s.scope for s in option.scopes] == ["anime"]
    assert tag_values(db_session, anime.system_id, "genre_main") == ["異世界"]
    assert tag_values(db_session, manga.system_id, "genre_main") == []


def test_new_option_refuses_a_value_the_category_holds(owner_client, db_session, recorded):
    _option(db_session, "Genre Main", "異世界")
    db_session.commit()
    response = owner_client.post(
        "/api/aliases/new-option",
        json={
            "source": "mal", "kind": "genre", "value": "Isekai",
            "category": "Genre Main", "option_value": "異世界",
        },
    )
    assert response.status_code == 422


# ------------------------------------------------------------- block


def test_block_removes_only_the_tags_its_aliases_gave(owner_client, db_session, recorded):
    """A hand-set 奇幻 on the manga survives; the alias's 奇幻 on the anime
    goes. The anime is blocked, the manga is the mirror on another type."""
    anime, manga = recorded
    option = _option(db_session, "Genre Main", "奇幻")
    db_session.commit()
    owner_client.post(
        "/api/aliases/map",
        json={
            "source": "mal", "kind": "genre", "value": "Fantasy",
            "option_ids": [str(option.system_id)],
        },
    )
    assert tag_values(db_session, anime.system_id, "genre_main") == ["奇幻"]
    assert tag_values(db_session, manga.system_id, "genre_main") == ["奇幻"]

    body = {"source": "mal", "value": "Fantasy", "media_types": ["anime"]}
    preview = owner_client.post("/api/aliases/block", json={**body, "preview": True})
    assert preview.status_code == 200, preview.text
    assert preview.json()["tags_removed"] == 1
    change = preview.json()["alias_changes"][0]
    assert change["from_types"] == [] and "anime" not in change["to_types"]
    assert "manga" in change["to_types"]
    assert tag_values(db_session, anime.system_id, "genre_main") == ["奇幻"]

    done = owner_client.post("/api/aliases/block", json=body)
    assert done.status_code == 200, done.text
    db_session.expire_all()
    assert tag_values(db_session, anime.system_id, "genre_main") == []
    assert tag_values(db_session, manga.system_id, "genre_main") == ["奇幻"]

    blocked = owner_client.get("/api/aliases/blocked").json()
    assert [(b["source"], b["value"], b["media_types"]) for b in blocked] == [
        ("mal", "Fantasy", ["anime"])
    ]
    # Blocked is not pending, and a later fetch drops it on the anime.
    assert ("mal", "genre", "Fantasy") not in _pending(owner_client)
    _record(db_session, anime, "anime", {"genre": ["Fantasy"]}, additive=True)
    assert tag_values(db_session, anime.system_id, "genre_main") == []


def test_block_never_removes_a_hand_set_tag(owner_client, db_session, recorded):
    anime, _manga = recorded
    replace_tags(db_session, anime.system_id, "genre_main", ["奇幻"])
    db_session.commit()
    preview = owner_client.post(
        "/api/aliases/block",
        json={"source": "mal", "value": "Fantasy", "media_types": ["anime"], "preview": True},
    )
    assert preview.json()["tags_removed"] == 0
    owner_client.post(
        "/api/aliases/block",
        json={"source": "mal", "value": "Fantasy", "media_types": ["anime"]},
    )
    assert tag_values(db_session, anime.system_id, "genre_main") == ["奇幻"]


def test_block_needs_a_type(owner_client, recorded):
    response = owner_client.post(
        "/api/aliases/block", json={"source": "mal", "value": "Fantasy", "media_types": []}
    )
    assert response.status_code == 422


def test_unblock_makes_the_value_pending_again(owner_client, db_session, recorded):
    owner_client.post(
        "/api/aliases/block",
        json={"source": "mal", "value": "Fantasy", "media_types": ["anime", "manga"]},
    )
    assert ("mal", "genre", "Fantasy") not in _pending(owner_client)
    response = owner_client.post(
        "/api/aliases/unblock",
        json={"source": "mal", "value": "Fantasy", "media_types": ["anime"]},
    )
    assert response.status_code == 200, response.text
    assert response.json()["media_types"] == ["manga"]
    fantasy = _pending(owner_client)[("mal", "genre", "Fantasy")]
    assert fantasy["media_types"] == ["anime"]
    assert fantasy["blocked_types"] == ["manga"]
