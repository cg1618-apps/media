"""
Moving a tag value to another category, with the media entries tagged with it.

A value moves between the categories of one group (TAG_MOVE_GROUPS in
app/utils/credit_roles.py) and never across two. The media entries whose type
carries BOTH fields are the ones a move is about - `move_types` - and their
`media_tag` rows go from the old field to the new.

Label is the only category in two groups, so it is the only one where a type
can be outside the move: a value on games and anime moved to Genre Main moves
on the anime and STAYS in Label for the games. Then the old option is kept,
narrowed to the types left on it, and a new one is made in the target.

Where the target category already holds the value, ignoring case and
surrounding spaces, the two merge into the one that is there.

Aliases follow the value (see `_plan_aliases`): one the target category does
not take, by its source or its types, is lost, and the preview lists it.

The rules are docs/systems/credits-and-tags/moving-values.md.
"""

from dataclasses import dataclass, field
from typing import Iterable, Optional

from fastapi import HTTPException
from sqlalchemy.orm import Session, selectinload

from app import models
from app.services.domain.alias_review import block_conflicts
from app.services.domain.aliases import (
    alias_media_types,
    normalise,
    replace_alias_types,
)
from app.services.domain.label_tags import LABEL_CATEGORY, LABEL_FOR_TAG
from app.utils.credit_roles import TAG_FIELD_FOR_CATEGORY, TAG_FIELDS, tag_move_targets
from app.utils.media_resolver import MEDIA_TYPE_KEYS
from app.utils.source_fields import ALIAS_CATEGORY_SOURCES, ALL_SOURCE

# The three Label tags kept in step with a content label: moving one would
# change who can see the media entries that carry it.
_LABEL_TAGS = {normalise(tag) for tag in LABEL_FOR_TAG}


def _in_key_order(types: Iterable[str]) -> list[str]:
    types = set(types)
    return [t for t in MEDIA_TYPE_KEYS if t in types]


def _category_types(category: str) -> tuple[str, ...]:
    return TAG_FIELDS[TAG_FIELD_FOR_CATEGORY[category]].media_types


def move_types(source: str, target: str) -> tuple[str, ...]:
    """The media types that carry both categories' fields."""
    carried = set(_category_types(target))
    return tuple(t for t in _category_types(source) if t in carried)


@dataclass
class _AliasPlan:
    """What becomes of one alias: `moves_as` is its source in the target
    category (None = it does not go there) and `move_types` what it covers
    there; `stay_types` is what it keeps covering on the old option (None = it
    does not stay)."""

    row: models.SystemOptionAlias
    moves_as: Optional[str] = None
    move_types: list[str] = field(default_factory=list)
    stay_types: Optional[list[str]] = None

    @property
    def lost(self) -> bool:
        return self.moves_as is None and self.stay_types is None


def _alias_types_out(category: str, types: Iterable[str]) -> list[str]:
    """`types` as an alias of `category` stores them: none when they are every
    type the category has."""
    types = set(types)
    return [] if types >= set(alias_media_types(category)) else _in_key_order(types)


def _staying_sources(source_category: str, moving: tuple[str, ...]) -> set[str]:
    """The sources that can still reach the types a split leaves behind: All,
    and those of the categories serving none of the moving types."""
    out = {ALL_SOURCE}
    for category, sources in ALIAS_CATEGORY_SOURCES.items():
        if category != source_category and not set(alias_media_types(category)) & set(moving):
            out.update(sources)
    return out


