"""
System Options' entity rows are served by the server: each record kind
(Studio, Publisher, every person role, Character) with its table, role,
scopes and count, counted as the viewer may see them.

A session whose mode hides H-Comic is not told the club role exists, nor that
H-Comic is anyone's scope; the mirror is the owner, whose mode shows it. The
seeded `h-comic` content label is what makes the hiding possible.
Requires PostgreSQL (the run's own database). See tests/api/conftest.py.
"""

from app import models
from app.services.rbac.permissions import PERM_MANAGE_OPTIONS
from tests.api.conftest import make_viewer


def _rows(client):
    response = client.get("/api/options/entity-records")
    assert response.status_code == 200, response.text
    return response.json()


def test_rows_come_in_reading_order(owner_client):
    tables = [(row["table"], row["role"]) for row in _rows(owner_client)]
    assert tables[0] == ("studio", None)
    assert tables[1] == ("publisher", None)
    assert tables[-1] == ("character", None)
    assert ("person", "seiyuu") in tables


def test_a_narrow_session_is_not_told_about_club(db_session, client):
    assert db_session.query(models.ContentLabel).filter_by(key="h-comic").count() == 1
    make_viewer(db_session, client, "optionsnarrow", {PERM_MANAGE_OPTIONS}, label_keys=())
    rows = _rows(client)
    assert all(row["role"] != "club" for row in rows)
    assert all("h-comic" not in row["scopes"] for row in rows)


def test_the_owner_is_told_about_club(owner_client):
    """The mirror."""
    rows = {(row["table"], row["role"]): row for row in _rows(owner_client)}
    assert rows[("person", "club")]["scopes"] == ["h-comic"]
    assert "h-comic" in rows[("person", "illustrator")]["scopes"]
