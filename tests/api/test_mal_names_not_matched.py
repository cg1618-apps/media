"""
MAL names not matched (D2): the review of the studios and authors a MAL fetch
held instead of creating - the list, Link to existing and Create.

Requires PostgreSQL (the run's own database). See tests/api/conftest.py.
"""

import pytest

from app import models
from app.services.domain.credits import credit_names, replace_credits
from app.services.domain.mal_unmatched import (
    find_mal_names_not_matched,
    mal_names_not_matched_counts,
)

CHECK = "/api/data-control/check/mal-names-not-matched"
MADHOUSE_URL = "https://myanimelist.net/anime/producer/11/Madhouse"
OHBA_URL = "https://myanimelist.net/people/2619/Tsugumi_Ohba"


def _route(row, action):
    return f"/api/data-control/mal-names-not-matched/{row.system_id}/{action}"


def _hold(db, media_id, role="studio", kind="none", mal_name="Madhouse", mal_id=11,
          mal_link=MADHOUSE_URL, candidates=None):
    row = models.MalUnmatchedName(
        media_id=media_id, role=role, kind=kind, mal_name=mal_name, mal_id=mal_id,
        mal_link=mal_link,
        candidate_ids=[str(c.system_id) for c in candidates] if candidates else None,
    )
    db.add(row)
    db.flush()
    return row


@pytest.fixture
def manga(db_session, sample_franchise):
    entry = models.Manga(franchise_id=sample_franchise.system_id, manga_name_en="Death Note")
    db_session.add(entry)
    db_session.flush()
    return entry


@pytest.fixture
def hentai(db_session, sample_franchise):
    entry = models.Hentai(franchise_id=sample_franchise.system_id, hentai_name_en="Gated")
    db_session.add(entry)
    db_session.flush()
    return entry


# -------------------------------------------------------------------- list


def test_the_list_groups_none_found_and_several_found(owner_client, db_session, sample_anime):
    a = models.Studio(name_en="Madhouse")
    b = models.Studio(name_jp="Madhouse")
    db_session.add_all([a, b])
    db_session.flush()
    _hold(db_session, sample_anime.system_id, mal_name="Bones", mal_id=4)
    _hold(db_session, sample_anime.system_id, kind="several", candidates=[a, b])

    response = owner_client.get(CHECK)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["count"] == 2
    (none,) = body["none_found"]
    (several,) = body["several_found"]
    assert (none["mal_name"], none["mal_id"], none["role"], none["target"]) == (
        "Bones", 4, "studio", "studio",
    )
    assert none["media"]["system_id"] == str(sample_anime.system_id)
    assert none["media"]["media_type"] == "anime"
    assert none["candidates"] == []
    assert {c["system_id"] for c in several["candidates"]} == {
        str(a.system_id), str(b.system_id),
    }
    assert several["mal_link"] == MADHOUSE_URL


def test_the_counts_for_a_later_review(db_session, sample_anime):
    _hold(db_session, sample_anime.system_id, mal_name="Bones", mal_id=4)
    _hold(db_session, sample_anime.system_id, kind="several")
    assert mal_names_not_matched_counts(db_session) == {
        "count": 2, "none_found": 1, "several_found": 1,
    }
    assert find_mal_names_not_matched(db_session)["count"] == 2


def test_a_gated_row_is_hidden_from_a_mode_that_cannot_see_it(
    mode_client, db_session, sample_anime, hentai
):
    _hold(db_session, sample_anime.system_id, mal_name="Seen")
    gated = _hold(db_session, hentai.system_id, mal_name="Gated Studio")

    db_session.commit()
    hidden = mode_client("borderline")
    response = hidden.get(CHECK)
    assert response.status_code == 200, response.text
    names = {r["mal_name"] for r in response.json()["none_found"]}
    assert names == {"Seen"}
    assert hidden.post(_route(gated, "create")).status_code == 404

    shown = {r["mal_name"] for r in mode_client("unrestricted").get(CHECK).json()["none_found"]}
    assert shown == {"Seen", "Gated Studio"}


def test_the_review_needs_manage_pipelines(user_client, db_session, sample_anime):
    row = _hold(db_session, sample_anime.system_id)
    assert user_client.get(CHECK).status_code in (401, 403)
    assert user_client.post(_route(row, "create")).status_code in (401, 403)


# -------------------------------------------------------------------- link


def test_link_gives_the_studio_mals_id_link_and_spelling_and_credits_it(
    owner_client, db_session, sample_anime
):
    studio = models.Studio(name_en="Madhouse Inc.")
    db_session.add(studio)
    db_session.flush()
    row = _hold(db_session, sample_anime.system_id)

    response = owner_client.post(_route(row, "link"), json={"target_id": str(studio.system_id)})
    assert response.status_code == 200, response.text
    assert response.json()["credited"] is True

    db_session.refresh(studio)
    assert (studio.mal_id, studio.mal_link, studio.name_alt) == (11, MADHOUSE_URL, "Madhouse")
    assert credit_names(db_session, sample_anime.system_id, "studio") == ["Madhouse Inc."]
    assert db_session.query(models.MalUnmatchedName).count() == 0