def _plan_aliases(
    db: Session, option: models.SystemOption, target: str, moving: tuple[str, ...], stays: bool
) -> list[_AliasPlan]:
    """
    Each alias of the option, and where it goes.

    An alias goes to the target for the moving types it covers, when the
    target takes its source. An All alias moved to a category that takes one
    source alone (the game ones, IGDB's) becomes an alias of that source,
    which is all it could ever match there - unless that source blocks the
    value.
    """
    taken = ALIAS_CATEGORY_SOURCES.get(target, ())
    staying = _staying_sources(option.category, moving) if stays else set()
    rows = (
        db.query(models.SystemOptionAlias)
        .options(selectinload(models.SystemOptionAlias.types))
        .filter_by(option_id=option.system_id)
        .order_by(models.SystemOptionAlias.id)
        .all()
    )
    plans = []
    for row in rows:
        plan = _AliasPlan(row=row)
        covered = set(row.media_types or alias_media_types(option.category))
        going = covered & set(moving)
        source = row.source
        if source == ALL_SOURCE and source not in taken and len(taken) == 1:
            source = taken[0]
            if block_conflicts(db, source, row.value, _in_key_order(going)):
                source = None
        if going and source in taken:
            plan.moves_as = source
            plan.move_types = _alias_types_out(target, going)
        left = covered - set(moving)
        if left and row.source in staying:
            plan.stay_types = _alias_types_out(option.category, left)
        plans.append(plan)
    # The ones that keep their source first, so one an All alias turns into
    # joins it rather than taking its place.
    return sorted(plans, key=lambda p: p.moves_as != p.row.source)


def _set_scopes(db: Session, option_id, scopes: Iterable[str]) -> None:
    db.query(models.SystemOptionScope).filter_by(option_id=option_id).delete(
        synchronize_session=False
    )
    for scope in _in_key_order(scopes):
        db.add(models.SystemOptionScope(option_id=option_id, scope=scope))
    db.flush()


def _scopes(db: Session, option_id) -> set[str]:
    return {
        scope
        for (scope,) in db.query(models.SystemOptionScope.scope).filter_by(option_id=option_id)
    }


def _apply_aliases(db: Session, plans: list[_AliasPlan], target_id, in_place: bool) -> dict:
    """Carry `plans` out. Returns {old alias id: new alias id} for the tags."""
    held = {}
    if not in_place:
        held = {
            (row.source, normalise(row.value)): row
            for row in db.query(models.SystemOptionAlias).filter_by(option_id=target_id)
        }
    remap: dict[int, Optional[int]] = {}
    for plan in plans:
        row = plan.row
        reused = False
        remap[row.id] = None
        if plan.moves_as is not None:
            key = (plan.moves_as, normalise(row.value))
            existing = held.get(key)
            if existing is not None:
                # Either covering every type makes the joined one do.
                if existing.media_types and plan.move_types:
                    joined = set(existing.media_types) | set(plan.move_types)
                    category = existing.option.category
                    replace_alias_types(db, existing.id, _alias_types_out(category, joined))
                else:
                    replace_alias_types(db, existing.id, [])
                db.refresh(existing)
            elif plan.stay_types is None:
                row.option_id, row.source = target_id, plan.moves_as
                db.flush()
                replace_alias_types(db, row.id, plan.move_types)
                db.refresh(row)
                existing, reused = row, True
                held[key] = row
            else:
                existing = models.SystemOptionAlias(
                    option_id=target_id, source=plan.moves_as, value=row.value
                )
                db.add(existing)
                db.flush()
                replace_alias_types(db, existing.id, plan.move_types)
                db.refresh(existing)
                held[key] = existing
            remap[row.id] = existing.id
        if plan.stay_types is not None:
            replace_alias_types(db, row.id, plan.stay_types)
        elif not reused:
            _forget_alias(db, row.id, remap[row.id])
    return remap


def _forget_alias(db: Session, alias_id: int, successor: Optional[int]) -> None:
    """Delete an alias, its tags passing to `successor` (None = they read as
    set by hand)."""
    db.query(models.MediaTag).filter_by(alias_id=alias_id).update(
        {models.MediaTag.alias_id: successor}, synchronize_session=False
    )
    db.query(models.SystemOptionAlias).filter_by(id=alias_id).delete(
        synchronize_session=False
    )
    db.flush()


def _move_tags(db: Session, rows, target_field: str, target_id, remap: dict) -> None:
    """Point `rows` at the target field and option, each after the tags its
    media entry has there; one whose entry already holds the value is dropped."""
    media_ids = [row.media_id for row in rows]
    last: dict = {}
    holding = set()
    if media_ids:
        there = db.query(models.MediaTag).filter(
            models.MediaTag.field == target_field, models.MediaTag.media_id.in_(media_ids)
        )
        for tag in there:
            last[tag.media_id] = max(last.get(tag.media_id, -1), tag.position or 0)
            if tag.option_id == target_id:
                holding.add(tag.media_id)
    for row in rows:
        if row.media_id in holding:
            db.delete(row)
            continue
        row.field = target_field
        row.option_id = target_id
        row.position = last.get(row.media_id, -1) + 1
        if row.alias_id is not None:
            row.alias_id = remap.get(row.alias_id, row.alias_id)
    db.flush()


