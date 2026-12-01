"""
Read-only endpoint for Tier 1 closed enums.

These are the values business logic branches on - "Not Yet Aired" makes Fill
skip mal_rating, "完結" gates the book volume checks - so they live in code and
are never editable rows. The endpoint exists so the frontend stops keeping a
second copy of each list; see docs/options.md for the canonical documentation.

/external-apis is the other read-only inventory served from here: which
external API writes which field, and whether it fills or replaces it. It is
admin-only and lives in app/services/integrations/catalog.py.
"""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.dependencies import get_db
from app.services.domain.order import ITEM_IMPORTANCE
from app.services.integrations.catalog import catalog_payload
from app.services.rbac.gated_types import (
    hidden_franchise_types,
    hidden_option_categories,
    hidden_person_roles,
    only_for,
    unseeable_gated_types,
)
from app.services.rbac.resolver import Viewer, get_viewer, require_manage_options
from app.utils import constants as c
from app.utils.character_roles import CHARACTER_ROLES
from app.utils.content_rating import CONTENT_RATING_LABELS, CONTENT_RATINGS
from app.utils.credit_roles import (
    COMMON_OPTION_CATEGORIES,
    OPTION_CATEGORIES,
    PERSON_ROLES,
    TAG_CATEGORIES,
)
from app.utils.media_resolver import MEDIA_TYPE_KEYS

router = APIRouter(prefix="/api/constants", tags=["Constants"])

# CHARACTER_ROLES is imported above, not defined here. It moved to
# app/utils/character_roles.py so that services/domain/casting.py could stop
# importing this router - that import closed a real cycle. The /api/constants
# payload below still publishes it, so nothing outward changed.


def _values(enum_cls) -> list[str]:
    return [member.value for member in enum_cls]


# Vocabularies that exist for gated types alone: {payload key: (values, the
# media types it serves)}. A key is left out of the payload entirely when
# every type it serves is gated and hidden from the viewer - the session is
# not told the types exist. hentai reuses h-comic's originality and
# usefulness, and h-game its usefulness, so those are served while any type
# they serve is seeable.
TYPE_ONLY_VOCABULARIES: dict[str, tuple[tuple[str, ...], tuple[str, ...]]] = {
    "h_comic_region": (c.H_COMIC_REGIONS, ("h-comic",)),
    "h_comic_originality": (c.H_COMIC_ORIGINALITY, ("h-comic", "hentai")),
    "h_comic_animation_status": (c.H_COMIC_ANIMATION_STATUSES, ("h-comic",)),
    "h_comic_usefulness": (c.H_COMIC_USEFULNESS, ("h-comic", "h-game", "hentai")),
    "hentai_source_material": (c.HENTAI_SOURCE_MATERIALS, ("hentai",)),
    "h_game_playstyle": (c.H_GAME_PLAYSTYLES, ("h-game",)),
    "h_game_language_availability": (c.H_GAME_LANGUAGE_AVAILABILITY, ("h-game",)),
    "h_game_audio_availability": (c.H_GAME_AUDIO_AVAILABILITY, ("h-game",)),
    "h_game_h_presentation": (c.H_GAME_H_PRESENTATIONS, ("h-game",)),
    "h_game_art_style": (c.H_GAME_ART_STYLES, ("h-game",)),
    "h_game_h_art_style": (c.H_GAME_H_ART_STYLES, ("h-game",)),
    "h_game_platform": (c.H_GAME_PLATFORMS, ("h-game",)),
}


def _without(values, hidden) -> list[str]:
    return [value for value in values if value not in hidden]


