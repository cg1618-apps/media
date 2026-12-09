"""
A built-in order's steps are built for the viewer.

Release Order and the per-type release orders are generated on read from the
owner's media entries, so a media entry the viewer's mode hides must be left
out of them - on the detail, in the listing's step count, and in a follower's
progress - just as a hand-built order's hidden steps are dropped. See
docs/systems/orders.md, "Built-in orders", and docs/authorization.md.

Every refusal runs from a mode that hides `nsfw` (`client`, logged out, is
`safe`; `safe_follower` is a `self.list` account in a mode carrying no label),
and `hidden_anime` carries `nsfw` - the label is what makes refusal possible.
Its mirror is `user_client`, whose mode (`unrestricted`) carries every label,
so an absence proves the label did the hiding.

Requires PostgreSQL (the run's own database). See tests/api/conftest.py.
"""

import uuid

import pytest

from app import models
from app.services.rbac.permissions import PERM_SELF_LIST, media_type_perm
from app.services.rbac.seed import default_user_permissions
from tests.api.conftest import HIDDEN_NAME, make_viewer, nsfw_label  # noqa: F401

VISIBLE_NAME = "Zvornik Visible Sentinel"


@pytest.fixture
def visible_anime(db_session, sample_franchise):
    entry = models.Anime(
        system_id=uuid.uuid4(),
        franchise_id=sample_franchise.system_id,
        anime_name_en=VISIBLE_NAME,
        airing_type="TV",
        release_date_jp="2010",
    )
    db_session.add(entry)
    db_session.flush()
    return entry


@pytest.fixture(params=["release", "release-anime"])
def built_in(request, db_session, sample_franchise, visible_anime, hidden_anime):
    """Release Order and the anime one, each over one visible and one hidden anime."""
    order = models.OrderList(
        system_id=uuid.uuid4(),
        franchise_id=sample_franchise.system_id,
        list_name="Release Order",
        list_type="Release",
        auto_source=request.param,
    )
    db_session.add(order)
    db_session.flush()
    return order


@pytest.fixture
def safe_follower(db_session, client):
    """
    `client`, signed in as an ordinary member (so every media type is
    readable) with `self.list`, in a mode that carries no label.
    """
    make_viewer(
        db_session,
        client,
        "safefollower",
        default_user_permissions() | {PERM_SELF_LIST},
        label_keys=(),
    )
    return client


def _names(client, order):
    response = client.get(f"/api/order/lists/{order.system_id}")
    assert response.status_code == 200, response.text
    body = response.json()
    return [i["display_name"] for i in body["items"]], body["item_count"]


def _listed_count(client, order):
    response = client.get(
        "/api/order/lists", params={"franchise_id": str(order.franchise_id)}
    )
    assert response.status_code == 200, response.text
    (row,) = [r for r in response.json() if r["system_id"] == str(order.system_id)]
    return row["item_count"]


def test_the_detail_leaves_out_a_hidden_media_entry(client, built_in):
    names, count = _names(client, built_in)
    assert HIDDEN_NAME not in names
    assert VISIBLE_NAME in names
    assert count == 1


def test_the_detail_shows_it_to_a_mode_carrying_the_label(user_client, built_in):
    names, count = _names(user_client, built_in)
    assert HIDDEN_NAME in names
    assert VISIBLE_NAME in names
    assert count == 2


def test_the_listing_does_not_count_a_hidden_media_entry(client, built_in):
    assert _listed_count(client, built_in) == 1


def test_the_listing_counts_it_for_a_mode_carrying_the_label(user_client, built_in):
    assert _listed_count(user_client, built_in) == 2


def test_a_followers_progress_leaves_out_a_hidden_media_entry(
    safe_follower, built_in
):
    response = safe_follower.put(f"/api/order/lists/{built_in.system_id}/follow")
    assert response.status_code == 200, response.text
    assert response.json()["total"] == 1


def test_a_followers_progress_counts_it_in_a_mode_carrying_the_label(
    user_client, built_in
):
    response = user_client.put(f"/api/order/lists/{built_in.system_id}/follow")
    assert response.status_code == 200, response.text
    assert response.json()["total"] == 2


def test_a_hidden_media_entry_is_no_step_to_skip(
    safe_follower, user_client, built_in, hidden_anime
):
    path = f"/api/order/lists/{built_in.system_id}/follow"
    skip = f"{path}/skips/{hidden_anime.system_id}"
    assert safe_follower.put(path).status_code == 200
    assert safe_follower.put(skip).status_code == 404
    assert user_client.put(path).status_code == 200
    assert user_client.put(skip).status_code == 200


