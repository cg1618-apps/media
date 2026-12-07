"""
My values and NG reset on an entity page ask whether the owner is visible, as
on entry and group pages: a person, studio, character or identity hidden from
the viewer answers 404, before any 422 about the values themselves.

Each entity here is linked only to an nsfw entry, so the connection rule
hides it from a mode without nsfw. `nsfw_label` is load-bearing: without it
nothing is hidden and the 404s would be vacuous. The mirror - the same call
from a mode showing nsfw - gets past the visibility check (422 on a remark
row, which holds no personal values; 200 on the reset).
"""

import uuid

import pytest
from fastapi.testclient import TestClient

from app import models
from app.main import app
from app.services.rbac.permissions import ENTITY_VIEW_PERMISSIONS
from app.services.rbac.seed import default_user_permissions
from tests.api.conftest import make_viewer


@pytest.fixture(autouse=True)
def _features(features_follow_personal_notes, client):
    # `client` installs the test database override every TestClient here uses.
    return features_follow_personal_notes


@pytest.fixture
def nsfw_entry(db_session, sample_franchise, nsfw_label):
    entry = models.Anime(
        system_id=uuid.uuid4(),
        franchise_id=sample_franchise.system_id,
        anime_name_en="Only nsfw",
        airing_type="TV",
    )
    db_session.add(entry)
    db_session.flush()
    db_session.add(
        models.MediaContentLabel(
            system_id=uuid.uuid4(), media_id=entry.system_id, label_id=nsfw_label.system_id
        )
    )
    db_session.flush()
    return entry


def _hidden_owner(db_session, entry, owner_type):
    """(note owner column, owner id) of an entity linked only to `entry`."""
    if owner_type in ("character", "identity"):
        character = models.Character(system_id=uuid.uuid4(), name_en="Hidden")
        db_session.add(character)
        db_session.flush()
        identity = models.CharacterIdentity(
            system_id=uuid.uuid4(), character_id=character.system_id, name_en="Hidden alt"
        )
        db_session.add(identity)
        db_session.flush()
        db_session.add(
            models.CharacterCasting(
                character_id=character.system_id,
                identity_id=identity.system_id,
                media_type="anime",
                entry_id=entry.system_id,
            )
        )
        if owner_type == "character":
            return "character_id", character.system_id
        return "identity_id", identity.system_id
    if owner_type == "studio":
        studio = models.Studio(system_id=uuid.uuid4(), name_en="Hidden Studio")
        db_session.add(studio)
        db_session.flush()
        db_session.add(
            models.MediaCredit(media_id=entry.system_id, role="studio", studio_id=studio.system_id)
        )
        return "studio_id", studio.system_id
    person = models.Person(system_id=uuid.uuid4(), name_en="Hidden Person")
    db_session.add(person)
    db_session.flush()
    db_session.add(
        models.MediaCredit(media_id=entry.system_id, role="director", person_id=person.system_id)
    )
    return "person_id", person.system_id


def _viewer(db_session, username, label_keys):
    return make_viewer(
        db_session,
        TestClient(app),
        username,
        default_user_permissions() | ENTITY_VIEW_PERMISSIONS,
        label_keys=label_keys,
    )


OWNER_TYPES = ["character", "identity", "studio", "person"]


@pytest.mark.parametrize("owner_type", OWNER_TYPES)
def test_my_values_on_a_hidden_entitys_note_are_404(
    db_session, owner_user, nsfw_entry, owner_type
):
    column, owner_id = _hidden_owner(db_session, nsfw_entry, owner_type)
    note = models.Note(
        system_id=uuid.uuid4(),
        author_id=owner_user.id,
        section="remark",
        content="A remark",
        **{column: owner_id},
    )
    db_session.add(note)
    db_session.commit()
    body = {"values": {"collected": "collected"}}

    blind = _viewer(db_session, f"blind-{owner_type}", ())
    assert blind.put(f"/api/notes/{note.system_id}/mark", json=body).status_code == 404

    seeing = _viewer(db_session, f"seeing-{owner_type}", ("nsfw",))
    assert seeing.put(f"/api/notes/{note.system_id}/mark", json=body).status_code == 422


@pytest.mark.parametrize("owner_type", OWNER_TYPES)
def test_ng_reset_on_a_hidden_entity_is_404(db_session, nsfw_entry, owner_type):
    _column, owner_id = _hidden_owner(db_session, nsfw_entry, owner_type)
    db_session.commit()
    body = {"owner_type": owner_type, "owner_id": str(owner_id)}

    blind = _viewer(db_session, f"blindng-{owner_type}", ())
    assert blind.post("/api/notes/ng-reset", json=body).status_code == 404

    seeing = _viewer(db_session, f"seeingng-{owner_type}", ("nsfw",))
    response = seeing.post("/api/notes/ng-reset", json=body)
    assert response.status_code == 200
    assert response.json() == {"cleared": 0}


def test_ng_reset_naming_the_wrong_entity_type_is_404(db_session, nsfw_entry):
    _column, owner_id = _hidden_owner(db_session, nsfw_entry, "studio")
    db_session.commit()
    seeing = _viewer(db_session, "seeing-wrongtype", ("nsfw",))

    body = {"owner_type": "person", "owner_id": str(owner_id)}
    assert seeing.post("/api/notes/ng-reset", json=body).status_code == 404
