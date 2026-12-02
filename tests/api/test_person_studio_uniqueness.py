"""
Person and studio names are not unique in the database - Find Duplicates and
Merge handle two records sharing them - while uq_person_role must fire, and
the find-or-create API paths must not mint a second row for a known name.

Requires PostgreSQL 15+ (the run's own database). See tests/api/conftest.py.
"""

import pytest
from sqlalchemy.exc import IntegrityError

from app import models

# ---------------------------------------------------------------------------
# The constraints themselves
# ---------------------------------------------------------------------------


def test_two_people_may_hold_the_same_names(db_session):
    """Two people of one name are two people; Find Duplicates lists them."""
    db_session.add(models.Person(name_jp="同名"))
    db_session.flush()
    db_session.add(models.Person(name_jp="同名"))
    db_session.flush()
    assert db_session.query(models.Person).filter_by(name_jp="同名").count() == 2


def test_two_studios_may_hold_the_same_names(db_session):
    db_session.add(models.Studio(name_en="Dup Studio"))
    db_session.flush()
    db_session.add(models.Studio(name_en="Dup Studio"))
    db_session.flush()
    assert db_session.query(models.Studio).filter_by(name_en="Dup Studio").count() == 2


def test_one_person_cannot_hold_the_same_role_and_scope_twice(db_session):
    """
    Was "the same UNSCOPED role twice", which needed NULLS NOT DISTINCT to
    fire at all. scope is NOT NULL now, so there is no unscoped row to
    duplicate and the plain constraint is sufficient - see the design spec's
    Decision B.
    """
    person = models.Person(name_jp="澤野弘之")
    db_session.add(person)
    db_session.flush()
    db_session.add(
        models.PersonRole(person_id=person.system_id, role="composer", scope="anime")
    )
    db_session.flush()
    db_session.add(
        models.PersonRole(person_id=person.system_id, role="composer", scope="anime")
    )
    with pytest.raises(IntegrityError):
        db_session.flush()


# ---------------------------------------------------------------------------
# The API stops minting duplicates in the first place
# ---------------------------------------------------------------------------


def test_posting_an_existing_person_adds_the_role_instead_of_a_second_row(
    owner_client, db_session
):
    """
    ensureSourceValues.js POSTs here whenever a typed name is missing from a
    ROLE-FILTERED list, so typing a known producer into the Director field
    arrives as a create for someone who already exists.
    """
    first = owner_client.post(
        "/api/person/",
        json={"name": "新海誠", "roles": [{"role": "producer", "scope": "anime"}]},
    ).json()
    second = owner_client.post(
        "/api/person/",
        json={"name": "新海誠", "roles": [{"role": "director", "scope": "anime"}]},
    )
    assert second.status_code == 200
    assert second.json()["system_id"] == first["system_id"]
    assert db_session.query(models.Person).filter_by(name_cn="新海誠").count() == 1
    held = {
        (r.role, r.scope)
        for r in db_session.query(models.PersonRole)
        .filter_by(person_id=first["system_id"])
        .all()
    }
    assert held == {("producer", "anime"), ("director", "anime")}


def test_posting_an_existing_studio_returns_it(owner_client, db_session):
    first = owner_client.post("/api/studio/", json={"name_en": "MAPPA"}).json()
    second = owner_client.post("/api/studio/", json={"name_en": " mappa "})
    assert second.status_code == 200
    assert second.json()["system_id"] == first["system_id"]
    assert db_session.query(models.Studio).count() == 1


def test_posting_only_an_alt_list_finds_the_studio_holding_it(owner_client, db_session):
    """name_alt is a comma-separated list, so the lookup is by its first name,
    not by the whole value - which is no longer one of any studio's names."""
    first = owner_client.post(
        "/api/studio/", json={"name_en": "Studio 1", "name_alt": "S1, Studio One"}
    ).json()
    second = owner_client.post("/api/studio/", json={"name_alt": "S1, Studio One"})
    assert second.status_code == 200
    assert second.json()["system_id"] == first["system_id"]
    assert db_session.query(models.Studio).count() == 1


def test_posting_an_alt_list_no_studio_holds_creates_one(owner_client, db_session):
    first = owner_client.post(
        "/api/studio/", json={"name_en": "Studio 1", "name_alt": "S1, Studio One"}
    ).json()
    second = owner_client.post("/api/studio/", json={"name_alt": "S2, Studio Two"})
    assert second.json()["system_id"] != first["system_id"]
    assert db_session.query(models.Studio).count() == 2


def test_posting_only_an_alt_list_finds_the_person_holding_it(owner_client, db_session):
    first = owner_client.post(
        "/api/person/", json={"name_en": "Taro Tanaka", "name_alt": "Tanaka T., タナカ"}
    ).json()
    second = owner_client.post("/api/person/", json={"name_alt": "Tanaka T., タナカ"})
    assert second.status_code == 200
    assert second.json()["system_id"] == first["system_id"]
    assert db_session.query(models.Person).count() == 1
