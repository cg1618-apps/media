"""
The Alias Review page's reads and its three actions.

Pending is not stored. A recorded source value (`source_value`) is pending on
its entry's type when no block covers the type and no mapped alias resolves
it into a field the type has (aliases.resolve_rows) - so mapping, blocking or
editing an alias anywhere changes what is pending at once, with nothing to
keep in step.

The three actions each take a value of one source and either preview what
they would change - for the confirm dialog - or do it:

  map         alias the value to existing options, add the recorded entries'
              types to each option's scope where it lacks them, and tag the
              recorded entries with the options;
  new option  create the option in a category (scoped to the recorded
              entries' types), then map to it;
  block       the value becomes nothing on some types: its tags an alias gave
              on entries of those types are removed, mapped aliases stop
              covering those types, and the block row covers them.

The rules are docs/systems/aliases.md.
"""

from collections import defaultdict
from dataclasses import dataclass
from typing import Iterable, Optional
from uuid import UUID

from sqlalchemy import func
from sqlalchemy.orm import Session, selectinload

from app import models
from app.services.domain.aliases import (
    add_alias_tags,
    alias_fields,
    alias_rule_errors,
    normalise,
    resolve_rows,
)
from app.services.rbac.gated_types import gated_types
from app.utils.media_resolver import MEDIA_TABLES, MEDIA_TYPE_KEYS
from app.utils.source_fields import (
    ALIAS_CATEGORIES,
    ALIAS_ROW_SOURCES,
    ALL_SOURCE,
    SOURCE_VALUE_KINDS,
    alias_categories_for_kind,
)


class AliasReviewError(ValueError):
    """A request the review page cannot carry out; the message says why."""


def ungated_types() -> tuple[str, ...]:
    """Every media type a source value can be recorded on, in key order."""
    gated = gated_types()
    return tuple(t for t in MEDIA_TYPE_KEYS if t not in gated)


def _check_source(source: str) -> None:
    if source not in ALIAS_ROW_SOURCES:
        raise AliasReviewError(
            f"Not an alias source: {source}. Expected any of: "
            + ", ".join(ALIAS_ROW_SOURCES)
        )


def _check_alias_rules(source: str, categories: Iterable[str], media_types: list[str]) -> None:
    """The option form's rule (aliases.alias_rule_errors): which sources and
    media types an alias of each category takes."""
    errors = [
        message
        for category in dict.fromkeys(categories)
        for message in alias_rule_errors(category, source, media_types)
    ]
    if errors:
        raise AliasReviewError(" ".join(errors))


def _rows_for(
    aliases: dict[tuple[str, str], list[models.SystemOptionAlias]], source: str, norm: str
) -> list[models.SystemOptionAlias]:
    """The alias rows resolve_rows chooses between for a value of `source`:
    its own and All's."""
    rows = list(aliases.get((source, norm), []))
    if source != ALL_SOURCE:
        rows += aliases.get((ALL_SOURCE, norm), [])
    return rows


def _check_kind(kind: str) -> None:
    if kind not in SOURCE_VALUE_KINDS:
        raise AliasReviewError(
            f"Not a source value kind: {kind}. Expected any of: "
            + ", ".join(SOURCE_VALUE_KINDS)
        )


def _check_types(media_types: Iterable[str], *, required: bool = False) -> list[str]:
    allowed = ungated_types()
    types = list(dict.fromkeys(media_types or ()))
    unknown = [t for t in types if t not in allowed]
    if unknown:
        raise AliasReviewError(
            "Not media types a source value is recorded on: " + ", ".join(unknown)
        )
    if required and not types:
        raise AliasReviewError("Choose at least one media type.")
    return sorted(types, key=allowed.index)


def _clean_value(value: str) -> str:
    value = (value or "").strip()
    if not value:
        raise AliasReviewError("The value is blank.")
    return value


