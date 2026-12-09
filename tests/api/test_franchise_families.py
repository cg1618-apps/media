"""
Franchise families as hentai uses them: H-Comic, Hentai and H-Game are one
family, `restricted` (FRANCHISE_FAMILY_FOR_TYPE), so an h-comic and its hentai
adaptation may share a franchise, and a franchise carries the label of each
gated type in its type list.

The family mechanism itself - every write path, both directions, retyping a
franchise with entries - is tests/api/test_franchise_family.py. This file
keeps only what the second gated type adds.

Requires PostgreSQL (the run's own database). See tests/api/conftest.py.
"""

import uuid

import pytest

from app import models
from app.services.domain.content_labels import label_keys_for_franchise
from app.services.domain.hierarchy import resolve_franchise

ROUTE = "/api/franchise"


def _create(owner_client, franchise_type, name="Zvornik Family"):
    return owner_client.post(
        f"{ROUTE}/", json={"franchise_name_en": name, "franchise_type": franchise_type}
    )


# ---------------------------------------------------------------------------
# Mixed families are refused on every write path
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("franchise_type", ["Anime, Hentai", "Anime, H-Comic", "Anime, H-Game"])
def test_create_refuses_a_franchise_spanning_two_families(
    owner_client, db_session, franchise_type
):
    response = _create(owner_client, franchise_type)
    assert response.status_code == 422
    assert (
        db_session.query(models.Franchise)
        .filter_by(franchise_name_en="Zvornik Family")
        .count()
        == 0
    )


@pytest.mark.parametrize("method", ["put", "patch"])
def test_update_and_patch_refuse_a_type_spanning_two_families(
    owner_client, db_session, method
):
    created = _create(owner_client, "Anime").json()
    response = getattr(owner_client, method)(
        f"{ROUTE}/{created['system_id']}", json={"franchise_type": "Anime, Hentai"}
    )
    assert response.status_code == 422
    row = db_session.get(models.Franchise, uuid.UUID(created["system_id"]))
    db_session.refresh(row)
    assert row.franchise_type == "Anime"


@pytest.mark.parametrize("franchise_type", ["H-Comic, Hentai", "H-Comic, Hentai, H-Game"])
def test_the_restricted_family_types_are_one_family(owner_client, franchise_type):
    """The mirror of the refusals above."""
    assert _create(owner_client, franchise_type, name="Zvornik Gated").status_code == 200


@pytest.mark.parametrize("method", ["put", "patch"])
def test_a_franchise_holding_a_hentai_cannot_become_mainstream(
    owner_client, db_session, method
):
    created = _create(owner_client, "Hentai").json()
    entry = owner_client.post(
        "/api/hentai/",
        json={"hentai_name_cn": "Zvornik Held", "franchise_id": created["system_id"]},
    )
    assert entry.status_code == 201, entry.text

    response = getattr(owner_client, method)(
        f"{ROUTE}/{created['system_id']}", json={"franchise_type": "Anime"}
    )
    assert response.status_code == 422, response.text
    # Within the family it may be retyped: the refusal is about the family.
    response = getattr(owner_client, method)(
        f"{ROUTE}/{created['system_id']}", json={"franchise_type": "H-Comic, Hentai"}
    )
    assert response.status_code == 200, response.text


# ---------------------------------------------------------------------------
# Labels: one per gated type in the list
# ---------------------------------------------------------------------------


def test_a_franchise_holding_both_gated_types_carries_both_labels(
    owner_client, db_session
):
    created = _create(owner_client, "H-Comic, Hentai").json()
    assert label_keys_for_franchise(db_session, uuid.UUID(created["system_id"])) == [
        "h-comic",
        "hentai",
        "nsfw",
    ]


def test_a_franchise_of_all_three_restricted_types_carries_all_three_labels(
    owner_client, db_session
):
    created = _create(owner_client, "H-Comic, Hentai, H-Game").json()
    assert label_keys_for_franchise(db_session, uuid.UUID(created["system_id"])) == [
        "h-comic",
        "h-game",
        "hentai",
        "nsfw",
    ]


