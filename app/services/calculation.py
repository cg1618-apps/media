"""
calculation.py
On-demand bulk calculate and fix operations.
Wraps single-entry logic from services.domain for bulk application across the DB.
"""

import json
import logging
from typing import Optional

from sqlalchemy import or_
from sqlalchemy.orm import Session, selectinload

from app import models
from app.database import get_taipei_now
from app.models import (
    Anime,
    AnimeMovies,
    Book,
    Cartoon,
    Character,
    CharacterIdentity,
    Comic,
    Game,
    HComic,
    Hentai,
    HGame,
    ImageAttachment,
    Manga,
    Media,
    Movies,
    Person,
    Publisher,
    Studio,
    TVShows,
)
from app.services.domain import (
    create_missing_seasonal,
    derive_book_catalog,
    derive_book_list,
    derive_ep_previous_all_anime,
    extract_system_options,
    sync_seasonal_counts,
)
from app.services.domain.built_in_orders import sync_built_in_orders_for_type
from app.services.domain.casting_sync import fill_cast_and_characters
from app.services.domain.character_display_names import prefer_cn_display_names
from app.services.domain.completion_agreement import catalogue_editor_ids
from app.services.domain.covers import has_cover_source
from app.services.domain.gated_labels import enforce_gated_label_invariants
from app.services.domain.h_comic import enforce_h_comic_invariants
from app.services.domain.link_ids import read_all_ids_from_links
from app.services.domain.media_relation import seed_sequel_relations
from app.services.domain.options_extraction import (
    deferring_tag_scopes,
    sync_tag_scopes,
)
from app.services.domain.person_roles import grant_credited_roles
from app.services.domain.plan_next import derive_size_groups
from app.services.domain.post_processing import post_process_entry
from app.services.domain.save_derivations import SIZE_GROUP_TYPES
from app.services.domain.user_list import (
    installation_owner_id,
    list_row,
    no_owner_message,
)
from app.services.integrations import image_usage
from app.services.integrations.image_library import uploaded_image_ids
from app.services.integrations.image_manager import (
    cover_image_exists,
    cover_key,
    list_all_cover_images,
)
from app.utils.data_control_utils import log_data_control, log_run
from app.utils.media_resolver import MEDIA_TABLES

logger = logging.getLogger(__name__)

# Every table that owns a stored image, as (owner_type, model, column). The
# owner_type is the folder its images live in - see image_manager.cover_key.
# The four entity tables belong here as much as the media ones: their portraits
# and logos share the same storage, and leaving them out of the orphan scan
# reported every one of them as unreferenced.
# The twelve media types collapse into one row: their covers live on `media`,
# and `media.media_type` IS the folder name, so one query answers for all
# twelve where there used to be one per type. owner_type None means "read it from the row".
COVER_OWNER_TABLES: tuple[tuple[str | None, type, str], ...] = (
    (None, Media, "cover_image_file"),
    ("staff", Person, "photo_file"),
    ("character", Character, "photo_file"),
    ("character-identity", CharacterIdentity, "photo_file"),
    ("publisher", Publisher, "logo_file"),
    ("studio", Studio, "logo_file"),
)


# ==========================================
# BULK ACTIONS
# ==========================================


