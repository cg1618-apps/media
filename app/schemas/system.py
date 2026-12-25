"""System-support schemas (options, config, seasonal, logs, deleted records)."""

import re
from datetime import date, datetime
from typing import Any, Dict, List, Optional, Union
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, computed_field, field_validator

MAX_FIELD_COUNT = 200
# A default is a starting point, not a data import: no multi-select or repeater
# field is usefully pre-seeded with more rows than an admin would type by hand,
# so cap list values well below the payload size limit.
MAX_LIST_LENGTH = 50
MAX_FIELD_KEY_LENGTH = 64
_FIELD_KEY_RE = re.compile(r"^[a-z0-9_]+$")
# A restricted-prefill variant is "all", or an h-comic region ("JP", "KR").
MAX_PREFILL_VARIANTS = 10
MAX_SOURCE_NAME_LENGTH = 100
_VARIANT_KEY_RE = re.compile(r"^[A-Za-z0-9_]+$")
# The currencies the exchange-rate table converts between: the three the
# game list prices are recorded in (price_original_us / _jp / _tw), and the
# three the Control Center's editor offers (FX_CURRENCIES in
# frontend/src/config/fieldOptions.js). A copy bought in any other currency
# keeps its own subtotal on /statistics and is left out of the converted
# totals, as a currency with no rate always is.
FX_CURRENCIES = ("USD", "TWD", "JPY")


def _check_field_key(key: str) -> None:
    """Rejects form-field keys that could not have come from a form factory."""
    if len(key) > MAX_FIELD_KEY_LENGTH:
        raise ValueError(f"Field key '{key[:20]}...' is too long.")
    if not _FIELD_KEY_RE.match(key):
        raise ValueError(f"Invalid field key '{key}'.")


class SystemOptionAliasIO(BaseModel):
    """
    What one external source calls a vocabulary value, and the media types
    the alias is limited to - none means every type.
    """

    source: str
    value: str
    media_types: list[str] = []

    @field_validator("value")
    @classmethod
    def _trimmed(cls, v: str) -> str:
        return v.strip()

    @field_validator("media_types")
    @classmethod
    def _known_types(cls, v: list[str]) -> list[str]:
        """Media type keys only, each once, in key order."""
        from app.utils.media_resolver import MEDIA_TYPE_KEYS

        unknown = [t for t in v if t not in MEDIA_TYPE_KEYS]
        if unknown:
            raise ValueError("Not media type keys: " + ", ".join(unknown))
        return [t for t in MEDIA_TYPE_KEYS if t in set(v)]


class SystemOptionBase(BaseModel):
    category: str
    value: str
    sort_order: int = 0
    remark: Optional[str] = None


