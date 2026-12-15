"""
Backup, then Pull into an empty database, gives back the same rows - every tab.

A column Backup writes and Pull does not read is lost on the first machine
switch, silently: the sheet still holds it, so nothing looks wrong until the
other machine is used. So this test puts at least one row on every tab,
backs up into an in-memory workbook, empties every table the sheet restores,
pulls everything back and backs up again. The two workbooks must agree cell
for cell, apart from the few columns that do not travel by design (NOT_TRAVELLING).

Requires PostgreSQL (the run's own database). See tests/api/conftest.py.
"""

import uuid
from datetime import datetime

import pytest
from sqlalchemy import text

from app import models
from app.services.domain.character_tags import replace_character_tags
from app.services.domain.credits import replace_credits, replace_tags
from app.services.domain.gated_labels import enforce_gated_label_invariants, ensure_label
from app.services.domain.label_tags import reconcile_label_tags
from app.services.pipelines import backup, pull
from app.services.pipelines.tabs import SHEET_TABS, TAB_NAMES
from tests.api.conftest import role_id_for

# (tab, column) pairs that do not travel: the integer key of a tab whose
# natural key is its only identity is re-minted (pull.py's
# DERIVED_IDENTITY_MINTED_PK); an option's stamps are this database's; and a
# gated entry's label row is re-attached by Pull as soon as the entry tab
# lands, under a uuid of its own, so the sheet's row folds onto it by its
# natural key (media_id, label_id).
NOT_TRAVELLING: frozenset[tuple[str, str]] = frozenset(
    {
        ("System Option Scope", "id"),
        ("System Option Usage", "id"),
        ("System Option Alias", "id"),
        ("Source Value", "id"),
        ("Person Role", "id"),
        ("Publisher Scope", "id"),
        ("System Options", "created_at"),
        ("System Options", "updated_at"),
        ("Media Content Label", "system_id"),
    }
)


@pytest.fixture
def workbook(monkeypatch):
    """One dict standing in for the spreadsheet. Backup writes it, Pull reads it."""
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
    return rows[0] if len(rows) == 1 else rows


