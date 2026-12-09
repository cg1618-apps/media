"""
An H-Comic highlight's Label: tags from the `H-Comic Highlight Label`
category, several per row, stored as a list under `fields["label"]`. A label
typed that the category does not hold is created inside the save; the picker
reads the category ordered by appearances, every account's rows counted. An
H-Game highlight's Label stays free text in `kind`.

Requires PostgreSQL (the run's own database). See tests/api/conftest.py.
"""

import uuid

import pytest

from app import models
from app.services.rbac.permissions import PERM_SELF_PERSONAL_NOTES
from tests.api.conftest import make_viewer, role_id_for

CATEGORY = "H-Comic Highlight Label"
VALUES = "/api/notes/tag-values"
PARAMS = {"section": "h_comic_highlights", "field": "label"}


def _labels(db):
    return sorted(
        o.value for o in db.query(models.SystemOption).filter_by(category=CATEGORY)
    )


def _row(entry, labels, **overrides):
    payload = {
        "owner_type": "h-comic",
        "owner_id": entry["system_id"],
        "section": "h_comic_highlights",
        "fields": {"female_characters": ["Ana"], "label": labels},
    }
    payload.update(overrides)
    return payload


@pytest.fixture
def kr(owner_client, franchise_for):
    return owner_client.post(
        "/api/h-comic/",
        json={
            "h_comic_name_cn": "Zvornik KR",
            "region": "KR",
            "franchise_id": str(franchise_for("h-comic").system_id),
        },
    ).json()


@pytest.fixture
def known_label(db_session):
    option = models.SystemOption(system_id=uuid.uuid4(), category=CATEGORY, value="Office")
    db_session.add(option)
    db_session.commit()
    return option


def test_several_labels_round_trip(user_client, kr, known_label):
    response = user_client.post("/api/notes", json=_row(kr, ["Office", "Night"]))
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["fields"]["label"] == ["Office", "Night"]
    assert body["kind"] is None


def test_a_typed_new_label_is_created_inside_the_save(user_client, db_session, kr, known_label):
    response = user_client.post("/api/notes", json=_row(kr, ["office", "Rooftop"]))
    assert response.status_code == 201, response.text
    # A label the category holds is matched whatever its case and stored as
    # the category spells it.
    assert response.json()["fields"]["label"] == ["Office", "Rooftop"]
    assert _labels(db_session) == ["Office", "Rooftop"]


def test_a_patch_creates_the_new_label_too(user_client, db_session, kr, known_label):
    created = user_client.post("/api/notes", json=_row(kr, ["Office"])).json()
    response = user_client.patch(
        f"/api/notes/{created['system_id']}",
        json={"fields": {"female_characters": ["Ana"], "label": ["Office", "Pool"]}},
    )
    assert response.status_code == 200, response.text
    assert _labels(db_session) == ["Office", "Pool"]


def test_a_failed_save_creates_no_label(user_client, db_session, kr, known_label):
    response = user_client.post("/api/notes", json=_row(kr, ["Rooftop"], status="very"))
    assert response.status_code == 422
    assert _labels(db_session) == ["Office"]


def test_the_label_is_no_longer_free_text_in_kind(user_client, kr):
    response = user_client.post("/api/notes", json=_row(kr, ["Office"], kind="free text"))
    assert response.status_code == 422


def test_the_section_serves_label_as_a_tag_field(owner_client):
    sections = owner_client.get("/api/notes/sections", params={"owner_type": "h-comic"}).json()
    fields = {f["key"]: f for f in next(s for s in sections if s["key"] == "h_comic_highlights")["fields"]}
    assert fields["label"]["type"] == "names"
    assert fields["label"]["column"] is None
    assert fields["label"]["tag_category"] == CATEGORY


def test_h_game_highlight_label_stays_free_text(owner_client):
    sections = owner_client.get("/api/notes/sections", params={"owner_type": "h-game"}).json()
    fields = {f["key"]: f for f in next(s for s in sections if s["key"] == "h_game_highlights")["fields"]}
    assert fields["label"]["column"] == "kind"
    assert fields["label"]["tag_category"] is None


# ---------------------------------------------------------------------------
# The picker: ordered by appearances, every account counted
# ---------------------------------------------------------------------------


def _other_accounts_rows(db, entry, *label_lists):
    other = models.User(
        id=uuid.uuid4(),
        username="zvornik-other",
        hashed_password="x",
        role_id=role_id_for(db, "user"),
    )
    db.add(other)
    db.flush()
    for labels in label_lists:
        db.add(
            models.Note(
                system_id=uuid.uuid4(),
                media_id=uuid.UUID(entry["system_id"]),
                author_id=other.id,
                section="h_comic_highlights",
                fields={"female_characters": ["Bea"], "label": labels},
            )
        )
    db.commit()


def test_the_picker_is_ordered_by_appearances(user_client, db_session, kr, known_label):
    for value in ("Pool", "Attic"):
        db_session.add(models.SystemOption(system_id=uuid.uuid4(), category=CATEGORY, value=value))
    db_session.commit()
    user_client.post("/api/notes", json=_row(kr, ["Pool"]))
    # Office appears only on another account's rows: counted with them it
    # leads, counted from the viewer's own rows alone it would trail Pool.
    _other_accounts_rows(db_session, kr, ["Office"], ["Office", "Pool"], ["Office"])
    response = user_client.get(VALUES, params=PARAMS)
    assert response.status_code == 200, response.text
    assert response.json() == [
        {"value": "Office", "count": 3},
        {"value": "Pool", "count": 2},
        {"value": "Attic", "count": 0},
    ]


def test_a_session_that_cannot_see_h_comic_is_refused_the_picker(
    db_session, client, known_label
):
    assert db_session.query(models.ContentLabel).filter_by(key="h-comic").count() == 1
    make_viewer(db_session, client, "zvornik-narrow", {PERM_SELF_PERSONAL_NOTES}, label_keys=())
    assert client.get(VALUES, params=PARAMS).status_code == 404
    assert CATEGORY not in client.get("/api/constants").json()["option_categories"]


def test_the_owner_reads_the_picker_and_the_category(owner_client, known_label):
    """The mirror."""
    assert owner_client.get(VALUES, params=PARAMS).json() == [{"value": "Office", "count": 0}]
    body = owner_client.get("/api/constants").json()
    assert CATEGORY in body["option_categories"]
    assert CATEGORY in body["tag_categories"]
    assert CATEGORY not in body["common_option_categories"]


def test_a_field_that_is_not_a_tag_field_has_no_picker(owner_client):
    response = owner_client.get(VALUES, params={"section": "h_game_highlights", "field": "label"})
    assert response.status_code == 404
