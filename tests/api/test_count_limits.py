"""
Counts and totals on a person's edit: below 0 is refused, and so is progress
above the total the row displays.

Every refusal below has its mirror beside it - the same row and total one
step inside the limit - so a green refusal is the limit's doing and not a
write failing for some other reason. A refusal on a blank total cannot be
shown, so each refusal test sets its total explicitly.

A refused write rolls the session back, as a refused entry write always
has, so every test commits what it seeds first: the test session's commit
is a savepoint, and the rollback then undoes only the refused write.

Requires PostgreSQL (the run's own database). See tests/api/conftest.py.
"""

import uuid

import pytest
from pydantic import ValidationError

from app import models
from app.schemas.anime import AnimeCreate, AnimeResponse, AnimeUpdate
from app.schemas.anime_movie import AnimeMovieCreate
from app.schemas.book import BookCreate, BookUnitWrite
from app.schemas.cartoon import CartoonCreate
from app.schemas.comic import ComicCreate
from app.schemas.counts import NonNegativeCounts
from app.schemas.game import GameCreate
from app.schemas.h_comic import HComicCreate
from app.schemas.h_game import HGameCreate
from app.schemas.hentai import HentaiCreate
from app.schemas.manga import MangaCreate, MangaUpdate
from app.schemas.movie import MovieCreate
from app.schemas.order import OrderItemCreate, OrderItemUpdate
from app.schemas.tv_show import TVShowCreate
from app.services.rbac.permissions import PERM_SELF_LIST
from app.services.rbac.seed import default_guest_permissions
from tests.api.conftest import make_viewer

# ---------------------------------------------------------------------------
# Below 0, on the write schemas
# ---------------------------------------------------------------------------

REQUIRED = {HComicCreate: {"region": "JP"}}

NEGATIVE_CASES = [
    (AnimeCreate, "ep_total", "Episode total"),
    (AnimeCreate, "ep_previous", "Previous episodes"),
    (AnimeCreate, "ep_fin", "Episodes watched"),
    (AnimeCreate, "runtime_min", "Runtime"),
    (AnimeUpdate, "ep_total", "Episode total"),
    (AnimeMovieCreate, "length_min", "Runtime"),
    (MovieCreate, "length_min", "Runtime"),
    (TVShowCreate, "ep_total", "Episode total"),
    (CartoonCreate, "ep_fin", "Episodes watched"),
    (HentaiCreate, "ep_total", "Episode total"),
    (MangaCreate, "vol_total", "Volume total"),
    (MangaCreate, "vol_fin_page", "Page in the current volume"),
    (MangaUpdate, "ch_fin", "Chapters read"),
    (BookCreate, "vol_total_tw", "TW volume total"),
    (BookCreate, "arc_total", "Arc total"),
    (BookCreate, "ch_fin_in_arc", "Chapters in the current arc"),
    (ComicCreate, "issue_total", "Issue total"),
    (GameCreate, "achievements_total", "Achievements total"),
    (HGameCreate, "achievements_earned", "Achievements earned"),
    (HComicCreate, "page_total", "Page total"),
    (HComicCreate, "ch_behind", "Chapters behind"),
    (OrderItemCreate, "ep_start", "Start episode"),
    (OrderItemUpdate, "ep_end", "End episode"),
    (OrderItemCreate, "position", "Position"),
]


@pytest.mark.parametrize("schema, field, label", NEGATIVE_CASES)
def test_a_write_schema_refuses_below_0(schema, field, label):
    with pytest.raises(ValidationError) as refused:
        schema(**REQUIRED.get(schema, {}), **{field: -1})
    errors = refused.value.errors()
    assert [e["loc"] for e in errors] == [(field,)]
    assert errors[0]["msg"] == f"Value error, {label} cannot be below 0."


@pytest.mark.parametrize("schema, field, label", NEGATIVE_CASES)
def test_a_write_schema_takes_0(schema, field, label):
    """Mirror: 0 is the floor, not past it."""
    assert getattr(schema(**REQUIRED.get(schema, {}), **{field: 0}), field) == 0


@pytest.mark.parametrize("field, label", [("position", "Position"), ("ch_count", "Chapter count")])
def test_a_book_unit_refuses_below_0(field, label):
    base = {"unit_kind": "arc", "position": 1}
    with pytest.raises(ValidationError) as refused:
        BookUnitWrite(**{**base, field: -1})
    assert refused.value.errors()[0]["msg"] == f"Value error, {label} cannot be below 0."
    assert getattr(BookUnitWrite(**{**base, field: 0}), field) == 0


