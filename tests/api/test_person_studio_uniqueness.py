"""
Person and studio names are not unique in the database - Find Duplicates and
Merge handle two records sharing them - while uq_person_role must fire, and
an Add naming a known person or studio is refused rather than minting a
second row.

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


def test_posting_an_existing_person_is_refused(owner_client, db_session):
    """A person Add naming someone already held is a 422 naming them (P1);
    the roles of the person held are left as they are. A name typed into a
    media entry's credit field is the find-or-create path, not this."""
    first = owner_client.post(
        "/api/person/",
        json={"name": "新海誠", "roles": [{"role": "producer", "scope": "anime"}]},
    ).json()
    second = owner_client.post(
        "/api/person/",
        json={"name": "新海誠", "roles": [{"role": "director", "scope": "anime"}]},
    )
    assert second.status_code == 422
    assert f"(#{first['public_id']})" in second.json()["detail"]
    assert db_session.query(models.Person).filter_by(name_cn="新海誠").count() == 1
    held = {
        (r.role, r.scope)
        for r in db_session.query(models.PersonRole)
        .filter_by(person_id=first["system_id"])
        .all()
    }
    assert held == {("producer", "anime")}


def test_posting_an_existing_studio_is_refused(owner_client, db_session):
    owner_client.post("/api/studio/", json={"name_en": "MAPPA"})
    second = owner_client.post("/api/studio/", json={"name_en": " mappa "})
    assert second.status_code == 422
    assert db_session.query(models.Studio).count() == 1


def test_posting_only_an_alt_list_a_studio_holds_is_refused(owner_client, db_session):
    """name_alt is a comma-separated list, so the lookup is by its first name,
    not by the whole value - which is no longer one of any studio's names."""
    owner_client.post(
        "/api/studio/", json={"name_en": "Studio 1", "name_alt": "S1, Studio One"}
    )
    second = owner_client.post("/api/studio/", json={"name_alt": "S1, Studio One"})
    assert second.status_code == 422
    assert db_session.query(models.Studio).count() == 1


def test_posting_an_alt_list_no_studio_holds_creates_one(owner_client, db_session):
    first = owner_client.post(
        "/api/studio/", json={"name_en": "Studio 1", "name_alt": "S1, Studio One"}
    ).json()
    second = owner_client.post("/api/studio/", json={"name_alt": "S2, Studio Two"})
    assert second.json()["system_id"] != first["system_id"]
    assert db_session.query(models.Studio).count() == 2


def test_posting_only_an_alt_list_a_person_holds_is_refused(owner_client, db_session):
    owner_client.post(
        "/api/person/", json={"name_en": "Taro Tanaka", "name_alt": "Tanaka T., タナカ"}
    )
    second = owner_client.post("/api/person/", json={"name_alt": "Tanaka T., タナカ"})
    assert second.status_code == 422
    assert db_session.query(models.Person).count() == 1
