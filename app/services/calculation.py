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
    anime_movie_post_processing,
    anime_post_processing,
    cartoon_post_processing,
    create_missing_seasonal,
    derive_book_catalog,
    derive_book_list,
    derive_ep_previous_all_anime,
    extract_system_options,
    manga_post_processing,
    sync_seasonal_counts,
    tv_show_post_processing,
)
from app.services.domain.casting_sync import fill_cast_and_characters
from app.services.domain.character_display_names import prefer_cn_display_names
from app.services.domain.company_checks import find_companies_without_igdb_link
from app.services.domain.count_checks import (
    find_book_totals_over,
    find_progress_above_total,
)
from app.services.domain.covers import has_cover_source
from app.services.domain.gated_labels import enforce_gated_label_invariants
from app.services.domain.h_comic import enforce_h_comic_invariants
from app.services.domain.media_relation import seed_sequel_relations
from app.services.domain.off_list_values import find_values_not_on_list
from app.services.domain.plan_next import derive_size_groups
from app.services.domain.relation_checks import (
    find_relations_breaking_pair_rules,
    find_sequels_not_linked,
)
from app.services.domain.structure_checks import structure_counts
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


def run_post_processing(db: Session) -> dict:
    animes = db.query(Anime).all()
    for anime in animes:
        anime_post_processing(anime, db)
    db.commit()

    movies = db.query(AnimeMovies).all()
    for movie in movies:
        anime_movie_post_processing(movie, db)
    db.commit()

    shows = db.query(TVShows).all()
    for show in shows:
        tv_show_post_processing(show, db)
    db.commit()

    cartoons = db.query(Cartoon).all()
    for cartoon in cartoons:
        cartoon_post_processing(cartoon, db)
    db.commit()

    manga = db.query(Manga).all()
    for manga_entry in manga:
        manga_post_processing(manga_entry, db)
    db.commit()

    return {
        "status": "success",
        "message": f"Post-processed {len(animes)} anime, {len(movies)} anime movies, {len(shows)} TV show entries, and {len(cartoons)} cartoon entries.",
    }


def run_derive_ep_previous(db: Session) -> dict:
    """Anime only: it is the one type with a franchise-wide derived field left.

    TV shows and cartoons had a step here too, but order was all it
    assigned, and that moved to order_list where it is curated by hand.
    """
    derive_ep_previous_all_anime(db)
    return {
        "status": "success",
        "message": "Derived ep_previous for all anime franchises.",
    }


def run_sync(db: Session) -> dict:
    """
    Every type's sync, then the cast and CN display-name syncs. Calculate
    All runs the three as steps of their own (run_sync_types, run_sync_cast,
    run_sync_character_display_names), so a failure names its step.
    """
    synced = run_sync_types(db)
    run_sync_cast(db)
    run_sync_character_display_names(db)
    return synced


def run_sync_types(db: Session) -> dict:
    """Every type's own sync, the gated labels and the size groups."""
    run_sync_anime(db)
    run_sync_anime_movie(db)
    run_sync_tv_show(db)
    run_sync_cartoon(db)
    run_sync_manga(db)
    book = run_sync_book(db)
    run_sync_comic(db)
    run_sync_h_comic(db)
    run_sync_hentai(db)
    run_sync_gated_labels(db)
    run_sync_size_groups(db)
    owner_missing = book["owner_missing"]
    message = "All synchronization tasks completed."
    if owner_missing:
        message += f" {no_owner_message(owner_missing)} (book list rows)."
    return {
        "status": "success",
        "message": message,
        "owner_missing": owner_missing,
    }


def run_sync_cast(db: Session) -> dict:
    """
    The fill-only, both-ways sync between cast rows and the characters and
    identities they cast (app/services/domain/casting_sync.py): empty
    character and identity fields from their cast rows, then empty cast role
    and seiyuu from their originals - a remark only ever goes up. Nothing holding a value is overwritten. A
    cast save fills only the character roles it touches; this is the net
    under everything else - a Pull, a sheet restore, a hand edit.
    """
    counts = fill_cast_and_characters(db)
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
            f"{cast_side} cast field(s) filled."
        ),
        "counts": counts,
    }