def test_a_response_schema_serves_a_stored_negative():
    """A Pull keeps what the sheet held, so a read must never refuse it: the
    check is mixed into the write schemas only."""
    assert issubclass(AnimeCreate, NonNegativeCounts)
    assert not issubclass(AnimeResponse, NonNegativeCounts)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def member(db_session, client):
    """A signed-in member holding self.list; `client` acts as them. The
    account itself, for the rows a test seeds."""
    make_viewer(
        db_session, client, "limit-member", default_guest_permissions() | {PERM_SELF_LIST}
    )
    db_session.commit()
    return db_session.query(models.User).filter_by(username="limit-member").one()


def _anime(db_session, franchise, **fields):
    entry = models.Anime(
        system_id=uuid.uuid4(),
        franchise_id=franchise.system_id,
        anime_name_en=f"Limit {uuid.uuid4().hex[:6]}",
        airing_type="TV",
        **fields,
    )
    db_session.add(entry)
    db_session.commit()
    return entry


def _row(db_session, user, entry, **fields):
    row = models.UserMediaList(
        system_id=uuid.uuid4(), user_id=user.id, media_id=entry.system_id, **fields
    )
    db_session.add(row)
    db_session.commit()
    return row


def _put(client, entry, **payload):
    return client.put(f"/api/me/list/{entry.system_id}", json=payload)


# ---------------------------------------------------------------------------
# Below 0, on the raw-dict paths
# ---------------------------------------------------------------------------


def test_the_list_route_refuses_below_0(client, member, db_session, sample_franchise):
    entry = _anime(db_session, sample_franchise, ep_total=12)
    refused = _put(client, entry, ep_fin=-1)
    assert refused.status_code == 422
    assert refused.json()["detail"] == "Episodes watched cannot be below 0."
    assert _put(client, entry, ep_fin=0).status_code == 200


def test_a_patch_refuses_a_negative_total(owner_client, db_session, sample_franchise):
    entry = _anime(db_session, sample_franchise, ep_total=12)
    refused = owner_client.patch(f"/api/anime/{entry.system_id}", json={"ep_previous": -1})
    assert refused.status_code == 422
    assert refused.json()["detail"] == "Previous episodes cannot be below 0."
    assert entry.ep_previous is None
    accepted = owner_client.patch(f"/api/anime/{entry.system_id}", json={"ep_previous": 0})
    assert accepted.status_code == 200, accepted.text


@pytest.mark.parametrize(
    "unit, message",
    [
        ({"unit_kind": "arc", "position": -1, "ch_count": 5}, "Position cannot be below 0."),
        ({"unit_kind": "arc", "position": 1, "ch_count": -5}, "Chapter count cannot be below 0."),
    ],
)
def test_a_patch_refuses_a_negative_unit(owner_client, db_session, franchise_for, unit, message):
    franchise_id = str(franchise_for("book").system_id)
    db_session.commit()
    created = owner_client.post(
        "/api/book/", json={"book_name_cn": "負數", "type": "網路小說", "franchise_id": franchise_id}
    ).json()
    refused = owner_client.patch(f"/api/book/{created['system_id']}", json={"units": [unit]})
    assert refused.status_code == 422
    assert refused.json()["detail"] == message
    fine = {**unit, "position": 1, "ch_count": 5}
    accepted = owner_client.patch(f"/api/book/{created['system_id']}", json={"units": [fine]})
    assert accepted.status_code == 200, accepted.text


# ---------------------------------------------------------------------------
# Progress above total: one-counter types
# ---------------------------------------------------------------------------


def test_the_tracker_refuses_episodes_above_the_total(client, member, db_session, sample_franchise):
    entry = _anime(db_session, sample_franchise, ep_total=12)
    refused = _put(client, entry, ep_fin=13)
    assert refused.status_code == 422
    assert refused.json()["detail"] == "Episodes watched (13) is above the episode total (12)."
    assert _put(client, entry, ep_fin=12).status_code == 200


def test_a_fractional_total_is_a_limit_too(client, member, db_session, sample_franchise):
    entry = _anime(db_session, sample_franchise, ep_total=12.5)
    refused = _put(client, entry, ep_fin=13)
    assert refused.json()["detail"] == "Episodes watched (13) is above the episode total (12.5)."
    assert _put(client, entry, ep_fin=12.5).status_code == 200


def test_a_blank_total_refuses_nothing(client, member, db_session, sample_franchise):
    entry = _anime(db_session, sample_franchise, ep_total=None)
    assert _put(client, entry, ep_fin=500).status_code == 200


