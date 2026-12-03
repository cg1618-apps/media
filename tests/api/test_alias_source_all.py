"""
An alias's source may be All: it resolves a value whatever source returned
it, and a row of the value's own source covering the media entry's type
takes precedence over it. Which sources and media types an alias may take
depends on its option's category, on the option form and on the review page
alike.

Requires PostgreSQL (the run's own database). See tests/api/conftest.py.
"""

import uuid

import pytest
from sqlalchemy.exc import IntegrityError

from app import models
from app.services.domain.aliases import record_source_values, resolve_source_value
from app.services.domain.credits import tag_values


def _option(db, category, value, scopes=()):
    option = models.SystemOption(category=category, value=value)
    db.add(option)
    db.flush()
    for scope in scopes:
        db.add(models.SystemOptionScope(option_id=option.system_id, scope=scope))
    db.flush()
    return option


def _alias(db, option, source, value, types=()):
    alias = models.SystemOptionAlias(
        option_id=option.system_id if option is not None else None,
        source=source,
        value=value,
    )
    db.add(alias)
    db.flush()
    for media_type in types:
        db.add(models.SystemOptionAliasType(alias_id=alias.id, media_type=media_type))
    db.flush()
    db.expire(alias)
    return alias


def _entry(db, model, **fields):
    entry = model(system_id=uuid.uuid4(), **fields)
    db.add(entry)
    db.flush()
    return entry


def _hits(db, source, value, media_type, kind="genre"):
    resolution = resolve_source_value(db, source, kind, value, media_type)
    if resolution.blocked:
        return "blocked"
    return [option.value for option, _alias in resolution.hits]


def _post_option(client, category, value, aliases):
    return client.post(
        "/api/options/",
        json={"category": category, "value": value, "aliases": aliases},
    )


# ------------------------------------------------------------- resolution


def test_an_all_alias_resolves_a_value_of_every_source(db_session):
    option = _option(db_session, "Genre Main", "動作")
    _alias(db_session, option, "all", "Action")
    assert _hits(db_session, "mal", "Action", "anime") == ["動作"]
    assert _hits(db_session, "tmdb", "action", "movie") == ["動作"]


def test_the_sources_own_row_takes_precedence_over_all(db_session):
    """MAL has its own row, so All is not read for a MAL value; TMDB has
    none, so All is. The fixture's All alias is what makes the first
    assertion bite: without it the MAL answer would be the same either way."""
    mal_option = _option(db_session, "Genre Main", "冒險")
    all_option = _option(db_session, "Genre Main", "動作")
    _alias(db_session, mal_option, "mal", "Action")
    _alias(db_session, all_option, "all", "Action")
    assert _hits(db_session, "mal", "Action", "anime") == ["冒險"]
    assert _hits(db_session, "tmdb", "Action", "movie") == ["動作"]


def test_a_sources_row_limited_to_another_type_leaves_all_in_force(db_session):
    mal_option = _option(db_session, "Genre Main", "冒險")
    all_option = _option(db_session, "Genre Main", "動作")
    _alias(db_session, mal_option, "mal", "Action", types=["manga"])
    _alias(db_session, all_option, "all", "Action")
    assert _hits(db_session, "mal", "Action", "manga") == ["冒險"]
    assert _hits(db_session, "mal", "Action", "anime") == ["動作"]


def test_a_sources_block_takes_precedence_over_an_all_alias(db_session):
    option = _option(db_session, "Genre Main", "動作")
    _alias(db_session, option, "all", "Action")
    _alias(db_session, None, "mal", "Action", types=["anime"])
    assert _hits(db_session, "mal", "Action", "anime") == "blocked"
    assert _hits(db_session, "mal", "Action", "manga") == ["動作"]


def test_an_all_block_blocks_where_the_source_has_no_row(db_session):
    option = _option(db_session, "Genre Main", "動作")
    _alias(db_session, None, "all", "Kids", types=["tv-show"])
    _alias(db_session, option, "tmdb", "Kids", types=["movie"])
    assert _hits(db_session, "tmdb", "Kids", "tv-show") == "blocked"
    # The mirror: TMDB's own row on movie outranks nothing here, and maps.
    assert _hits(db_session, "tmdb", "Kids", "movie") == ["動作"]


