"""
API test fixtures.

Requires PostgreSQL to be running (the platform's dev-db). The run creates and
drops its own database, named in tests/conftest.py - see tests/databases.py.
"""

import os
import subprocess
import sys
import uuid
from datetime import timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import app.main as app_main
from app import models
from app.database import SQLALCHEMY_DATABASE_URL, Base
from app.dependencies import get_db
from app.main import app
from app.services import rate_limit
from app.services.domain.gated_labels import ensure_label, ensure_labels
from app.services.integrations import image_manager, sheets
from app.services.pipelines import backup as backup_pipeline
from app.services.pipelines import pull as pull_pipeline
from app.services.pipelines.marker import marker_matrix
from app.services.rbac import cache as rbac_cache
from app.services.rbac.modes import set_mode_ceiling
from app.services.rbac.permissions import (
    ENTITY_VIEW_PERMISSIONS,
    PERM_MANAGE_CATALOG,
    VIEW_PERMISSION_KEYS,
    view_perm,
)
from app.services.rbac.resolver import MODE_OVERRIDE_COOKIE
from app.services.rbac.seed import (
    default_user_permissions,
    ensure_rbac_seed,
    ensure_shared_accounts,
)
from app.services.rbac.seed_modes import (
    MODE_SAFE,
    MODE_UNRESTRICTED,
    ensure_access_mode_seed,
    mode_rank,
)
from app.services.security import create_access_token, get_password_hash
from tests import databases


def role_id_for(db, name):
    """
    users.role is a read-only mapping over role.name since migration C, so a
    fixture assigns role_id. The roles themselves are seeded once per session
    in test_engine.
    """
    from app import models

    role = db.query(models.Role).filter(models.Role.name == name).first()
    assert role is not None, f"role {name!r} not seeded"
    return role.system_id


# ---------------------------------------------------------------------------
# Database setup — one engine for the entire test session
# ---------------------------------------------------------------------------

@pytest.fixture(scope="session")
def test_engine():
    # Safety guard: never run a destructive schema reset against a non-test DB.
    db_name = SQLALCHEMY_DATABASE_URL.rsplit("/", 1)[-1].split("?")[0]
    assert "test" in db_name, f"Refusing to reset non-test database: {db_name!r}"

    # The run's own database, created empty by tests/conftest.py's
    # pytest_configure - so there is no stale schema to reset, and no other
    # run's tables to wipe. create_all is a no-op if app.main's import-time
    # ensure_schema already built it.
    engine = create_engine(SQLALCHEMY_DATABASE_URL)
    Base.metadata.create_all(bind=engine)

    # The roles migration A seeds. conftest never runs Alembic, so they are
    # created here instead - once, committed, session-wide. Doing it here
    # rather than per test keeps the lifespan's own idempotent seed to a
    # SELECT, and stops it contending with an open test transaction.
    seeding = sessionmaker(bind=engine)()
    ensure_rbac_seed(seeding)
    # The access modes, for the SAME reason and it is not optional: the
    # lifespan seeds them too, and `with TestClient(app)` runs the lifespan on
    # its own connection. If a test transaction has already inserted the four
    # modes uncommitted, the lifespan's INSERT blocks on access_mode.key
    # forever - the test waits on the client and the client waits on the test.
    # Seeding here, committed and session-wide, keeps the lifespan's copy to a
    # SELECT.
    ensure_access_mode_seed(seeding)
    seeding.commit()
    # The six content labels. The lifespan writes them too, on its own
    # connection; writing them here first, committed, keeps the lifespan's
    # copy to a SELECT for the same reason as the modes above. They exist in
    # every test from here on, as they do on every real database - so a narrow
    # mode is never vacuously narrow on this axis.
    ensure_labels(seeding)
    seeding.commit()
    # The two shared accounts, for the same reason again: the lifespan
    # creates them on its own connection, and seeding them here first keeps
    # its copy to a SELECT.
    ensure_shared_accounts(seeding)
    seeding.commit()
    seeding.close()

    yield engine
    engine.dispose()


# ---------------------------------------------------------------------------
# Migrated databases - the real `alembic upgrade head`, built once per run
# ---------------------------------------------------------------------------

ROOT = Path(__file__).resolve().parents[2]


def run_alembic(database: str, *args: str) -> subprocess.CompletedProcess:
    """Alembic as a SUBPROCESS, pointed at one database.

    `alembic/env.py` imports the URL from `app.database` at module scope and
    ignores alembic.ini's, so pointing it at another database means setting
    POSTGRES_DB before that import - which an already-running test process
    cannot do. A subprocess is also what a human runs.
    """
    return subprocess.run(
        [sys.executable, "-m", "alembic", *args],
        cwd=ROOT,
        env={**os.environ, "POSTGRES_DB": database},
        capture_output=True,
        text=True,
    )


@pytest.fixture(scope="session")
def migrated_head():
    """A database built from empty by `alembic upgrade head`, once per run.

    Building the chain from zero is the most expensive thing the suite does,
    so every generic guard reads this one. It is READ-ONLY: a test that
    downgrades or seeds takes `migrated_head_copy` instead.
    """
    with databases.scratch() as name:
        result = run_alembic(name, "upgrade", "head")
        assert result.returncode == 0, (
            f"alembic upgrade head failed on an empty database:\n"
            f"{result.stdout[-3000:]}\n{result.stderr[-3000:]}"
        )
        yield name


@pytest.fixture
def migrated_head_copy(migrated_head):
    """A private copy of `migrated_head`, free to downgrade or write to.

    `CREATE DATABASE ... TEMPLATE` copies files rather than replaying the
    chain, so it costs seconds. It needs no connection open to the template,
    which is why every reader of `migrated_head` disposes its engine.
    """
    with databases.scratch(template=migrated_head) as name:
        yield name