def _aliases_by_value(
    db: Session, sources: Optional[Iterable[str]] = None
) -> dict[tuple[str, str], list[models.SystemOptionAlias]]:
    """Every alias row, keyed by (source, normalised value)."""
    query = db.query(models.SystemOptionAlias).options(
        selectinload(models.SystemOptionAlias.types),
        selectinload(models.SystemOptionAlias.option),
    )
    if sources is not None:
        query = query.filter(models.SystemOptionAlias.source.in_(list(sources)))
    out: dict[tuple[str, str], list] = defaultdict(list)
    for row in query:
        out[(row.source, normalise(row.value))].append(row)
    return out


def _value_rows(db: Session, source: str, value: str) -> list[models.SystemOptionAlias]:
    return _aliases_by_value(db, [source]).get((source, normalise(value)), [])


def _block_row(db: Session, source: str, value: str) -> Optional[models.SystemOptionAlias]:
    return next((r for r in _value_rows(db, source, value) if r.option_id is None), None)


def _covered(alias_types: list[str], types: Iterable[str]) -> list[str]:
    """Which of `types` a row with `alias_types` (empty = every type) covers."""
    return [t for t in types if not alias_types or t in alias_types]


def block_conflicts(
    db: Session, source: str, value: str, media_types: Iterable[str],
    *, ignore_alias_id: Optional[int] = None,
) -> list[str]:
    """
    The types a mapped alias of (source, value) limited to `media_types`
    (empty = every type) would share with the value's block - the 422 every
    alias write raises, because a value cannot be blocked and mapped on one
    type.
    """
    block = _block_row(db, source, value)
    if block is None or block.id == ignore_alias_id:
        return []
    wanted = list(media_types) or list(ungated_types())
    return _covered(block.media_types, wanted)


# ------------------------------------------------------------------ pending


@dataclass
class _Recorded:
    media_id: UUID
    media_type: str
    kind: str
    value: str
    last_seen_at: object


def _recorded(db: Session, source: Optional[str] = None, value: Optional[str] = None):
    query = db.query(
        models.SourceValue.media_id,
        models.SourceValue.media_type,
        models.SourceValue.source,
        models.SourceValue.kind,
        models.SourceValue.value,
        models.SourceValue.last_seen_at,
    )
    if source is not None:
        query = query.filter(models.SourceValue.source == source)
    if value is not None:
        query = query.filter(models.SourceValue.value_matches(value))
    gated = gated_types()
    if gated:
        query = query.filter(models.SourceValue.media_type.notin_(list(gated)))
    return query.all()


