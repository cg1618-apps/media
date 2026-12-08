"""
The check "Order steps beyond their total": GET
/api/data-control/check/order-steps-beyond-total lists every order step whose
episode / issue range ends beyond its media entry's known total (R16). The
order editor refuses such a range, but a Pull restores a step as it was backed
up and a total can be lowered after the step was written.

Read-only and logs nothing; a step whose media entry the session cannot see is
left out.

Requires PostgreSQL (the run's own database). See tests/api/conftest.py.
"""

import uuid

import pytest

from app import models

URL = "/api/data-control/check/order-steps-beyond-total"


def _ok(response) -> dict:
    assert response.status_code == 200, response.text
    return response.json()


def _anime(db_session, franchise, name, **fields):
    entry = models.Anime(system_id=uuid.uuid4(), franchise_id=franchise.system_id,
                         anime_name_en=name, **fields)
    db_session.add(entry)
    db_session.flush()
    return entry


def _order(db_session, franchise, name="Watch Order"):
    order = models.OrderList(system_id=uuid.uuid4(), franchise_id=franchise.system_id,
                             list_name=name)
    db_session.add(order)
    db_session.flush()
    return order


def _step(db_session, order, entry, ep_start=None, ep_end=None, position=1.0):
    step = models.OrderItem(system_id=uuid.uuid4(), list_id=order.system_id,
                            media_id=entry.system_id, ep_start=ep_start, ep_end=ep_end,
                            position=position)
    db_session.add(step)
    db_session.flush()
    return step


@pytest.fixture
def steps(db_session, sample_franchise):
    order = _order(db_session, sample_franchise)
    short = _anime(db_session, sample_franchise, "Twelve Episodes", ep_total=12)
    unknown = _anime(db_session, sample_franchise, "Unknown Total")
    return {
        "order": order,
        "short": short,
        "beyond": _step(db_session, order, short, 1, 13),
        # Mirrors: inside the total, the whole media entry, no known total.
        "inside": _step(db_session, order, short, 1, 12, position=2.0),
        "whole": _step(db_session, order, short, position=3.0),
        "unknown": _step(db_session, order, unknown, 1, 99, position=4.0),
    }


def test_lists_a_step_whose_range_ends_beyond_the_total(owner_client, steps):
    body = _ok(owner_client.get(URL))
    assert body["count"] == 1
    row = body["steps"][0]
    assert row == {
        "step_id": str(steps["beyond"].system_id),
        "order_public_id": steps["order"].public_id,
        "order_name": "Watch Order",
        "system_id": str(steps["short"].system_id),
        "public_id": steps["short"].public_id,
        "media_type": "anime",
        "name": "Twelve Episodes",
        "ep_start": 1,
        "ep_end": 13,
        "total": 12,
        "unit": "episode",
    }


def test_hides_a_step_whose_media_entry_the_mode_cannot_see(
    mode_client, db_session, sample_franchise, nsfw_label
):
    """The nsfw label is what safe mode refuses; the unrestricted mode
    seeing the same step is the mirror."""
    order = _order(db_session, sample_franchise)
    entry = _anime(db_session, sample_franchise, "Labelled", ep_total=2)
    db_session.add(models.MediaContentLabel(
        system_id=uuid.uuid4(), media_id=entry.system_id, label_id=nsfw_label.system_id,
    ))
    step = _step(db_session, order, entry, 1, 5)

    assert _ok(mode_client("safe").get(URL))["steps"] == []
    shown = _ok(mode_client("unrestricted").get(URL))["steps"]
    assert [r["step_id"] for r in shown] == [str(step.system_id)]


def test_writes_no_log_row(owner_client, db_session, steps):
    before = db_session.query(models.DataControlLog).count()
    _ok(owner_client.get(URL))
    assert db_session.query(models.DataControlLog).count() == before


def test_needs_manage_pipelines(user_client):
    assert user_client.get(URL).status_code in (401, 403)
