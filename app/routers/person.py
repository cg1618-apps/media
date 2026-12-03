"""
routers/person.py
CRUD for people credited on media entries, plus scoped role filtering and merge.

Deleting a person cascades their media_credit rows away (see
MediaCredit.person_id ondelete="CASCADE") - that is the chosen design for a
genuine removal. So do their character_casting_voice rows, but not the
castings above them: a casting is the character's link to the work, not the
person's - deleting a seiyuu only un-voices the character (Decision H). Merge
exists because deleting is the WRONG fix for a duplicate: it repoints every
credit and voice and unions the person_role rows onto the survivor before
deleting the loser, so no credit history is lost.
"""

import logging
from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Body, Depends, HTTPException, Query
from sqlalchemy import or_
from sqlalchemy.orm import Session, selectinload

from app import models, schemas
from app.dependencies import get_db
from app.routers._entity_patch import prepare_patch, resolve_fallback
from app.routers._external_search import SEARCH_LIMIT, SEARCH_QUERY, run_search
from app.routers._patching import apply_column_patch
from app.routers._tmdb_resolve import (
    IMDB_NAME_LINK_TEMPLATE,
    TmdbImdbId,
    run_resolve,
)
from app.schemas.external_search import ExternalSearchResult
from app.services.domain import person_work_images
from app.services.domain.affiliation import (
    affiliations_by_person,
    merge_affiliations,
    replace_affiliations,
)
from app.services.domain.autofill import (
    autofill_person_from_mal,
    autofill_person_from_tmdb,
)
from app.services.domain.casting import fallback_photo
from app.services.domain.content_labels import labels_by_person, merge_person_labels
from app.services.domain.credit_cards import credit_cards
from app.services.domain.credit_counts import person_role_counts
from app.services.domain.credits import find_person
from app.services.domain.derivation import apply_extract_person_ids
from app.services.domain.entity_photos import EntityMedia, person_media
from app.services.domain.image_release import PERSON_OWNER, release_owner_images
from app.services.domain.membership import (
    clubs_of,
    members_of,
    merge_memberships,
    replace_clubs,
    replace_members,
)
from app.services.domain.merge_fill import finish_merge
from app.services.domain.person_roles import grant_role, normalized_pairs
from app.services.domain.user_rating import ratings_by_owner
from app.services.fetch_report import collecting
from app.services.integrations import image_library
from app.services.integrations.tenrai import search_mal_people
from app.services.integrations.tmdb import (
    resolve_tmdb_person_imdb_id,
    search_tmdb_people,
)
from app.services.rbac.enforcement import (
    filter_visible_pairs,
    label_hidden_entry_ids,
)
from app.services.rbac.gated_types import hidden_person_roles
from app.services.rbac.resolver import (
    Viewer,
    require_manage_catalog,
    require_view_person,
    viewer_user_id,
)
from app.services.rbac.shared_visibility import (
    apply_shared_visibility,
    hidden_scopes,
    require_visible_shared,
    without_hidden_scopes,
)
from app.utils.content_rating import check_content_rating, without_unset_rating
from app.utils.credit_roles import (
    COMBINED_CREDIT_GROUPS,
    PERSON_ROLES,
    credit_label,
    legal_scopes,
)
from app.utils.data_control_utils import log_deleted_record
from app.utils.entity_ref import find_entity
from app.utils.entity_vocab import check_person_gender
from app.utils.media_resolver import MEDIA_TABLES
from app.utils.name_normalize import name_slot_for, names_of

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/person", tags=["Person Management"])

NOT_FOUND = "Person not found."


