"""
A game's and h-game's note sections marked Not needed: the marks routes the
Modify page writes through, the entry response the detail page reads them
from, and the Control Center's check of marked sections that still hold rows.

"Empty" is decided over every row a section holds - catalogue rows, every
account's personal rows, and the quotes and memes of the two external
sections - so several tests seed a row the editor would not see, which is
what makes "this section is not empty" a claim the server has to make.

Requires PostgreSQL (the run's own database). See tests/api/conftest.py.
"""

import uuid

import pytest

from app import models
from app.services import review_summary

CHECK = "/api/data-control/check/not-needed-note-sections"
CLEAR = "/api/data-control/calculate/clear-note-section-marks"


def _route(entry, media_type="game", tail=""):
    return f"/api/note-section-marks/{media_type}/{entry['system_id']}{tail}"


@pytest.fixture
def game(owner_client, franchise_for):
    response = owner_client.post(
        "/api/game/",
        json={"game_name_en": "Marked", "franchise_id": str(franchise_for("game").system_id)},
    )
    assert response.status_code == 201, response.text
    return response.json()


@pytest.fixture
def h_game(owner_client, franchise_for):
    response = owner_client.post(
        "/api/h-game/",
        json={
            "h_game_name_en": "Marked H",
            "franchise_id": str(franchise_for("h-game").system_id),
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def _note(db_session, entry, section, author=None, **fields):
    row = models.Note(
        system_id=uuid.uuid4(),
        media_id=uuid.UUID(entry["system_id"]),
        section=section,
        author_id=author.id if author else None,
        content=fields.pop("content", "something"),
        **fields,
    )
    db_session.add(row)
    db_session.flush()
    return row


def _stored(db_session, entry, media_type="game"):
    model = models.Game if media_type == "game" else models.HGame
    row = db_session.get(model, uuid.UUID(entry["system_id"]))
    db_session.refresh(row)
    return row.note_section_marks


# ---------------------------------------------------------------------------
# Setting the marks
# ---------------------------------------------------------------------------


def test_marks_are_stored_as_only_the_marked_sections(owner_client, db_session, game):
    response = owner_client.put(_route(game), json={"sections": ["lore", "timeline"]})
    assert response.status_code == 200, response.text
    assert response.json()["note_section_marks"] == {
        "lore": "not_needed",
        "timeline": "not_needed",
    }
    assert _stored(db_session, game) == {"lore": "not_needed", "timeline": "not_needed"}


def test_an_empty_set_clears_every_mark_to_null(owner_client, db_session, game):
    owner_client.put(_route(game), json={"sections": ["lore"]})
    owner_client.put(_route(game), json={"sections": []})
    assert _stored(db_session, game) is None


def test_a_section_holding_rows_can_be_marked(owner_client, db_session, game):
    _note(db_session, game, "lore")
    owner_client.put(_route(game), json={"sections": ["lore"]})
    assert _stored(db_session, game) == {"lore": "not_needed"}


@pytest.mark.parametrize(
    "section",
    [
        "nonsense",
        # A real section, but not a game's: an anime's song list.
        "op",
        # A game section an h-game does not take.
        "lore",
    ],
)
def test_a_section_the_page_does_not_show_is_refused(owner_client, h_game, section):
    response = owner_client.put(_route(h_game, "h-game"), json={"sections": [section]})
    assert response.status_code == 422
    assert section in response.json()["detail"]


def test_the_h_game_takes_its_own_sections(owner_client, db_session, h_game):
    response = owner_client.put(
        _route(h_game, "h-game"), json={"sections": ["h_game_highlights"]}
    )
    assert response.status_code == 200, response.text
    assert _stored(db_session, h_game, "h-game") == {"h_game_highlights": "not_needed"}


def test_a_type_other_than_the_two_games_is_a_400(owner_client, game):
    assert owner_client.put(_route(game, "anime"), json={"sections": []}).status_code == 400


def test_a_missing_game_is_a_404(owner_client):
    response = owner_client.put(
        _route({"system_id": str(uuid.uuid4())}), json={"sections": ["lore"]}
    )
    assert response.status_code == 404


def test_writing_marks_needs_manage_catalog(user_client, owner_client, db_session, game):
    """The same body, refused to a plain user and taken from an editor, so the
    refusal is the permission's and not an empty request's."""
    body = {"sections": ["lore"]}
    assert user_client.put(_route(game), json=body).status_code in (401, 403)
    assert user_client.post(_route(game, tail="/mark-empty")).status_code in (401, 403)
    assert _stored(db_session, game) is None
    assert owner_client.put(_route(game), json=body).status_code == 200
    assert _stored(db_session, game) == {"lore": "not_needed"}


def test_a_gated_game_is_a_404_to_a_mode_that_cannot_see_it(mode_client, h_game):
    """The h-game carries its required label (its create stamps it), so the
    gate has something to refuse; unrestricted is the mirror."""
    route = _route(h_game, "h-game")
    body = {"sections": ["remark"]}
    assert mode_client("borderline").put(route, json=body).status_code == 404
    assert mode_client("unrestricted").put(route, json=body).status_code == 200


# ---------------------------------------------------------------------------
# Reading them: the entry response, and a save that leaves them alone
# ---------------------------------------------------------------------------


def test_the_entry_response_carries_the_marks(owner_client, client, game):
    owner_client.put(_route(game), json={"sections": ["lore"]})
    for reader in (owner_client, client):
        body = reader.get(f"/api/game/{game['system_id']}").json()
        assert body["note_section_marks"] == {"lore": "not_needed"}


def test_an_entry_save_neither_writes_nor_clears_the_marks(owner_client, db_session, game):
    owner_client.put(_route(game), json={"sections": ["lore"]})
    response = owner_client.patch(
        f"/api/game/{game['system_id']}",
        json={"game_name_en": "Renamed", "note_section_marks": {"remark": "not_needed"}},
    )
    assert response.status_code == 200, response.text
    assert _stored(db_session, game) == {"lore": "not_needed"}


# ---------------------------------------------------------------------------
# Mark empty sections
# ---------------------------------------------------------------------------


def test_mark_empty_marks_every_section_holding_no_rows(owner_client, db_session, game):
    _note(db_session, game, "lore")
    response = owner_client.post(_route(game, tail="/mark-empty"))
    assert response.status_code == 200, response.text
    marked = set(_stored(db_session, game))
    assert "lore" not in marked
    assert {"timeline", "remark", "controls", "quotes", "memes"} <= marked
    assert set(response.json()["marked"]) == marked


def test_mark_empty_counts_another_accounts_personal_rows(
    owner_client, db_session, game, plain_user
):
    """A todo the editor cannot read still makes its section non-empty."""
    _note(db_session, game, "todo_now", author=plain_user)
    owner_client.post(_route(game, tail="/mark-empty"))
    marked = set(_stored(db_session, game))
    assert "todo_now" not in marked
    assert "todo_next" in marked


def test_mark_empty_counts_quotes_and_memes(owner_client, db_session, game, owner_user):
    media_id = uuid.UUID(game["system_id"])
    db_session.add(
        models.Quote(system_id=uuid.uuid4(), media_id=media_id, text="Line", author_id=owner_user.id)
    )
    db_session.add(
        models.Meme(system_id=uuid.uuid4(), media_id=media_id, text="Gag", author_id=owner_user.id)
    )
    db_session.flush()
    owner_client.post(_route(game, tail="/mark-empty"))
    marked = set(_stored(db_session, game))
    assert not {"quotes", "memes"} & marked
    assert "lore" in marked


def test_mark_empty_keeps_the_marks_already_there(owner_client, db_session, game):
    _note(db_session, game, "lore")
    owner_client.put(_route(game), json={"sections": ["lore"]})
    response = owner_client.post(_route(game, tail="/mark-empty"))
    assert "lore" in _stored(db_session, game)
    assert "lore" not in response.json()["marked"]


# ---------------------------------------------------------------------------
# The check: a section marked Not needed that still holds rows
# ---------------------------------------------------------------------------


def test_the_check_lists_a_marked_section_holding_rows(owner_client, db_session, game):
    """`timeline` is marked and empty, the mirror that must not be listed."""
    _note(db_session, game, "lore")
    _note(db_session, game, "lore")
    owner_client.put(_route(game), json={"sections": ["lore", "timeline"]})
    body = owner_client.get(CHECK).json()
    assert body["count"] == 1
    [row] = body["rows"]
    assert row["system_id"] == game["system_id"]
    assert row["media_type"] == "game"
    assert row["section"] == "lore"
    assert row["section_label"] == "設定 Lore"
    assert row["row_count"] == 2


def test_the_check_counts_personal_rows_too(owner_client, db_session, game, plain_user):
    _note(db_session, game, "todo_now", author=plain_user)
    owner_client.put(_route(game), json={"sections": ["todo_now"]})
    assert [r["section"] for r in owner_client.get(CHECK).json()["rows"]] == ["todo_now"]


def test_the_check_leaves_out_h_games_for_a_mode_that_cannot_see_them(
    owner_client, mode_client, db_session, h_game
):
    _note(db_session, h_game, "remark")
    owner_client.put(_route(h_game, "h-game"), json={"sections": ["remark"]})
    assert mode_client("unrestricted").get(CHECK).json()["count"] == 1
    assert mode_client("borderline").get(CHECK).json()["count"] == 0


def test_the_check_needs_manage_pipelines(user_client):
    assert user_client.get(CHECK).status_code in (401, 403)


def test_clear_mark_clears_only_a_section_that_still_qualifies(
    owner_client, db_session, game
):
    _note(db_session, game, "lore")
    owner_client.put(_route(game), json={"sections": ["lore", "timeline"]})
    response = owner_client.post(
        CLEAR,
        json={
            "rows": [
                {"system_id": game["system_id"], "section": "lore"},
                # Marked but empty: no longer qualifies, so it is skipped.
                {"system_id": game["system_id"], "section": "timeline"},
            ]
        },
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["cleared_count"] == 1
    assert body["skipped_count"] == 1
    assert _stored(db_session, game) == {"timeline": "not_needed"}
    assert owner_client.get(CHECK).json()["count"] == 0


def test_clear_mark_is_logged(owner_client, db_session, game):
    _note(db_session, game, "lore")
    owner_client.put(_route(game), json={"sections": ["lore"]})
    owner_client.post(CLEAR, json={"rows": [{"system_id": game["system_id"], "section": "lore"}]})
    log = (
        db_session.query(models.DataControlLog)
        .filter_by(action_specific="Clear Not Needed Marks")
        .one()
    )
    assert log.status == "Success"
    assert log.rows_updated == 1


def test_clear_mark_skips_a_gated_game_for_a_mode_that_cannot_see_it(
    owner_client, mode_client, db_session, h_game
):
    _note(db_session, h_game, "remark")
    owner_client.put(_route(h_game, "h-game"), json={"sections": ["remark"]})
    body = {"rows": [{"system_id": h_game["system_id"], "section": "remark"}]}
    assert mode_client("borderline").post(CLEAR, json=body).json()["cleared_count"] == 0
    assert _stored(db_session, h_game, "h-game") == {"remark": "not_needed"}
    assert mode_client("unrestricted").post(CLEAR, json=body).json()["cleared_count"] == 1


def test_calculate_and_review_counts_it(owner_client, db_session, game):
    _note(db_session, game, "lore")
    owner_client.put(_route(game), json={"sections": ["lore"]})
    counts = review_summary.review_counts(db_session, None, ["not_needed_note_sections"])
    assert counts == {"not_needed_note_sections": {"count": 1}}
