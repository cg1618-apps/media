"""
Every entry or franchise carrying a label other than `nsfw` also carries
`nsfw` - stored, not merely implied - on every write path.

Each test puts a non-`nsfw` label somewhere, so the rule always has something
to enforce; the refusals are checked against a set that genuinely holds
`nsfw` and another label.

Requires PostgreSQL. See tests/api/conftest.py.
"""

import dataclasses
import uuid

import pytest
from fastapi import HTTPException

from app import models
from app.services.domain.gated_labels import (
    enforce_gated_label_invariants,
    ensure_entry_label,
    ensure_franchise_labels,
    ensure_label,
)
from app.services.domain.label_rules import (
    NSFW,
    add_missing_nsfw,
    refuse_nsfw_removal,
    with_required_labels,
)
from app.services.domain.label_tags import refuse_nsfw_tag_removal
from app.services.rbac import labels
from app.services.rbac.labels import CONTENT_LABELS, LABEL_KEYS


def _entry_keys(db, media_id):
    return {
        key
        for (key,) in db.query(models.ContentLabel.key)
        .join(
            models.MediaContentLabel,
            models.MediaContentLabel.label_id == models.ContentLabel.system_id,
        )
        .filter(models.MediaContentLabel.media_id == media_id)
    }


def _franchise_keys(db, franchise_id):
    return {
        key
        for (key,) in db.query(models.ContentLabel.key)
        .join(
            models.FranchiseContentLabel,
            models.FranchiseContentLabel.label_id == models.ContentLabel.system_id,
        )
        .filter(models.FranchiseContentLabel.franchise_id == franchise_id)
    }


# --- The rule itself ---------------------------------------------------------


def test_any_other_label_brings_nsfw():
    assert with_required_labels({"erotica"}) == {"erotica", NSFW}
    assert with_required_labels({"ecchi", "hentai"}) == {"ecchi", "hentai", NSFW}


def test_nsfw_alone_and_nothing_stay_as_they_are():
    assert with_required_labels({NSFW}) == {NSFW}
    assert with_required_labels(set()) == set()


# --- The label PUT -----------------------------------------------------------


def _put_entry(client, anime, keys):
    return client.put(
        f"/api/content-labels/entry/anime/{anime.system_id}",
        json={"label_keys": keys},
    )


def test_attaching_a_label_attaches_nsfw_in_the_same_write(
    owner_client, db_session, sample_anime
):
    r = _put_entry(owner_client, sample_anime, ["erotica"])

    assert r.status_code == 200, r.text
    assert _entry_keys(db_session, sample_anime.system_id) == {"erotica", NSFW}


def test_dropping_nsfw_while_another_label_stays_is_refused(
    owner_client, db_session, sample_anime
):
    assert _put_entry(owner_client, sample_anime, ["erotica", NSFW]).status_code == 200

    r = _put_entry(owner_client, sample_anime, ["erotica"])

    assert r.status_code == 422
    assert "erotica" in r.json()["detail"]
    # Refused before anything was deleted.
    assert _entry_keys(db_session, sample_anime.system_id) == {"erotica", NSFW}


def test_dropping_every_label_at_once_is_allowed(owner_client, db_session, sample_anime):
    """The mirror: removing nsfw is refused only while something requires it."""
    _put_entry(owner_client, sample_anime, ["erotica", NSFW])

    r = _put_entry(owner_client, sample_anime, [])

    assert r.status_code == 200
    assert _entry_keys(db_session, sample_anime.system_id) == set()


def test_a_franchise_follows_the_same_rule(owner_client, db_session, sample_franchise):
    url = f"/api/content-labels/franchise/{sample_franchise.system_id}"
    assert owner_client.put(url, json={"label_keys": ["ecchi"]}).status_code == 200
    assert _franchise_keys(db_session, sample_franchise.system_id) == {"ecchi", NSFW}

    assert owner_client.put(url, json={"label_keys": ["ecchi"]}).status_code == 422


# --- The gated auto-label ----------------------------------------------------


def test_a_gated_types_label_brings_nsfw(db_session, sample_franchise):
    entry = models.HComic(
        system_id=uuid.uuid4(),
        franchise_id=sample_franchise.system_id,
        h_comic_name_en="Gated",
    )
    db_session.add(entry)
    db_session.flush()

    ensure_entry_label(db_session, entry.system_id, "h-comic")

    assert _entry_keys(db_session, entry.system_id) == {"h-comic", NSFW}


# --- Pull and Calculate: the invariant pass ----------------------------------


@pytest.fixture
def erotica_without_nsfw(db_session, sample_anime):
    """A row written straight to the table, the way a Pull writes it."""
    label = ensure_label(db_session, "erotica")
    db_session.add(
        models.MediaContentLabel(
            media_id=sample_anime.system_id, label_id=label.system_id, position=0
        )
    )
    db_session.flush()
    return sample_anime


def test_the_invariant_pass_adds_the_missing_nsfw(db_session, erotica_without_nsfw):
    enforce_gated_label_invariants(db_session)

    assert _entry_keys(db_session, erotica_without_nsfw.system_id) == {"erotica", NSFW}