def _to_response(
    db: Session,
    person: models.Person,
    viewer=None,
    media: Optional[EntityMedia] = None,
    hidden: Optional[frozenset[str]] = None,
    ratings: Optional[dict] = None,
    affiliations: Optional[dict] = None,
    labels: Optional[dict] = None,
) -> schemas.PersonResponse:
    # Count credits on entries the viewer may see, from BOTH stores: a seiyuu
    # has no media_credit rows at all (see credit_roles.CreditRole.credited_via)
    # and would otherwise read "0 credits" despite fifty castings. Both stores
    # go through ONE filter_visible_pairs call so the card's number and the
    # /entries list can never disagree about which pairs are visible. The
    # picture and the media types come out of the same pass
    # (entity_photos.person_media).
    #
    # `media` is passed in by the list route, which resolves the whole page
    # in one pass; a single-entity route leaves it None and pays for one.
    if media is None:
        media = person_media(db, viewer, [person])[person.system_id]
    # A role scoped to a gated type the viewer cannot see is a hidden
    # connection, and a visible person omits it rather than naming the type.
    if hidden is None:
        hidden = hidden_scopes(db, viewer)
    # `ratings` is the viewer's own user_rating rows, {id: row}: passed in by
    # the list route for the whole page in one query, looked up here
    # otherwise. A guest has none, and reads null.
    if ratings is None:
        ratings = ratings_by_owner(
            db, "person", [person.system_id], viewer_user_id(viewer)
        )
    own = ratings.get(person.system_id)
    # Passed in by the list route for the whole page, read here otherwise.
    if affiliations is None:
        affiliations = affiliations_by_person(db, viewer, [person.system_id])
    # The person's own content labels, likewise passed in by the list route.
    # No gate: a viewer only reaches a person whose labels its mode carries.
    if labels is None:
        labels = labels_by_person(db, [person.system_id])
    return schemas.PersonResponse(
        system_id=person.system_id,
        public_id=person.public_id,
        name_en=person.name_en,
        name_cn=person.name_cn,
        name_jp=person.name_jp,
        name_alt=person.name_alt,
        display_name_field=person.display_name_field,
        display_name=person.display_name,
        gender=person.gender,
        my_rating=own.my_rating if own is not None else None,
        photo_file=person.photo_file,
        photo_focus=person.photo_focus,
        photo_fallback_entry_id=media.photo_fallback_entry_id,
        mal_id=person.mal_id,
        mal_link=person.mal_link,
        anilist_link=person.anilist_link,
        imdb_id=person.imdb_id,
        imdb_link=person.imdb_link,
        twitter_link=person.twitter_link,
        ig_link=person.ig_link,
        pixiv_link=person.pixiv_link,
        type_slots=person.type_slots,
        content_rating=person.content_rating,
        content_labels=labels.get(person.system_id, []),
        roles=[
            schemas.PersonRoleIn(role=r.role, scope=r.scope)
            for r in without_hidden_scopes(person.roles, hidden, "scope")
        ],
        affiliations=affiliations.get(person.system_id, []),
        credit_count=media.count,
        display_photo_file=media.display_photo_file,
        display_photo_focus=media.display_photo_focus,
        media_types=media.media_types,
        restricted=media.restricted,
    )


def _derive_and_fill(db: Session, person: models.Person) -> None:
    """
    Derive mal_id from mal_link and imdb_id from imdb_link, then fill the
    empty columns: from MAL's people record first, then from TMDB's person
    record, each when its id is present - whatever role the person holds.
    The order is Fill All's (person-mal before person-tmdb), and both fills
    are fill-only, so TMDB writes only what MAL left blank. Runs after the
    payload is copied, so the payload's own values win.

    Called by the create and by the /autofill route (Autofill & update, and
    Modify's Save & Replace). Modify's Save - PUT - fetches nothing.
    """
    apply_extract_person_ids(person)
    if person.mal_id is None and person.imdb_id is None:
        return
    db.flush()
    if person.mal_id is not None:
        autofill_person_from_mal(person, db)
    if person.imdb_id is not None:
        autofill_person_from_tmdb(person, db)


# ==========================================
# PUBLIC READ OPERATIONS (Unprotected)
# ==========================================


@router.get("/", response_model=List[schemas.PersonResponse], summary="Get All People")
def get_all_people(
    role: Optional[str] = Query(default=None),
    scope: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(require_view_person),
):
    """
    Retrieves people, optionally filtered to those who hold a given role, and
    to one media-type scope of it.

    Both filters are exact. A query WITHOUT `scope` means "holds this role",
    in any media type or in none - the admin list wants that, and no dropdown
    asks for it. A query WITH one never matches an unscoped role, which is
    what keeps an unscoped person out of every dropdown.

    A person hidden from this viewer (shared_visibility.py) is absent, and a
    `scope` naming a gated type the viewer cannot see matches nobody, so the
    answer cannot confirm the type has people.
    """
    hidden = hidden_scopes(db, viewer)
    if scope and scope in hidden:
        return []
    # roles is read by _to_response for every row, so it is preloaded rather
    # than lazy-loaded per person - the same N+1 person_media exists to
    # remove, one relationship over.
    query = db.query(models.Person).options(selectinload(models.Person.roles))
    query = apply_shared_visibility(query, models.Person, db, viewer)
    if role:
        query = query.join(models.PersonRole)
        query = query.filter(models.PersonRole.role == role)
        if scope:
            query = query.filter(models.PersonRole.scope == scope)
        elif hidden:
            query = query.filter(
                or_(
                    models.PersonRole.scope.is_(None),
                    models.PersonRole.scope.notin_(hidden),
                )
            )
    people = query.distinct().all()
    # Sorted in Python, not SQL: display_name is a property over four columns
    # with a per-row choice, so no single ORDER BY column can express it.
    people.sort(key=lambda p: p.display_name.casefold())
    media = person_media(db, viewer, people)
    ratings = ratings_by_owner(
        db, "person", [person.system_id for person in people], viewer_user_id(viewer)
    )
    affiliations = affiliations_by_person(
        db, viewer, [person.system_id for person in people]
    )
    labels = labels_by_person(db, [person.system_id for person in people])
    return [
        _to_response(
            db,
            person,
            viewer,
            media[person.system_id],
            hidden,
            ratings,
            affiliations,
            labels,
        )
        for person in people
    ]


