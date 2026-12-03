"""
Pull across two databases that each minted their own UUIDs.

`system_option`, `person` and `studio` have no identity in the spreadsheet's
source data - they are DERIVED, minted row by row by the credit backfill and
by `extract_system_options`. Two databases that run that migration produce the
same natural keys under completely different `system_id`s. Resolved by
`system_id` alone, every one of the sheet's rows would miss and become an
INSERT: a second copy of the same option, which the unique index
`uq_system_option_value_normalised` refuses, rolling back the whole tab - or a
second copy of the same person or studio, which nothing refuses.

The parent tabs therefore fall back to the natural key and keep the LOCAL
uuid, and the tabs that point at them by raw uuid (`System Option Scope`,
`Person Role`) are remapped through the parent's own sheet tab. Person, studio
and publisher names are not unique, so their fallback pairs one sheet row with
one local row: never a local row the sheet carries under its own uuid, and
never one an earlier sheet row already took.

Requires PostgreSQL (the run's own database). See tests/api/conftest.py.
"""

import uuid

import pytest

from app import models
from app.services.pipelines import pull
from tests.api.conftest import role_id_for

OPTION_HEADERS = ["system_id", "category", "value", "sort_order", "remark"]
PERSON_HEADERS = [
    "system_id",
    "name_en",
    "name_cn",
    "name_jp",
    "name_alt",
    "gender",
]
STUDIO_HEADERS = ["system_id", "name_en", "name_cn", "name_jp", "name_alt", "my_rating"]
SCOPE_HEADERS = ["id", "option_id", "scope"]
USAGE_HEADERS = ["id", "option_id", "usage"]
ROLE_HEADERS = ["id", "person_id", "role", "scope"]


@pytest.fixture
def sheets(monkeypatch):
    """Feed execute_pull_specific fake tabs, keyed by tab name."""

    def _install(tabs):
        monkeypatch.setattr(pull, "get_all_raw_rows", lambda tab: tabs[tab])

    return _install


# --- The three derived-identity parent tabs --------------------------------


def test_option_with_a_foreign_uuid_updates_the_local_row(db_session, sheets):
    local = models.SystemOption(
        system_id=uuid.uuid4(), category="Studio", value="MAPPA", sort_order=0
    )
    db_session.add(local)
    db_session.flush()
    local_id = local.system_id

    # Same (category, value), under a uuid this database has never seen.
    sheets(
        {
            "System Options": [
                OPTION_HEADERS,
                [str(uuid.uuid4()), "Studio", "MAPPA", "7", "note"],
            ]
        }
    )

    result = pull.execute_pull_specific(db_session, "System Options", log_action=False)

    assert result["status"] == "success"
    rows = (
        db_session.query(models.SystemOption)
        .filter_by(category="Studio", value="MAPPA")
        .all()
    )
    assert len(rows) == 1
    assert rows[0].system_id == local_id
    assert rows[0].sort_order == 7


def test_person_with_a_foreign_uuid_updates_the_local_row(db_session, sheets):
    local = models.Person(system_id=uuid.uuid4(), name_cn="新房昭之")
    db_session.add(local)
    db_session.flush()
    local_id = local.system_id

    sheets(
        {
            "Person": [
                PERSON_HEADERS,
                [str(uuid.uuid4()), "", "新房昭之", "", "", "Male"],
            ]
        }
    )

    result = pull.execute_pull_specific(db_session, "Person", log_action=False)

    assert result["status"] == "success"
    rows = db_session.query(models.Person).filter_by(name_cn="新房昭之").all()
    assert len(rows) == 1
    assert rows[0].system_id == local_id
    # The sheet's old free text is folded onto the gender vocabulary on the
    # way in (app/utils/entity_vocab.py) - the cell still reached the row.
    assert rows[0].gender == "男"


def test_option_spelled_in_another_case_updates_the_local_row(db_session, sheets):
    """The option's natural key ignores case and surrounding spaces, as
    uq_system_option_value_normalised does: an exact match would miss and
    the INSERT would roll the tab back."""
    local = models.SystemOption(
        system_id=uuid.uuid4(), category="Studio", value="MAPPA", sort_order=0
    )
    db_session.add(local)
    db_session.flush()
    local_id = local.system_id

    sheets(
        {
            "System Options": [
                OPTION_HEADERS,
                [str(uuid.uuid4()), "Studio", " mappa", "7", "note"],
            ]
        }
    )

    result = pull.execute_pull_specific(db_session, "System Options", log_action=False)

    assert result["status"] == "success"
    rows = db_session.query(models.SystemOption).filter_by(category="Studio").all()
    assert [r.system_id for r in rows] == [local_id]
    assert rows[0].sort_order == 7


