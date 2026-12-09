"""
routers/studio.py
CRUD for production studios credited on media entries, plus merge.

Mirrors app/routers/person.py without the role filter (studios have no
role_scope concept). Deleting a studio cascades its credits away (see
MediaCredit.studio_id ondelete="CASCADE") - merge is the fix for a duplicate,
repointing every credit before deleting the loser so credit history survives.
"""

import logging
from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Body, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app import models, schemas
from app.dependencies import get_db
from app.routers._entity_patch import prepare_patch
from app.routers._entity_save import (
    entity_save_body,
    name_matches,
    refuse_known_name,
    write_entity_extras,
)
from app.routers._patching import apply_column_patch
from app.schemas.duplicates import EntityNameMatch, NameMatchRequest
from app.schemas.record_save import EntitySaveExtras, take_extras
from app.schemas.release_date_field import coerce_release_date
from app.services.domain.affiliation import merge_affiliations, people_of
from app.services.domain.autofill import autofill_studio_from_sources
from app.services.domain.checking import has_igdb_source
from app.services.domain.credit_cards import company_credit_groups
from app.services.domain.credits import CreditSummary, credit_summaries
from app.services.domain.derivation import (
    apply_extract_mal_id_studio,
    apply_extract_studio_ids,
    keep_igdb_id_across_write,
)
from app.services.domain.image_release import release_owner_images
from app.services.domain.merge_fill import finish_merge
from app.services.domain.peer_relation import COMPANY_RELATIONS
from app.services.domain.user_rating import ratings_by_owner
from app.services.fetch_report import collecting
from app.services.rbac.resolver import (
    Viewer,
    require_manage_catalog,
    require_view_studio,
    viewer_user_id,
)
from app.services.rbac.shared_visibility import (
    apply_shared_visibility,
    require_visible_shared,
)
from app.utils.content_rating import check_content_rating, without_unset_rating
from app.utils.data_control_utils import log_deleted_record
from app.utils.entity_ref import find_entity

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/studio", tags=["Studio Management"])

NOT_FOUND = "Studio not found."


def _to_response(
    db: Session,
    studio: models.Studio,
    viewer=None,
    summary: Optional[CreditSummary] = None,
    ratings: Optional[dict] = None,
    relation_counts: Optional[dict] = None,
) -> schemas.StudioResponse:
    # Count only credits on entries the viewer may see. A number is a smaller
    # leak than a title, but "worked on 3 things, you can see 2" is still one.
    # The media types come out of the same visible pairs.
    #
    # `summary` is passed in by the list route, which resolves the whole page
    # in one pass; a single-entity route leaves it None and pays for one.
    if summary is None:
        summary = credit_summaries(
            db, viewer, [studio.system_id], models.MediaCredit.studio_id
        )[studio.system_id]
    # `ratings` is the viewer's own user_rating rows, {id: row}: passed in by
    # the list route for the whole page in one query, looked up here
    # otherwise. A guest has none, and reads null.
    if ratings is None:
        ratings = ratings_by_owner(
            db, "studio", [studio.system_id], viewer_user_id(viewer)
        )
    own = ratings.get(studio.system_id)
    display_logo_file, display_logo_focus = summary.display_logo(
        studio.logo_file, studio.logo_focus
    )
    # Like `summary` and `ratings`: the list route passes the whole page's
    # counts in; a single-entity route asks for its own.
    if relation_counts is None:
        relation_counts = COMPANY_RELATIONS.related_counts(
            db, viewer, "studio", [studio.system_id]
        )
    return schemas.StudioResponse(
        system_id=studio.system_id,
        public_id=studio.public_id,
        name_en=studio.name_en,
        name_cn=studio.name_cn,
        name_jp=studio.name_jp,
        name_alt=studio.name_alt,
        display_name_field=studio.display_name_field,
        display_name=studio.display_name,
        my_rating=own.my_rating if own is not None else None,
        logo_file=studio.logo_file,
        logo_focus=studio.logo_focus,
        display_logo_file=display_logo_file,
        display_logo_focus=display_logo_focus,
        founded_date=studio.founded_date,
        defunct_date=studio.defunct_date,
        countries=studio.countries,
        website_url=studio.website_url,
        mal_id=studio.mal_id,
        mal_link=studio.mal_link,
        anilist_link=studio.anilist_link,
        igdb_id=studio.igdb_id,
        igdb_link=studio.igdb_link,
        type_slots=studio.type_slots,
        content_rating=studio.content_rating,
        credit_count=summary.count,
        media_types=summary.media_types,
        restricted=summary.restricted,
        has_relations=relation_counts.get(studio.system_id, 0) > 0,
    )


# ==========================================
# PUBLIC READ OPERATIONS (Unprotected)
# ==========================================


