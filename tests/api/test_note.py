"""
API integration tests for /api/notes endpoints.

Notes are per-item rows on any of the ten owner types, shaped by the section
registry in app/utils/note_sections.py.
Requires PostgreSQL (the run's own database). See tests/api/conftest.py.
"""

import dataclasses
import uuid

import pytest

from app import models
from app.utils import note_sections as ns


@pytest.fixture
def anime_note(db_session, sample_anime, super_user):
    """
    A personal-scope note (`personal_notes`), authored by the account that may
    KEEP one. It was `owner_user` until 2026-09-12; an administrative account
    holds no self.personal_notes grant now, and a personal note is edited by
    its AUTHOR - so a fixture authored by the admin makes every edit through
    super_client a 404 about ownership rather than the thing under test.
    """
    n = models.Note(
        author_id=super_user.id,
        system_id=uuid.uuid4(),
        media_id=sample_anime.system_id,
        section="personal_notes",
        content="敘事結構精巧",
        sort_index=0.0,
    )
    db_session.add(n)
    db_session.flush()
    return n


# --- Sections endpoint ----------------------------------------------------


def test_sections_for_anime(client):
    r = client.get("/api/notes/sections", params={"owner_type": "anime"})
    assert r.status_code == 200
    keys = [s["key"] for s in r.json()]
    assert keys[0] == "remark"
    assert "op_ed_changes" in keys
    assert "special_changes" not in keys


def test_sections_for_collection_is_narrower(client):
    r = client.get("/api/notes/sections", params={"owner_type": "collection"})
    keys = [s["key"] for s in r.json()]
    assert "episode_comments" not in keys
    assert "remark" in keys


def test_sections_rejects_unknown_owner_type(client):
    r = client.get("/api/notes/sections", params={"owner_type": "podcast"})
    assert r.status_code == 400


def test_sections_carry_kinds_and_placeholders(guest_reader):
    r = guest_reader.get("/api/notes/sections", params={"owner_type": "anime"})
    by_key = {s["key"]: s for s in r.json()}
    assert by_key["op_ed_changes"]["kinds"] == [
        "變化OP", "變化ED", "無OP", "無ED", "特殊OP", "特殊ED",
    ]
    assert by_key["extended_episodes"]["kinds"] == []
    assert by_key["highlights"]["kinds"] == ["神回", "神片段", "神篇章"]
    assert by_key["remark"]["singleton"] is False
    assert by_key["adaptation"]["desc_required"] is True


def test_highlight_dropdown_is_resolved_per_owner(guest_reader):
    for owner_type in ("tv-show", "cartoon"):
        r = guest_reader.get("/api/notes/sections", params={"owner_type": owner_type})
        by_key = {s["key"]: s for s in r.json()}
        assert by_key["highlight_episodes"]["kinds"] == ["神回", "神片段", "神篇章"]

    r = guest_reader.get("/api/notes/sections", params={"owner_type": "manga"})
    by_key = {s["key"]: s for s in r.json()}
    assert by_key["highlight_episodes"]["kinds"] == []


# --- List -----------------------------------------------------------------


def test_list_notes_for_owner(super_client, sample_anime, anime_note):
    # super_client, not client: `personal_notes` is a personal-scope section, so a
    # logged-out viewer sees none of it - and a personal note is read back by
    # its AUTHOR, which the fixture makes super_user.
    r = super_client.get(
        "/api/notes",
        params={"owner_type": "anime", "owner_id": str(sample_anime.system_id)},
    )
    assert r.status_code == 200
    body = r.json()
    assert len(body) == 1
    assert body[0]["content"] == "敘事結構精巧"


def test_list_is_registry_ordered(owner_client, db_session, sample_anime, owner_user):
    # questions sorts after personal_notes in the registry, so insert it first.
    for section, content in (("questions", "為什麼"), ("personal_notes", "好看")):
        db_session.add(
            models.Note(
                author_id=owner_user.id,
                system_id=uuid.uuid4(),
                media_id=sample_anime.system_id,
                section=section,
                content=content,
                sort_index=0.0,
            )
        )
    db_session.flush()
    # Both sections are personal-scope, so the reader has to be their author.
    r = owner_client.get(
        "/api/notes",
        params={"owner_type": "anime", "owner_id": str(sample_anime.system_id)},
    )
    assert [n["section"] for n in r.json()] == ["personal_notes", "questions"]


