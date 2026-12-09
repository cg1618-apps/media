"""
API integration tests for the music group: the per-list rows
(`music_status`), the one song-row shape every list shares, and 彩蛋's URL
links.

The rows are catalogue; every status on them - a song's, a list's - is each
viewer's own note mark (test_note_marks.py), so a catalogue write carrying
one stores none.

Requires PostgreSQL (the run's own database). See tests/api/conftest.py.
"""

import uuid

import pytest

from app import models


@pytest.fixture(autouse=True)
def _features(features_follow_personal_notes):
    """See conftest.features_follow_personal_notes."""

SONG_SECTIONS = ("op", "ed", "insert_songs", "ost")


def _owner(sample_anime):
    return {"owner_type": "anime", "owner_id": str(sample_anime.system_id)}


def _status_row(sample_anime, kind="op", status="Not Done"):
    return {**_owner(sample_anime), "section": "music_status", "kind": kind, "status": status}


def _rows(db_session, anime, section):
    return (
        db_session.query(models.Note)
        .filter(models.Note.media_id == anime.system_id, models.Note.section == section)
        .order_by(models.Note.sort_index)
        .all()
    )


# --- /sections --------------------------------------------------------------


def test_sections_describe_the_status_bar_and_the_song_rows(user_client):
    # A member holds the music status feature (the stub: an account with
    # self.personal_notes), so the statuses are listed.
    r = user_client.get("/api/notes/sections", params={"owner_type": "anime"})
    assert r.status_code == 200
    by_key = {s["key"]: s for s in r.json()}

    status = by_key["music_status"]
    assert status["hidden"] is True
    assert status["one_per_kind"] is True
    assert status["kinds"] == list(SONG_SECTIONS)
    assert status["default_status"] == "Not Done"

    for key in SONG_SECTIONS:
        song = by_key[key]
        assert song["shape"] == "music_track"
        assert song["hidden"] is False
        assert song["link_text_category"] == "Song Source"
        assert song["type_status_section"] == "music_status"
        assert song["type_statuses"] == [
            "All Done", "Done", "Need", "Pending", "No Full Version", "Not Done",
        ]
        assert song["type_status_default"] == "Not Done"
        assert song["singleton"] is False
    assert by_key["op"]["kind_category"] == "Song Type"
    assert by_key["ost"]["kind_category"] is None
    assert by_key["op"]["personal_status"] is True
    assert by_key["op"]["status_granted"] == "music_status"

    egg = by_key["easter_eggs"]
    assert egg["group"] == "analysis_group"
    assert egg["shape"] == "text_links"
    assert egg["fields"] == []


def test_a_visitor_is_listed_no_music_status(client):
    """The mirror: without the feature the statuses are absent, the rows are
    not."""
    by_key = {
        s["key"]: s
        for s in client.get("/api/notes/sections", params={"owner_type": "anime"}).json()
    }
    assert by_key["music_status"]["default_status"] is None
    for key in SONG_SECTIONS:
        assert by_key[key]["statuses"] == []
        assert by_key[key]["type_status_section"] is None


# --- music_status -----------------------------------------------------------


def test_admin_writes_a_list_row_and_its_status_is_not_stored(
    owner_client, db_session, sample_anime, owner_user
):
    r = owner_client.post("/api/notes", json=_status_row(sample_anime))
    assert r.status_code == 201, r.text
    assert r.json()["author_id"] == str(owner_user.id)

    r = owner_client.patch(
        f"/api/notes/{r.json()['system_id']}", json={"status": "All Done"}
    )
    assert r.status_code == 200, r.text
    db_session.expire_all()
    (row,) = _rows(db_session, sample_anime, "music_status")
    assert row.status is None


def test_a_second_status_for_the_same_list_is_refused(owner_client, sample_anime):
    assert owner_client.post("/api/notes", json=_status_row(sample_anime)).status_code == 201
    r = owner_client.post(
        "/api/notes", json=_status_row(sample_anime, status="Done")
    )
    assert r.status_code == 422
    assert "already has" in r.text


