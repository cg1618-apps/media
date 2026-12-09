"""
A character's MAL link, the fill it drives - on save and as the Character
Fill pipeline - and building a cast from MAL.

Tenrai and the picture download are patched at the names the code under test
imports them by, so these exercise the real router -> autofill and router ->
mal_cast wiring without a network call. The payloads are trimmed real Tenrai
v1 responses (/characters/11/full, /anime/5114/characters).

Requires PostgreSQL (the run's own database). See tests/api/conftest.py.
"""

import uuid

import pytest

from app import models
from app.main import app
from app.services.domain import autofill as autofill_module
from app.services.domain import cast_save as cast_save_module
from app.services.domain import mal_cast as mal_cast_module
from app.services.domain.checking import has_missing_values_character
from app.services.pipelines import runner as runner_module
from app.services.pipelines.specs import FILL_ALL, PIPELINES, REPLACE_ALL
from app.utils.formatter import parse_character_from_sheet
from app.utils.tenrai_utils import map_tenrai_cast, map_tenrai_to_character_data
from app.utils.utils import extract_mal_id_character

EDWARD_LINK = "https://myanimelist.net/character/11/Edward_Elric"

EDWARD = {
    "mal_id": 11,
    "url": EDWARD_LINK,
    "images": {"jpg": {"image_url": "https://cdn.myanimelist.net/images/characters/9/72533.jpg"}},
    "name": "Elric, Edward",
    "name_kanji": "エドワード・エルリック",
    "nicknames": ["Ed", "Fullmetal Alchemist"],
    "about": "Age: 15-16",
}

FMA_LINK = "https://myanimelist.net/anime/5114/Fullmetal_Alchemist__Brotherhood"


def _cast_item(char_id, name, role, voices):
    return {
        "character": {
            "mal_id": char_id,
            "url": f"https://myanimelist.net/character/{char_id}/x",
            "images": {"jpg": {"image_url": f"https://cdn.example/{char_id}.jpg"}},
            "name": name,
        },
        "role": role,
        "voice_actors": [
            {
                "person": {
                    "mal_id": pid,
                    "url": f"https://myanimelist.net/people/{pid}/x",
                    "name": pname,
                },
                "language": language,
            }
            for pid, pname, language in voices
        ],
    }


FMA_CAST = [
    _cast_item(11, "Elric, Edward", "Main", [
        (84, "Park, Romi", "Japanese"),
        (1, "Mignogna, Vic", "English"),
    ]),
    _cast_item(12, "Elric, Alphonse", "Main", [(8, "Kugimiya, Rie", "Japanese")]),
    _cast_item(13, "Mustang, Roy", "Supporting", [(89, "Miki, Shinichiro", "Japanese")]),
]


@pytest.fixture
def downloaded(monkeypatch):
    """Records every (url, system_id) downloaded, writing no file."""
    calls = []

    def fake_download(url, owner_type, system_id):
        calls.append((url, system_id))
        return f"{owner_type}/{system_id}.jpg"

    monkeypatch.setattr(autofill_module, "download_cover_image", fake_download)
    monkeypatch.setattr(cast_save_module, "download_cover_image", fake_download)
    return calls


@pytest.fixture
def no_downloads(downloaded):
    return downloaded


@pytest.fixture
def character_calls(monkeypatch, no_downloads):
    calls = []

    def fake_fetch(mal_id):
        calls.append(mal_id)
        return EDWARD

    monkeypatch.setattr(autofill_module, "fetch_tenrai_character_data", fake_fetch)

    async def no_pause(_seconds):
        return None

    monkeypatch.setattr(runner_module.asyncio, "sleep", no_pause)
    return calls


@pytest.fixture
def cast_calls(monkeypatch, no_downloads):
    calls = []

    def fake_fetch(resource, mal_id):
        calls.append((resource, mal_id))
        return FMA_CAST

    monkeypatch.setattr(mal_cast_module, "fetch_tenrai_cast", fake_fetch)
    return calls


