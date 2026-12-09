"""
The h-game notes: game's sections less the ones an h-game has no use for,
plus the highlights section and its group order, and the one list of reviews
and comments it shares with h-comic and hentai.

Requires PostgreSQL (the run's own database). See tests/api/conftest.py.
"""


import pytest

from app import models
from app.services.rbac.seed_modes import MODE_UNRESTRICTED

SECTION = "h_game_highlights"


def _row(entry, **overrides):
    payload = {
        "owner_type": "h-game",
        "owner_id": entry["system_id"],
        "section": SECTION,
        "fields": {"female_characters": ["Ana"], "audio": "H場景"},
        "locator": "Route A / Scene 3",
        "kind": "free text label",
        "status": "實用",
        "content": "what happens",
    }
    payload.update(overrides)
    return payload


@pytest.fixture
def entry(owner_client, franchise_for):
    return owner_client.post(
        "/api/h-game/",
        json={
            "h_game_name_cn": "Zvornik Notes",
            "franchise_id": str(franchise_for("h-game").system_id),
        },
    ).json()


def _sections(c, owner_type):
    response = c.get("/api/notes/sections", params={"owner_type": owner_type})
    assert response.status_code == 200, response.text
    return {s["key"]: s for s in response.json()}


# Game's sections an h-game does not take. The unit tests hold the reason for
# each; this checks the API serves the same answer.
GAME_ONLY = {
    "episode_comments",
    "highlight_moments",
    "beginner",
    "trivia",
    "player_terms",
    "lore",
    "story_terms",
    "timeline",
    "mysteries",
    "story_other",
    "quotes",
    "memes",
    "easter_eggs",
}


def test_h_game_takes_game_sections_less_the_game_only_ones(owner_client):
    game = _sections(owner_client, "game")
    h_game = _sections(owner_client, "h-game")
    assert set(game) - set(h_game) == GAME_ONLY
    assert set(h_game) - set(game) == {SECTION}


def test_the_game_labels_and_placeholders_carry_over(owner_client):
    h_game = _sections(owner_client, "h-game")
    game = _sections(owner_client, "game")
    for key in ("analysis", "guide_notes", "endings"):
        assert h_game[key]["label"] == game[key]["label"], key
        assert h_game[key].get("group") == game[key].get("group"), key
        assert h_game[key].get("locator_placeholder") == game[key].get("locator_placeholder"), key


def test_game_and_h_game_read_one_story_and_quests_card(owner_client):
    """The four strands, the side quests and the endings, in that order, in
    one card labelled 劇情列表&任務 for both owners."""
    expected = [
        "story_list_main",
        "story_list_side",
        "story_list_character",
        "story_list_event",
        "side_quests",
        "endings",
    ]
    for owner_type in ("game", "h-game"):
        sections = _sections(owner_client, owner_type)
        card = [k for k, s in sections.items() if s.get("group") == "story_list"]
        assert card == expected, owner_type
        assert {sections[k]["group_label"] for k in card} == {
            "劇情列表&任務 Story & Quests"
        }, owner_type
        assert not [k for k, s in sections.items() if s.get("group") == "story"]


def test_the_highlights_section_shape(owner_client):
    section = _sections(owner_client, "h-game")[SECTION]
    assert section["group_by"] == "female_characters"
    assert section["owner_where"] == {}
    fields = {f["key"]: f for f in section["fields"]}
    assert fields["female_characters"]["type"] == "names"
    assert fields["female_characters"]["required"] is True
    assert fields["route_scene"]["column"] == "locator"
    assert fields["route_scene"]["label"] == "Route / Scene"
    assert fields["usefulness"]["column"] == "status"
    assert "location" not in fields
    for key in ("audio", "h_presentation", "art_style"):
        assert fields[key]["type"] == "select", key
        assert fields[key]["options"], key


