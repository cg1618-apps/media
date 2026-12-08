"""
Every note is written with an author, whatever its scope.

What differs between a catalogue note and a personal one is who it is
FILTERED for, not whether somebody wrote it. Deleting the author keeps a
catalogue note, unattributed (ON DELETE SET NULL); the account's personal
notes go with it (test_users_router.py, delete).
"""

import uuid

import pytest
from sqlalchemy import text

from app import models


@pytest.fixture
def db(db_session):
    return db_session


def test_note_author_id_is_nullable_and_set_null_on_delete(db):
    col = models.Note.__table__.c["author_id"]
    assert col.nullable is True
    assert next(iter(col.foreign_keys)).ondelete == "SET NULL"


def test_a_note_created_through_the_api_records_its_author(
    db, super_client, sample_anime, super_user
):
    r = super_client.post(
        "/api/notes",
        json={
            "owner_type": "anime",
            "owner_id": str(sample_anime.system_id),
            "section": "advantages",
            "content": "好看",
        },
    )
    assert r.status_code == 201
    note = db.query(models.Note).filter_by(system_id=r.json()["system_id"]).one()
    assert note.author_id == super_user.id


def test_deleting_a_user_leaves_their_note_unattributed(db, sample_anime):
    user = models.User(
        id=uuid.uuid4(),
        username="cascade-victim",
        hashed_password="x",
        role_id=db.query(models.Role.system_id).first()[0],
    )
    db.add(user)
    db.commit()

    note = models.Note(
        system_id=uuid.uuid4(),
        media_id=sample_anime.system_id,
        section="advantages",
        content="留下來",
        author_id=user.id,
    )
    db.add(note)
    db.commit()
    note_id = note.system_id

    db.execute(text("DELETE FROM users WHERE id = :i"), {"i": user.id})
    db.commit()

    db.expire_all()
    kept = db.query(models.Note).filter_by(system_id=note_id).one()
    assert kept.author_id is None


@pytest.mark.parametrize(
    "row, personal",
    [
        ({"section": "remark", "personal": False}, False),
        ({"section": "advantages", "personal": False}, False),
        ({"section": "advantages", "personal": True}, True),
        ({"section": "personal_notes", "personal": False}, True),
    ],
)
def test_a_pulled_note_with_no_author_is_unattributed_unless_personal(row, personal):
    """A blank `username` keeps a catalogue row unattributed; a personal row
    falls back to the installation owner, since it belongs to somebody."""
    from app.services.pipelines.pull import _is_personal_note_row

    assert _is_personal_note_row("Note", row) is personal
    assert _is_personal_note_row("Quote", row) is False
