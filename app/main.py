"""
main.py
The core orchestration file for the CG1618 Database & Tracker.
Handles app initialization, modular router registration, static file serving,
and database seeding using modern FastAPI lifespan events.
"""

import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app import database, logging_config, models
from app.config import settings
from app.database import engine
from app.request_context import RequestIdMiddleware
from app.routers import (
    access_modes,
    account,
    aliases,
    anime,
    anime_movie,
    announcements,
    auth,
    book,
    cartoon,
    casting,
    character,
    character_identity,
    collection,
    comic,
    completeness,
    constants,
    content_labels,
    covers,
    credits,
    dashboard,
    data_control,
    form_defaults,
    franchise,
    fx_rates,
    game,
    game_choice,
    game_note_section,
    h_comic,
    h_game,
    health,
    hentai,
    images,
    manga,
    me_copies,
    me_favorites,
    me_highlights,
    me_list,
    me_ratings,
    media_relation,
    meme,
    movie,
    needs_work,
    note,
    note_section_marks,
    options,
    order,
    person,
    person_work_images,
    plan_next,
    publisher,
    quote,
    random_picker_defaults,
    requests,
    resources,
    roles,
    search,
    seasonal,
    series,
    statistics,
    studio,
    system,
    tv_show,
    users,
)
from app.schema_guard import ensure_schema
from app.services.domain.credits import AmbiguousNameError
from app.services.domain.gated_labels import ensure_labels
from app.services.integrations.image_manager import (
    COVER_DIR,
    COVER_OWNERS,
    copy_legacy_cover_folders,
)
from app.services.rbac.seed import (
    ADMIN_ROLE,
    ensure_admin_accounts_modeless,
    ensure_no_admin_installation_owner,
    ensure_rbac_seed,
    ensure_shared_accounts,
)
from app.services.rbac.seed_modes import ensure_access_mode_seed
from app.services.security import get_password_hash

# Before anything in this module can log. `ensure_schema` below, and every
# import that has already run, would otherwise emit through whatever handler
# happened to exist - which is the failure this replaced.
logging_config.configure()

logger = logging.getLogger(__name__)

# ==========================================
# SYSTEM INITIALIZATION
# ==========================================

# One folder per owner table: a downloaded cover is stored at
# static/covers/<owner_type>/<system_id>.jpg, since a system_id alone is
# ambiguous across tables. Uploaded images are content-addressed instead,
# under static/library/ (see below).
for _owner in COVER_OWNERS:
    os.makedirs(os.path.join(COVER_DIR, _owner), exist_ok=True)
# static/quotes/ holds the pre-existing quote images, referenced by bare
# filename. Newly uploaded quote images go to the library instead.
os.makedirs("static/quotes", exist_ok=True)

# Uploaded library images and their thumbnails, content-addressed by
# checksum - see app/services/integrations/image_library.py.
os.makedirs("static/library/thumbs", exist_ok=True)

