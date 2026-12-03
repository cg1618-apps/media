"""
Source values: what an external source said about an entry, and what the
vocabulary makes of it.

Every fetch of a non-gated entry hands its source's genres, themes, modes and
platforms to `record_source_values`. Each value is

  1. recorded against the entry (`source_value`), first seen / last seen;
  2. resolved through `system_option_alias` (`resolve_source_value`) - for the
     entry's own media type, ignoring case and surrounding spaces;
  3. tagged into the entry's field for each option it resolves to.

A value that resolves to nothing and is not blocked is PENDING: no option is
created and nothing is tagged. It waits on the Alias Review page
(app/services/domain/alias_review.py), which is a view over the recorded rows.

The gated types record nothing and are tagged with nothing: their
vocabularies are hand-entered. The rules are docs/systems/aliases.md.
"""

import logging
from dataclasses import dataclass, field
from typing import Iterable, Optional
from uuid import UUID

from sqlalchemy.orm import Session, selectinload

from app import models
from app.database import get_taipei_now
from app.services.domain.credits import replace_tags, tag_values
from app.services.rbac.gated_types import gated_types
from app.utils.credit_roles import TAG_FIELDS
from app.utils.media_resolver import MEDIA_TYPE_KEYS
from app.utils.source_fields import (
    ALIAS_CATEGORIES,
    ALIAS_CATEGORY_SOURCES,
    ALL_SOURCE,
    alias_categories_for_kind,
)

logger = logging.getLogger(__name__)


def normalise(value: str) -> str:
    """The key two spellings of one value share: trimmed and lower-cased,
    as lower(btrim(value)) compares them in the database."""
    return (value or "").strip().lower()


def alias_fields(media_type: str) -> dict[str, str]:
    """{alias category: tag field} for the fields `media_type` carries.

    Only the alias categories, and at most one field each: no category in
    ALIAS_CATEGORIES backs two fields of one type, so the mapping is exact.
    """
    out: dict[str, str] = {}
    for spec in TAG_FIELDS.values():
        if spec.category in ALIAS_CATEGORIES and media_type in spec.media_types:
            out.setdefault(spec.category, spec.key)
    return out


def alias_media_types(category: str) -> tuple[str, ...]:
    """
    The media types an alias of `category` may be limited to: every ungated
    type with a field of that category, in key order. Genre Main and Genre
    Sub are on every ungated type but game, Label on all of them, and the
    four game categories on game alone - so a game category's alias has no
    type to choose.
    """
    gated = gated_types()
    return tuple(
        t
        for t in MEDIA_TYPE_KEYS
        if t not in gated
        and any(
            spec.category == category and t in spec.media_types
            for spec in TAG_FIELDS.values()
        )
    )


def alias_rule_errors(category: str, source: str, media_types) -> list[str]:
    """
    Why an alias of `source` limited to `media_types` may not sit on an
    option of `category` - empty when it may. The sources each category
    takes are ALIAS_CATEGORY_SOURCES; the types it may be limited to are
    alias_media_types (none is always allowed: every type the category is
    on). Every alias write - the option form and the review page - asks this
    and answers a refusal with a 422.
    """
    errors = []
    sources = ALIAS_CATEGORY_SOURCES.get(category)
    if sources is not None and source not in sources:
        errors.append(
            f"{category} aliases take the sources {', '.join(sources)}; not {source}."
        )
    allowed = alias_media_types(category)
    wrong = [t for t in media_types or () if t not in allowed]
    if wrong:
        errors.append(
            f"{category} aliases cover only {', '.join(allowed)}; not {', '.join(wrong)}."
        )
    return errors


def records_source_values(media_type: str) -> bool:
    """Whether an entry of this type has its source values recorded at all:
    every type but the gated ones."""
    return media_type not in gated_types()


@dataclass
class Resolution:
    """What one source value becomes on one media type.

    `blocked` - a block covers the type, so it becomes nothing on purpose.
    `hits` - (option, alias) pairs, in picker order; empty and not blocked is
    pending.
    """

    blocked: bool = False
    hits: list[tuple[models.SystemOption, models.SystemOptionAlias]] = field(
        default_factory=list
    )

    @property
    def pending(self) -> bool:
        return not self.blocked and not self.hits