@pytest.fixture(scope="session")
def created_from_models():
    """A database built by `Base.metadata.create_all`, once per run - the
    other side of every comparison with `migrated_head`. Read-only."""
    with databases.scratch() as name:
        engine = create_engine(databases.server_url(name))
        try:
            Base.metadata.create_all(bind=engine)
        finally:
            engine.dispose()
        yield name


@pytest.fixture
def scratch_database():
    """One empty database for a test that builds its own chain."""
    with databases.scratch() as name:
        yield name


@pytest.fixture(autouse=True)
def _no_real_cover_moves(monkeypatch):
    """
    Stop the lifespan copying the developer's real cover folders.

    Every `with TestClient(app)` runs the lifespan, which copies a renamed owner
    type's folder under static/covers - the developer's real covers, whose
    stored keys in the development database the test run does not migrate.
    The copy itself is tested against tmp_path in
    tests/unit/test_copy_legacy_cover_folders.py.
    """
    monkeypatch.setattr(app_main, "copy_legacy_cover_folders", lambda *a, **k: None)


@pytest.fixture(autouse=True)
def _no_real_cover_downloads(monkeypatch):
    """
    Stop a test from reaching the network for a cover image.

    image_manager writes to the developer's real static/covers, so a route that
    fills from an external API - PUT /api/studio/{id} runs autofill_studio_from_mal
    on every update - silently left one downloaded file per test run behind. They
    were invisible while every image sat in one flat directory.

    The raised error does NOT fail the test: every autofill wraps its work in
    `except Exception` and logs, so this stops the download and the test carries
    on. It is a backstop, not a detector - a test that means to exercise a fill
    still stubs the fetcher or download_cover_image itself.
    """

    def _blocked(*args, **kwargs):
        raise AssertionError(
            "A test tried to download a cover image. Stub the fetcher or "
            "download_cover_image instead of reaching the network."
        )

    monkeypatch.setattr(image_manager.requests, "get", _blocked)


@pytest.fixture(autouse=True)
def _no_real_google_sheets(monkeypatch):
    """
    Stop a test from reaching the real Google Sheet.

    The same idea as the cover-image guard above, with a worse failure mode.
    Backup and Pull talk to a live spreadsheet using the developer's real
    credentials, and the test database is EMPTY - so a test that reached the
    backup path for real would write header-only tabs over the production
    sheet and trim everything beneath. That is precisely how 16,774 rows were
    erased on 2026-09-12; see tests/api/test_backup_never_blanks_a_tab.py for
    the defect that made a header-only write destructive.

    Unlike the cover guard this one IS a detector, not a backstop: nothing in
    the pipelines swallows it, so a test that trips it goes red. Every test
    that means to exercise Backup or Pull already stubs `bulk_overwrite_sheet`
    or `get_all_raw_rows` and never reaches this accessor. Before this fixture
    that was a per-test discipline, and the cost of one future test forgetting
    was not a red test but a destroyed backup.

    tests/api/test_no_real_sheets_in_tests.py proves the guard is armed -
    without it, deleting this fixture would break nothing visible.
    """

    def _blocked(tab_name=None, *args, **kwargs):
        raise AssertionError(
            f"A test tried to reach the real Google Sheet (tab {tab_name!r}). "
            "The test database is empty, so a real backup write would blank "
            "the production sheet. Stub bulk_overwrite_sheet or "
            "get_all_raw_rows instead."
        )

    monkeypatch.setattr(sheets, "get_google_sheet_tab", _blocked)
    # Every whole-sheet call (deleting tabs, reading the Backup Info marker)
    # opens the spreadsheet through this, so blocking it covers them all.
    monkeypatch.setattr(sheets, "_get_google_spreadsheet", _blocked)
    # The whole-sheet calls the pipelines make besides reading and writing a
    # tab, stubbed the way a test stubs bulk_overwrite_sheet: Backup deletes
    # nothing, and Pull reads the marker of a Backup that completed. A test
    # about either patches it itself.
    monkeypatch.setattr(backup_pipeline, "delete_unlisted_tabs", lambda keep: [])
    monkeypatch.setattr(
        pull_pipeline,
        "read_backup_info",
        lambda: marker_matrix(
            started_at="2026-01-01T00:00:00", completed_at="2026-01-01T00:01:00"
        ),
    )


@pytest.fixture(autouse=True)
def _workers_use_the_test_session(request, monkeypatch):
    """
    A worker a route starts - the Calculate All after a Fill or Replace of
    one type, a Backup, a Pull - opens its own session from
    data_control.SessionLocal. In a test that has a db_session it gets that
    one instead, which it must not close: a session of its own would commit
    outside the test's transaction, and its rows would outlive the test and
    land in every later test's log.
    """
    if "db_session" not in request.fixturenames:
        return
    from app.routers import data_control

    db_session = request.getfixturevalue("db_session")
    monkeypatch.setattr(db_session, "close", lambda: None)
    monkeypatch.setattr(data_control, "SessionLocal", lambda: db_session)


@pytest.fixture
def backup_ready(db_session):
    """
    One entry in the catalogue. Backup refuses a database whose Media table is
    empty (the wrong-database guard in pipelines/backup.py), so a test that
    runs Backup over data with no entry of its own asks for this.
    """
    entry = models.Anime(anime_name_cn="備份守衛")
    db_session.add(entry)
    db_session.flush()
    return entry


@pytest.fixture(autouse=True)
def _clear_permission_cache():
    """
    Drop all THREE process-global caches between tests.

    They outlive a test's rolled-back transaction, so a stale entry leaks
    grants between tests. bump() clears the role cache, the access-mode item
    cache and the per-account denial cache together - if it ever stops doing
    that, mode state leaks here and the failures are random and
    order-dependent, which is the most expensive kind to debug.
    """
    rbac_cache.bump()
    yield
    rbac_cache.bump()


@pytest.fixture(autouse=True)
def _clear_rate_limits():
    """
    Empty the login and reset rate limiter around every test.

    It is a process-global dict (app/services/rate_limit.py) and every test
    client calls from the same address, so without this the sixth test to get
    a password wrong would be refused with a 429 for reasons that have nothing
    to do with it.
    """
    rate_limit.clear()
    yield
    rate_limit.clear()