def pending_groups(db: Session) -> list[dict]:
    """
    Every pending value, one group per (source, kind, value ignoring case),
    with the entries it is pending on.

    A group lists the entries whose type the value is pending on - a value
    mapped on manga and recorded on both an anime and a manga lists only the
    anime. `spelling` is the most common recorded spelling; `last_seen_at`
    the latest fetch of any of them; `blocked_types` the types the value is
    already blocked on, which a Map must leave out. Ordered by source, kind,
    then most entries first.
    """
    aliases = _aliases_by_value(db)
    groups: dict[tuple[str, str, str], dict] = {}
    spellings: dict[tuple[str, str, str], dict[str, int]] = defaultdict(
        lambda: defaultdict(int)
    )
    resolved: dict[tuple[str, str, str, str], bool] = {}
    for media_id, media_type, source, kind, value, last_seen in _recorded(db):
        norm = normalise(value)
        pending_key = (source, kind, norm, media_type)
        if pending_key not in resolved:
            resolved[pending_key] = resolve_rows(
                _rows_for(aliases, source, norm), kind, media_type
            ).pending
        if not resolved[pending_key]:
            continue
        key = (source, kind, norm)
        group = groups.setdefault(
            key,
            {
                "source": source,
                "kind": kind,
                "key": norm,
                "entries": {},
                "last_seen_at": last_seen,
            },
        )
        group["entries"][media_id] = media_type
        if last_seen and (group["last_seen_at"] is None or last_seen > group["last_seen_at"]):
            group["last_seen_at"] = last_seen
        spellings[key][value] += 1

    names = _display_names(db, {mid for g in groups.values() for mid in g["entries"]})
    out = []
    for key, group in groups.items():
        spelling = max(sorted(spellings[key]), key=lambda s: spellings[key][s])
        entries = sorted(
            (
                {
                    "media_id": media_id,
                    "media_type": media_type,
                    "display_name": names.get(media_id),
                    "nav_path": _nav_path(media_type, media_id),
                }
                for media_id, media_type in group["entries"].items()
            ),
            key=lambda e: (e["media_type"], e["display_name"] or ""),
        )
        types = [t for t in ungated_types() if any(e["media_type"] == t for e in entries)]
        block = next(
            (r for r in aliases.get((key[0], key[2]), []) if r.option_id is None), None
        )
        blocked = (block.media_types or list(ungated_types())) if block else []
        out.append(
            {
                "source": group["source"],
                "kind": group["kind"],
                "value": spelling,
                "entry_count": len(entries),
                "last_seen_at": group["last_seen_at"],
                "media_types": types,
                "blocked_types": blocked,
                "entries": entries,
            }
        )
    out.sort(key=lambda g: (g["source"], g["kind"], -g["entry_count"], g["value"].lower()))
    return out


def pending_count(db: Session) -> int:
    """How many pending groups there are - the nav badge."""
    return len(pending_groups(db))


def _display_names(db: Session, media_ids: set) -> dict:
    if not media_ids:
        return {}
    return dict(
        db.query(models.Media.system_id, models.Media.display_name)
        .filter(models.Media.system_id.in_(list(media_ids)))
        .all()
    )


def _nav_path(media_type: str, media_id: UUID) -> Optional[str]:
    ref = MEDIA_TABLES.get(media_type)
    return f"{ref.nav_path}/{media_id}" if ref and ref.nav_path else None


# ------------------------------------------------------------------ map / new


def _options(db: Session, option_ids: Iterable[UUID]) -> list[models.SystemOption]:
    ids = list(dict.fromkeys(option_ids))
    if not ids:
        raise AliasReviewError("Choose at least one option.")
    rows = (
        db.query(models.SystemOption)
        .options(selectinload(models.SystemOption.scopes))
        .filter(models.SystemOption.system_id.in_(ids))
        .all()
    )
    found = {o.system_id: o for o in rows}
    missing = [str(i) for i in ids if i not in found]
    if missing:
        raise AliasReviewError("No such option: " + ", ".join(missing))
    return [found[i] for i in ids]


def _check_categories(kind: str, categories: Iterable[str]) -> None:
    allowed = alias_categories_for_kind(kind)
    wrong = sorted({c for c in categories if c not in allowed})
    if wrong:
        raise AliasReviewError(
            f"A {kind} value cannot land in {', '.join(wrong)}. "
            "Expected any of: " + ", ".join(allowed)
        )


def _targets(
    db: Session, source: str, kind: str, value: str, category: str, media_types: list[str]
) -> list[tuple[UUID, str, str]]:
    """
    The recorded entries an option of `category` would tag through an alias
    of (source, value) limited to `media_types`: (media_id, media_type,
    field) for every entry that recorded the value under a kind allowed into
    the category, whose type the alias covers and has a field for it. One
    per entry. `kind` is the kind being reviewed; the others are included
    because an alias, like a block, is not per kind.

    An All alias reaches the value as recorded by every source, except on an
    entry whose own source has a row of the value covering its type: that
    row, not the All alias, resolves it there (aliases.resolve_rows).
    """
    every_source = source == ALL_SOURCE
    own_rows = _aliases_by_value(db) if every_source else {}
    seen: dict[UUID, tuple[UUID, str, str]] = {}
    recorded = _recorded(db, None if every_source else source, value)
    for media_id, media_type, row_source, row_kind, row_value, _seen in recorded:
        if media_id in seen:
            continue
        if every_source and any(
            r.covers(media_type)
            for r in own_rows.get((row_source, normalise(row_value)), [])
        ):
            continue
        if category not in alias_categories_for_kind(row_kind):
            continue
        if media_types and media_type not in media_types:
            continue
        field = alias_fields(media_type).get(category)
        if field is None:
            continue
        seen[media_id] = (media_id, media_type, field)
    return list(seen.values())


