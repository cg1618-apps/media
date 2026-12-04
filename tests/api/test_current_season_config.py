"""POST /api/system/config/current_season: only "CODE YYYY" is stored."""

import pytest

from app import models

URL = "/api/system/config/current_season"


def _stored(db_session):
    db_session.expire_all()
    row = db_session.query(models.SystemConfigs).filter_by(config_key="current_season").first()
    return row.config_value if row else None


def test_a_season_and_year_is_stored(owner_client, db_session):
    r = owner_client.post(URL, json={"current_season": "FAL 2026"})
    assert r.status_code == 200
    assert r.json()["current_season"] == "FAL 2026"
    assert _stored(db_session) == "FAL 2026"


@pytest.mark.parametrize(
    "value",
    ["fal 2026", "AUT 2026", "FAL 26", "FAL 20266", "FAL", "2026", "FAL  2026", "", None, 2026],
)
def test_anything_else_is_a_422_and_nothing_is_stored(owner_client, db_session, value):
    owner_client.post(URL, json={"current_season": "SPR 2025"})
    r = owner_client.post(URL, json={"current_season": value})
    assert r.status_code == 422
    assert _stored(db_session) == "SPR 2025"


def test_setting_the_season_is_not_logged(owner_client, db_session):
    before = db_session.query(models.DataControlLog).count()
    owner_client.post(URL, json={"current_season": "WIN 2027"})
    assert db_session.query(models.DataControlLog).count() == before