@pytest.fixture(scope="function")
def db_session(test_engine):
    """
    Yields a DB session wrapped in a transaction that rolls back after each test.
    Ensures full test isolation without needing to rebuild tables.
    """
    connection = test_engine.connect()
    transaction = connection.begin()
    # create_savepoint: session.commit()/rollback() inside the app act on a
    # SAVEPOINT, exactly as they act on a real transaction in production,
    # while the outer transaction still discards everything at teardown.
    # Without it a rollback in the code under test unwinds the whole outer
    # transaction and every row the test set up disappears mid-request.
    TestingSessionLocal = sessionmaker(
        bind=connection, join_transaction_mode="create_savepoint"
    )
    session = TestingSessionLocal()

    yield session

    session.close()
    if transaction.is_active:
        transaction.rollback()
    connection.close()


# ---------------------------------------------------------------------------
# FastAPI test clients
# ---------------------------------------------------------------------------

@pytest.fixture(scope="function")
def client(db_session):
    """Unauthenticated test client with test DB override."""

    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture(scope="function")
def admin_user(db_session):
    """
    An account on the `admin` role, as production's own is: no mode, no
    personal data, and exactly the admin's fixed permission set
    (permissions.ADMIN_FIXED_PERMISSIONS) - accounts, roles, access modes,
    pipelines, the request inbox, announcements, options, images and
    resources. It reads and writes no catalogue; a test that needs the
    catalogue uses owner_client.
    """
    user = models.User(
        id=uuid.uuid4(),
        username="aaa_testadmin",
        hashed_password=get_password_hash("testpass"),
        role_id=role_id_for(db_session, "admin"),
    )
    db_session.add(user)
    db_session.flush()
    # After the INSERT, not in it: the columns default to `normal` even when
    # None is passed. app/main.py parks the seeded admin the same way.
    set_mode_ceiling(db_session, user, None, None)
    return user


@pytest.fixture(scope="function")
def admin_client(db_session, admin_user):
    """Authenticated client for the admin account. No mode: the admin
    resolves the empty object set, like the real one."""

    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db

    token = create_access_token({"sub": admin_user.username, "role": "admin"})

    with TestClient(app) as c:
        c.cookies.set("access_token", f"Bearer {token}")
        yield c

    app.dependency_overrides.clear()


@pytest.fixture(scope="function")
def owner_user(db_session):
    """
    The installation's owner: a `super`-role account, at ceiling and default
    `unrestricted` (set by owner_client). The account owner_client's requests
    act as, so a test that seeds a personal row (list_row, sample_anime)
    hangs it on the same user the request resolves to.

    `super`, because that is the role that reads and writes the whole
    catalogue; the admin role does neither. It holds no
    is_installation_owner flag - the flag is unique, and tests that are about
    it set it on an account of their own - and is the owner by the fallback:
    the first active member account by username.
    """
    user = models.User(
        id=uuid.uuid4(),
        username="aaa_testowner",
        hashed_password=get_password_hash("testpass"),
        role_id=role_id_for(db_session, "super"),
        # Every account switch on: the owner's own account reads its quotes
        # and memes, and no role holds a feature without its switch.
        feature_quotes_memes=True,
        feature_favourites=True,
        feature_music_status=True,
        feature_mod_status=True,
    )
    db_session.add(user)
    db_session.flush()
    return user


@pytest.fixture(scope="function")
def owner_client(db_session, owner_user):
    """Authenticated client for the installation owner (a `super` account
    in mode `unrestricted`): every catalogue read and write, every personal
    feature, everything but admin.authz."""

    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db

    mode_id = seed_modes_and_grant(db_session, owner_user)
    token = create_access_token(
        {"sub": owner_user.username, "role": "super", "mode": str(mode_id or "")}
    )

    with TestClient(app) as c:
        c.cookies.set("access_token", f"Bearer {token}")
        yield c

    app.dependency_overrides.clear()


@pytest.fixture(scope="function")
def plain_user(db_session):
    """A signed-in member on the `user` role: guest reads plus the two self.*."""
    user = models.User(
        id=uuid.uuid4(),
        username="plainuser",
        hashed_password=get_password_hash("testpass"),
        role_id=role_id_for(db_session, "user"),
    )
    db_session.add(user)
    db_session.flush()
    return user


@pytest.fixture(scope="function")
def user_client(db_session, plain_user):
    """Authenticated non-admin test client - the `user` role, not `admin`."""

    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db

    mode_id = seed_modes_and_grant(db_session, plain_user)
    token = create_access_token(
        {"sub": plain_user.username, "role": "user", "mode": str(mode_id or "")}
    )

    with TestClient(app) as c:
        c.cookies.set("access_token", f"Bearer {token}")
        yield c

    app.dependency_overrides.clear()


# ---------------------------------------------------------------------------
# Access modes
# ---------------------------------------------------------------------------
# The object axis. A signed-in caller with no `mode` claim resolves the EMPTY
# object set - fail-closed, and correct in production - so every authenticated
# fixture client has to carry a mode, and the mode has to be within the
# account's ceiling (users.mode_ceiling). A fixture account starts at the
# columns' default, `normal` / `normal`, like an invited one.

def all_field_group_keys() -> set:
    """Every field group, as a set. Imported lazily: field_groups sits in an
    import cycle that only raises when it is loaded first."""
    from app.services.rbac.field_groups import FIELD_GROUP_KEYS

    return set(FIELD_GROUP_KEYS)


def seed_modes_and_grant(db, user):
    """Put THIS user at ceiling and default `unrestricted`.

    What a fixture client needs to behave like the owner's account: every
    label and every field group. Returns the default mode's id, for the
    login token's decorative `mode` claim.
    """
    from app.services.rbac.modes import default_mode_id

    user.mode_ceiling = MODE_UNRESTRICTED
    user.mode_default = MODE_UNRESTRICTED
    db.flush()
    rbac_cache.bump()
    return default_mode_id(db, user)


