"""Book units round-trip through the media router factory."""

import uuid


def _book_payload(franchise_for, **overrides):
    payload = {
        "book_name_cn": "測試小說",
        "franchise_id": str(franchise_for("book").system_id),
        "type": "網路小說",
        "units": [
            {"unit_kind": "arc", "position": 1, "unit_key": "arc 1", "ch_count": 100},
            {"unit_kind": "arc", "position": 2, "unit_key": "arc 2", "ch_count": 112},
        ],
    }
    payload.update(overrides)
    return payload


def test_create_persists_units_and_leaves_the_totals_as_typed(owner_client, franchise_for):
    resp = owner_client.post(
        "/api/book/", json=_book_payload(franchise_for, arc_fin=1, ch_fin_in_arc=101, arc_total=5)
    )
    assert resp.status_code == 201
    body = resp.json()

    assert len(body["units"]) == 2
    # Typed or blank, never the arc rows' count or chapter sum.
    assert body["arc_total"] == 5
    assert body["ch_total"] is None
    assert body["ch_fin"] == 201
    assert body["units"][0]["display_key"] == "arc 1"


def test_update_inserts_updates_and_deletes_in_one_request(owner_client, franchise_for):
    created = owner_client.post("/api/book/", json=_book_payload(franchise_for)).json()
    keep, drop = created["units"][0], created["units"][1]

    resp = owner_client.put(
        f"/api/book/{created['system_id']}",
        json={
            "book_name_cn": "測試小說",
            "type": "網路小說",
            "franchise_id": created["franchise_id"],
            "units": [
                # updated in place
                {
                    "system_id": keep["system_id"],
                    "unit_kind": "arc",
                    "position": 1,
                    "unit_key": "arc 1",
                    "ch_count": 105,
                },
                # inserted
                {"unit_kind": "arc", "position": 2, "unit_key": "arc 2b", "ch_count": 50},
            ],
        },
    )
    assert resp.status_code == 200
    body = resp.json()

    ids = {u["system_id"] for u in body["units"]}
    assert keep["system_id"] in ids       # kept and updated
    assert drop["system_id"] not in ids   # omitted, therefore deleted
    assert len(body["units"]) == 2
    assert [u["ch_count"] for u in body["units"]] == [105, 50]
    assert body["ch_total"] is None   # never derived from the rows


def test_patching_the_cursor_rolls_over(owner_client, franchise_for):
    created = owner_client.post(
        "/api/book/", json=_book_payload(franchise_for, arc_fin=1, ch_fin_in_arc=0)
    ).json()

    resp = owner_client.patch(
        f"/api/book/{created['system_id']}", json={"ch_fin_in_arc": 112}
    )
    assert resp.status_code == 200
    body = resp.json()

    assert body["arc_fin"] == 2
    assert body["ch_fin_in_arc"] == 0
    assert body["ch_fin"] == 212


def test_patch_saves_units_not_just_the_cursor(owner_client, franchise_for):
    """PATCH /api/book/{id} carrying `units` must actually write the rows and
    re-derive progress from them, not silently discard the key.

    Regression coverage for the detail-page Units editor, which patches the
    whole book (including `units`) rather than PUTting it."""
    created = owner_client.post("/api/book/", json=_book_payload(franchise_for)).json()
    keep, drop = created["units"][0], created["units"][1]

    resp = owner_client.patch(
        f"/api/book/{created['system_id']}",
        json={
            "units": [
                {
                    "system_id": keep["system_id"],
                    "unit_kind": "arc",
                    "position": 1,
                    "unit_key": "arc 1",
                    "ch_count": 150,
                },
                {"unit_kind": "arc", "position": 2, "unit_key": "arc 2b", "ch_count": 60},
            ]
        },
    )
    assert resp.status_code == 200
    body = resp.json()

    ids = {u["system_id"] for u in body["units"]}
    assert keep["system_id"] in ids       # kept and updated
    assert drop["system_id"] not in ids   # omitted, therefore deleted
    assert len(body["units"]) == 2
    # ch_count changed on the kept row and the inserted row's count is new;
    # ch_total is the work's own and stays as it was.
    assert [u["ch_count"] for u in body["units"]] == [150, 60]
    assert body["ch_total"] is None