class SystemOptionCreate(SystemOptionBase):
    # Media type keys (hyphenated) this value is offered in. Empty = everywhere.
    scopes: list[str] = []

    @field_validator("scopes")
    @classmethod
    def _known_scopes(cls, v: list[str]) -> list[str]:
        """
        Scopes are now the ONLY thing deciding where a value is offered
        (Ruling R27 removed the derive-on-save), so a typo here would hide a
        value from every dropdown with nothing to explain why. Validate, and
        drop duplicates while keeping the given order.
        """
        from app.utils.media_resolver import MEDIA_TYPE_KEYS

        unknown = [s for s in v if s not in MEDIA_TYPE_KEYS]
        if unknown:
            raise ValueError(
                "Not media type keys: "
                + ", ".join(unknown)
                + ". Expected any of: "
                + ", ".join(MEDIA_TYPE_KEYS)
            )
        return list(dict.fromkeys(v))

    # Roles this value may be used in. Empty = every usage.
    usages: list[str] = []

    @field_validator("usages")
    @classmethod
    def _known_usages(cls, v: list[str], info) -> list[str]:
        """
        Validate the category and each usage, and drop duplicates.

        The category is read from info.data exactly as _known_sources does:
        only USAGE_CATEGORIES may carry usages at all.
        """
        from app.utils.source_fields import OPTION_USAGES, USAGE_CATEGORIES

        category = (info.data or {}).get("category")
        if v and category is not None and category not in USAGE_CATEGORIES:
            raise ValueError(
                f"Category '{category}' does not carry usages. "
                "Expected any of: " + ", ".join(USAGE_CATEGORIES)
            )

        unknown = [u for u in v if u not in OPTION_USAGES]
        if unknown:
            raise ValueError(
                "Not usages: " + ", ".join(unknown)
                + ". Expected any of: " + ", ".join(OPTION_USAGES)
            )
        return list(dict.fromkeys(v))

    # What external sources call this value. Unlike scopes and usages, an
    # empty list is not "everything" - it just means nothing maps to it.
    aliases: list[SystemOptionAliasIO] = []

    @field_validator("aliases")
    @classmethod
    def _known_sources(cls, v: list[SystemOptionAliasIO], info) -> list[SystemOptionAliasIO]:
        """
        Validate the category and source, drop exact duplicate (source, value)
        pairs, and refuse two values of one source that differ only in case.

        The category check comes first because it is the wider rule: only the
        categories a pipeline actually reads may carry aliases at all. A row on
        any other category would sit in the table doing nothing forever, with
        nothing anywhere to say why - so opening one is a code change
        (ALIAS_CATEGORIES), not an admin action.

        A typo'd source is the mistake nothing downstream catches: the row
        saves happily and then never resolves, because Fill asks for the source
        by name. Deduping is not cosmetic either - the writes in
        routers/options.py insert these rows directly, so a repeated pair
        would trip uq_system_option_alias_normalised and 500 the whole save.
        That index ignores case and surrounding spaces; values arrive trimmed
        (SystemOptionAliasIO), so what is left to compare is case. An exact
        repeat is dropped, since keeping either copy keeps the same row; two
        spellings are refused, because which one to keep is the admin's call.

        `category` is read from info.data, which holds the fields validated
        before this one - it is declared on SystemOptionBase, so it is always
        there unless it failed its own validation, in which case the request is
        already rejected and this check is moot.
        """
        from app.services.domain.aliases import alias_rule_errors
        from app.utils.source_fields import ALIAS_CATEGORIES, ALIAS_ROW_SOURCES

        category = (info.data or {}).get("category")
        if v and category is not None and category not in ALIAS_CATEGORIES:
            raise ValueError(
                f"Category '{category}' does not carry aliases. "
                "Expected any of: " + ", ".join(ALIAS_CATEGORIES)
            )

        unknown = [a.source for a in v if a.source not in ALIAS_ROW_SOURCES]
        if unknown:
            raise ValueError(
                "Not alias sources: " + ", ".join(unknown)
                + ". Expected any of: " + ", ".join(ALIAS_ROW_SOURCES)
            )
        # Which sources and media types the category takes: the same rule
        # the review page's Map and New option apply.
        if category is not None:
            errors = [
                message
                for alias in v
                for message in alias_rule_errors(category, alias.source, alias.media_types)
            ]
            if errors:
                raise ValueError(" ".join(dict.fromkeys(errors)))
        kept: dict[tuple[str, str], str] = {}
        unique: list[SystemOptionAliasIO] = []
        for alias in v:
            key = (alias.source, alias.value.lower())
            if key not in kept:
                kept[key] = alias.value
                unique.append(alias)
            elif kept[key] != alias.value:
                raise ValueError(
                    f"Aliases '{kept[key]}' and '{alias.value}' for "
                    f"{alias.source} differ only in case. Keep one."
                )
        return unique


class OptionEntityRecord(BaseModel):
    """One entity record kind System Options lists under Internal Keys."""

    record: str
    table: str
    # The person role the row counts; None for a table of its own.
    role: Optional[str] = None
    scopes: list[str]
    count: int