def _tagged(db: Session, media_id: UUID, field: str, option_id: UUID) -> bool:
    return (
        db.query(models.MediaTag.system_id)
        .filter_by(media_id=media_id, field=field, option_id=option_id)
        .first()
        is not None
    )


def _upsert_mapped_alias(
    db: Session, option: models.SystemOption, source: str, value: str, media_types: list[str]
) -> models.SystemOptionAlias:
    """The option's alias for (source, value), created or widened: an
    existing row covering every type stays so, otherwise the types join."""
    existing = next(
        (r for r in _value_rows(db, source, value) if r.option_id == option.system_id),
        None,
    )
    if existing is None:
        alias = models.SystemOptionAlias(
            option_id=option.system_id, source=source, value=value
        )
        db.add(alias)
        db.flush()
        for media_type in media_types:
            db.add(models.SystemOptionAliasType(alias_id=alias.id, media_type=media_type))
        db.flush()
        db.refresh(alias)
        return alias
    have = existing.media_types
    if have and media_types:
        for media_type in media_types:
            if media_type not in have:
                db.add(
                    models.SystemOptionAliasType(alias_id=existing.id, media_type=media_type)
                )
    elif have:
        db.query(models.SystemOptionAliasType).filter_by(alias_id=existing.id).delete(
            synchronize_session=False
        )
    db.flush()
    db.refresh(existing)
    return existing


def _map(
    db: Session,
    source: str,
    kind: str,
    value: str,
    options: list[models.SystemOption],
    media_types: list[str],
    preview: bool,
) -> dict:
    conflicts = block_conflicts(db, source, value, media_types)
    if conflicts:
        raise AliasReviewError(
            f"'{value}' is blocked on {', '.join(conflicts)}. Unblock it there, "
            "or limit the alias to the other types."
        )

    scope_additions = []
    tag_plan: list[tuple[models.SystemOption, UUID, str]] = []
    entries: set[UUID] = set()
    for option in options:
        targets = _targets(db, source, kind, value, option.category, media_types)
        scopes = [s.scope for s in option.scopes]
        if scopes:
            missing = [t for t in ungated_types() if t not in scopes and any(
                mt == t for _id, mt, _f in targets
            )]
            if missing:
                scope_additions.append(
                    {
                        "option_id": option.system_id,
                        "category": option.category,
                        "value": option.value,
                        "media_types": missing,
                    }
                )
        for media_id, _media_type, field in targets:
            entries.add(media_id)
            if not _tagged(db, media_id, field, option.system_id):
                tag_plan.append((option, media_id, field))

    summary = {
        "source": source,
        "kind": kind,
        "value": value,
        "media_types": media_types,
        "options": [
            {"option_id": o.system_id, "category": o.category, "value": o.value}
            for o in options
        ],
        "scope_additions": scope_additions,
        "entries": len(entries),
        "tags_added": len(tag_plan),
        "tags_removed": 0,
        "alias_changes": [],
    }
    if preview:
        return summary

    for addition in scope_additions:
        for media_type in addition["media_types"]:
            db.add(
                models.SystemOptionScope(
                    option_id=addition["option_id"], scope=media_type
                )
            )
    db.flush()
    aliases = {
        option.system_id: _upsert_mapped_alias(db, option, source, value, media_types)
        for option in options
    }
    by_entry_field: dict[tuple[UUID, str], list] = defaultdict(list)
    for option, media_id, field in tag_plan:
        by_entry_field[(media_id, field)].append((option, aliases[option.system_id]))
    for (media_id, field), hits in by_entry_field.items():
        add_alias_tags(db, media_id, field, hits)
    db.flush()
    return summary