def test_each_list_holds_its_own_status(owner_client, db_session, sample_anime):
    # The mirror of the refusal above, over the same owner: a status per list
    # is four rows, so only a SECOND row for one list is refused.
    for kind in SONG_SECTIONS:
        r = owner_client.post("/api/notes", json=_status_row(sample_anime, kind=kind))
        assert r.status_code == 201, r.text
    assert {n.kind for n in _rows(db_session, sample_anime, "music_status")} == set(
        SONG_SECTIONS
    )


def test_moving_a_status_onto_a_taken_list_is_refused(owner_client, sample_anime):
    owner_client.post("/api/notes", json=_status_row(sample_anime, kind="op"))
    ed = owner_client.post(
        "/api/notes", json=_status_row(sample_anime, kind="ed")
    ).json()
    r = owner_client.patch(f"/api/notes/{ed['system_id']}", json={"kind": "op"})
    assert r.status_code == 422
    # Patching a row onto its own kind is not a conflict with itself.
    r = owner_client.patch(
        f"/api/notes/{ed['system_id']}", json={"kind": "ed", "status": "Need"}
    )
    assert r.status_code == 200, r.text


def test_a_song_and_a_list_can_have_no_full_version(user_client, db_session,
                                                    sample_anime, owner_user):
    # An OP whose full-length version was never released: the song cannot
    # reach Done, and neither can its list. Both are the viewer's marks.
    song = models.Note(author_id=owner_user.id, media_id=sample_anime.system_id,
                       section="op", title="TV Size")
    listed = models.Note(author_id=owner_user.id, media_id=sample_anime.system_id,
                         section="music_status", kind="op")
    db_session.add_all([song, listed])
    db_session.flush()
    for note in (song, listed):
        r = user_client.put(f"/api/notes/{note.system_id}/mark",
                            json={"values": {"status": "No Full Version"}})
        assert r.status_code == 200, r.text
        assert r.json()["status"] == "No Full Version"


def test_a_list_status_outside_the_vocabulary_is_refused(
    user_client, db_session, sample_anime, owner_user
):
    listed = models.Note(author_id=owner_user.id, media_id=sample_anime.system_id,
                         section="music_status", kind="op")
    db_session.add(listed)
    db_session.flush()
    r = user_client.put(f"/api/notes/{listed.system_id}/mark",
                        json={"values": {"status": "Someday"}})
    assert r.status_code == 422
    # The mirror: a status in the list-level vocabulary lands.
    r = user_client.put(f"/api/notes/{listed.system_id}/mark",
                        json={"values": {"status": "All Done"}})
    assert r.status_code == 200, r.text


def test_a_logged_out_visitor_cannot_write_a_list_status(client, sample_anime):
    r = client.post("/api/notes", json=_status_row(sample_anime))
    assert r.status_code == 401


def test_the_database_refuses_a_second_status_for_one_list(
    db_session, sample_anime, owner_user
):
    from sqlalchemy.exc import IntegrityError

    for status in ("Need", "Done"):
        db_session.add(
            models.Note(
                author_id=owner_user.id,
                media_id=sample_anime.system_id,
                section="music_status",
                kind="ost",
                status=status,
            )
        )
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


# --- seeded on create ---------------------------------------------------------


def test_creating_an_anime_seeds_a_row_per_list(
    owner_client, db_session, owner_user, sample_franchise
):
    r = owner_client.post(
        "/api/anime/",
        json={"anime_name_en": "Frieren", "franchise_id": str(sample_franchise.system_id)},
    )
    assert r.status_code == 201, r.text
    anime_id = uuid.UUID(r.json()["system_id"])

    rows = (
        db_session.query(models.Note)
        .filter(models.Note.media_id == anime_id, models.Note.section == "music_status")
        .order_by(models.Note.sort_index)
        .all()
    )
    # One row per list and no status: how far a list has got is each
    # viewer's own, and an unmarked viewer reads the default, "Not Done".
    assert [(n.kind, n.status) for n in rows] == [
        (kind, None) for kind in SONG_SECTIONS
    ]
    assert {n.author_id for n in rows} == {owner_user.id}


