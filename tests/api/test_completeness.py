"""
A media entry's data completeness tier and its Does not exist marks, through
the API: what a stored media entry reaches, what the edit form would reach on
Save, the marks route, a value clearing its mark on Save and on Fill, and the
Control Center's list of every media entry by its tier.

Requires PostgreSQL (the run's own database). See tests/api/conftest.py.
"""

import asyncio
import dataclasses
import uuid

import pytest

from app import models
from app.services.domain import completeness as c
from app.services.pipelines.runner import run_replace_single
from app.services.pipelines.specs import PIPELINES

CHECK = "/api/data-control/check/completeness"


def _route(entry, media_type="anime", tail=""):
    return f"/api/completeness/{media_type}/{entry['system_id']}{tail}"


@pytest.fixture
def anime(owner_client, franchise_for):
    response = owner_client.post(
        "/api/anime/",
        json={
            "anime_name_cn": "完整",
            "anime_name_en": "Kanzen",
            "airing_type": "TV",
            "franchise_id": str(franchise_for("anime").system_id),
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def _marks(db_session, media_type, entry):
    model = c.MEDIA_TABLES[media_type].model
    row = db_session.get(model, uuid.UUID(entry["system_id"]))
    db_session.refresh(row)
    return row.field_marks


# ---------------------------------------------------------------------------
# The tier of a stored media entry
# ---------------------------------------------------------------------------


def test_a_bare_anime_is_incomplete_and_names_what_it_lacks(owner_client, anime):
    body = owner_client.get(_route(anime)).json()
    assert body["tier"] == c.INCOMPLETE
    assert "mal_link" in body["missing"][c.MINIMUM]
    assert "anime_name_cn" not in body["missing"][c.MINIMUM]
    assert body["tiers"] == [c.COMPLETE, c.SUFFICIENT, c.MINIMUM, c.INCOMPLETE]
    fields = {f["key"]: f for f in body["fields"]}
    assert fields["mal_link"] == {
        "key": "mal_link", "label": "MAL Link",
        "tiers": [c.COMPLETE, c.SUFFICIENT, c.MINIMUM], "condition": None,
        "applies": True, "filled": False, "lacks_day": False, "marked": False,
    }


def test_credits_tags_sources_and_cast_count_as_filled(owner_client, db_session, anime):
    entry_id = uuid.UUID(anime["system_id"])
    owner_client.put(
        f"/api/credits/anime/{entry_id}",
        json={"credits": {"studio": ["MAPPA"], "composer": ["Someone"]},
              "tags": {"genre_main": ["Action"]}},
    )
    db_session.add(models.MediaSource(media_id=entry_id, kind="reference", bucket="main", name="Wiki"))
    character = models.Character(name_en="Hero")
    db_session.add(character)
    db_session.flush()
    db_session.add(models.CharacterCasting(
        character_id=character.system_id, media_type="anime", entry_id=entry_id,
    ))
    db_session.flush()

    fields = {f["key"]: f for f in owner_client.get(_route(anime)).json()["fields"]}
    for key in ("studio", "music", "genre_main", "reference_sources", "cast"):
        assert fields[key]["filled"], key
    # The mirror: nothing gave it a main source or a director.
    assert not fields["main_sources"]["filled"]
    assert not fields["director"]["filled"]


def test_needs_manage_catalog(user_client, owner_client, anime):
    assert user_client.get(_route(anime)).status_code in (401, 403)
    assert owner_client.get(_route(anime)).status_code == 200


def test_an_unknown_type_is_a_400(owner_client, anime):
    assert owner_client.get(_route(anime, "nonsense")).status_code == 400


def test_a_gated_media_entry_is_a_404_to_a_mode_that_cannot_see_it(
    owner_client, mode_client, franchise_for
):
    """The h-comic carries its required label (its create stamps it), so the
    set the gate computes over is not empty; unrestricted is the mirror."""
    h_comic = owner_client.post(
        "/api/h-comic/",
        json={
            "h_comic_name_cn": "門",
            "region": "KR",
            "franchise_id": str(franchise_for("h-comic").system_id),
        },
    ).json()
    route = _route(h_comic, "h-comic")
    assert mode_client("borderline").get(route).status_code == 404
    assert mode_client("unrestricted").get(route).status_code == 200


# ---------------------------------------------------------------------------
# What the edit form would reach on Save
# ---------------------------------------------------------------------------


def test_preview_reads_the_form_over_what_is_stored(owner_client, anime):
    body = owner_client.post(
        _route(anime, tail="/preview"),
        json={"values": {"mal_link": "https://myanimelist.net/anime/1", "anime_name_cn": ""}},
    ).json()
    fields = {f["key"]: f for f in body["fields"]}
    assert fields["mal_link"]["filled"]
    assert not fields["anime_name_cn"]["filled"]
    # A field the form did not send keeps what is stored.
    assert fields["anime_name_en"]["filled"]


def test_preview_counts_the_forms_marks(owner_client, anime):
    without = owner_client.post(_route(anime, tail="/preview"), json={}).json()
    marked = owner_client.post(
        _route(anime, tail="/preview"), json={"marks": ["mal_link"]}
    ).json()
    assert "mal_link" in without["missing"][c.MINIMUM]
    assert "mal_link" not in marked["missing"][c.MINIMUM]


def test_preview_judges_a_condition_by_the_form(owner_client, anime):
    """Season / Part applies to a TV anime and not to a Movie one."""
    def applies(airing_type):
        body = owner_client.post(
            _route(anime, tail="/preview"), json={"values": {"airing_type": airing_type}}
        ).json()
        return {f["key"]: f["applies"] for f in body["fields"]}["season_part"]

    assert applies("TV") is True
    assert applies("Movie") is False


def test_preview_saves_nothing(owner_client, db_session, anime):
    owner_client.post(_route(anime, tail="/preview"), json={"marks": ["mal_link"]})
    assert _marks(db_session, "anime", anime) is None


# ---------------------------------------------------------------------------
# The marks
# ---------------------------------------------------------------------------


def test_marks_are_stored_as_only_the_marked_fields(owner_client, db_session, anime):
    response = owner_client.put(
        _route(anime, tail="/marks"), json={"fields": ["mal_link", "producer"]}
    )
    assert response.status_code == 200, response.text
    assert _marks(db_session, "anime", anime) == {
        "mal_link": "does_not_exist", "producer": "does_not_exist",
    }
    assert response.json()["marks"] == ["mal_link", "producer"]


def test_an_empty_set_clears_every_mark_to_null(owner_client, db_session, anime):
    owner_client.put(_route(anime, tail="/marks"), json={"fields": ["mal_link"]})
    owner_client.put(_route(anime, tail="/marks"), json={"fields": []})
    assert _marks(db_session, "anime", anime) is None


def test_a_field_outside_the_table_is_refused(owner_client, db_session, anime):
    response = owner_client.put(
        _route(anime, tail="/marks"), json={"fields": ["mal_link", "my_rating"]}
    )
    assert response.status_code == 422
    assert "my_rating" in response.json()["detail"]
    assert _marks(db_session, "anime", anime) is None


def test_a_field_holding_a_value_is_not_marked(owner_client, db_session, anime):
    """anime_name_en holds Kanzen; the mirror, mal_link, is blank and kept."""
    owner_client.put(
        _route(anime, tail="/marks"), json={"fields": ["anime_name_en", "mal_link"]}
    )
    assert _marks(db_session, "anime", anime) == {"mal_link": "does_not_exist"}


def test_marking_needs_manage_catalog(user_client, anime):
    response = user_client.put(_route(anime, tail="/marks"), json={"fields": ["mal_link"]})
    assert response.status_code in (401, 403)


def test_a_value_typed_on_save_clears_its_mark(owner_client, db_session, anime):
    owner_client.put(
        _route(anime, tail="/marks"), json={"fields": ["mal_link", "release_date_tw"]}
    )
    response = owner_client.patch(
        f"/api/anime/{anime['system_id']}",
        json={"mal_link": "https://myanimelist.net/anime/1"},
    )
    assert response.status_code == 200, response.text
    # The mirror: the field still blank keeps its mark.
    assert _marks(db_session, "anime", anime) == {"release_date_tw": "does_not_exist"}


def test_fill_or_replace_never_writes_a_marked_field(owner_client, db_session, anime):
    """The mirror is the unmarked field the same fetch writes."""
    owner_client.put(_route(anime, tail="/marks"), json={"fields": ["mal_rating"]})

    def fake_replace(db, entry, bulk):
        entry.mal_rating = 8.1
        entry.mal_rank = "7"

    spec = dataclasses.replace(PIPELINES["anime"], replace=fake_replace, single_after=())
    result = asyncio.run(run_replace_single(spec, db_session, anime["system_id"]))
    assert result["status"] == "success", result
    row = db_session.get(models.Anime, uuid.UUID(anime["system_id"]))
    db_session.refresh(row)
    assert (row.mal_rating, row.mal_rank) == (None, "7")
    assert _marks(db_session, "anime", anime) == {"mal_rating": "does_not_exist"}


@pytest.mark.parametrize("partial", ["2020", "2020-05"])
def test_a_date_short_of_a_day_is_not_filled_and_says_so(owner_client, anime, partial):
    """The mirror is the same field holding the full date."""
    route = _route(anime, tail="/preview")
    fields = {
        f["key"]: f for f in owner_client.post(
            route, json={"values": {"release_date_jp": partial}}
        ).json()["fields"]
    }
    assert (fields["release_date_jp"]["filled"], fields["release_date_jp"]["lacks_day"]) == (
        False, True,
    )
    fields = {
        f["key"]: f for f in owner_client.post(
            route, json={"values": {"release_date_jp": "2020-05-17"}}
        ).json()["fields"]
    }
    assert (fields["release_date_jp"]["filled"], fields["release_date_jp"]["lacks_day"]) == (
        True, False,
    )


def test_a_mark_stands_on_a_date_short_of_a_day(owner_client, db_session, anime):
    """It says no fuller date exists. The mirror: a full date drops it."""
    owner_client.patch(f"/api/anime/{anime['system_id']}", json={"release_date_jp": "2020-05"})
    owner_client.put(_route(anime, tail="/marks"), json={"fields": ["release_date_jp"]})
    assert _marks(db_session, "anime", anime) == {"release_date_jp": "does_not_exist"}
    body = owner_client.get(_route(anime)).json()
    assert "release_date_jp" not in body["missing"][c.MINIMUM]

    response = owner_client.patch(
        f"/api/anime/{anime['system_id']}", json={"release_date_jp": "2020-05-17"}
    )
    assert response.status_code == 200, response.text
    assert _marks(db_session, "anime", anime) is None


# ---------------------------------------------------------------------------
# The Control Center list: every media entry by its tier
# ---------------------------------------------------------------------------


@pytest.fixture
def listed_pair(owner_client, anime, franchise_for):
    """The bare anime, Incomplete, and a bare h-comic beside it."""
    h_comic = owner_client.post(
        "/api/h-comic/",
        json={
            "h_comic_name_cn": "門",
            "region": "KR",
            "franchise_id": str(franchise_for("h-comic").system_id),
        },
    ).json()
    return {"anime": anime, "h-comic": h_comic}


def _sections(response) -> dict:
    assert response.status_code == 200, response.text
    return {s["tier"]: s for s in response.json()["sections"]}


def _rows(response) -> dict:
    return {
        row["system_id"]: row
        for section in _sections(response).values()
        for row in section["entries"]
    }


def _needs(row) -> dict:
    return {n["tier"]: {f["key"]: f for f in n["fields"]} for n in row["needs"]}


def test_lists_every_media_entry_in_its_tiers_section(owner_client, listed_pair):
    response = owner_client.get(CHECK)
    body = response.json()
    assert [s["tier"] for s in body["sections"]] == list(c.LIST_TIERS)
    assert body["page_size"] == 50
    incomplete = {
        row["system_id"]: row for row in _sections(response)[c.INCOMPLETE]["entries"]
    }
    row = incomplete[listed_pair["anime"]["system_id"]]
    assert row["media_type"] == "anime"
    assert row["name"] == "完整"
    assert row["tier"] == c.INCOMPLETE
    assert body["counts"][c.INCOMPLETE] >= 2
    assert set(body["counts"]) == set(c.LIST_TIERS)


def test_a_row_names_what_each_tier_above_its_own_needs(owner_client, listed_pair):
    row = _rows(owner_client.get(CHECK))[listed_pair["anime"]["system_id"]]
    needs = _needs(row)
    # Anime has no Temporarily complete; Incomplete names every tier above it.
    assert list(needs) == [c.COMPLETE, c.SUFFICIENT, c.MINIMUM]
    assert needs[c.MINIMUM]["mal_link"] == {
        "key": "mal_link", "label": "MAL Link", "lacks_day": False,
    }


def test_a_row_says_which_date_lacks_a_day(owner_client, listed_pair):
    owner_client.patch(
        f"/api/anime/{listed_pair['anime']['system_id']}", json={"release_date_jp": "2020"}
    )
    row = _rows(owner_client.get(CHECK))[listed_pair["anime"]["system_id"]]
    minimum = _needs(row)[c.MINIMUM]
    assert minimum["release_date_jp"]["lacks_day"] is True
    assert minimum["mal_link"]["lacks_day"] is False


def test_marking_moves_a_media_entry_to_its_new_tier(owner_client, listed_pair):
    """Marking every Minimum field it lacks lifts the anime to Minimum, where
    it needs nothing for Minimum any more; the h-comic beside it stays."""
    anime_id = listed_pair["anime"]["system_id"]
    row = _rows(owner_client.get(CHECK))[anime_id]
    owner_client.put(
        _route(listed_pair["anime"], tail="/marks"),
        json={"fields": list(_needs(row)[c.MINIMUM])},
    )
    sections = _sections(owner_client.get(CHECK))
    minimum = {r["system_id"]: r for r in sections[c.MINIMUM]["entries"]}
    incomplete = {r["system_id"]: r for r in sections[c.INCOMPLETE]["entries"]}
    assert anime_id in minimum and anime_id not in incomplete
    assert c.MINIMUM not in _needs(minimum[anime_id])
    assert listed_pair["h-comic"]["system_id"] in incomplete


def test_one_row_answers_with_its_recomputed_tier(owner_client, listed_pair):
    anime = listed_pair["anime"]
    route = f"{CHECK}/anime/{anime['system_id']}"
    before = owner_client.get(route).json()
    assert before["tier"] == c.INCOMPLETE
    owner_client.put(
        _route(anime, tail="/marks"),
        json={"fields": list(_needs(before)[c.MINIMUM])},
    )
    after = owner_client.get(route).json()
    assert after["tier"] == c.MINIMUM
    assert after["system_id"] == anime["system_id"]


def test_a_complete_row_needs_nothing(owner_client, db_session, anime):
    """Every field marked: the anime is Complete and its row needs none."""
    fields = [rule.key for rule in c.FIELD_TABLES["anime"]]
    owner_client.put(_route(anime, tail="/marks"), json={"fields": fields})
    sections = _sections(owner_client.get(CHECK, params={"tier": c.COMPLETE}))
    row = {r["system_id"]: r for r in sections[c.COMPLETE]["entries"]}[anime["system_id"]]
    assert row["tier"] == c.COMPLETE
    assert row["needs"] == []


def test_filters_by_media_type(owner_client, listed_pair):
    response = owner_client.get(CHECK, params={"media_type": "h-comic"})
    rows = _rows(response)
    assert listed_pair["h-comic"]["system_id"] in rows
    assert listed_pair["anime"]["system_id"] not in rows
    assert sum(response.json()["counts"].values()) == len(rows)


def test_a_tier_asked_for_answers_its_section_alone_and_pages_it(owner_client, listed_pair):
    page_one = _sections(owner_client.get(CHECK, params={"tier": c.INCOMPLETE}))
    assert list(page_one) == [c.INCOMPLETE]
    assert page_one[c.INCOMPLETE]["page"] == 1
    far = _sections(owner_client.get(CHECK, params={"tier": c.INCOMPLETE, "page": 99}))
    assert far[c.INCOMPLETE]["entries"] == []


def test_hides_a_gated_media_entry_from_a_mode_that_cannot_see_the_type(
    mode_client, listed_pair
):
    """The h-comic exists, so the set the gate hides from is not empty."""
    response = mode_client("borderline").get(CHECK)
    rows = _rows(response)
    assert listed_pair["h-comic"]["system_id"] not in rows
    assert listed_pair["anime"]["system_id"] in rows
    assert sum(response.json()["counts"].values()) == len(rows)
    one = f"{CHECK}/h-comic/{listed_pair['h-comic']['system_id']}"
    assert mode_client("borderline").get(one).status_code == 404


def test_shows_the_gated_media_entry_to_a_mode_that_can(mode_client, listed_pair):
    assert listed_pair["h-comic"]["system_id"] in _rows(mode_client("unrestricted").get(CHECK))
    one = f"{CHECK}/h-comic/{listed_pair['h-comic']['system_id']}"
    assert mode_client("unrestricted").get(one).status_code == 200


def test_temporarily_complete_needs_show_only_on_ongoing_manga(
    owner_client, listed_pair, franchise_for
):
    franchise_id = str(franchise_for("manga").system_id)
    ongoing = owner_client.post(
        "/api/manga/",
        json={
            "manga_name_cn": "連載",
            "serialization_status": "連載中",
            "franchise_id": franchise_id,
        },
    ).json()
    finished = owner_client.post(
        "/api/manga/",
        json={
            "manga_name_cn": "完結",
            "serialization_status": "完結",
            "franchise_id": franchise_id,
        },
    ).json()
    rows = _rows(owner_client.get(CHECK))
    assert c.TEMPORARILY_COMPLETE in _needs(rows[ongoing["system_id"]])
    assert c.TEMPORARILY_COMPLETE not in _needs(rows[finished["system_id"]])


def test_an_unknown_tier_or_type_is_refused(owner_client):
    assert owner_client.get(CHECK, params={"tier": "Perfect"}).status_code == 422
    assert owner_client.get(CHECK, params={"media_type": "nonsense"}).status_code == 422
    assert owner_client.get(f"{CHECK}/nonsense/{uuid.uuid4()}").status_code == 422
    assert owner_client.get(f"{CHECK}/anime/{uuid.uuid4()}").status_code == 404


def test_the_list_needs_manage_pipelines(user_client, owner_client, anime):
    one = f"{CHECK}/anime/{anime['system_id']}"
    assert user_client.get(CHECK).status_code in (401, 403)
    assert user_client.get(one).status_code in (401, 403)
    assert owner_client.get(CHECK).status_code == 200
    assert owner_client.get(one).status_code == 200


def test_the_list_writes_no_log_row(owner_client, db_session, listed_pair):
    before = db_session.query(models.DataControlLog).count()
    owner_client.get(CHECK)
    owner_client.get(f"{CHECK}/anime/{listed_pair['anime']['system_id']}")
    assert db_session.query(models.DataControlLog).count() == before


def test_a_tv_shows_original_source_is_keyed_as_its_form_keys_it(
    owner_client, franchise_for
):
    """Served as source_official, edited as original_source: the table keys
    it as the form does, so its mark button and its value meet."""
    show = owner_client.post(
        "/api/tv-shows/",
        json={"tv_name_cn": "劇", "franchise_id": str(franchise_for("tv-show").system_id)},
    ).json()
    route = _route(show, "tv-show")
    before = {f["key"]: f for f in owner_client.get(route).json()["fields"]}
    owner_client.put(
        f"/api/credits/tv-show/{show['system_id']}",
        json={"tags": {"original_source": ["Netflix"]}},
    )
    after = {f["key"]: f for f in owner_client.get(route).json()["fields"]}
    assert not before["original_source"]["filled"]
    assert after["original_source"]["filled"]