# Before every /{system_id} route, which would otherwise swallow this path.
@router.get(
    "/search-mal",
    response_model=List[ExternalSearchResult],
    summary="Search MyAnimeList People",
)
def search_mal(
    q: str = SEARCH_QUERY,
    limit: int = SEARCH_LIMIT,
    admin: Viewer = Depends(require_manage_catalog),
):
    """Searches MAL people by name for the Add-tab picker, which writes `mal_link`."""
    return run_search(search_mal_people, q, limit)


# Before every /{system_id} route, as /search-mal is.
@router.get(
    "/search-imdb",
    response_model=List[ExternalSearchResult],
    summary="Search IMDb People (through TMDB)",
)
def search_imdb(
    q: str = SEARCH_QUERY,
    limit: int = SEARCH_LIMIT,
    admin: Viewer = Depends(require_manage_catalog),
):
    """
    Searches people by name for the Add tab's IMDb picker. IMDb has no public
    API, so this searches TMDB's people; the pick is resolved to its IMDb
    name id through /tmdb-imdb-id, which writes `imdb_link`.
    """
    return run_search(search_tmdb_people, q, limit)


@router.get(
    "/tmdb-imdb-id",
    response_model=TmdbImdbId,
    summary="IMDb Name Id of a TMDB Person",
)
def tmdb_imdb_id(
    ref: str = Query(
        ..., min_length=1, description="A TMDB person result's external_id, e.g. person/6384"
    ),
    admin: Viewer = Depends(require_manage_catalog),
) -> TmdbImdbId:
    """The IMDb name id ("nm…") TMDB holds for a picked person, and its link."""
    return run_resolve(resolve_tmdb_person_imdb_id, ref, IMDB_NAME_LINK_TEMPLATE)


@router.get(
    "/role-counts",
    response_model=dict[str, int],
    summary="Count People per Role",
)
def get_role_counts(
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(require_view_person),
):
    """
    How many distinct people hold each person_role, zeros included.

    Declared BEFORE /{system_id} on purpose: that route parses its path as a
    UUID, so "role-counts" would 422 there if this came second.

    Counts people, not person_role rows - a director scoped for
    all three of their media types has three rows but is one person. Counts
    only the people and role scopes this viewer may see, so the tally agrees
    with the list it heads (app/services/domain/credit_counts.py).
    """
    return person_role_counts(db, viewer)


@router.get(
    "/role-scopes",
    response_model=dict[str, list[str]],
    summary="Legal Scopes per Person Role",
)
def get_role_scopes(
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(require_view_person),
):
    """
    Which media types each person role may be scoped to.

    The person form offers exactly these, so an admin cannot give a role a
    scope naming a credit that does not exist - (composer, manga), say. Derived
    from the same CreditRole.media_types that PersonRoleIn validates against,
    so the form and the validator cannot drift.

    Not on /api/constants: that endpoint serves one flat list per key, and this
    is a map of lists. Declared BEFORE /{system_id} for the same reason
    role-counts is - that route parses its path as a UUID.

    A gated type the viewer cannot see is left out, as it is everywhere else,
    and so is a role that exists only for such types (`club`): the session is
    not told it exists.
    """
    hidden = hidden_scopes(db, viewer)
    gone = hidden_person_roles(hidden)
    return {
        role: without_hidden_scopes(legal_scopes(role), hidden)
        for role in PERSON_ROLES
        if role not in gone
    }