def test_updating_an_anime_does_not_seed_again(owner_client, db_session, sample_franchise):
    created = owner_client.post(
        "/api/anime/",
        json={"anime_name_en": "Frieren", "franchise_id": str(sample_franchise.system_id)},
    ).json()
    r = owner_client.put(
        f"/api/anime/{created['system_id']}",
        json={"anime_name_en": "Frieren", "franchise_id": created["franchise_id"]},
    )
    assert r.status_code == 200, r.text
    count = (
        db_session.query(models.Note)
        .filter(
            models.Note.media_id == uuid.UUID(created["system_id"]),
            models.Note.section == "music_status",
        )
        .count()
    )
    assert count == len(SONG_SECTIONS)


def test_creating_another_type_seeds_nothing(owner_client, db_session, franchise_for):
    r = owner_client.post(
        "/api/anime-movie/",
        json={
            "anime_movie_name_en": "Your Name",
            "franchise_id": str(franchise_for("anime-movie").system_id),
        },
    )
    assert r.status_code == 201, r.text
    assert (
        db_session.query(models.Note)
        .filter(models.Note.media_id == uuid.UUID(r.json()["system_id"]))
        .count()
        == 0
    )


# --- song rows ----------------------------------------------------------------


@pytest.mark.parametrize("section", SONG_SECTIONS)
def test_a_song_round_trips_its_link_pairs_and_episode(owner_client, sample_anime, section):
    body = {
        **_owner(sample_anime),
        "section": section,
        "title": "紅蓮華",
        "status": "Need",
        "locator": "ep 1",
        "links": [
            {"text": "YouTube", "url": "https://youtu.be/a"},
            {"text": None, "url": "https://b.example"},
        ],
    }
    r = owner_client.post("/api/notes", json=body)
    assert r.status_code == 201, r.text
    assert r.json()["links"] == body["links"]
    assert r.json()["locator"] == "ep 1"

    r = owner_client.patch(
        f"/api/notes/{r.json()['system_id']}", json={"status": "Done"}
    )
    assert r.status_code == 200, r.text
    assert r.json()["links"] == body["links"]


def test_an_op_takes_a_song_type_outside_the_suggestions(owner_client, sample_anime):
    r = owner_client.post(
        "/api/notes",
        json={**_owner(sample_anime), "section": "op", "kind": "TV size", "title": "x"},
    )
    assert r.status_code == 201, r.text
    assert r.json()["kind"] == "TV size"


def test_a_song_stores_a_bare_url_as_an_untitled_pair(owner_client, sample_anime):
    r = owner_client.post(
        "/api/notes",
        json={**_owner(sample_anime), "section": "op", "links": ["https://a.example"]},
    )
    assert r.status_code == 201, r.text
    assert r.json()["links"] == [{"text": None, "url": "https://a.example"}]


def test_a_song_link_without_a_url_is_refused(owner_client, sample_anime):
    r = owner_client.post(
        "/api/notes",
        json={
            **_owner(sample_anime),
            "section": "op",
            "links": [{"text": "YouTube", "url": " "}],
        },
    )
    assert r.status_code == 422


def test_an_anime_holds_several_ost_songs(owner_client, db_session, sample_anime):
    # OST was a singleton; now it is a list like OP and ED.
    for title in ("Opening Theme", "Battle Theme"):
        r = owner_client.post(
            "/api/notes",
            json={**_owner(sample_anime), "section": "ost", "title": title},
        )
        assert r.status_code == 201, r.text
    assert [n.title for n in _rows(db_session, sample_anime, "ost")] == [
        "Opening Theme",
        "Battle Theme",
    ]


def test_an_easter_egg_round_trips(owner_client, sample_anime):
    body = {
        **_owner(sample_anime),
        "section": "easter_eggs",
        "locator": "ep 3",
        "content": "The poster is the ep 12 villain.",
        "links": [
            {"text": "Bilibili", "url": "https://b23.tv/x"},
            {"text": None, "url": "https://youtu.be/y"},
        ],
    }
    r = owner_client.post("/api/notes", json=body)
    assert r.status_code == 201, r.text
    assert r.json()["links"] == body["links"]
    assert r.json()["locator"] == "ep 3"
