"""
Every entry needs at least one name, for every media type: the write routes
refuse with a 422 any create, update or patch whose result would leave every
one of the type's name columns blank after trimming.

Each refusal has a mirror on the same type that differs only in carrying one
name, so a green refusal proves the name rule refused and not something else
the payload got wrong.

Requires PostgreSQL (the run's own database). See tests/api/conftest.py.
"""

import pytest

from app.registry import MEDIA_REGISTRY

# The smallest payload each type accepts, besides its name. H-Comic needs a
# region; cartoon an airing type.
EXTRA = {
    "cartoon": {"airing_type": "TV"},
    "h_comic": {"region": "KR"},
}


def _path(key: str) -> str:
    return f"/api/{MEDIA_REGISTRY[key].route}"


def _fields(key: str) -> list[str]:
    return list(MEDIA_REGISTRY[key].model._name_fields)


def _blank_names(key: str) -> dict:
    """Every name column of the type, each blank in a different way."""
    blanks = ("", "   ", None)
    return {field: blanks[i % len(blanks)] for i, field in enumerate(_fields(key))}


def _extra(key: str, franchise_for) -> dict:
    """The type's EXTRA plus its franchise, which every Add and Modify names."""
    franchise_id = str(franchise_for(key).system_id)
    return {**EXTRA.get(key, {}), "franchise_id": franchise_id}


def _named(
    key: str, franchise_for, field_index: int = 0, name: str = "Zvornik"
) -> dict:
    payload = _blank_names(key)
    payload[_fields(key)[field_index]] = name
    return {**payload, **_extra(key, franchise_for)}


def _create(client, key: str, franchise_for) -> str:
    created = client.post(f"{_path(key)}/", json=_named(key, franchise_for))
    assert created.status_code == 201, created.text
    return created.json()["system_id"]


@pytest.mark.parametrize("key", MEDIA_REGISTRY)
def test_create_without_a_name_is_refused(
    owner_client, db_session, franchise_for, key
):
    model = MEDIA_REGISTRY[key].model
    before = db_session.query(model).count()

    response = owner_client.post(
        f"{_path(key)}/", json={**_blank_names(key), **_extra(key, franchise_for)}
    )

    assert response.status_code == 422, response.text
    assert "needs at least one name" in response.json()["detail"]
    assert db_session.query(model).count() == before


@pytest.mark.parametrize("key", MEDIA_REGISTRY)
def test_create_with_any_one_name_is_stored(owner_client, franchise_for, key):
    """The mirror: the same payload with its LAST name column filled."""
    last = len(_fields(key)) - 1
    response = owner_client.post(f"{_path(key)}/", json=_named(key, franchise_for, last))
    assert response.status_code == 201, response.text


@pytest.mark.parametrize("key", MEDIA_REGISTRY)
def test_update_that_blanks_every_name_is_refused(owner_client, franchise_for, key):
    system_id = _create(owner_client, key, franchise_for)

    response = owner_client.put(
        f"{_path(key)}/{system_id}",
        json={**_blank_names(key), **_extra(key, franchise_for)},
    )

    assert response.status_code == 422, response.text
    assert "needs at least one name" in response.json()["detail"]
    stored = owner_client.get(f"{_path(key)}/{system_id}").json()
    assert stored[_fields(key)[0]] == "Zvornik"


@pytest.mark.parametrize("key", MEDIA_REGISTRY)
def test_update_that_moves_the_name_to_another_column_is_stored(owner_client, franchise_for, key):
    system_id = _create(owner_client, key, franchise_for)

    response = owner_client.put(
        f"{_path(key)}/{system_id}", json=_named(key, franchise_for, 1, "Sarajevo")
    )

    assert response.status_code == 200, response.text
    assert response.json()[_fields(key)[1]] == "Sarajevo"


@pytest.mark.parametrize("key", MEDIA_REGISTRY)
def test_patch_whose_result_has_no_name_is_refused(owner_client, franchise_for, key):
    system_id = _create(owner_client, key, franchise_for)

    response = owner_client.patch(
        f"{_path(key)}/{system_id}", json={_fields(key)[0]: "  "}
    )

    assert response.status_code == 422, response.text
    assert "needs at least one name" in response.json()["detail"]
    stored = owner_client.get(f"{_path(key)}/{system_id}").json()
    assert stored[_fields(key)[0]] == "Zvornik"


@pytest.mark.parametrize("key", MEDIA_REGISTRY)
def test_patch_that_leaves_a_name_is_stored(owner_client, franchise_for, key):
    """The mirror: one patch that does not touch the names, and one that
    clears the only name while filling another."""
    system_id = _create(owner_client, key, franchise_for)
    first, second = _fields(key)[0], _fields(key)[1]

    untouched = owner_client.patch(f"{_path(key)}/{system_id}", json={})
    assert untouched.status_code == 200, untouched.text

    moved = owner_client.patch(
        f"{_path(key)}/{system_id}", json={first: None, second: "Sarajevo"}
    )
    assert moved.status_code == 200, moved.text
    assert moved.json()[second] == "Sarajevo"


def test_the_message_names_the_type(owner_client, franchise_for):
    response = owner_client.post(
        f"{_path('h_comic')}/", json=_extra("h_comic", franchise_for)
    )
    assert response.status_code == 422
    assert response.json()["detail"] == "An H-Comic entry needs at least one name."