class SystemOptionResponse(SystemOptionBase):
    system_id: UUID
    scopes: list[str] = []

    model_config = ConfigDict(from_attributes=True)

    @field_validator("scopes", mode="before")
    @classmethod
    def _flatten_scopes(cls, v):
        # ORM gives SystemOptionScope rows; the API contract is plain strings.
        if v and not isinstance(v[0], str):
            return [s.scope for s in v]
        return v

    usages: list[str] = []

    @field_validator("usages", mode="before")
    @classmethod
    def _flatten_usages(cls, v):
        # ORM gives SystemOptionUsage rows; the API contract is plain strings.
        if v and not isinstance(v[0], str):
            return [u.usage for u in v]
        return v

    aliases: list[SystemOptionAliasIO] = []

    @field_validator("aliases", mode="before")
    @classmethod
    def _flatten_aliases(cls, v):
        # ORM gives SystemOptionAlias rows; the contract is source/value
        # pairs with the types each is limited to.
        if v and not isinstance(v[0], (dict, SystemOptionAliasIO)):
            return [
                {"source": a.source, "value": a.value, "media_types": a.media_types}
                for a in v
            ]
        return v

    @computed_field
    @property
    def family(self) -> Optional[str]:
        """
        The Game Platform family a console belongs to - Nintendo for Switch -
        and None for a family and for every other vocabulary.

        Read from GAME_PLATFORMS, not stored: which family a console belongs
        to is code, edited nowhere. The platform picker reads it to add a
        console's family as it is picked, which replace_tags does on every
        write.
        """
        from app.utils.game_vocabulary import GAME_PLATFORM_FAMILIES, PLATFORM_CATEGORY

        if self.category != PLATFORM_CATEGORY:
            return None
        return GAME_PLATFORM_FAMILIES.get(self.value)

    @computed_field
    @property
    def move_targets(self) -> list[str]:
        """The categories POST /api/options/{id}/move takes for this value;
        empty for a category whose values do not move."""
        from app.utils.credit_roles import tag_move_targets

        return list(tag_move_targets(self.category))


class OptionMoveRequest(BaseModel):
    """Move a value, with its media entries, to another category; `preview`
    writes nothing."""

    category: str
    preview: bool = False


class OptionMoveResult(BaseModel):
    # What holds the value in the target category; on a preview of a move that
    # merges with nothing, the value being moved.
    option: SystemOptionResponse
    # The target category already held the value.
    merged: bool
    # Media entries outside the move keep the value in the old category.
    stays: bool
    entries: int
    entries_staying: int
    aliases_lost: list[SystemOptionAliasIO]



class SystemConfigResponse(BaseModel):
    config_key: str
    config_value: str

    model_config = ConfigDict(from_attributes=True)


class FxRatesBase(BaseModel):
    """
    The exchange rates the Statistics page converts game spend with.

    Hand-maintained, not fetched: a rate here is a number the owner typed on
    the day named by `as_of`, so the page prints that date beside every
    converted figure rather than implying the number is current.

    Stored as one JSON string in system_configs under the key 'fx_rates' -
    one key rather than one per currency, so `as_of` cannot drift out of
    sync with the numbers it describes.
    """

    # The currency every rate is expressed against. rates[base] must be 1.
    base: str
    # ISO date the rates were taken. Printed under the converted totals.
    as_of: str
    # currency code -> units of that currency per one unit of `base`.
    rates: Dict[str, float]

    @field_validator("base")
    @classmethod
    def _base_is_a_currency_code(cls, v: str) -> str:
        v = (v or "").strip().upper()
        if v not in FX_CURRENCIES:
            raise ValueError(f"base must be one of {', '.join(FX_CURRENCIES)}.")
        return v

    @field_validator("as_of")
    @classmethod
    def _as_of_is_an_iso_date(cls, v: str) -> str:
        v = (v or "").strip()
        try:
            date.fromisoformat(v)
        except ValueError:
            raise ValueError("as_of must be an ISO date (YYYY-MM-DD).") from None
        return v

    @field_validator("rates")
    @classmethod
    def _rates_are_positive_currency_codes(cls, v: Dict[str, float]) -> Dict[str, float]:
        if not v:
            raise ValueError("At least one rate is required.")
        cleaned = {}
        for code, rate in v.items():
            code = (code or "").strip().upper()
            if code not in FX_CURRENCIES:
                raise ValueError(
                    f"Invalid currency code '{code}': rates are kept for "
                    f"{', '.join(FX_CURRENCIES)} only."
                )
            # A zero or negative rate is not a slow-burning data-quality
            # problem, it is a division by zero in the converter.
            if rate is None or rate <= 0:
                raise ValueError(f"Rate for {code} must be greater than zero.")
            cleaned[code] = float(rate)
        return cleaned