def test_two_sheet_people_of_one_name_take_one_local_row_each(db_session, sheets):
    """Names are not unique: the sheet may carry two people of one name. The
    first takes the local row, the second is a person of its own - never a
    second update of the same row, which would fold two people into one."""
    local = models.Person(system_id=uuid.uuid4(), name_cn="同名")
    db_session.add(local)
    db_session.flush()
    local_id = local.system_id
    second = uuid.uuid4()

    sheets(
        {
            "Person": [
                PERSON_HEADERS,
                [str(uuid.uuid4()), "", "同名", "", "", "Male"],
                [str(second), "", "同名", "", "", "Female"],
            ]
        }
    )

    result = pull.execute_pull_specific(db_session, "Person", log_action=False)

    assert result["status"] == "success"
    rows = {p.system_id: p for p in db_session.query(models.Person).filter_by(name_cn="同名")}
    assert set(rows) == {local_id, second}
    assert rows[local_id].gender == "男"
    assert rows[second].gender == "女"


def test_a_local_person_the_sheet_carries_is_not_taken_by_a_namesake(
    db_session, sheets
):
    """The local row has its own copy in the sheet, so a namesake under an
    unknown uuid is another person - inserted, not folded onto it."""
    local = models.Person(system_id=uuid.uuid4(), name_cn="同名")
    db_session.add(local)
    db_session.flush()
    local_id = local.system_id
    namesake = uuid.uuid4()

    sheets(
        {
            "Person": [
                PERSON_HEADERS,
                [str(namesake), "", "同名", "", "", "Female"],
                [str(local_id), "", "同名", "", "", "Male"],
            ]
        }
    )

    result = pull.execute_pull_specific(db_session, "Person", log_action=False)

    assert result["status"] == "success"
    rows = {p.system_id: p for p in db_session.query(models.Person).filter_by(name_cn="同名")}
    assert set(rows) == {local_id, namesake}
    assert rows[local_id].gender == "男"
    assert rows[namesake].gender == "女"


def test_studio_with_a_foreign_uuid_updates_the_local_row(db_session, sheets):
    # The sheet's my_rating is filed under the installation owner, so one has
    # to exist: without it the rating is reported unresolved and the
    # assertion below would depend on some earlier test having left an
    # account committed.
    owner = models.User(
        username="sheet-owner",
        hashed_password="!",
        role_id=role_id_for(db_session, "super"),
        is_installation_owner=True,
    )
    local = models.Studio(system_id=uuid.uuid4(), name_en="シャフト")
    db_session.add_all([owner, local])
    db_session.flush()
    local_id = local.system_id

    sheets(
        {
            "Studio": [
                STUDIO_HEADERS,
                [str(uuid.uuid4()), "シャフト", "", "", "", "A"],
            ]
        }
    )

    result = pull.execute_pull_specific(db_session, "Studio", log_action=False)

    assert result["status"] == "success"
    rows = db_session.query(models.Studio).filter_by(name_en="シャフト").all()
    assert len(rows) == 1
    assert rows[0].system_id == local_id
    # my_rating is not a column any more: an old sheet's value becomes the
    # installation owner's rating of the LOCAL studio (u1r2atings3).
    rating = db_session.query(models.UserRating).filter_by(studio_id=local_id).one()
    assert rating.my_rating == "A"
    assert rating.user_id == owner.id


def test_a_different_name_cn_is_a_different_studio(db_session, sheets):
    """
    The boundary of the natural key, stated on purpose.

    A studio's natural key is (name_en, name_cn, name_jp, name_alt), so a sheet
    row that fills in a name_cn the local row does not have is a DIFFERENT key
    and inserts rather than merging. Matching on name_en alone instead would
    silently fuse two studios that merely share an English name.
    """
    db_session.add(models.Studio(system_id=uuid.uuid4(), name_en="シャフト"))
    db_session.flush()

    sheets(
        {
            "Studio": [
                STUDIO_HEADERS,
                [str(uuid.uuid4()), "シャフト", "沙夫特", "", "", ""],
            ]
        }
    )

    result = pull.execute_pull_specific(db_session, "Studio", log_action=False)

    assert result["status"] == "success"
    rows = db_session.query(models.Studio).filter_by(name_en="シャフト").all()
    assert len(rows) == 2


