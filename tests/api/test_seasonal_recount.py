"""
Seasonal rows and counts: every airing type counts, a person's counts are
recounted when their list changes (and not when an anime is saved), and
rating a season creates the row only for a season some anime holds.
"""

import uuid

import pytest

from app import models
from app.services.domain.seasonal import sync_seasonal_counts


@pytest.fixture
def db(db_session):
    return db_session


def _anime(db, franchise, name, season="FAL", date="2025-10-01", airing_type="TV"):
    entry = models.Anime(
        system_id=uuid.uuid4(),
        franchise_id=franchise.system_id,
        anime_name_en=name,
        airing_type=airing_type,
        release_season=season,
        release_date_jp=date,
    )
    db.add(entry)
    db.flush()
    return entry


def _row(db, user, label):
    db.expire_all()
    return db.query(models.Seasonal).filter_by(user_id=user.id, seasonal=label).first()


@pytest.mark.parametrize("airing_type", ["OVA", "OAD", "Other", "TV"])
def test_every_airing_type_is_counted(db, owner_user, sample_franchise, airing_type):
    entry = _anime(db, sample_franchise, "Any Type", airing_type=airing_type)
    db.add(models.Seasonal(user_id=owner_user.id, seasonal="FAL 2025"))
    db.add(
        models.UserMediaList(
            system_id=uuid.uuid4(),
            user_id=owner_user.id,
            media_id=entry.system_id,
            status="Completed",
        )
    )
    db.flush()
    sync_seasonal_counts(db)
    assert _row(db, owner_user, "FAL 2025").entry_completed == 1


def test_writing_my_list_row_recounts_and_creates_the_row(
    owner_client, db, owner_user, sample_franchise
):
    entry = _anime(db, sample_franchise, "List Write", airing_type="OVA")
    db.commit()
    assert _row(db, owner_user, "FAL 2025") is None

    r = owner_client.put(f"/api/me/list/{entry.system_id}", json={"watching_status": "Dropped"})
    assert r.status_code == 200
    row = _row(db, owner_user, "FAL 2025")
    assert (row.entry_dropped, row.entry_completed) == (1, 0)

    owner_client.put(f"/api/me/list/{entry.system_id}", json={"watching_status": "Completed"})
    row = _row(db, owner_user, "FAL 2025")
    assert (row.entry_dropped, row.entry_completed) == (0, 1)


def test_a_status_written_through_the_entry_patch_recounts(
    owner_client, db, owner_user, sample_franchise
):
    entry = _anime(db, sample_franchise, "Patch Write")
    db.commit()
    r = owner_client.patch(f"/api/anime/{entry.system_id}", json={"watching_status": "Plan to Watch"})
    assert r.status_code == 200
    assert _row(db, owner_user, "FAL 2025").entry_planned == 1


def test_mark_completed_recounts(owner_client, db, owner_user, sample_franchise):
    entry = _anime(db, sample_franchise, "Complete Me")
    db.commit()
    r = owner_client.post(f"/api/anime/{entry.system_id}/complete")
    assert r.status_code == 200
    assert _row(db, owner_user, "FAL 2025").entry_completed == 1


def test_an_anime_save_changing_its_season_does_not_recount(
    owner_client, db, owner_user, sample_franchise
):
    entry = _anime(db, sample_franchise, "Moves Season")
    db.commit()
    owner_client.patch(f"/api/anime/{entry.system_id}", json={"watching_status": "Completed"})
    assert _row(db, owner_user, "FAL 2025").entry_completed == 1

    # The status is unchanged; only the catalogue half moves.
    r = owner_client.patch(
        f"/api/anime/{entry.system_id}",
        json={"release_season": "SPR", "release_date_jp": "2025-04-01"},
    )
    assert r.status_code == 200
    assert _row(db, owner_user, "FAL 2025").entry_completed == 1
    spring = _row(db, owner_user, "SPR 2025")
    assert spring is None or spring.entry_completed == 0


def test_rating_a_missing_season_some_anime_holds_creates_the_row(
    owner_client, db, owner_user, sample_franchise
):
    # A WIN anime dated December belongs to the next year's winter.
    _anime(db, sample_franchise, "Early Winter", season="WIN", date="2026-12-05")
    db.commit()
    r = owner_client.patch("/api/seasonal/WIN 2027", json={"my_rating": "8"})
    assert r.status_code == 200
    assert _row(db, owner_user, "WIN 2027").my_rating == "8"


@pytest.mark.parametrize("label", ["WIN 2026", "SPR 2030", "AUT 2027", "WIN 27", "nonsense"])
def test_rating_a_season_no_anime_holds_is_a_404(
    owner_client, db, owner_user, sample_franchise, label
):
    _anime(db, sample_franchise, "Early Winter", season="WIN", date="2026-12-05")
    db.commit()
    r = owner_client.patch(f"/api/seasonal/{label}", json={"my_rating": "8"})
    assert r.status_code == 404
    assert _row(db, owner_user, label) is None