def test_a_highlight_round_trips(user_client, entry):
    response = user_client.post(
        "/api/notes",
        json=_row(
            entry,
            fields={
                "female_characters": ["Ana", "Bea"],
                "male_characters": ["Cy"],
                "audio": "H場景",
            },
        ),
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["fields"]["female_characters"] == ["Ana", "Bea"]
    assert body["locator"] == "Route A / Scene 3"
    assert body["status"] == "實用"
    assert body["fields"]["audio"] == "H場景"


def test_the_scene_selects_are_closed_vocabularies(user_client, entry):
    fields = {"female_characters": ["Ana"], "art_style": "Watercolour"}
    response = user_client.post("/api/notes", json=_row(entry, fields=fields))
    assert response.status_code == 422
    # The mirror, so the refusal above is the vocabulary and not the row.
    fields["art_style"] = "2D"
    response = user_client.post("/api/notes", json=_row(entry, fields=fields))
    assert response.status_code == 201, response.text


def test_a_highlight_takes_no_location(user_client, entry):
    fields = {"female_characters": ["Ana"], "location": "classroom"}
    response = user_client.post("/api/notes", json=_row(entry, fields=fields))
    assert response.status_code == 422


def test_female_characters_are_required(user_client, entry):
    response = user_client.post("/api/notes", json=_row(entry, fields={"male_characters": ["Cy"]}))
    assert response.status_code == 422


def test_usefulness_is_a_closed_vocabulary(user_client, entry):
    assert user_client.post("/api/notes", json=_row(entry, status="very")).status_code == 422


def test_the_section_is_not_offered_to_game_or_h_comic(owner_client):
    for owner in ("game", "h-comic"):
        assert SECTION not in _sections(owner_client, owner), owner


def test_a_guest_cannot_read_the_highlights(client, user_client, entry):
    assert user_client.post("/api/notes", json=_row(entry)).status_code == 201
    params = {"owner_type": "h-game", "owner_id": entry["system_id"]}
    assert client.get("/api/notes", params=params).status_code == 404
    assert len(user_client.get("/api/notes", params=params).json()) == 1


def _plain(entry, section, **columns):
    return {
        "owner_type": "h-game",
        "owner_id": entry["system_id"],
        "section": section,
        **columns,
    }


def test_a_game_section_takes_a_row_on_h_game(owner_client, entry):
    response = owner_client.post(
        "/api/notes", json=_plain(entry, "guide_notes", content="save before the boss")
    )
    assert response.status_code == 201, response.text


def test_a_game_only_section_refuses_a_row_on_h_game(owner_client, user_client, entry):
    """lore is catalogue, so the admin writes it; highlight_moments is
    personal, so a member does - each refused for the owner, not the writer."""
    for client, section, columns in (
        (user_client, "highlight_moments", {"locator": "Ch 3", "content": "the moment"}),
        (owner_client, "lore", {"content": "the world"}),
    ):
        response = client.post("/api/notes", json=_plain(entry, section, **columns))
        assert response.status_code == 422, section


def test_h_game_takes_personal_reviews_and_not_reviews_and_comments(
    owner_client, mode_client, plain_user, entry
):
    """
    Personal sections, so a member writes them - an admin holds no personal
    notes. The unrestricted mode is what lets that member see an h-game at
    all; the mirror pair shows the 422 is the section, not the viewer.
    """
    c = mode_client(MODE_UNRESTRICTED, user=plain_user)
    # Retired: an unknown section, which the router answers 400.
    refused = c.post(
        "/api/notes", json=_plain(entry, "reviews_and_comments", content="worth it")
    )
    assert refused.status_code == 400, refused.text
    # A section that exists but not for an h-game answers 422 to the same
    # member, so the 201 below is the section's answer, not the viewer's.
    assert (
        c.post(
            "/api/notes", json=_plain(entry, "episode_comments", content="x", locator="1")
        ).status_code
        == 422
    )
    taken = c.post("/api/notes", json=_plain(entry, "personal_reviews", content="good"))
    assert taken.status_code == 201, taken.text
    public = owner_client.post(
        "/api/notes", json=_plain(entry, "public_reviews", content="well liked")
    )
    assert public.status_code == 201, public.text


# ---------------------------------------------------------------------------
# The group order is the viewer's own - see test_personal_highlights.py
# ---------------------------------------------------------------------------


def test_the_entry_update_ignores_a_group_order(owner_client, entry, db_session):
    for write in (owner_client.patch, owner_client.put):
        response = write(
            f"/api/h-game/{entry['system_id']}",
            json={"highlight_group_order": ["Bea", "Ana"]},
        )
        assert response.status_code == 200, response.text
        assert response.json()["highlight_group_order"] is None
    assert db_session.query(models.UserHighlightGroupOrder).count() == 0