@router.get("/{system_id}/entries", summary="Entries This Person Is Credited On")
def get_person_entries(
    system_id: UUID,
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(require_view_person),
):
    """
    The entries this person is credited on, grouped by media type AND role.

    The reverse of GET /api/credits/{media_type}/{entry_id}, and the mirror of
    the studio endpoint - except that a person can hold several roles, so the
    group key is the pair and each group carries the label that credit has on
    that media type (原作 on a manga, Author on a book).

    A person hidden from this viewer - every connection hidden, see
    shared_visibility.py - answers 404, as the person's own page does. A
    visible person's credits on label-hidden entries are omitted whole, group
    and all: a group left behind empty would still name the hidden work's
    media type. A credit withheld only by a media-type permission gap keeps
    its group, empty, because that gap does not hide the connection.

    Visibility runs through the same filter_visible_pairs call _to_response
    uses for credit_count, so the number on the card and the list on the page
    can never disagree.
    """
    person = db.get(models.Person, system_id)
    if person is None:
        raise HTTPException(status_code=404, detail=NOT_FOUND)
    require_visible_shared(db, viewer, models.Person, system_id, NOT_FOUND)

    # Joined to media for the row's type: media_credit no longer carries its
    # own copy, and one join answers for every media table at once.
    rows = (
        db.query(models.MediaCredit, models.Media.media_type)
        .join(models.Media, models.MediaCredit.media_id == models.Media.system_id)
        .filter(models.MediaCredit.person_id == system_id)
        .order_by(models.MediaCredit.position)
        .all()
    )
    # A seiyuu's work lives in character_casting_voice, not media_credit - see
    # credit_roles.CreditRole.credited_via - so the castings they voice are
    # walked and grouped alongside the credit rows, through the same
    # visibility pass, rather than as a separate endpoint. uq_casting_voice
    # makes this one row per casting.
    casting_voices = (
        db.query(models.CharacterCasting, models.CharacterCastingVoice.remark)
        .join(
            models.CharacterCastingVoice,
            models.CharacterCastingVoice.casting_id == models.CharacterCasting.system_id,
        )
        .filter(models.CharacterCastingVoice.person_id == system_id)
        .order_by(models.CharacterCasting.position)
        .all()
    )
    voice_remarks = {r.system_id: remark for r, remark in casting_voices}
    casting_rows = [r for r, _ in casting_voices]
    visible = set(
        filter_visible_pairs(
            db,
            viewer,
            [(media_type, r.media_id) for r, media_type in rows]
            + [
                (r.media_type, r.entry_id)
                for r in casting_rows
                if r.media_type and r.entry_id
            ],
        )
    )
    label_hidden = label_hidden_entry_ids(
        db,
        viewer,
        [r.media_id for r, _ in rows] + [r.entry_id for r in casting_rows],
    )
    rows = [(r, mt) for r, mt in rows if r.media_id not in label_hidden]
    casting_rows = [r for r in casting_rows if r.entry_id not in label_hidden]

    # One query per media type that appears, not one per credit/casting row.
    wanted: dict[str, set[UUID]] = {}
    for row, media_type in rows:
        if (media_type, row.media_id) in visible:
            wanted.setdefault(media_type, set()).add(row.media_id)
    for row in casting_rows:
        if (row.media_type, row.entry_id) in visible:
            wanted.setdefault(row.media_type, set()).add(row.entry_id)
    loaded: dict[str, dict[UUID, object]] = {}
    for media_type, ids in wanted.items():
        ref = MEDIA_TABLES.get(media_type)
        if ref is None:
            continue
        loaded[media_type] = {
            entry.system_id: entry
            for entry in db.query(ref.model)
            .filter(ref.model.system_id.in_(ids))
            .all()
        }
    # Each loaded entry as the card the page draws and sorts by - one list
    # lookup per media type, not per row. Copied per row below: one entry can
    # sit in several groups.
    cards: dict[str, dict[UUID, dict]] = {
        media_type: credit_cards(db, viewer, media_type, entries.values())
        for media_type, entries in loaded.items()
    }

    # character_id -> Character and identity_id -> CharacterIdentity, for the
    # part each seiyuu entry names. One bulk query each, not one per row.
    character_ids = {r.character_id for r in casting_rows}
    characters = (
        {
            c.system_id: c
            for c in db.query(models.Character).filter(
                models.Character.system_id.in_(character_ids)
            )
        }
        if character_ids
        else {}
    )
    identity_ids = {r.identity_id for r in casting_rows if r.identity_id}
    identities = (
        {
            i.system_id: i
            for i in db.query(models.CharacterIdentity).filter(
                models.CharacterIdentity.system_id.in_(identity_ids)
            )
        }
        if identity_ids
        else {}
    )

    groups: dict[tuple[str, str], list] = {}
    for row, media_type in rows:
        if media_type not in MEDIA_TABLES:
            continue
        # setdefault before the visibility check on purpose: a group whose
        # entries are withheld only by a media-type gap still exists, empty.
        # Label-hidden rows were dropped above and make no group at all.
        payload = groups.setdefault((media_type, row.role), [])
        entry = loaded.get(media_type, {}).get(row.media_id)
        if entry is None:
            continue
        payload.append(dict(cards[media_type][entry.system_id]))

    for row in casting_rows:
        if row.media_type not in MEDIA_TABLES:
            continue
        # Same "group exists even when empty" rule as the media_credit loop.
        payload = groups.setdefault((row.media_type, "seiyuu"), [])
        entry = loaded.get(row.media_type, {}).get(row.entry_id)
        if entry is None:
            continue
        character = characters.get(row.character_id)
        identity = identities.get(row.identity_id) if row.identity_id else None
        # The part's picture resolves as on the entry's cast table: the
        # casting's own, then the identity's, then the character's.
        if row.photo_file:
            photo_file, photo_focus = row.photo_file, row.photo_focus
        else:
            photo_file, photo_focus = fallback_photo(identity, character)
        payload.append(
            {
                **cards[row.media_type][entry.system_id],
                # One entry appears once per part voiced in it, so the
                # casting - not the entry - is what tells two rows apart.
                "casting_id": str(row.system_id),
                "character_name": character.display_name if character else None,
                "character_id": str(character.system_id) if character else None,
                "character_public_id": character.public_id if character else None,
                "identity_id": str(row.identity_id) if row.identity_id else None,
                "identity_name": identity.display_name if identity else None,
                "identity_public_id": identity.public_id if identity else None,
                "credited_name": row.credited_name,
                "character_role": row.role,
                "voice_remark": voice_remarks.get(row.system_id),
                # The cast row's own remark, about the character in this
                # entry; voice_remark above is about this seiyuu's voice.
                "casting_remark": row.remark,
                "display_photo_file": photo_file,
                "display_photo_focus": photo_focus,
            }
        )

    out = []
    for (media_type, role), entries in _combine_groups(groups).items():
        # Newest first; an undated entry sorts last, as UNDATED does elsewhere.
        entries.sort(key=lambda e: e["release_date"] or "", reverse=True)
        ref = MEDIA_TABLES[media_type]
        combined = COMBINED_CREDIT_GROUPS.get(media_type)
        is_combined = combined is not None and role == _combined_key(combined[0])
        out.append(
            {
                "media_type": media_type,
                "role": role,
                "roles": list(combined[0]) if is_combined else [role],
                "label": combined[1] if is_combined else credit_label(role, media_type),
                "nav_path": ref.nav_path,
                "entries": entries,
            }
        )
    return {"groups": out}