def test_a_franchise_gaining_hentai_gains_its_label(owner_client, db_session):
    created = _create(owner_client, "H-Comic").json()
    franchise_id = uuid.UUID(created["system_id"])
    assert label_keys_for_franchise(db_session, franchise_id) == ["h-comic", "nsfw"]

    response = owner_client.patch(
        f"{ROUTE}/{franchise_id}", json={"franchise_type": "H-Comic, Hentai"}
    )
    assert response.status_code == 200, response.text
    assert set(label_keys_for_franchise(db_session, franchise_id)) == {
        "h-comic",
        "hentai",
        "nsfw",
    }


# Each set that keeps a label keeps nsfw too, so the only rule it can break is
# the gated types'.
@pytest.mark.parametrize("keep", [["h-comic", "nsfw"], ["hentai", "nsfw"], []])
def test_neither_label_can_be_removed_from_a_franchise_holding_both(
    owner_client, db_session, keep
):
    created = _create(owner_client, "H-Comic, Hentai").json()
    franchise_id = created["system_id"]
    response = owner_client.put(
        f"/api/content-labels/franchise/{franchise_id}", json={"label_keys": keep}
    )
    assert response.status_code == 422
    assert "franchise carries the" in response.json()["detail"]
    assert set(label_keys_for_franchise(db_session, uuid.UUID(franchise_id))) == {
        "h-comic",
        "hentai",
        "nsfw",
    }


def test_a_mainstream_franchise_can_clear_its_labels(owner_client, db_session, nsfw_label):
    """The mirror: the refusal is for gated types' labels only."""
    created = _create(owner_client, "Anime").json()
    franchise_id = created["system_id"]
    assert owner_client.put(
        f"/api/content-labels/franchise/{franchise_id}", json={"label_keys": ["nsfw"]}
    ).status_code == 200
    response = owner_client.put(
        f"/api/content-labels/franchise/{franchise_id}", json={"label_keys": []}
    )
    assert response.status_code == 200
    assert label_keys_for_franchise(db_session, uuid.UUID(franchise_id)) == []


# ---------------------------------------------------------------------------
# Entries resolve within their family
#
# A save names its franchise by id; finding one by the media entry's names
# is the Pull's (resolve_franchise, called as pull.py calls it).
# ---------------------------------------------------------------------------


def test_an_h_comic_sits_in_a_hentai_franchise(owner_client, db_session):
    """The same family, named by id on a save and by name on a Pull."""
    hentai_franchise = models.Franchise(
        system_id=uuid.uuid4(), franchise_type="Hentai", franchise_name_en="Zvornik HF"
    )
    db_session.add(hentai_franchise)
    db_session.flush()

    by_id = owner_client.post(
        "/api/h-comic/",
        json={"h_comic_name_cn": "A", "region": "JP", "franchise_id": str(hentai_franchise.system_id)},
    )
    assert by_id.status_code == 201, by_id.text
    assert by_id.json()["franchise_id"] == str(hentai_franchise.system_id)

    by_name = resolve_franchise(db_session, None, {"en": "Zvornik HF"}, "h-comic")
    assert str(by_name) == str(hentai_franchise.system_id)


def test_an_h_comic_and_its_hentai_resolve_to_one_franchise(db_session):
    h_comic = resolve_franchise(db_session, None, {"en": "Zvornik Shared"}, "h-comic")
    hentai = resolve_franchise(db_session, None, {"en": "Zvornik Shared"}, "hentai")
    assert str(hentai) == str(h_comic)


def test_a_mainstream_entry_does_not_match_a_franchise_of_any_restricted_type(db_session):
    for franchise_type in ("H-Comic", "Hentai", "H-Game", "H-Comic, Hentai, H-Game"):
        db_session.add(
            models.Franchise(
                system_id=uuid.uuid4(),
                franchise_type=franchise_type,
                franchise_name_en="Zvornik Gated Only",
            )
        )
    db_session.flush()
    found = resolve_franchise(db_session, None, {"en": "Zvornik Gated Only"}, "manga")
    created = db_session.get(models.Franchise, uuid.UUID(str(found)))
    assert created.franchise_type == "Manga"
