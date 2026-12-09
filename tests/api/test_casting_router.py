"""
The casting router.

Fixtures `anime` and `character` live in tests/api/conftest.py, shared with
test_character_router.py. `hidden_anime`/`nsfw_label` are imported from
conftest.py, matching the pattern the rest of tests/api/ already
uses for that fixture.
"""

import uuid

import pytest

from app import models
from tests.api.conftest import hidden_anime, nsfw_label  # noqa: F401


@pytest.fixture
def manga(db_session, sample_franchise):
    m = models.Manga(
        system_id=uuid.uuid4(),
        franchise_id=sample_franchise.system_id,
        manga_name_en="Test Manga",
    )
    db_session.add(m)
    db_session.commit()
    return m


@pytest.fixture
def person(db_session):
    p = models.Person(system_id=uuid.uuid4(), name_jp="花澤香菜")
    db_session.add(p)
    db_session.commit()
    return p


@pytest.fixture
def movie(db_session, sample_franchise):
    """A real, castable-media_type-but-not-a-casting-type entry: movie is a
    known key in MEDIA_TABLES, but not one of CASTING_MEDIA_TYPES."""
    m = models.Movies(
        system_id=uuid.uuid4(),
        franchise_id=sample_franchise.system_id,
        movie_name_en="Test Movie",
    )
    db_session.add(m)
    db_session.commit()
    return m


def test_get_returns_an_empty_cast_for_a_bare_anime(client, anime):
    r = client.get(f"/api/casting/anime/{anime.system_id}")
    assert r.status_code == 200
    assert r.json()["cast"] == []


def test_put_replaces_the_whole_cast(owner_client, anime, character, person):
    body = {"cast": [{
        "character_id": str(character.system_id),
        "voices": [{"person_id": str(person.system_id)}],
        "role": "Main",
        "position": 0,
    }]}
    assert owner_client.put(f"/api/casting/anime/{anime.system_id}", json=body).status_code == 200

    rows = owner_client.get(f"/api/casting/anime/{anime.system_id}").json()["cast"]
    assert len(rows) == 1
    assert rows[0]["character_name"] == character.display_name
    assert [v["person_name"] for v in rows[0]["voices"]] == [person.display_name]

    assert owner_client.put(
        f"/api/casting/anime/{anime.system_id}", json={"cast": []}
    ).status_code == 200
    assert owner_client.get(f"/api/casting/anime/{anime.system_id}").json()["cast"] == []


def test_cast_is_ordered_by_position(owner_client, anime, character, second_character):
    body = {"cast": [
        {"character_id": str(second_character.system_id), "position": 1},
        {"character_id": str(character.system_id), "position": 0},
    ]}
    owner_client.put(f"/api/casting/anime/{anime.system_id}", json=body)
    rows = owner_client.get(f"/api/casting/anime/{anime.system_id}").json()["cast"]
    assert [r["character_id"] for r in rows] == [
        str(character.system_id), str(second_character.system_id)
    ]


def test_a_seiyuu_on_a_manga_casting_is_rejected(owner_client, manga, character, person):
    """ck_casting_voice_scope, surfaced as a 422 rather than a 500."""
    body = {"cast": [{
        "character_id": str(character.system_id),
        "voices": [{"person_id": str(person.system_id)}],
    }]}
    r = owner_client.put(f"/api/casting/manga/{manga.system_id}", json=body)
    assert r.status_code == 422


def _stored_roles(db_session, anime):
    db_session.expire_all()
    return [
        c.role
        for c in db_session.query(models.CharacterCasting).filter_by(entry_id=anime.system_id)
    ]


@pytest.mark.parametrize("blank", ["", "   ", None])
def test_a_blank_or_null_role_saves_the_row_with_no_role(
    owner_client, db_session, anime, character, blank
):
    """
    The role is optional. A select's empty option arrives as "", which is
    neither None nor a CHARACTER_ROLES value - it used to refuse the whole
    cast. It is stored as NULL, exactly like an explicit null.
    """
    body = {"cast": [{"character_id": str(character.system_id), "role": blank}]}
    r = owner_client.put(f"/api/casting/anime/{anime.system_id}", json=body)
    assert r.status_code == 200, r.text
    assert _stored_roles(db_session, anime) == [None]


def test_an_unknown_role_is_still_a_422(owner_client, db_session, anime, character):
    """The mirror: blank is forgiven, a real word outside the vocabulary is not."""
    body = {"cast": [{"character_id": str(character.system_id), "role": "Nonsense"}]}
    r = owner_client.put(f"/api/casting/anime/{anime.system_id}", json=body)
    assert r.status_code == 422
    assert _stored_roles(db_session, anime) == []


def test_display_photo_falls_back_to_the_character_portrait(owner_client, anime, character):
    """
    The casting shows how she looks in THIS entry; absent that, her portrait.
    character.photo_file is a real, non-None value (see the conftest fixture)
    so this proves the fallback actually ran, not just that both sides
    happened to be None.
    """
    body = {"cast": [{"character_id": str(character.system_id)}]}
    owner_client.put(f"/api/casting/anime/{anime.system_id}", json=body)
    row = owner_client.get(f"/api/casting/anime/{anime.system_id}").json()["cast"][0]
    assert row["photo_file"] is None
    assert row["display_photo_file"] == character.photo_file
    assert row["display_photo_file"] is not None


