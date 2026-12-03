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
NINE = EVERY + ["comic", "game"]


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


def _scopes(db, category, value):
    return sorted(s.scope for s in _option_named(db, category, value).scopes)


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
    """Existing options - one scoped narrower than the review, one scoped
    where the review says All - and media entries that recorded reviewed
    values, a pending one and a blocked one."""
    action = _option(db_session, "Genre Main", "動作", scopes=["anime"])
    comedy = _option(db_session, "Genre Main", "喜劇")
    _option(db_session, "Genre Sub", "百合", scopes=["anime", "manga"])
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
    """冒險 is named as existing; with no such option here it is reported,
    and nothing is created for it. The mirror is 動作, which exists and is
    aliased."""
    report = _run(db_session, revision)
    assert _option_named(db_session, "Genre Main", "冒險") is None
    assert "SKIP  Genre Main 冒險: no such option here; its aliases and scope are not set" in report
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


def test_every_alias_falls_inside_its_options_review_scope(revision):
    """Tags land only on an alias's types, so with each inside the review's
    scope a tagged media entry's type is always one its option is offered on."""
    scopes = {(c, o): s for c, o, s in revision.review_scopes()}
    for category, option, _new, _values, types in revision.ALIASES:
        scope = scopes[(category, option)]
        assert not scope or set(types) <= set(scope), (category, option)


def test_it_rewrites_an_existing_scope_to_the_reviews(db_session, revision, library):
    """動作 is scoped to anime alone; the review says Same as Usage."""
    report = _run(db_session, revision)
    assert _scopes(db_session, "Genre Main", "動作") == sorted(EVERY)
    assert (
        "SCOPE Genre Main 動作: anime -> " + ", ".join(EVERY)
    ) in report


def test_a_review_scope_of_all_clears_the_scope(db_session, revision, library):
    report = _run(db_session, revision)
    assert _scopes(db_session, "Genre Sub", "百合") == []
    assert "SCOPE Genre Sub 百合: anime, manga -> all types" in report


def test_scope_rows_without_an_alias_are_rewritten_too(db_session, revision, library):
    """樂團 (Genre Main) and 3D動畫 have a Scope and no Used on; 輕微色情's
    Scope is wider than its Used on; NSFW has no alias at all."""
    _option(db_session, "Genre Main", "樂團", scopes=["anime", "movie"])
    _option(db_session, "Label", "3D動畫")
    _option(db_session, "Label", "輕微色情", scopes=["anime"])
    _option(db_session, "Label", "NSFW")
    _option(db_session, "Label", "冷門神作", scopes=["anime"])
    db_session.commit()
    report = _run(db_session, revision)
    assert _scopes(db_session, "Genre Main", "樂團") == ["anime"]
    assert _scopes(db_session, "Label", "3D動畫") == ["anime"]
    assert _scopes(db_session, "Label", "輕微色情") == sorted(NINE)
    assert _scopes(db_session, "Label", "NSFW") == sorted(NINE)
    assert _scopes(db_session, "Label", "冷門神作") == ["anime", "anime-movie"]
    assert "SCOPE Label 3D動畫: all types -> anime" in report


def test_a_scope_already_as_reviewed_is_left_and_not_reported(db_session, revision, library):
    """原創's review scope is Anime, Anime Movie; the mirror is 動作 above."""
    _option(db_session, "Label", "原創", scopes=["anime-movie", "anime"])
    db_session.commit()
    report = _run(db_session, revision)
    assert _scopes(db_session, "Label", "原創") == ["anime", "anime-movie"]
    assert not any("原創" in line for line in report)


def test_a_reviewed_option_this_database_lacks_is_skipped_for_its_scope(
    db_session, revision, library
):
    """悲傷 has a scope and no alias, and is not one the review creates."""
    report = _run(db_session, revision)
    assert _option_named(db_session, "Genre Main", "悲傷") is None
    assert "SKIP  Genre Main 悲傷: no such option here; its scope is not set" in report