def test_link_adds_beside_a_studio_already_in_the_role(owner_client, db_session, sample_anime):
    replace_credits(db_session, "anime", sample_anime.system_id, "studio", ["Bones"])
    studio = models.Studio(name_en="Madhouse")
    db_session.add(studio)
    db_session.flush()
    row = _hold(db_session, sample_anime.system_id)

    response = owner_client.post(_route(row, "link"), json={"target_id": str(studio.system_id)})
    assert response.status_code == 200, response.text
    assert response.json()["credited"] is True
    assert credit_names(db_session, sample_anime.system_id, "studio") == ["Bones", "Madhouse"]
    assert db_session.query(models.MalUnmatchedName).count() == 0


def test_link_to_a_studio_already_credited_adds_no_duplicate(
    owner_client, db_session, sample_anime
):
    """The mirror: the row still goes, the credit is not written twice."""
    replace_credits(db_session, "anime", sample_anime.system_id, "studio", ["Bones", "Madhouse"])
    studio = db_session.query(models.Studio).filter_by(name_en="Madhouse").one()
    row = _hold(db_session, sample_anime.system_id)

    response = owner_client.post(_route(row, "link"), json={"target_id": str(studio.system_id)})
    assert response.status_code == 200, response.text
    assert response.json()["credited"] is False
    assert credit_names(db_session, sample_anime.system_id, "studio") == ["Bones", "Madhouse"]
    assert db_session.query(models.MalUnmatchedName).count() == 0


def test_create_adds_beside_the_credits_already_there(owner_client, db_session, sample_anime):
    replace_credits(db_session, "anime", sample_anime.system_id, "studio", ["Bones"])
    row = _hold(db_session, sample_anime.system_id)

    assert owner_client.post(_route(row, "create")).status_code == 200
    assert credit_names(db_session, sample_anime.system_id, "studio") == ["Bones", "Madhouse"]


def test_link_refuses_a_studio_with_another_mal_id(owner_client, db_session, sample_anime):
    studio = models.Studio(name_en="Other", mal_id=99)
    db_session.add(studio)
    db_session.flush()
    row = _hold(db_session, sample_anime.system_id)
    db_session.commit()

    response = owner_client.post(_route(row, "link"), json={"target_id": str(studio.system_id)})
    assert response.status_code == 409
    assert db_session.query(models.MalUnmatchedName).count() == 1


def test_link_a_person_gives_them_the_role(owner_client, db_session, manga):
    person = models.Person(name_jp="大場つぐみ")
    db_session.add(person)
    db_session.flush()
    row = _hold(
        db_session, manga.system_id, role="author", mal_name="Ohba, Tsugumi", mal_id=2619,
        mal_link=OHBA_URL,
    )

    response = owner_client.post(_route(row, "link"), json={"target_id": str(person.system_id)})
    assert response.status_code == 200, response.text
    db_session.refresh(person)
    assert (person.mal_id, person.name_alt) == (2619, "Tsugumi Ohba")
    assert ("author", "manga") in {(r.role, r.scope) for r in person.roles}
    assert credit_names(db_session, manga.system_id, "author") == ["大場つぐみ"]


# ------------------------------------------------------------------ create


def test_create_makes_the_studio_with_mals_id_and_credits_it(
    owner_client, db_session, sample_anime
):
    row = _hold(db_session, sample_anime.system_id)

    response = owner_client.post(_route(row, "create"))
    assert response.status_code == 200, response.text

    studio = db_session.query(models.Studio).one()
    assert (studio.name_en, studio.mal_id, studio.mal_link) == ("Madhouse", 11, MADHOUSE_URL)
    assert credit_names(db_session, sample_anime.system_id, "studio") == ["Madhouse"]
    assert db_session.query(models.MalUnmatchedName).count() == 0


def test_create_names_a_person_as_r11_does(owner_client, db_session, manga):
    row = _hold(
        db_session, manga.system_id, role="illustrator", mal_name="Obata, Takeshi",
        mal_id=1893, mal_link="https://myanimelist.net/people/1893",
    )

    response = owner_client.post(_route(row, "create"))
    assert response.status_code == 200, response.text

    person = db_session.query(models.Person).one()
    assert (person.name_en, person.mal_id) == ("Takeshi Obata", 1893)
    assert ("illustrator", "manga") in {(r.role, r.scope) for r in person.roles}
    assert credit_names(db_session, manga.system_id, "illustrator") == ["Takeshi Obata"]


def test_create_refuses_a_mal_id_already_held(owner_client, db_session, sample_anime):
    db_session.add(models.Studio(name_en="Madhouse Inc.", mal_id=11))
    db_session.flush()
    row = _hold(db_session, sample_anime.system_id)
    db_session.commit()

    assert owner_client.post(_route(row, "create")).status_code == 409
    assert db_session.query(models.Studio).count() == 1


def test_an_unknown_row_is_404(owner_client):
    response = owner_client.post(
        "/api/data-control/mal-names-not-matched/00000000-0000-0000-0000-000000000000/create"
    )
    assert response.status_code == 404


def test_the_held_names_are_not_a_sheet_tab():
    """Local to the machine: Backup never writes them and Pull never restores
    them; the next Fill holds whatever is still unmatched."""
    from app.services.pipelines.tabs import TAB_MODELS

    assert models.MalUnmatchedName not in TAB_MODELS.values()
