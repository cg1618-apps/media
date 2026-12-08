"""
Fill asks a source for a media entry's genres only while every field source
values fill is empty and the media entry has no source values; and once every
recorded value of a media entry is mapped or blocked, Fill clears them.

Requires PostgreSQL (the run's own database). See tests/api/conftest.py.
"""

import json
import uuid

import pytest

from app import models
from app.services.domain.aliases import (
    clear_settled_source_values,
    needs_source_values,
    record_source_values,
)
from app.services.domain.credits import replace_tags
from app.services.pipelines import specs as specs_module
from app.services.pipelines.runner import PipelineSpec, run_fill


def _option(db, category, value):
    option = models.SystemOption(category=category, value=value)
    db.add(option)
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


def _record(db, entry, media_type, values, source="mal"):
    record_source_values(db, entry, media_type, source, values, additive=False)


def _rows(db, entry):
    return db.query(models.SourceValue).filter_by(media_id=entry.system_id).count()


@pytest.fixture
def anime(db_session):
    return _entry(db_session, models.Anime, anime_name_en="A", mal_id=1)


@pytest.fixture
def anime_eligible(monkeypatch):
    """Anime's Fill selection with every column check answering complete, so
    only the genre clause decides."""
    monkeypatch.setattr(specs_module, "has_missing_values_anime", lambda e: False)
    monkeypatch.setattr(specs_module, "has_missing_values_anilist", lambda db, e: False)
    monkeypatch.setattr(specs_module, "has_missing_credits", lambda db, t, e: False)
    return specs_module.PIPELINES["anime"].fill_eligible


# ------------------------------------------------------------- selection


def test_fill_fetches_a_media_entry_with_empty_fields_and_no_values(
    db_session, anime, anime_eligible
):
    assert anime_eligible(db_session, anime)


@pytest.mark.parametrize("field", ["genre_main", "genre_sub", "label"])
def test_fill_skips_a_media_entry_whose_field_holds_a_tag(
    db_session, anime, anime_eligible, field
):
    """A hand-set tag in any of the three fields is enough. The mirror is the
    test above: the same media entry with the fields empty is fetched."""
    replace_tags(db_session, anime.system_id, field, ["奇幻"])
    assert not anime_eligible(db_session, anime)


def test_fill_skips_a_media_entry_with_pending_values(db_session, anime, anime_eligible):
    _record(db_session, anime, "anime", {"genre": ["Fantasy"]})
    assert not anime_eligible(db_session, anime)


def test_a_game_is_checked_on_its_four_game_fields(db_session, monkeypatch):
    monkeypatch.setattr(specs_module, "has_missing_values_game", lambda e: False)
    monkeypatch.setattr(specs_module, "needs_igdb_id_lookup", lambda e: False)
    monkeypatch.setattr(specs_module, "has_missing_values_game_steam", lambda e: False)
    monkeypatch.setattr(specs_module, "has_missing_values_hltb", lambda db, e: False)
    monkeypatch.setattr(specs_module, "has_missing_credits", lambda db, t, e: False)
    eligible = specs_module.PIPELINES["game"].fill_eligible
    game = _entry(db_session, models.Game, game_name_en="G", igdb_id=7)
    assert eligible(db_session, game)
    # Label is not one of a game's four: a hand-set Label leaves it fetched.
    replace_tags(db_session, game.system_id, "label", ["indie"])
    assert eligible(db_session, game)
    replace_tags(db_session, game.system_id, "game_platform", ["PC"])
    assert not eligible(db_session, game)


def test_needs_source_values_reads_the_one_source(db_session, anime):
    """A book or an anime with no value of this source is not held back by
    another source's rows - there are none today, but the check is per
    source as the recording is."""
    _record(db_session, anime, "anime", {"genre": ["Fantasy"]}, source="tmdb")
    assert needs_source_values(db_session, anime.system_id, "anime", "mal")
    assert not needs_source_values(db_session, anime.system_id, "anime", "tmdb")


# ------------------------------------------------------------- clearing


def test_values_all_mapped_or_blocked_are_cleared(db_session, anime):
    fantasy = _option(db_session, "Genre Main", "奇幻")
    _alias(db_session, fantasy, "all", "Fantasy")
    _alias(db_session, None, "mal", "Award Winning", types=["anime"])
    _record(db_session, anime, "anime", {"genre": ["Fantasy", "Award Winning"]})
    assert _rows(db_session, anime) == 2
    assert clear_settled_source_values(db_session, "anime") == 2
    assert _rows(db_session, anime) == 0


def test_one_pending_value_keeps_every_value_of_the_media_entry(db_session, anime):
    """The mirror: the same mapped value beside a pending one stays, so the
    media entry keeps out of Fill until the pending value is settled."""
    fantasy = _option(db_session, "Genre Main", "奇幻")
    _alias(db_session, fantasy, "all", "Fantasy")
    _record(db_session, anime, "anime", {"genre": ["Fantasy"], "theme": ["Isekai"]})
    assert clear_settled_source_values(db_session, "anime") == 0
    assert _rows(db_session, anime) == 2


def test_clearing_reaches_only_the_type_asked_for(db_session, anime):
    manga = _entry(db_session, models.Manga, manga_name_en="M", mal_id=2)
    fantasy = _option(db_session, "Genre Main", "奇幻")
    _alias(db_session, fantasy, "mal", "Fantasy")
    _record(db_session, anime, "anime", {"genre": ["Fantasy"]})
    _record(db_session, manga, "manga", {"genre": ["Fantasy"]})
    clear_settled_source_values(db_session, "anime")
    assert _rows(db_session, anime) == 0
    assert _rows(db_session, manga) == 1


@pytest.fixture
def anyio_backend():
    return "asyncio"


class _Request:
    async def is_disconnected(self):
        return False


@pytest.mark.anyio
async def test_fill_clears_settled_values_before_it_selects(db_session, anime):
    """Two Fills: the first recorded a mapped value and tagged the blank
    field; the next clears the settled rows and then skips the media entry,
    whose field now holds the tag."""
    fantasy = _option(db_session, "Genre Main", "奇幻")
    _alias(db_session, fantasy, "mal", "Fantasy")
    _record(db_session, anime, "anime", {"genre": ["Fantasy"]})
    db_session.commit()
    seen = []
    spec = PipelineSpec(
        key="anime", label="Anime", model=models.Anime, extract_id=None,
        fill_eligible=lambda db, e: (
            seen.append(_rows(db, e)) or needs_source_values(db, e.system_id, "anime", "mal")
        ),
        fill=lambda db, e: None,
        replace_select=None, replace=None,
    )
    out = []
    async for message in run_fill(spec, db_session, _Request()):
        out.append(json.loads(message[6:]))
    assert seen == [0]
    assert out[-1]["total"] == 0
