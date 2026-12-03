"""
API integration tests for revision c1a2stcascade3: before fk_casting_media
goes on, every cast row naming a missing media entry is deleted with its
voices; every attachment a missing media entry or book unit left behind is
deleted, and a downloaded image only those held goes with them - and nothing
else does.

Runs the shipped revision's own statements against the test session. A
revision's own test, deleted once the revision has deployed (docs/testing.md,
"Migration tests").

The suite builds its schema with create_all, so the key is already on the
table; each test drops it inside its own transaction to put the database back
in the state the revision meets, and the rollback at teardown restores it.

Requires PostgreSQL. See tests/api/conftest.py.
"""

import importlib.util
import uuid
from pathlib import Path

import pytest
from sqlalchemy import text

from app import models

ROOT = Path(__file__).resolve().parents[2]
REVISION = (
    ROOT / "alembic" / "versions" / "c1a2stcascade3_cast_rows_follow_their_entry.py"
)


@pytest.fixture(scope="module")
def revision():
    spec = importlib.util.spec_from_file_location("_cast_rows_cascade", REVISION)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def without_key(db_session):
    """The table as the revision finds it: no key onto media."""
    db_session.execute(
        text("ALTER TABLE character_casting DROP CONSTRAINT fk_casting_media")
    )
    return db_session


def _cast(db, character, entry_id, person=None, media_type="anime"):
    casting = models.CharacterCasting(
        character_id=character.system_id, media_type=media_type, entry_id=entry_id
    )
    if person is not None:
        casting.voices = [
            models.CharacterCastingVoice(
                media_type=media_type, entry_id=entry_id, person_id=person.system_id
            )
        ]
    db.add(casting)
    db.flush()
    return casting.system_id


def _image(db, storage_key, uploaded_by=None):
    image = models.Image(
        storage_key=storage_key,
        checksum=uuid.uuid4().hex + uuid.uuid4().hex,
        uploaded_by=uploaded_by,
    )
    db.add(image)
    db.flush()
    return image.system_id


def _attach(db, image_id, owner_type, owner_id, position=0):
    db.add(
        models.ImageAttachment(
            image_id=image_id,
            owner_type=owner_type,
            owner_id=owner_id,
            role="cover",
            position=position,
        )
    )
    db.flush()


def test_only_cast_rows_naming_a_missing_media_entry_are_deleted(
    revision, without_key, character, person, sample_anime
):
    db = without_key
    gone = uuid.uuid4()
    # The survivor makes the test bite: a statement deleting every row would
    # otherwise pass as well.
    kept = _cast(db, character, sample_anime.system_id)
    dangling = _cast(db, character, gone, person=person)
    # An existing id filed under the wrong type names no media entry either.
    misfiled = _cast(db, character, sample_anime.system_id, media_type="hentai")

    counts = revision.delete_dangling_rows(db)

    db.expire_all()
    assert counts["cast_rows"] == 2
    assert db.get(models.CharacterCasting, kept) is not None
    assert db.get(models.CharacterCasting, dangling) is None
    assert db.get(models.CharacterCasting, misfiled) is None
    assert db.query(models.CharacterCastingVoice).filter_by(entry_id=gone).count() == 0


def test_attachments_of_a_missing_media_entry_go_and_only_unused_downloads_with_them(
    revision, without_key, sample_anime, owner_user
):
    db = without_key
    gone = uuid.uuid4()
    lone_download = _image(db, f"covers/anime/{gone}.jpg")
    shared_download = _image(db, f"covers/anime/{uuid.uuid4()}.jpg")
    upload = _image(db, "library/kept-upload.jpg", uploaded_by=owner_user.id)
    _attach(db, lone_download, "anime", gone)
    _attach(db, shared_download, "anime", gone, position=1)
    _attach(db, shared_download, "anime", sample_anime.system_id)
    _attach(db, upload, "anime", gone, position=2)
    # The live entry's own attachment is the mirror case: it stays.
    live = _image(db, "covers/anime/live.jpg")
    _attach(db, live, "anime", sample_anime.system_id, position=1)

    counts = revision.delete_dangling_rows(db)

    db.expire_all()
    assert counts["attachments"] == 3
    assert db.query(models.ImageAttachment).filter_by(owner_id=gone).count() == 0
    assert db.get(models.Image, lone_download) is None
    assert db.get(models.Image, shared_download) is not None
    assert db.get(models.Image, upload) is not None
    assert db.get(models.Image, live) is not None
    assert (
        db.query(models.ImageAttachment)
        .filter_by(owner_id=sample_anime.system_id)
        .count()
        == 2
    )


def test_a_download_a_column_still_names_is_kept(revision, without_key, sample_anime):
    db = without_key
    gone = uuid.uuid4()
    key = f"anime/{gone}.jpg"
    named = _image(db, f"covers/{key}")
    _attach(db, named, "anime", gone)
    sample_anime.cover_image_file = key
    db.flush()

    revision.delete_dangling_rows(db)

    db.expire_all()
    assert db.get(models.Image, named) is not None


def test_data_history_keeps_only_the_kinds_still_recorded(revision, db_session):
    """
    Rows of kinds Data History no longer records go; groups, media entries
    and entities stay - the kept rows are what make the delete bite.
    """
    dropped = [
        "Order", "Watch Order", "Note", "Meme", "Quote", "Plan Next",
        "System Options", "Resource", "Media Relation", "Game Choice Node",
        "Game Choice Edge",
    ]
    kept = [
        "Collection", "Franchise", "Series", "Anime", "H-Game", "Person",
        "Character", "Character Identity", "Studio", "Publisher",
    ]
    for kind in dropped + kept:
        db_session.add(models.DeletedRecord(type=kind, name_cn=f"gone {kind}"))
    db_session.flush()

    removed = revision.delete_unrecorded_history(db_session.connection())

    assert removed == len(dropped)
    remaining = sorted(t for (t,) in db_session.query(models.DeletedRecord.type))
    assert remaining == sorted(kept)