class FxRatesUpdate(FxRatesBase):
    pass


class FxRatesResponse(BaseModel):
    """
    Read side. Every field is optional because 'not configured yet' is a
    normal state the page has to render: it falls back to per-currency
    subtotals and prints no converted total at all, rather than converting
    with a rate it does not have.
    """

    base: Optional[str] = None
    as_of: Optional[str] = None
    rates: Dict[str, float] = {}


class AnnouncementBase(BaseModel):
    """Dashboard announcement note, stored in system_configs as 'announcement:<title>'."""

    title: str
    body: str


class AnnouncementCreate(AnnouncementBase):
    pass


class AnnouncementUpdate(AnnouncementBase):
    """Update payload — original_title identifies the row, title may rename it."""

    original_title: str


class AnnouncementResponse(AnnouncementBase):
    pass


class FormDefaultsPayload(BaseModel):
    """Admin-configured Add/Modify form behavior for one media type.

    Stored in system_configs as 'form_defaults:<media_type>'. `defaults` is a
    SPARSE per-field override map — an absent key means "use the frontend's
    built-in factory value". `autofill` is null-or-complete: null means "use the
    built-in autofill field list", while [] genuinely means "copy nothing".
    `restricted_prefill` picks which of the type's fixed restricted source
    names a new entry starts with, per variant (`all`, or h-comic's region).
    null, or a variant absent from the map, means that variant's built-in
    prefill; [] genuinely means "prefill nothing". The names themselves live
    in frontend/src/lib/restrictedSources.js, which drops any it no longer has.

    Values mirror FRONTEND FORM-STATE types, not DB column types (numbers are
    stored as strings, multi-selects as string lists, repeater fields such as
    `sources` and game `copies` as lists of flat row objects). Field keys are
    validated for shape only — the authoritative key list lives in the JS form
    factories, and the frontend drops keys it does not recognize on read.
    """

    version: int = 1
    defaults: Dict[str, Any] = {}
    autofill: Optional[List[str]] = None
    restricted_prefill: Optional[Dict[str, List[str]]] = None

    @field_validator("defaults")
    @classmethod
    def _check_defaults(cls, v: Dict[str, Any]) -> Dict[str, Any]:
        if len(v) > MAX_FIELD_COUNT:
            raise ValueError(f"Cannot configure more than {MAX_FIELD_COUNT} fields.")
        for key, value in v.items():
            _check_field_key(key)
            if isinstance(value, list):
                # A list is one of two form-state shapes and never a blend of
                # them: a multi-select (all strings) or a repeater (all flat row
                # objects). Requiring the list to be uniform keeps the frontend
                # from having to guess which renderer a saved default belongs to.
                if len(value) > MAX_LIST_LENGTH:
                    raise ValueError(
                        f"List value for '{key}' cannot hold more than "
                        f"{MAX_LIST_LENGTH} items."
                    )
                if not (
                    all(isinstance(item, str) for item in value)
                    or all(isinstance(item, dict) for item in value)
                ):
                    raise ValueError(
                        f"List value for '{key}' must be all strings or all objects."
                    )
                for item in value:
                    if not isinstance(item, dict):
                        continue
                    # Repeater rows are one level deep — nesting would mean the
                    # value came from somewhere other than a form factory.
                    for row_key, row_value in item.items():
                        if not isinstance(row_key, str):
                            raise ValueError(
                                f"Object keys in '{key}' must be strings."
                            )
                        if not isinstance(
                            row_value, (str, int, float, bool)
                        ) and row_value is not None:
                            raise ValueError(
                                f"Value for '{row_key}' in '{key}' must be a scalar."
                            )
            elif not isinstance(value, (str, int, float, bool)) and value is not None:
                raise ValueError(f"Unsupported value type for field '{key}'.")
        return v

    @field_validator("autofill")
    @classmethod
    def _check_autofill(cls, v: Optional[List[str]]) -> Optional[List[str]]:
        if v is None:
            return v
        if len(v) > MAX_FIELD_COUNT:
            raise ValueError(f"Cannot autofill more than {MAX_FIELD_COUNT} fields.")
        for key in v:
            _check_field_key(key)
        return v

    @field_validator("restricted_prefill")
    @classmethod
    def _check_restricted_prefill(
        cls, v: Optional[Dict[str, List[str]]]
    ) -> Optional[Dict[str, List[str]]]:
        if v is None:
            return v
        if len(v) > MAX_PREFILL_VARIANTS:
            raise ValueError(
                f"Cannot configure more than {MAX_PREFILL_VARIANTS} prefill variants."
            )
        for key, names in v.items():
            if len(key) > MAX_FIELD_KEY_LENGTH or not _VARIANT_KEY_RE.match(key):
                raise ValueError(f"Invalid prefill variant '{key[:20]}'.")
            if len(names) > MAX_LIST_LENGTH:
                raise ValueError(
                    f"Prefill for '{key}' cannot hold more than {MAX_LIST_LENGTH} names."
                )
            if any(len(name) > MAX_SOURCE_NAME_LENGTH for name in names):
                raise ValueError(f"A prefill name for '{key}' is too long.")
        return v


