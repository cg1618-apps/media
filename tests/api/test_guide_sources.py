"""Guides and Notes: the `guide` source kind, carried by game and h-game only.

A `guide` row has the three buckets the other kinds have. Its `main` rows draw
from the Guide Source vocabulary; a `guide` row on any other media type is
refused with a 422.
"""

import pytest

from app import models
from app.utils.source_fields import GUIDE_CATEGORY

GUIDE_ROWS = [
    {"kind": "guide", "bucket": "main", "name": "Game8", "url": "https://game8.test/x"},
    {"kind": "guide", "bucket": "other", "name": "My notes", "url": "https://notes.test"},
    {"kind": "guide", "bucket": "restricted", "name": "Hidden guide"},
]

# The type's name column, which a POST needs one of.
NAME_COLUMN = {"game": "game_name_en", "h-game": "h_game_name_en"}


def _create(owner_client, franchise_for, media_type, sources):
    return owner_client.post(
        f"/api/{media_type}/",
        json={
            NAME_COLUMN[media_type]: f"Guided {media_type}",
            "franchise_id": str(franchise_for(media_type).system_id),
            "sources": sources,
        },
    )


def _guides(body):
    return [
        (s["bucket"], s["name"], s["url"]) for s in body["sources"] if s["kind"] == "guide"
    ]


@pytest.mark.parametrize("media_type", ["game", "h-game"])
def test_guide_rows_round_trip_in_all_three_buckets(
    owner_client, franchise_for, db_session, media_type
):
    created = _create(owner_client, franchise_for, media_type, GUIDE_ROWS)
    assert created.status_code == 201, created.text
    entry_id = created.json()["system_id"]

    read = owner_client.get(f"/api/{media_type}/{entry_id}").json()
    assert _guides(read) == [
        ("main", "Game8", "https://game8.test/x"),
        ("other", "My notes", "https://notes.test"),
        ("restricted", "Hidden guide", None),
    ]

    # The main row resolves against Guide Source, not Reference Source.
    main = (
        db_session.query(models.MediaSource)
        .filter_by(media_id=entry_id, kind="guide", bucket="main")
        .one()
    )
    option = db_session.get(models.SystemOption, main.option_id)
    assert (option.category, option.value) == (GUIDE_CATEGORY, "Game8")
    assert main.name is None

    updated = owner_client.put(
        f"/api/{media_type}/{entry_id}",
        json={"sources": [{"kind": "guide", "bucket": "other", "name": "Wiki notes"}]},
    )
    assert updated.status_code == 200, updated.text
    assert _guides(updated.json()) == [("other", "Wiki notes", None)]

    patched = owner_client.patch(
        f"/api/{media_type}/{entry_id}",
        json={"sources": [{"kind": "guide", "bucket": "main", "name": "Game8"}]},
    )
    assert patched.status_code == 200, patched.text
    assert _guides(patched.json()) == [("main", "Game8", None)]


def test_a_guide_main_row_reuses_the_held_guide_source_value(
    owner_client, franchise_for, db_session
):
    held = models.SystemOption(category=GUIDE_CATEGORY, value="Game8")
    # A Reference Source value of the same name: the guide row must not
    # resolve to it.
    db_session.add_all([held, models.SystemOption(category="Reference Source", value="Game8")])
    db_session.commit()

    created = _create(owner_client, franchise_for, "game", GUIDE_ROWS[:1])
    assert created.status_code == 201, created.text
    main = (
        db_session.query(models.MediaSource)
        .filter_by(media_id=created.json()["system_id"], kind="guide")
        .one()
    )
    assert main.option_id == held.system_id
    assert db_session.query(models.SystemOption).filter_by(category=GUIDE_CATEGORY).count() == 1


GUIDE_PAYLOAD = [{"kind": "guide", "bucket": "other", "name": "A guide"}]


def test_a_guide_row_on_an_anime_is_refused(owner_client, sample_anime, db_session):
    r = owner_client.patch(
        f"/api/anime/{sample_anime.system_id}", json={"sources": GUIDE_PAYLOAD}
    )
    assert r.status_code == 422, r.text
    assert "Guides and Notes" in r.json()["detail"]
    assert (
        db_session.query(models.MediaSource).filter_by(media_id=sample_anime.system_id).count()
        == 0
    )


def test_a_guide_row_on_a_new_anime_is_refused(owner_client, sample_franchise):
    r = owner_client.post(
        "/api/anime/",
        json={
            "anime_name_en": "Unguided",
            "franchise_id": str(sample_franchise.system_id),
            "sources": GUIDE_PAYLOAD,
        },
    )
    assert r.status_code == 422, r.text


def test_the_same_guide_payload_is_accepted_on_a_game(owner_client, franchise_for):
    """The mirror of the refusals above: the payload is fine, the type is not."""
    created = _create(owner_client, franchise_for, "game", [])
    assert created.status_code == 201, created.text
    r = owner_client.patch(
        f"/api/game/{created.json()['system_id']}", json={"sources": GUIDE_PAYLOAD}
    )
    assert r.status_code == 200, r.text
    assert _guides(r.json()) == [("other", "A guide", None)]


def test_an_anime_still_takes_its_own_kinds(owner_client, sample_anime):
    """The refusal is the guide kind's, not a refusal of every source."""
    r = owner_client.patch(
        f"/api/anime/{sample_anime.system_id}",
        json={"sources": [{"kind": "access", "bucket": "other", "name": "Elsewhere"}]},
    )
    assert r.status_code == 200, r.text