def _combined_key(roles: tuple[str, ...]) -> str:
    """A combined group's `role`: its roles joined, e.g. "author+illustrator"."""
    return "+".join(roles)


def _combine_groups(groups: dict[tuple[str, str], list]) -> dict[tuple[str, str], list]:
    """
    `groups` with the entries a person holds every role of a
    COMBINED_CREDIT_GROUPS pair on moved into one group of their own, placed
    where the first of those roles' groups was.

    A group the move empties is dropped - its entries are all in the combined
    group. A group that was already empty (withheld by a media-type gap) is
    kept as it was.
    """
    out: dict[tuple[str, str], list] = {}
    for (media_type, role), entries in groups.items():
        combined = COMBINED_CREDIT_GROUPS.get(media_type)
        if combined is None or role not in combined[0]:
            out[(media_type, role)] = entries
            continue
        roles = combined[0]
        key = (media_type, _combined_key(roles))
        if key in out or not all((media_type, r) in groups for r in roles):
            if key not in out:
                out[(media_type, role)] = entries
            continue
        shared = set.intersection(
            *({e["system_id"] for e in groups[(media_type, r)]} for r in roles)
        )
        if not shared:
            out[(media_type, role)] = entries
            continue
        out[key] = [e for e in groups[(media_type, roles[0])] if e["system_id"] in shared]
        for r in roles:
            rest = [e for e in groups[(media_type, r)] if e["system_id"] not in shared]
            if rest:
                out[(media_type, r)] = rest
    return out


# ==========================================
# CLUB MEMBERSHIP
# ==========================================
# A club is a person holding the `club` role; its members are artists. Both
# lists are read through the shared-record rule: the person asked about must
# be visible (404 otherwise), and the other ends the viewer may not see are
# simply left out. Membership is not a connection, so it reveals nobody.


def _visible_person_or_404(db: Session, viewer, system_id: str) -> models.Person:
    person = find_entity(db, models.Person, system_id)
    if person is None:
        raise HTTPException(status_code=404, detail=NOT_FOUND)
    require_visible_shared(db, viewer, models.Person, person.system_id, NOT_FOUND)
    return person


@router.get(
    "/{system_id}/clubs",
    response_model=List[schemas.MembershipRef],
    summary="Clubs This Person Belongs To",
)
def get_person_clubs(
    system_id: str,
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(require_view_person),
):
    """The visible clubs this artist belongs to, ordered by name."""
    person = _visible_person_or_404(db, viewer, system_id)
    return clubs_of(db, viewer, person.system_id)


@router.put(
    "/{system_id}/clubs",
    response_model=List[schemas.MembershipRef],
    summary="Replace the Clubs This Person Belongs To",
)
def put_person_clubs(
    system_id: str,
    payload: schemas.ClubsReplace,
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_catalog),
):
    """
    Whole-list replace. Every id must be a visible person holding the `club`
    role (422 otherwise); memberships of clubs the writer cannot see are kept.
    """
    person = _visible_person_or_404(db, admin, system_id)
    replace_clubs(db, admin, person.system_id, payload.club_ids)
    db.commit()
    return clubs_of(db, admin, person.system_id)