# --- the link and the mapping -------------------------------------------------


def test_the_character_id_is_extracted_from_a_link():
    assert extract_mal_id_character(EDWARD_LINK) == 11
    assert extract_mal_id_character("https://myanimelist.net/people/11/x") is None
    assert extract_mal_id_character(None) is None


def test_mapping_the_character_record():
    assert map_tenrai_to_character_data(EDWARD) == {
        "photo_url": "https://cdn.myanimelist.net/images/characters/9/72533.jpg",
        "mal_link": EDWARD_LINK,
        "name_en": "Edward Elric",
        "name_jp": "エドワード・エルリック",
        "name_alt": "Ed, Fullmetal Alchemist",
    }


@pytest.mark.parametrize(
    "kanji",
    ["安曇 美姫", " 安曇　美姫 ", "安曇  美姫"],
    ids=["ascii-space", "ideographic-space", "double-space"],
)
def test_the_kanji_name_is_stored_without_spaces(kanji):
    assert map_tenrai_to_character_data({"name_kanji": kanji})["name_jp"] == "安曇美姫"


def test_a_blank_kanji_name_is_no_name():
    assert map_tenrai_to_character_data({"name_kanji": " 　"})["name_jp"] is None


def test_mapping_a_cast_keeps_only_japanese_voices():
    rows = map_tenrai_cast(FMA_CAST)
    assert [r["name_en"] for r in rows] == ["Edward Elric", "Alphonse Elric", "Roy Mustang"]
    assert rows[0]["name_mal"] == "Elric, Edward"
    assert [r["role"] for r in rows] == ["Main", "Main", "Other"]
    assert [v["name_en"] for v in rows[0]["voices"]] == ["Romi Park"]


def test_the_sheet_carries_the_mal_columns():
    parsed = parse_character_from_sheet({"name_en": "Ed", "mal_id": "11", "mal_link": EDWARD_LINK})
    assert parsed["mal_id"] == 11
    assert parsed["mal_link"] == EDWARD_LINK


# --- the character router -----------------------------------------------------


