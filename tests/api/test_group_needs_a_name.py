"""
Every collection, franchise and series needs at least one name: the write
routes refuse with a 422 any create, update or patch whose result would leave
every name column blank after trimming, Pull skips and reports such a row,
and the ORM refuses to flush one by any other path.

Each refusal has a mirror on the same tier that differs only in carrying one
name, so a green refusal proves the name rule refused and not something else
the payload got wrong.

Requires PostgreSQL (the run's own database). See tests/api/conftest.py.
"""

import uuid

import pytest

from app import models
from app.services.pipelines import pull

MODELS = {
    "collection": models.Collection,
    "franchise": models.Franchise,
    "series": models.Series,
}
CREATED = {"collection": 200, "franchise": 200, "series": 201}


def _fields(tier: str) -> list[str]:
    return list(MODELS[tier]._name_fields)


def _blank_names(tier: str) -> dict:
    """Every name column of the tier, each blank in a different way."""
    blanks = ("", "   ", None)
    return {field: blanks[i % len(blanks)] for i, field in enumerate(_fields(tier))}


@pytest.fixture
def extra(db_session):
    """The smallest payload each tier accepts besides its names: a franchise
    needs a type, a series a franchise."""
    franchise = models.Franchise(franchise_name_en="Parent", franchise_type="Anime")
    db_session.add(franchise)
    db_session.flush()
    return {
        "collection": {},
        "franchise": {"franchise_type": "Anime"},
        "series": {"franchise_id": str(franchise.system_id)},
    }


def _named(tier, extra, field_index=0, name="Zvornik") -> dict:
    payload = _blank_names(tier)
    payload[_fields(tier)[field_index]] = name
    return {**payload, **extra[tier]}


def _create(client, tier, extra) -> str:
    created = client.post(f"/api/{tier}/", json=_named(tier, extra))
    assert created.status_code == CREATED[tier], created.text
    return created.json()["system_id"]


@pytest.mark.parametrize("tier", MODELS)
def test_create_without_a_name_is_refused(owner_client, db_session, extra, tier):
    before = db_session.query(MODELS[tier]).count()

    response = owner_client.post(f"/api/{tier}/", json={**_blank_names(tier), **extra[tier]})

    assert response.status_code == 422, response.text
    assert response.json()["detail"] == f"A {tier} needs at least one name."
    assert db_session.query(MODELS[tier]).count() == before


@pytest.mark.parametrize("tier", MODELS)
def test_create_with_any_one_name_is_stored(owner_client, extra, tier):
    """The mirror: the same payload with its LAST name column filled."""
    last = len(_fields(tier)) - 1
    response = owner_client.post(f"/api/{tier}/", json=_named(tier, extra, last))
    assert response.status_code == CREATED[tier], response.text


@pytest.mark.parametrize("tier", MODELS)
def test_update_that_blanks_every_name_is_refused(owner_client, extra, tier):
    system_id = _create(owner_client, tier, extra)

    response = owner_client.put(
        f"/api/{tier}/{system_id}", json={**_blank_names(tier), **extra[tier]}
    )

    assert response.status_code == 422, response.text
    stored = owner_client.get(f"/api/{tier}/{system_id}").json()
    assert stored[_fields(tier)[0]] == "Zvornik"


@pytest.mark.parametrize("tier", MODELS)
def test_update_that_moves_the_name_to_another_column_is_stored(owner_client, extra, tier):
    system_id = _create(owner_client, tier, extra)

    response = owner_client.put(
        f"/api/{tier}/{system_id}", json=_named(tier, extra, 1, "Sarajevo")
    )

    assert response.status_code == 200, response.text
    assert response.json()[_fields(tier)[1]] == "Sarajevo"


@pytest.mark.parametrize("tier", MODELS)
def test_patch_whose_result_has_no_name_is_refused(owner_client, extra, tier):
    system_id = _create(owner_client, tier, extra)

    response = owner_client.patch(f"/api/{tier}/{system_id}", json={_fields(tier)[0]: "  "})

    assert response.status_code == 422, response.text
    assert "needs at least one name" in response.json()["detail"]
    stored = owner_client.get(f"/api/{tier}/{system_id}").json()
    assert stored[_fields(tier)[0]] == "Zvornik"