def map_value(
    db: Session,
    source: str,
    kind: str,
    value: str,
    option_ids: Iterable[UUID],
    media_types: Iterable[str] = (),
    preview: bool = False,
) -> dict:
    """Alias (source, value) to existing options; see the module docstring."""
    _check_source(source)
    _check_kind(kind)
    value = _clean_value(value)
    types = _check_types(media_types)
    options = _options(db, option_ids)
    _check_categories(kind, [o.category for o in options])
    _check_alias_rules(source, [o.category for o in options], types)
    return _map(db, source, kind, value, options, types, preview)


def new_option(
    db: Session,
    source: str,
    kind: str,
    value: str,
    category: str,
    option_value: str,
    media_types: Iterable[str] = (),
    preview: bool = False,
) -> dict:
    """
    Create `option_value` in `category`, scoped to the types of the recorded
    entries it would tag, then map (source, value) to it. A value the
    category already holds is refused: Map is the action for that.
    """
    _check_source(source)
    _check_kind(kind)
    value = _clean_value(value)
    option_value = _clean_value(option_value)
    types = _check_types(media_types)
    if category not in ALIAS_CATEGORIES:
        raise AliasReviewError(
            f"Category '{category}' does not carry aliases. Expected any of: "
            + ", ".join(ALIAS_CATEGORIES)
        )
    _check_categories(kind, [category])
    _check_alias_rules(source, [category], types)
    existing = (
        db.query(models.SystemOption)
        .filter(
            models.SystemOption.category == category,
            func.lower(func.btrim(models.SystemOption.value)) == normalise(option_value),
        )
        .first()
    )
    if existing is not None:
        raise AliasReviewError(
            f"{category} already holds '{existing.value}'. Map the value to it instead."
        )
    conflicts = block_conflicts(db, source, value, types)
    if conflicts:
        raise AliasReviewError(
            f"'{value}' is blocked on {', '.join(conflicts)}. Unblock it there, "
            "or limit the alias to the other types."
        )

    targets = _targets(db, source, kind, value, category, types)
    scopes = [t for t in ungated_types() if any(mt == t for _id, mt, _f in targets)]
    if preview:
        return {
            "source": source,
            "kind": kind,
            "value": value,
            "media_types": types,
            "options": [{"option_id": None, "category": category, "value": option_value}],
            "new_option_scopes": scopes,
            "scope_additions": [],
            "entries": len(targets),
            "tags_added": len(targets),
            "tags_removed": 0,
            "alias_changes": [],
        }

    option = models.SystemOption(category=category, value=option_value)
    db.add(option)
    db.flush()
    for scope in scopes:
        db.add(models.SystemOptionScope(option_id=option.system_id, scope=scope))
    db.flush()
    db.refresh(option)
    summary = _map(db, source, kind, value, [option], types, preview=False)
    summary["new_option_scopes"] = scopes
    return summary


# ------------------------------------------------------------------ block