def aliases_named(
    db: Session, source: str, value: str
) -> list[models.SystemOptionAlias]:
    """Every alias row of `source` or of All naming `value`, mapped and
    blocked - what resolve_rows chooses between."""
    return (
        db.query(models.SystemOptionAlias)
        .options(
            selectinload(models.SystemOptionAlias.types),
            selectinload(models.SystemOptionAlias.option),
        )
        .filter(
            models.SystemOptionAlias.source.in_((source, ALL_SOURCE)),
            models.SystemOptionAlias.value_matches(value),
        )
        .all()
    )


def resolve_rows(
    rows: Iterable[models.SystemOptionAlias], kind: str, media_type: str
) -> Resolution:
    """
    Resolve one value from the alias rows that name it - its source's and
    All's - the pure half of resolve_source_value, so the review page can
    resolve many values from one query.

    The source's own rows come first: when any of them - mapped or a block -
    covers the type, they are the whole answer, and the All rows are not
    read. Only where the source has no row for the type do the All rows
    apply. Of the rows that apply, a block wins outright. Otherwise every
    mapped row contributes its option, kept only when the option's
    category is one this kind may land in (a mode only in Game Mode, a
    platform only in Game Platform, a genre or theme in any other alias
    category) and one the type has a field for.
    """
    rows = [r for r in rows if r.covers(media_type)]
    own = [r for r in rows if r.source != ALL_SOURCE]
    rows = own or rows
    if any(r.option_id is None for r in rows):
        return Resolution(blocked=True)
    allowed = set(alias_categories_for_kind(kind))
    fields = alias_fields(media_type)
    hits = [
        (r.option, r)
        for r in rows
        if r.option is not None
        and r.option.category in allowed
        and r.option.category in fields
    ]
    hits.sort(key=lambda h: (h[0].category, h[0].sort_order or 0, h[0].value))
    return Resolution(hits=hits)


def resolve_source_value(
    db: Session, source: str, kind: str, value: str, media_type: str
) -> Resolution:
    """What `source`'s `value` of `kind` becomes on an entry of `media_type`."""
    return resolve_rows(aliases_named(db, source, value), kind, media_type)


def _upsert_source_value(
    db: Session, media_id: UUID, media_type: str, source: str, kind: str, value: str, now
) -> None:
    row = (
        db.query(models.SourceValue)
        .filter(
            models.SourceValue.media_id == media_id,
            models.SourceValue.source == source,
            models.SourceValue.kind == kind,
            models.SourceValue.value_matches(value),
        )
        .one_or_none()
    )
    if row is None:
        db.add(
            models.SourceValue(
                media_id=media_id,
                media_type=media_type,
                source=source,
                kind=kind,
                value=value,
                first_seen_at=now,
                last_seen_at=now,
            )
        )
    else:
        row.last_seen_at = now
        row.media_type = media_type


def add_alias_tags(
    db: Session,
    media_id: UUID,
    field_key: str,
    hits: list[tuple[models.SystemOption, models.SystemOptionAlias]],
) -> int:
    """
    Add each hit's option to the entry's field, after what it already holds,
    recording the alias that gave it. Never removes a tag, and never changes
    the provenance of one the field already holds. Returns how many tags were
    added.
    """
    current = tag_values(db, media_id, field_key)
    held = {normalise(v) for v in current}
    values = list(current)
    alias_ids: dict[UUID, int] = {}
    added = 0
    for option, alias in hits:
        if normalise(option.value) in held:
            continue
        held.add(normalise(option.value))
        values.append(option.value)
        alias_ids[option.system_id] = alias.id
        added += 1
    if added:
        replace_tags(db, media_id, field_key, values, alias_ids=alias_ids)
    return added


