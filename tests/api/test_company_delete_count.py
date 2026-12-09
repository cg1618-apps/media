"""
Deleting a studio or publisher carries the credit count the confirmation
showed, as deleting a person does: `?credits=N` is required, and a count that
moved while the dialog was open is refused with 409 and deletes nothing.

The company holds one credit, so a stale count of 0 has something to refuse;
the mirror sends 1 and deletes. See docs/api.md (Studios, Publishers).
Requires PostgreSQL (the run's own database). See tests/api/conftest.py.
"""

import pytest

from app import models

KINDS = ["studio", "publisher"]
MODELS = {"studio": models.Studio, "publisher": models.Publisher}


@pytest.fixture(params=KINDS)
def credited(request, owner_client, db_session):
    kind = request.param
    created = owner_client.post(f"/api/{kind}/", json={"name_en": "Counted"}).json()
    entry = models.Anime(anime_name_cn="計數")
    db_session.add(entry)
    db_session.flush()
    db_session.add(
        models.MediaCredit(
            media_id=entry.system_id, role=kind, **{f"{kind}_id": created["system_id"]}
        )
    )
    db_session.commit()
    return kind, created["system_id"]


def _exists(db_session, kind, system_id):
    db_session.expire_all()
    return db_session.get(MODELS[kind], system_id) is not None


def test_a_stale_credit_count_is_refused(owner_client, db_session, credited):
    kind, system_id = credited
    response = owner_client.delete(f"/api/{kind}/{system_id}", params={"credits": 0})
    assert response.status_code == 409
    assert "1 credit" in response.json()["detail"]
    assert _exists(db_session, kind, system_id)


def test_the_confirmed_count_deletes(owner_client, db_session, credited):
    kind, system_id = credited
    response = owner_client.delete(f"/api/{kind}/{system_id}", params={"credits": 1})
    assert response.status_code == 200, response.text
    assert not _exists(db_session, kind, system_id)
    assert db_session.query(models.MediaCredit).count() == 0


def test_the_count_is_required(owner_client, db_session, credited):
    kind, system_id = credited
    assert owner_client.delete(f"/api/{kind}/{system_id}").status_code == 422
    assert _exists(db_session, kind, system_id)