def grant_bespoke_mode(db, user, username, field_groups=None, label_keys=None):
    """
    Put `user` in a fixed mode narrowed to exactly `field_groups` and
    `label_keys`, and return that mode.

    There are no bespoke modes: the four are fixed and what each shows is
    derived. So the narrowing is done the way production does it - the lowest
    mode whose derived sets contain the request becomes the account's ceiling
    and default, and per-account DENIALS take away the difference. Any subset
    of what the ladder can show is reproduced exactly; a request no mode can
    satisfy fails here, loudly, rather than quietly testing something else.

    Defaults are "everything": `unrestricted` with no denial, so a test that
    does not care about the object axis gets the unnarrowed answer.
    """
    from app.services.rbac.labels import labels_shown_in
    from app.services.rbac.seed_modes import MODE_ORDER, field_groups_shown_in

    ensure_access_mode_seed(db)
    every_label = {row.key: row.system_id for row in db.query(models.ContentLabel)}
    groups = all_field_group_keys() if field_groups is None else set(field_groups)
    wanted = set(every_label) if label_keys is None else set(label_keys)

    def shown_labels(key):
        # unrestricted shows every row, the others what the code says.
        return set(every_label) if key == MODE_UNRESTRICTED else set(labels_shown_in(key))

    for mode_key in MODE_ORDER:
        if wanted <= shown_labels(mode_key) and groups <= set(
            field_groups_shown_in(mode_key)
        ):
            break
    else:
        raise AssertionError(
            f"no access mode shows labels {sorted(wanted)} and field groups "
            f"{sorted(groups)}; the four modes are fixed"
        )
    target = (
        db.query(models.AccessMode).filter(models.AccessMode.key == mode_key).one()
    )
    user.mode_ceiling = mode_key
    user.mode_default = mode_key
    db.flush()
    for key in sorted(shown_labels(mode_key) - wanted):
        db.add(models.UserAccessModeDenial(user_id=user.id, label_id=every_label[key]))
    for key in sorted(set(field_groups_shown_in(mode_key)) - groups):
        db.add(models.UserAccessModeDenial(user_id=user.id, field_group_key=key))
    db.flush()
    rbac_cache.bump()
    return target


@pytest.fixture
def access_modes(db_session):
    """The four seeded modes. create_all does not run the lifespan."""
    ensure_access_mode_seed(db_session)
    rbac_cache.bump()


@pytest.fixture
def mode(db_session, access_modes):
    def _get(key):
        return (
            db_session.query(models.AccessMode)
            .filter(models.AccessMode.key == key)
            .one()
        )

    return _get


@pytest.fixture
def grant_mode(db_session, mode):
    """Let `user` use a seeded mode, optionally denying some labels.

    Raises the account's ceiling to the mode if it sits below it, and never
    lowers it. `is_default=True` also makes it the login default. Denials
    name label KEYS rather than ids, because that is what a test can read
    back, and like every denial they apply in every mode the account uses.
    Returns the mode.
    """

    def _grant(user, mode_key, denials=(), is_default=False):
        if user.mode_ceiling is None or mode_rank(user.mode_ceiling) < mode_rank(
            mode_key
        ):
            user.mode_ceiling = mode_key
        if is_default or user.mode_default is None:
            user.mode_default = mode_key
        db_session.flush()
        for key in denials:
            label = (
                db_session.query(models.ContentLabel)
                .filter(models.ContentLabel.key == key)
                .one()
            )
            db_session.add(
                models.UserAccessModeDenial(user_id=user.id, label_id=label.system_id)
            )
        db_session.flush()
        rbac_cache.bump()
        return mode(mode_key)

    return _grant


@pytest.fixture
def mode_client(db_session, owner_user, grant_mode):
    """A client sitting in one named mode.

    The mode travels in the access_mode override cookie exactly as it does
    after a switch in production, so these tests exercise the real resolution
    path rather than a Viewer built by hand. The account's ceiling is raised
    to the mode if it sits below it.
    """

    def _client(mode_key, user=None, denials=()):
        user = user or owner_user
        target = grant_mode(user, mode_key, denials=denials)

        def override_get_db():
            yield db_session

        app.dependency_overrides[get_db] = override_get_db
        token = create_access_token({"sub": user.username, "role": user.role})
        override = create_access_token(
            {"sub": user.username, "mode": str(target.system_id)},
            expires_delta=timedelta(minutes=60),
        )
        c = TestClient(app)
        # domain= matters here and nowhere else. This client RECEIVES
        # Set-Cookie responses - the access-mode switch sets or clears the
        # override - and TestClient's own cookies land under
        # "testserver.local". A jar cookie set with no domain does not match,
        # so the two ACCUMULATE and httpx raises CookieConflict on the next
        # read. The other fixture clients never get a Set-Cookie back, which
        # is why they can omit it.
        c.cookies.set("access_token", f"Bearer {token}", domain="testserver.local")
        c.cookies.set(MODE_OVERRIDE_COOKIE, override, domain="testserver.local")
        return c

    yield _client
    app.dependency_overrides.clear()


@pytest.fixture(scope="function")
def super_user(db_session):
    """An account on the `super` role: both manage.* and no admin.authz.

    Extracted here because Phase A built this inline in five separate files.
    """
    user = models.User(
        id=uuid.uuid4(),
        username="root role",
        hashed_password=get_password_hash("testpass"),
        role_id=role_id_for(db_session, "super"),
    )
    db_session.add(user)
    db_session.flush()
    return user


@pytest.fixture(scope="function")
def super_client(db_session, super_user):
    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    mode_id = seed_modes_and_grant(db_session, super_user)

    token = create_access_token(
        {"sub": super_user.username, "role": "super", "mode": str(mode_id or "")}
    )
    with TestClient(app) as c:
        c.cookies.set("access_token", f"Bearer {token}")
        yield c

    app.dependency_overrides.clear()