ensure_schema(engine)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Application lifecycle manager.
    Executes startup logic (e.g., seeding the admin user) before receiving requests,
    and handles safe shutdown logic upon termination.
    """
    # First, and outside the try below: that block swallows every exception
    # into a printed message, which is right for a seeding hiccup and wrong
    # for this. A refusal to start has to actually stop the start. It also
    # runs before the admin account is seeded from settings.admin_password,
    # which would otherwise bake the example password into the database.
    settings.validate_secrets()

    # A renamed owner type's cover folder is copied to its new name; the
    # stored keys were rewritten by the rename's migration. The old folder
    # stays whole so a rolled-back release still finds its covers. A failure
    # is logged and does not stop the start: the covers it did not copy are
    # missing images, not a reason to serve nothing.
    try:
        copy_legacy_cover_folders(COVER_DIR)
    except OSError as e:
        logger.error("[System] Could not copy the renamed cover folders: %s", e)

    db = database.SessionLocal()
    try:
        # Roles first: the admin user below is created holding one, and every
        # request resolves against them. Idempotent, so this is safe on every
        # boot against an already-seeded database.
        ensure_rbac_seed(db)
        # Access modes next, and beside the roles rather than elsewhere: the
        # two axes are resolved together on every request, so the next reader
        # should find both seeds in one place. Idempotent for the same reason
        # ensure_rbac_seed is.
        ensure_access_mode_seed(db)
        # The content labels, one row per label in app/services/rbac/labels.py:
        # a missing one created. A row holds only its id and key, and which
        # modes show each is derived, so nothing is granted.
        ensure_labels(db)
        # The two shared accounts, after the roles and the modes they name.
        # Re-asserts each one's role on every boot, and a mode if it has none.
        ensure_shared_accounts(db)
        db.commit()
        admin_role = (
            db.query(models.Role).filter(models.Role.name == ADMIN_ROLE).first()
        )

        admin_user = (
            db.query(models.User).filter(models.User.username == "admin").first()
        )

        if admin_user and admin_user.role_id is None and admin_role:
            # A row that predates migration A, or one restored from a backup.
            admin_user.role_id = admin_role.system_id
            db.commit()

        if not admin_user:
            admin_pass = settings.admin_password
            logger.info("[System] No admin detected. Seeding master account...")

            hashed_pwd = get_password_hash(admin_pass)
            # The admin has no mode, but it cannot be created without one:
            # the INSERT takes the columns' `normal` default even when None is
            # passed, because a Python-side default fires on None.
            # ensure_admin_accounts_modeless below parks it - an UPDATE, which
            # fires no default.
            new_admin = models.User(
                username="admin",
                hashed_password=hashed_pwd,
                role_id=admin_role.system_id,
            )
            db.add(new_admin)
            db.commit()
            logger.info("[System] Admin user 'admin' created successfully.")
        else:
            logger.info("[System] Admin account verified.")
        # Whatever a Pull or a hand edit left, an admin-role account has no
        # mode - the way ensure_shared_accounts re-asserts the shared modes.
        ensure_admin_accounts_modeless(db)
        # Nor is it ever the installation owner.
        ensure_no_admin_installation_owner(db)
        db.commit()

    except Exception as e:
        # `logging` never lets an emit failure propagate (it routes through
        # Handler.handleError, which swallows it), so this is safe even on a
        # non-UTF-8 stream where a bare print() of a unicode message would
        # raise here and mask the real exception behind a UnicodeEncodeError.
        # `%s` formatting (not an f-string) keeps that safety: the message is
        # only rendered once inside the logging machinery's own guarded path.
        logger.error("[System] Critical Error during seeding: %s", e, exc_info=True)
    finally:
        db.close()

    yield

    print("🛑 [System] Server shutting down safely.")


# ==========================================
# APPLICATION SETUP
# ==========================================

app = FastAPI(
    title="CG1618 Database & Tracker",
    description="A professional-grade backend for tracking franchises, series, and entries with RBAC.",
    version="1.0.0",
    lifespan=lifespan,
)

# Outermost, so a request has an id before anything else can log about it -
# including the exception handler below.
app.add_middleware(RequestIdMiddleware)

# NOT a single mount of `static/`. Covers are keyed on the entry id, so their
# URLs are constructible by anyone who learns one, and a cover is exactly what
# a content label hides - they are served by routers/covers.py, behind the same
# gates the API uses. The other two subtrees keep the plain mount: their names
# are content hashes or legacy filenames that cannot be derived from an entry.
app.mount(
    "/static/library", StaticFiles(directory="static/library"), name="static-library"
)
app.mount(
    "/static/quotes", StaticFiles(directory="static/quotes"), name="static-quotes"
)


@app.exception_handler(AmbiguousNameError)
async def ambiguous_name_handler(request: Request, exc: AmbiguousNameError):
    """
    A typed person, studio or publisher name that matches several records -
    on any route that resolves one (POST /api/person, /api/studio,
    /api/publisher, PUT /api/credits) - is the editor's to fix, not a server
    fault: a 422 naming the clash. Nothing is committed; the request's
    session closes unflushed work away.
    """
    return JSONResponse(status_code=422, content={"detail": exc.detail})


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error(
        "Unhandled exception on %s %s: %s",
        request.method,
        request.url,
        exc,
        exc_info=True,
    )
    return JSONResponse(
        status_code=500,
        content={"detail": "An unexpected server error occurred."},
    )

# Serve Vite build output (production only — frontend_dist/ is created by docker build)
FRONTEND_DIST = Path("frontend_dist")

# Vite names every file under /assets/ after its content hash, so a name never
# changes meaning and can be cached for good - while a deploy deletes the names
# an older index.html points at. index.html is therefore revalidated on every
# load (INDEX_CACHE_CONTROL, in serve_spa): a browser reusing a stale copy asks
# for assets that no longer exist and draws a blank page.
HASHED_ASSET_CACHE_CONTROL = "public, max-age=31536000, immutable"
INDEX_CACHE_CONTROL = "no-cache"


class HashedAssets(StaticFiles):
    """StaticFiles for content-hashed names: a hit is cached for a year, a miss
    is not, since the next deploy may bring that file."""

    async def get_response(self, path, scope):
        response = await super().get_response(path, scope)
        if response.status_code == 200:
            response.headers["Cache-Control"] = HASHED_ASSET_CACHE_CONTROL
        return response


if FRONTEND_DIST.exists():
    app.mount(
        "/assets", HashedAssets(directory=FRONTEND_DIST / "assets"), name="vite-assets"
    )


# ==========================================
# ROUTER REGISTRATION
# ==========================================

app.include_router(auth.router)

# Before the catch-all SPA route below, like every router here. A router
# registered after it would be shadowed and return the SPA with a 200 - which is
# precisely the lying healthcheck this endpoint exists to replace.
app.include_router(health.router)

app.include_router(options.router)
app.include_router(aliases.router)
app.include_router(constants.router)
app.include_router(fx_rates.router)
app.include_router(collection.router)
app.include_router(franchise.router)
app.include_router(series.router)
app.include_router(anime.router)
app.include_router(anime_movie.router)
app.include_router(cartoon.router)
app.include_router(movie.router)
app.include_router(tv_show.router)
app.include_router(manga.router)
app.include_router(note.router)
app.include_router(book.router)
app.include_router(comic.router)
app.include_router(game.router)
app.include_router(h_comic.router)
app.include_router(hentai.router)
app.include_router(h_game.router)
app.include_router(order.router)
app.include_router(media_relation.router)
app.include_router(game_choice.router)
app.include_router(game_note_section.router)
app.include_router(plan_next.router)
app.include_router(quote.router)
app.include_router(meme.router)
app.include_router(resources.router)
# catalogue_router first: its /catalogue must not fall to router's
# /{seasonal_id}, which is behind self.list.
app.include_router(seasonal.catalogue_router)
app.include_router(seasonal.router)
app.include_router(statistics.router)
app.include_router(dashboard.router)
app.include_router(search.router)

app.include_router(announcements.router)
app.include_router(images.router)
app.include_router(covers.router)
app.include_router(form_defaults.router)
app.include_router(random_picker_defaults.router)

app.include_router(data_control.router)
app.include_router(system.router)
app.include_router(person.router)
app.include_router(person_work_images.router)
app.include_router(character.router)
app.include_router(character_identity.router)
app.include_router(publisher.router)
app.include_router(studio.router)
app.include_router(credits.router)
app.include_router(completeness.router)
app.include_router(note_section_marks.router)
app.include_router(casting.router)
app.include_router(roles.router)
app.include_router(access_modes.router)
app.include_router(users.router)
app.include_router(account.router)
app.include_router(me_list.router)
app.include_router(me_ratings.router)
app.include_router(me_favorites.router)
app.include_router(me_highlights.router)
app.include_router(me_copies.router)
app.include_router(content_labels.router)
app.include_router(requests.router)
app.include_router(needs_work.router)


# ==========================================
# SPA CATCH-ALL (must be last)
# ==========================================


# Prefixes the SPA must never answer for. Everything under them is served by a
# router or a mount, so a path that reaches the catch-all is a miss and has to
# say so: index.html at 200 in reply to a request for an image or an endpoint
# is an honest-looking answer to a question nobody asked. It also matters for
# `/static/covers/`, which is deliberately NOT mounted - a 200 there would read
# like the old ungated path still working.
NON_SPA_PREFIXES = ("api/", "static/")


@app.get("/{full_path:path}", include_in_schema=False)
async def serve_spa(full_path: str):
    """Serves the React SPA for all non-API routes."""
    if full_path.startswith(NON_SPA_PREFIXES):
        raise HTTPException(status_code=404, detail="Not Found")
    index = FRONTEND_DIST / "index.html"
    if not index.exists():
        return {"detail": "Frontend not built. Run: cd frontend && npm run build"}
    # Resolve and confine to the dist directory: ``full_path`` is
    # user-controlled and ``..%2F`` segments would otherwise read any file
    # on the server (e.g. /..%2F.env).
    dist_root = FRONTEND_DIST.resolve()
    candidate = (dist_root / full_path).resolve()
    if (
        candidate != dist_root
        and candidate.is_relative_to(dist_root)
        and candidate.is_file()
    ):
        return FileResponse(candidate)
    return FileResponse(index, headers={"Cache-Control": INDEX_CACHE_CONTROL})