def test_create_with_a_link_derives_the_id_and_fetches_nothing(
    owner_client, character_calls
):
    r = owner_client.post(
        "/api/character/", json={"name_en": "Ed", "mal_link": EDWARD_LINK}
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert character_calls == []
    assert body["mal_id"] == 11
    assert body["name_jp"] is None


def test_autofill_after_the_create_fills_the_blank_columns(owner_client, character_calls):
    """The mirror: the Add page's Autofill, after the save."""
    created = owner_client.post(
        "/api/character/", json={"name_en": "Ed", "mal_link": EDWARD_LINK}
    ).json()
    body = owner_client.post(f"/api/character/{created['system_id']}/autofill").json()
    assert character_calls == [11]
    assert body["mal_id"] == 11
    # The typed name wins; only blanks are filled.
    assert body["name_en"] == "Ed"
    assert body["name_jp"] == "エドワード・エルリック"
    assert body["name_alt"] == "Ed, Fullmetal Alchemist"
    assert body["photo_file"] == f"character/{body['system_id']}.jpg"


def test_update_adding_a_link_saves_it_and_fetches_nothing(owner_client, character_calls):
    """Modify's Save; Save & Replace is the save, then POST /autofill."""
    created = owner_client.post("/api/character/", json={"name_en": "Ed"}).json()
    assert character_calls == []
    body = owner_client.put(
        f"/api/character/{created['system_id']}",
        json={"name_en": "Ed", "mal_link": EDWARD_LINK},
    ).json()
    assert body["mal_id"] == 11
    assert character_calls == []
    assert body["name_jp"] is None

    filled = owner_client.post(f"/api/character/{created['system_id']}/autofill").json()
    assert character_calls == [11]
    assert filled["name_jp"] == "エドワード・エルリック"
    assert filled["autofill_warnings"] == []


def test_patch_derives_the_id_without_fetching(owner_client, character_calls):
    created = owner_client.post("/api/character/", json={"name_en": "Ed"}).json()
    r = owner_client.patch(
        f"/api/character/{created['system_id']}", json={"mal_link": EDWARD_LINK}
    )
    assert r.status_code == 200, r.text
    assert r.json()["mal_id"] == 11
    assert character_calls == []


# --- the Character Fill pipeline ----------------------------------------------


def _character(db_session, **columns):
    character = models.Character(system_id=uuid.uuid4(), **columns)
    db_session.add(character)
    db_session.flush()
    return character


def _routes():
    return {(m, r.path) for r in app.routes for m in getattr(r, "methods", ())}


def test_the_fill_route_exists_and_replace_does_not():
    r = _routes()
    assert ("POST", "/api/data-control/fill/character") in r
    assert ("POST", "/api/data-control/replace/character") not in r


def test_character_joins_fill_all_but_not_replace_all():
    assert PIPELINES["character"] in FILL_ALL
    assert PIPELINES["character"] not in REPLACE_ALL


def test_a_character_with_a_mal_id_and_gaps_is_eligible(db_session):
    character = _character(db_session, name_en="Ed", mal_id=11)
    assert PIPELINES["character"].fill_eligible(db_session, character) is True


def test_a_character_without_a_mal_id_is_refused(db_session):
    """
    The row has gaps - the mirror assertion proves it - so only the missing
    mal_id can be what refuses.
    """
    character = _character(db_session, name_en="Ed")
    assert has_missing_values_character(character) is True
    assert PIPELINES["character"].fill_eligible(db_session, character) is False


def test_a_character_missing_only_the_alt_name_is_not_eligible(db_session):
    """name_alt is not checked: a blank one alone is no gap."""
    character = _character(
        db_session,
        name_en="Edward Elric",
        name_jp="エドワード・エルリック",
        photo_file="c.jpg",
        mal_link=EDWARD_LINK,
        mal_id=11,
    )
    assert has_missing_values_character(character) is False
    assert PIPELINES["character"].fill_eligible(db_session, character) is False


def test_a_filled_character_is_no_longer_eligible(db_session):
    """name_cn is left blank: MAL has no Chinese name, so it is no gap."""
    character = _character(
        db_session,
        name_en="Edward Elric",
        name_jp="エドワード・エルリック",
        name_alt="Ed",
        photo_file="c.jpg",
        mal_link=EDWARD_LINK,
        mal_id=11,
    )
    assert PIPELINES["character"].fill_eligible(db_session, character) is False


def test_the_pipeline_fills_linked_characters_only(owner_client, db_session, character_calls):
    linked = _character(db_session, name_en="Ed", mal_link=EDWARD_LINK)
    unlinked = _character(db_session, name_en="Al")
    db_session.commit()
    linked_id, unlinked_id = linked.system_id, unlinked.system_id

    response = owner_client.post("/api/data-control/fill/character")
    assert response.status_code == 200
    assert "success" in response.text

    db_session.expire_all()
    filled = db_session.get(models.Character, linked_id)
    # The id is derived from the link by the run itself, then filled.
    assert filled.mal_id == 11
    assert filled.name_en == "Ed"
    assert filled.name_jp == "エドワード・エルリック"
    assert filled.photo_file == f"character/{linked_id}.jpg"
    untouched = db_session.get(models.Character, unlinked_id)
    assert untouched.name_jp is None
    assert character_calls == [11]


# --- building a cast from MAL -------------------------------------------------


def _import(client, media_type="anime", link=FMA_LINK):
    return client.post("/api/casting/mal", json={"media_type": media_type, "mal_link": link})


def test_a_mal_cast_marks_what_is_missing_and_creates_nothing(
    owner_client, db_session, cast_calls, downloaded
):
    # Edward already exists, linked to MAL; Rie Kugimiya exists by name only
    # and holds no seiyuu role yet, so her voice comes back new.
    edward = models.Character(system_id=uuid.uuid4(), name_en="Ed", mal_id=11)
    rie = models.Person(system_id=uuid.uuid4(), name_en="Rie Kugimiya")
    db_session.add_all([edward, rie])
    db_session.commit()
    characters_before = db_session.query(models.Character).count()
    people_before = db_session.query(models.Person).count()

    r = _import(owner_client)
    assert r.status_code == 200, r.text
    body = r.json()
    assert cast_calls == [("anime", 5114)]

    cast = body["cast"]
    assert [row["character_name"] for row in cast] == ["Ed", "Alphonse Elric", "Roy Mustang"]
    assert cast[0]["character_id"] == str(edward.system_id)
    assert cast[0].get("new_character") is None
    assert cast[1]["character_id"] is None
    assert cast[1]["new_character"]["key"] == "mal:12"
    assert cast[1]["new_character"]["mal_id"] == 12
    assert cast[1]["new_character"]["photo_url"] == "https://cdn.example/12.jpg"
    assert [row["role"] for row in cast] == ["Main", "Main", "Other"]
    assert [[v["person_name"] for v in row["voices"]] for row in cast] == [
        ["Romi Park"], ["Rie Kugimiya"], ["Shinichiro Miki"],
    ]
    assert cast[1]["voices"][0]["new_person"]["mal_id"] == 8
    assert body["new_characters"] == 2
    assert body["new_people"] == 3

    # Nothing written (P2): no character, person, role, cast row or download.
    db_session.expire_all()
    assert db_session.query(models.Character).count() == characters_before
    assert db_session.query(models.Person).count() == people_before
    assert db_session.get(models.Person, rie.system_id).roles == []
    assert db_session.query(models.CharacterCasting).count() == 0
    assert downloaded == []


def test_saving_an_imported_cast_creates_what_it_marked_new(
    owner_client, db_session, cast_calls, downloaded, anime
):
    """The cast save creates the marked characters and seiyuu: a voice whose
    name a person already holds is that person, given the seiyuu role; a new
    character's portrait is fetched after the save."""
    rie = models.Person(system_id=uuid.uuid4(), name_en="Rie Kugimiya")
    db_session.add(rie)
    db_session.commit()
    cast = _import(owner_client).json()["cast"]

    r = owner_client.put(f"/api/casting/anime/{anime.system_id}", json={"cast": cast})
    assert r.status_code == 200, r.text

    db_session.expire_all()
    alphonse = db_session.query(models.Character).filter_by(mal_id=12).one()
    assert alphonse.photo_file == f"character/{alphonse.system_id}.jpg"
    assert ("https://cdn.example/12.jpg", str(alphonse.system_id)) in downloaded
    rie = db_session.get(models.Person, rie.system_id)
    assert rie.mal_id == 8
    assert ("seiyuu", "anime") in {(role.role, role.scope) for role in rie.roles}
    assert db_session.query(models.CharacterCasting).filter_by(
        entry_id=anime.system_id
    ).count() == 3


def test_a_second_import_after_the_save_marks_nothing_new(
    owner_client, cast_calls, anime
):
    cast = _import(owner_client).json()["cast"]
    owner_client.put(f"/api/casting/anime/{anime.system_id}", json={"cast": cast})
    body = _import(owner_client).json()
    assert body["new_characters"] == 0
    assert body["new_people"] == 0


def test_a_main_only_import_marks_nothing_for_the_side_cast(
    owner_client, db_session, cast_calls
):
    # FMA_CAST holds a Supporting character with a seiyuu of his own, so the
    # filter has someone to leave out; the unfiltered import above takes him.
    r = owner_client.post(
        "/api/casting/mal",
        json={"media_type": "anime", "mal_link": FMA_LINK, "main_only": True},
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert [row["character_name"] for row in body["cast"]] == [
        "Edward Elric", "Alphonse Elric",
    ]
    assert [row["role"] for row in body["cast"]] == ["Main", "Main"]
    assert [row["position"] for row in body["cast"]] == [0, 1]
    assert body["new_characters"] == 2
    assert body["new_people"] == 2


def test_a_manga_cast_carries_no_voices(owner_client, cast_calls):
    body = _import(
        owner_client, "manga", "https://myanimelist.net/manga/25/Fullmetal_Alchemist"
    ).json()
    assert cast_calls == [("manga", 25)]
    assert all(row["voices"] == [] for row in body["cast"])
    assert body["new_people"] == 0


def test_a_link_of_the_wrong_kind_is_a_422(owner_client, cast_calls):
    assert _import(owner_client, "manga", FMA_LINK).status_code == 422
    assert cast_calls == []


def test_a_game_cast_cannot_be_imported_from_mal(owner_client, cast_calls):
    """A game is a voiced type, but MAL has no game records: an anime link
    on a game is refused, not read as the game's cast. The mirror - the same
    link on an anime - imports (the tests above)."""
    assert _import(owner_client, "game", FMA_LINK).status_code == 422
    assert cast_calls == []


def test_mal_answering_nothing_is_a_502(owner_client, monkeypatch, no_downloads):
    monkeypatch.setattr(mal_cast_module, "fetch_tenrai_cast", lambda resource, mal_id: None)
    assert _import(owner_client).status_code == 502


def test_a_guest_cannot_import(client, cast_calls):
    assert _import(client).status_code in (401, 403)
    assert cast_calls == []


# --- matching a hand-added character in this cast by name ---------------------
#
# Every test here holds a character with no mal_id whose name is one MAL
# lists: that is what gives the name match something to match, so a test that
# expects a NEW character proves the rule refused, not that nothing was there.


def _import_holding(client, *characters):
    return client.post(
        "/api/casting/mal",
        json={
            "media_type": "anime",
            "mal_link": FMA_LINK,
            "character_ids": [str(c.system_id) for c in characters],
        },
    )


def _character(db_session, **columns):
    character = models.Character(system_id=uuid.uuid4(), **columns)
    db_session.add(character)
    db_session.commit()
    return character


def test_a_held_character_without_a_mal_id_is_reused_by_name(
    owner_client, db_session, cast_calls
):
    edward = _character(db_session, name_en="Edward Elric")

    r = _import_holding(owner_client, edward)
    assert r.status_code == 200, r.text
    body = r.json()

    assert body["cast"][0]["character_id"] == str(edward.system_id)
    assert body["new_characters"] == 2  # Alphonse and Roy, not Edward
    # The import writes nothing, the MAL id included.
    db_session.expire_all()
    assert db_session.get(models.Character, edward.system_id).mal_id is None


@pytest.mark.parametrize(
    "columns",
    [
        {"name_en": "  edward   ELRIC "},
        {"name_en": "Ｅｄｗａｒｄ Ｅｌｒｉｃ"},
        {"name_en": "Elric, Edward"},
        {"name_en": "Elric Edward"},
        {"name_jp": "edward elric"},
        {"name_cn": "Edward Elric"},
        {"name_alt": "Fullmetal, Edward Elric"},
    ],
    ids=["case-and-spacing", "full-width", "mal-order", "family-first", "jp", "cn", "alt"],
)
def test_the_name_match_is_normalised_across_every_name_column(
    owner_client, db_session, cast_calls, columns
):
    edward = _character(db_session, **columns)
    body = _import_holding(owner_client, edward).json()
    assert body["cast"][0]["character_id"] == str(edward.system_id)


def test_a_name_match_outside_the_cast_still_creates_a_new_character(
    owner_client, db_session, cast_calls
):
    edward = _character(db_session, name_en="Edward Elric")

    body = _import_holding(owner_client).json()  # holds nothing

    assert body["cast"][0]["character_id"] != str(edward.system_id)
    assert body["new_characters"] == 3


def test_a_request_without_character_ids_matches_no_name(
    owner_client, db_session, cast_calls
):
    edward = _character(db_session, name_en="Edward Elric")

    body = _import(owner_client).json()

    assert body["cast"][0]["character_id"] != str(edward.system_id)
    assert body["new_characters"] == 3


def test_a_held_character_with_another_mal_id_is_not_matched_by_name(
    owner_client, db_session, cast_calls
):
    other = _character(db_session, name_en="Edward Elric", mal_id=999)

    body = _import_holding(owner_client, other).json()

    assert body["cast"][0]["character_id"] != str(other.system_id)
    assert body["new_characters"] == 3
    db_session.expire_all()
    assert db_session.get(models.Character, other.system_id).mal_id == 999


def test_two_held_characters_with_the_name_are_not_guessed_between(
    owner_client, db_session, cast_calls
):
    first = _character(db_session, name_en="Edward Elric")
    second = _character(db_session, name_jp="Edward Elric")

    body = _import_holding(owner_client, first, second).json()

    assert [row["character_name"] for row in body["cast"]] == [
        "Alphonse Elric", "Roy Mustang",
    ]
    assert body["new_characters"] == 2
    assert any("Edward Elric" in w for w in body["warnings"])


def test_a_mal_import_leaves_a_saved_credited_name_alone(
    owner_client, db_session, cast_calls, anime
):
    # Edward is already cast here under the name this entry gives him. The
    # import matches him on mal_id, so it has his row to clobber if it would.
    edward = models.Character(system_id=uuid.uuid4(), name_en="Ed", mal_id=11)
    db_session.add(edward)
    db_session.flush()
    casting = models.CharacterCasting(
        character_id=edward.system_id, media_type="anime",
        entry_id=anime.system_id, credited_name="Fullmetal",
    )
    db_session.add(casting)
    db_session.commit()

    r = _import_holding(owner_client, edward)
    assert r.status_code == 200, r.text
    ed_row = next(row for row in r.json()["cast"] if row["character_id"] == str(edward.system_id))
    # MAL knows no per-entry name, so its row offers none.
    assert ed_row.get("credited_name") is None

    db_session.expire_all()
    assert db_session.get(models.CharacterCasting, casting.system_id).credited_name == "Fullmetal"


# --- Modify's save asks the Fill's question first ------------------------------

def _complete_character():
    return {
        "name_en": "Edward Elric",
        "name_jp": "エドワード・エルリック",
        "name_alt": "Fullmetal",
        "photo_file": "character/mine.jpg",
        "mal_link": EDWARD_LINK,
    }


def test_put_does_not_fetch_a_character_with_nothing_to_fill(owner_client, character_calls):
    """has_missing_values_character, the Character Fill's own check."""
    created = owner_client.post("/api/character/", json={"name_en": "Ed"}).json()
    r = owner_client.put(
        f"/api/character/{created['system_id']}", json=_complete_character()
    )
    assert r.status_code == 200, r.text
    assert character_calls == []


def test_put_does_not_fetch_a_character_with_a_blank_column_either(owner_client, character_calls):
    created = owner_client.post("/api/character/", json={"name_en": "Ed"}).json()
    body = owner_client.put(
        f"/api/character/{created['system_id']}",
        json={**_complete_character(), "name_jp": None},
    ).json()
    assert character_calls == []
    assert body["name_jp"] is None


def test_the_character_autofill_button_reports_a_failed_fetch(
    owner_client, monkeypatch
):
    monkeypatch.setattr(autofill_module, "fetch_tenrai_character_data", lambda mal_id: None)
    created = owner_client.post(
        "/api/character/", json={"name_en": "Ed", "mal_link": EDWARD_LINK}
    ).json()
    r = owner_client.post(f"/api/character/{created['system_id']}/autofill")
    assert r.status_code == 200, r.text
    assert r.json()["autofill_warnings"] == ["MAL: fetch failed (unavailable)"]


def test_put_does_not_fetch_a_character_missing_only_the_alt_name(owner_client, character_calls):
    created = owner_client.post("/api/character/", json={"name_en": "Ed"}).json()
    r = owner_client.put(
        f"/api/character/{created['system_id']}",
        json={**_complete_character(), "name_alt": None},
    )
    assert r.status_code == 200, r.text
    assert character_calls == []