def test_an_all_alias_tags_a_fetched_media_entry(db_session):
    option = _option(db_session, "Genre Main", "動作")
    _alias(db_session, option, "all", "Action")
    anime = _entry(db_session, models.Anime, anime_name_en="A", mal_id=1)
    record_source_values(db_session, anime, "anime", "mal", {"genre": ["Action"]}, additive=False)
    alias = db_session.query(models.SystemOptionAlias).filter_by(source="all").one()
    tag = db_session.query(models.MediaTag).filter_by(media_id=anime.system_id).one()
    assert tag_values(db_session, anime.system_id, "genre_main") == ["動作"]
    assert tag.alias_id == alias.id


def test_all_and_a_source_may_alias_one_value_to_one_option(db_session):
    option = _option(db_session, "Genre Main", "動作")
    _alias(db_session, option, "all", "Action")
    _alias(db_session, option, "mal", "Action")
    db_session.commit()


def test_two_all_aliases_of_one_value_on_one_option_are_rejected(db_session):
    option = _option(db_session, "Genre Main", "動作")
    _alias(db_session, option, "all", "Action")
    with pytest.raises(IntegrityError):
        _alias(db_session, option, "all", " action")
    db_session.rollback()


# ------------------------------------------------------------- option form


def test_genre_main_takes_all_mal_and_tmdb(owner_client):
    response = _post_option(
        owner_client,
        "Genre Main",
        "動作",
        [
            {"source": "all", "value": "Action"},
            {"source": "mal", "value": "Action", "media_types": ["anime"]},
            {"source": "tmdb", "value": "Action & Adventure"},
        ],
    )
    assert response.status_code == 200, response.text
    assert [a["source"] for a in response.json()["aliases"]] == ["all", "mal", "tmdb"]


@pytest.mark.parametrize("category", ["Genre Main", "Genre Sub"])
def test_genre_main_and_sub_refuse_igdb(owner_client, category):
    response = _post_option(owner_client, category, "動作", [{"source": "igdb", "value": "Action"}])
    assert response.status_code == 422
    assert f"{category} aliases take the sources all, mal, tmdb; not igdb" in response.text


def test_genre_main_refuses_the_game_type(owner_client):
    refused = _post_option(
        owner_client, "Genre Main", "動作",
        [{"source": "all", "value": "Action", "media_types": ["anime", "game"]}],
    )
    assert refused.status_code == 422
    assert "not game" in refused.text
    allowed = _post_option(
        owner_client, "Genre Main", "動作",
        [{"source": "all", "value": "Action", "media_types": ["anime", "comic"]}],
    )
    assert allowed.status_code == 200, allowed.text


def test_label_takes_every_source_and_every_type(owner_client):
    response = _post_option(
        owner_client,
        "Label",
        "多結局",
        [
            {"source": "all", "value": "Multiple Endings"},
            {"source": "igdb", "value": "Branching", "media_types": ["game"]},
            {"source": "mal", "value": "Endings", "media_types": ["anime", "manga"]},
            {"source": "tmdb", "value": "Endings", "media_types": ["movie"]},
        ],
    )
    assert response.status_code == 200, response.text


@pytest.mark.parametrize("source", ["all", "mal", "tmdb"])
@pytest.mark.parametrize(
    "category", ["Game Genre", "Game Theme", "Game Mode", "Game Platform"]
)
def test_the_game_categories_take_igdb_alone(owner_client, category, source):
    refused = _post_option(owner_client, category, "值", [{"source": source, "value": "X"}])
    assert refused.status_code == 422
    assert f"{category} aliases take the sources igdb; not {source}" in refused.text


def test_a_game_category_has_no_type_to_choose(owner_client):
    refused = _post_option(
        owner_client, "Game Genre", "角色扮演",
        [{"source": "igdb", "value": "RPG", "media_types": ["anime"]}],
    )
    assert refused.status_code == 422
    assert "Game Genre aliases cover only game; not anime" in refused.text
    allowed = _post_option(owner_client, "Game Genre", "角色扮演", [{"source": "igdb", "value": "RPG"}])
    assert allowed.status_code == 200, allowed.text


def test_an_unknown_source_is_still_refused(owner_client):
    response = _post_option(owner_client, "Label", "X", [{"source": "anilist", "value": "X"}])
    assert response.status_code == 422
    assert "Not alias sources: anilist" in response.text


# ------------------------------------------------------------- review page