def bulk_check_unused_cover_images(db: Session) -> dict:
    """
    Compare what is in storage against what the database references.

    A file is `should_use` when a row with that id exists but has not recorded
    the image, and `orphaned` only when no row owns it and nothing names it -
    orphaned files are what the delete action removes, so every place that
    names an image (image_usage.FILE_COLUMNS, and the attached `image` rows)
    is read here, in either spelling of the key, or its images are deleted as
    strays.
    """
    all_files = set(list_all_cover_images())

    referenced: set[str] = set()
    for _owner, model, column in image_usage.FILE_COLUMNS:
        col = getattr(model, column)
        referenced |= {
            row[0].removeprefix(image_usage.COVERS_PREFIX)
            for row in db.query(col).filter(col.isnot(None)).all()
        }
    referenced |= {
        row[0].removeprefix(image_usage.COVERS_PREFIX)
        for row in db.query(models.Image.storage_key)
        .join(
            models.ImageAttachment,
            models.ImageAttachment.image_id == models.Image.system_id,
        )
        .all()
    }

    owned: dict[str, object] = {}
    for owner_type, model, _column in COVER_OWNER_TABLES:
        for row in db.query(model).all():
            folder = owner_type if owner_type is not None else row.media_type
            owned[cover_key(folder, str(row.system_id))] = row

    should_use = []
    orphaned = []
    for key in sorted(all_files - referenced):
        row = owned.get(key)
        if row is not None:
            system_id = str(row.system_id)
            should_use.append(
                {"system_id": system_id, "name": row.display_name or system_id}
            )
        else:
            orphaned.append(key)

    return {
        "status": "success",
        "total_in_storage": len(all_files),
        "should_use": should_use,
        "should_use_count": len(should_use),
        "orphaned": orphaned,
        "orphaned_count": len(orphaned),
    }


def bulk_check_cover_image(db: Session, entry_type: Optional[str] = None) -> dict:
    unused_result = bulk_check_unused_cover_images(db)

    missing = []

    query = db.query(Anime).join(Anime.media_row).filter(Media.cover_image_file.isnot(None))
    if entry_type:
        query = query.filter(Anime.airing_type == entry_type)
    animes = query.all()
    for anime in animes:
        if not cover_image_exists("anime", str(anime.system_id)):
            missing.append(
                {
                    "system_id": str(anime.system_id),
                    "name": anime.display_name or str(anime.system_id),
                    "entry_type": anime.airing_type,
                }
            )

    if not entry_type:
        anime_movies = (
            db.query(AnimeMovies).join(AnimeMovies.media_row).filter(Media.cover_image_file.isnot(None)).all()
        )
        for am in anime_movies:
            if not cover_image_exists("anime-movie", str(am.system_id)):
                missing.append(
                    {
                        "system_id": str(am.system_id),
                        "name": am.display_name or str(am.system_id),
                        "entry_type": "anime_movie",
                    }
                )

        cartoons = db.query(Cartoon).join(Cartoon.media_row).filter(Media.cover_image_file.isnot(None)).all()
        for c in cartoons:
            if not cover_image_exists("cartoon", str(c.system_id)):
                missing.append(
                    {
                        "system_id": str(c.system_id),
                        "name": c.display_name or str(c.system_id),
                        "entry_type": "cartoon",
                    }
                )

        movies = db.query(Movies).join(Movies.media_row).filter(Media.cover_image_file.isnot(None)).all()
        for m in movies:
            if not cover_image_exists("movie", str(m.system_id)):
                missing.append(
                    {
                        "system_id": str(m.system_id),
                        "name": m.display_name or str(m.system_id),
                        "entry_type": "movie",
                    }
                )

        tv_shows = db.query(TVShows).join(TVShows.media_row).filter(Media.cover_image_file.isnot(None)).all()
        for t in tv_shows:
            if not cover_image_exists("tv-show", str(t.system_id)):
                missing.append(
                    {
                        "system_id": str(t.system_id),
                        "name": t.display_name or str(t.system_id),
                        "entry_type": "tv_show",
                    }
                )

        mangas = db.query(Manga).join(Manga.media_row).filter(Media.cover_image_file.isnot(None)).all()
        for mg in mangas:
            if not cover_image_exists("manga", str(mg.system_id)):
                missing.append(
                    {
                        "system_id": str(mg.system_id),
                        "name": mg.display_name or str(mg.system_id),
                        "entry_type": "manga",
                    }
                )

        books = db.query(Book).join(Book.media_row).filter(Media.cover_image_file.isnot(None)).all()
        for nv in books:
            if not cover_image_exists("book", str(nv.system_id)):
                missing.append(
                    {
                        "system_id": str(nv.system_id),
                        "name": nv.display_name or str(nv.system_id),
                        "entry_type": "book",
                    }
                )

        games = db.query(Game).join(Game.media_row).filter(Media.cover_image_file.isnot(None)).all()
        for gm in games:
            if not cover_image_exists("game", str(gm.system_id)):
                missing.append(
                    {
                        "system_id": str(gm.system_id),
                        "name": gm.display_name or str(gm.system_id),
                        "entry_type": "game",
                    }
                )

        comics = db.query(Comic).join(Comic.media_row).filter(Media.cover_image_file.isnot(None)).all()
        for cm in comics:
            if not cover_image_exists("comic", str(cm.system_id)):
                missing.append(
                    {
                        "system_id": str(cm.system_id),
                        "name": cm.display_name or str(cm.system_id),
                        "entry_type": "comic",
                    }
                )

        h_comics = db.query(HComic).join(HComic.media_row).filter(Media.cover_image_file.isnot(None)).all()
        for hc in h_comics:
            if not cover_image_exists("h-comic", str(hc.system_id)):
                missing.append(
                    {
                        "system_id": str(hc.system_id),
                        "name": hc.display_name or str(hc.system_id),
                        "entry_type": "h-comic",
                    }
                )

        hentais = db.query(Hentai).join(Hentai.media_row).filter(Media.cover_image_file.isnot(None)).all()
        for he in hentais:
            if not cover_image_exists("hentai", str(he.system_id)):
                missing.append(
                    {
                        "system_id": str(he.system_id),
                        "name": he.display_name or str(he.system_id),
                        "entry_type": "hentai",
                    }
                )
        h_games = db.query(HGame).join(HGame.media_row).filter(Media.cover_image_file.isnot(None)).all()
        for hg in h_games:
            if not cover_image_exists("h-game", str(hg.system_id)):
                missing.append(
                    {
                        "system_id": str(hg.system_id),
                        "name": hg.display_name or str(hg.system_id),
                        "entry_type": "h-game",
                    }
                )

    total_checked = len(animes) + (
        0
        if entry_type
        else len(anime_movies)
        + len(cartoons)
        + len(movies)
        + len(tv_shows)
        + len(mangas)
        + len(books)
        + len(comics)
        + len(games)
        + len(h_comics)
        + len(hentais)
        + len(h_games)
    )
    return {
        "status": "success",
        "total_checked": total_checked,
        "missing_count": len(missing),
        "missing": missing,
        "entry_type": entry_type,
        "should_use": unused_result["should_use"],
        "should_use_count": unused_result["should_use_count"],
        "orphaned": unused_result["orphaned"],
        "orphaned_count": unused_result["orphaned_count"],
    }


