"""
API integration tests for revision g1n2amesord3: the upgrade aborts, naming
each group by tier and public id, while any collection, franchise or series
has no name - and recomputes every stored search name (media.display_name) in
the display order, which the downgrade puts back in the CN-first order.

Runs the shipped revision's own functions against the test session. A
revision's own test, deleted once the revision has deployed (docs/testing.md,
"Migration tests").

The ORM refuses to flush a nameless group, so the nameless row is made the way
an older database holds one: a named group whose names are then blanked in
SQL, which no flush event sees.

Requires PostgreSQL. See tests/api/conftest.py.
"""

import importlib.util
from pathlib import Path

import pytest
from sqlalchemy import text

from app import models

ROOT = Path(__file__).resolve().parents[2]
REVISION = ROOT / "alembic" / "versions" / "g1n2amesord3_group_names_and_name_order.py"


@pytest.fixture(scope="module")
def revision():
    spec = importlib.util.spec_from_file_location("_group_names_and_order", REVISION)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _groups(db):
    collection = models.Collection(collection_name_alt="Zvornik")
    franchise = models.Franchise(franchise_name_jp="ズヴォルニク")
    db.add_all([collection, franchise])
    db.flush()
    series = models.Series(series_name_roman="Zuvoruniku", franchise_id=franchise.system_id)
    db.add(series)
    db.flush()
    return collection, franchise, series


def test_a_nameless_group_aborts_the_upgrade(revision, db_session):
    collection, franchise, series = _groups(db_session)
    db_session.execute(
        text("UPDATE series SET series_name_roman = '  ' WHERE system_id = :s"),
        {"s": series.system_id},
    )

    with pytest.raises(RuntimeError) as raised:
        revision.assert_every_group_has_a_name(db_session.connection())
    assert f"series {series.public_id}" in str(raised.value)
    assert f"collection {collection.public_id}" not in str(raised.value)
    assert f"franchise {franchise.public_id}" not in str(raised.value)


def test_every_group_named_passes(revision, db_session):
    """The mirror: the same groups, each named only by a column a narrower
    check (EN and CN) would miss."""
    _groups(db_session)
    revision.assert_every_group_has_a_name(db_session.connection())


def test_the_group_columns_agree_with_the_models(revision):
    by_tier = {
        "collection": models.Collection,
        "franchise": models.Franchise,
        "series": models.Series,
    }
    assert {tier: set(cols) for tier, cols in revision.GROUP_NAME_COLUMNS} == {
        tier: set(model._name_fields) for tier, model in by_tier.items()
    }


def test_the_entry_columns_agree_with_the_models(revision):
    from app.models.media_sync import MEDIA_TYPE_FOR_MODEL

    by_type = {media_type: model for model, media_type in MEDIA_TYPE_FOR_MODEL.items()}
    checked = {
        media_type: (table, list(columns))
        for media_type, table, columns in revision.ENTRY_NAME_COLUMNS
    }
    assert set(checked) == set(by_type)
    for media_type, (table, columns) in checked.items():
        assert by_type[media_type].__tablename__ == table
        assert columns == list(by_type[media_type]._name_fields)


def _stored(db, entry) -> str:
    return db.execute(
        text("SELECT display_name FROM media WHERE system_id = :s"),
        {"s": entry.system_id},
    ).scalar_one()


def test_stored_search_names_move_to_the_display_order_and_back(revision, db_session):
    # No CN: the CN-first order read the declared columns (EN, Roman, JP,
    # Alt for an anime) and so stored the JP name before the Alt one; the
    # display order stores Alt before JP. A Comic with both CN and EN stored
    # CN and now stores EN.
    anime = models.Anime(anime_name_jp="ズヴォルニク", anime_name_alt="Zvornik")
    comic = models.Comic(comic_name_cn="茲沃爾尼克", comic_name_en="Zvornik Comics")
    db_session.add_all([anime, comic])
    db_session.flush()
    conn = db_session.connection()

    revision.recompute_display_names(conn, revision.cn_first_columns)
    assert _stored(db_session, anime) == "ズヴォルニク"
    assert _stored(db_session, comic) == "茲沃爾尼克"

    revision.recompute_display_names(conn, revision.display_order_columns)
    assert _stored(db_session, anime) == "Zvornik"
    assert _stored(db_session, comic) == "Zvornik Comics"


def test_the_upgrade_stores_what_the_code_computes(revision, db_session):
    """After the upgrade's recompute, each stored name is the one the write
    hook stores (compute_display_name)."""
    from app.services.domain.display_name import compute_display_name

    entries = [
        models.Manga(manga_name_roman="Zuvoruniku", manga_name_alt="Zvornik"),
        models.HComic(h_comic_name_alt="Zvornik", h_comic_name_kr="즈보르니크", region="KR"),
        models.Movies(movie_name_alt="Zvornik", movie_name_en="Zvornik Film"),
    ]
    db_session.add_all(entries)
    db_session.flush()
    conn = db_session.connection()
    revision.recompute_display_names(conn, revision.cn_first_columns)
    revision.recompute_display_names(conn, revision.display_order_columns)

    for entry in entries:
        assert _stored(db_session, entry) == compute_display_name(entry)