HIDDEN_NAME = "Zvornik Hidden Sentinel"


def make_viewer(
    db_session, client, username, permissions, field_groups=None, label_keys=None
):
    """
    Log `client` in as a new user holding exactly `permissions`.

    `permissions` is the ROLE axis - what this account may DO. The two keyword
    arguments are the OBJECT axis, which left the role axis in Phase B: they
    narrow the account to exactly those field groups and labels, by denial.
    Both default to everything, so a test that only cares about capabilities
    need not mention them, and a test that narrows says so explicitly.
    """
    role = models.Role(
        system_id=uuid.uuid4(),
        name=f"role-{username}",
        label=username,
    )
    db_session.add(role)
    db_session.flush()
    for permission in permissions:
        db_session.add(
            models.RolePermission(role_id=role.system_id, permission=permission)
        )
    db_session.add(
        models.User(
            id=uuid.uuid4(),
            username=username,
            hashed_password=get_password_hash("x"),
            role_id=role.system_id,
        )
    )
    db_session.flush()
    rbac_cache.bump()

    user = (
        db_session.query(models.User)
        .filter(models.User.username == username)
        .one()
    )
    mode = grant_bespoke_mode(
        db_session, user, username, field_groups=field_groups, label_keys=label_keys
    )

    token = create_access_token(
        {"sub": username, "role": role.name, "mode": str(mode.system_id)}
    )
    client.cookies.set("access_token", f"Bearer {token}")
    return client


ALL_VIEW_PERMISSIONS = frozenset(view_perm(key) for key in VIEW_PERMISSION_KEYS)


def make_guest_reader(
    db_session,
    client,
    username="guestreader",
    extra=ALL_VIEW_PERMISSIONS,
):
    """
    Log `client` in as an account that sees exactly what a guest sees - this
    database's guest-role grants and the `safe` mode, which is what a
    logged-out visitor resolves - plus the role permissions in `extra`.

    Its role is bespoke, so it holds no feature switch: the feature gate
    admits only `user` and `super`. A quote or meme read uses quote_reader.

    For tests written against the anonymous `client` that read a surface now
    behind a view.* key. Moving them to `user_client` would change the object
    axis too (that client sits in `unrestricted`), so a label or field-group
    refusal would stop biting; this keeps every other part of the guest's
    answer and adds only the key.
    """
    guest = db_session.query(models.Role).filter(models.Role.name == "guest").one()
    held = {
        row.permission
        for row in db_session.query(models.RolePermission).filter(
            models.RolePermission.role_id == guest.system_id
        )
    }
    role = models.Role(
        system_id=uuid.uuid4(),
        name=f"role-{username}",
        label=username,
    )
    db_session.add(role)
    db_session.flush()
    for permission in sorted(held | set(extra)):
        db_session.add(
            models.RolePermission(role_id=role.system_id, permission=permission)
        )
    user = models.User(
        id=uuid.uuid4(),
        username=username,
        hashed_password=get_password_hash("x"),
        role_id=role.system_id,
    )
    user.mode_ceiling = MODE_SAFE
    user.mode_default = MODE_SAFE
    db_session.add(user)
    db_session.flush()
    safe = (
        db_session.query(models.AccessMode)
        .filter(models.AccessMode.key == MODE_SAFE)
        .one()
    )
    rbac_cache.bump()
    token = create_access_token(
        {"sub": username, "role": role.name, "mode": str(safe.system_id)}
    )
    client.cookies.set("access_token", f"Bearer {token}")
    return client


@pytest.fixture
def guest_reader(db_session, client):
    """`client`, logged in as make_guest_reader: a guest plus every view.* key
    - every role-gated read, on the guest's object axis."""
    return make_guest_reader(db_session, client)


@pytest.fixture
def quote_reader(db_session, client):
    """`client`, logged in as a real `user` account in the `safe` mode with
    the quotes-and-memes switch on.

    The quote and meme reads ask the switch, which the feature gate grants
    only on a `user` or `super` account - so the visibility tests run on a
    role the gate admits, and a 404 or a missing row is the visibility rule
    at work rather than the switch. `safe` is the guest's object axis, as
    guest_reader's is.
    """
    user = models.User(
        id=uuid.uuid4(),
        username="quotereader",
        hashed_password=get_password_hash("x"),
        role_id=role_id_for(db_session, "user"),
        feature_quotes_memes=True,
    )
    user.mode_ceiling = MODE_SAFE
    user.mode_default = MODE_SAFE
    db_session.add(user)
    db_session.flush()
    safe = (
        db_session.query(models.AccessMode)
        .filter(models.AccessMode.key == MODE_SAFE)
        .one()
    )
    rbac_cache.bump()
    token = create_access_token(
        {"sub": user.username, "role": "user", "mode": str(safe.system_id)}
    )
    client.cookies.set("access_token", f"Bearer {token}")
    return client


@pytest.fixture
def nsfw_label(db_session):
    """The `nsfw` label. It exists in every test - the code defines it and the
    session seed writes it - so this finds it rather than creating one.
    Shown from `normal` up, so a logged-out visitor (`safe`) never sees what
    carries it."""
    return ensure_label(db_session, "nsfw")


@pytest.fixture
def hidden_anime(db_session, sample_franchise, nsfw_label, list_row):
    entry = models.Anime(
        system_id=uuid.uuid4(),
        franchise_id=sample_franchise.system_id,
        anime_name_en=HIDDEN_NAME,
        airing_type="TV",
        airing_status="Finished Airing",
    )
    db_session.add(entry)
    db_session.flush()
    list_row(entry, status="Completed")
    db_session.add(
        models.MediaContentLabel(
            system_id=uuid.uuid4(),
            media_id=entry.system_id,
            label_id=nsfw_label.system_id,
        )
    )
    db_session.flush()
    return entry