def bulk_set_cover_image_fields(db: Session) -> dict:
    """
    Record the stored image on every row whose image column is empty but whose
    file exists: media entry covers, and the photos and logos of people,
    characters, identities, publishers and studios (COVER_OWNER_TABLES).
    """
    updated = 0
    for owner_type, model, column in COVER_OWNER_TABLES:
        col = getattr(model, column)
        for row in db.query(model).filter(or_(col.is_(None), col == "")).all():
            sid = str(row.system_id)
            folder = owner_type if owner_type is not None else row.media_type
            if cover_image_exists(folder, sid):
                setattr(row, column, cover_key(folder, sid))
                updated += 1
    if updated:
        db.commit()
    return {"status": "success", "updated_count": updated}


def bulk_delete_orphaned_cover_images(db: Session) -> dict:
    """
    Delete every orphaned file the check reports, each asked once more
    whether anything uses it (image_usage.file_in_use) before it goes.
    """
    from app.services.integrations.image_manager import delete_cover_file

    unused_result = bulk_check_unused_cover_images(db)
    orphaned = [
        key
        for key in unused_result["orphaned"]
        if not image_usage.file_in_use(db, key)
    ]
    for key in orphaned:
        delete_cover_file(key)
    return {"status": "success", "deleted_count": len(orphaned)}


# Every media table with a downloadable cover, and its owner type.
_COVER_MODELS = (
    (Anime, "anime"),
    (AnimeMovies, "anime-movie"),
    (Movies, "movie"),
    (TVShows, "tv-show"),
    (Cartoon, "cartoon"),
    (Manga, "manga"),
    (Book, "book"),
    (Comic, "comic"),
    (Game, "game"),
    (HComic, "h-comic"),
    (Hentai, "hentai"),
    (HGame, "h-game"),
)