def test_the_four_unaliased_options_are_created_when_missing(db_session, revision, library):
    """超級英雄, 黑色幽默, 有創意 and LGBTQ are created with the review's
    scope, as 太空 and 家庭 are; the mirror is 悲傷 above, which is not."""
    report = _run(db_session, revision)
    assert _scopes(db_session, "Genre Sub", "超級英雄") == ["movie", "tv-show"]
    assert _scopes(db_session, "Genre Sub", "黑色幽默") == ["tv-show"]
    assert _scopes(db_session, "Label", "有創意") == ["anime"]
    assert _scopes(db_session, "Label", "LGBTQ") == ["tv-show"]
    assert "CREATE option Genre Sub 超級英雄, offered on movie, tv-show" in report
    assert not any("SKIP" in line and "超級英雄" in line for line in report)


def test_the_four_unaliased_options_already_held_are_only_rescoped(
    db_session, revision, library
):
    _option(db_session, "Label", "LGBTQ", scopes=["movie"])
    db_session.commit()
    report = _run(db_session, revision)
    assert db_session.query(models.SystemOption).filter_by(value="LGBTQ").count() == 1
    assert _scopes(db_session, "Label", "LGBTQ") == ["tv-show"]
    assert "SCOPE Label LGBTQ: movie -> tv-show" in report
    assert not any(line.startswith("CREATE") and "LGBTQ" in line for line in report)


def test_space_and_family_are_created_when_missing(db_session, revision, library):
    report = _run(db_session, revision)
    assert _scopes(db_session, "Genre Main", "太空") == ["anime", "movie"]
    assert _scopes(db_session, "Genre Sub", "家庭") == ["cartoon", "movie", "tv-show"]
    assert "CREATE option Genre Main 太空, offered on anime, movie" in report
    space = _option_named(db_session, "Genre Main", "太空")
    assert _all_aliases(db_session, space) == {("Space", ("anime", "movie"))}


def test_space_and_family_already_held_only_gain_their_aliases(
    db_session, revision, library
):
    space = _option(db_session, "Genre Main", "太空", scopes=["anime", "movie"])
    family = _option(db_session, "Genre Sub", "家庭", scopes=["movie", "tv-show", "cartoon"])
    db_session.commit()
    report = _run(db_session, revision)
    assert not any(line.startswith("CREATE") and ("太空" in line or "家庭" in line) for line in report)
    assert db_session.query(models.SystemOption).filter_by(value="太空").count() == 1
    assert _all_aliases(db_session, space) == {("Space", ("anime", "movie"))}
    assert _all_aliases(db_session, family) == {
        ("Family", ("cartoon", "movie", "tv-show"))
    }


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
    assert any(line.startswith("SCOPE") for line in first)
    scopes_before = sorted(
        (str(s.option_id), s.scope) for s in db_session.query(models.SystemOptionScope)
    )
    second = _run(db_session, revision)
    assert [line for line in second if not line.startswith("SKIP")] == []
    assert sorted(
        (str(s.option_id), s.scope) for s in db_session.query(models.SystemOptionScope)
    ) == scopes_before
    assert _counts(db_session) == before
    assert alias_review.blocked_rows(db_session) == blocks_before


def test_iyashikei_maps_to_the_one_healing_option(db_session, revision, library):
    """溫馨 / 療癒 is one Genre Sub option, the slash part of its name."""
    healing = _option(db_session, "Genre Sub", "溫馨 / 療癒")
    _record(db_session, library["anime"], "anime", "mal", {"theme": ["Iyashikei"]})
    db_session.commit()
    report = _run(db_session, revision)
    assert _all_aliases(db_session, healing) == {("Iyashikei", ("anime", "manga"))}
    assert tag_values(db_session, library["anime"].system_id, "genre_sub") == ["溫馨 / 療癒"]
    assert _scopes(db_session, "Genre Sub", "溫馨 / 療癒") == ["anime", "manga"]
    assert not any("Iyashikei" in line and line.startswith("SKIP") for line in report)
