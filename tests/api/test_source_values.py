"""
Source values: what an external source returned for an entry is recorded,
resolved through the alias table for the entry's type, and tagged - into
blank fields in Fill, beside what is there in Replace. A value no alias
resolves is pending; a blocked one is dropped; a gated entry records nothing.

The fetchers are patched out: these lock down app/services/domain/aliases.py
and the autofills' use of it, not the network layer.
"""

import uuid

import pytest

from app import models
from app.services.domain import autofill as autofill_module
from app.services.domain.aliases import (
    record_source_values,
    resolve_source_value,
)
from app.services.domain.autofill import (
    autofill_anime_from_mal,
    autofill_movie_from_imdb,
)
from app.services.domain.credits import replace_tags, tag_values
from app.services.pipelines import specs as specs_module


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


@pytest.fixture
def anime(db_session):
    return _entry(db_session, models.Anime, anime_name_en="A", mal_id=1)


@pytest.fixture
def manga(db_session):
    return _entry(db_session, models.Manga, manga_name_en="M", mal_id=2)


@pytest.fixture
def fantasy(db_session):
    """奇幻 in Genre Main, aliased from MAL's Fantasy for every type."""
    option = _option(db_session, "Genre Main", "奇幻")
    _alias(db_session, option, "mal", "Fantasy")
    return option


def _recorded(db, entry):
    return sorted(
        (r.source, r.kind, r.value)
        for r in db.query(models.SourceValue).filter_by(media_id=entry.system_id)
    )


def _record(db, entry, media_type, values, additive=False, source="mal"):
    record_source_values(db, entry, media_type, source, values, additive=additive)


# ------------------------------------------------------------- recording


def test_every_value_is_recorded_whether_or_not_it_resolves(db_session, anime, fantasy):
    _record(db_session, anime, "anime", {"genre": ["Fantasy", "Isekai"], "theme": ["Gore"]})
    assert _recorded(db_session, anime) == [
        ("mal", "genre", "Fantasy"),
        ("mal", "genre", "Isekai"),
        ("mal", "theme", "Gore"),
    ]


def test_a_pending_value_creates_no_option_and_tags_nothing(db_session, anime):
    before = db_session.query(models.SystemOption).count()
    _record(db_session, anime, "anime", {"genre": ["Isekai"]})
    assert db_session.query(models.SystemOption).count() == before
    assert tag_values(db_session, anime.system_id, "genre_main") == []


def test_a_second_fetch_bumps_last_seen_and_keeps_one_row_per_spelling(
    db_session, anime
):
    _record(db_session, anime, "anime", {"genre": ["Action"]})
    row = db_session.query(models.SourceValue).filter_by(media_id=anime.system_id).one()
    first = row.first_seen_at
    row.last_seen_at = first.replace(year=first.year - 1)
    db_session.flush()

    _record(db_session, anime, "anime", {"genre": [" action ", "ACTION"]})
    rows = db_session.query(models.SourceValue).filter_by(media_id=anime.system_id).all()
    assert len(rows) == 1
    assert rows[0].value == "Action"
    assert rows[0].first_seen_at == first
    assert rows[0].last_seen_at >= first


def test_a_gated_entry_records_nothing_and_is_tagged_with_nothing(db_session, fantasy):
    """Hentai shares MAL with anime; its vocabulary is hand-entered."""
    hentai = _entry(db_session, models.Hentai, hentai_name_cn="H", mal_id=3)
    _record(db_session, hentai, "hentai", {"genre": ["Fantasy"]})
    assert _recorded(db_session, hentai) == []
    assert db_session.query(models.MediaTag).filter_by(media_id=hentai.system_id).count() == 0


def test_the_same_value_on_an_ungated_entry_is_recorded(db_session, anime, fantasy):
    """The mirror of the gated case, so its green means the type did it."""
    _record(db_session, anime, "anime", {"genre": ["Fantasy"]})
    assert _recorded(db_session, anime) == [("mal", "genre", "Fantasy")]


# ------------------------------------------------------------- resolution