def run_sync_character_display_names(db: Session) -> dict:
    """
    Every character and identity still on the default display name, with a
    CN name filled in, is pointed at it
    (app/services/domain/character_display_names.py). The form saves do the
    same one row at a time; this is the net under a Pull or a MAL import.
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


def run_sync_size_groups(db: Session) -> dict:
    changed = derive_size_groups(db)
    db.commit()
    return {
        "status": "success",
        "message": f"Size groups derived for {changed} group(s).",
    }


def run_sync_cartoon(db: Session) -> dict:
    # extract_system_options is not type-filtered - it scans every
    # media_tag row - but it is called here (and from each sibling
    # run_sync_* below) to preserve the "runs on every entry save" behavior
    # these wrappers had before the six per-type extractors collapsed into
    # one: Fill and Replace call these wrappers individually per entry,
    # never the aggregate run_sync() below.
    extract_system_options(db)
    return {
        "status": "success",
        "message": "Cartoon sync completed.",
    }


def run_sync_anime(db: Session) -> dict:
    create_missing_seasonal(db)
    sync_seasonal_counts(db)
    extract_system_options(db)
    return {
        "status": "success",
        "message": "Missing seasonals created, seasonal counts synced.",
    }


def run_sync_anime_movie(db: Session) -> dict:
    extract_system_options(db)
    return {
        "status": "success",
        "message": "Anime movie sync completed.",
    }


def run_sync_tv_show(db: Session) -> dict:
    extract_system_options(db)
    return {
        "status": "success",
        "message": "TV show sync completed.",
    }


def run_sync_manga(db: Session) -> dict:
    extract_system_options(db)
    return {
        "status": "success",
        "message": "Manga sync completed.",
    }


def run_sync_book(db: Session) -> dict:
    extract_system_options(db)
    # Re-run the save's book rules so a Sheets restore, which writes rows
    # straight to the tables without going through the router, lands
    # consistent: a volume-only type's chapter and arc totals cleared, and
    # the owner's arc cursor folded through the arc rows. The totals
    # themselves are never derived from the rows.
    #
    # The reader's half only exists if they have a list row; Calculate must
    # not mint one for an entry nobody has touched. Whose row: the
    # installation's owner, because Calculate is a pipeline with no viewer
    # rather than a request - acting_user_id would answer None here. With no
    # owner at all, no reader's half is derived, and the result says so by
    # name rather than reporting a clean sync.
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
    db.commit()
    message = "Book sync completed."
    if owner_missing:
        message += f" {no_owner_message(owner_missing)}."
    return {
        "status": "success",
        "message": message,
        "owner_missing": owner_missing,
    }


def run_sync_comic(db: Session) -> dict:
    extract_system_options(db)
    return {
        "status": "success",
        "message": "Comic sync completed.",
    }


def run_sync_h_comic(db: Session) -> dict:
    """
    Re-establish the h-comic variant rule over the whole table: the region's
    unused columns cleared, on the entries and on the reader's counters. A
    Sheets restore writes rows without going through the router, so this is
    the net under it - the same reason run_sync_book re-derives. The label
    is run_sync_gated_labels', which run_sync and the h-comic pipeline spec
    run after this.
    """
    extract_system_options(db)
    result = enforce_h_comic_invariants(db)
    db.commit()
    return {
        "status": "success",
        "message": f"H-Comic sync completed ({result['entries']} entries).",
    }


def run_sync_hentai(db: Session) -> dict:
    """
    Hentai has no invariant of its own beyond its label, which is
    run_sync_gated_labels' - run_sync and the hentai pipeline spec run it
    after this. What is left is the system options every type re-syncs.
    """
    extract_system_options(db)
    return {
        "status": "success",
        "message": "Hentai sync completed.",
    }


def run_sync_gated_labels(db: Session) -> dict:
    """
    Every gated type's label on every entry of the type and every franchise
    of its franchise type (app/services/domain/gated_labels.py). Driven by
    REQUIRED_LABEL_FOR_TYPE, so a new gated type is covered by its map entry.
    """
    counts = enforce_gated_label_invariants(db)
    db.commit()
    return {
        "status": "success",
        "message": f"Gated label sync completed ({sum(counts.values())} entries).",
    }


def run_sync_game(db: Session) -> dict:
    extract_system_options(db)
    return {
        "status": "success",
        "message": "Game sync completed.",
    }


def run_seed_sequel_relations(db: Session) -> dict:
    """
    The one-time seed of sequel chains in franchises typed Anime, TV or
    Cartoon with no relations yet (seed_sequel_relations,
    app/services/domain/media_relation.py).
    """
    counts = seed_sequel_relations(db)
    db.commit()
    return counts


def run_calculate_all(db: Session, viewer=None) -> dict:
    """
    Every derivation, in order, each a step with its own log row under the
    Calculate All run's row - the way Fill All's types are - so a failure
    names its step. A failed step stops the run: the later steps read what
    the earlier ones derive.

    Steps 7 to 12 are checks, report only: Progress Above Total, Values
    Not on Their List (off_list_values.py), Book Totals and Unit Rows
    (count_checks), Companies on Games Without an IGDB Link
    (company_checks), Sequels Not Linked and Relations Breaking the Pair
    Rules (relation_checks.py), scoped to `viewer` as their Control Center
    buttons are.
    They change nothing; each logs its row with its count, and the message
    names the check to open when it found something.

    The report ends with the counts of the catalogue-structure checks
    (structure_checks.structure_counts): media entries and series without a
    franchise, franchises without a type, empty franchises and series -
    counted after the steps and scoped to `viewer` the way the Control
    Center checks are, so the two agree for the session that reads them;
    None counts everything. They are a report, not a step: nothing is
    derived from them and they log no row.
    """
    started_at = get_taipei_now()
    child_ids: list[int | None] = []
    current = None

    def step(name, fn, details=None):
        nonlocal current
        current = name
        step_started = get_taipei_now()
        try:
            result = fn(db)
        except Exception as e:
            db.rollback()
            child_ids.append(log_data_control(
                db, "Calculate", name, "Manual", "Failed",
                error_message=str(e), started_at=step_started,
            ))
            raise
        noted = details(result) if details else None
        child_ids.append(log_data_control(
            db, "Calculate", name, "Manual", "Success",
            details_json=json.dumps(noted) if noted else None,
            started_at=step_started,
        ))
        return result

    try:
        step("Post-processing", lambda db: (run_post_processing(db), run_derive_ep_previous(db)))
        seeded = step(
            "Seed Sequel Relations", run_seed_sequel_relations,
            lambda counts: {"sequel_relations": counts},
        )
        synced = step(
            "Sync", run_sync_types,
            # The run still succeeds, but part of it derived nothing; the
            # step's row carries the same named line the response does.
            lambda result: (
                {"no_installation_owner": f"{no_owner_message(result['owner_missing'])} (book list rows)."}
                if result["owner_missing"] else None
            ),
        )
        step("Sync Cast", run_sync_cast, lambda result: {"cast": result["counts"]})
        step(
            "Sync Display Names", run_sync_character_display_names,
            lambda result: {"display_names": result["counts"]},
        )
        step(
            "Check Cover Images", bulk_check_cover_image,
            lambda result: {
                "missing_covers": result["missing_count"],
                "unused_covers": result["should_use_count"],
            },
        )
        above = step(
            "Progress Above Total",
            lambda db: find_progress_above_total(db, viewer),
            lambda result: {"progress_above_total": result["count"]},
        )
        off_list = step(
            "Values Not on Their List",
            lambda db: find_values_not_on_list(db, viewer),
            lambda result: {"values_not_on_list": result["count"]},
        )
        book_totals = step(
            "Book Totals and Unit Rows",
            lambda db: find_book_totals_over(db, viewer),
            lambda result: {"book_totals_over": result["count"]},
        )
        unlinked = step(
            "Companies on Games Without an IGDB Link",
            lambda db: find_companies_without_igdb_link(db, viewer),
            lambda result: {"companies_without_igdb_link": result["count"]},
        )
        sequels_unlinked = step(
            "Sequels Not Linked",
            lambda db: find_sequels_not_linked(db, viewer),
            lambda result: {"sequels_not_linked": result["count"]},
        )
        pair_rules = step(
            "Relations Breaking the Pair Rules",
            lambda db: find_relations_breaking_pair_rules(db, viewer),
            lambda result: {"relations_breaking_pair_rules": result["count"]},
        )
    except Exception as e:
        log_run(
            db, child_ids, "Calculate", "Calculate All", "Manual", "Failed",
            error_message=f"{current}: {e}", started_at=started_at,
        )
        raise

    log_run(db, child_ids, "Calculate", "Calculate All", "Manual", "Success",
            started_at=started_at)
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
    message += count_check_message(above["count"], book_totals["count"])
    counts = structure_counts(db, viewer)
    message += structure_message(counts)
    off_list_count = off_list["count"]
    if off_list_count:
        message += (
            f" {_counted(off_list_count, 'value', 'values')} not on"
            f" {'its' if off_list_count == 1 else 'their'} list"
            " - see Values Not on Their List."
        )
    unlinked_count = unlinked["count"]
    if unlinked_count:
        message += (
            f" {_counted(unlinked_count, 'company', 'companies')} on IGDB-linked"
            " games without an IGDB link - see Companies on Games Without an"
            " IGDB Link."
        )
    message += relation_check_message(
        sequels_unlinked["count"], pair_rules["count"]
    )
    return {
        "status": "success",
        "message": message,
        "owner_missing": owner_missing,
        "progress_above_total": above["count"],
        "values_not_on_list": off_list_count,
        "book_totals_over": book_totals["count"],
        "companies_without_igdb_link": unlinked_count,
        "sequels_not_linked": sequels_unlinked["count"],
        "relations_breaking_pair_rules": pair_rules["count"],
        **counts,
    }


def relation_check_message(unlinked: int, breaking: int) -> str:
    """Calculate All's message lines for the relation checks that found
    something, each naming the check to open; "" when neither did."""
    out = ""
    if unlinked:
        out += (
            f" {_counted(unlinked, 'neighbouring season pair', 'neighbouring season pairs')}"
            " with no relation - see Sequels Not Linked."
        )
    if breaking:
        out += (
            f" {_counted(breaking, 'relation', 'relations')} breaking the pair rules"
            " - see Relations Breaking the Pair Rules."
        )
    return out


def count_check_message(above: int, book_totals: int) -> str:
    """Calculate All's message lines for the count checks that found
    something, each naming the check to open; "" when neither did."""
    out = ""
    if above:
        out += (
            f" {_counted(above, 'list row', 'list rows')} above "
            f"{'its' if above == 1 else 'their'} total - see Progress Above Total."
        )
    if book_totals:
        out += (
            f" {_counted(book_totals, 'book', 'books')} whose unit rows pass "
            f"{'its' if book_totals == 1 else 'their'} totals"
            " - see Book Totals and Unit Rows."
        )
    return out


def _counted(n: int, one: str, many: str) -> str:
    return f"{n} {one if n == 1 else many}"


def structure_message(counts: dict) -> str:
    """Calculate All's message lines for the structure checks that found
    something, each naming the check to open; "" when none did."""
    out = ""
    entries = counts["entries_without_franchise"]
    series = counts["series_without_franchise"]
    if entries or series:
        found = [
            _counted(entries, "media entry", "media entries") if entries else None,
            _counted(series, "series", "series") if series else None,
        ]
        out += (
            f" {' and '.join(f for f in found if f)} without a franchise"
            " - see Media Entries and Series Without a Franchise."
        )
    untyped = counts["franchises_without_type"]
    if untyped:
        out += (
            f" {_counted(untyped, 'franchise', 'franchises')} without a type"
            " - see Franchises Without a Type."
        )
    empty_f = counts["empty_franchises"]
    empty_s = counts["empty_series"]
    if empty_f or empty_s:
        found = [
            _counted(empty_f, "franchise", "franchises") if empty_f else None,
            _counted(empty_s, "series", "series") if empty_s else None,
        ]
        out += (
            f" {' and '.join(f for f in found if f)} with no media entry"
            " - see Empty Franchises and Series."
        )
    return out