def move_option(
    db: Session, option: models.SystemOption, target: str, preview: bool = False
) -> dict:
    """
    Move `option` to category `target`, or with `preview` say what that would
    do and write nothing. Flushes, never commits.

    Answers {option, merged, stays, entries, entries_staying, aliases_lost}:
    the option that holds the value in the target afterwards (on a preview, the
    one being moved), and counts of every media entry, not only those the
    editor's mode shows - as Alias Review's are, naming none.

    422 for a category outside the value's group, a Label tag kept in step
    with a content label, or a value nothing of the moving types has.
    """
    source = option.category
    if target not in tag_move_targets(source):
        raise HTTPException(
            status_code=422, detail=f"A {source} value cannot move to {target}."
        )
    if LABEL_CATEGORY in (source, target) and normalise(option.value) in _LABEL_TAGS:
        raise HTTPException(
            status_code=422,
            detail=(
                f"'{option.value}' cannot move: it is kept in step with a content "
                "label, which decides who can see a media entry."
            ),
        )

    moving = move_types(source, target)
    source_field = TAG_FIELD_FOR_CATEGORY[source]
    target_field = TAG_FIELD_FOR_CATEGORY[target]

    tagged = (
        db.query(models.MediaTag, models.Media.media_type)
        .join(models.Media, models.Media.system_id == models.MediaTag.media_id)
        .filter(
            models.MediaTag.option_id == option.system_id,
            models.MediaTag.field == source_field,
        )
        .all()
    )
    going = [tag for tag, media_type in tagged if media_type in moving]
    going_types = {media_type for _tag, media_type in tagged if media_type in moving}
    left_types = {media_type for _tag, media_type in tagged if media_type not in moving}
    stays = bool(left_types)
    scopes = _scopes(db, option.system_id)
    if not going and (stays or (scopes and not scopes & set(moving))):
        raise HTTPException(
            status_code=422,
            detail=(
                f"'{option.value}' is not used on any type that has {target}: "
                "there is nothing to move."
            ),
        )

    existing = (
        db.query(models.SystemOption)
        .filter(
            models.SystemOption.category == target,
            models.SystemOption.value_matches(option.value),
        )
        .first()
    )
    plans = _plan_aliases(db, option, target, moving, stays)
    result = {
        "option": existing or option,
        "merged": existing is not None,
        "stays": stays,
        "entries": len(going),
        "entries_staying": len(tagged) - len(going),
        "aliases_lost": [
            {"source": p.row.source, "value": p.row.value, "media_types": p.row.media_types}
            for p in plans
            if p.lost
        ],
    }
    if preview:
        return result

    # No scope rows means every type, so an unscoped side makes the result
    # unscoped, and a scoped value never ends with no rows by filtering.
    moved_scopes = (scopes & set(moving)) | going_types if scopes else set()
    if existing is not None:
        home = existing
        held = _scopes(db, home.system_id)
        _set_scopes(db, home.system_id, held | moved_scopes if held and moved_scopes else ())
        if not home.remark:
            home.remark = option.remark
    elif stays:
        home = models.SystemOption(
            category=target,
            value=option.value,
            sort_order=option.sort_order,
            remark=option.remark,
        )
        db.add(home)
        db.flush()
        _set_scopes(db, home.system_id, moved_scopes)
    else:
        home = option
        home.category = target
        _set_scopes(db, home.system_id, moved_scopes)
    db.flush()

    remap = _apply_aliases(db, plans, home.system_id, in_place=home is option)
    _move_tags(db, going, target_field, home.system_id, remap)

    if stays:
        kept = (scopes or set(_category_types(source))) - set(moving)
        _set_scopes(db, option.system_id, kept | left_types)
    elif home is not option:
        db.expire(option)
        db.delete(option)
        db.flush()
    db.expire(home)
    result["option"] = home
    return result