def test_a_mapped_value_tags_the_field_of_its_category_with_provenance(
    db_session, anime, fantasy
):
    _record(db_session, anime, "anime", {"genre": ["  fantasy "]})
    assert tag_values(db_session, anime.system_id, "genre_main") == ["奇幻"]
    tag = db_session.query(models.MediaTag).filter_by(media_id=anime.system_id).one()
    alias = db_session.query(models.SystemOptionAlias).filter_by(source="mal").one()
    assert tag.alias_id == alias.id


def test_a_block_on_the_type_drops_the_value(db_session, anime, fantasy):
    _alias(db_session, None, "mal", "Fantasy", types=["anime"])
    resolution = resolve_source_value(db_session, "mal", "genre", "Fantasy", "anime")
    assert resolution.blocked and not resolution.pending
    _record(db_session, anime, "anime", {"genre": ["Fantasy"]})
    assert tag_values(db_session, anime.system_id, "genre_main") == []


def test_a_block_on_another_type_leaves_this_one_mapped(db_session, anime, manga):
    option = _option(db_session, "Genre Main", "奇幻")
    _alias(db_session, option, "mal", "Fantasy", types=["anime"])
    _alias(db_session, None, "mal", "Fantasy", types=["manga"])
    _record(db_session, anime, "anime", {"genre": ["Fantasy"]})
    _record(db_session, manga, "manga", {"genre": ["Fantasy"]})
    assert tag_values(db_session, anime.system_id, "genre_main") == ["奇幻"]
    assert tag_values(db_session, manga.system_id, "genre_main") == []


def test_an_alias_limited_to_a_type_resolves_on_that_type_alone(db_session, anime, manga):
    """One value in Genre Main on most types and Genre Sub on one: two
    options, two aliases, each limited - no per-type field routing."""
    main = _option(db_session, "Genre Main", "奇幻")
    sub = _option(db_session, "Genre Sub", "奇幻")
    _alias(db_session, main, "mal", "Fantasy", types=["anime"])
    _alias(db_session, sub, "mal", "Fantasy", types=["manga"])
    _record(db_session, anime, "anime", {"genre": ["Fantasy"]})
    _record(db_session, manga, "manga", {"genre": ["Fantasy"]})
    assert tag_values(db_session, anime.system_id, "genre_main") == ["奇幻"]
    assert tag_values(db_session, anime.system_id, "genre_sub") == []
    assert tag_values(db_session, manga.system_id, "genre_main") == []
    assert tag_values(db_session, manga.system_id, "genre_sub") == ["奇幻"]


def test_an_alias_into_a_field_the_type_lacks_is_pending(db_session, anime):
    """Game Genre is game's alone: an anime value aliased there resolves to
    nothing on an anime."""
    option = _option(db_session, "Game Genre", "動作")
    _alias(db_session, option, "mal", "Action")
    assert resolve_source_value(db_session, "mal", "genre", "Action", "anime").pending


def test_a_mode_value_lands_only_in_game_mode(db_session):
    """Label is a game field, but a mode cannot be aliased into it; a genre
    of the same spelling can - the mirror that makes the refusal bite."""
    game = _entry(db_session, models.Game, game_name_en="G", igdb_id=9)
    label = _option(db_session, "Label", "單人向")
    _alias(db_session, label, "igdb", "Single player")
    assert resolve_source_value(db_session, "igdb", "mode", "Single player", "game").pending
    hit = resolve_source_value(db_session, "igdb", "genre", "Single player", "game")
    assert [o.value for o, _ in hit.hits] == ["單人向"]
    _record(db_session, game, "game", {"mode": ["Single player"]}, source="igdb")
    assert tag_values(db_session, game.system_id, "label") == []


# ------------------------------------------------------------- Fill vs Replace


def test_fill_leaves_a_field_that_holds_a_tag(db_session, anime, fantasy):
    replace_tags(db_session, anime.system_id, "genre_main", ["科幻"])
    _record(db_session, anime, "anime", {"genre": ["Fantasy"]}, additive=False)
    assert tag_values(db_session, anime.system_id, "genre_main") == ["科幻"]