@pytest.fixture
def every_tab(db_session):
    """At least one row on every sheet tab, with links in every direction."""
    db = db_session
    owner = _add(db, models.User(
        id=uuid.uuid4(), username="rt_owner", hashed_password="x" * 20,
        role_id=role_id_for(db, "super"), is_installation_owner=True,
        status="active",
    ))
    reader = _add(db, models.User(
        id=uuid.uuid4(), username="rt_reader", hashed_password="x" * 20,
        role_id=role_id_for(db, "user"), status="disabled",
    ))

    option = _add(db, models.SystemOption(category="Genre Main", value="RT Action"))
    _add(db, models.SystemOptionScope(option_id=option.system_id, scope="anime"))
    _add(db, models.SystemOptionUsage(option_id=option.system_id, usage="origin"))
    _add(db, models.SystemOptionAlias(option_id=option.system_id, source="steam", value="rt-act"))
    # A mapped alias limited to one type, and a block: the media_types cell
    # and the blank option_id both have to travel.
    limited = _add(db, models.SystemOptionAlias(option_id=option.system_id, source="mal", value="RT Action"))
    _add(db, models.SystemOptionAliasType(alias_id=limited.id, media_type="anime"))
    blocked = _add(db, models.SystemOptionAlias(option_id=None, source="mal", value="RT Blocked"))
    _add(db, models.SystemOptionAliasType(alias_id=blocked.id, media_type="manga"))
    label = ensure_label(db, "nsfw")

    person, club = _add(db, models.Person(name_en="RT Person"), models.Person(name_en="RT Club"))
    _add(db, models.PersonRole(person_id=person.system_id, role="seiyuu", scope="anime"))
    _add(db, models.PersonMembership(member_id=person.system_id, club_id=club.system_id))
    studio, studio2 = _add(db, models.Studio(name_en="RT Studio"), models.Studio(name_en="RT Studio 2"))
    publisher = _add(db, models.Publisher(name_en="RT Publisher"))
    _add(db, models.CompanyRelation(studio_id=studio.system_id, related_studio_id=studio2.system_id))
    _add(db, models.PersonAffiliation(person_id=person.system_id, studio_id=studio.system_id))
    _add(db, models.PublisherScope(publisher_id=publisher.system_id, scope="manga"))
    character = _add(db, models.Character(name_en="RT Character"))
    replace_character_tags(db, character.system_id, "appearance", ["Glasses, round"])
    identity = _add(db, models.CharacterIdentity(character_id=character.system_id, name_en="RT Mask"))
    _add(db, models.SystemConfigs(config_key="rt_key", config_value="rt value"))

    collection = _add(db, models.Collection(collection_name_en="RT Collection"))
    franchise, franchise2 = _add(
        db,
        models.Franchise(franchise_name_en="RT Franchise", collection_id=collection.system_id),
        models.Franchise(franchise_name_en="RT Franchise 2"),
    )
    _add(db, models.FranchiseRelation(franchise_id=franchise.system_id, related_franchise_id=franchise2.system_id))
    series, series2 = _add(
        db,
        models.Series(series_name_en="RT Series", franchise_id=franchise.system_id),
        models.Series(series_name_en="RT Series 2", franchise_id=franchise.system_id),
    )
    _add(db, models.SeriesRelation(series_id=series.system_id, related_series_id=series2.system_id))
    _add(db, models.UserRating(user_id=owner.id, franchise_id=franchise.system_id, my_rating="S"))
    _add(db, models.UserRating(user_id=reader.id, person_id=person.system_id, my_rating="A"))
    _add(db, models.UserRating(user_id=reader.id, identity_id=identity.system_id, my_rating="B"))

    entries = {}
    for model, name_column, media_type in (
        (models.Anime, "anime_name_en", "anime"),
        (models.AnimeMovies, "anime_movie_name_en", "anime-movie"),
        (models.Movies, "movie_name_en", "movie"),
        (models.TVShows, "tv_name_en", "tv-show"),
        (models.Cartoon, "cartoon_name_en", "cartoon"),
        (models.Manga, "manga_name_en", "manga"),
        (models.Book, "book_name_en", "book"),
        (models.Comic, "comic_name_en", "comic"),
        (models.Game, "game_name_en", "game"),
        (models.HComic, "h_comic_name_en", "h-comic"),
        (models.Hentai, "hentai_name_en", "hentai"),
        (models.HGame, "h_game_name_en", "h-game"),
    ):
        entries[media_type] = _add(db, model(**{name_column: f"RT {media_type}"}))
    # The ratings stamp travels: a machine that pulled must not take every
    # entry for never refreshed and put them all first in the next Replace.
    for media_type in ("movie", "tv-show", "cartoon"):
        entries[media_type].ratings_refreshed_at = datetime(2026, 11, 30, 21, 5, 7)
    # And the Does not exist marks, on every type's tab.
    for entry in entries.values():
        entry.field_marks = {"release_date": "does_not_exist"}
    # And the Not needed note-section marks, on the two game tabs.
    entries["game"].note_section_marks = {"lore": "not_needed"}
    entries["h-game"].note_section_marks = {"remark": "not_needed"}
    anime = entries["anime"]
    db.query(models.Media).filter_by(system_id=anime.system_id).update(
        {"franchise_id": franchise.system_id, "series_id": series.system_id}
    )
    replace_credits(db, "anime", anime.system_id, "studio", ["RT Studio", "Studio, Inc."])
    db.query(models.MediaCredit).filter_by(media_id=anime.system_id, role="studio").update(
        {"remark": "credit remark"}
    )
    replace_tags(db, anime.system_id, "genre_main", ["RT Action"])
    game = entries["game"]
    replace_credits(db, "game", game.system_id, "studio", ["RT Studio"])
    replace_credits(db, "game", game.system_id, "publisher", ["RT Publisher"])

    book = entries["book"]
    unit = _add(db, models.BookUnit(book_id=book.system_id, unit_kind="volume", position=1))
    _add(db, models.UserBookUnitRating(user_id=owner.id, unit_id=unit.system_id, my_rating="B"))
    _add(db, models.GameCopy(user_id=owner.id, game_id=game.system_id, storefront="Steam"))
    side = _add(db, models.GameChoiceGroup(game_id=game.system_id, name="Side"))
    start = _add(db, models.GameChoiceNode(game_id=game.system_id, kind="start", title="Start"))
    choice = _add(db, models.GameChoiceNode(
        game_id=game.system_id, group_id=side.system_id, type="choice", title="Go",
    ))
    side_end = _add(db, models.GameChoiceNode(
        game_id=game.system_id, group_id=side.system_id, kind="ending", title="End",
    ))
    _add(db, models.GameChoiceEdge(
        game_id=game.system_id, from_node_id=choice.system_id,
        to_node_id=side_end.system_id,
    ))
    _add(db, models.GameChoiceMark(user_id=owner.id, game_id=game.system_id, node_id=start.system_id))

    _add(db, models.UserMediaList(user_id=owner.id, media_id=anime.system_id, status="Completed"))
    _add(db, models.UserHighlightGroupOrder(
        user_id=owner.id, media_id=entries["h-comic"].system_id, group_order=["Ana"]
    ))
    order = _add(db, models.OrderList(list_name="RT Order", franchise_id=franchise.system_id))
    section = _add(db, models.OrderSection(list_id=order.system_id, section_name="RT Section"))
    item = _add(db, models.OrderItem(
        list_id=order.system_id, section_id=section.system_id, position=1.0,
        media_type="anime", media_id=anime.system_id,
    ))
    follow = _add(db, models.OrderFollow(
        user_id=owner.id, list_id=order.system_id, franchise_id=franchise.system_id
    ))
    _add(db, models.OrderFollowSkip(follow_id=follow.system_id, item_id=item.system_id))
    _add(db, models.MediaRelation(
        from_type="anime", from_id=anime.system_id, relation_type="adaptation",
        to_type="manga", to_id=entries["manga"].system_id,
    ))
    _add(db, models.PlanNext(
        user_id=owner.id, kind="next", media_type="anime", media_id=anime.system_id
    ))
    quote = _add(db, models.Quote(media_id=anime.system_id, author_id=owner.id, text="RT line"))
    casting = _add(db, models.CharacterCasting(
        character_id=character.system_id, media_type="anime", entry_id=anime.system_id
    ))
    _add(db, models.CharacterCastingVoice(
        casting_id=casting.system_id, media_type="anime", entry_id=anime.system_id,
        person_id=person.system_id,
    ))
    meme = _add(db, models.Meme(media_id=anime.system_id, author_id=owner.id, text="RT meme"))
    _add(db, models.UserFavorite(user_id=owner.id, quote_id=quote.system_id))
    note = _add(db, models.Note(
        media_id=anime.system_id, author_id=owner.id, section="personal_notes", content="RT note"
    ))
    _add(db, models.Note(
        studio_id=studio.system_id, author_id=owner.id, section="personal_notes",
        content="RT studio note",
    ))
    _add(db, models.NoteMark(user_id=owner.id, note_id=note.system_id, values={"my_value": "1"}))
    _add(db, models.NeedsWork(media_id=anime.system_id))
    _add(db, models.ResourceNode(kind="group", title="RT Group"))
    _add(db, models.MediaSource(
        media_id=anime.system_id, kind="reference", bucket="main", option_id=option.system_id
    ))
    # A game's Guides and Notes, in all three buckets: the main row cites a
    # Guide Source value, which travels as (category, value).
    guide_source = _add(db, models.SystemOption(category="Guide Source", value="RT Guide"))
    _add(
        db,
        models.MediaSource(
            media_id=entries["game"].system_id, kind="guide", bucket="main",
            option_id=guide_source.system_id, url="https://guide.test/rt",
        ),
        models.MediaSource(
            media_id=entries["game"].system_id, kind="guide", bucket="other",
            name="RT notes", position=1,
        ),
        models.MediaSource(
            media_id=entries["game"].system_id, kind="guide", bucket="restricted",
            name="RT hidden guide", position=2,
        ),
    )
    _add(db, models.MediaContentLabel(media_id=anime.system_id, label_id=label.system_id))
    _add(db, models.SourceValue(
        media_id=anime.system_id, media_type="anime", source="mal", kind="genre",
        value="RT Action", first_seen_at=datetime(2026, 1, 2, 3, 4, 5),
        last_seen_at=datetime(2026, 2, 3, 4, 5, 6),
    ))
    _add(db, models.FranchiseContentLabel(franchise_id=franchise.system_id, label_id=label.system_id))
    _add(db, models.CollectionContentLabel(collection_id=collection.system_id, label_id=label.system_id))
    _add(db, models.SeriesContentLabel(series_id=series.system_id, label_id=label.system_id))
    _add(db, models.Seasonal(user_id=owner.id, seasonal="WIN 2026", my_rating="A"))
    _ = meme
    # The state every write path leaves: gated entries carry their label, and
    # a labelled entry its Label tag. Pull re-establishes both, so a fixture
    # without them would differ for reasons that are not the round trip.
    enforce_gated_label_invariants(db)
    reconcile_label_tags(db)
    db.commit()