def test_a_genuinely_new_option_still_inserts(db_session, sheets):
    """The natural-key fallback must not turn new rows into no-ops."""
    sheet_uuid = str(uuid.uuid4())
    sheets(
        {
            "System Options": [
                OPTION_HEADERS,
                [sheet_uuid, "Studio", "Kyoto Animation", "0", ""],
            ]
        }
    )

    result = pull.execute_pull_specific(db_session, "System Options", log_action=False)

    assert result["status"] == "success"
    rows = (
        db_session.query(models.SystemOption)
        .filter_by(category="Studio", value="Kyoto Animation")
        .all()
    )
    assert len(rows) == 1
    # Nothing local to reconcile against, so the sheet's uuid is adopted.
    assert str(rows[0].system_id) == sheet_uuid


# --- The two child tabs that cite a parent by raw uuid ---------------------


def test_scope_row_is_remapped_onto_the_local_option(db_session, sheets):
    local = models.SystemOption(
        system_id=uuid.uuid4(), category="Studio", value="MAPPA", sort_order=0
    )
    db_session.add(local)
    db_session.flush()
    local_id = local.system_id

    sheet_option_uuid = str(uuid.uuid4())
    sheets(
        {
            "System Options": [
                OPTION_HEADERS,
                [sheet_option_uuid, "Studio", "MAPPA", "0", ""],
            ],
            "System Option Scope": [SCOPE_HEADERS, ["", sheet_option_uuid, "anime"]],
        }
    )

    result = pull.execute_pull_specific(
        db_session, "System Option Scope", log_action=False
    )

    assert result["status"] == "success"
    scopes = db_session.query(models.SystemOptionScope).all()
    assert len(scopes) == 1
    assert scopes[0].option_id == local_id
    assert scopes[0].scope == "anime"


def test_person_role_row_is_remapped_onto_the_local_person(db_session, sheets):
    local = models.Person(system_id=uuid.uuid4(), name_cn="新房昭之")
    db_session.add(local)
    db_session.flush()
    local_id = local.system_id

    sheet_person_uuid = str(uuid.uuid4())
    sheets(
        {
            "Person": [
                PERSON_HEADERS,
                [sheet_person_uuid, "", "新房昭之", "", "", "Male"],
            ],
            "Person Role": [ROLE_HEADERS, ["", sheet_person_uuid, "director", "anime"]],
        }
    )

    result = pull.execute_pull_specific(db_session, "Person Role", log_action=False)

    assert result["status"] == "success"
    roles = db_session.query(models.PersonRole).all()
    assert len(roles) == 1
    assert roles[0].person_id == local_id
    assert roles[0].role == "director"


def test_only_one_of_two_namesakes_is_remapped_onto_the_local_person(
    db_session, sheets
):
    """The parent translation pairs rows as restoring the Person tab does:
    the first sheet person maps to the local one, the second to nothing (its
    role row is skipped and reported) rather than onto the same person."""
    local = models.Person(system_id=uuid.uuid4(), name_cn="同名")
    db_session.add(local)
    db_session.flush()
    local_id = local.system_id

    first, second = str(uuid.uuid4()), str(uuid.uuid4())
    sheets(
        {
            "Person": [
                PERSON_HEADERS,
                [first, "", "同名", "", "", ""],
                [second, "", "同名", "", "", ""],
            ],
            "Person Role": [
                ROLE_HEADERS,
                ["", first, "director", "anime"],
                ["", second, "composer", "anime"],
            ],
        }
    )

    result = pull.execute_pull_specific(db_session, "Person Role", log_action=False)

    roles = db_session.query(models.PersonRole).all()
    assert [(r.person_id, r.role) for r in roles] == [(local_id, "director")]
    assert any(second in ref for ref in result["unresolved_refs"])