@router.get(
    "/{system_id}/members",
    response_model=List[schemas.MembershipRef],
    summary="A Club's Members",
)
def get_club_members(
    system_id: str,
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(require_view_person),
):
    """The visible members of a club, in the club's order. Empty for a person
    who is not a club."""
    person = _visible_person_or_404(db, viewer, system_id)
    return members_of(db, viewer, person.system_id)


@router.put(
    "/{system_id}/members",
    response_model=List[schemas.MembershipRef],
    summary="Replace a Club's Members",
)
def put_club_members(
    system_id: str,
    payload: schemas.MembersReplace,
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_catalog),
):
    """
    Whole-list replace, in display order. The person must hold the `club`
    role and every id must be a visible person (422 otherwise); members the
    writer cannot see keep their rows, after the visible ones.
    """
    person = _visible_person_or_404(db, admin, system_id)
    replace_members(db, admin, person.system_id, payload.member_ids)
    db.commit()
    return members_of(db, admin, person.system_id)


@router.get(
    "/{system_id}", response_model=schemas.PersonResponse, summary="Get Person by ID"
)
def get_person_by_id(
    system_id: str,
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(require_view_person),
):
    """Retrieves a single person by their public_id or their UUID."""
    person = find_entity(db, models.Person, system_id)
    if person is None:
        raise HTTPException(status_code=404, detail=NOT_FOUND)
    require_visible_shared(db, viewer, models.Person, person.system_id, NOT_FOUND)
    return _to_response(db, person, viewer)


# ==========================================
# PROTECTED WRITE OPERATIONS (Admin Only)
# ==========================================


@router.post("/", response_model=schemas.PersonResponse, summary="Create Person")
def create_person(
    payload: schemas.PersonCreate,
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_catalog),
):
    """
    Creates a person, or returns the existing one under that name with the
    requested roles added.

    Deliberately find-or-create, matching resolve_person, because this endpoint
    is not only an admin form: ensureSourceValues.js POSTs here whenever a
    typed name is missing from a ROLE-FILTERED suggestion list. Typing an
    existing producer's name into anime's Director field therefore arrives as
    a "create" for someone who already exists, and minting a second row would
    split their credits across two people. Matching is on the normalized name,
    the same key resolve_person uses, so the two writers agree.

    A payload may carry the four labelled name columns (the admin form) or one
    unslotted `name` (every other writer); see schemas.PersonCreate. An
    unslotted name is placed by name_slot_for, using the first requested role
    for context, so the column it lands in matches what resolve_person would
    have chosen for the same name.

    Metadata on an existing person is left untouched - use PUT to edit it.
    A photo_fallback_entry_id is a 422: a new person is linked to nothing,
    and an existing one's metadata is not written here.

    A new person's mal_id and imdb_id are derived from its links, and the
    new person is filled from MAL, then TMDB, for whichever ids it has - only
    on the create branch, so the routine find-or-create for an existing name
    spends nothing on either.
    """
    if payload.photo_fallback_entry_id is not None:
        raise HTTPException(
            status_code=422,
            detail="photo_fallback_entry_id must name an entry this person is linked to.",
        )
    data = without_unset_rating(payload.model_dump(exclude={"roles", "name", "studio_ids"}))
    # name_alt is a comma-separated list, so its first name is looked up,
    # never the whole value.
    lookup = payload.name or next(
        iter(names_of(payload, ("name_en", "name_cn", "name_jp", "name_alt"))), ""
    )
    person = find_person(db, lookup)
    created = person is None
    if created:
        if payload.name:
            first = payload.roles[0] if payload.roles else None
            slot = name_slot_for(
                payload.name.strip(),
                role=first.role if first else "",
                scope=(first.scope or "") if first else "",
            )
            data[f"name_{slot}"] = payload.name.strip()
        person = models.Person(**data)
        db.add(person)
        db.flush()

    for role, scope in normalized_pairs((r.role, r.scope) for r in payload.roles):
        grant_role(db, person, role, scope)

    if payload.studio_ids:
        # Additive on a person found by name, as the roles are.
        held = [] if created else [
            a["system_id"]
            for a in affiliations_by_person(db, admin, [person.system_id])[person.system_id]
        ]
        replace_affiliations(db, admin, person.system_id, held + payload.studio_ids)

    if created:
        _derive_and_fill(db, person)

    db.commit()
    db.refresh(person)
    return _to_response(db, person, admin)