# --- Create ---------------------------------------------------------------


def test_create_rejects_a_logged_out_visitor(client, sample_anime):
    r = client.post(
        "/api/notes",
        json={
            "owner_type": "anime",
            "owner_id": str(sample_anime.system_id),
            "section": "personal_notes",
            "content": "配樂與畫面高度契合",
        },
    )
    # 401. A guest holds no self.personal_notes, and lacking a permission is
    # a CAPABILITY failure - "you may not do this kind of thing" - which is
    # the one error shape the SPA knows. This used to answer 403; decision 13
    # removed that third answer from the router entirely.
    assert r.status_code == 401


def test_a_member_creates_a_personal_note(super_client, sample_anime):
    r = super_client.post(
        "/api/notes",
        json={
            "owner_type": "anime",
            "owner_id": str(sample_anime.system_id),
            "section": "personal_notes",
            "content": "配樂與畫面高度契合",
        },
    )
    assert r.status_code == 201, r.text
    assert r.json()["content"] == "配樂與畫面高度契合"


def test_create_rejects_section_not_applicable(super_client, sample_franchise):
    r = super_client.post(
        "/api/notes",
        json={
            "owner_type": "franchise",
            "owner_id": str(sample_franchise.system_id),
            "section": "episode_comments",
            "locator": "ep 1",
            "content": "x",
        },
    )
    assert r.status_code == 422
    assert "does not apply" in r.text


def test_create_rejects_bad_kind(owner_client, sample_anime):
    r = owner_client.post(
        "/api/notes",
        json={
            "owner_type": "anime",
            "owner_id": str(sample_anime.system_id),
            "section": "op_ed_changes",
            "locator": "ep 3",
            "kind": "回顧",
            "content": "x",
        },
    )
    assert r.status_code == 422


def test_patch_keeps_a_stored_kind_off_its_list_it_does_not_change(
    owner_client, db_session, sample_anime
):
    """A kind no list offers any more, already stored (a Pull restored it),
    does not block a PATCH that leaves it as it is; changing it to another
    off-list kind is still refused."""
    created = owner_client.post(
        "/api/notes",
        json={
            "owner_type": "anime",
            "owner_id": str(sample_anime.system_id),
            "section": "op_ed_changes",
            "locator": "ep 3",
            "content": "x",
        },
    )
    assert created.status_code == 201, created.text
    note_id = created.json()["system_id"]
    db_session.get(models.Note, uuid.UUID(note_id)).kind = "回顧"
    db_session.flush()

    kept = owner_client.patch(f"/api/notes/{note_id}", json={"content": "y"})
    assert kept.status_code == 200, kept.text
    assert kept.json()["kind"] == "回顧"
    refused = owner_client.patch(f"/api/notes/{note_id}", json={"kind": "前瞻"})
    assert refused.status_code == 422


def test_create_rejects_external_section(owner_client, sample_anime):
    r = owner_client.post(
        "/api/notes",
        json={
            "owner_type": "anime",
            "owner_id": str(sample_anime.system_id),
            "section": "quotes",
            "content": "x",
        },
    )
    assert r.status_code == 422


@pytest.fixture
def singleton_remark(monkeypatch):
    """`remark` as a singleton section, for the generic singleton check.

    No section in the registry is a singleton today, so the check would have
    nothing to refuse; this makes `remark` one for the test's duration."""
    section = ns.section_by_key("remark")
    monkeypatch.setitem(
        ns._BY_KEY, "remark", dataclasses.replace(section, singleton=True)
    )


