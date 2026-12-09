"""
Clean: the two routes.

Both sit on the data-control router and inherit its one gate,
`manage.pipelines`. The scan leaves out a media entry of a gated type the
session cannot see, as every Calculate & Fix pop-up does; apply re-scans
unfiltered and deletes by system_id.
"""

import uuid

from app import models
from tests.api.test_clean_scan_orphans import fake_sheet  # noqa: F401


def _anime(db_session, name):
    entry = models.Anime(
        system_id=uuid.uuid4(),
        anime_name_en=name,
        airing_type="TV",
        airing_status="Finished Airing",
    )
    db_session.add(entry)
    db_session.flush()
    return (
        db_session.query(models.Media)
        .filter(models.Media.system_id == entry.system_id)
        .one()
    )


def test_scan_returns_the_report(owner_client, db_session, fake_sheet):  # noqa: F811
    media = _anime(db_session, "Forgotten By The Sheet")
    fake_sheet(media_rows=[])

    res = owner_client.get("/api/data-control/clean/scan")

    assert res.status_code == 200
    body = res.json()
    assert "tabs" in body and "totals" in body and "last_backup_at" in body
    assert str(media.system_id) in [c["system_id"] for c in body["tabs"]["Media"]]


def test_scan_is_503_when_the_sheet_cannot_be_read(
    owner_client, db_session, fake_sheet  # noqa: F811
):
    """503, not 500: the request was fine, the sheet is unavailable, and
    retrying later is the right advice."""
    fake_sheet(media_rows=[], unreadable={"Media"})

    res = owner_client.get("/api/data-control/clean/scan")

    assert res.status_code == 503


def test_scan_writes_no_log_row(owner_client, db_session, fake_sheet):  # noqa: F811
    """The scan is read-only, like check/duplicates."""
    _anime(db_session, "Observed Only")
    fake_sheet(media_rows=[])

    owner_client.get("/api/data-control/clean/scan")

    assert db_session.query(models.DataControlLog).count() == 0


def test_apply_deletes_the_named_id(owner_client, db_session, fake_sheet):  # noqa: F811
    media = _anime(db_session, "Ticked For Deletion")
    system_id = media.system_id
    fake_sheet(media_rows=[])

    res = owner_client.post(
        "/api/data-control/clean/apply",
        json={"items": [{"tab": "Media", "system_id": str(system_id)}]},
    )

    assert res.status_code == 200
    assert res.json()["deleted"] == 1
    assert (
        db_session.query(models.Media)
        .filter(models.Media.system_id == system_id)
        .first()
        is None
    )


def test_apply_is_503_when_the_sheet_cannot_be_read(
    owner_client, db_session, fake_sheet  # noqa: F811
):
    media = _anime(db_session, "Saved By The Outage")
    system_id = media.system_id
    fake_sheet(media_rows=[], unreadable={"Media"})

    res = owner_client.post(
        "/api/data-control/clean/apply",
        json={"items": [{"tab": "Media", "system_id": str(system_id)}]},
    )

    assert res.status_code == 503
    assert (
        db_session.query(models.Media)
        .filter(models.Media.system_id == system_id)
        .first()
        is not None
    )


def test_a_narrowed_session_reaches_the_scan(
    mode_client, nsfw_label, db_session, fake_sheet  # noqa: F811
):
    """Clean is gated on `manage.pipelines` alone; the access mode does not
    refuse it - it only narrows the report (the gated-type test below).

    nsfw_label is load-bearing, not decoration. With no labels in the
    database `normal` withholds nothing, so it would be vacuously unscoped
    and this test would have passed against the old gate too.
    """
    fake_sheet(media_rows=[])

    narrowed = mode_client("normal")

    assert narrowed.get("/api/data-control/clean/scan").status_code == 200


def test_the_scan_leaves_out_a_gated_media_entry_a_mode_cannot_see(
    owner_client, mode_client, fake_sheet, franchise_for  # noqa: F811
):
    """Borderline cannot see H-Comic, whose create stamped its gated label,
    so the filter has something to refuse; Unrestricted is the mirror."""
    h_comic = owner_client.post(
        "/api/h-comic/", json={"h_comic_name_cn": "Forgotten", "region": "JP", "franchise_id": str(franchise_for("h-comic").system_id)}
    ).json()
    fake_sheet(media_rows=[])

    def offered(client):
        body = client.get("/api/data-control/clean/scan").json()
        return [c["system_id"] for c in body["tabs"]["Media"]]

    assert h_comic["system_id"] not in offered(mode_client("borderline"))
    assert h_comic["system_id"] in offered(mode_client("unrestricted"))


def test_a_narrowed_session_reaches_the_apply(mode_client, nsfw_label):
    narrowed = mode_client("normal")

    res = narrowed.post("/api/data-control/clean/apply", json={"items": []})

    assert res.status_code != 401


def test_an_account_without_the_permission_is_still_refused(user_client):
    """The refusal that must still bite. The role gate is the only gate now,
    so this is the test that proves there is one at all - and it is asserted
    with the same nsfw_label-free setup, because the ROLE axis does not
    compute over a set and cannot be vacuously satisfied."""
    assert user_client.get("/api/data-control/clean/scan").status_code == 401