def test_replace_adds_beside_a_hand_set_tag(db_session, anime, fantasy):
    replace_tags(db_session, anime.system_id, "genre_main", ["科幻"])
    _record(db_session, anime, "anime", {"genre": ["Fantasy"]}, additive=True)
    assert tag_values(db_session, anime.system_id, "genre_main") == ["科幻", "奇幻"]
    by_value = {
        db_session.get(models.SystemOption, t.option_id).value: t.alias_id
        for t in db_session.query(models.MediaTag).filter_by(media_id=anime.system_id)
    }
    assert by_value["科幻"] is None
    assert by_value["奇幻"] is not None


def test_fill_lands_a_genre_and_a_theme_in_one_blank_field(db_session, anime, fantasy):
    gore = _option(db_session, "Genre Main", "血腥")
    _alias(db_session, gore, "mal", "Gore")
    _record(db_session, anime, "anime", {"genre": ["Fantasy"], "theme": ["Gore"]})
    assert sorted(tag_values(db_session, anime.system_id, "genre_main")) == ["奇幻", "血腥"]


def test_rewriting_a_field_keeps_the_provenance_of_what_stays(db_session, anime, fantasy):
    """The form's save and Pull go through replace_tags; a tag an alias gave
    must not come back reading as set by hand."""
    _record(db_session, anime, "anime", {"genre": ["Fantasy"]})
    replace_tags(db_session, anime.system_id, "genre_main", ["奇幻", "科幻"])
    alias_ids = {
        db_session.get(models.SystemOption, t.option_id).value: t.alias_id
        for t in db_session.query(models.MediaTag).filter_by(media_id=anime.system_id)
    }
    assert alias_ids["奇幻"] is not None
    assert alias_ids["科幻"] is None


# ------------------------------------------------------------- the autofills


def test_mal_genres_explicit_genres_and_themes_are_recorded(db_session, anime, monkeypatch):
    raw = {
        "type": "TV",
        "images": {},
        "genres": [{"mal_id": 10, "name": "Fantasy"}],
        "explicit_genres": [{"mal_id": 9, "name": "Ecchi"}],
        "themes": [{"mal_id": 29, "name": "Space"}],
        "demographics": [{"mal_id": 27, "name": "Shounen"}],
    }
    monkeypatch.setattr(autofill_module, "fetch_tenrai_anime_data", lambda mal_id: raw)
    autofill_anime_from_mal(anime, db=db_session, additive_tags=False)
    assert _recorded(db_session, anime) == [
        ("mal", "genre", "Ecchi"),
        ("mal", "genre", "Fantasy"),
        ("mal", "theme", "Space"),
    ]


def test_tmdb_genres_are_recorded_on_a_movie(db_session, monkeypatch):
    movie = _entry(db_session, models.Movies, movie_name_en="F", imdb_id="tt1")
    raw = {"_media_type": "movie", "id": 5, "genres": [{"id": 18, "name": "Drama"}]}
    monkeypatch.setattr(autofill_module, "fetch_tmdb_title", lambda imdb_id: raw)
    monkeypatch.setattr(autofill_module, "fetch_omdb_title", lambda imdb_id: None)
    autofill_movie_from_imdb(movie, db_session, additive_tags=False)
    assert _recorded(db_session, movie) == [("tmdb", "genre", "Drama")]


def test_fill_selects_an_entry_whose_values_were_never_recorded(
    db_session, anime, monkeypatch
):
    """The backfill: an otherwise complete entry is fetched once, and not
    again once its values are recorded."""
    monkeypatch.setattr(specs_module, "has_missing_values_anime", lambda e: False)
    monkeypatch.setattr(specs_module, "has_missing_values_anilist", lambda db, e: False)
    monkeypatch.setattr(specs_module, "has_missing_credits", lambda db, t, e: False)
    eligible = specs_module.PIPELINES["anime"].fill_eligible
    assert eligible(db_session, anime)
    _record(db_session, anime, "anime", {"genre": ["Fantasy"]})
    assert not eligible(db_session, anime)