def test_scope_row_ignores_the_sheets_integer_id(db_session, sheets):
    """
    `system_option_scope.id` is autoincrement, so it is minted per database
    too: the sheet's id=1 names a DIFFERENT row here. Honouring it updates
    that unrelated row's option_id and collides with uq_system_option_scope.
    These rows are identified by (option_id, scope), never by the sheet's id.
    """
    local = models.SystemOption(
        system_id=uuid.uuid4(), category="Studio", value="MAPPA", sort_order=0
    )
    db_session.add(local)
    db_session.flush()
    db_session.add(models.SystemOptionScope(option_id=local.system_id, scope="anime"))
    db_session.flush()

    sheet_option_uuid = str(uuid.uuid4())
    sheets(
        {
            "System Options": [
                OPTION_HEADERS,
                [sheet_option_uuid, "Studio", "MAPPA", "0", ""],
            ],
            # id=1 belongs to a different row in this database.
            "System Option Scope": [SCOPE_HEADERS, ["1", sheet_option_uuid, "anime"]],
        }
    )

    result = pull.execute_pull_specific(
        db_session, "System Option Scope", log_action=False
    )

    assert result["status"] == "success"
    scopes = db_session.query(models.SystemOptionScope).all()
    assert len(scopes) == 1
    assert scopes[0].option_id == local.system_id


def test_a_new_scope_for_a_known_option_still_inserts(db_session, sheets):
    """Ignoring the sheet's id must not collapse distinct scopes into one."""
    local = models.SystemOption(
        system_id=uuid.uuid4(), category="Studio", value="MAPPA", sort_order=0
    )
    db_session.add(local)
    db_session.flush()
    db_session.add(models.SystemOptionScope(option_id=local.system_id, scope="anime"))
    db_session.flush()

    sheet_option_uuid = str(uuid.uuid4())
    sheets(
        {
            "System Options": [
                OPTION_HEADERS,
                [sheet_option_uuid, "Studio", "MAPPA", "0", ""],
            ],
            "System Option Scope": [SCOPE_HEADERS, ["1", sheet_option_uuid, "manga"]],
        }
    )

    result = pull.execute_pull_specific(
        db_session, "System Option Scope", log_action=False
    )

    assert result["status"] == "success"
    scopes = db_session.query(models.SystemOptionScope).all()
    assert {s.scope for s in scopes} == {"anime", "manga"}


def test_usage_row_ignores_the_sheets_integer_id(db_session, sheets):
    """
    `system_option_usage.id` is autoincrement, so it is minted per database
    too: the sheet's id=1 names a DIFFERENT row here. Honouring it updates
    that unrelated row's option_id and collides with uq_system_option_usage.
    These rows are identified by (option_id, usage), never by the sheet's id.
    """
    local = models.SystemOption(
        system_id=uuid.uuid4(), category="Platform", value="Fox", sort_order=0
    )
    db_session.add(local)
    db_session.flush()
    db_session.add(models.SystemOptionUsage(option_id=local.system_id, usage="origin"))
    db_session.flush()

    sheet_option_uuid = str(uuid.uuid4())
    sheets(
        {
            "System Options": [
                OPTION_HEADERS,
                [sheet_option_uuid, "Platform", "Fox", "0", ""],
            ],
            # id=1 belongs to a different row in this database.
            "System Option Usage": [USAGE_HEADERS, ["1", sheet_option_uuid, "origin"]],
        }
    )

    result = pull.execute_pull_specific(
        db_session, "System Option Usage", log_action=False
    )

    assert result["status"] == "success"
    usages = db_session.query(models.SystemOptionUsage).all()
    assert len(usages) == 1
    assert usages[0].option_id == local.system_id


def test_person_role_ignores_the_sheets_integer_id(db_session, sheets):
    local = models.Person(system_id=uuid.uuid4(), name_cn="新房昭之")
    db_session.add(local)
    db_session.flush()
    db_session.add(
        models.PersonRole(person_id=local.system_id, role="director", scope="anime")
    )
    db_session.flush()

    sheet_person_uuid = str(uuid.uuid4())
    sheets(
        {
            "Person": [
                PERSON_HEADERS,
                [sheet_person_uuid, "", "新房昭之", "", "", "Male"],
            ],
            "Person Role": [ROLE_HEADERS, ["1", sheet_person_uuid, "director", "anime"]],
        }
    )

    result = pull.execute_pull_specific(db_session, "Person Role", log_action=False)

    assert result["status"] == "success"
    roles = db_session.query(models.PersonRole).all()
    assert len(roles) == 1
    assert roles[0].person_id == local.system_id