def test_a_row_already_above_takes_a_status_change(client, member, db_session, sample_franchise):
    """A Pull may leave a row above its total. A write that touches neither
    the count nor the total is not refused for it; one that sends the count
    is."""
    entry = _anime(db_session, sample_franchise, ep_total=12)
    _row(db_session, member, entry, status="Watching", ep_fin=15)
    assert _put(client, entry, watching_status="Dropped").status_code == 200
    assert _put(client, entry, ep_fin=15).status_code == 422


def test_create_refuses_progress_above_the_total(owner_client, db_session, sample_franchise):
    franchise_id = str(sample_franchise.system_id)
    db_session.commit()
    refused = owner_client.post(
        "/api/anime/",
        json={"anime_name_cn": "超過", "ep_total": 12, "ep_fin": 13, "franchise_id": franchise_id},
    )
    assert refused.status_code == 422
    assert refused.json()["detail"] == "Episodes watched (13) is above the episode total (12)."
    assert db_session.query(models.Anime).filter_by(anime_name_cn="超過").count() == 0
    accepted = owner_client.post(
        "/api/anime/",
        json={"anime_name_cn": "超過", "ep_total": 12, "ep_fin": 12, "franchise_id": franchise_id},
    )
    assert accepted.status_code == 201, accepted.text


def test_modify_cannot_lower_a_total_below_the_editors_own_row(
    owner_client, owner_user, db_session, sample_franchise
):
    entry = _anime(db_session, sample_franchise, ep_total=24)
    _row(db_session, owner_user, entry, status="Watching", ep_fin=12)
    refused = owner_client.patch(f"/api/anime/{entry.system_id}", json={"ep_total": 10})
    assert refused.status_code == 422
    assert refused.json()["detail"] == "Episodes watched (12) is above the episode total (10)."
    db_session.refresh(entry)
    assert entry.ep_total == 24
    assert owner_client.patch(
        f"/api/anime/{entry.system_id}", json={"ep_total": 12}
    ).status_code == 200


def test_another_accounts_row_never_blocks_modify(
    owner_client, owner_user, member, db_session, sample_franchise
):
    entry = _anime(db_session, sample_franchise, ep_total=24)
    _row(db_session, owner_user, entry, status="Watching", ep_fin=5)
    _row(db_session, member, entry, status="Watching", ep_fin=20)
    accepted = owner_client.patch(f"/api/anime/{entry.system_id}", json={"ep_total": 10})
    assert accepted.status_code == 200, accepted.text


def test_comic_issues(client, member, db_session, sample_franchise):
    entry = models.Comic(
        system_id=uuid.uuid4(), franchise_id=sample_franchise.system_id,
        comic_name_en="Limit Comic", issue_total=6,
    )
    db_session.add(entry)
    db_session.commit()
    assert _put(client, entry, issue_fin=7).json()["detail"] == (
        "Issues read (7) is above the issue total (6)."
    )
    assert _put(client, entry, issue_fin=6).status_code == 200


def test_manga_checks_volumes_and_chapters(client, member, db_session, sample_franchise):
    entry = models.Manga(
        system_id=uuid.uuid4(), franchise_id=sample_franchise.system_id,
        manga_name_en="Limit Manga", vol_total=10, ch_total=100,
    )
    db_session.add(entry)
    db_session.commit()
    assert _put(client, entry, vol_fin=11).json()["detail"] == (
        "Volumes read (11) is above the volume total (10)."
    )
    assert _put(client, entry, ch_fin=101).json()["detail"] == (
        "Chapters read (101) is above the chapter total (100)."
    )
    # The page within a volume has no total.
    assert _put(client, entry, vol_fin=10, ch_fin=100, vol_fin_page=900).status_code == 200


def test_h_comic_checks_the_regions_counter(owner_client, db_session, sample_franchise):
    entry = models.HComic(
        system_id=uuid.uuid4(), franchise_id=sample_franchise.system_id,
        h_comic_name_jp="上限", region="JP", page_total=30,
    )
    db_session.add(entry)
    db_session.commit()
    url = f"/api/h-comic/{entry.system_id}"
    assert owner_client.patch(url, json={"page_fin": 31}).json()["detail"] == (
        "Pages read (31) is above the page total (30)."
    )
    assert owner_client.patch(url, json={"page_fin": 30}).status_code == 200


# ---------------------------------------------------------------------------
# Progress above total: book, by the display the row shows
# ---------------------------------------------------------------------------