def record_source_values(
    db: Optional[Session],
    entry,
    media_type: str,
    source: str,
    values_by_kind: dict[str, Optional[Iterable[str]]],
    *,
    additive: bool,
) -> None:
    """
    Record what `source` returned for one entry, and tag what it resolves to.

    `values_by_kind` is {kind: [value, ...]} - "genre", "theme", "mode",
    "platform". Blank values are skipped, and two spellings of one value
    within a kind are one.

    `additive` is the tagging rule. False is Fill's: a field the entry
    already holds any tag in is left alone, and a blank one takes every
    option the fetch resolved into it. True is Replace's (the bulk Replace,
    the Autofill button, the Add page's save and Save & Replace): each
    resolved option is added to the field beside what it holds, and nothing
    is removed. Blankness is read before this fetch writes anything, so a
    genre and a theme resolving into one blank field both land in Fill.

    A gated entry records nothing and is tagged with nothing. No session
    (the pure mapping tests call the autofills without one) does nothing.
    """
    if db is None or not records_source_values(media_type):
        return
    media_id = entry.system_id
    now = get_taipei_now()
    fields = alias_fields(media_type)
    targets: dict[str, list] = {}
    pending: list[str] = []

    for kind, values in values_by_kind.items():
        seen: set[str] = set()
        for raw in values or ():
            value = (raw or "").strip()
            if not value or normalise(value) in seen:
                continue
            seen.add(normalise(value))
            _upsert_source_value(db, media_id, media_type, source, kind, value, now)
            resolution = resolve_source_value(db, source, kind, value, media_type)
            if resolution.pending:
                pending.append(f"{kind} '{value}'")
            for option, alias in resolution.hits:
                targets.setdefault(fields[option.category], []).append((option, alias))
    db.flush()

    blank = {
        key: not tag_values(db, media_id, key) for key in targets
    }
    for key, hits in targets.items():
        if not additive and not blank[key]:
            continue
        add_alias_tags(db, media_id, key, hits)

    if pending:
        logger.info(
            "%s values pending review for %s %s: %s",
            source, media_type, media_id, ", ".join(pending),
        )


def has_source_values(db: Session, media_id: UUID, source: str) -> bool:
    """Whether any value of `source` has been recorded for the entry - what
    makes Fill fetch an entry whose columns are otherwise complete, so the
    first Fill after the rework records every linked entry once."""
    return (
        db.query(models.SourceValue.id)
        .filter(
            models.SourceValue.media_id == media_id,
            models.SourceValue.source == source,
        )
        .first()
        is not None
    )


def sync_option_aliases(db: Session, option_id: UUID, aliases) -> None:
    """
    Make an option's mapped aliases exactly `aliases` (SystemOptionAliasIO:
    source, value, media_types), keeping the rows that stay.

    A row whose (source, value ignoring case) is still listed keeps its id -
    and with it every tag it gave (media_tag.alias_id) - and takes the new
    spelling and types; a row no longer listed is deleted, which turns its
    tags into ones that read as set by hand; a new pair is inserted. A
    delete-and-reinsert would have cost every tag its provenance on every
    save of the option.
    """
    existing = {
        (row.source, normalise(row.value)): row
        for row in db.query(models.SystemOptionAlias)
        .options(selectinload(models.SystemOptionAlias.types))
        .filter_by(option_id=option_id)
    }
    wanted = {(a.source, normalise(a.value)): a for a in aliases}
    for key, row in existing.items():
        if key not in wanted:
            db.delete(row)
    db.flush()
    for key, alias in wanted.items():
        row = existing.get(key)
        if row is None:
            row = models.SystemOptionAlias(
                option_id=option_id, source=alias.source, value=alias.value
            )
            db.add(row)
            db.flush()
        else:
            row.value = alias.value
            db.query(models.SystemOptionAliasType).filter_by(alias_id=row.id).delete(
                synchronize_session=False
            )
        for media_type in alias.media_types:
            db.add(models.SystemOptionAliasType(alias_id=row.id, media_type=media_type))
    db.flush()


def alias_conflicts(db: Session, aliases) -> list[str]:
    """
    One message per alias that would be mapped on a type its value is
    blocked on - the 422 the option form raises, since a value cannot be
    blocked and mapped on one type.
    """
    from app.services.domain.alias_review import block_conflicts

    messages = []
    for alias in aliases:
        types = block_conflicts(db, alias.source, alias.value, alias.media_types)
        if types:
            messages.append(
                f"{alias.source} '{alias.value}' is blocked on {', '.join(types)}"
            )
    return messages


def replace_alias_types(db: Session, alias_id: int, media_types) -> None:
    """Make an alias row's types exactly `media_types` (none = every type),
    keeping only media type keys - Pull's write for the media_types cell."""
    from app.utils.media_resolver import MEDIA_TYPE_KEYS

    db.query(models.SystemOptionAliasType).filter_by(alias_id=alias_id).delete(
        synchronize_session=False
    )
    for media_type in dict.fromkeys(media_types or ()):
        if media_type in MEDIA_TYPE_KEYS:
            db.add(models.SystemOptionAliasType(alias_id=alias_id, media_type=media_type))
    db.flush()