@router.put(
    "/{system_id}", response_model=schemas.PersonResponse, summary="Update Person"
)
def update_person(
    system_id: UUID,
    payload: schemas.PersonUpdate,
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_catalog),
):
    """
    Fully updates a person's metadata and the set of roles they hold.

    Roles scoped to a gated type this editor cannot see are kept: the form
    never showed them, so their absence from the payload is not a removal.
    photo_fallback_entry_id follows the same rule, and a non-null one must
    name an entry this person is credited or cast on (422 otherwise) - see
    _entity_patch.resolve_fallback.

    mal_id and imdb_id are derived from their links. Nothing is fetched:
    Modify's Save & Replace follows this with POST /{system_id}/autofill.
    """
    person = db.get(models.Person, system_id)
    if person is None:
        raise HTTPException(status_code=404, detail=NOT_FOUND)
    require_visible_shared(db, admin, models.Person, system_id, NOT_FOUND)

    data = without_unset_rating(payload.model_dump(exclude={"roles", "studio_ids"}))
    data["photo_fallback_entry_id"] = resolve_fallback(
        db, admin, models.Person, person, data["photo_fallback_entry_id"], "person"
    )
    for key, value in data.items():
        setattr(person, key, value)

    hidden = hidden_scopes(db, admin)
    replaced = db.query(models.PersonRole).filter_by(person_id=system_id)
    if hidden:
        replaced = replaced.filter(
            or_(
                models.PersonRole.scope.is_(None),
                models.PersonRole.scope.notin_(hidden),
            )
        )
    replaced.delete(synchronize_session=False)
    kept = [(r.role, r.scope) for r in person.roles if r.scope in hidden]
    # The kept hidden rows go first so normalized_pairs sees that their role
    # is scoped: an unscoped row for it would otherwise be written beside them.
    wanted = normalized_pairs(kept + [(r.role, r.scope) for r in payload.roles])
    for role, scope in wanted:
        if (role, scope) in kept:
            continue
        db.add(models.PersonRole(person_id=system_id, role=role, scope=scope))

    if payload.studio_ids is not None:
        replace_affiliations(db, admin, system_id, payload.studio_ids)

    apply_extract_person_ids(person)

    db.commit()
    db.refresh(person)
    return _to_response(db, person, admin)


@router.post(
    "/{system_id}/autofill",
    response_model=schemas.PersonAutofillResponse,
    summary="Autofill Person from MAL, then TMDB",
)
def autofill_person(
    system_id: UUID,
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_catalog),
):
    """
    The detail page's Autofill & update, and the second half of Modify's
    Save & Replace: the MAL-then-TMDB fill (_derive_and_fill). Blank columns
    only.

    A person with neither a MAL link nor an IMDb link (no id once both are
    derived) is a 422 with nothing fetched. A failed fetch is not an error:
    the person comes back with what the other source wrote, and each
    source's failure in `autofill_warnings`.
    """
    person = db.get(models.Person, system_id)
    if person is None:
        raise HTTPException(status_code=404, detail=NOT_FOUND)
    require_visible_shared(db, admin, models.Person, system_id, NOT_FOUND)

    apply_extract_person_ids(person)
    if person.mal_id is None and person.imdb_id is None:
        raise HTTPException(
            status_code=422,
            detail="This person has no MAL or IMDb link to autofill from.",
        )
    with collecting() as report:
        _derive_and_fill(db, person)

    db.commit()
    db.refresh(person)
    return schemas.PersonAutofillResponse(
        **_to_response(db, person, admin).model_dump(),
        autofill_warnings=report.reasons,
    )


@router.patch(
    "/{system_id}", response_model=schemas.PersonResponse, summary="Patch Person"
)
def patch_person(
    system_id: UUID,
    payload: dict = Body(...),
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_catalog),
):
    """
    Partially updates a person's own columns - the detail page's inline
    inline edit. Only the keys sent change; roles are not a column and are
    edited through PUT. The viewer's rating is written through
    PUT /api/me/ratings/person/{id}.

    The same rules as PUT, checked before anything is written: gender is
    男 or 女 ("" is NULL), display_name_field is en /
    cn / jp / alt, at least one name survives the patch, and a
    photo_fallback_entry_id names an entry this person is credited or cast
    on. Server columns (system_id, public_id, timestamps) are a 422; keys that
    are not columns are ignored (_patching.apply_column_patch). A mal_link or
    imdb_link in the patch re-derives its id; the fetches themselves stay with
    POST, PUT and the two Person Fills.
    """
    person = db.get(models.Person, system_id)
    if person is None:
        raise HTTPException(status_code=404, detail=NOT_FOUND)
    require_visible_shared(db, admin, models.Person, system_id, NOT_FOUND)

    data = prepare_patch(
        person,
        payload,
        "person",
        {"gender": check_person_gender, "content_rating": check_content_rating},
    )
    if "photo_fallback_entry_id" in data:
        data["photo_fallback_entry_id"] = resolve_fallback(
            db, admin, models.Person, person, data["photo_fallback_entry_id"], "person"
        )
    apply_column_patch(person, data)
    if "mal_link" in data or "imdb_link" in data:
        apply_extract_person_ids(person)

    db.commit()
    db.refresh(person)
    return _to_response(db, person, admin)