# --- Rows minted per database that cite STABLE entry ids -------------------
#
# media_relation and plan_next carry uuids of their own that each database
# minted (plan_next's came from the rewatch migration), but the entry ids they
# point AT come from the sheet and are the same everywhere. So only the row's
# own identity needs reconciling - there is no parent uuid to translate.

RELATION_HEADERS = [
    "system_id", "from_type", "from_id", "relation_type", "to_type", "to_id", "remark",
]
PLAN_HEADERS = ["system_id", "kind", "media_type", "scope", "target_id", "remark"]


def _plan_owner(db):
    """The account pull._restore_owner_id will stamp: the flag holder,
    created if absent. Never an admin-role account - the admin keeps no
    personal data and is never the installation owner."""
    owner = db.query(models.User).filter_by(is_installation_owner=True).first()
    if owner is None:
        from app.services.security import get_password_hash
        from tests.api.conftest import role_id_for

        owner = models.User(
            id=uuid.uuid4(),
            username="plan_owner",
            hashed_password=get_password_hash("x"),
            role_id=role_id_for(db, "super"),
            is_installation_owner=True,
        )
        db.add(owner)
        db.flush()
    return owner


def _plan_movie(db):
    """A real movie entry: the plan's owner column is a foreign key now."""
    franchise = models.Franchise(
        system_id=uuid.uuid4(),
        franchise_type="Movie",
        franchise_name_en=f"Pull Plan Franchise {uuid.uuid4()}",
    )
    db.add(franchise)
    db.flush()
    movie = models.Movies(
        system_id=uuid.uuid4(),
        franchise_id=franchise.system_id,
        movie_name_en="Pull Plan Movie",
    )
    db.add(movie)
    db.flush()
    return movie



def test_relation_with_a_foreign_uuid_updates_the_local_row(db_session, sheets):
    # Real entries: both ends are foreign keys onto media.
    from_id = _plan_movie(db_session).system_id
    to_id = _plan_movie(db_session).system_id
    local = models.MediaRelation(
        system_id=uuid.uuid4(),
        from_type="movie",
        from_id=from_id,
        relation_type="sequel",
        to_type="movie",
        to_id=to_id,
    )
    db_session.add(local)
    db_session.flush()
    local_id = local.system_id

    sheets(
        {
            "Media Relation": [
                RELATION_HEADERS,
                [
                    str(uuid.uuid4()), "movie", str(from_id), "sequel",
                    "movie", str(to_id), "covers ep 1-12",
                ],
            ]
        }
    )

    result = pull.execute_pull_specific(db_session, "Media Relation", log_action=False)

    assert result["status"] == "success"
    rows = db_session.query(models.MediaRelation).all()
    assert len(rows) == 1
    assert rows[0].system_id == local_id
    assert rows[0].remark == "covers ep 1-12"


def test_relation_naming_an_unknown_entry_is_skipped_not_fatal(db_session, sheets):
    """
    A sheet row whose end is not an entry here would violate the foreign key
    and roll back the whole tab at commit. It is skipped and reported, and
    the good row beside it - which makes this test bite - still lands.
    """
    from_id = _plan_movie(db_session).system_id
    to_id = _plan_movie(db_session).system_id
    gone = uuid.uuid4()

    sheets(
        {
            "Media Relation": [
                RELATION_HEADERS,
                [
                    str(uuid.uuid4()), "movie", str(from_id), "sequel",
                    "movie", str(to_id), "",
                ],
                [
                    str(uuid.uuid4()), "movie", str(from_id), "adaptation",
                    "manga", str(gone), "",
                ],
                # A real id filed under a type that is not its own.
                [
                    str(uuid.uuid4()), "anime", str(to_id), "related",
                    "movie", str(from_id), "",
                ],
            ]
        }
    )

    result = pull.execute_pull_specific(db_session, "Media Relation", log_action=False)

    assert result["status"] == "success"
    rows = db_session.query(models.MediaRelation).all()
    assert [(r.from_id, r.relation_type, r.to_id) for r in rows] == [
        (from_id, "sequel", to_id)
    ]
    assert result["rows_skipped"] == 2
    assert any(str(gone) in ref for ref in result["unresolved_refs"])