@router.get("/", response_model=List[schemas.StudioResponse], summary="Get All Studios")
def get_all_studios(
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(require_view_studio),
):
    """
    Retrieves every studio this viewer may see, sorted by display name. A
    studio every credit of which is on a label-hidden entry is absent - see
    app/services/rbac/shared_visibility.py.
    """
    studios = apply_shared_visibility(
        db.query(models.Studio), models.Studio, db, viewer
    ).all()
    studios.sort(key=lambda s: s.display_name.casefold())
    summaries = credit_summaries(
        db,
        viewer,
        [studio.system_id for studio in studios],
        models.MediaCredit.studio_id,
    )
    ratings = ratings_by_owner(
        db, "studio", [studio.system_id for studio in studios], viewer_user_id(viewer)
    )
    relations = COMPANY_RELATIONS.related_counts(
        db, viewer, "studio", [studio.system_id for studio in studios]
    )
    return [
        _to_response(
            db, studio, viewer, summaries[studio.system_id], ratings, relations
        )
        for studio in studios
    ]


@router.get(
    "/{system_id}", response_model=schemas.StudioResponse, summary="Get Studio by ID"
)
def get_studio_by_id(
    system_id: str,
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(require_view_studio),
):
    """Retrieves a single studio by its public_id or its UUID."""
    studio = find_entity(db, models.Studio, system_id)
    if studio is None:
        raise HTTPException(status_code=404, detail=NOT_FOUND)
    require_visible_shared(db, viewer, models.Studio, studio.system_id, NOT_FOUND)
    return _to_response(db, studio, viewer)


# ==========================================
# RELATED COMPANIES
# ==========================================
# A relation is mutual, and each side carries its own remark. The other end
# is a studio or a publisher (company_relation). Both routes read through the
# shared-record rule: the studio asked about must be visible (404 otherwise),
# and the related companies the viewer may not see are simply left out. A
# relation is not a connection, so it reveals nobody.


def _visible_studio_or_404(db: Session, viewer, system_id: str) -> models.Studio:
    studio = find_entity(db, models.Studio, system_id)
    if studio is None:
        raise HTTPException(status_code=404, detail=NOT_FOUND)
    require_visible_shared(db, viewer, models.Studio, studio.system_id, NOT_FOUND)
    return studio


@router.get(
    "/{system_id}/related",
    response_model=List[schemas.PeerRelationRef],
    summary="Companies Related to This Studio",
)
def get_related_studios(
    system_id: str,
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(require_view_studio),
):
    """The visible related studios and publishers, ordered by name, each
    with its kind and the remark this studio's side gives the relation."""
    studio = _visible_studio_or_404(db, viewer, system_id)
    return COMPANY_RELATIONS.related_of(db, viewer, ("studio", studio.system_id))


@router.put(
    "/{system_id}/related",
    response_model=List[schemas.PeerRelationRef],
    summary="Replace the Companies Related to This Studio",
)
def put_related_studios(
    system_id: str,
    payload: schemas.PeerRelationsReplace,
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_catalog),
):
    """
    Whole-list replace of this side. Each item names a visible studio or
    publisher - `kind`, default studio - other than this studio (422
    otherwise). A new relation appears on the other company's page too, with
    no remark there; a removed one leaves both pages. An item's
    `also_related_to` relates it to other companies on the list as well, both
    ways, with no remark. Relations to companies the writer cannot see are
    kept.
    """
    studio = _visible_studio_or_404(db, admin, system_id)
    COMPANY_RELATIONS.replace_from_payload(
        db, admin, ("studio", studio.system_id), payload.relations
    )
    db.commit()
    return COMPANY_RELATIONS.related_of(db, admin, ("studio", studio.system_id))


@router.get(
    "/{system_id}/people",
    response_model=List[schemas.AffiliationRef],
    summary="People Who Belong to This Studio",
)
def get_studio_people(
    system_id: str,
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(require_view_studio),
):
    """The visible people affiliated with this studio (person_affiliation),
    by name. Written from the person's side, through the person form."""
    studio = _visible_studio_or_404(db, viewer, system_id)
    return people_of(db, viewer, studio.system_id)


@router.get("/{system_id}/entries", summary="Entries Credited to This Studio")
def get_studio_entries(
    system_id: UUID,
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(require_view_studio),
):
    """
    The entries this studio is credited on, grouped by media type.
    Each entry is the card the page draws - the type's library card
    without the tracker - built by services/domain/credit_cards.py.

    The reverse of GET /api/credits/{media_type}/{entry_id}. A studio hidden
    from this viewer - every credit on a label-hidden entry - answers 404, as
    its own page does; a visible studio omits its hidden credits. Visibility
    runs through the same filter_visible_pairs call _to_response uses for
    credit_count, so the number on the card and the list on the page can
    never disagree.
    """
    studio = db.get(models.Studio, system_id)
    if studio is None:
        raise HTTPException(status_code=404, detail=NOT_FOUND)
    require_visible_shared(db, viewer, models.Studio, system_id, NOT_FOUND)

    return {"groups": company_credit_groups(db, viewer, models.MediaCredit.studio_id, system_id)}


