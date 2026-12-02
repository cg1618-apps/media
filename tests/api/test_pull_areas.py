"""
An area Pull restores one area of the sheet: its parent tabs whole, its own
tabs, and its child tabs filtered to the rows that cite the area's rows.

The fixture puts an anime and an anime movie in the sheet with a row of every
common child kind on each, then removes those child rows here and pulls the
anime area alone. Every anime row must come back and no anime movie row may -
those rows are the mirror that proves the filter did the choosing.

Requires PostgreSQL (the run's own database). See tests/api/conftest.py.
"""

import uuid

import pytest
from sqlalchemy import text

from app import models
from app.services.pipelines import backup, pull
from app.services.pipelines.areas import AREAS, area_tabs, get_area
from app.services.pipelines.tabs import MEDIA_TYPE_FOR_TAB, TAB_NAMES
from tests.api.conftest import role_id_for


@pytest.fixture
def workbook(monkeypatch):
    sheet: dict[str, list[list]] = {}

    def _write(tab_name, matrix):
        sheet[tab_name] = [list(row) for row in matrix]
        return True

    monkeypatch.setattr(backup, "bulk_overwrite_sheet", _write)
    monkeypatch.setattr(pull, "get_all_raw_rows", lambda tab: sheet.get(tab, []))
    return sheet


def _add(db, *rows):
    db.add_all(rows)
    db.flush()
    return rows if len(rows) > 1 else rows[0]


@pytest.fixture
def two_entries(db_session):
    """An anime and an anime movie, each with one row of every common child kind."""
    db = db_session
    owner = _add(db, models.User(
        id=uuid.uuid4(), username="area_owner", hashed_password="x" * 20,
        role_id=role_id_for(db, "super"), is_installation_owner=True,
    ))
    person = _add(db, models.Person(name_en="Area Seiyuu"))
    character = _add(db, models.Character(name_en="Area Character"))
    out = {}
    for key, model, column in (
        ("anime", models.Anime, "anime_name_en"),
        ("anime-movie", models.AnimeMovies, "anime_movie_name_en"),
    ):
        entry = _add(db, model(**{column: f"Area {key}"}))
        quote = _add(db, models.Quote(media_id=entry.system_id, author_id=owner.id, text=f"{key} line"))
        note = _add(db, models.Note(
            media_id=entry.system_id, author_id=owner.id, section="personal_notes",
            content=f"{key} note",
        ))
        nested = _add(db, models.Note(
            parent_id=note.system_id, media_id=entry.system_id, author_id=owner.id,
            section="personal_notes", content=f"{key} nested",
        ))
        _add(db, models.NoteMark(user_id=owner.id, note_id=nested.system_id, values={"my_value": "1"}))
        _add(db, models.UserFavorite(user_id=owner.id, quote_id=quote.system_id))
        _add(db, models.UserMediaList(user_id=owner.id, media_id=entry.system_id, status="Completed"))
        casting = _add(db, models.CharacterCasting(
            character_id=character.system_id, media_type=key, entry_id=entry.system_id
        ))
        _add(db, models.CharacterCastingVoice(
            casting_id=casting.system_id, media_type=key, entry_id=entry.system_id,
            person_id=person.system_id,
        ))
        _add(db, models.NeedsWork(media_id=entry.system_id))
        out[key] = entry
    _add(db, models.MediaRelation(
        from_type="anime-movie", from_id=out["anime-movie"].system_id, relation_type="adaptation",
        to_type="anime", to_id=out["anime"].system_id,
    ))
    db.commit()
    return out


CHILD_TABLES = (
    "note_mark", "user_favorite", "note", "quote", "user_media_list",
    "character_casting_voice", "character_casting", "needs_work", "media_relation",
)


def _forget_the_children(db):
    for table in CHILD_TABLES:
        db.execute(text(f'DELETE FROM "{table}"'))
    db.commit()


def _media_types(db, model, column="media_id"):
    return sorted(
        db.get(models.Media, getattr(row, column)).media_type
        for row in db.query(model).all()
    )


def test_an_entry_area_restores_its_own_rows_and_no_one_elses(
    db_session, workbook, two_entries
):
    backup.execute_backup(db_session)
    _forget_the_children(db_session)

    result = pull.execute_pull_area(db_session, "anime", may_restore_authz=True)

    assert result["status"] == "success", result
    db = db_session
    assert _media_types(db, models.Quote) == ["anime"]
    assert _media_types(db, models.Note) == ["anime", "anime"]
    assert _media_types(db, models.UserMediaList) == ["anime"]
    assert _media_types(db, models.NeedsWork) == ["anime"]
    assert [c.media_type for c in db.query(models.CharacterCasting)] == ["anime"]
    assert [v.media_type for v in db.query(models.CharacterCastingVoice)] == ["anime"]
    # Grandchildren follow their parent row: the mark hangs off the nested
    # note, the favourite off the quote.
    assert db.query(models.NoteMark).count() == 1
    assert db.query(models.UserFavorite).count() == 1
    # A relation counts when either end is in the area.
    assert db.query(models.MediaRelation).count() == 1


