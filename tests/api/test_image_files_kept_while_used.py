"""
A stored image file is deleted only once nothing else names it - another
record's image column, an image attachment, a cast photo - and a cover
download never rewrites a file another record uses.

Covers the shared question (image_usage.file_in_use) and every path that asks
it: media entry delete, studio and publisher delete, the cover's Remove
button, a forced library delete, the orphaned-files sweep and the download
target (image_manager.download_stem).

Each "kept" test makes the file genuinely shared - a second record names it -
and has a mirror test where the same delete runs with nothing sharing it and
the file goes. File deletion is recorded, never performed, so nothing touches
static/.

Requires PostgreSQL (the run's own database).
"""

import uuid

import pytest

from app import models
from app.services import calculation
from app.services.domain import autofill
from app.services.integrations import image_library, image_manager, image_usage


@pytest.fixture
def deleted_files(monkeypatch):
    """Record file deletions instead of touching the real static/ tree."""
    calls = {"covers": [], "library": []}
    monkeypatch.setattr(
        image_manager,
        "delete_cover_image",
        lambda owner_type, stem: calls["covers"].append(f"{owner_type}/{stem}.jpg"),
    )
    monkeypatch.setattr(
        image_library,
        "delete_file",
        lambda storage_key, thumb_key: calls["library"].append(storage_key),
    )
    return calls


def _anime(db, cover=None, name="Shared Cover"):
    anime = models.Anime(system_id=uuid.uuid4(), anime_name_en=name)
    db.add(anime)
    db.flush()
    if cover is not None:
        anime.media_row.cover_image_file = cover
    db.commit()
    return anime


def _image(db, storage_key, uploaded_by=None):
    image = models.Image(
        storage_key=storage_key,
        checksum=uuid.uuid4().hex + uuid.uuid4().hex,
        uploaded_by=uploaded_by,
    )
    db.add(image)
    db.flush()
    return image


def _attach(db, image, owner_type, owner_id):
    db.add(
        models.ImageAttachment(
            image_id=image.system_id, owner_type=owner_type, owner_id=owner_id
        )
    )
    db.flush()


# --- the shared question ------------------------------------------------------


def test_file_users_reads_columns_attachments_and_cast_photos(
    db_session, character, anime
):
    key = f"anime/{anime.system_id}.jpg"
    other = _anime(db_session, cover=key, name="Borrower")
    shared = _image(db_session, f"covers/{key}")
    _attach(db_session, shared, "staff", character.system_id)
    db_session.add(
        models.CharacterCasting(
            character_id=character.system_id,
            media_type="anime",
            entry_id=anime.system_id,
            photo_file=key,
        )
    )
    db_session.flush()

    users = image_usage.file_users(db_session, key)

    assert ("anime", str(other.system_id)) in users
    assert ("staff", str(character.system_id)) in users
    assert any(owner_type == "casting" for owner_type, _ in users)
    # Every spelling names the same file.
    assert image_usage.file_users(db_session, f"covers/{key}") == users


def test_a_file_only_its_owner_names_is_not_in_use(db_session):
    anime = _anime(db_session)
    key = f"anime/{anime.system_id}.jpg"
    anime.media_row.cover_image_file = key
    db_session.flush()

    assert image_usage.file_in_use(db_session, key)
    assert not image_usage.file_in_use(
        db_session, key, ignoring=[("anime", anime.system_id)]
    )


def test_a_bare_flat_name_names_no_file(db_session):
    anime = _anime(db_session, cover="abc.jpg")
    assert anime is not None
    assert not image_usage.file_in_use(db_session, "abc.jpg")


# --- media entry delete ---------------------------------------------------------


def test_media_entry_delete_keeps_a_cover_file_another_record_uses(
    owner_client, db_session, deleted_files
):
    doomed = _anime(db_session, name="Doomed")
    key = f"anime/{doomed.system_id}.jpg"
    doomed.media_row.cover_image_file = key
    _anime(db_session, cover=key, name="Borrower")

    assert owner_client.delete(f"/api/anime/{doomed.system_id}").status_code == 200

    assert key not in deleted_files["covers"]


