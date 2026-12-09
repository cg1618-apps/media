"""
The hentai media type: CRUD, the vocabularies, the required label, who may
see an entry, and its franchises.

Every refusal test here reads an entry that CARRIES the `hentai` label - the
label is attached by the server on every write, and each refusal asserts it is
there first - so the hidden set is never empty and the gate has something to
refuse. Each refusal is paired with its mirror: `owner_client` sits in
`unrestricted`, which carries every label, and reads the same entry back.

The narrow viewers:
  client              anonymous, resolves to `safe`
  mode_client(...)    a signed-in account sitting in `normal` or `borderline`

Requires PostgreSQL (the run's own database). See tests/api/conftest.py.
"""

import uuid

import pytest

from app import models
from app.services.domain.content_labels import (
    label_keys_for_entry,
    label_keys_for_franchise,
)
from app.services.domain.hierarchy import resolve_franchise
from app.services.rbac import cache as rbac_cache
from app.services.rbac.seed_modes import ensure_access_mode_seed
from app.services.security import get_password_hash
from tests.api.conftest import role_id_for

ROUTE = "/api/hentai"
LABEL = "hentai"
TITLE = "Zvornik Hidden Hentai"


def _create(owner_client, franchise_for, **fields):
    payload = {
        "hentai_name_cn": TITLE,
        "franchise_id": str(franchise_for("hentai").system_id),
        **fields,
    }
    response = owner_client.post(f"{ROUTE}/", json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def _db_entry(db_session, body) -> models.Hentai:
    return db_session.get(models.Hentai, uuid.UUID(body["system_id"]))


@pytest.fixture
def plain_member(db_session):
    """A signed-in account with no mode yet; mode_client gives it one."""
    user = models.User(
        id=uuid.uuid4(),
        username="hentai_member",
        hashed_password=get_password_hash("x"),
        role_id=role_id_for(db_session, "user"),
    )
    db_session.add(user)
    db_session.flush()
    return user


# ---------------------------------------------------------------------------
# CRUD
# ---------------------------------------------------------------------------


def test_an_entry_round_trips(owner_client, franchise_for):
    body = _create(
        owner_client,
        franchise_for,
        hentai_name_jp="日本語タイトル",
        hentai_name_roman="Nihongo",
        source_material="Manga",
        originality="同人",
        series_number=2,
        airing_status="Finished Airing",
        release_date="2024-05",
        ep_total=4,
    )
    fetched = owner_client.get(f"{ROUTE}/{body['public_id']}").json()
    assert fetched["ep_total"] == 4
    assert fetched["source_material"] == "Manga"
    assert fetched["originality"] == "同人"
    assert fetched["series_number"] == 2
    assert fetched["airing_status"] == "Finished Airing"
    assert fetched["release_date"] == "2024-05"
    assert fetched["display_name"] == TITLE
    assert fetched["watching_status"] == "Might Watch"


def test_an_author_is_credited_and_read_back(owner_client, franchise_for):
    """h-comic's author role, on hentai: written through /api/credits like
    every credit, read back joined and as linkable refs labelled Author."""
    body = _create(owner_client, franchise_for)
    response = owner_client.put(
        f"/api/credits/hentai/{body['system_id']}",
        json={"credits": {"author": ["Zvornik Writer", "Zvornik Second"]}},
    )
    assert response.status_code == 200, response.text

    fetched = owner_client.get(f"{ROUTE}/{body['public_id']}").json()
    assert fetched["author"] == "Zvornik Writer, Zvornik Second"
    refs = fetched["credit_refs"]["author"]
    assert [r["display_name"] for r in refs] == ["Zvornik Writer", "Zvornik Second"]
    assert {r["label"] for r in refs} == {"Author"}
    credits = owner_client.get(f"/api/credits/hentai/{body['system_id']}").json()
    assert credits["credits"]["author"] == ["Zvornik Writer", "Zvornik Second"]

    # An update replaces the set; an empty list clears it.
    owner_client.put(
        f"/api/credits/hentai/{body['system_id']}",
        json={"credits": {"author": ["Zvornik Third"]}},
    )
    assert owner_client.get(f"{ROUTE}/{body['public_id']}").json()["author"] == "Zvornik Third"
    owner_client.put(
        f"/api/credits/hentai/{body['system_id']}", json={"credits": {"author": []}}
    )
    cleared = owner_client.get(f"{ROUTE}/{body['public_id']}").json()
    assert cleared["author"] is None
    assert "author" not in cleared["credit_refs"]


def test_display_name_falls_back_through_the_names(owner_client, franchise_for):
    body = _create(owner_client, franchise_for, hentai_name_cn=None, hentai_name_roman="Romaji Only")
    assert body["display_name"] == "Romaji Only"


@pytest.mark.parametrize(
    "field,value",
    [
        ("source_material", "Comic"),
        ("originality", "fan work"),
        # The value before its rename to 原版.
        ("originality", "原創"),
        ("airing_status", "Animated"),
        ("usefulness", "very"),
    ],
)
def test_the_vocabularies_are_checked_on_create(owner_client, franchise_for, field, value):
    response = owner_client.post(
        f"{ROUTE}/",
        json={
            "hentai_name_cn": TITLE,
            "franchise_id": str(franchise_for("hentai").system_id),
            field: value,
        },
    )
    assert response.status_code == 422


def test_a_game_source_and_the_renamed_originality_are_accepted(owner_client, franchise_for):
    """The mirror of the refusals above: the same fields take the new values."""
    response = owner_client.post(
        f"{ROUTE}/",
        json={
            "hentai_name_cn": TITLE,
            "franchise_id": str(franchise_for("hentai").system_id),
            "source_material": "Game",
            "originality": "原版",
        },
    )
    assert response.status_code in (200, 201), response.text
    assert (response.json()["source_material"], response.json()["originality"]) == (
        "Game",
        "原版",
    )


def test_the_vocabularies_are_checked_on_the_tracker_patch(owner_client, franchise_for):
    body = _create(owner_client, franchise_for)
    for payload in (
        {"source_material": "Comic"},
        {"originality": "原創"},
        {"airing_status": "Animated"},
        {"usefulness": "very"},
    ):
        response = owner_client.patch(f"{ROUTE}/{body['system_id']}", json=payload)
        assert response.status_code == 422, payload


def test_the_personal_fields_land_on_the_list_row(owner_client, db_session, owner_user, franchise_for):
    body = _create(owner_client, franchise_for)
    response = owner_client.patch(
        f"{ROUTE}/{body['system_id']}",
        json={"watching_status": "Active Watching", "my_rating": "A", "usefulness": "實用"},
    )
    assert response.status_code == 200, response.text
    row = (
        db_session.query(models.UserMediaList)
        .filter_by(user_id=owner_user.id, media_id=uuid.UUID(body["system_id"]))
        .one()
    )
    assert (row.status, row.my_rating, row.usefulness) == ("Active Watching", "A", "實用")
    assert response.json()["usefulness"] == "實用"


def test_complete_marks_it_watched_and_aired(owner_client, franchise_for):
    body = _create(owner_client, franchise_for, airing_status="Airing", ep_total=3)
    response = owner_client.post(f"{ROUTE}/{body['system_id']}/complete")
    assert response.status_code == 200
    assert response.json()["watching_status"] == "Completed"
    assert response.json()["airing_status"] == "Finished Airing"
    # Every episode there is: the counter is carried to the total.
    assert response.json()["ep_fin"] == 3


# ---------------------------------------------------------------------------
# The episode tracker: ep_total on the entry, ep_fin on the viewer's row
# ---------------------------------------------------------------------------


def test_an_update_changes_the_episode_total(owner_client, franchise_for):
    body = _create(owner_client, franchise_for, ep_total=2)
    response = owner_client.put(
        f"{ROUTE}/{body['system_id']}",
        json={"ep_total": 6, "franchise_id": body["franchise_id"]},
    )
    assert response.status_code == 200, response.text
    assert response.json()["ep_total"] == 6
    assert owner_client.get(f"{ROUTE}/{body['public_id']}").json()["ep_total"] == 6


def test_ep_fin_lands_on_the_list_row(owner_client, db_session, owner_user, franchise_for):
    body = _create(owner_client, franchise_for, ep_total=4)
    response = owner_client.patch(f"{ROUTE}/{body['system_id']}", json={"ep_fin": 2})
    assert response.status_code == 200, response.text
    assert response.json()["ep_fin"] == 2
    row = (
        db_session.query(models.UserMediaList)
        .filter_by(user_id=owner_user.id, media_id=uuid.UUID(body["system_id"]))
        .one()
    )
    assert row.ep_fin == 2
    # A catalogue column, never the viewer's.
    assert _db_entry(db_session, body).ep_total == 4


def test_stepping_to_the_total_finishes_it(owner_client, franchise_for):
    body = _create(owner_client, franchise_for, airing_status="Airing", ep_total=2)
    owner_client.patch(
        f"{ROUTE}/{body['system_id']}", json={"watching_status": "Active Watching", "ep_fin": 1}
    )
    response = owner_client.patch(f"{ROUTE}/{body['system_id']}", json={"ep_fin": 2})
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["ep_fin"] == 2
    assert data["watching_status"] == "Completed"
    assert data["airing_status"] == "Finished Airing"


def test_stepping_below_the_total_does_not(owner_client, franchise_for):
    # The mirror case: the same entry, one short of its total.
    body = _create(owner_client, franchise_for, airing_status="Airing", ep_total=3)
    owner_client.patch(
        f"{ROUTE}/{body['system_id']}", json={"watching_status": "Active Watching"}
    )
    response = owner_client.patch(f"{ROUTE}/{body['system_id']}", json={"ep_fin": 2})
    data = response.json()
    assert data["watching_status"] == "Active Watching"
    assert data["airing_status"] == "Airing"


def test_my_list_put_accepts_ep_fin(owner_client, mode_client, plain_member, franchise_for):
    """A member, not the admin: root holds no list rows."""
    body = _create(owner_client, franchise_for, ep_total=4)
    member = mode_client("unrestricted", user=plain_member)
    response = member.put(f"/api/me/list/{body['system_id']}", json={"ep_fin": 3})
    assert response.status_code == 200, response.text
    assert response.json()["ep_fin"] == 3


def test_delete_removes_the_entry(owner_client, db_session, franchise_for):
    body = _create(owner_client, franchise_for)
    response = owner_client.delete(f"{ROUTE}/{body['system_id']}")
    assert response.status_code == 200
    assert _db_entry(db_session, body) is None
    assert db_session.get(models.Media, uuid.UUID(body["system_id"])) is None
    assert db_session.query(models.DeletedRecord).filter_by(type="Hentai").count() == 1


# ---------------------------------------------------------------------------
# The label: stamped on every write path, never removable
# ---------------------------------------------------------------------------


def test_create_stamps_the_label(owner_client, db_session, franchise_for):
    body = _create(owner_client, franchise_for)
    assert label_keys_for_entry(db_session, uuid.UUID(body["system_id"])) == [LABEL, "nsfw"]
    assert [label["key"] for label in body["content_labels"]] == [LABEL, "nsfw"]


def test_update_and_patch_restore_a_label_removed_behind_the_api(
    owner_client, db_session, franchise_for
):
    body = _create(owner_client, franchise_for)
    entry_id = uuid.UUID(body["system_id"])
    for method, payload in (
        ("put", {"hentai_name_en": "x", "franchise_id": body["franchise_id"]}),
        ("patch", {"series_number": 1}),
    ):
        db_session.query(models.MediaContentLabel).filter_by(media_id=entry_id).delete()
        db_session.flush()
        assert label_keys_for_entry(db_session, entry_id) == []
        response = getattr(owner_client, method)(f"{ROUTE}/{entry_id}", json=payload)
        assert response.status_code == 200, response.text
        assert label_keys_for_entry(db_session, entry_id) == [LABEL, "nsfw"], method


def test_the_label_endpoint_refuses_to_remove_it(owner_client, db_session, franchise_for):
    body = _create(owner_client, franchise_for)
    response = owner_client.put(
        f"/api/content-labels/entry/hentai/{body['system_id']}",
        json={"label_keys": []},
    )
    assert response.status_code == 422
    assert label_keys_for_entry(db_session, uuid.UUID(body["system_id"])) == [LABEL, "nsfw"]


def test_the_label_endpoint_accepts_a_set_that_keeps_it(
    owner_client, db_session, nsfw_label, franchise_for
):
    body = _create(owner_client, franchise_for)
    response = owner_client.put(
        f"/api/content-labels/entry/hentai/{body['system_id']}",
        json={"label_keys": [LABEL, "nsfw"]},
    )
    assert response.status_code == 200, response.text
    assert label_keys_for_entry(db_session, uuid.UUID(body["system_id"])) == [
        LABEL,
        "nsfw",
    ]


def test_the_required_label_cannot_be_deleted(owner_client, db_session):
    """Labels are code: there is no route that deletes one, so the label an
    entry of this type requires survives an admin's attempt."""
    label = db_session.query(models.ContentLabel).filter_by(key=LABEL).one()
    response = owner_client.delete(f"/api/content-labels/{label.system_id}")
    assert response.status_code in (404, 405)
    assert db_session.query(models.ContentLabel).filter_by(key=LABEL).count() == 1


# ---------------------------------------------------------------------------
# Who sees it
# ---------------------------------------------------------------------------


@pytest.fixture
def labelled_hentai(owner_client, db_session, franchise_for):
    body = _create(owner_client, franchise_for)
    # The set the gate computes over is not empty: the entry carries the label.
    assert label_keys_for_entry(db_session, uuid.UUID(body["system_id"])) == [LABEL, "nsfw"]
    return body


def test_a_guest_gets_404_on_the_detail(client, labelled_hentai):
    assert client.get(f"{ROUTE}/{labelled_hentai['public_id']}").status_code == 404


def test_a_guest_does_not_find_it_in_the_list(client, labelled_hentai):
    listed = client.get(f"{ROUTE}/").json()
    assert all(e["system_id"] != labelled_hentai["system_id"] for e in listed)


def test_a_safe_mode_searcher_does_not_find_it(guest_reader, labelled_hentai):
    """Not an empty bucket but no bucket: an empty key would still say the
    type exists."""
    body = guest_reader.get("/api/search/", params={"q": "Zvornik"}).json()
    assert "hentai" not in body["results"]
    assert "manga" in body["results"]


def test_unrestricted_sees_it_everywhere(owner_client, labelled_hentai):
    """The mirror of the three refusals above."""
    assert owner_client.get(f"{ROUTE}/{labelled_hentai['public_id']}").status_code == 200
    listed = owner_client.get(f"{ROUTE}/").json()
    assert any(e["system_id"] == labelled_hentai["system_id"] for e in listed)
    body = owner_client.get("/api/search/", params={"q": "Zvornik"}).json()
    assert [e["system_id"] for e in body["results"]["hentai"]] == [
        labelled_hentai["system_id"]
    ]


@pytest.mark.parametrize("mode_key", ["safe", "normal", "borderline"])
def test_the_narrower_modes_get_404(mode_client, plain_member, labelled_hentai, mode_key):
    viewer = mode_client(mode_key, user=plain_member)
    assert viewer.get(f"{ROUTE}/{labelled_hentai['public_id']}").status_code == 404
    listed = viewer.get(f"{ROUTE}/").json()
    assert all(e["system_id"] != labelled_hentai["system_id"] for e in listed)


def test_the_unrestricted_mode_sees_it(mode_client, plain_member, labelled_hentai):
    """The mirror, through the same mode-client path as the refusals."""
    viewer = mode_client("unrestricted", user=plain_member)
    assert viewer.get(f"{ROUTE}/{labelled_hentai['public_id']}").status_code == 200


def test_only_unrestricted_carries_the_hentai_label(db_session, labelled_hentai):
    """
    The label exists and an entry carries it, so a mode that reached it would
    show here. Running the seed again is the boot that could hand it to
    `borderline`, which carries "all labels" as of its seed.
    """
    label = db_session.query(models.ContentLabel).filter_by(key=LABEL).one()
    ensure_access_mode_seed(db_session)
    rbac_cache.bump()

    carrying = {
        mode.key
        for mode in db_session.query(models.AccessMode)
        if label.system_id in rbac_cache.mode_sets(db_session, mode.system_id).label_ids
    }
    assert carrying == {"unrestricted"}


def test_me_names_both_gated_types_for_unrestricted(owner_client):
    assert owner_client.get("/api/auth/me").json()["visible_gated_types"] == [
        "h-comic",
        "h-game",
        "hentai",
    ]


def test_me_names_nothing_for_borderline(mode_client, plain_member):
    viewer = mode_client("borderline", user=plain_member)
    assert viewer.get("/api/auth/me").json()["visible_gated_types"] == []


# ---------------------------------------------------------------------------
# Franchises
# ---------------------------------------------------------------------------


def _franchise(db_session, franchise_type, name="Fate"):
    row = models.Franchise(
        system_id=uuid.uuid4(), franchise_type=franchise_type, franchise_name_en=name
    )
    db_session.add(row)
    db_session.flush()
    return row


def test_an_auto_created_franchise_is_typed_and_labelled(db_session):
    franchise_id = resolve_franchise(db_session, None, {"cn": TITLE}, "hentai")
    franchise = db_session.get(models.Franchise, franchise_id)
    assert franchise.franchise_type == "Hentai"
    assert label_keys_for_franchise(db_session, franchise.system_id) == [LABEL, "nsfw"]


def test_a_hentai_attaches_to_the_h_comic_franchise_of_its_name(db_session):
    """D5: an h-comic and its adaptation share a franchise."""
    own = _franchise(db_session, "H-Comic")
    franchise_id = resolve_franchise(db_session, None, {"en": "Fate"}, "hentai")
    assert str(franchise_id) == str(own.system_id)


def test_a_hentai_never_attaches_to_a_mainstream_franchise(db_session):
    mainstream = _franchise(db_session, "Anime")
    franchise_id = resolve_franchise(db_session, None, {"en": "Fate"}, "hentai")
    assert str(franchise_id) != str(mainstream.system_id)
    created = db_session.get(models.Franchise, franchise_id)
    assert created.franchise_type == "Hentai"


def test_a_mainstream_entry_never_attaches_to_a_hentai_franchise(db_session):
    own = _franchise(db_session, "Hentai")
    franchise_id = resolve_franchise(db_session, None, {"en": "Fate"}, "anime")
    assert str(franchise_id) != str(own.system_id)


def test_a_mainstream_franchise_named_by_id_is_refused(owner_client, db_session):
    mainstream = _franchise(db_session, "Anime")
    response = owner_client.post(
        f"{ROUTE}/",
        json={"hentai_name_cn": TITLE, "franchise_id": str(mainstream.system_id)},
    )
    assert response.status_code == 422


def test_a_mainstream_franchise_named_by_id_is_refused_on_the_update(
    owner_client, db_session, franchise_for
):
    body = _create(owner_client, franchise_for)
    mainstream = _franchise(db_session, "Anime")
    response = owner_client.put(
        f"{ROUTE}/{body['system_id']}", json={"franchise_id": str(mainstream.system_id)}
    )
    assert response.status_code == 422


def test_an_h_comic_franchise_named_by_id_is_accepted(owner_client, db_session, franchise_for):
    """The mirror: the same family is allowed."""
    own = _franchise(db_session, "H-Comic")
    body = _create(owner_client, franchise_for, franchise_id=str(own.system_id))
    assert body["franchise_id"] == str(own.system_id)


def _labelled_franchise_id(owner_client) -> str:
    """A Hentai franchise made through the API, which labels it from birth."""
    response = owner_client.post(
        "/api/franchise/", json={"franchise_name_en": "Zvornik H", "franchise_type": "Hentai"}
    )
    assert response.status_code == 200, response.text
    return response.json()["system_id"]


def test_the_franchise_label_cannot_be_removed(owner_client, db_session, franchise_for):
    body = _create(owner_client, franchise_for, franchise_id=_labelled_franchise_id(owner_client))
    response = owner_client.put(
        f"/api/content-labels/franchise/{body['franchise_id']}", json={"label_keys": []}
    )
    assert response.status_code == 422
    assert label_keys_for_franchise(db_session, uuid.UUID(body["franchise_id"])) == [LABEL, "nsfw"]


def test_a_hentai_franchise_hides_from_a_guest(client, owner_client, db_session, franchise_for):
    body = _create(owner_client, franchise_for, franchise_id=_labelled_franchise_id(owner_client))
    franchise_id = body["franchise_id"]
    assert label_keys_for_franchise(db_session, uuid.UUID(franchise_id)) == [LABEL, "nsfw"]
    assert client.get(f"/api/franchise/{franchise_id}").status_code == 404
    assert owner_client.get(f"/api/franchise/{franchise_id}").status_code == 200


# ---------------------------------------------------------------------------
# Duplicates, plan-next, orders
# ---------------------------------------------------------------------------


def test_duplicates_key_on_series_number(db_session, sample_franchise):
    from app.services.domain.duplicates import find_duplicate_hentai

    def add(number, name):
        entry = models.Hentai(
            franchise_id=sample_franchise.system_id,
            series_number=number,
            hentai_name_cn=name,
        )
        db_session.add(entry)
        return entry

    a = add(1, "Same")
    b = add(1, "same")
    add(2, "Same")  # the next entry of the series: not a duplicate
    db_session.flush()

    clusters = find_duplicate_hentai(db_session)
    assert len(clusters) == 1
    assert {row["system_id"] for row in clusters[0]} == {str(a.system_id), str(b.system_id)}


def test_find_all_duplicates_reports_hentai(db_session):
    from app.services.domain.duplicates import find_all_duplicates

    assert "hentai" in find_all_duplicates(db_session)


def test_plan_next_flags_watch_next_and_to_rewatch(owner_client, franchise_for):
    body = _create(owner_client, franchise_for)
    response = owner_client.put(
        f"{ROUTE}/{body['system_id']}",
        json={"watch_next": True, "to_rewatch": True, "franchise_id": body["franchise_id"]},
    )
    assert response.status_code == 200, response.text
    assert response.json()["watch_next"] is True
    assert response.json()["to_rewatch"] is True


def test_plan_next_kinds_are_entry_only():
    from app.utils.plan_next_kinds import ALLOWED_SCOPES, SIZE_THRESHOLDS

    assert ALLOWED_SCOPES["next"]["hentai"] == frozenset({"entry"})
    assert ALLOWED_SCOPES["rewatch"]["hentai"] == frozenset({"entry"})
    assert "hentai" not in SIZE_THRESHOLDS


def test_orders_treat_it_as_whole():
    from app.services.domain.order import _TOTAL_FIELDS, MEDIA_TYPE_MODELS

    assert MEDIA_TYPE_MODELS["hentai"] is models.Hentai
    assert "hentai" not in _TOTAL_FIELDS
