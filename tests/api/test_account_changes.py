"""
Account changes on /users and the sign-in counters around them.

- A login token names its account by id, so a rename keeps its sessions, the
  admin's own included.
- A wrong current password on the own-password change counts against the
  username as a failed sign-in does, and shares its limit.
- A right password clears the username's failure count whatever the
  account's status.
- Deleting an account keeps the catalogue notes, quotes and memes it wrote,
  unattributed, and takes its personal notes.
- Approve, decline, create, edit and delete each write a Data Control Log row.

Every refusal is paired with its mirror on the same fixture.
"""

import json
import uuid

import pytest
from fastapi.testclient import TestClient

from app import models
from app.main import app
from app.models.system import USER_STATUS_DISABLED, USER_STATUS_PENDING
from tests.api.conftest import role_id_for
from tests.api.test_account_lifecycle import login, make_account, token_for, whoami

PASSWORD = "/api/account/password"


@pytest.fixture
def kana(db_session, client):
    return make_account(db_session, "kana", "kana-pw")


@pytest.fixture
def mio(db_session, client):
    return make_account(db_session, "mio", "mio-pw")


def _signed_in(cookie):
    c = TestClient(app)
    c.cookies.set("access_token", cookie)
    return c


# ---------------------------------------------------------------------------
# Rename keeps sessions
# ---------------------------------------------------------------------------


def test_renaming_an_account_keeps_its_sessions(admin_client, kana, mio):
    kana_cookie = token_for("kana", "kana-pw")
    mio_cookie = token_for("mio", "mio-pw")

    r = admin_client.patch(f"/api/users/{kana.id}", json={"username": "kana2"})
    assert r.status_code == 200, r.text

    assert whoami(kana_cookie) == "kana2"
    assert whoami(mio_cookie) == "mio"


def test_a_password_set_with_the_rename_still_ends_the_sessions(
    admin_client, kana
):
    """The mirror: the same token stops once the save also sets a password."""
    cookie = token_for("kana", "kana-pw")
    r = admin_client.patch(
        f"/api/users/{kana.id}", json={"username": "kana2", "password": "fresh"}
    )
    assert r.status_code == 200, r.text
    assert whoami(cookie) is None


def test_the_admin_renaming_itself_stays_signed_in(admin_user, client):
    cookie = token_for(admin_user.username, "testpass")
    c = _signed_in(cookie)

    r = c.patch(f"/api/users/{admin_user.id}", json={"username": "aaa_renamed"})
    assert r.status_code == 200, r.text

    assert whoami(cookie) == "aaa_renamed"
    # Still the admin: the next admin-only request answers.
    assert c.get("/api/users/").status_code == 200


def test_a_switched_mode_survives_a_rename(db_session, admin_client, kana):
    """The mode-switch cookie names the account by id too."""
    safe = (
        db_session.query(models.AccessMode)
        .filter(models.AccessMode.key == "safe")
        .one()
    )
    c = _signed_in(token_for("kana", "kana-pw"))
    assert c.post("/api/auth/access-mode", json={"mode_id": str(safe.system_id)}).status_code == 200
    assert c.get("/api/auth/me").json()["mode"]["key"] == "safe"

    admin_client.patch(f"/api/users/{kana.id}", json={"username": "kana2"})

    me = c.get("/api/auth/me").json()
    assert me["username"] == "kana2"
    assert me["mode"]["key"] == "safe"


# ---------------------------------------------------------------------------
# Own password change counts against the username
# ---------------------------------------------------------------------------


def _change(c, current, new="newer"):
    return c.put(PASSWORD, json={"current_password": current, "new_password": new})


def test_five_wrong_current_passwords_lock_the_username(kana):
    c = _signed_in(token_for("kana", "kana-pw"))
    for _ in range(5):
        assert _change(c, "wrong").status_code == 400

    # Locked: the sign-in refuses even the right password...
    assert login("kana", "kana-pw", ip="10.1.0.1").status_code == 429
    # ...and so does the change itself.
    assert _change(c, "kana-pw").status_code == 429


def test_four_wrong_current_passwords_do_not(kana):
    """The mirror: one under the limit, both still work."""
    c = _signed_in(token_for("kana", "kana-pw"))
    for _ in range(4):
        assert _change(c, "wrong").status_code == 400
    assert login("kana", "kana-pw", ip="10.1.0.2").status_code == 200


def test_failed_sign_ins_count_toward_the_change_too(kana):
    c = _signed_in(token_for("kana", "kana-pw"))
    for _ in range(5):
        assert login("kana", "wrong", ip="10.1.0.3").status_code == 401
    assert _change(c, "kana-pw").status_code == 429


# ---------------------------------------------------------------------------
# A right password clears the count, whatever the status
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("status", [USER_STATUS_PENDING, USER_STATUS_DISABLED])
def test_a_right_password_clears_the_count_of_a_held_account(
    db_session, client, status
):
    make_account(db_session, "held", "held-pw", status=status)
    for _ in range(4):
        assert login("held", "wrong").status_code == 401
    assert login("held", "held-pw").status_code == 403
    # Cleared: four more failures still answer 401, and the right password
    # is told the status rather than the lock. Without the clear, the sixth
    # failure in the window would already be 429.
    for _ in range(4):
        assert login("held", "wrong").status_code == 401
    assert login("held", "held-pw").status_code == 403


# ---------------------------------------------------------------------------
# Delete: what goes and what stays
# ---------------------------------------------------------------------------


def _note(db, anime, author, section, personal=False, content="x"):
    note = models.Note(
        system_id=uuid.uuid4(),
        media_id=anime.system_id,
        section=section,
        content=content,
        author_id=author.id,
        personal=personal,
    )
    db.add(note)
    return note