def test_plan_next_with_a_foreign_uuid_updates_the_local_row(db_session, sheets):
    owner = _plan_owner(db_session)
    target = _plan_movie(db_session).system_id
    local = models.PlanNext(
        system_id=uuid.uuid4(),
        user_id=owner.id,
        kind="next",
        media_type="movie",
        media_id=target,
    )
    db_session.add(local)
    db_session.flush()
    local_id = local.system_id

    sheets(
        {
            "Plan Next": [
                PLAN_HEADERS,
                [str(uuid.uuid4()), "next", "movie", "entry", str(target), "soon"],
            ]
        }
    )

    result = pull.execute_pull_specific(db_session, "Plan Next", log_action=False)

    assert result["status"] == "success"
    rows = db_session.query(models.PlanNext).all()
    assert len(rows) == 1
    assert rows[0].system_id == local_id
    assert rows[0].remark == "soon"


def test_a_different_kind_is_a_different_plan_row(db_session, sheets):
    """kind is part of the key: queued and rewatch coexist for one target."""
    owner = _plan_owner(db_session)
    target = _plan_movie(db_session).system_id
    db_session.add(
        models.PlanNext(
            system_id=uuid.uuid4(),
            user_id=owner.id,
            kind="next",
            media_type="movie",
            media_id=target,
        )
    )
    db_session.flush()

    sheets(
        {
            "Plan Next": [
                PLAN_HEADERS,
                [str(uuid.uuid4()), "rewatch", "movie", "entry", str(target), ""],
            ]
        }
    )

    result = pull.execute_pull_specific(db_session, "Plan Next", log_action=False)

    assert result["status"] == "success"
    assert {r.kind for r in db_session.query(models.PlanNext).all()} == {
        "next",
        "rewatch",
    }


def test_scope_row_for_an_unknown_option_is_skipped_not_crashed(db_session, sheets):
    """A dangling parent reference drops the row, like every other FK miss."""
    orphan = str(uuid.uuid4())
    sheets(
        {
            "System Options": [OPTION_HEADERS],
            "System Option Scope": [SCOPE_HEADERS, ["", orphan, "anime"]],
        }
    )

    result = pull.execute_pull_specific(
        db_session, "System Option Scope", log_action=False
    )

    assert result["status"] == "success"
    assert db_session.query(models.SystemOptionScope).count() == 0


# --- Game Copy -------------------------------------------------------------

GAME_COPY_HEADERS = [
    "system_id",
    "game_id",
    "storefront",
    "ownership",
    "copy_format",
    "acquisition",
    "price_paid",
    "price_currency",
    "acquired_date",
    "remark",
    "position",
]


def test_game_copy_with_a_foreign_uuid_is_another_copy(
    db_session, sheets, owner_user
):
    """A Game Copy row is matched by its id only. One account may hold
    several copies of a game on one storefront and format, so the same
    (game, storefront, format) under an unknown uuid is a copy of its own,
    inserted under the sheet's uuid beside the local one."""
    game = models.Game(system_id=uuid.uuid4(), game_name_en="Test Game")
    db_session.add(game)
    db_session.flush()

    # The owner is part of the natural key since Task 19, and the pull assigns
    # every restored row to the acting user - which is owner_user here.
    local = models.GameCopy(
        system_id=uuid.uuid4(),
        user_id=owner_user.id,
        game_id=game.system_id,
        storefront="Steam",
        copy_format="Digital",
        ownership="Owned",
    )
    db_session.add(local)
    db_session.flush()
    local_id = local.system_id
    sheet_id = uuid.uuid4()

    # The same storefront and format, under a uuid this database has never seen.
    sheets(
        {
            "Game Copy": [
                GAME_COPY_HEADERS,
                [
                    str(sheet_id),
                    str(game.system_id),
                    "Steam",
                    "Owned",
                    "Digital",
                    "Bought",
                    "25.49",
                    "USD",
                    "2024-06-12",
                    "",
                    "1",
                ],
            ]
        }
    )

    result = pull.execute_pull_specific(db_session, "Game Copy", log_action=False)

    assert result["status"] == "success"
    rows = {
        c.system_id: c
        for c in db_session.query(models.GameCopy).filter_by(game_id=game.system_id)
    }
    assert set(rows) == {local_id, sheet_id}
    assert rows[local_id].acquisition is None
    assert rows[sheet_id].acquisition == "Bought"