def test_a_list_section_takes_a_second_row(super_client, sample_anime):
    """The mirror of the singleton refusal below: the same two posts to the
    same list section both land."""
    body = {
        "owner_type": "anime",
        "owner_id": str(sample_anime.system_id),
        "section": "remark",
        "content": "重看第三次",
    }
    assert super_client.post("/api/notes", json=body).status_code == 201
    assert super_client.post("/api/notes", json=body).status_code == 201


def test_singleton_section_rejects_a_second_row(
    super_client, sample_anime, singleton_remark
):
    body = {
        "owner_type": "anime",
        "owner_id": str(sample_anime.system_id),
        "section": "remark",
        "content": "重看第三次",
    }
    assert super_client.post("/api/notes", json=body).status_code == 201
    r = super_client.post("/api/notes", json=body)
    assert r.status_code == 422
    assert "already has" in r.text


def test_create_assigns_next_sort_index(super_client, sample_anime, anime_note):
    r = super_client.post(
        "/api/notes",
        json={
            "owner_type": "anime",
            "owner_id": str(sample_anime.system_id),
            "section": "personal_notes",
            "content": "配樂與畫面高度契合",
        },
    )
    assert r.json()["sort_index"] == 1.0


def test_create_next_sort_index_skips_null_rows(super_client, db_session, sample_anime, super_user):
    # A NULL sort_index sorts first on DESC in PostgreSQL, so the query behind
    # _next_sort_index must exclude NULLs or it collides with the existing 2.0 row.
    db_session.add(
        models.Note(
            author_id=super_user.id,
            system_id=uuid.uuid4(),
            media_id=sample_anime.system_id,
            section="personal_notes",
            content="無序號",
            sort_index=None,
        )
    )
    db_session.add(
        models.Note(
            author_id=super_user.id,
            system_id=uuid.uuid4(),
            media_id=sample_anime.system_id,
            section="personal_notes",
            content="第三",
            sort_index=2.0,
        )
    )
    db_session.flush()

    r = super_client.post(
        "/api/notes",
        json={
            "owner_type": "anime",
            "owner_id": str(sample_anime.system_id),
            "section": "personal_notes",
            "content": "新的",
        },
    )
    assert r.status_code == 201, r.text
    assert r.json()["sort_index"] == 3.0


# --- Update and delete ----------------------------------------------------


def test_an_author_updates_one_row(super_client, anime_note):
    r = super_client.patch(
        f"/api/notes/{anime_note.system_id}", json={"content": "改過的內容"}
    )
    assert r.status_code == 200
    assert r.json()["content"] == "改過的內容"


def test_update_revalidates_against_registry(super_client, anime_note):
    r = super_client.patch(
        f"/api/notes/{anime_note.system_id}", json={"section": "analysis"}
    )
    # personal_notes -> analysis with no kind is still valid for an anime, so this
    # must succeed; the guard is on unknown sections. episode_comments would
    # not do here - it requires a locator the patch does not supply.
    assert r.status_code == 200
    r = super_client.patch(
        f"/api/notes/{anime_note.system_id}", json={"section": "nope"}
    )
    assert r.status_code == 422


def test_update_to_singleton_conflict_does_not_flush_mutation(
    super_client, db_session, sample_anime, anime_note, super_user, singleton_remark,
):
    # sample_anime already has a 'remark' note; patching anime_note's section
    # to 'remark' must be rejected, and - because the check must run before
    # any mutation touches db_note - the row must come back unchanged on a
    # subsequent read, proving nothing was flushed by autoflush.
    db_session.add(
        models.Note(
            author_id=super_user.id,
            system_id=uuid.uuid4(),
            media_id=sample_anime.system_id,
            section="remark",
            content="既有備註",
            sort_index=0.0,
        )
    )
    db_session.flush()

    r = super_client.patch(
        f"/api/notes/{anime_note.system_id}", json={"section": "remark"}
    )
    assert r.status_code == 422
    assert "already has" in r.text

    got = super_client.get(
        "/api/notes",
        params={"owner_type": "anime", "owner_id": str(sample_anime.system_id)},
    ).json()
    unchanged = next(n for n in got if n["system_id"] == str(anime_note.system_id))
    assert unchanged["section"] == "personal_notes"
    assert unchanged["content"] == "敘事結構精巧"