def test_media_entry_delete_removes_a_cover_file_nothing_else_uses(
    owner_client, db_session, deleted_files
):
    doomed = _anime(db_session, name="Doomed")
    key = f"anime/{doomed.system_id}.jpg"
    doomed.media_row.cover_image_file = key
    db_session.commit()

    assert owner_client.delete(f"/api/anime/{doomed.system_id}").status_code == 200

    assert deleted_files["covers"] == [key]


def test_media_entry_delete_keeps_a_file_a_cast_photo_uses(
    owner_client, db_session, character, deleted_files
):
    doomed = _anime(db_session, name="Doomed")
    key = f"anime/{doomed.system_id}.jpg"
    doomed.media_row.cover_image_file = key
    survivor = _anime(db_session, name="Survivor")
    db_session.add(
        models.CharacterCasting(
            character_id=character.system_id,
            media_type="anime",
            entry_id=survivor.system_id,
            photo_file=key,
        )
    )
    db_session.commit()

    owner_client.delete(f"/api/anime/{doomed.system_id}")

    assert key not in deleted_files["covers"]


def test_media_entry_delete_removes_its_cast_rows_and_voices(
    owner_client, db_session, anime, seiyuu_with_one_casting
):
    anime_id = anime.system_id
    assert (
        db_session.query(models.CharacterCasting).filter_by(entry_id=anime_id).count()
        == 1
    )

    assert owner_client.delete(f"/api/anime/{anime_id}").status_code == 200

    db_session.expire_all()
    assert (
        db_session.query(models.CharacterCasting).filter_by(entry_id=anime_id).count()
        == 0
    )
    assert (
        db_session.query(models.CharacterCastingVoice)
        .filter_by(entry_id=anime_id)
        .count()
        == 0
    )
    # The character and the seiyuu are kept.
    assert db_session.get(models.Person, seiyuu_with_one_casting.system_id)


def test_media_entry_delete_removes_its_attachments_and_an_unused_upload(
    owner_client, db_session, owner_user, deleted_files
):
    doomed = _anime(db_session, name="Doomed")
    upload = _image(db_session, "library/only-mine.jpg", uploaded_by=owner_user.id)
    _attach(db_session, upload, "anime", doomed.system_id)
    doomed.media_row.cover_image_file = upload.storage_key
    db_session.commit()
    upload_id = upload.system_id

    owner_client.delete(f"/api/anime/{doomed.system_id}")

    db_session.expire_all()
    assert (
        db_session.query(models.ImageAttachment)
        .filter_by(owner_id=doomed.system_id)
        .count()
        == 0
    )
    assert db_session.get(models.Image, upload_id) is None
    assert deleted_files["library"] == ["library/only-mine.jpg"]


def test_media_entry_delete_keeps_an_upload_another_record_is_attached_to(
    owner_client, db_session, owner_user, deleted_files
):
    doomed = _anime(db_session, name="Doomed")
    other = _anime(db_session, name="Other")
    upload = _image(db_session, "library/shared.jpg", uploaded_by=owner_user.id)
    _attach(db_session, upload, "anime", doomed.system_id)
    _attach(db_session, upload, "anime", other.system_id)
    db_session.commit()
    upload_id = upload.system_id

    owner_client.delete(f"/api/anime/{doomed.system_id}")

    db_session.expire_all()
    assert db_session.get(models.Image, upload_id) is not None
    assert (
        db_session.query(models.ImageAttachment).filter_by(image_id=upload_id).count()
        == 1
    )
    assert deleted_files["library"] == []


# --- studio and publisher -------------------------------------------------------


def test_studio_delete_removes_its_logo_file(owner_client, db_session, deleted_files):
    studio = models.Studio(system_id=uuid.uuid4(), name_en="Gone Studio")
    db_session.add(studio)
    db_session.flush()
    studio.logo_file = f"studio/{studio.system_id}.jpg"
    db_session.commit()

    assert owner_client.delete(f"/api/studio/{studio.system_id}", params={"credits": 0}).status_code == 200

    assert deleted_files["covers"] == [f"studio/{studio.system_id}.jpg"]


def test_studio_delete_keeps_a_logo_file_another_record_uses(
    owner_client, db_session, deleted_files
):
    studio = models.Studio(system_id=uuid.uuid4(), name_en="Gone Studio")
    db_session.add(studio)
    db_session.flush()
    key = f"studio/{studio.system_id}.jpg"
    studio.logo_file = key
    db_session.add(
        models.Publisher(system_id=uuid.uuid4(), name_en="Same Logo", logo_file=key)
    )
    db_session.commit()

    owner_client.delete(f"/api/studio/{studio.system_id}", params={"credits": 0})

    assert key not in deleted_files["covers"]


