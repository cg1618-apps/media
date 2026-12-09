"""
API tests for /api/random-picker-defaults — the random picker's default
filters and the admin page that edits them.

Reads are open to everyone (the picker is); writes need manage.catalog. A
gated type's mode is refused to a session that may not see the type: that
refusal is tested with the hentai label EXISTING (an entry carries it), since
a label nobody has created gates nothing and the refusal would pass vacuously.

Requires PostgreSQL (the run's own database). See tests/api/conftest.py.
"""

import uuid

import pytest

from app import models
from app.routers.random_picker_defaults import PICKER_DEFAULTS_PREFIX
from app.services.domain.content_labels import label_keys_for_entry

ROUTE = "/api/random-picker-defaults"


def _row(db_session, mode):
    return (
        db_session.query(models.SystemConfigs)
        .filter(models.SystemConfigs.config_key == f"{PICKER_DEFAULTS_PREFIX}{mode}")
        .first()
    )


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------


def test_a_reader_reads_an_unconfigured_mode_as_no_filters(guest_reader):
    res = guest_reader.get(f"{ROUTE}/franchise")
    assert res.status_code == 200
    assert res.json() == {"mode": "franchise", "version": 1, "filters": {}, "weighted": True}


def test_a_guest_cannot_save(client):
    assert client.put(f"{ROUTE}/franchise", json={"filters": {}}).status_code == 401


def test_a_guest_cannot_reset(client):
    assert client.delete(f"{ROUTE}/franchise").status_code == 401


def test_a_member_without_manage_catalog_cannot_save(user_client):
    res = user_client.put(f"{ROUTE}/anime", json={"filters": {"airingType": ["TV"]}})
    assert res.status_code == 401


# ---------------------------------------------------------------------------
# Save / round-trip
# ---------------------------------------------------------------------------


def test_save_then_everyone_reads_it(owner_client, guest_reader, db_session):
    filters = {"airingType": ["TV", "OVA"], "bahaOnly": True}
    res = owner_client.put(f"{ROUTE}/anime", json={"filters": filters})
    assert res.status_code == 200, res.text
    assert _row(db_session, "anime") is not None

    # Every reader of the picker opens with the saved defaults, not only the
    # account that saved them.
    assert guest_reader.get(f"{ROUTE}/anime").json()["filters"] == filters


def test_save_replaces_wholesale(owner_client):
    owner_client.put(f"{ROUTE}/franchise", json={"filters": {"myRating": ["S"], "decade": ["2010s"]}})
    owner_client.put(f"{ROUTE}/franchise", json={"filters": {"myRating": ["A"]}})
    assert owner_client.get(f"{ROUTE}/franchise").json()["filters"] == {"myRating": ["A"]}


def test_weighting_is_on_unless_saved_off(owner_client, guest_reader, db_session):
    # A row saved before the flag existed carries no "weighted" key, and
    # reads as weighted, like a mode with nothing saved.
    db_session.add(
        models.SystemConfigs(
            config_key="random_picker_defaults:book", config_value='{"filters": {}}'
        )
    )
    db_session.commit()
    assert guest_reader.get(f"{ROUTE}/book").json()["weighted"] is True

    owner_client.put(f"{ROUTE}/anime", json={"filters": {}, "weighted": False})
    assert guest_reader.get(f"{ROUTE}/anime").json()["weighted"] is False
    assert guest_reader.get(f"{ROUTE}/franchise").json()["weighted"] is True


def test_reset_deletes_the_row_and_is_idempotent(owner_client, db_session):
    owner_client.put(f"{ROUTE}/manga", json={"filters": {"region": ["JP"]}})
    assert owner_client.delete(f"{ROUTE}/manga").status_code == 200
    assert _row(db_session, "manga") is None
    assert owner_client.get(f"{ROUTE}/manga").json()["filters"] == {}
    assert owner_client.delete(f"{ROUTE}/manga").status_code == 200


def test_modes_are_stored_apart(owner_client):
    owner_client.put(f"{ROUTE}/anime", json={"filters": {"airingType": ["TV"]}})
    assert owner_client.get(f"{ROUTE}/franchise").json()["filters"] == {}


def test_the_franchise_mode_saves_like_any_other(owner_client, guest_reader):
    res = owner_client.put(f"{ROUTE}/franchise", json={"filters": {"expectation": ["High"]}})
    assert res.status_code == 200
    assert guest_reader.get(f"{ROUTE}/franchise").json()["filters"] == {"expectation": ["High"]}


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------


def test_an_unknown_mode_is_400(owner_client):
    assert owner_client.get(f"{ROUTE}/hologram").status_code == 400
    assert owner_client.put(f"{ROUTE}/hologram", json={"filters": {}}).status_code == 400


def test_there_is_no_all_mode(owner_client):
    # The picker draws one type, or franchises; there is no mode over every type.
    assert owner_client.get(f"{ROUTE}/all").status_code == 400
    assert owner_client.put(f"{ROUTE}/all", json={"filters": {}}).status_code == 400


@pytest.mark.parametrize(
    "filters",
    [
        {"bad key!": ["x"]},
        {"airingType": "TV"},
        {"airingType": ["x" * 101]},
        {"airingType": [str(i) for i in range(101)]},
        {f"k{i}": True for i in range(51)},
    ],
)
def test_malformed_filters_are_422(owner_client, filters):
    assert owner_client.put(f"{ROUTE}/anime", json={"filters": filters}).status_code == 422


def test_unreadable_stored_json_reads_as_no_filters(owner_client, db_session):
    db_session.add(
        models.SystemConfigs(config_key=f"{PICKER_DEFAULTS_PREFIX}game", config_value="{nope")
    )
    db_session.flush()
    assert owner_client.get(f"{ROUTE}/game").json()["filters"] == {}


def test_picker_defaults_do_not_leak_into_announcements(owner_client):
    """Both features share system_configs; their key namespaces must not mix."""
    owner_client.post("/api/announcements/", json={"title": "Notice", "body": "Hello"})
    owner_client.put(f"{ROUTE}/franchise", json={"filters": {"myRating": ["S"]}})
    announcements = owner_client.get("/api/announcements/").json()
    assert [a["title"] for a in announcements] == ["Notice"]


# ---------------------------------------------------------------------------
# Gated modes
# ---------------------------------------------------------------------------


@pytest.fixture
def hentai_label_exists(owner_client, db_session, franchise_for):
    """An entry carrying the hentai label, so the gate has a label to hide."""
    res = owner_client.post(
        "/api/hentai/",
        json={"hentai_name_cn": "Picker Gate",
              "franchise_id": str(franchise_for("hentai").system_id)},
    )
    assert res.status_code == 201, res.text
    assert label_keys_for_entry(db_session, uuid.UUID(res.json()["system_id"])) == ["hentai", "nsfw"]


def test_a_safe_mode_reader_is_not_told_a_gated_mode_exists(guest_reader, hentai_label_exists):
    assert guest_reader.get(f"{ROUTE}/hentai").status_code == 404


def test_an_unrestricted_session_reads_the_gated_mode(owner_client, hentai_label_exists):
    """The mirror, with the same label in place."""
    owner_client.put(f"{ROUTE}/hentai", json={"filters": {"watchingStatus": ["Planned"]}})
    res = owner_client.get(f"{ROUTE}/hentai")
    assert res.status_code == 200
    assert res.json()["filters"] == {"watchingStatus": ["Planned"]}