class FormDefaultsResponse(FormDefaultsPayload):
    media_type: str


# Random picker defaults. A filter key is a FilterDef `key` from the frontend
# (camelCase, e.g. "airingType"), a value either the chips switched on or a
# boolean toggle. Options are spelled by the frontend's vocabularies and
# derived lists, so they are checked for size only.
MAX_PICKER_FILTERS = 50
MAX_PICKER_VALUES = 100
MAX_PICKER_VALUE_LENGTH = 100
_PICKER_KEY_RE = re.compile(r"^[A-Za-z0-9_]{1,64}$")


class RandomPickerDefaultsPayload(BaseModel):
    """The filters one random picker mode opens with.

    Stored in system_configs as 'random_picker_defaults:<mode>'. `filters` is
    SPARSE: a filter absent from the map opens empty. The authoritative key
    list is each mode's FilterDefs in frontend/src/lib/randomPicker.js, and
    the frontend drops any key or chip it no longer has on read.

    `weighted` says whether the mode draws by the weights in
    frontend/src/lib/pickerWeights.js or evenly. It defaults to on, so a row
    that never saved it opens weighted.
    """

    version: int = 1
    filters: Dict[str, Union[bool, List[str]]] = {}
    weighted: bool = True

    @field_validator("filters")
    @classmethod
    def _check_filters(
        cls, v: Dict[str, Union[bool, List[str]]]
    ) -> Dict[str, Union[bool, List[str]]]:
        if len(v) > MAX_PICKER_FILTERS:
            raise ValueError(f"Cannot configure more than {MAX_PICKER_FILTERS} filters.")
        for key, value in v.items():
            if not _PICKER_KEY_RE.match(key):
                raise ValueError(f"Invalid filter key '{key[:20]}'.")
            if isinstance(value, list):
                if len(value) > MAX_PICKER_VALUES:
                    raise ValueError(f"Filter '{key}' has too many values.")
                if any(len(item) > MAX_PICKER_VALUE_LENGTH for item in value):
                    raise ValueError(f"Filter '{key}' has a value that is too long.")
        return v


class RandomPickerDefaultsResponse(RandomPickerDefaultsPayload):
    mode: str