def _book(db_session, franchise, *, book_type="其他", arcs=(), kinds=(), **fields):
    entry = models.Book(
        system_id=uuid.uuid4(), franchise_id=franchise.system_id,
        book_name_cn=f"上限 {uuid.uuid4().hex[:6]}", type=book_type, **fields,
    )
    db_session.add(entry)
    db_session.flush()
    for i, count in enumerate(arcs):
        db_session.add(models.BookUnit(
            system_id=uuid.uuid4(), book_id=entry.system_id, unit_kind="arc",
            position=float(i + 1), ch_count=count,
        ))
    for i, kind in enumerate(kinds):
        db_session.add(models.BookUnit(
            system_id=uuid.uuid4(), book_id=entry.system_id, unit_kind=kind,
            position=float(i + 1),
        ))
    db_session.commit()
    return entry


def test_book_original_volumes(client, member, db_session, sample_franchise):
    entry = _book(db_session, sample_franchise, vol_total_original=12, vol_total_tw=20)
    assert _put(client, entry, vol_fin=13).json()["detail"] == (
        "Volumes read (13) is above the original volume total (12)."
    )
    assert _put(client, entry, vol_fin=12).status_code == 200


def test_book_tw_volumes(client, member, db_session, sample_franchise):
    entry = _book(db_session, sample_franchise, vol_total_original=20, vol_total_tw=12)
    refused = _put(client, entry, progress_display="vol_tw", vol_fin=13)
    assert refused.json()["detail"] == "Volumes read (13) is above the TW volume total (12)."
    # Mirror: the same count on the original display is inside its total.
    assert _put(client, entry, progress_display="vol_original", vol_fin=13).status_code == 200


def test_switching_to_a_display_whose_total_is_below_is_refused(
    client, member, db_session, sample_franchise
):
    entry = _book(db_session, sample_franchise, vol_total_original=20, vol_total_tw=12)
    _row(db_session, member, entry, status="Active Reading", vol_fin=15)
    refused = _put(client, entry, progress_display="vol_tw")
    assert refused.status_code == 422
    assert refused.json()["detail"] == "Volumes read (15) is above the TW volume total (12)."
    assert _put(client, entry, progress_display="vol_original").status_code == 200


def test_book_chapters_leave_the_volumes_unchecked(client, member, db_session, sample_franchise):
    entry = _book(
        db_session, sample_franchise, kinds=("chapter",),
        vol_total_original=1, ch_total=40,
    )
    assert _put(client, entry, ch_fin=41).json()["detail"] == (
        "Chapters read (41) is above the chapter total (40)."
    )
    # The CH display does not show volumes, so they are not compared.
    assert _put(client, entry, ch_fin=40, vol_fin=99).status_code == 200


def test_book_arcs_against_the_arc_rows(client, member, db_session, sample_franchise):
    entry = _book(
        db_session, sample_franchise, book_type="網路小說", arcs=(10, 20), arc_total=9,
    )
    refused = _put(client, entry, progress_display="arc", arc_fin=3)
    assert refused.json()["detail"] == "Arcs read (3) is above the number of arc rows (2)."
    # Reading past the last arc row - an arc not entered yet - is allowed.
    assert _put(client, entry, progress_display="arc", arc_fin=2).status_code == 200


def test_book_arc_and_chapter_past_the_last_row(client, member, db_session, sample_franchise):
    entry = _book(db_session, sample_franchise, book_type="網路小說", arcs=(10, 20))
    # arc_fin 2 is the arc after the last row: no chapter count to pass.
    assert _put(client, entry, arc_fin=2, ch_fin_in_arc=50).status_code == 200
    assert _put(client, entry, arc_fin=3, ch_fin_in_arc=0).json()["detail"] == (
        "Arcs read (3) is above the number of arc rows (2)."
    )


@pytest.mark.parametrize(
    "field, message",
    [("ep_start", "Start episode cannot be below 0."), ("position", "Position cannot be below 0.")],
)
def test_an_order_step_patch_refuses_below_0(
    owner_client, db_session, sample_franchise, sample_anime, field, message
):
    order = models.OrderList(
        system_id=uuid.uuid4(), franchise_id=sample_franchise.system_id,
        list_name="Limits", list_type="Custom",
    )
    db_session.add(order)
    db_session.flush()
    step = models.OrderItem(
        system_id=uuid.uuid4(), list_id=order.system_id, position=1.0,
        media_type="anime", entry_id=sample_anime.system_id,
    )
    db_session.add(step)
    db_session.commit()
    url = f"/api/order/items/{step.system_id}"
    refused = owner_client.patch(url, json={field: -1})
    assert refused.status_code == 422
    assert refused.json()["detail"] == message
    assert owner_client.patch(url, json={field: 2.5}).status_code == 200