@pytest.fixture
def catalog_writer(db_session, client):
    """
    A catalogue editor who cannot see the labelled entry.

    This account is the whole point of Phase C. Before Phase A it could not
    exist: every catalogue writer was is_root, and entry_visible
    short-circuits to True for those. Phase A made the capability axis
    independent of the object axis, so `manage.catalog` now says nothing about
    which entries you may reach.
    """

    def _make(username="catwriter", extra=frozenset(), label_keys=()):
        # label_keys=() is the point of the fixture: a mode carrying NO
        # labels. It used to be expressed by leaving label.nsfw off the role,
        # which the role axis can no longer say - object scoping moved to the
        # access mode in Phase B.
        return make_viewer(
            db_session,
            client,
            username,
            # The entity-page keys too: an editor of studios, people and
            # characters reads their pages, and the seeded member does not.
            default_user_permissions()
            | ENTITY_VIEW_PERMISSIONS
            | {PERM_MANAGE_CATALOG}
            | set(extra),
            label_keys=label_keys,
        )

    return _make


# ---------------------------------------------------------------------------
# Sample data fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def sample_collection(db_session):
    c = models.Collection(
        system_id=uuid.uuid4(),
        collection_name_en="Test Collection",
        collection_name_cn="測試合集",
    )
    db_session.add(c)
    db_session.flush()
    return c


@pytest.fixture
def sample_collected_franchise(db_session, sample_collection):
    """A franchise that belongs to sample_collection."""
    f = models.Franchise(
        system_id=uuid.uuid4(),
        franchise_type="Anime",
        franchise_name_en="Collected Franchise",
        collection_id=sample_collection.system_id,
    )
    db_session.add(f)
    db_session.flush()
    return f


@pytest.fixture
def sample_franchise(db_session):
    f = models.Franchise(
        system_id=uuid.uuid4(),
        franchise_type="Anime",
        franchise_name_en="Test Franchise",
        franchise_name_cn="測試系列",
    )
    db_session.add(f)
    db_session.flush()
    return f


@pytest.fixture
def franchise_for(db_session):
    """
    `franchise_for(media_type)` - a franchise of that media type's own
    franchise type, made once per test and type. Every media entry's Add
    and Modify names its franchise (R1), and a franchise named by id must be
    of the media entry's family, so an H-Comic cannot borrow the anime
    sample_franchise. A gated type's franchise carries that type's label.
    """
    from app.services.domain.gated_labels import ensure_franchise_labels
    from app.services.domain.hierarchy import FRANCHISE_TYPE_FOR

    made = {}

    def _make(media_type: str):
        key = media_type.replace("_", "-")
        if key not in made:
            franchise = models.Franchise(
                system_id=uuid.uuid4(),
                franchise_type=FRANCHISE_TYPE_FOR[key],
                franchise_name_en=f"{key} franchise",
            )
            db_session.add(franchise)
            db_session.flush()
            # A gated type's franchise carries its label, as one made
            # through POST /api/franchise/ does.
            ensure_franchise_labels(db_session, franchise)
            db_session.flush()
            made[key] = franchise
        return made[key]

    return _make


@pytest.fixture
def sample_series(db_session, sample_franchise):
    s = models.Series(
        system_id=uuid.uuid4(),
        franchise_id=sample_franchise.system_id,
        series_name_en="Test Series",
    )
    db_session.add(s)
    db_session.flush()
    return s


@pytest.fixture
def list_row(db_session, owner_user):
    """Give an entry the acting user's `user_media_list` row.

    Step 1 moved the personal fields off the detail tables, so a test that
    needs an entry to be Completed (or rated, or part-watched) writes them
    here instead of as constructor kwargs.

    `owner_user`, because that is the account `owner_client` acts as, and a
    personal read is answered from the caller's own list. It used to matter
    for a second reason - the lifespan seeds an admin named "admin" that sorts
    first and would have won `acting_user_id`'s fallback - and that fallback
    was removed on 2026-09-10, so a guest now reads no list at all.

    A status the type already defaults to needs no row at all - an entry with
    no list row reads back as DEFAULT_STATUS.
    """

    def _make(entry, **fields):
        row = models.UserMediaList(
            system_id=uuid.uuid4(),
            user_id=owner_user.id,
            media_id=entry.system_id,
            **fields,
        )
        db_session.add(row)
        db_session.flush()
        return row

    return _make


@pytest.fixture
def sample_anime(db_session, owner_user, sample_franchise):
    """
    A finished anime, watched to the end.

    The status and the episode count moved to user_media_list in step 1, so
    they are written as the acting user's list row rather than as columns.
    `owner_user` and not `acting_user_id(db, None)`: a request through
    owner_client resolves to that account, and a row hung on any other user
    would read back as the type's default.
    """
    a = models.Anime(
        system_id=uuid.uuid4(),
        franchise_id=sample_franchise.system_id,
        anime_name_en="Test Anime",
        airing_type="TV",
        airing_status="Finished Airing",
        ep_total=12,
    )
    db_session.add(a)
    db_session.flush()
    db_session.add(
        models.UserMediaList(
            system_id=uuid.uuid4(),
            user_id=owner_user.id,
            media_id=a.system_id,
            status="Completed",
            ep_fin=12,
        )
    )
    db_session.flush()
    return a


@pytest.fixture
def anime(sample_anime):
    """Alias for sample_anime, matching the character/casting test briefs."""
    return sample_anime


@pytest.fixture
def sample_manga(db_session, sample_franchise):
    """
    A manga, for tests that need a second media type in one query - a profile
    and a community aggregate both span every type at once.

    Deliberately without a user_media_list row: sample_anime hangs one on the
    admin because the entry it describes is "watched to the end", while a test
    that needs a list row here wants to choose whose it is.
    """
    m = models.Manga(
        system_id=uuid.uuid4(),
        franchise_id=sample_franchise.system_id,
        manga_name_en="Test Manga",
    )
    db_session.add(m)
    db_session.flush()
    return m


