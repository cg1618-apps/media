"""
The relations graph and scope listing must not name a hidden entry.

/for-entry and every entry route already answer 404 for a labelled entry, but
/api/media-relation/graph and /api/media-relation/?franchise_id= took no
viewer at all, so the hidden entry's display name, search names and cover
were readable from the canvas payload.

Requires PostgreSQL (the run's own database). See tests/api/conftest.py.
"""

import uuid

import pytest

from app import models
from tests.api.conftest import HIDDEN_NAME, hidden_anime, nsfw_label  # noqa: F401


@pytest.fixture
def hidden_relation(db_session, sample_anime, hidden_anime):
    row = models.MediaRelation(
        system_id=uuid.uuid4(),
        from_type="anime",
        from_id=hidden_anime.system_id,
        to_type="anime",
        to_id=sample_anime.system_id,
        relation_type="sequel",
    )
    db_session.add(row)
    db_session.flush()
    return row


def test_graph_omits_a_hidden_entry_and_its_edges(
    client, sample_franchise, sample_anime, hidden_relation, hidden_anime
):
    response = client.get(
        "/api/media-relation/graph", params={"franchise_id": str(sample_franchise.system_id)}
    )
    assert response.status_code == 200
    assert HIDDEN_NAME not in response.text
    assert str(hidden_anime.system_id) not in response.text
    body = response.json()
    assert str(sample_anime.system_id) in response.text
    assert body["edges"] == []


def test_scope_listing_omits_relations_touching_a_hidden_entry(
    client, sample_franchise, hidden_relation, hidden_anime
):
    response = client.get(
        "/api/media-relation/", params={"franchise_id": str(sample_franchise.system_id)}
    )
    assert response.status_code == 200
    assert str(hidden_anime.system_id) not in response.text


def test_admin_still_sees_the_hidden_node_and_edge(
    owner_client, sample_franchise, hidden_relation, hidden_anime
):
    response = owner_client.get(
        "/api/media-relation/graph", params={"franchise_id": str(sample_franchise.system_id)}
    )
    assert HIDDEN_NAME in response.text
    assert len(response.json()["edges"]) == 1


# ---------------------------------------------------------------------------
# /for-entry: a chained (derived) relation walks through visible entries only
# ---------------------------------------------------------------------------


def _corresponding(db_session, left, right):
    db_session.add(
        models.MediaRelation(
            system_id=uuid.uuid4(),
            from_type="anime",
            from_id=left.system_id,
            relation_type="corresponding",
            to_type="anime",
            to_id=right.system_id,
        )
    )
    db_session.flush()


@pytest.fixture
def chain_through_hidden(db_session, sample_franchise, sample_anime, hidden_anime):
    """sample_anime - hidden_anime - far end, all Corresponding. The far end is
    visible to everyone; it is reached only through the hidden entry."""
    far = models.Anime(
        system_id=uuid.uuid4(),
        franchise_id=sample_franchise.system_id,
        anime_name_en="Visible Far End",
    )
    db_session.add(far)
    db_session.flush()
    _corresponding(db_session, sample_anime, hidden_anime)
    _corresponding(db_session, hidden_anime, far)
    return far


def _for_entry(c, entry):
    response = c.get(
        "/api/media-relation/for-entry",
        params={"media_type": "anime", "entry_id": str(entry.system_id)},
    )
    assert response.status_code == 200
    return response.json()


def test_a_chain_is_not_walked_through_a_hidden_entry(
    client, sample_anime, hidden_anime, chain_through_hidden
):
    body = _for_entry(client, sample_anime)
    assert HIDDEN_NAME not in str(body)
    # The far end is visible on its own, but the only chain to it runs through
    # the hidden entry, so it is not a relation this viewer can be shown.
    assert str(chain_through_hidden.system_id) not in str(body)
    assert body == []


def test_the_same_chain_is_walked_for_a_viewer_who_sees_the_middle(
    owner_client, sample_anime, hidden_anime, chain_through_hidden
):
    rows = {r["other"]["display_name"]: r for r in _for_entry(owner_client, sample_anime)}
    assert set(rows) == {HIDDEN_NAME, "Visible Far End"}
    assert rows["Visible Far End"]["derived"] is True
    assert rows["Visible Far End"]["via"] == HIDDEN_NAME