def bulk_download_missing_covers(
    db: Session, system_ids: Optional[list[str]] = None
) -> dict:
    # Rows whose cover is an UPLOAD are skipped: re-fetching from a source would
    # null a reference to a file no external API can supply. Uploaded images
    # deliberately do not travel through Backup or Pull, so a missing file is
    # the normal state on the other machine, not a repairable one.
    uploaded = uploaded_image_ids(db)
    uploaded_owners = (
        {
            (row.owner_type, row.owner_id)
            for row in db.query(ImageAttachment)
            .filter(ImageAttachment.image_id.in_(uploaded))
            .all()
        }
        if uploaded
        else set()
    )
    skipped_uploads = 0

    downloaded = 0
    skipped = 0
    total = 0
    failed: list[dict] = []

    def _collect(query, model, owner_type):
        if system_ids is not None:
            query = query.filter(model.system_id.in_(system_ids))
        nonlocal skipped_uploads
        result = []
        for e in query.all():
            if cover_image_exists(owner_type, str(e.system_id)):
                continue
            if (owner_type, e.system_id) in uploaded_owners:
                # This row IS missing its cover and WOULD have been
                # re-fetched - it is skipped specifically to protect it.
                skipped_uploads += 1
                continue
            result.append(e)
        return result

    # Each media entry is re-filled (D2): its cover field cleared and its
    # type's Fill run for it alone (runner.fill_one), so the fetch also fills
    # any other blank field, never writes a Does not exist field, and a
    # used-up rate limit stops the run - the rest named as skipped - rather
    # than waiting. A media entry with no id its Fill reads (covers.py) is
    # counted and skipped. Each one is committed as it is done, so one that
    # fails is rolled back on its own - reported by name - and the run goes
    # on with the rest already saved.
    from app.services.pipelines.runner import fill_one
    from app.services.pipelines.specs import PIPELINES

    skipped_rate_limit: list[str] = []
    stopped: set[str] = set()
    for model, owner_type in _COVER_MODELS:
        spec = PIPELINES[owner_type]
        query = db.query(model).join(model.media_row).filter(Media.cover_image_file.isnot(None))
        for entry in _collect(query, model, owner_type):
            total += 1
            system_id = str(entry.system_id)
            name = entry.display_name or system_id
            if not has_cover_source(owner_type, entry):
                skipped += 1
                continue
            # A used-up limit stops this type, as it stops Fill; the other
            # types read other sources and go on.
            if owner_type in stopped or (spec.budget and not spec.budget()):
                stopped.add(owner_type)
                skipped_rate_limit.append(name)
                continue
            try:
                entry.cover_image_file = None
                report = fill_one(spec, db, entry)
                landed = bool(entry.cover_image_file)
                db.commit()
            except Exception as exc:
                db.rollback()
                logger.error(
                    "Cover download failed for %s %s: %s", owner_type, system_id, exc
                )
                failed.append(
                    {"system_id": system_id, "name": name, "entry_type": owner_type}
                )
                continue
            if report.failures and not landed:
                failed.append(
                    {"system_id": system_id, "name": name, "entry_type": owner_type}
                )
            elif landed:
                downloaded += 1

    parts = [f"Downloaded {downloaded} of {total} missing cover images."]
    if skipped_uploads:
        parts.append(f"{skipped_uploads} skipped (uploaded image, not re-fetchable).")
    if skipped:
        parts.append(f"{skipped} skipped (no source).")
    if skipped_rate_limit:
        parts.append(
            f"{len(skipped_rate_limit)} skipped - the source's rate limit is used up "
            f"({', '.join(skipped_rate_limit)}). Run again later to finish."
        )
    if failed:
        parts.append(f"Failed: {', '.join(f['name'] for f in failed)}.")
    return {
        "status": "success",
        "message": " ".join(parts),
        "downloaded": downloaded,
        "total": total,
        "skipped_uploads": skipped_uploads,
        "skipped_no_source": skipped,
        "skipped_rate_limit": skipped_rate_limit,
        "failed": failed,
    }