def block_value(
    db: Session,
    source: str,
    value: str,
    media_types: Iterable[str],
    preview: bool = False,
) -> dict:
    """
    Block (source, value) on `media_types`: it resolves to nothing there,
    whatever kind it comes as.

    Cleanup comes first: every tag a mapped alias of the value gave
    (media_tag.alias_id) to an entry of a blocked type is removed - a tag set
    by hand never is, since it carries no alias. Then each mapped alias stops
    covering the blocked types: one covering every type is limited to every
    other type, one limited to some has the blocked ones taken off, and one
    left covering nothing is deleted. Last, the block row gains the types.
    """
    _check_source(source)
    value = _clean_value(value)
    types = _check_types(media_types, required=True)
    rows = _value_rows(db, source, value)
    mapped = [r for r in rows if r.option_id is not None]

    removable = []
    if mapped:
        removable = (
            db.query(models.MediaTag.system_id, models.MediaTag.media_id)
            .join(models.Media, models.Media.system_id == models.MediaTag.media_id)
            .filter(
                models.MediaTag.alias_id.in_([r.id for r in mapped]),
                models.Media.media_type.in_(types),
            )
            .all()
        )

    alias_changes = []
    for row in mapped:
        before = row.media_types
        covered = _covered(before, types)
        if not covered:
            continue
        after = [t for t in (before or ungated_types()) if t not in types]
        alias_changes.append(
            {
                "alias_id": row.id,
                "category": row.option.category,
                "option_value": row.option.value,
                "from_types": before,
                "to_types": after,
                "deleted": not after,
            }
        )

    summary = {
        "source": source,
        "value": value,
        "media_types": types,
        "entries": len({media_id for _id, media_id in removable}),
        "tags_added": 0,
        "tags_removed": len(removable),
        "scope_additions": [],
        "alias_changes": alias_changes,
    }
    if preview:
        return summary

    if removable:
        db.query(models.MediaTag).filter(
            models.MediaTag.system_id.in_([tag_id for tag_id, _m in removable])
        ).delete(synchronize_session=False)
    for change in alias_changes:
        alias_id = change["alias_id"]
        if change["deleted"]:
            db.query(models.SystemOptionAlias).filter_by(id=alias_id).delete(
                synchronize_session=False
            )
            continue
        db.query(models.SystemOptionAliasType).filter_by(alias_id=alias_id).delete(
            synchronize_session=False
        )
        for media_type in change["to_types"]:
            db.add(models.SystemOptionAliasType(alias_id=alias_id, media_type=media_type))
    db.flush()

    block = next((r for r in rows if r.option_id is None), None)
    if block is None:
        block = models.SystemOptionAlias(option_id=None, source=source, value=value)
        db.add(block)
        db.flush()
        have: list[str] = []
    else:
        have = block.media_types
    for media_type in types:
        if media_type not in have:
            db.add(models.SystemOptionAliasType(alias_id=block.id, media_type=media_type))
    db.flush()
    db.expire_all()
    return summary


def unblock_value(
    db: Session, source: str, value: str, media_types: Iterable[str]
) -> dict:
    """
    Take `media_types` off (source, value)'s block; the block row goes when
    no type is left. The value is pending again on those types wherever no
    alias maps it, and nothing is tagged until it is mapped.
    """
    _check_source(source)
    value = _clean_value(value)
    types = _check_types(media_types, required=True)
    block = _block_row(db, source, value)
    if block is None:
        raise AliasReviewError(f"'{value}' is not blocked for {source}.")
    left = [t for t in block.media_types if t not in types]
    if not left:
        db.query(models.SystemOptionAlias).filter_by(id=block.id).delete(
            synchronize_session=False
        )
    else:
        db.query(models.SystemOptionAliasType).filter(
            models.SystemOptionAliasType.alias_id == block.id,
            models.SystemOptionAliasType.media_type.in_(types),
        ).delete(synchronize_session=False)
    db.flush()
    db.expire_all()
    return {"source": source, "value": value, "media_types": left}


def blocked_rows(db: Session) -> list[dict]:
    """Every block: source, value and the types it covers, in value order."""
    rows = (
        db.query(models.SystemOptionAlias)
        .options(selectinload(models.SystemOptionAlias.types))
        .filter(models.SystemOptionAlias.option_id.is_(None))
        .all()
    )
    out = [
        {"id": r.id, "source": r.source, "value": r.value, "media_types": r.media_types}
        for r in rows
    ]
    out.sort(key=lambda r: (r["source"], r["value"].lower()))
    return out