def test_a_franchise_written_without_nsfw_gets_it_too(db_session, sample_franchise):
    label = ensure_label(db_session, "ecchi")
    db_session.add(
        models.FranchiseContentLabel(
            franchise_id=sample_franchise.system_id,
            label_id=label.system_id,
            position=0,
        )
    )
    db_session.flush()

    added = add_missing_nsfw(db_session)

    assert added["franchise"] >= 1
    assert _franchise_keys(db_session, sample_franchise.system_id) == {"ecchi", NSFW}


def test_the_pass_is_idempotent(db_session, erotica_without_nsfw):
    add_missing_nsfw(db_session)
    again = add_missing_nsfw(db_session)

    assert again == {"media": 0, "collection": 0, "franchise": 0, "series": 0}
    assert _entry_keys(db_session, erotica_without_nsfw.system_id) == {"erotica", NSFW}


# --- Which labels bring nsfw: read from the code, not assumed ---------------
#
# Today every label but nsfw brings it, so a rule that said "any label but
# nsfw" would pass every test above. These patch one label to bring nothing,
# so the code has to read `brings_nsfw` to pass, and each pairs it with a
# label that still brings nsfw in the same call, so a green proves the flag
# did the deciding.


def test_every_label_but_nsfw_brings_it_today():
    assert {d.key for d in CONTENT_LABELS if d.brings_nsfw} == set(LABEL_KEYS) - {NSFW}


@pytest.fixture
def ecchi_brings_nothing(monkeypatch):
    monkeypatch.setitem(
        labels._BY_KEY, "ecchi", dataclasses.replace(labels._BY_KEY["ecchi"], brings_nsfw=False)
    )


@pytest.fixture
def h_comic_brings_nothing(monkeypatch):
    monkeypatch.setitem(
        labels._BY_KEY,
        "h-comic",
        dataclasses.replace(labels._BY_KEY["h-comic"], brings_nsfw=False),
    )


def test_a_label_that_does_not_bring_nsfw_is_stored_alone(ecchi_brings_nothing):
    assert with_required_labels({"ecchi"}) == {"ecchi"}
    assert with_required_labels({"ecchi", "erotica"}) == {"ecchi", "erotica", NSFW}


def test_nsfw_may_go_while_only_a_non_bringer_stays(ecchi_brings_nothing):
    refuse_nsfw_removal({"ecchi", NSFW}, {"ecchi"})
    refuse_nsfw_tag_removal({"ecchi", NSFW}, {"ecchi"})
    with pytest.raises(HTTPException) as refused:
        refuse_nsfw_removal({"ecchi", "erotica", NSFW}, {"ecchi", "erotica"})
    assert refused.value.status_code == 422
    assert "erotica" in refused.value.detail
    assert "ecchi" not in refused.value.detail
    with pytest.raises(HTTPException):
        refuse_nsfw_tag_removal({"ecchi", "erotica", NSFW}, {"ecchi", "erotica"})


def test_the_pass_adds_nsfw_only_beside_a_bringer(
    db_session, ecchi_brings_nothing, erotica_without_nsfw, sample_franchise
):
    ecchi = ensure_label(db_session, "ecchi")
    db_session.add(
        models.FranchiseContentLabel(
            franchise_id=sample_franchise.system_id, label_id=ecchi.system_id, position=0
        )
    )
    db_session.flush()

    add_missing_nsfw(db_session)

    assert _franchise_keys(db_session, sample_franchise.system_id) == {"ecchi"}
    assert _entry_keys(db_session, erotica_without_nsfw.system_id) == {"erotica", NSFW}


def test_the_gated_auto_label_brings_nsfw_only_when_the_label_does(
    db_session, sample_franchise, h_comic_brings_nothing
):
    entries = []
    for name in ("Alone", "Brought"):
        entry = models.HComic(
            system_id=uuid.uuid4(), franchise_id=sample_franchise.system_id, h_comic_name_en=name
        )
        db_session.add(entry)
        entries.append(entry)
    db_session.flush()

    ensure_entry_label(db_session, entries[0].system_id, "h-comic")
    ensure_entry_label(db_session, entries[1].system_id, "hentai")

    assert _entry_keys(db_session, entries[0].system_id) == {"h-comic"}
    assert _entry_keys(db_session, entries[1].system_id) == {"hentai", NSFW}


def test_a_gated_franchise_brings_nsfw_only_when_its_label_does(
    db_session, sample_franchise, h_comic_brings_nothing
):
    sample_franchise.franchise_type = "H-Comic"
    db_session.flush()
    ensure_franchise_labels(db_session, sample_franchise)
    assert _franchise_keys(db_session, sample_franchise.system_id) == {"h-comic"}

    sample_franchise.franchise_type = "H-Comic, Hentai"
    db_session.flush()
    ensure_franchise_labels(db_session, sample_franchise)
    assert _franchise_keys(db_session, sample_franchise.system_id) == {
        "h-comic",
        "hentai",
        NSFW,
    }


def test_the_reference_reads_also_carries_from_the_code(
    owner_client, ecchi_brings_nothing
):
    response = owner_client.get("/api/content-labels/")
    assert response.status_code == 200, response.text
    rows = {row["key"]: row for row in response.json()}
    assert rows["ecchi"]["also_carries"] == []
    assert rows["erotica"]["also_carries"] == [NSFW]
    assert rows[NSFW]["also_carries"] == []