# ==========================================
# COMPOSITE LOGICS
# ==========================================
#
# Nothing below commits but run_sync_cast and
# run_sync_character_display_names, Sync Cast and Sync Display Names run on
# their own (no route calls them; Calculate All runs both inside its Sync
# step). Calculate All commits each of its steps whole, a Fill or a
# Replace each after-step, and Autofill its Sync - so a step that fails
# keeps none of its changes.


def run_read_ids_from_links(db: Session) -> dict:
    """Calculate All's first step: every media entry's, person's, studio's,
    publisher's and character's ids, from their links."""
    counts = read_all_ids_from_links(db)
    return {"status": "success", "counts": counts}


def run_post_processing(db: Session) -> dict:
    """Every media type's post-processing over every media entry of the
    type (post_processing.POST_PROCESSORS), in one transaction."""
    editors = catalogue_editor_ids(db)
    counts: dict[str, int] = {}
    for media_type, ref in MEDIA_TABLES.items():
        entries = db.query(ref.model).all()
        for entry in entries:
            post_process_entry(db, media_type, entry, editors)
        counts[media_type] = len(entries)
    db.flush()
    return {
        "status": "success",
        "message": f"Post-processed {sum(counts.values())} media entries.",
        "counts": counts,
    }


def run_derive_ep_previous(db: Session) -> dict:
    """Empty previous-episode counts filled for every anime franchise."""
    derive_ep_previous_all_anime(db)
    return {
        "status": "success",
        "message": "Derived ep_previous for all anime franchises.",
    }


# ------------------------------------------------------------------
# Sync, per type. Every type has its own; the parts each runs, in order:
#
#   Anime                              seasonal rows; tag scopes; size
#                                      groups; built-in orders; labels
#   Movie, TV Show, Cartoon, Comic     tag scopes; size groups; built-in
#                                      orders; labels
#   Anime Movie, Manga, Game, Hentai,  tag scopes; built-in orders; labels
#   H-Game
#   Book                               tag scopes; book totals and reader's
#                                      position; built-in orders; labels
#   H-Comic                            tag scopes; H-Comic region columns;
#                                      built-in orders; labels
#
# Tag scopes reach every type's tags, and a run of several types' Syncs
# (Calculate, Fill All, Replace All) adds them once, after the last
# (options_extraction.deferring_tag_scopes).
# ------------------------------------------------------------------


def _sync_size_groups(db: Session, media_type: str) -> int:
    """The franchises and series holding the type's media entries."""
    rows = (
        db.query(Media.franchise_id, Media.series_id)
        .filter(Media.media_type == media_type)
        .distinct()
        .all()
    )
    return derive_size_groups(
        db,
        franchise_ids=[f for f, _ in rows],
        series_ids=[s for _, s in rows],
    )


def _sync_book_totals(db: Session) -> int:
    """
    The book rules a save runs, over every book: a volume-only type's
    chapter and arc totals cleared, and the reader's position folded through
    the arc rows. The totals themselves are never derived from the rows.

    The reader's half only exists if they have a list row; nothing here
    mints one. Whose row: the installation's owner, because a Sync is a
    pipeline with no viewer. With no owner, no reader's half is derived, and
    the count of books left so is returned, to be reported by name.
    """
    owner = installation_owner_id(db)
    owner_missing = 0
    for entry in db.query(Book).options(selectinload(Book.units)).all():
        derive_book_catalog(entry)
        if owner is None:
            owner_missing += 1
            continue
        row = list_row(db, owner, entry.system_id)
        if row is not None:
            derive_book_list(row, entry)
    return owner_missing


