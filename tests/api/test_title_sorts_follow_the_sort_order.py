"""
Lists sorted by title sort by the sort name - EN, Romaji, CN, Alt, JP, KR,
the first filled (app/utils/name_order.py) - not by the name shown.

Every pair is named so that the two orders disagree: "Alpha" shows as 甲 and
"Beta" as 乙, and 乙 sorts before 甲, so a list sorted by the name shown puts
Beta first while the sort order puts Alpha first.

Requires PostgreSQL (the run's own database). See tests/api/conftest.py.
"""


from app import models
from app.services.domain.alone_groups import find_alone_groups
from app.services.domain.order import build_release_items, list_candidate_entries
from app.services.domain.structure_checks import find_without_franchise

ALPHA = {"cn": "甲", "en": "Alpha"}
BETA = {"cn": "乙", "en": "Beta"}


def _anime(db, names, **fields):
    row = models.Anime(anime_name_cn=names["cn"], anime_name_en=names["en"], **fields)
    db.add(row)
    db.flush()
    return row


def _franchise(db, names):
    row = models.Franchise(
        franchise_name_cn=names["cn"], franchise_name_en=names["en"], franchise_type="Anime"
    )
    db.add(row)
    db.flush()
    return row


def test_the_names_disagree_between_the_orders():
    """The premise: by the name shown Beta comes first."""
    assert sorted([ALPHA["cn"], BETA["cn"]]) == [BETA["cn"], ALPHA["cn"]]


def test_single_entry_groups_sort_by_sort_name(db_session):
    beta = _franchise(db_session, BETA)
    alpha = _franchise(db_session, ALPHA)
    _anime(db_session, {"cn": "一", "en": "One"}, franchise_id=beta.system_id)
    _anime(db_session, {"cn": "二", "en": "Two"}, franchise_id=alpha.system_id)

    rows = [
        r for r in find_alone_groups(db_session)["franchise"]
        if r["system_id"] in (alpha.system_id, beta.system_id)
    ]

    assert [r["display_name"] for r in rows] == ["甲", "乙"]


def test_media_entries_and_series_without_a_franchise_sort_by_sort_name(db_session):
    beta = _anime(db_session, BETA)
    alpha = _anime(db_session, ALPHA)
    for names in (BETA, ALPHA):
        db_session.add(
            models.Series(series_name_cn=names["cn"], series_name_en=names["en"])
        )
    db_session.flush()

    report = find_without_franchise(db_session, None)

    ids = {str(alpha.system_id), str(beta.system_id)}
    assert [e["name"] for e in report["entries"] if e["system_id"] in ids] == ["甲", "乙"]
    names = [s["name"] for s in report["series"] if s["name"] in ("甲", "乙")]
    assert names == ["甲", "乙"]


def test_order_candidates_and_release_items_sort_by_sort_name(db_session):
    franchise = _franchise(db_session, {"cn": "系列", "en": "Saga"})
    _anime(db_session, BETA, franchise_id=franchise.system_id)
    _anime(db_session, ALPHA, franchise_id=franchise.system_id)

    candidates = list_candidate_entries(db_session, [franchise.system_id])
    items = build_release_items(db_session, [franchise.system_id])

    assert [c["display_name"] for c in candidates] == ["甲", "乙"]
    assert [i["display_name"] for i in items] == ["甲", "乙"]


def test_a_plan_row_carries_its_target_sort_name(super_client, db_session):
    franchise = _franchise(db_session, ALPHA)
    created = super_client.post(
        "/api/plan-next/",
        json={"scope": "franchise", "target_id": str(franchise.system_id),
              "media_type": "anime"},
    )
    assert created.status_code in (200, 201), created.text

    rows = super_client.get("/api/plan-next/").json()
    row = next(r for r in rows if r["target_id"] == str(franchise.system_id))
    assert (row["display_name"], row["sort_name"]) == ("甲", "Alpha")