@pytest.fixture
def manga(manga_entry):
    """Alias for manga_entry, matching the character/casting test briefs."""
    return manga_entry


@pytest.fixture
def person(db_session):
    p = models.Person(system_id=uuid.uuid4(), name_en="Test Person")
    db_session.add(p)
    db_session.flush()
    return p


@pytest.fixture
def character(db_session):
    # photo_file is set to a real value (not None) so any test asserting the
    # casting-router photo fallback actually exercises the fallback branch,
    # rather than trivially matching None on both sides.
    c = models.Character(
        system_id=uuid.uuid4(), name_en="Ichika", photo_file="characters/ichika.jpg"
    )
    db_session.add(c)
    db_session.flush()
    return c


@pytest.fixture
def second_character(db_session):
    c = models.Character(system_id=uuid.uuid4(), name_en="Yuki")
    db_session.add(c)
    db_session.flush()
    return c


@pytest.fixture
def duplicate_character(db_session, anime):
    """A second character row, cast on the same anime, standing in for a
    duplicate the merge endpoint should fold into `character`."""
    c = models.Character(system_id=uuid.uuid4(), name_en="Ichika (dup)")
    db_session.add(c)
    db_session.flush()
    db_session.add(
        models.CharacterCasting(
            character_id=c.system_id,
            media_type="anime",
            entry_id=anime.system_id,
        )
    )
    db_session.commit()
    return c


@pytest.fixture
def character_with_castings(db_session, character, anime):
    db_session.add(
        models.CharacterCasting(
            character_id=character.system_id,
            media_type="anime",
            entry_id=anime.system_id,
        )
    )
    db_session.commit()
    return character


@pytest.fixture
def seiyuu_with_one_casting(db_session, anime, character):
    """
    A Person holding PersonRole(role="seiyuu", scope="anime"), cast as
    `character` on `anime`. A seiyuu's work lives in character_casting, not
    media_credit, so this is the fixture the person-router bug-fix tests need
    - person_with_credits (media_credit-backed) cannot exercise that path.
    """
    person = models.Person(system_id=uuid.uuid4(), name_en="Test Seiyuu")
    db_session.add(person)
    db_session.flush()
    db_session.add(
        models.PersonRole(person_id=person.system_id, role="seiyuu", scope="anime")
    )
    db_session.add(
        models.CharacterCasting(
            character_id=character.system_id,
            media_type="anime",
            entry_id=anime.system_id,
            voices=[
                models.CharacterCastingVoice(
                    media_type="anime",
                    entry_id=anime.system_id,
                    person_id=person.system_id,
                )
            ],
        )
    )
    db_session.commit()
    return person


@pytest.fixture
def manga_entry(db_session, sample_franchise):
    """One committed manga with no credits, for the credit-resolution tests."""
    m = models.Manga(
        system_id=uuid.uuid4(),
        franchise_id=sample_franchise.system_id,
        manga_name_en="Test Manga",
    )
    db_session.add(m)
    db_session.flush()
    return m


@pytest.fixture
def manga_with_credits(db_session, manga_entry):
    """A manga with one author and one illustrator credit."""
    from app.services.domain import credits as credits_service

    credits_service.replace_credits(
        db_session, "manga", manga_entry.system_id, "author", ["諫山創"]
    )
    credits_service.replace_credits(
        db_session, "manga", manga_entry.system_id, "illustrator", ["小山宙哉"]
    )
    db_session.flush()
    return manga_entry


@pytest.fixture
def manga_with_two_authors(db_session, manga_entry):
    """Two author credits at position 0 and 1, to pin the stored order."""
    from app.services.domain import credits as credits_service

    credits_service.replace_credits(
        db_session,
        "manga",
        manga_entry.system_id,
        "author",
        ["First Author", "Second Author"],
    )
    db_session.flush()
    return manga_entry


@pytest.fixture
def three_manga_with_credits(db_session, sample_franchise):
    """Three credited manga, for the N+1 query-count assertion."""
    from app.services.domain import credits as credits_service

    made = []
    for index in range(3):
        m = models.Manga(
            system_id=uuid.uuid4(),
            franchise_id=sample_franchise.system_id,
            manga_name_en=f"Counted Manga {index}",
        )
        db_session.add(m)
        db_session.flush()
        credits_service.replace_credits(
            db_session, "manga", m.system_id, "author", [f"Author {index}"]
        )
        made.append(m)
    db_session.flush()
    return made


@pytest.fixture
def anime_with_studio(db_session, sample_franchise):
    """One anime carrying a studio credit and no person credits."""
    from app.services.domain import credits as credits_service

    a = models.Anime(
        system_id=uuid.uuid4(),
        franchise_id=sample_franchise.system_id,
        anime_name_en="Studio Only",
    )
    db_session.add(a)
    db_session.flush()
    credits_service.replace_credits(
        db_session, "anime", a.system_id, "studio", ["MAPPA"]
    )
    db_session.flush()
    return a


@pytest.fixture
def sample_comic(db_session, sample_franchise, list_row):
    c = models.Comic(
        system_id=uuid.uuid4(),
        franchise_id=sample_franchise.system_id,
        comic_name_en="Test Comic",
        issue_total=6,
    )
    db_session.add(c)
    db_session.flush()
    list_row(c, status="Completed", issue_fin=6)
    return c


# ---------------------------------------------------------------------------
# public_id lookup (tests/api/test_public_id_lookup.py)
# ---------------------------------------------------------------------------

# base route -> (model, one name column to set so the row is identifiable).
# Route prefixes match app/registry.py exactly - "movies" and "tv-shows" are
# plural there, unlike most of the other singular routes.
_MEDIA_MODEL_FOR_BASE = {
    "/api/anime": (models.Anime, "anime_name_en"),
    "/api/anime-movie": (models.AnimeMovies, "anime_movie_name_en"),
    "/api/movies": (models.Movies, "movie_name_en"),
    "/api/tv-shows": (models.TVShows, "tv_name_en"),
    "/api/cartoon": (models.Cartoon, "cartoon_name_en"),
    "/api/manga": (models.Manga, "manga_name_en"),
    "/api/book": (models.Book, "book_name_en"),
    "/api/comic": (models.Comic, "comic_name_en"),
    "/api/game": (models.Game, "game_name_en"),
}