def sync_type(db: Session, media_type: str) -> dict:
    """One type's Sync, its parts in order (table above). Returns
    {"owner_missing": n}: Book's books whose reader's half had no owner."""
    owner_missing = 0
    if media_type == "anime":
        create_missing_seasonal(db)
        sync_seasonal_counts(db)
    sync_tag_scopes(db)
    if media_type == "book":
        owner_missing = _sync_book_totals(db)
    if media_type == "h-comic":
        enforce_h_comic_invariants(db)
    if media_type in SIZE_GROUP_TYPES:
        _sync_size_groups(db, media_type)
    sync_built_in_orders_for_type(db, media_type)
    enforce_gated_label_invariants(db, [media_type])
    db.flush()
    return {"owner_missing": owner_missing}


def _type_sync(media_type: str):
    """The callable a pipeline spec names as a type's Sync."""
    label = MEDIA_TABLES[media_type].label

    def run(db: Session) -> dict:
        result = sync_type(db, media_type)
        message = f"{label} sync completed."
        if result["owner_missing"]:
            message += f" {no_owner_message(result['owner_missing'])}."
        return {"status": "success", "message": message, **result}

    run.__name__ = f"run_sync_{media_type.replace('-', '_')}"
    run.sync_label = f"Sync: {label}"
    return run


run_sync_anime = _type_sync("anime")
run_sync_anime_movie = _type_sync("anime-movie")
run_sync_movie = _type_sync("movie")
run_sync_tv_show = _type_sync("tv-show")
run_sync_cartoon = _type_sync("cartoon")
run_sync_manga = _type_sync("manga")
run_sync_book = _type_sync("book")
run_sync_comic = _type_sync("comic")
run_sync_game = _type_sync("game")
run_sync_h_comic = _type_sync("h-comic")
run_sync_hentai = _type_sync("hentai")
run_sync_h_game = _type_sync("h-game")


def run_sync_types(db: Session) -> dict:
    """Every type's Sync, in the D3 order, then the Tag scopes once."""
    owner_missing = 0
    with deferring_tag_scopes():
        for media_type in MEDIA_TABLES:
            owner_missing += sync_type(db, media_type)["owner_missing"]
    extract_system_options(db)
    message = "All synchronization tasks completed."
    if owner_missing:
        message += f" {no_owner_message(owner_missing)} (book list rows)."
    return {
        "status": "success",
        "message": message,
        "owner_missing": owner_missing,
    }


def sync_cast(db: Session) -> dict:
    """
    Sync Cast's parts, in order (app/services/domain/casting_sync.py, then
    person_roles.grant_credited_roles): empty character and identity fields
    from their cast rows; empty cast role and seiyuu from their originals -
    a remark only ever goes up; each credit's role, for its media type,
    added to the credited person's roles. Nothing holding a value is
    overwritten and no role is removed. Returns the counts; never commits.
    """
    counts = fill_cast_and_characters(db)
    counts["person_roles"] = grant_credited_roles(db)
    return counts


def run_sync_cast(db: Session) -> dict:
    """Sync Cast on its own, committed."""
    counts = sync_cast(db)
    db.commit()
    character_side = (
        counts["character_role"] + counts["character_remark"]
        + counts["character_photo"] + counts["identity_remark"]
        + counts["identity_photo"]
    )
    cast_side = counts["cast_role"] + counts["cast_seiyuu"]
    return {
        "status": "success",
        "message": (
            f"Cast synced: {character_side} character/identity field(s) and "
            f"{cast_side} cast field(s) filled, {counts['person_roles']} person "
            "role(s) added."
        ),
        "counts": counts,
    }


def run_sync_character_display_names(db: Session) -> dict:
    """
    Every character and identity still on the default display name, with a
    CN name filled in, is pointed at it
    (app/services/domain/character_display_names.py), committed. The form
    saves do the same one row at a time; this is the net under a Pull or a
    MAL import.
    """
    counts = prefer_cn_display_names(db)
    db.commit()
    return {
        "status": "success",
        "message": (
            f"Display name set to CN on {counts['character']} character(s) "
            f"and {counts['identity']} identity(ies)."
        ),
        "counts": counts,
    }


def run_sync(db: Session) -> dict:
    """Calculate All's Sync step: every type's Sync, then Cast, then
    Display Names. One transaction; never commits."""
    synced = run_sync_types(db)
    cast = sync_cast(db)
    names = prefer_cn_display_names(db)
    db.flush()
    return {**synced, "cast": cast, "display_names": names}