def test_photo_prefers_the_casting_s_own_over_the_character_s(
    owner_client, anime, character
):
    """The override direction: a casting with its own photo_file wins, the
    character's portrait is only a fallback for when the casting has none."""
    body = {"cast": [{
        "character_id": str(character.system_id),
        "photo_file": "castings/ichika-this-anime.jpg",
    }]}
    owner_client.put(f"/api/casting/anime/{anime.system_id}", json=body)
    row = owner_client.get(f"/api/casting/anime/{anime.system_id}").json()["cast"][0]
    assert row["photo_file"] == "castings/ichika-this-anime.jpg"
    assert row["display_photo_file"] == "castings/ichika-this-anime.jpg"
    assert row["display_photo_file"] != character.photo_file


def test_omitted_positions_default_from_payload_order(
    owner_client, anime, character, second_character
):
    body = {"cast": [
        {"character_id": str(character.system_id)},
        {"character_id": str(second_character.system_id)},
    ]}
    owner_client.put(f"/api/casting/anime/{anime.system_id}", json=body)
    rows = owner_client.get(f"/api/casting/anime/{anime.system_id}").json()["cast"]
    assert [r["position"] for r in rows] == [0, 1]
    assert [r["character_id"] for r in rows] == [
        str(character.system_id), str(second_character.system_id)
    ]


def test_a_repeated_put_reusing_a_character_does_not_collide(
    owner_client, anime, character, second_character
):
    """
    replace_casting deletes then inserts; the same character_id appearing in
    both the old and the new payload must not collide with
    uq_character_casting (character_id, media_type, entry_id), and the final
    state must be exactly the second payload - no orphaned or duplicate rows.
    """
    first = {"cast": [
        {"character_id": str(character.system_id), "position": 0},
        {"character_id": str(second_character.system_id), "position": 1},
    ]}
    assert owner_client.put(
        f"/api/casting/anime/{anime.system_id}", json=first
    ).status_code == 200

    second = {"cast": [
        {"character_id": str(character.system_id), "position": 0},
    ]}
    r = owner_client.put(f"/api/casting/anime/{anime.system_id}", json=second)
    assert r.status_code == 200

    rows = owner_client.get(f"/api/casting/anime/{anime.system_id}").json()["cast"]
    assert [r["character_id"] for r in rows] == [str(character.system_id)]


def test_an_unknown_media_type_is_a_400(client, anime):
    assert client.get(f"/api/casting/nonsense/{anime.system_id}").status_code == 400


def test_a_known_but_non_castable_media_type_is_a_422(owner_client, movie):
    """
    "movie" is a real key in MEDIA_TABLES - the entry resolves fine - but it
    is not one of the four castable media types, so this is well-formed but
    inapplicable: 422, not a 400 (that is reserved for a genuinely unknown
    key like "nonsense") and not a 404 (the entry does exist).
    """
    r = owner_client.put(
        f"/api/casting/movie/{movie.system_id}",
        json={"cast": [{"character_id": str(uuid.uuid4())}]},
    )
    assert r.status_code == 422


def test_a_hidden_entry_answers_404(client, hidden_anime):
    """
    A cast names the people on an entry, and a 200 confirms it exists, so a
    hidden entry has to answer exactly as an absent one does.
    """
    assert client.get(f"/api/casting/anime/{hidden_anime.system_id}").status_code == 404


def test_guest_cannot_replace_a_cast(client, anime):
    assert client.put(f"/api/casting/anime/{anime.system_id}", json={"cast": []}).status_code == 401


def test_a_repeated_character_id_in_one_payload_is_a_422(owner_client, anime, character):
    """
    A payload naming the same character twice would collide with
    uq_character_casting (character_id, media_type, entry_id) - CastEditor
    currently lets an admin add the same character on two rows, so this is
    an ordinary mistake, not a malicious payload, and must be rejected in
    Python with a message naming the duplicate, not a generic 500.
    """
    body = {"cast": [
        {"character_id": str(character.system_id), "position": 0},
        {"character_id": str(character.system_id), "position": 1},
    ]}
    r = owner_client.put(f"/api/casting/anime/{anime.system_id}", json=body)
    assert r.status_code == 422
    assert str(character.system_id) in r.json()["detail"]


def test_an_unknown_character_id_is_a_422(owner_client, anime):
    """A character_id with no matching row would otherwise reach the
    database and raise a raw FK violation (a 500)."""
    unknown_id = uuid.uuid4()
    body = {"cast": [{"character_id": str(unknown_id)}]}
    r = owner_client.put(f"/api/casting/anime/{anime.system_id}", json=body)
    assert r.status_code == 422
    assert str(unknown_id) in r.json()["detail"]