def test_update_404s_on_missing_note(owner_client):
    r = owner_client.patch(f"/api/notes/{uuid.uuid4()}", json={"content": "x"})
    assert r.status_code == 404


def test_the_author_deletes_one_row(super_client, anime_note):
    r = super_client.delete(f"/api/notes/{anime_note.system_id}")
    assert r.status_code == 204
    r = super_client.delete(f"/api/notes/{anime_note.system_id}")
    assert r.status_code == 404


def test_delete_rejects_a_logged_out_visitor(client, anime_note):
    # A personal note is edited by its author; a guest has no id and so is
    # never one. 404, not 401: somebody else's note is an OBJECT this caller
    # may not reach, and saying otherwise would confirm it exists.
    assert client.delete(f"/api/notes/{anime_note.system_id}").status_code == 404


# --- Reorder --------------------------------------------------------------


def test_reorder_rewrites_sort_index(super_client, db_session, sample_anime, super_user):
    ids = []
    for i, text in enumerate(("第一", "第二", "第三")):
        n = models.Note(
            author_id=super_user.id,
            system_id=uuid.uuid4(),
            media_id=sample_anime.system_id,
            section="personal_notes",
            content=text,
            sort_index=float(i),
        )
        db_session.add(n)
        ids.append(str(n.system_id))
    db_session.flush()

    r = super_client.patch(
        "/api/notes/reorder",
        json={
            "owner_type": "anime",
            "owner_id": str(sample_anime.system_id),
            "section": "personal_notes",
            "ordered_ids": [ids[2], ids[0], ids[1]],
        },
    )
    assert r.status_code == 200
    got = super_client.get(
        "/api/notes",
        params={"owner_type": "anime", "owner_id": str(sample_anime.system_id)},
    ).json()
    assert [n["content"] for n in got] == ["第三", "第一", "第二"]


def test_reorder_rejects_a_repeated_id(super_client, db_session, sample_anime, super_user):
    # The repeated payload names the same SET as the section, so a set
    # comparison alone lets it through; only the duplicate check refuses it.
    ids = []
    for i, text in enumerate(("第一", "第二", "第三")):
        n = models.Note(
            author_id=super_user.id,
            system_id=uuid.uuid4(),
            media_id=sample_anime.system_id,
            section="personal_notes",
            content=text,
            sort_index=float(i),
        )
        db_session.add(n)
        ids.append(str(n.system_id))
    db_session.flush()

    r = super_client.patch(
        "/api/notes/reorder",
        json={
            "owner_type": "anime",
            "owner_id": str(sample_anime.system_id),
            "section": "personal_notes",
            "ordered_ids": [ids[2], ids[0], ids[2], ids[1]],
        },
    )
    assert r.status_code == 400
    got = super_client.get(
        "/api/notes",
        params={"owner_type": "anime", "owner_id": str(sample_anime.system_id)},
    ).json()
    assert [n["content"] for n in got] == ["第一", "第二", "第三"]


def test_reorder_rejects_ids_from_another_section(super_client, sample_anime, anime_note):
    r = super_client.patch(
        "/api/notes/reorder",
        json={
            "owner_type": "anime",
            "owner_id": str(sample_anime.system_id),
            "section": "questions",
            "ordered_ids": [str(anime_note.system_id)],
        },
    )
    assert r.status_code == 400


def test_create_rejects_an_episode_comment_with_no_locator(super_client, sample_anime):
    # The section is only about where it points, so the anchor is required.
    r = super_client.post(
        "/api/notes",
        json={
            "owner_type": "anime",
            "owner_id": str(sample_anime.system_id),
            "section": "episode_comments",
            "content": "開場就定調",
        },
    )
    assert r.status_code == 422
    assert "requires a locator" in r.text


