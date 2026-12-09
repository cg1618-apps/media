"""
Memes are universal - shared, unfiltered, no per-user copies. author_id is
provenance only, matching quote and note.
"""

import uuid

import pytest

from app import models


@pytest.fixture
def db(db_session):
    return db_session


def test_meme_author_id_is_nullable_and_set_null_on_delete(db):
    col = models.Meme.__table__.c["author_id"]
    assert col.nullable is True
    assert next(iter(col.foreign_keys)).ondelete == "SET NULL"


def test_meme_has_no_scope_column(db):
    assert "scope" not in models.Meme.__table__.c


def test_a_meme_created_through_the_api_records_its_author(
    db, owner_client, sample_anime, owner_user
):
    r = owner_client.post(
        "/api/meme/",
        json={
            "owner_type": "anime",
            "owner_id": str(sample_anime.system_id),
            "text": "梗",
        },
    )
    # These two routes return 200, not 201 - matching them as they are.
    assert r.status_code == 200
    meme = db.query(models.Meme).filter_by(system_id=r.json()["system_id"]).one()
    assert meme.author_id == owner_user.id


def test_a_meme_created_through_the_api_ignores_a_claimed_author(
    db, owner_client, sample_anime, owner_user
):
    """The author is who is asking, never who the payload says."""
    r = owner_client.post(
        "/api/meme/",
        json={
            "owner_type": "anime",
            "owner_id": str(sample_anime.system_id),
            "text": "冒名",
            "author_id": str(uuid.uuid4()),
        },
    )
    # These two routes return 200, not 201 - matching them as they are.
    assert r.status_code == 200
    meme = db.query(models.Meme).filter_by(system_id=r.json()["system_id"]).one()
    assert meme.author_id == owner_user.id