def test_publisher_delete_keeps_a_logo_file_another_record_uses(
    owner_client, db_session, deleted_files
):
    publisher = models.Publisher(system_id=uuid.uuid4(), name_en="Gone Publisher")
    db_session.add(publisher)
    db_session.flush()
    key = f"publisher/{publisher.system_id}.jpg"
    publisher.logo_file = key
    _anime(db_session, cover=key, name="Borrower")

    owner_client.delete(f"/api/publisher/{publisher.system_id}", params={"credits": 0})

    assert key not in deleted_files["covers"]


def _person(db):
    person = models.Person(system_id=uuid.uuid4(), name_en="Gone Person")
    db.add(person)
    db.flush()
    person.photo_file = f"staff/{person.system_id}.jpg"
    db.commit()
    return person


def _character(db):
    character = models.Character(system_id=uuid.uuid4(), name_en="Gone Character")
    db.add(character)
    db.flush()
    character.photo_file = f"character/{character.system_id}.jpg"
    identity = models.CharacterIdentity(
        system_id=uuid.uuid4(), character_id=character.system_id, name_en="Alter Ego"
    )
    db.add(identity)
    db.flush()
    identity.photo_file = f"character-identity/{identity.system_id}.jpg"
    db.commit()
    return character, identity


def test_person_delete_removes_its_photo_file_and_attached_download(
    owner_client, db_session, deleted_files
):
    person = _person(db_session)
    download = _image(db_session, f"covers/staff/{person.system_id}.jpg")
    _attach(db_session, download, "staff", person.system_id)
    db_session.commit()

    response = owner_client.delete(f"/api/person/{person.system_id}?credits=0")

    assert response.status_code == 200
    assert f"staff/{person.system_id}.jpg" in deleted_files["covers"]
    assert db_session.query(models.ImageAttachment).count() == 0
    assert db_session.get(models.Image, download.system_id) is None


def test_person_delete_keeps_a_photo_file_another_record_uses(
    owner_client, db_session, deleted_files
):
    person = _person(db_session)
    key = person.photo_file
    _anime(db_session, cover=key, name="Borrower")

    owner_client.delete(f"/api/person/{person.system_id}?credits=0")

    assert key not in deleted_files["covers"]


def test_character_delete_removes_its_and_its_identities_photo_files(
    owner_client, db_session, deleted_files
):
    character, identity = _character(db_session)
    keys = [character.photo_file, identity.photo_file]

    response = owner_client.delete(f"/api/character/{character.system_id}?castings=0")

    assert response.status_code == 200
    assert sorted(deleted_files["covers"]) == sorted(keys)


def test_character_delete_keeps_a_photo_file_a_cast_photo_uses(
    owner_client, db_session, deleted_files
):
    character, identity = _character(db_session)
    other, _ = _character(db_session)
    anime = _anime(db_session, name="Cast Elsewhere")
    db_session.add(
        models.CharacterCasting(
            character_id=other.system_id,
            media_type="anime",
            entry_id=anime.system_id,
            photo_file=character.photo_file,
        )
    )
    db_session.commit()
    character_key, identity_key = character.photo_file, identity.photo_file

    owner_client.delete(f"/api/character/{character.system_id}?castings=0")

    assert character_key not in deleted_files["covers"]
    assert identity_key in deleted_files["covers"]


def test_identity_delete_removes_its_photo_file(owner_client, db_session, deleted_files):
    _, identity = _character(db_session)
    key = identity.photo_file

    response = owner_client.delete(
        f"/api/character-identity/{identity.system_id}?castings=0"
    )

    assert response.status_code == 200
    assert deleted_files["covers"] == [key]


def test_identity_delete_keeps_a_photo_file_another_record_uses(
    owner_client, db_session, deleted_files
):
    character, identity = _character(db_session)
    key = identity.photo_file
    character.photo_file = key
    db_session.commit()

    owner_client.delete(f"/api/character-identity/{identity.system_id}?castings=0")

    assert key not in deleted_files["covers"]


# --- Remove, forced delete, orphan sweep ----------------------------------------