@pytest.fixture
def recorded(db_session):
    """Action recorded by MAL on an anime and by TMDB on a movie."""
    anime = _entry(db_session, models.Anime, anime_name_en="Frieren", mal_id=1)
    movie = _entry(db_session, models.Movies, movie_name_en="Heat", imdb_id="tt1")
    record_source_values(db_session, anime, "anime", "mal", {"genre": ["Action"]}, additive=False)
    record_source_values(db_session, movie, "movie", "tmdb", {"genre": ["action"]}, additive=False)
    db_session.commit()
    return anime, movie


def test_an_all_alias_settles_the_value_for_every_source(owner_client, db_session, recorded):
    pending = owner_client.get("/api/aliases/pending").json()
    assert {(g["source"], g["value"].lower()) for g in pending} == {
        ("mal", "action"),
        ("tmdb", "action"),
    }
    option = _option(db_session, "Genre Main", "動作")
    _alias(db_session, option, "all", "Action")
    db_session.commit()
    assert owner_client.get("/api/aliases/pending").json() == []


def test_map_with_all_tags_what_every_source_recorded(owner_client, db_session, recorded):
    anime, movie = recorded
    option = _option(db_session, "Genre Main", "動作")
    db_session.commit()
    response = owner_client.post(
        "/api/aliases/map",
        json={
            "source": "all", "kind": "genre", "value": "Action",
            "option_ids": [str(option.system_id)],
        },
    )
    assert response.status_code == 200, response.text
    assert response.json()["tags_added"] == 2
    assert tag_values(db_session, anime.system_id, "genre_main") == ["動作"]
    assert tag_values(db_session, movie.system_id, "genre_main") == ["動作"]


def test_map_with_all_leaves_a_media_entry_its_source_resolves(owner_client, db_session, recorded):
    """MAL's own block on anime outranks the All alias, so the anime is not
    tagged; the movie, which TMDB has no row for, is."""
    anime, movie = recorded
    option = _option(db_session, "Genre Main", "動作")
    _alias(db_session, None, "mal", "Action", types=["anime"])
    db_session.commit()
    response = owner_client.post(
        "/api/aliases/map",
        json={
            "source": "all", "kind": "genre", "value": "Action",
            "option_ids": [str(option.system_id)],
        },
    )
    assert response.status_code == 200, response.text
    assert tag_values(db_session, anime.system_id, "genre_main") == []
    assert tag_values(db_session, movie.system_id, "genre_main") == ["動作"]


def test_map_refuses_a_source_the_category_does_not_take(owner_client, db_session):
    game_genre = _option(db_session, "Game Genre", "動作遊戲")
    genre_main = _option(db_session, "Genre Main", "動作")
    db_session.commit()
    refused = owner_client.post(
        "/api/aliases/map",
        json={
            "source": "mal", "kind": "genre", "value": "Action",
            "option_ids": [str(game_genre.system_id)],
        },
    )
    assert refused.status_code == 422
    assert "Game Genre aliases take the sources igdb; not mal" in refused.text
    allowed = owner_client.post(
        "/api/aliases/map",
        json={
            "source": "mal", "kind": "genre", "value": "Action",
            "option_ids": [str(genre_main.system_id)],
        },
    )
    assert allowed.status_code == 200, allowed.text


def test_new_option_refuses_a_type_the_category_is_not_on(owner_client):
    body = {
        "source": "all", "kind": "genre", "value": "Action",
        "category": "Genre Main", "option_value": "動作",
    }
    refused = owner_client.post("/api/aliases/new-option", json={**body, "media_types": ["game"]})
    assert refused.status_code == 422
    assert "Genre Main aliases cover only" in refused.text
    allowed = owner_client.post("/api/aliases/new-option", json={**body, "media_types": ["anime"]})
    assert allowed.status_code == 200, allowed.text


def test_a_value_may_be_blocked_for_all_sources(owner_client, db_session, recorded):
    response = owner_client.post(
        "/api/aliases/block",
        json={"source": "all", "value": "Action", "media_types": ["anime", "movie"]},
    )
    assert response.status_code == 200, response.text
    assert owner_client.get("/api/aliases/pending").json() == []
    blocked = owner_client.get("/api/aliases/blocked").json()
    assert [(b["source"], b["value"], b["media_types"]) for b in blocked] == [
        ("all", "Action", ["anime", "movie"])
    ]