class SeasonalBase(BaseModel):
    seasonal: str
    my_rating: Optional[str] = None
    entry_planned: int = 0
    entry_completed: int = 0
    entry_watching: int = 0
    entry_dropped: int = 0


class SeasonalResponse(SeasonalBase):
    model_config = ConfigDict(from_attributes=True)


class SeasonalUpdate(BaseModel):
    my_rating: Optional[str] = None


class CurrentSeasonUpdate(BaseModel):
    """
    The body of POST /api/system/config/current_season: "<CODE> <YEAR>", a
    season code (WIN, SPR, SUM, FAL) and a 4-digit year, e.g. "FAL 2026".
    Anything else is a 422.
    """

    current_season: str = Field(pattern=r"^(WIN|SPR|SUM|FAL) [0-9]{4}$")



class DataControlLogResponse(BaseModel):
    id: int
    # The batch run this operation ran under; None for a run of its own.
    parent_id: Optional[int] = None
    action_main: str
    action_specific: str
    type: str
    status: str
    rows_added: int
    rows_updated: int
    rows_deleted: int
    rows_failed: int = 0
    error_message: Optional[str] = None
    details_json: Optional[str] = None
    # When the operation began; None on rows that never recorded it.
    started_at: Optional[datetime] = None
    timestamp: datetime
    # How many operations this run ran; 0 for a single operation.
    child_count: int = 0

    model_config = ConfigDict(from_attributes=True)


class DataControlLogDetailResponse(DataControlLogResponse):
    """One log entry with the operations it ran, oldest first."""

    children: List[DataControlLogResponse] = []


class DeletedRecordResponse(BaseModel):
    id: int
    type: str
    name_cn: Optional[str] = None
    name_en: Optional[str] = None
    franchise_cn: Optional[str] = None
    franchise_type: Optional[str] = None
    series_cn: Optional[str] = None
    category: Optional[str] = None
    timestamp: datetime

    model_config = ConfigDict(from_attributes=True)


class RecentChangeResponse(BaseModel):
    """One add or edit on Data History: a media entry, group or entity."""

    change: str  # "Added" or "Edited"
    type: str  # "Anime", "Franchise", "Person", ...
    route: str  # the detail page's URL segment: "tv-show", "person", ...
    public_id: Optional[int] = None
    name_cn: Optional[str] = None
    name_en: Optional[str] = None
    timestamp: datetime


class SeasonCount(BaseModel):
    """One season in the catalogue and how many visible anime aired in it."""

    season: str
    entry_count: int


class TypeCount(BaseModel):
    """One media type: its visible entries, and the distinct franchises
    holding at least one of them."""

    media_type: str
    entry_count: int
    franchise_count: int


class ScoreBucketCount(BaseModel):
    """Visible entries of one media type whose score falls in one bucket.
    `bucket` is the lower bound: 8 is 8.0-8.99 on MAL, 80 is 80-89 on AniList."""

    media_type: str
    bucket: int
    entry_count: int


class ScoreDistributions(BaseModel):
    mal: List[ScoreBucketCount]
    anilist: List[ScoreBucketCount]
    imdb: List[ScoreBucketCount]
    metacritic: List[ScoreBucketCount]


class CatalogueStatistics(BaseModel):
    """GET /api/statistics/catalogue. Every count is over what the viewer may
    see; a media type with no visible entry is absent from `by_type`."""

    by_type: List[TypeCount]
    by_season: List[SeasonCount]
    scores: ScoreDistributions


class DashboardSummary(BaseModel):
    """GET /api/dashboard/summary: what waits for whoever handles it."""

    pending_registrations: int
    open_requests: int


class RecentEntry(BaseModel):
    """One recently added entry, as much as a dashboard card needs: what it
    is, where it lives (`/<media_type>/<public_id>`) and its cover."""

    system_id: UUID
    media_type: str
    public_id: int
    display_name: str
    cover_image_file: Optional[str] = None
    cover_image_focus: Optional[str] = None
    created_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)
