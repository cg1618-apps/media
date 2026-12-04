"""
A gated label (h-comic, h-game, hentai) belongs to its gated type only.

A media entry carries only its own type's gated label - a hentai carries
`hentai` and never `h-game` - and an entry of an ungated type carries none.
Collections, franchises and series may carry any number. A save naming a
misplaced one is a 422 naming the label and the type; one already stored
(older data, Pull) is removed by the invariant pass Pull and Calculate run,
and the nsfw that came with it stays.

Every refusal is set up to bite: the entry already holds a non-empty set
(nsfw and erotica) the refused save would have replaced, and each is paired
with the same save minus the misplaced label succeeding.

Requires PostgreSQL (the run's own database). See tests/api/conftest.py.
"""

import pytest

from app import models
from app.services.calculation import run_sync_gated_labels
from app.services.domain.content_labels import (
    label_keys_for_entry,
    label_keys_for_group,
)
from app.services.domain.gated_labels import (
    enforce_gated_label_invariants,
    ensure_label,
)

GATED = ["h-comic", "h-game", "hentai"]


def _entry_url(media_type, entry_id):
    return f"/api/content-labels/entry/{media_type}/{entry_id}"


def _attach(db, media_id, *keys):
    """Store labels straight in the table, the way a Pull writes them."""
    for position, key in enumerate(keys):
        db.add(
            models.MediaContentLabel(
                media_id=media_id, label_id=ensure_label(db, key).system_id, position=position
            )
        )
    db.flush()


@pytest.fixture
def hentai(db_session):
    entry = models.Hentai(hentai_name_cn="Zvornik Gated Hentai")
    db_session.add(entry)
    db_session.flush()
    enforce_gated_label_invariants(db_session)
    db_session.commit()
    assert label_keys_for_entry(db_session, entry.system_id) == ["hentai", "nsfw"]
    return entry


@pytest.fixture
def labelled_anime(owner_client, db_session, sample_anime):
    url = _entry_url("anime", sample_anime.system_id)
    assert owner_client.put(url, json={"label_keys": ["erotica"]}).status_code == 200
    return sample_anime


# --- Saving ------------------------------------------------------------------


@pytest.mark.parametrize("key", GATED)
def test_an_ungated_entry_takes_no_gated_label(owner_client, db_session, labelled_anime, key):
    url = _entry_url("anime", labelled_anime.system_id)
    response = owner_client.put(url, json={"label_keys": ["erotica", "nsfw", key]})

    assert response.status_code == 422
    assert key in response.json()["detail"]
    assert "anime" in response.json()["detail"]
    db_session.expire_all()
    assert label_keys_for_entry(db_session, labelled_anime.system_id) == ["erotica", "nsfw"]


def test_an_ungated_entry_takes_every_other_label(owner_client, db_session, labelled_anime):
    """The mirror: the same save without the gated label lands."""
    url = _entry_url("anime", labelled_anime.system_id)
    response = owner_client.put(url, json={"label_keys": ["ecchi", "erotica", "nsfw"]})

    assert response.status_code == 200, response.text
    assert sorted(response.json()) == ["ecchi", "erotica", "nsfw"]


@pytest.mark.parametrize("key", ["h-comic", "h-game"])
def test_a_gated_entry_takes_no_other_gated_label(owner_client, db_session, hentai, key):
    url = _entry_url("hentai", hentai.system_id)
    response = owner_client.put(url, json={"label_keys": ["hentai", "nsfw", key]})

    assert response.status_code == 422
    assert key in response.json()["detail"]
    assert "hentai" in response.json()["detail"]
    db_session.expire_all()
    assert label_keys_for_entry(db_session, hentai.system_id) == ["hentai", "nsfw"]


def test_a_gated_entry_takes_its_own_gated_label(owner_client, hentai):
    url = _entry_url("hentai", hentai.system_id)
    response = owner_client.put(url, json={"label_keys": ["erotica", "hentai", "nsfw"]})

    assert response.status_code == 200, response.text
    assert sorted(response.json()) == ["erotica", "hentai", "nsfw"]


@pytest.mark.parametrize("tier", ["collection", "franchise", "series"])
def test_a_group_takes_every_gated_label(
    owner_client, db_session, sample_collection, sample_franchise, sample_series, tier
):
    group = {
        "collection": sample_collection,
        "franchise": sample_franchise,
        "series": sample_series,
    }[tier]
    response = owner_client.put(
        f"/api/content-labels/{tier}/{group.system_id}", json={"label_keys": GATED}
    )

    assert response.status_code == 200, response.text
    assert label_keys_for_group(db_session, tier, group.system_id) == sorted(GATED + ["nsfw"])


# --- Pull and Calculate: the stored ones -------------------------------------


@pytest.fixture
def misplaced(db_session, sample_anime, sample_franchise, hentai):
    """A gated label stored where it does not belong, on an ungated and on a
    gated entry, beside one stored where it does (a franchise)."""
    _attach(db_session, sample_anime.system_id, "nsfw", "h-game")
    _attach(db_session, hentai.system_id, "h-comic")
    db_session.add(
        models.FranchiseContentLabel(
            franchise_id=sample_franchise.system_id,
            label_id=ensure_label(db_session, "h-game").system_id,
            position=0,
        )
    )
    db_session.flush()
    assert label_keys_for_entry(db_session, sample_anime.system_id) == ["h-game", "nsfw"]
    assert label_keys_for_entry(db_session, hentai.system_id) == ["h-comic", "hentai", "nsfw"]
    return {"anime": sample_anime, "hentai": hentai, "franchise": sample_franchise}


def test_the_pass_removes_a_misplaced_gated_label(db_session, misplaced):
    enforce_gated_label_invariants(db_session)
    db_session.expire_all()

    assert label_keys_for_entry(db_session, misplaced["anime"].system_id) == ["nsfw"]
    assert label_keys_for_entry(db_session, misplaced["hentai"].system_id) == ["hentai", "nsfw"]
    # The mirror: a group's gated label is left where it is.
    assert "h-game" in label_keys_for_group(db_session, "franchise", misplaced["franchise"].system_id)


def test_calculates_sync_removes_it_too(db_session, misplaced):
    run_sync_gated_labels(db_session)
    db_session.expire_all()

    assert label_keys_for_entry(db_session, misplaced["anime"].system_id) == ["nsfw"]
    assert label_keys_for_entry(db_session, misplaced["hentai"].system_id) == ["hentai", "nsfw"]