def _empty_every_restored_table(db):
    tables = ", ".join(f'"{tab.model.__table__.name}"' for tab in SHEET_TABS)
    # A deferred constraint still pending blocks TRUNCATE; settle them first.
    db.execute(text("SET CONSTRAINTS ALL IMMEDIATE"))
    db.execute(text(f"TRUNCATE {tables} CASCADE"))
    db.commit()


def _comparable(tab_name, matrix):
    """The tab's rows as a sorted list of {header: cell}, minted columns left out."""
    headers = matrix[0]
    rows = [
        tuple(
            (h, cell) for h, cell in zip(headers, row)
            if (tab_name, h) not in NOT_TRAVELLING
        )
        for row in matrix[1:]
    ]
    return headers, sorted(rows)


def test_every_tab_carries_a_row(db_session, workbook, every_tab):
    backup.execute_backup(db_session)

    empty = [tab for tab in TAB_NAMES if len(workbook.get(tab, [])) < 2]
    assert empty == []


def test_backup_then_pull_into_an_empty_database_gives_back_every_row(
    db_session, workbook, every_tab
):
    backup.execute_backup(db_session)
    before = {tab: _comparable(tab, workbook[tab]) for tab in TAB_NAMES}

    _empty_every_restored_table(db_session)
    result = pull.execute_pull_all(db_session, may_restore_authz=True)
    assert result["unresolved_refs"] == []
    assert result["credit_conflicts"] == []
    guides = db_session.query(models.MediaSource).filter_by(kind="guide").all()
    assert {row.bucket for row in guides} == {"main", "other", "restricted"}

    workbook.clear()
    backup.execute_backup(db_session)
    after = {tab: _comparable(tab, workbook[tab]) for tab in TAB_NAMES}

    differing = [tab for tab in TAB_NAMES if before[tab] != after[tab]]
    for tab in differing:
        lost = set(before[tab][1]) - set(after[tab][1])
        gained = set(after[tab][1]) - set(before[tab][1])
        print(tab, "\n  before-only:", lost, "\n  after-only:", gained)
    assert differing == []