def test_sections_endpoint_reports_the_locator_contract(owner_client):
    r = owner_client.get("/api/notes/sections", params={"owner_type": "anime"})
    by_key = {s["key"]: s for s in r.json()}
    assert by_key["episode_comments"]["locator_placeholder"] == "Episode, e.g. ep 1"
    assert by_key["episode_comments"]["locator_required"] is True
    assert by_key["foreshadowing"]["locator_required"] is False
    assert by_key["personal_notes"]["locator_placeholder"] is None


# --- OP/ED 變動 links over the wire ----------------------------------------


def test_sections_endpoint_reports_which_sections_take_links(client):
    r = client.get("/api/notes/sections", params={"owner_type": "anime"})
    by_key = {s["key"]: s for s in r.json()}
    assert by_key["op_ed_changes"]["takes_links"] is True
    assert by_key["extended_episodes"]["takes_links"] is False


def test_op_ed_change_links_round_trip(owner_client, sample_anime):
    r = owner_client.post(
        "/api/notes",
        json={
            "owner_type": "anime",
            "owner_id": str(sample_anime.system_id),
            "section": "op_ed_changes",
            "locator": "ep 10",
            "kind": "變化OP",
            "links": [
                {"text": "YouTube", "url": "https://youtu.be/a"},
                {"text": None, "url": "https://b23.tv/b"},
            ],
        },
    )
    assert r.status_code == 201, r.text
    note = r.json()
    assert note["links"] == [
        {"text": "YouTube", "url": "https://youtu.be/a"},
        {"text": None, "url": "https://b23.tv/b"},
    ]

    # A bare URL string - an older page - is stored as an untitled pair.
    r = owner_client.patch(
        f"/api/notes/{note['system_id']}",
        json={"links": ["https://youtu.be/c"]},
    )
    assert r.status_code == 200, r.text
    assert r.json()["links"] == [{"text": None, "url": "https://youtu.be/c"}]

    r = owner_client.get(
        "/api/notes",
        params={"owner_type": "anime", "owner_id": str(sample_anime.system_id)},
    )
    (row,) = [n for n in r.json() if n["section"] == "op_ed_changes"]
    assert row["links"] == [{"text": None, "url": "https://youtu.be/c"}]


# --- music_track rows over the wire ---------------------------------------


def _create_music(owner_client, sample_anime, **kw):
    body = dict(
        owner_type="anime",
        owner_id=str(sample_anime.system_id),
        section="op",
        kind="normal",
        locator="ep 1",
    )
    body.update(kw)
    r = owner_client.post("/api/notes", json=body)
    assert r.status_code == 201, r.text
    return r.json()


def test_admin_edits_a_song_that_carries_nothing_of_the_catalogues(
    owner_client, db_session, sample_anime, owner_user
):
    # The rows revision m1u2s3i4c5t6 migrated were a status and the default
    # type, no name; n1o2temarks3 moved the status to a mark, leaving the row
    # with nothing of its own. Editing one must not 422 for that.
    row = models.Note(author_id=owner_user.id, media_id=sample_anime.system_id,
                      section="op", kind="normal")
    db_session.add(row)
    db_session.flush()
    r = owner_client.patch(
        f"/api/notes/{row.system_id}",
        json={"kind": "TV size", "title": None, "content": None, "links": []},
    )
    assert r.status_code == 200, r.text
    assert r.json()["kind"] == "TV size"


def test_admin_names_a_song(owner_client, sample_anime):
    note = _create_music(owner_client, sample_anime)
    r = owner_client.patch(
        f"/api/notes/{note['system_id']}",
        json={"status": None, "title": "紅蓮華"},
    )
    assert r.status_code == 200, r.text
    assert r.json()["title"] == "紅蓮華" and r.json()["status"] is None


def test_a_patchs_status_is_ignored_not_stored(owner_client, db_session, sample_anime):
    """A song's status is each viewer's own mark, so a catalogue PATCH naming
    one - even outside the vocabulary - stores nothing and is not refused."""
    note = _create_music(owner_client, sample_anime)
    r = owner_client.patch(
        f"/api/notes/{note['system_id']}", json={"status": "Someday"}
    )
    assert r.status_code == 200, r.text
    db_session.expire_all()
    assert db_session.get(models.Note, uuid.UUID(note["system_id"])).status is None