def run_seed_sequel_relations(db: Session) -> dict:
    """
    The one-time seed of sequel chains in franchises typed Anime, TV or
    Cartoon with no relations yet (seed_sequel_relations,
    app/services/domain/media_relation.py).
    """
    return seed_sequel_relations(db)


def _sync_details(result: dict) -> dict:
    details = {"cast": result["cast"], "display_names": result["display_names"]}
    if result["owner_missing"]:
        details["no_installation_owner"] = (
            f"{no_owner_message(result['owner_missing'])} (book list rows)."
        )
    return details


def calculate_work_steps() -> tuple:
    """
    Calculate All's work steps, in order, as (name, fn(db), details(result)
    or None). Calculate & Review runs the same steps before its checks.
    Each fn changes and never commits: the step runner commits a step whole
    or rolls it back.
    """
    return (
        (
            "Ids Read from Links",
            lambda db: run_read_ids_from_links(db),
            lambda result: {"ids_read": result["counts"]},
        ),
        (
            "Post-processing",
            lambda db: (run_post_processing(db), run_derive_ep_previous(db)),
            None,
        ),
        (
            "Seed Sequel Relations",
            lambda db: run_seed_sequel_relations(db),
            lambda counts: {"sequel_relations": counts},
        ),
        ("Sync", lambda db: run_sync(db), _sync_details),
    )


def run_calculate_steps(db: Session, kind: str, action_type: str = "Manual"):
    """
    Run calculate_work_steps, each one transaction with its own log row
    (kind, the step's name), and return ({step name: result}, child log
    ids). A failed step is rolled back, logged Failed and re-raised with its
    name in `failed_step`; the steps before it stay committed.
    """
    results: dict = {}
    child_ids: list[int | None] = []
    for name, fn, details in calculate_work_steps():
        step_started = get_taipei_now()
        try:
            result = fn(db)
            db.commit()
        except Exception as e:
            db.rollback()
            child_ids.append(log_data_control(
                db, kind, name, action_type, "Failed",
                error_message=str(e), started_at=step_started,
            ))
            e.failed_step = name
            e.child_ids = child_ids
            raise
        noted = details(result) if details else None
        child_ids.append(log_data_control(
            db, kind, name, action_type, "Success",
            details_json=json.dumps(noted) if noted else None,
            started_at=step_started,
        ))
        results[name] = result
    return results, child_ids


def run_calculate_all(db: Session, action_type: str = "Manual") -> dict:
    """
    Calculate All: its four work steps in order (calculate_work_steps) -
    Ids Read from Links, Post-processing, Seed Sequel Relations, Sync - each
    a step with its own log row under the Calculate All run's row, so a
    failure names its step. A failed step keeps none of its changes and
    stops the run: the later steps read what the earlier ones derive.

    `action_type` is the log's trigger: "Manual" from its button, "Auto"
    when a Fill, Replace or Pull starts it.
    """
    started_at = get_taipei_now()
    try:
        results, child_ids = run_calculate_steps(db, "Calculate", action_type)
    except Exception as e:
        log_run(
            db, getattr(e, "child_ids", []), "Calculate", "Calculate All",
            action_type, "Failed",
            error_message=f"{getattr(e, 'failed_step', 'Calculate All')}: {e}",
            started_at=started_at,
        )
        raise

    log_run(db, child_ids, "Calculate", "Calculate All", action_type, "Success",
            started_at=started_at)
    seeded = results["Seed Sequel Relations"]
    synced = results["Sync"]
    message = (
        "Full calculation complete. "
        f"Created {seeded['relations_created']} sequel relation(s) "
        f"in {seeded['franchises_seeded']} franchise(s); "
        f"{seeded['groups_skipped_tied']} group(s) skipped "
        "(tied season/part)."
    )
    owner_missing = synced["owner_missing"]
    if owner_missing:
        message += f" {no_owner_message(owner_missing)} (book list rows)."
    return {
        "status": "success",
        "message": message,
        "owner_missing": owner_missing,
    }
