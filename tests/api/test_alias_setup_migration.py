"""
Revision a1l2iasetup3: the reviewed MAL and TMDB aliases, set up as data.

Runs the shipped revision's own function against the test session. A
revision's own test, deleted once the revision has deployed (docs/testing.md,
"Migration tests").

Requires PostgreSQL. See tests/api/conftest.py.
"""

import importlib.util
import uuid
from pathlib import Path

import pytest

from app import models
from app.services.domain import alias_review
from app.services.domain.aliases import record_source_values, resolve_source_value
from app.services.domain.credits import replace_tags, tag_values

ROOT = Path(__file__).resolve().parents[2]
REVISION = ROOT / "alembic" / "versions" / "a1l2iasetup3_alias_setup.py"

EVERY = ["anime", "anime-movie", "movie", "tv-show", "cartoon", "manga", "book"]
EVERY_SORTED = tuple(sorted(EVERY))


@pytest.fixture(scope="module")
def revision():
    spec = importlib.util.spec_from_file_location("_alias_setup", REVISION)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _option(db, category, value, scopes=()):
    option = models.SystemOption(category=category, value=value)
    db.add(option)
    db.flush()
    for scope in scopes:
        db.add(models.SystemOptionScope(option_id=option.system_id, scope=scope))
    db.flush()
    return option


def _entry(db, model, **fields):
    entry = model(system_id=uuid.uuid4(), **fields)
    db.add(entry)
    db.flush()
    return entry


def _record(db, entry, media_type, source, values):
    record_source_values(db, entry, media_type, source, values, additive=True)


def _run(db, revision):
    report = revision.apply_alias_setup(db.connection())
    db.expire_all()
    return report


def _option_named(db, category, value):
    return db.query(models.SystemOption).filter_by(category=category, value=value).one_or_none()


def _all_aliases(db, option):
    return {
        (a.value, tuple(sorted(a.media_types)))
        for a in db.query(models.SystemOptionAlias).filter_by(
            option_id=option.system_id, source="all"
        )
    }


def _counts(db):
    return {
        "options": db.query(models.SystemOption).count(),
        "scopes": db.query(models.SystemOptionScope).count(),
        "aliases": db.query(models.SystemOptionAlias).count(),
        "alias_types": db.query(models.SystemOptionAliasType).count(),
        "tags": db.query(models.MediaTag).count(),
    }


@pytest.fixture
def library(db_session):
    """Two existing options, one scoped to anime, and four media entries that
    recorded reviewed values, a pending one and a blocked one."""
    action = _option(db_session, "Genre Main", "動作", scopes=["anime"])
    comedy = _option(db_session, "Genre Main", "喜劇")
    anime = _entry(db_session, models.Anime, anime_name_en="Frieren", mal_id=1)
    movie = _entry(db_session, models.Movies, movie_name_en="Heat", imdb_id="tt1")
    manga = _entry(db_session, models.Manga, manga_name_en="Berserk", mal_id=2)
    _record(
        db_session, anime, "anime", "mal",
        {"genre": ["Action", "Mystery", "Award Winning"], "theme": ["Avant Garde"]},
    )
    _record(db_session, movie, "movie", "tmdb", {"genre": ["Action & Adventure", "Thriller", "Animation"]})
    _record(db_session, manga, "manga", "mal", {"genre": ["Comedy"]})
    db_session.commit()
    return {"action": action, "comedy": comedy, "anime": anime, "movie": movie, "manga": manga}


def test_the_revision_is_irreversible(revision):
    assert revision.irreversible is True
    assert revision.down_revision == "c1a2tstruct3"


def test_it_creates_the_new_options_scoped_to_their_types(db_session, revision, library):
    _run(db_session, revision)
    mystery = _option_named(db_session, "Genre Main", "神秘")
    assert mystery is not None
    assert sorted(s.scope for s in mystery.scopes) == sorted(EVERY)
    thriller = _option_named(db_session, "Genre Main", "驚悚")
    assert [s.scope for s in thriller.scopes] == ["movie"]
    assert _option_named(db_session, "Label", "寵物") is not None


def test_it_skips_an_existing_option_this_database_lacks(db_session, revision, library):
    """冒險 is named as existing; with no such option here it is reported
    and nothing is created for it. The mirror is 動作, which exists and is
    aliased."""
    report = _run(db_session, revision)
    assert _option_named(db_session, "Genre Main", "冒險") is None
    assert "SKIP  Genre Main 冒險: no such option here; its aliases are not added" in report
    assert ("Action", EVERY_SORTED) in _all_aliases(db_session, library["action"])