def test_remove_button_keeps_a_cover_file_another_record_uses(
    owner_client, db_session, deleted_files
):
    anime = _anime(db_session, name="Cleared")
    key = f"anime/{anime.system_id}.jpg"
    anime.media_row.cover_image_file = key
    _anime(db_session, cover=key, name="Borrower")

    r = owner_client.delete(f"/api/images/owners/anime/{anime.system_id}/cover")

    assert r.status_code == 204
    assert key not in deleted_files["covers"]


def test_remove_button_removes_a_cover_file_nothing_else_uses(
    owner_client, db_session, deleted_files
):
    anime = _anime(db_session, name="Cleared")
    key = f"anime/{anime.system_id}.jpg"
    anime.media_row.cover_image_file = key
    db_session.commit()

    owner_client.delete(f"/api/images/owners/anime/{anime.system_id}/cover")

    assert deleted_files["covers"] == [key]


def test_forced_image_delete_keeps_a_file_a_column_still_names(
    owner_client, db_session, deleted_files
):
    anime = _anime(db_session, name="Owner")
    key = f"anime/{anime.system_id}.jpg"
    image = _image(db_session, f"covers/{key}")
    _attach(db_session, image, "anime", anime.system_id)
    # Named without an attachment, as a Pull can leave it.
    _anime(db_session, cover=key, name="Borrower")

    r = owner_client.delete(f"/api/images/{image.system_id}?force=true")

    assert r.status_code == 204
    assert deleted_files["library"] == []


def test_forced_image_delete_removes_a_file_nothing_else_names(
    owner_client, db_session, deleted_files
):
    anime = _anime(db_session, name="Owner")
    key = f"anime/{anime.system_id}.jpg"
    image = _image(db_session, f"covers/{key}")
    _attach(db_session, image, "anime", anime.system_id)
    db_session.commit()

    owner_client.delete(f"/api/images/{image.system_id}?force=true")

    assert deleted_files["library"] == [f"covers/{key}"]


def test_orphan_sweep_keeps_a_file_named_only_by_its_covers_spelling(
    db_session, deleted_files, monkeypatch
):
    """
    The file belongs to no live record by its name, so the old check called
    it orphaned; another record names it as `covers/<key>`. The unnamed file
    beside it is the mirror case, and is swept.
    """
    gone_id, stray_id = uuid.uuid4(), uuid.uuid4()
    named, stray = f"anime/{gone_id}.jpg", f"anime/{stray_id}.jpg"
    _anime(db_session, cover=f"covers/{named}", name="Borrower")
    monkeypatch.setattr(calculation, "list_all_cover_images", lambda: [named, stray])

    result = calculation.bulk_delete_orphaned_cover_images(db_session)

    assert deleted_files["covers"] == [stray]
    assert result["deleted_count"] == 1


# --- download target -------------------------------------------------------------


def test_a_download_writes_the_owners_own_file_when_nothing_else_uses_it(
    db_session, monkeypatch
):
    anime = _anime(db_session, name="Fresh")
    seen = []
    monkeypatch.setattr(
        autofill,
        "download_cover_image",
        lambda url, owner_type, stem: seen.append(stem) or f"{owner_type}/{stem}.jpg",
    )

    key = autofill._download_cover(anime, "anime", "http://x/y.jpg")

    assert seen == [str(anime.system_id)]
    assert key == f"anime/{anime.system_id}.jpg"


def test_a_download_never_overwrites_a_file_another_record_uses(
    db_session, monkeypatch
):
    anime = _anime(db_session, name="Refetched")
    own = f"anime/{anime.system_id}.jpg"
    borrower = _anime(db_session, cover=own, name="Borrower")
    monkeypatch.setattr(
        autofill,
        "download_cover_image",
        lambda url, owner_type, stem: f"{owner_type}/{stem}.jpg",
    )

    key = autofill._download_cover(anime, "anime", "http://x/y.jpg")

    assert key != own
    assert key.startswith(f"anime/{anime.system_id}-")
    # The borrower is not repointed: it keeps the file it showed.
    db_session.refresh(borrower.media_row)
    assert borrower.media_row.cover_image_file == own
    # And the suffixed file is still this owner's own download.
    assert image_manager.is_own_download(key, "anime", str(anime.system_id))
