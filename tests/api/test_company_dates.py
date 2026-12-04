"""Studio and publisher founded / defunct dates get the release-date check."""

import pytest

from app import models


@pytest.mark.parametrize("kind", ["studio", "publisher"])
@pytest.mark.parametrize("column", ["founded_date", "defunct_date"])
@pytest.mark.parametrize("bad", ["2024-13", "2023-02-30", "spring 2020"])
def test_create_refuses_a_date_not_on_the_calendar(owner_client, kind, column, bad):
    r = owner_client.post(f"/api/{kind}/", json={"name_en": "X", column: bad})
    assert r.status_code == 422


@pytest.mark.parametrize("kind", ["studio", "publisher"])
def test_create_accepts_and_normalises_a_date(owner_client, kind):
    r = owner_client.post(
        f"/api/{kind}/",
        json={"name_en": "X", "founded_date": "JUL 2001", "defunct_date": "2020-02-29"},
    )
    assert r.status_code == 200
    assert (r.json()["founded_date"], r.json()["defunct_date"]) == ("2001-07", "2020-02-29")


@pytest.mark.parametrize("kind", ["studio", "publisher"])
def test_update_refuses_a_date_not_on_the_calendar(owner_client, kind):
    created = owner_client.post(f"/api/{kind}/", json={"name_en": "X"}).json()
    r = owner_client.put(
        f"/api/{kind}/{created['system_id']}",
        json={"name_en": "X", "defunct_date": "2023-02-30"},
    )
    assert r.status_code == 422


@pytest.mark.parametrize("kind", ["studio", "publisher"])
def test_patch_refuses_a_date_not_on_the_calendar(owner_client, kind):
    created = owner_client.post(f"/api/{kind}/", json={"name_en": "X"}).json()
    r = owner_client.patch(
        f"/api/{kind}/{created['system_id']}", json={"founded_date": "2024-13"}
    )
    assert r.status_code == 422
    ok = owner_client.patch(
        f"/api/{kind}/{created['system_id']}", json={"founded_date": "2024-12"}
    )
    assert ok.json()["founded_date"] == "2024-12"


def test_a_stored_bad_date_still_reads(owner_client, db_session):
    """Shape-valid but off the calendar: the CHECK allows it, the response must too."""
    studio = models.Studio(name_en="Legacy", founded_date="2023-02-30")
    db_session.add(studio)
    db_session.commit()
    r = owner_client.get(f"/api/studio/{studio.system_id}")
    assert r.status_code == 200
    assert r.json()["founded_date"] == "2023-02-30"