def test_it_adds_all_aliases_limited_to_the_used_on_types(db_session, revision, library):
    _run(db_session, revision)
    assert _all_aliases(db_session, library["action"]) == {
        ("Action", EVERY_SORTED),
        ("Action & Adventure", EVERY_SORTED),
    }


def test_it_tags_what_the_aliases_reach_with_their_provenance(db_session, revision, library):
    _run(db_session, revision)
    anime, movie, manga = library["anime"], library["movie"], library["manga"]
    assert tag_values(db_session, anime.system_id, "genre_main") == ["動作", "神秘"]
    assert tag_values(db_session, movie.system_id, "genre_main") == ["動作", "驚悚"]
    assert tag_values(db_session, manga.system_id, "genre_main") == ["喜劇"]
    tags = db_session.query(models.MediaTag).filter_by(media_id=anime.system_id).all()
    assert all(t.alias_id is not None for t in tags)


def test_a_scoped_option_gains_the_tagged_types(db_session, revision, library):
    _run(db_session, revision)
    scopes = {s.scope for s in library["action"].scopes}
    assert scopes == {"anime", "movie"}


def test_it_blocks_the_block_rows_on_their_types(db_session, revision, library):
    _run(db_session, revision)
    blocked = {(r["value"], tuple(r["media_types"])) for r in alias_review.blocked_rows(db_session)}
    assert ("Award Winning", ("anime", "anime-movie", "manga")) in blocked
    assert ("Animation", ("cartoon", "movie", "tv-show")) in blocked
    assert resolve_source_value(db_session, "mal", "genre", "Award Winning", "anime").blocked
    assert not resolve_source_value(db_session, "mal", "genre", "Award Winning", "movie").blocked


def test_it_leaves_pending_values_alone(db_session, revision, library):
    _run(db_session, revision)
    pending = {(g["source"], g["value"]) for g in alias_review.pending_groups(db_session)}
    assert pending == {("mal", "Avant Garde")}
    assert db_session.query(models.SystemOptionAlias).filter(
        models.SystemOptionAlias.value_matches("Avant Garde")
    ).count() == 0


def test_a_sources_own_row_keeps_the_all_alias_off_its_media_entry(
    db_session, revision, library
):
    """A MAL block of Comedy on manga outranks the All alias there, so the
    manga is not tagged; without the block it is (the tagging test above)."""
    block = models.SystemOptionAlias(option_id=None, source="mal", value="Comedy")
    db_session.add(block)
    db_session.flush()
    db_session.add(models.SystemOptionAliasType(alias_id=block.id, media_type="manga"))
    db_session.commit()
    _run(db_session, revision)
    assert tag_values(db_session, library["manga"].system_id, "genre_main") == []


def test_a_hand_set_tag_is_kept_as_it_is(db_session, revision, library):
    replace_tags(db_session, library["anime"].system_id, "genre_main", ["動作"])
    db_session.commit()
    _run(db_session, revision)
    tag = (
        db_session.query(models.MediaTag)
        .filter_by(media_id=library["anime"].system_id, option_id=library["action"].system_id)
        .one()
    )
    assert tag.alias_id is None


def test_an_existing_all_alias_is_widened_not_duplicated(db_session, revision, library):
    alias = models.SystemOptionAlias(
        option_id=library["comedy"].system_id, source="all", value="comedy"
    )
    db_session.add(alias)
    db_session.flush()
    db_session.add(models.SystemOptionAliasType(alias_id=alias.id, media_type="anime"))
    db_session.commit()
    _run(db_session, revision)
    assert _all_aliases(db_session, library["comedy"]) == {("comedy", EVERY_SORTED)}


def test_running_it_twice_changes_nothing_the_second_time(db_session, revision, library):
    first = _run(db_session, revision)
    assert any(line.startswith("CREATE") for line in first)
    before = _counts(db_session)
    blocks_before = alias_review.blocked_rows(db_session)
    second = _run(db_session, revision)
    assert [line for line in second if not line.startswith("SKIP")] == []
    assert _counts(db_session) == before
    assert alias_review.blocked_rows(db_session) == blocks_before


def test_the_ambiguous_review_row_is_reported_not_applied(db_session, revision, library):
    healing = _option(db_session, "Genre Sub", "溫馨 / 療癒")
    db_session.commit()
    report = _run(db_session, revision)
    assert any("Iyashikei" in line and line.startswith("SKIP") for line in report)
    assert _all_aliases(db_session, healing) == set()