# ==========================================
# PROTECTED WRITE OPERATIONS (Admin Only)
# ==========================================


StudioSave = entity_save_body(schemas.StudioCreate)
StudioUpdateSave = entity_save_body(schemas.StudioUpdate)


@router.post(
    "/name-matches",
    response_model=List[EntityNameMatch],
    summary="Studios Already Holding a Name",
)
def studio_name_matches(
    payload: NameMatchRequest,
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_catalog),
):
    """The Add page's check: the studios the form's first name already
    belongs to (ignoring case and spacing), which POST would refuse."""
    return name_matches(db, models.Studio, payload.names, admin)


@router.post("/", response_model=schemas.StudioResponse, summary="Create Studio")
def create_studio(
    payload: StudioSave,
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_catalog),
):
    """
    Add: the studio, the editor's rating and the logo picked before it
    existed, in one request and one commit (D5). A first name already known
    (ignoring case and spacing) is refused with a 422 naming the studio it
    belongs to; a name typed into a media entry's credit field is the one
    find-or-create (resolve_studio).

    A new studio's mal_id is derived from its link; nothing is fetched - the
    Add page runs POST /{system_id}/autofill after the save.
    """
    data, extras = take_extras(payload, EntitySaveExtras)
    refuse_known_name(db, models.Studio, data, "studio")
    studio = models.Studio(**without_unset_rating(data))
    apply_extract_studio_ids(studio)
    db.add(studio)
    db.flush()
    write_entity_extras(db, admin, "studio", studio.system_id, extras)
    db.commit()
    db.refresh(studio)
    return _to_response(db, studio, admin)


@router.put(
    "/{system_id}", response_model=schemas.StudioResponse, summary="Update Studio"
)
def update_studio(
    system_id: UUID,
    payload: StudioUpdateSave,
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_catalog),
):
    """
    Fully updates a studio's metadata. Since every media_credit points at the
    studio row by id, renaming here changes what every credited entry shows -
    no separate propagation step is needed. mal_id is derived from mal_link
    and igdb_id from igdb_link (an unchanged link keeps the id the studio
    holds); nothing is fetched.
    """
    studio = db.get(models.Studio, system_id)
    if studio is None:
        raise HTTPException(status_code=404, detail=NOT_FOUND)
    require_visible_shared(db, admin, models.Studio, system_id, NOT_FOUND)

    old_link, old_id = studio.igdb_link, studio.igdb_id
    data, extras = take_extras(payload, EntitySaveExtras)
    for key, value in without_unset_rating(data).items():
        setattr(studio, key, value)

    apply_extract_mal_id_studio(studio)
    keep_igdb_id_across_write(
        studio, old_link, old_id, "igdb_id" in payload.model_fields_set
    )
    write_entity_extras(db, admin, "studio", studio.system_id, extras)

    db.commit()
    db.refresh(studio)
    return _to_response(db, studio, admin)


@router.patch(
    "/{system_id}", response_model=schemas.StudioResponse, summary="Patch Studio"
)
def patch_studio(
    system_id: UUID,
    payload: dict = Body(...),
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_catalog),
):
    """
    Partially updates a studio's own columns - the detail page's inline
    remark edit. Only the keys sent change. The viewer's rating is written
    through PUT /api/me/ratings/studio/{id}.

    The same rules as PUT, checked before anything is written:
    display_name_field is en / cn / jp / alt, and
    at least one name survives the patch. Server columns (system_id,
    public_id, timestamps) are a 422; keys that are not columns are ignored
    (_patching.apply_column_patch). A mal_link or igdb_link in the patch
    re-derives its id; nothing is fetched.
    """
    studio = db.get(models.Studio, system_id)
    if studio is None:
        raise HTTPException(status_code=404, detail=NOT_FOUND)
    require_visible_shared(db, admin, models.Studio, system_id, NOT_FOUND)

    old_link, old_id = studio.igdb_link, studio.igdb_id
    apply_column_patch(
        studio,
        prepare_patch(
            studio, payload, "studio", {
                "content_rating": check_content_rating,
                "founded_date": coerce_release_date,
                "defunct_date": coerce_release_date,
            }
        ),
    )
    if "mal_link" in payload:
        apply_extract_mal_id_studio(studio)
    if "igdb_link" in payload:
        keep_igdb_id_across_write(studio, old_link, old_id, "igdb_id" in payload)

    db.commit()
    db.refresh(studio)
    return _to_response(db, studio, admin)