def test_an_unknown_person_id_is_a_422(owner_client, anime, character):
    """A person_id with no matching row would otherwise reach the database
    and raise a raw FK violation (a 500)."""
    unknown_id = uuid.uuid4()
    body = {"cast": [{
        "character_id": str(character.system_id),
        "voices": [{"person_id": str(unknown_id)}],
    }]}
    r = owner_client.put(f"/api/casting/anime/{anime.system_id}", json=body)
    assert r.status_code == 422
    assert str(unknown_id) in r.json()["detail"]


def test_a_hentai_is_cast_with_its_seiyuu(owner_client, character, person, franchise_for):
    """Hentai is animated, so it is cast the way anime is. The mirror is
    test_a_seiyuu_on_a_manga_casting_is_rejected: the same payload on a
    type with no voice acting is a 422."""
    created = owner_client.post("/api/hentai/", json={
        "hentai_name_cn": "Cast Hentai",
        "franchise_id": str(franchise_for("hentai").system_id),
    })
    assert created.status_code == 201, created.text
    entry_id = created.json()["system_id"]

    body = {"cast": [{
        "character_id": str(character.system_id),
        "voices": [{"person_id": str(person.system_id)}],
        "role": "Main",
    }]}
    r = owner_client.put(f"/api/casting/hentai/{entry_id}", json=body)
    assert r.status_code == 200, r.text

    rows = owner_client.get(f"/api/casting/hentai/{entry_id}").json()["cast"]
    assert len(rows) == 1
    assert rows[0]["character_name"] == character.display_name
    assert [v["person_name"] for v in rows[0]["voices"]] == [person.display_name]


def test_a_game_is_cast_with_its_seiyuu(owner_client, character, person, franchise_for):
    """Games are voiced, so they are cast the way anime is. The mirror is
    test_a_seiyuu_on_a_manga_casting_is_rejected."""
    created = owner_client.post("/api/game/", json={
        "game_name_cn": "Cast Game",
        "franchise_id": str(franchise_for("game").system_id),
    })
    assert created.status_code in (200, 201), created.text
    entry_id = created.json()["system_id"]

    body = {"cast": [{
        "character_id": str(character.system_id),
        "voices": [{"person_id": str(person.system_id)}],
        "role": "Main",
    }]}
    r = owner_client.put(f"/api/casting/game/{entry_id}", json=body)
    assert r.status_code == 200, r.text

    rows = owner_client.get(f"/api/casting/game/{entry_id}").json()["cast"]
    assert len(rows) == 1
    assert rows[0]["character_name"] == character.display_name
    assert [v["person_name"] for v in rows[0]["voices"]] == [person.display_name]


def test_an_h_game_is_still_not_cast(owner_client, character, franchise_for):
    """Only game gained a cast; h-game did not."""
    created = owner_client.post("/api/h-game/", json={
        "h_game_name_cn": "Uncast H-Game",
        "franchise_id": str(franchise_for("h-game").system_id),
    })
    assert created.status_code in (200, 201), created.text
    body = {"cast": [{"character_id": str(character.system_id)}]}
    r = owner_client.put(f"/api/casting/h-game/{created.json()['system_id']}", json=body)
    assert r.status_code in (400, 404, 422), r.text


def _put_role(owner_client, anime, character, role):
    body = {"cast": [{"character_id": str(character.system_id), "role": role}]}
    return owner_client.put(f"/api/casting/anime/{anime.system_id}", json=body)


def test_a_cast_save_fills_a_role_less_character_s_role(
    owner_client, db_session, anime, character
):
    assert character.role is None
    assert _put_role(owner_client, anime, character, "Core").status_code == 200

    db_session.refresh(character)
    assert character.role == "Core"


def test_a_cast_save_never_overwrites_the_character_s_own_role(
    owner_client, db_session, anime, character
):
    # The casting names a role, so the fill had something to write: a green
    # here means the held role refused it, not that nothing was offered.
    character.role = "Other"
    db_session.flush()
    assert _put_role(owner_client, anime, character, "Main").status_code == 200

    db_session.refresh(character)
    assert character.role == "Other"


def test_a_casting_with_no_role_leaves_the_character_without_one(
    owner_client, db_session, anime, character
):
    assert _put_role(owner_client, anime, character, None).status_code == 200

    db_session.refresh(character)
    assert character.role is None


def test_calculate_fills_from_the_highest_ranked_casting_role(
    db_session, anime, manga, character, second_character
):
    from app.services.calculation import run_sync_cast

    # Written straight to the table, as a Pull writes them - no cast save ran.
    second_character.role = "Other"
    for entry_type, entry, role in (
        ("anime", anime, "Supporting"),
        ("manga", manga, "Main"),
    ):
        for who in (character, second_character):
            db_session.add(models.CharacterCasting(
                character_id=who.system_id,
                media_type=entry_type,
                entry_id=entry.system_id,
                role=role,
            ))
    db_session.flush()

    run_sync_cast(db_session)

    db_session.refresh(character)
    db_session.refresh(second_character)
    assert character.role == "Main"
    assert second_character.role == "Other"