def test_release_order_leaves_out_a_media_type_the_role_cannot_read(
    db_session, client, user_client, sample_franchise, visible_anime
):
    """
    The anime is unlabelled; only the role's missing anime permission hides
    it, and the movie beside it keeps the order non-empty. The mirror is
    `user_client`, whose role reads anime.
    """
    movie = models.Movies(
        system_id=uuid.uuid4(),
        franchise_id=sample_franchise.system_id,
        movie_name_en="Zvornik Movie",
    )
    order = models.OrderList(
        system_id=uuid.uuid4(),
        franchise_id=sample_franchise.system_id,
        list_name="Release Order",
        list_type="Release",
        auto_source="release",
    )
    db_session.add_all([movie, order])
    db_session.flush()
    make_viewer(
        db_session,
        client,
        "noanime",
        default_user_permissions() - {media_type_perm("anime")},
    )

    names, count = _names(client, order)
    assert names == ["Zvornik Movie"]
    assert count == 1
    assert _listed_count(client, order) == 1

    names, count = _names(user_client, order)
    assert VISIBLE_NAME in names
    assert count == 2


# ---------------------------------------------------------------------------
# Reordering around steps hidden from the editor
# ---------------------------------------------------------------------------

SECOND_NAME = "Zvornik Second Visible"


@pytest.fixture
def hand_built(db_session, sample_franchise, visible_anime, hidden_anime):
    """A hand-built order: visible, hidden, visible. Load-bearing: the hidden
    step in the middle is what a reorder could move or a reply could name."""
    second = models.Anime(
        system_id=uuid.uuid4(),
        franchise_id=sample_franchise.system_id,
        anime_name_en=SECOND_NAME,
        airing_type="TV",
    )
    db_session.add(second)
    lst = models.OrderList(
        system_id=uuid.uuid4(),
        franchise_id=sample_franchise.system_id,
        list_name="By hand",
        list_type="Chronological",
    )
    db_session.add(lst)
    db_session.flush()
    items = []
    for position, entry in enumerate(
        (visible_anime, hidden_anime, second), start=1
    ):
        item = models.OrderItem(
            system_id=uuid.uuid4(),
            list_id=lst.system_id,
            position=float(position),
            media_type="anime",
            entry_id=entry.system_id,
        )
        db_session.add(item)
        items.append(item)
    db_session.flush()
    return lst, items


@pytest.fixture
def narrow_editor(db_session, client):
    """An editor whose mode carries no label, so `hidden_anime` is hidden."""
    from app.services.rbac.permissions import PERM_MANAGE_CATALOG
    from app.services.rbac.seed import ordinary_media_type_permissions

    make_viewer(
        db_session,
        client,
        "narroweditor",
        {PERM_MANAGE_CATALOG, *ordinary_media_type_permissions()},
        label_keys=(),
    )
    return client


def _reorder(c, lst, ordered):
    return c.put(
        f"/api/order/lists/{lst.system_id}/reorder",
        json={"item_ids": [str(item.system_id) for item in ordered]},
    )


def _positions(db_session, items):
    for item in items:
        db_session.refresh(item)
    return [item.position for item in items]


def test_a_hidden_step_keeps_its_position_when_the_editor_reorders(
    db_session, narrow_editor, hand_built
):
    lst, (first, hidden, second) = hand_built
    response = _reorder(narrow_editor, lst, [second, first])
    assert response.status_code == 200, response.text
    assert _positions(db_session, [second, hidden, first]) == [1.0, 2.0, 3.0]


def test_the_reorder_reply_leaves_out_a_hidden_media_entry(
    narrow_editor, hand_built
):
    lst, (first, _, second) = hand_built
    response = _reorder(narrow_editor, lst, [second, first])
    assert response.status_code == 200, response.text
    assert HIDDEN_NAME not in response.text


def test_naming_a_hidden_step_in_a_reorder_is_refused(narrow_editor, hand_built):
    lst, (first, hidden, second) = hand_built
    response = _reorder(narrow_editor, lst, [second, hidden, first])
    assert response.status_code == 400


def test_an_editor_who_sees_every_step_must_name_every_step(
    owner_client, hand_built
):
    """The mirror: in a mode carrying the label the step is visible, so a
    payload leaving it out is partial and refused."""
    lst, (first, hidden, second) = hand_built
    assert _reorder(owner_client, lst, [second, first]).status_code == 400
    response = _reorder(owner_client, lst, [second, hidden, first])
    assert response.status_code == 200, response.text
    assert HIDDEN_NAME in response.text