def test_deleting_a_book_removes_its_units(owner_client, db_session, franchise_for):
    from app import models

    created = owner_client.post("/api/book/", json=_book_payload(franchise_for)).json()
    book_id = uuid.UUID(created["system_id"])

    assert owner_client.delete(f"/api/book/{book_id}").status_code == 200

    remaining = (
        db_session.query(models.BookUnit)
        .filter(models.BookUnit.book_id == book_id)
        .count()
    )
    assert remaining == 0


def test_volume_units_do_not_touch_volume_counters(owner_client, franchise_for):
    resp = owner_client.post(
        "/api/book/",
        json={
            "book_name_cn": "輕小說",
            "franchise_id": str(franchise_for("book").system_id),
            "type": "輕小說",
            "vol_fin": 9,
            "vol_total_original": 12,
            "units": [
                {"unit_kind": "volume", "position": 1, "name_cn": "第一卷"},
                {"unit_kind": "volume", "position": 2, "name_cn": "第二卷"},
            ],
        },
    )
    body = resp.json()
    # Decision B: naming two volumes must not redefine the denominator.
    assert body["vol_fin"] == 9
    assert body["vol_total_original"] == 12
    assert len(body["units"]) == 2


def test_listing_books_does_not_n_plus_one(owner_client, test_engine, franchise_for):
    from sqlalchemy import event

    for _ in range(3):
        owner_client.post("/api/book/", json=_book_payload(franchise_for))

    units, ratings = [], []

    def record(conn, cursor, statement, params, context, executemany):
        # user_book_unit_rating contains "book_unit" as a substring, so the
        # two have to be told apart rather than counted together.
        if "user_book_unit_rating" in statement:
            ratings.append(statement)
        elif "book_unit" in statement:
            units.append(statement)

    event.listen(test_engine, "before_cursor_execute", record)
    try:
        resp = owner_client.get("/api/book/")
    finally:
        event.remove(test_engine, "before_cursor_execute", record)

    assert resp.status_code == 200
    # selectinload issues exactly one query for all books' units, not one
    # query per book; three books would give three if it were N+1.
    assert len(units) == 1
    # attach_unit_ratings adds exactly one more for every unit on the page,
    # not one per unit and not one per book.
    assert len(ratings) == 1


# --- per-unit rating --------------------------------------------------------
# A unit's rating is the reader's own (user_book_unit_rating), written by
# PUT /api/me/book-units/{unit_id}; the catalogue units write ignores it.
# tests/api/test_book_unit_rating_is_personal.py holds the rest.


def test_a_units_save_ignores_a_unit_rating(owner_client, franchise_for):
    resp = owner_client.post(
        "/api/book/",
        json=_book_payload(
            franchise_for,
            units=[
                {"unit_kind": "arc", "position": 1, "unit_key": "arc 1", "ch_count": 100, "my_rating": "S"},
                {"unit_kind": "arc", "position": 2, "unit_key": "arc 2", "ch_count": 112},
            ]
        ),
    )
    assert resp.status_code == 201
    units = resp.json()["units"]
    assert [u["my_rating"] for u in units] == [None, None]


def test_a_readers_unit_rating_does_not_touch_the_books_own_rating(
    owner_client, user_client, franchise_for
):
    created = owner_client.post("/api/book/", json=_book_payload(franchise_for)).json()
    unit_id = created["units"][0]["system_id"]
    r = user_client.put(f"/api/me/book-units/{unit_id}", json={"my_rating": "S"})
    assert r.status_code == 200, r.text

    body = user_client.get(f"/api/book/{created['system_id']}").json()
    assert body["units"][0]["my_rating"] == "S"
    assert body["my_rating"] is None