@router.get("", summary="Get All Closed Enums")
@router.get("/", include_in_schema=False)
def get_constants(
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(get_viewer),
) -> dict[str, list[str]]:
    """
    Every Tier 1 enum, keyed by snake_case field name.

    Viewer-scoped on one axis only: what exists solely for a gated type the
    viewer cannot see (gated_types.py) is left out - the type's own
    vocabularies, its media-type key, its franchise type, its person roles and
    its tag categories. Everything else is the same for every caller.
    """
    hidden = unseeable_gated_types(db, viewer)
    payload = _constants()
    payload["media_type"] = _without(payload["media_type"], hidden)
    payload["franchise_type"] = _without(
        payload["franchise_type"], hidden_franchise_types(hidden)
    )
    payload["person_role"] = _without(
        payload["person_role"], hidden_person_roles(hidden)
    )
    categories = hidden_option_categories(hidden)
    payload["option_categories"] = _without(payload["option_categories"], categories)
    payload["tag_categories"] = _without(payload["tag_categories"], categories)
    for key, (values, media_types) in TYPE_ONLY_VOCABULARIES.items():
        if not only_for(media_types, hidden):
            payload[key] = list(values)
    return payload


def _constants() -> dict[str, list[str]]:
    """The unscoped payload; get_constants narrows it per viewer."""
    return {
        "watching_status": _values(c.WatchStatus),
        "reading_status": _values(c.ReadStatus),
        "playing_status": _values(c.PlayStatus),
        "airing_status": _values(c.AiringStatus),
        # movies.release_status and anime_movies.release_status.
        "film_release_status": list(c.FILM_RELEASE_STATUSES),
        "anime_movie_release_type": list(c.ANIME_MOVIE_RELEASE_TYPES),
        # Served from the FRANCHISE_TYPES / ANIME_AIRING_TYPES tuples, not the
        # enum, because the frontend dropdown has diverged from the Enum
        # class. See the comment above those tuples in app/utils/constants.py
        # (Ruling R10) before "fixing" this back to _values(c.AnimeAiringType).
        "anime_airing_type": list(c.ANIME_AIRING_TYPES),
        "cartoon_airing_type": list(c.CARTOON_AIRING_TYPES),
        "tv_show_airing_type": list(c.TV_SHOW_AIRING_TYPES),
        # Served from the FRANCHISE_TYPES tuple, not the enum, because the
        # frontend dropdown has diverged from the Enum class. See the comment
        # above that tuple in app/utils/constants.py (Ruling R10) before
        # "fixing" this back to _values(c.FranchiseType).
        "franchise_type": list(c.FRANCHISE_TYPES),
        "franchise_expectation": list(c.FRANCHISE_EXPECTATIONS),
        "my_rating": list(c.MY_RATINGS),
        # Character gender, and the narrower person (seiyuu) one; NULL (not
        # set) is in neither list.
        "gender": list(c.GENDERS),
        "person_gender": list(c.PERSON_GENDERS),
        # A person's, studio's, publisher's and gallery picture's content
        # rating, ascending, and what each is shown as - the second list in
        # the first one's order, since a key here is one flat list.
        "content_rating": list(CONTENT_RATINGS),
        "content_rating_label": [CONTENT_RATING_LABELS[r] for r in CONTENT_RATINGS],
        "is_main": list(c.IS_MAIN),
        # Game and h-game's is_main reads its own vocabulary, not IS_MAIN.
        "game_is_main": list(c.GAME_IS_MAIN),
        # Anime's Original / Remake, a column beside its is_main.
        "anime_original_or_remake": list(c.ANIME_ORIGINAL_OR_REMAKE),
        "movie_type": list(c.MOVIE_TYPES),
        "tv_region": list(c.TV_REGIONS),
        "manga_region": list(c.MANGA_REGIONS),
        "book_region": list(c.BOOK_REGIONS),
        "book_type": list(c.BOOK_TYPES),
        "comic_type": list(c.COMIC_TYPES),
        "game_type": list(c.GAME_TYPES),
        "completion_level": list(c.COMPLETION_LEVELS),
        "game_completion_flag": list(c.GAME_COMPLETION_FLAGS),
        # games.all_achievements only: the completion flags plus "Fully".
        "game_achievement_flag": list(c.GAME_ACHIEVEMENT_FLAGS),
        "game_release_status": list(c.GAME_RELEASE_STATUSES),
        # The four game_copy vocabularies. Prefixed game_ where the column
        # name alone (storefront, ownership, acquisition) would say nothing
        # about which table it belongs to in one flat map.
        "game_storefront": list(c.GAME_STOREFRONTS),
        "game_ownership": list(c.GAME_OWNERSHIP_KINDS),
        "game_copy_format": list(c.GAME_COPY_FORMATS),
        "game_acquisition": list(c.GAME_ACQUISITION_KINDS),
        "manga_serialization_status": list(c.MANGA_SERIALIZATION_STATUSES),
        "book_serialization_status": list(c.BOOK_SERIALIZATION_STATUSES),
        "h_comic_serialization_status": list(c.H_COMIC_SERIALIZATION_STATUSES),
        "day_of_week": list(c.WEEKDAYS),
        "music_status": list(c.MUSIC_STATUSES),
        # The status of a whole song list (an anime's OPs, EDs, insert songs
        # or OST), as opposed to one song's music_status above.
        "music_type_status": list(c.MUSIC_TYPE_STATUSES),
        "order_importance": list(ITEM_IMPORTANCE),
        "character_role": list(CHARACTER_ROLES),
        # Two closed vocabularies the ADMIN forms need. person_role was
        # hand-duplicated in OptionsAddTab.jsx with nothing enforcing the
        # match; media_type is what the Options form's scope picker offers.
        # Both are derived, never literals - see app/utils/credit_roles.py
        # and app/utils/media_resolver.py.
        "person_role": list(PERSON_ROLES),
        # Which media types each role may be scoped to is NOT here: it is a
        # map of lists, and this endpoint's contract is one flat list per key.
        # It lives on GET /api/person/role-scopes instead.
        # Hyphenated media-type keys. Person-role scopes are drawn from this
        # same vocabulary now; before the role collapse they were the coarser
        # anime / non_anime split and the two had to be kept apart.
        "media_type": list(MEDIA_TYPE_KEYS),
        # Tier 2 CATEGORY NAMES, not their values: the vocabularies a tag
        # field reads, declared in TAG_FIELDS. Served because the Options
        # form otherwise derives its category list from the options already
        # stored, which cannot offer a category that has no values yet - the
        # state every new tag field starts in. The values themselves stay on
        # GET /api/options, where an admin edits them.
        "option_categories": list(OPTION_CATEGORIES),
        # The subset of the above that the admin pages group under "Tags".
        # Navigation only: both sub-tabs write the same system_option rows.
        "tag_categories": list(TAG_CATEGORIES),
        # The subset that is suggestion-only - the note sections' field and
        # music suggestions and the 待補充 note's common values - which the
        # admin pages group under "Common Options". Each also owns its
        # values' scope (COMMON_OPTION_SCOPES); none serves a gated type alone.
        "common_option_categories": list(COMMON_OPTION_CATEGORIES),
        # What a request is about, and where it stands. The request forms and
        # the inbox's status filter read these.
        "request_kind": list(c.REQUEST_KINDS),
        "request_status": list(c.REQUEST_STATUSES),
    }