@pytest.fixture
def media_entry_for(db_session, client):
    """media_entry_for(base) creates one entry of the type `base` serves and
    returns its response dict (as the API would render it), so callers get a
    real public_id/system_id pair without duplicating per-type model setup."""

    def _make(base: str) -> dict:
        model, name_field = _MEDIA_MODEL_FOR_BASE[base]
        entry = model(system_id=uuid.uuid4())
        setattr(entry, name_field, "Test Entry")
        db_session.add(entry)
        db_session.flush()
        response = client.get(f"{base}/{entry.system_id}")
        assert response.status_code == 200, response.text
        return response.json()

    return _make


# The non-media detail endpoints, as base path -> (model, name field). Series
# and the order list need an owner, so they are built by hand below
# rather than described here.
_ENTITY_MODEL_FOR_BASE = {
    "/api/collection": (models.Collection, "collection_name_en"),
    "/api/franchise": (models.Franchise, "franchise_name_en"),
    "/api/studio": (models.Studio, "name_en"),
    "/api/publisher": (models.Publisher, "name_en"),
    "/api/person": (models.Person, "name_en"),
    "/api/character": (models.Character, "name_en"),
}

ORDER_LIST_BASE = "/api/order/lists"


@pytest.fixture
def entity_for(db_session, client):
    """entity_for(base) creates one row of the type `base` serves and returns
    its response dict, so callers get a real public_id/system_id pair without
    duplicating per-type model setup. The mirror of media_entry_for for the
    eight hand-written entity routers."""

    def _make(base: str) -> dict:
        if base == "/api/series":
            owner = models.Franchise(
                system_id=uuid.uuid4(),
                franchise_type="Anime",
                franchise_name_en="Ref Owner Franchise",
            )
            db_session.add(owner)
            db_session.flush()
            row = models.Series(
                system_id=uuid.uuid4(),
                franchise_id=owner.system_id,
                series_name_en="Ref Series",
            )
        elif base == ORDER_LIST_BASE:
            owner = models.Franchise(
                system_id=uuid.uuid4(),
                franchise_type="Anime",
                franchise_name_en="Ref Owner Franchise",
            )
            db_session.add(owner)
            db_session.flush()
            # ck_order_list_single_owner wants exactly one owner set.
            row = models.OrderList(
                system_id=uuid.uuid4(),
                list_name="Ref List",
                franchise_id=owner.system_id,
            )
        else:
            model, name_field = _ENTITY_MODEL_FOR_BASE[base]
            row = model(system_id=uuid.uuid4())
            setattr(row, name_field, "Ref Entity")
            if model is models.Franchise:
                row.franchise_type = "Anime"

        db_session.add(row)
        db_session.flush()
        response = client.get(f"{base}/{row.system_id}")
        assert response.status_code == 200, response.text
        return response.json()

    return _make


@pytest.fixture
def labelled_hidden_anime(db_session, sample_franchise):
    """An anime carrying a content label the default guest role cannot see -
    the public_id-lookup analogue of test_visibility.hidden_anime."""
    label = ensure_label(db_session, "nsfw")
    entry = models.Anime(
        system_id=uuid.uuid4(),
        franchise_id=sample_franchise.system_id,
        anime_name_en="Zvornik Hidden Public Id Sentinel",
        airing_type="TV",
    )
    db_session.add(entry)
    db_session.flush()
    db_session.add(
        models.MediaContentLabel(
            system_id=uuid.uuid4(),
            media_id=entry.system_id,
            label_id=label.system_id,
        )
    )
    db_session.flush()
    return {"public_id": entry.public_id, "system_id": str(entry.system_id)}


@pytest.fixture
def features_follow_personal_notes(monkeypatch):
    """Every feature for a signed-in viewer holding self.personal_notes.

    The real gate (app/services/rbac/features.py) grants a feature only to a
    `user` or `super` account whose switch is on, and make_viewer's accounts
    are on bespoke roles. Tests about what a granted value DOES - marks, the
    music statuses, the review queue - pin this rule instead, so a refusal in
    them is the behaviour under test and not the switch; the gate itself is
    tested in test_account_features.py.
    """
    from app.services.rbac import features
    from app.services.rbac.permissions import PERM_SELF_PERSONAL_NOTES

    def has_feature(db, viewer, name):
        if name not in features.FEATURE_NAMES:
            raise ValueError(f"Unknown feature {name!r}")
        return viewer.user_id is not None and viewer.has(PERM_SELF_PERSONAL_NOTES)

    monkeypatch.setattr(features, "has_feature", has_feature)


# ---------------------------------------------------------------------------
# Cover files - under tmp_path, never the developer's real static/covers
# ---------------------------------------------------------------------------

COVER_PIXEL = b"\xff\xd8\xff\xe0 not really a jpeg, but bytes on disk"


@pytest.fixture
def cover_on_disk(tmp_path, monkeypatch):
    """Write a cover file for one owner, where the cover route will look for it.

    The cover root is moved under tmp_path, for the route and for
    image_manager alike, so no test writes into the real static/covers and two
    runs can never see each other's files. Returns the gated URL.
    """
    root = tmp_path / "static" / "covers"
    monkeypatch.setattr("app.routers.covers.COVER_DIR", str(root))
    monkeypatch.setattr(image_manager, "COVER_DIR", str(root))

    def _write(owner_type, system_id):
        key = image_manager.cover_key(owner_type, str(system_id))
        path = root.joinpath(*key.split("/"))
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(COVER_PIXEL)
        return f"/api/covers/{key}"

    return _write