@pytest.mark.parametrize("tier", MODELS)
def test_patch_that_leaves_a_name_is_stored(owner_client, extra, tier):
    """The mirror: one patch that does not touch the names, and one that
    clears the only name while filling another."""
    system_id = _create(owner_client, tier, extra)
    first, second = _fields(tier)[0], _fields(tier)[1]

    untouched = owner_client.patch(f"/api/{tier}/{system_id}", json={})
    assert untouched.status_code == 200, untouched.text

    moved = owner_client.patch(
        f"/api/{tier}/{system_id}", json={first: None, second: "Sarajevo"}
    )
    assert moved.status_code == 200, moved.text
    assert moved.json()[second] == "Sarajevo"


# ---------------------------------------------------------------------------
# The flush backstop
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("tier", MODELS)
def test_a_nameless_group_fails_the_flush(db_session, tier):
    db_session.add(MODELS[tier](**{_fields(tier)[0]: "  "}))
    with pytest.raises(ValueError, match="needs at least one name"):
        db_session.flush()


@pytest.mark.parametrize("tier", MODELS)
def test_a_named_group_flushes(db_session, tier):
    """The mirror: the same row with its last name filled."""
    db_session.add(MODELS[tier](**{_fields(tier)[0]: "  ", _fields(tier)[-1]: "Zvornik"}))
    db_session.flush()


def test_clearing_the_last_name_of_a_stored_group_fails_the_flush(db_session):
    franchise = models.Franchise(franchise_name_en="Kept")
    db_session.add(franchise)
    db_session.flush()

    franchise.franchise_name_en = None
    with pytest.raises(ValueError, match="needs at least one name"):
        db_session.flush()


# ---------------------------------------------------------------------------
# Pull
# ---------------------------------------------------------------------------


@pytest.fixture
def sheet(monkeypatch):
    def _install(headers, rows):
        monkeypatch.setattr(pull, "get_all_raw_rows", lambda tab: [headers] + rows)

    return _install


COLLECTION_HEADERS = ["system_id"] + _fields("collection")


def test_a_nameless_group_row_is_skipped_and_reported(db_session, sheet):
    nameless, named = uuid.uuid4(), uuid.uuid4()
    sheet(
        COLLECTION_HEADERS,
        [
            [str(nameless), "", "  ", "", "", ""],
            [str(named), "", "", "", "", "Zvornik"],
        ],
    )

    result = pull.execute_pull_specific(db_session, "Collection", log_action=False)

    assert result["rows_skipped"] == 1, result
    assert any(
        str(nameless) in ref and "no name" in ref for ref in result["unresolved_refs"]
    ), result["unresolved_refs"]
    assert db_session.get(models.Collection, nameless) is None
    assert db_session.get(models.Collection, named).collection_name_alt == "Zvornik"


def test_a_nameless_group_row_does_not_blank_a_stored_group(db_session, sheet):
    stored = models.Collection(collection_name_en="Kept")
    db_session.add(stored)
    db_session.flush()
    sheet(COLLECTION_HEADERS, [[str(stored.system_id), "", "", "", "", ""]])

    result = pull.execute_pull_specific(db_session, "Collection", log_action=False)

    assert len(result["unresolved_refs"]) == 1, result
    db_session.expire_all()
    assert db_session.get(models.Collection, stored.system_id).collection_name_en == "Kept"


def test_a_named_group_row_renames_a_stored_group(db_session, sheet):
    """The mirror: the same row with one name renames the stored group."""
    stored = models.Collection(collection_name_en="Kept")
    db_session.add(stored)
    db_session.flush()
    sheet(COLLECTION_HEADERS, [[str(stored.system_id), "", "", "", "", "Renamed"]])

    result = pull.execute_pull_specific(db_session, "Collection", log_action=False)

    assert result["unresolved_refs"] == [], result
    db_session.expire_all()
    assert db_session.get(models.Collection, stored.system_id).collection_name_alt == "Renamed"