def test_an_entry_area_pulls_media_filtered_to_its_type(db_session, workbook, two_entries):
    backup.execute_backup(db_session)
    anime_media_rows = sum(
        1 for row in workbook["Media"][1:]
        if dict(zip(workbook["Media"][0], row))["media_type"] == "anime"
    )
    assert anime_media_rows < len(workbook["Media"]) - 1

    result = pull.execute_pull_area(db_session, "anime", may_restore_authz=True)

    assert result["details"]["Media"] == anime_media_rows
    assert "Anime Movie" not in result["tabs"]


def test_the_result_lists_the_tabs_pulled_in_restore_order(db_session, workbook, two_entries):
    backup.execute_backup(db_session)

    result = pull.execute_pull_area(db_session, "anime", may_restore_authz=True)

    assert result["tabs"] == area_tabs(get_area("anime"))
    assert result["tabs"] == [t for t in TAB_NAMES if t in result["tabs"]]


def test_an_area_pull_is_logged_under_its_area(db_session, workbook, two_entries):
    backup.execute_backup(db_session)

    pull.execute_pull_area(db_session, "anime", may_restore_authz=True)

    row = (
        db_session.query(models.DataControlLog)
        .filter(models.DataControlLog.parent_id.is_(None))
        .order_by(models.DataControlLog.id.desc())
        .first()
    )
    assert row.action_specific == "Pull Anime"
    assert row.status == "Success"


def test_the_book_area_follows_units_to_their_ratings(db_session, workbook, two_entries):
    owner = db_session.query(models.User).filter_by(username="area_owner").one()
    book, other = _add(
        db_session, models.Book(book_name_en="Area Book"), models.Book(book_name_en="Other Book")
    )
    unit = _add(db_session, models.BookUnit(book_id=book.system_id, unit_kind="volume", position=1))
    _add(db_session, models.UserBookUnitRating(user_id=owner.id, unit_id=unit.system_id, my_rating="B"))
    db_session.commit()
    backup.execute_backup(db_session)
    db_session.execute(text("DELETE FROM user_book_unit_rating"))
    db_session.execute(text("DELETE FROM book_unit"))
    db_session.commit()

    result = pull.execute_pull_area(db_session, "book", may_restore_authz=True)

    assert result["status"] == "success", result
    assert [u.book_id for u in db_session.query(models.BookUnit)] == [book.system_id]
    assert db_session.query(models.UserBookUnitRating).count() == 1
    assert other is not None


# ---------------------------------------------------------------------------
# Which areas exist, and what each pulls
# ---------------------------------------------------------------------------


def test_the_areas_are_the_entry_types_and_five_more():
    assert set(AREAS) == set(MEDIA_TYPE_FOR_TAB.values()) | {
        "groups", "orders", "options", "system-configs", "seasonal",
    }


def test_no_child_only_tab_is_an_area_of_its_own():
    labels = {area.label for area in AREAS.values()}
    for tab in ("Order Item", "Note", "Quote", "Meme", "Media Relation"):
        assert tab not in labels


def test_an_entry_area_pulls_its_parents_whole_and_no_other_entry_type():
    tabs = area_tabs(get_area("anime"))
    for parent in ("Users", "Person", "Studio", "Franchise", "Series", "Character"):
        assert parent in tabs
    for other in set(MEDIA_TYPE_FOR_TAB) - {"Anime"}:
        assert other not in tabs
    assert "Book Unit" not in tabs


def test_the_options_area_is_the_vocabulary_alone():
    assert area_tabs(get_area("options")) == [
        "System Options", "System Option Scope", "System Option Usage", "System Option Alias",
    ]


# ---------------------------------------------------------------------------
# The routes
# ---------------------------------------------------------------------------


def test_the_area_list_names_a_gated_type_only_for_a_session_that_sees_it(
    owner_client, admin_client
):
    owner = {a["key"] for a in owner_client.get("/api/data-control/pull/areas").json()}
    assert {"h-comic", "hentai", "h-game"} <= owner
    assert "groups" in owner


def test_a_gated_area_is_unknown_to_a_session_that_cannot_see_it(
    super_client, monkeypatch
):
    import app.routers.data_control as dc

    monkeypatch.setattr(dc, "visible_gated_types", lambda db, viewer: [])
    listed = {a["key"] for a in super_client.get("/api/data-control/pull/areas").json()}
    assert "h-comic" not in listed
    assert "anime" in listed

    res = super_client.post("/api/data-control/pull/areas/h-comic")
    assert res.status_code == 400
    assert "Unknown pull area" in res.json()["detail"]