@router.delete("/{system_id}", summary="Delete Person")
def delete_person(
    system_id: UUID,
    credits: int = Query(..., description="Credit count the admin confirmed"),
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_catalog),
):
    """
    Permanently deletes a person. Their media_credit rows cascade away with
    them - see the merge endpoint for the correct fix when this person is a
    duplicate.

    Their character_casting_voice rows cascade too, but the castings above
    them do NOT (Decision H): a casting is the CHARACTER's link to the work,
    not the person's. Deleting a seiyuu merely un-voices the character - it
    keeps its place in the anime, with whatever other voices it has.

    `credits` is the count the UI showed in its confirmation - media_credit
    rows plus castings, the same total credit_count and /entries already use
    - and it is REQUIRED. If it no longer matches, the request is rejected
    with 409: the admin agreed to a specific number, and a count that moved
    underneath them - another session crediting or casting this person while
    the dialog was open - is not what they agreed to.

    Their images go with them: the gallery of works, every uploaded picture
    in it included, and their photo (image_release.release_owner_images) -
    the attachment, and the downloaded file unless anything else uses it. An
    uploaded photo stays in the library.
    """
    person = db.get(models.Person, system_id)
    if person is None:
        raise HTTPException(status_code=404, detail=NOT_FOUND)
    require_visible_shared(db, admin, models.Person, system_id, NOT_FOUND)

    actual = (
        db.query(models.MediaCredit).filter_by(person_id=system_id).count()
        + db.query(models.CharacterCastingVoice).filter_by(person_id=system_id).count()
    )
    if actual != credits:
        raise HTTPException(
            status_code=409,
            detail=(
                f"This person now has {actual} credits, not {credits}. "
                "Reload and confirm again."
            ),
        )

    # Their gallery of works goes with them: its attachments name the person
    # without a foreign key, so nothing cascades to them.
    dropped = person_work_images.remove_all(db, system_id)
    released = release_owner_images(
        db, [(PERSON_OWNER, person.system_id, person.photo_file)], keep_uploads=True
    )
    log_deleted_record(db, person, "Person")
    db.delete(person)
    db.commit()
    for keys in dropped:
        image_library.delete_file(*keys)
    released.delete()

    return {"status": "success", "message": "Person deleted successfully."}


@router.post("/{system_id}/merge", summary="Merge Another Person Into This One")
def merge_person(
    system_id: UUID,
    payload: schemas.MergeRequest,
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_catalog),
):
    """
    Repoint every credit, voice and role from `source_id` onto this person,
    then delete the source. This - not delete - is the fix for a duplicate:
    deleting cascades the credits and voices away, so merging is the only way
    to keep them. Every column this person leaves blank is filled from the
    source's (`merge_fill`).
    """
    if system_id == payload.source_id:
        raise HTTPException(
            status_code=400, detail="Cannot merge a person into itself."
        )

    keep = db.get(models.Person, system_id)
    drop = db.get(models.Person, payload.source_id)
    if keep is None or drop is None:
        raise HTTPException(status_code=404, detail=NOT_FOUND)
    for person_id in (system_id, payload.source_id):
        require_visible_shared(db, admin, models.Person, person_id, NOT_FOUND)

    # media_id alone identifies the entry - it is globally unique across the
    # twelve media tables, which is what the supertable bought.
    held = {
        (c.media_id, c.role)
        for c in db.query(models.MediaCredit).filter_by(person_id=system_id).all()
    }
    moved = 0
    for credit in (
        db.query(models.MediaCredit).filter_by(person_id=payload.source_id).all()
    ):
        if (credit.media_id, credit.role) in held:
            db.delete(credit)
            continue
        credit.person_id = system_id
        moved += 1

    # A voice on a casting the survivor already voices would collide on
    # uq_casting_voice; the survivor's row stands for both.
    voiced = {
        v.casting_id
        for v in db.query(models.CharacterCastingVoice).filter_by(person_id=system_id)
    }
    for voice in (
        db.query(models.CharacterCastingVoice)
        .filter_by(person_id=payload.source_id)
        .all()
    ):
        if voice.casting_id in voiced:
            db.delete(voice)
            continue
        voice.person_id = system_id
        moved += 1

    for role_row in list(drop.roles):
        grant_role(db, keep, role_row.role, role_row.scope)

    # Club memberships follow the survivor too, in both directions.
    merge_memberships(db, system_id, payload.source_id)
    # And the studios they belong to.
    merge_affiliations(db, "person_id", system_id, payload.source_id)
    # And their content labels, as a union (merge_person_labels).
    merge_person_labels(db, system_id, payload.source_id)

    # And the gallery of works, after the survivor's own pictures.
    person_work_images.merge(db, system_id, payload.source_id)

    finish_merge(db, "staff", keep, drop)
    return {"status": "success", "credits_moved": moved}