@router.post(
    "/{system_id}/autofill",
    response_model=schemas.StudioAutofillResponse,
    summary="Autofill Studio from MAL, then IGDB",
)
def autofill_studio(
    system_id: UUID,
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_catalog),
):
    """
    The detail page's Autofill & update, and the Add page's after its save:
    MAL's producer record, then IGDB's company record (logo, countries,
    founded date, website), each when its id is present. Blank columns only,
    so a curated studio is a no-op.

    A studio with neither a MAL link nor an IGDB link is a 422 - there is
    nothing to fetch. A failed fetch is not an error: the studio comes back
    with what the other source wrote, and each failure in `autofill_warnings`.
    """
    studio = db.get(models.Studio, system_id)
    if studio is None:
        raise HTTPException(status_code=404, detail=NOT_FOUND)
    require_visible_shared(db, admin, models.Studio, system_id, NOT_FOUND)

    apply_extract_studio_ids(studio)
    if studio.mal_id is None and not has_igdb_source(studio):
        raise HTTPException(
            status_code=422,
            detail="This studio has no MAL or IGDB link to autofill from.",
        )
    with collecting() as report:
        autofill_studio_from_sources(studio)

    db.commit()
    db.refresh(studio)
    return schemas.StudioAutofillResponse(
        **_to_response(db, studio, admin).model_dump(),
        autofill_warnings=report.reasons,
    )


@router.delete("/{system_id}", summary="Delete Studio")
def delete_studio(
    system_id: UUID,
    credits: int = Query(..., description="Credit count the admin confirmed"),
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_catalog),
):
    """
    Permanently deletes a studio. Its credits cascade away with it - see the
    merge endpoint for the correct fix when this studio is a duplicate.

    Its logo goes with it (image_release.release_owner_images): the
    attachment, and the downloaded file unless anything else uses it. An
    uploaded logo stays in the library.
    """
    studio = db.get(models.Studio, system_id)
    if studio is None:
        raise HTTPException(status_code=404, detail=NOT_FOUND)
    require_visible_shared(db, admin, models.Studio, system_id, NOT_FOUND)

    # The count the confirmation showed - the card's credit_count, worked
    # out the same way - rides along, as a person's delete does: a count that
    # moved while the dialog was open is not what the admin agreed to.
    actual = credit_summaries(
        db, admin, [system_id], models.MediaCredit.studio_id
    )[system_id].count
    if actual != credits:
        raise HTTPException(
            status_code=409,
            detail=(
                f"This studio now has {actual} credits, not {credits}. "
                "Reload and confirm again."
            ),
        )

    released = release_owner_images(
        db, [("studio", studio.system_id, studio.logo_file)], keep_uploads=True
    )
    log_deleted_record(db, studio, "Studio")
    db.delete(studio)
    db.commit()
    released.delete()

    return {"status": "success", "message": "Studio deleted successfully."}


@router.post("/{system_id}/merge", summary="Merge Another Studio Into This One")
def merge_studio(
    system_id: UUID,
    payload: schemas.MergeRequest,
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_catalog),
):
    """
    Repoint every credit from `source_id` onto this studio, then delete the
    source. This - not delete - is the fix for a duplicate: deleting cascades
    the credits away, so merging is the only way to keep them. Every column
    this studio leaves blank is filled from the source's (`merge_fill`).
    """
    if system_id == payload.source_id:
        raise HTTPException(
            status_code=400, detail="Cannot merge a studio into itself."
        )

    keep = db.get(models.Studio, system_id)
    drop = db.get(models.Studio, payload.source_id)
    if keep is None or drop is None:
        raise HTTPException(status_code=404, detail=NOT_FOUND)
    for studio_id in (system_id, payload.source_id):
        require_visible_shared(db, admin, models.Studio, studio_id, NOT_FOUND)

    # media_id alone identifies the entry - it is globally unique across the
    # twelve media tables, which is what the supertable bought.
    held = {
        (c.media_id, c.role)
        for c in db.query(models.MediaCredit).filter_by(studio_id=system_id).all()
    }
    moved = 0
    for credit in (
        db.query(models.MediaCredit).filter_by(studio_id=payload.source_id).all()
    ):
        if (credit.media_id, credit.role) in held:
            db.delete(credit)
            continue
        credit.studio_id = system_id
        moved += 1

    # Before finish_merge deletes the source, whose relations would cascade.
    COMPANY_RELATIONS.merge_relations(db, "studio", system_id, payload.source_id)
    merge_affiliations(db, "studio_id", system_id, payload.source_id)
    finish_merge(db, "studio", keep, drop)
    return {"status": "success", "credits_moved": moved}