@router.get("/external-apis", summary="Get External API Field Coverage")
def get_external_api_coverage(
    _admin=Depends(require_manage_options),
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(get_viewer),
) -> dict:
    """
    Which external API writes which field, and whether it fills or replaces it.

    Admin-only, unlike the enum endpoint above: it is an inventory of the
    integrations rather than a vocabulary any form needs, and it names the
    environment variable behind each service.

    Read-only by design - every rule it reports is a property of the code in
    app/services/domain/autofill.py, so there is nothing here an admin could
    edit that would change what a Fill run does.

    Viewer-scoped the way GET /api/constants is: a gated type the viewer
    cannot see has no row in `media`, so a catalogue editor in a narrower mode
    is not told the type exists (gated_types.py). The same goes for the
    services: a hidden type is dropped from every service's `feeds`, and a
    service that feeds hidden types only (DLsite) is dropped whole.
    """
    hidden = unseeable_gated_types(db, viewer)
    payload = catalog_payload()
    payload["media"] = [m for m in payload["media"] if m["key"] not in hidden]
    payload["services"] = [
        {**s, "feeds": [k for k in s["feeds"] if k not in hidden]}
        for s in payload["services"]
        if not s["feeds"] or any(k not in hidden for k in s["feeds"])
    ]
    return payload
