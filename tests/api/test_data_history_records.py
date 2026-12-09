"""
Data History's Recently Deleted Records holds groups, media entries and
entities - and nothing else.

Each entity delete path (the delete endpoints, a merge's loser, Remove
Uncast) writes one deleted_record row; the records that are not one of those
three kinds (an option here, the game choice graph in test_game_choice.py)
write none. Groups and media entries are pinned by their own tests
(test_franchise.py, test_media_crud.py, test_clean_apply.py).

Requires PostgreSQL (the run's own database).
"""

import uuid

import pytest

from app import models


@pytest.fixture(autouse=True)
def _no_file_deletes(monkeypatch):
    """Deletes may release image files; none is touched here."""
    from app.services.integrations import image_library, image_manager

    monkeypatch.setattr(image_manager, "delete_cover_image", lambda *a: None)
    monkeypatch.setattr(image_library, "delete_file", lambda *a: None)


def _records(db, kind):
    db.expire_all()
    return db.query(models.DeletedRecord).filter_by(type=kind).all()


def test_person_delete_is_recorded(owner_client, db_session):
    person = models.Person(system_id=uuid.uuid4(), name_en="Gone", name_cn="走了")
    db_session.add(person)
    db_session.commit()

    r = owner_client.delete(f"/api/person/{person.system_id}?credits=0")

    assert r.status_code == 200
    [record] = _records(db_session, "Person")
    assert (record.name_cn, record.name_en) == ("走了", "Gone")


def test_an_en_only_entity_is_recorded_under_its_en_name(owner_client, db_session):
    studio = models.Studio(system_id=uuid.uuid4(), name_en="Only EN")
    db_session.add(studio)
    db_session.commit()

    owner_client.delete(f"/api/studio/{studio.system_id}", params={"credits": 0})

    [record] = _records(db_session, "Studio")
    assert (record.name_cn, record.name_en) == ("Only EN", None)


def test_publisher_delete_is_recorded(owner_client, db_session):
    publisher = models.Publisher(system_id=uuid.uuid4(), name_en="Kodansha")
    db_session.add(publisher)
    db_session.commit()

    owner_client.delete(f"/api/publisher/{publisher.system_id}", params={"credits": 0})

    assert [r.name_cn for r in _records(db_session, "Publisher")] == ["Kodansha"]


def test_character_delete_is_recorded(owner_client, db_session, second_character):
    db_session.commit()

    owner_client.delete(f"/api/character/{second_character.system_id}?castings=0")

    assert [r.name_cn for r in _records(db_session, "Character")] == ["Yuki"]


def test_identity_delete_is_recorded_with_its_character(
    owner_client, db_session, second_character
):
    identity = models.CharacterIdentity(
        character_id=second_character.system_id, name_en="Disguise"
    )
    db_session.add(identity)
    db_session.commit()

    r = owner_client.delete(f"/api/character-identity/{identity.system_id}?castings=0")

    assert r.status_code == 200
    [record] = _records(db_session, "Character Identity")
    assert (record.name_cn, record.category) == ("Disguise", "Yuki")


def test_a_merge_loser_is_recorded(owner_client, db_session):
    keep = models.Person(system_id=uuid.uuid4(), name_en="Keeper")
    drop = models.Person(system_id=uuid.uuid4(), name_en="Duplicate")
    db_session.add_all([keep, drop])
    db_session.commit()

    r = owner_client.post(
        f"/api/person/{keep.system_id}/merge", json={"source_id": str(drop.system_id)}
    )

    assert r.status_code == 200
    assert [r.name_cn for r in _records(db_session, "Person")] == ["Duplicate"]


def test_remove_uncast_records_each_character(owner_client, db_session, second_character):
    db_session.commit()

    owner_client.post(
        "/api/data-control/calculate/remove-uncast-characters",
        json={"system_ids": [str(second_character.system_id)]},
    )

    assert [r.name_cn for r in _records(db_session, "Character")] == ["Yuki"]


def test_an_option_delete_is_not_recorded(owner_client, db_session):
    """
    A record outside the three kinds writes nothing. The person delete above
    is the mirror case: same table, written.
    """
    option = models.SystemOption(category="genre_main", value="Gone Genre")
    db_session.add(option)
    db_session.commit()

    r = owner_client.delete(f"/api/options/{option.system_id}")

    assert r.status_code == 200
    db_session.expire_all()
    assert db_session.query(models.DeletedRecord).count() == 0