def test_a_volume_row_can_be_rated_too(owner_client, user_client, franchise_for):
    created = owner_client.post(
        "/api/book/",
        json=_book_payload(
            franchise_for,
            type="輕小說",
            units=[{"unit_kind": "volume", "position": 1, "name_cn": "第一卷"}],
        ),
    ).json()
    unit_id = created["units"][0]["system_id"]
    user_client.put(f"/api/me/book-units/{unit_id}", json={"my_rating": "A+"})

    body = user_client.get(f"/api/book/{created['system_id']}").json()
    assert body["units"][0]["my_rating"] == "A+"
    assert body["units"][0]["display_key"] == "Vol 1"


# --- unit kinds checked against the type (check_book_unit_kinds) ------------
# 輕小說 and 小說 take volume only; 網路小說 arc only; 短篇集, 指南/設定集 and
# 其他 volume, story and chapter. Only what a save changes is checked.


def test_a_unit_kind_the_type_does_not_take_is_refused(owner_client, franchise_for):
    refused = owner_client.post(
        "/api/book/",
        json=_book_payload(
            franchise_for,
            type="輕小說", units=[{"unit_kind": "arc", "position": 1, "ch_count": 3}]
        ),
    )
    assert refused.status_code == 422
    assert "holds volume units, not arc" in refused.json()["detail"]
    # The mirror: the same unit under a type that takes arcs is accepted.
    assert owner_client.post("/api/book/", json=_book_payload(franchise_for)).status_code == 201


def test_a_unit_kind_off_its_list_is_refused(owner_client, franchise_for):
    refused = owner_client.post(
        "/api/book/",
        json=_book_payload(franchise_for, units=[{"unit_kind": "tankobon", "position": 1}]),
    )
    assert refused.status_code == 422
    assert "Unit kind 'tankobon' is not on its list" in refused.json()["detail"]


def test_a_type_change_that_would_leave_disallowed_units_is_refused(owner_client, franchise_for):
    created = owner_client.post("/api/book/", json=_book_payload(franchise_for)).json()
    refused = owner_client.patch(
        f"/api/book/{created['system_id']}", json={"type": "小說"}
    )
    assert refused.status_code == 422
    assert "A 小說 holds volume units, not arc" in refused.json()["detail"]
    # Retyped together with units that fit it, the save goes through.
    retyped = owner_client.patch(
        f"/api/book/{created['system_id']}",
        json={"type": "小說", "units": [{"unit_kind": "volume", "position": 1}]},
    )
    assert retyped.status_code == 200, retyped.text


def test_an_unchanged_unit_under_an_unchanged_type_is_not_blocked(
    owner_client, db_session, franchise_for
):
    from app import models

    created = owner_client.post("/api/book/", json=_book_payload(franchise_for)).json()
    unit_id = created["units"][0]["system_id"]
    # A stored unit the type does not take (a Pull restored it).
    unit = db_session.get(models.BookUnit, uuid.UUID(unit_id))
    unit.unit_kind = "volume"
    unit.ch_count = None
    db_session.commit()

    units = [
        {"system_id": unit_id, "unit_kind": "volume", "position": 1},
        {"unit_kind": "arc", "position": 2, "unit_key": "arc 2", "ch_count": 10},
    ]
    saved = owner_client.put(
        f"/api/book/{created['system_id']}",
        json={
            "book_name_cn": "測試小說",
            "type": "網路小說",
            "franchise_id": created["franchise_id"],
            "units": units,
        },
    )
    assert saved.status_code == 200, saved.text
    # A save not carrying units at all passes too.
    saved = owner_client.patch(
        f"/api/book/{created['system_id']}", json={"book_name_en": "x"}
    )
    assert saved.status_code == 200, saved.text
    # The mirror: changing a unit to a kind the type does not take is refused.
    units[1]["unit_kind"] = "story"
    refused = owner_client.put(
        f"/api/book/{created['system_id']}",
        json={
            "book_name_cn": "測試小說",
            "type": "網路小說",
            "franchise_id": created["franchise_id"],
            "units": units,
        },
    )
    assert refused.status_code == 422