def test_game_copy_with_a_known_uuid_updates_that_copy(
    db_session, sheets, owner_user
):
    """The mirror: the same row under the local copy's own id updates it."""
    game = models.Game(system_id=uuid.uuid4(), game_name_en="Test Game")
    db_session.add(game)
    db_session.flush()
    local = models.GameCopy(
        system_id=uuid.uuid4(),
        user_id=owner_user.id,
        game_id=game.system_id,
        storefront="Steam",
        copy_format="Digital",
        ownership="Owned",
    )
    db_session.add(local)
    db_session.flush()
    local_id = local.system_id

    sheets(
        {
            "Game Copy": [
                GAME_COPY_HEADERS,
                [
                    str(local_id), str(game.system_id), "Steam", "Owned",
                    "Digital", "Bought", "25.49", "USD", "2024-06-12", "", "1",
                ],
            ]
        }
    )

    result = pull.execute_pull_specific(db_session, "Game Copy", log_action=False)

    assert result["status"] == "success"
    rows = db_session.query(models.GameCopy).filter_by(game_id=game.system_id).all()
    assert [c.system_id for c in rows] == [local_id]
    assert rows[0].acquisition == "Bought"


def test_with_no_installation_owner_pull_names_the_skipped_rows(db_session, sheets):
    """Only the seeded admin and the shared accounts exist, so there is no
    owner to file a plan row under. Pull skips it and says why by name, not
    as an ordinary bad row."""
    target = _plan_movie(db_session).system_id
    row = [str(uuid.uuid4()), "next", "movie", "entry", str(target), ""]
    sheets({"Plan Next": [PLAN_HEADERS, row]})

    result = pull.execute_pull_specific(db_session, "Plan Next", log_action=False)

    assert result["owner_missing"] == 1
    assert "Plan Next: no installation owner: 1 row(s) skipped" in result["unresolved_refs"]
    assert db_session.query(models.PlanNext).count() == 0

    # The mirror: once an owner exists, the same sheet restores the row and
    # reports nothing missing.
    owner = _plan_owner(db_session)
    result = pull.execute_pull_specific(db_session, "Plan Next", log_action=False)
    assert result["owner_missing"] == 0
    assert [r.user_id for r in db_session.query(models.PlanNext).all()] == [owner.id]


CASTING_HEADERS = ["system_id", "character_id", "media_type", "entry_id", "position"]
VOICE_HEADERS = ["system_id", "casting_id", "media_type", "entry_id", "person_id"]


def test_cast_rows_and_voices_of_an_unknown_media_entry_are_skipped_not_fatal(
    db_session, sheets, character, person
):
    """
    fk_casting_media would roll back the whole tab at commit. The row naming
    a media entry this database does not hold is skipped and reported, and so
    is its voice; the good rows beside them - which make this test bite -
    still land.
    """
    anime = models.Anime(system_id=uuid.uuid4(), anime_name_en="Cast Here")
    db_session.add(anime)
    db_session.flush()
    gone = uuid.uuid4()
    kept_id, lost_id = uuid.uuid4(), uuid.uuid4()

    sheets(
        {
            "Character Casting": [
                CASTING_HEADERS,
                [str(kept_id), str(character.system_id), "anime", str(anime.system_id), "0"],
                [str(lost_id), str(character.system_id), "anime", str(gone), "0"],
            ],
            "Character Casting Voice": [
                VOICE_HEADERS,
                [str(uuid.uuid4()), str(kept_id), "anime", str(anime.system_id), str(person.system_id)],
                [str(uuid.uuid4()), str(lost_id), "anime", str(gone), str(person.system_id)],
            ],
        }
    )

    casts = pull.execute_pull_specific(db_session, "Character Casting", log_action=False)
    voices = pull.execute_pull_specific(
        db_session, "Character Casting Voice", log_action=False
    )

    assert casts["status"] == "success"
    assert voices["status"] == "success"
    assert [c.system_id for c in db_session.query(models.CharacterCasting)] == [kept_id]
    assert db_session.query(models.CharacterCastingVoice).count() == 1
    assert casts["rows_skipped"] == 1
    assert voices["rows_skipped"] == 1
    assert any(str(gone) in ref for ref in casts["unresolved_refs"])