def test_deleting_an_account_keeps_what_it_wrote_for_the_catalogue(
    db_session, admin_client, sample_anime, kana, mio
):
    catalogue = _note(db_session, sample_anime, kana, "remark", content="留")
    own = _note(db_session, sample_anime, kana, "personal_notes", content="私")
    mine_in_mixed = _note(
        db_session, sample_anime, kana, "advantages", personal=True
    )
    others = _note(db_session, sample_anime, mio, "personal_notes", content="他")
    quote = models.Quote(system_id=uuid.uuid4(), text="名台詞", author_id=kana.id)
    meme = models.Meme(
        system_id=uuid.uuid4(),
        media_id=sample_anime.system_id,
        text="梗",
        author_id=kana.id,
    )
    db_session.add_all([quote, meme])
    db_session.flush()
    ids = {
        "catalogue": catalogue.system_id,
        "own": own.system_id,
        "mixed": mine_in_mixed.system_id,
        "others": others.system_id,
    }

    r = admin_client.delete(f"/api/users/{kana.id}")
    assert r.status_code == 204, r.text
    db_session.expire_all()

    def note(key):
        return db_session.get(models.Note, ids[key])

    assert note("catalogue") is not None and note("catalogue").author_id is None
    assert db_session.get(models.Quote, quote.system_id).author_id is None
    assert db_session.get(models.Meme, meme.system_id).author_id is None
    assert note("own") is None
    assert note("mixed") is None
    # Another account's personal note is untouched.
    assert note("others") is not None and note("others").author_id == mio.id


def test_a_deleted_accounts_sessions_stop(admin_client, kana):
    cookie = token_for("kana", "kana-pw")
    assert whoami(cookie) == "kana"
    admin_client.delete(f"/api/users/{kana.id}")
    assert whoami(cookie) is None


# ---------------------------------------------------------------------------
# The Data Control Log
# ---------------------------------------------------------------------------


def _log_rows(db):
    return (
        db.query(models.DataControlLog)
        .filter(models.DataControlLog.action_main == "Account")
        .order_by(models.DataControlLog.id)
        .all()
    )


def _details(row):
    return json.loads(row.details_json)


def test_create_edit_and_delete_are_logged(db_session, admin_client, admin_user):
    assert _log_rows(db_session) == []
    r = admin_client.post(
        "/api/users/",
        json={
            "username": "logged",
            "password": "pw",
            "role_id": str(role_id_for(db_session, "user")),
        },
    )
    assert r.status_code == 201, r.text
    user_id = r.json()["id"]
    assert admin_client.patch(
        f"/api/users/{user_id}", json={"username": "logged2", "password": "pw2"}
    ).status_code == 200
    assert admin_client.delete(f"/api/users/{user_id}").status_code == 204

    rows = _log_rows(db_session)
    assert [r.action_specific for r in rows] == [
        "Create Account",
        "Edit Account",
        "Delete Account",
    ]
    assert all(r.type == "Manual" and r.status == "Success" for r in rows)
    assert _details(rows[0]) == {
        "account": "logged",
        "by": admin_user.username,
        "role": "user",
    }
    assert _details(rows[1])["changed"] == ["username (was logged)", "password"]
    # A value never reaches the log.
    assert "pw2" not in rows[1].details_json
    assert _details(rows[2])["account"] == "logged2"


def test_an_edit_that_changes_nothing_logs_nothing(db_session, admin_client, kana):
    """The mirror of the edit row: the same route, nothing different."""
    r = admin_client.patch(f"/api/users/{kana.id}", json={"username": "kana"})
    assert r.status_code == 200
    assert _log_rows(db_session) == []


def test_a_refused_edit_logs_nothing(db_session, admin_client, admin_user):
    r = admin_client.patch(
        f"/api/users/{admin_user.id}", json={"status": USER_STATUS_DISABLED}
    )
    assert r.status_code == 409
    assert _log_rows(db_session) == []


def test_approve_and_decline_are_logged(db_session, admin_client):
    first = make_account(db_session, "waiting1", status=USER_STATUS_PENDING)
    second = make_account(db_session, "waiting2", status=USER_STATUS_PENDING)

    assert admin_client.post(f"/api/users/{first.id}/approve", json={}).status_code == 200
    assert admin_client.post(f"/api/users/{second.id}/reject").status_code == 204

    rows = _log_rows(db_session)
    assert [(r.action_specific, _details(r)["account"]) for r in rows] == [
        ("Approve Registration", "waiting1"),
        ("Decline Registration", "waiting2"),
    ]
    assert _details(rows[0])["role"] == "user"


def test_an_access_mode_change_is_logged_as_an_edit(db_session, admin_client, kana):
    r = admin_client.put(
        f"/api/users/{kana.id}/access-modes",
        json={"ceiling": "borderline", "default": "normal"},
    )
    assert r.status_code == 200, r.text
    rows = _log_rows(db_session)
    assert [r.action_specific for r in rows] == ["Edit Account"]
    assert _details(rows[0])["changed"] == ["access modes (borderline / normal)"]


# ---------------------------------------------------------------------------
# Manage authorization's description
# ---------------------------------------------------------------------------


def test_manage_authorization_makes_no_claim_about_pull(admin_client):
    """Pull skips the account and label tabs without admin.authz, so Run
    pipelines cannot rewrite accounts."""
    from app.services.rbac.permissions import ADMIN_PERMISSION_LABELS

    label, description = ADMIN_PERMISSION_LABELS["authz"]
    assert label == "Manage Authorization"
    assert description.startswith("Create and edit roles and accounts")
    assert "Pull" not in description and "pipelines" not in description