def test_patch_that_empties_a_music_row_is_rejected(owner_client, sample_anime):
    note = _create_music(owner_client, sample_anime, title="紅蓮華")
    r = owner_client.patch(
        f"/api/notes/{note['system_id']}",
        json={"status": None, "title": None, "content": None, "links": [],
              "locator": None},
    )
    assert r.status_code == 422


def test_sections_endpoint_reports_scope(client):
    r = client.get("/api/notes/sections", params={"owner_type": "anime"})
    assert r.status_code == 200
    by_key = {s["key"]: s for s in r.json()}
    assert by_key["remark"]["scope"] == "catalog"
    assert by_key["personal_notes"]["scope"] == "personal"
    assert by_key["op"]["scope"] == "catalog"
    assert by_key["quotes"]["scope"] is None


# --- Moving a row to another section --------------------------------------


@pytest.fixture
def todo_game(db_session):
    g = models.Game(game_name_en="Todo Ring")
    db_session.add(g)
    db_session.flush()
    return g


def _todo(client, game, section, content):
    r = client.post(
        "/api/notes",
        json={
            "owner_type": "game",
            "owner_id": str(game.system_id),
            "section": section,
            "content": content,
        },
    )
    assert r.status_code == 201, r.text
    return r.json()


def test_a_section_move_appends_to_the_end_of_the_target(super_client, todo_game):
    # The target holds two rows, so its end (2.0) is a position the moving
    # row's own sort_index (1.0) is not - keeping the old value would fail.
    _todo(super_client, todo_game, "todo_later", "a")
    _todo(super_client, todo_game, "todo_later", "b")
    _todo(super_client, todo_game, "todo_now", "x")
    moving = _todo(super_client, todo_game, "todo_now", "y")
    assert moving["sort_index"] == 1.0

    r = super_client.patch(
        f"/api/notes/{moving['system_id']}", json={"section": "todo_later"}
    )
    assert r.status_code == 200, r.text
    assert r.json()["section"] == "todo_later"
    assert r.json()["sort_index"] == 2.0


def test_a_section_move_into_an_empty_section_starts_at_zero(super_client, todo_game):
    _todo(super_client, todo_game, "todo_now", "x")
    moving = _todo(super_client, todo_game, "todo_now", "y")
    r = super_client.patch(
        f"/api/notes/{moving['system_id']}", json={"section": "todo_maybe"}
    )
    assert r.status_code == 200, r.text
    assert r.json()["sort_index"] == 0.0


def test_a_section_move_keeps_a_sort_index_it_was_sent(super_client, todo_game):
    _todo(super_client, todo_game, "todo_later", "a")
    moving = _todo(super_client, todo_game, "todo_now", "y")
    r = super_client.patch(
        f"/api/notes/{moving['system_id']}",
        json={"section": "todo_later", "sort_index": 7.0},
    )
    assert r.status_code == 200, r.text
    assert r.json()["sort_index"] == 7.0


def test_an_edit_that_keeps_the_section_keeps_the_sort_index(super_client, todo_game):
    first = _todo(super_client, todo_game, "todo_now", "x")
    _todo(super_client, todo_game, "todo_now", "y")
    r = super_client.patch(
        f"/api/notes/{first['system_id']}",
        json={"section": "todo_now", "content": "x2"},
    )
    assert r.status_code == 200, r.text
    assert r.json()["sort_index"] == 0.0


def test_sections_endpoint_serves_move_targets(client):
    sections = {
        s["key"]: s
        for s in client.get("/api/notes/sections", params={"owner_type": "game"}).json()
    }
    assert sections["todo_now"]["move_targets"] == [
        {"key": "todo_next", "label": "接下來 To do next"},
        {"key": "todo_later", "label": "未來 To do in the future"},
        {"key": "todo_maybe", "label": "可能 Might do"},
    ]
    assert sections["saves"]["move_targets"] == []
