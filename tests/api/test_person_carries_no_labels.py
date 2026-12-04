"""
A person carries no content labels. A content rating and the connection rule
already hide one (app/services/rbac/shared_visibility.py), so there is no
person label table, route, response field, count or sheet tab.

The label reference is read with a label attached to an entry, so its rows
are not empty and a `person_count` column would have something to sit beside.

Requires PostgreSQL (the run's own database). See tests/api/conftest.py.
"""

from app import models
from app.database import Base
from app.services.pipelines.tabs import TAB_NAMES


def test_there_is_no_person_label_table():
    assert "person_content_label" not in Base.metadata.tables
    assert not hasattr(models, "PersonContentLabel")


def test_there_is_no_person_label_route(owner_client, person):
    body = {"label_keys": ["nsfw"]}
    put = owner_client.put(f"/api/content-labels/person/{person.system_id}", json=body)
    get = owner_client.get(f"/api/content-labels/person/{person.system_id}")
    assert put.status_code in (404, 405)
    assert get.status_code in (404, 405)


def test_a_person_response_carries_no_labels(owner_client, person):
    response = owner_client.get(f"/api/person/{person.system_id}")
    assert response.status_code == 200, response.text
    assert "content_labels" not in response.json()
    # The rating, which does hide a person, is still there.
    assert response.json()["content_rating"] == "normal"


def test_the_label_reference_counts_no_people(owner_client, hidden_anime):
    response = owner_client.get("/api/content-labels/")
    assert response.status_code == 200, response.text
    rows = {row["key"]: row for row in response.json()}
    assert rows["nsfw"]["entry_count"] >= 1
    assert all("person_count" not in row for row in rows.values())


def test_there_is_no_person_label_sheet_tab():
    assert "Media Content Label" in TAB_NAMES
    assert "Person Content Label" not in TAB_NAMES
