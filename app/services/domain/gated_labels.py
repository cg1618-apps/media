"""
The system labels the gated types require, kept on entries and franchises.

A gated type (app/services/rbac/gated_types.py, REQUIRED_LABEL_FOR_TYPE) is
one whose every entry carries one content label. A missing label means a
PUBLIC entry, so the label is never left to the admin: this module attaches it
server-side and refuses a request that would take it off (422). The same holds
for a franchise whose type list names a gated type's franchise type
(hierarchy.FRANCHISE_TYPE_FOR): `H-Comic` brings `h-comic`, `Hentai` brings
`hentai`.

Everything here is driven by those two maps, so a further gated type needs
only its label in app/services/rbac/labels.py (with `gated_type` set) and its
franchise type - no code here names a type. Each type's own module (app/services/domain/h_comic.py, hentai.py) keeps
the rules that are not about the label.

The write paths that keep the label on:

  form create / update, tracker PATCH   the type's progress hook calls
                                        ensure_entry_label
  franchise create / update / PATCH,    ensure_franchise_labels
  the hierarchy resolver
  Pull, sheet restore                   enforce_gated_label_invariants, run
                                        after every gated entry tab, the
                                        Franchise tab and the label tabs
                                        (pull.GATED_LABEL_INVARIANT_TABS)
  every type's Sync                     its Labels part, the same pass for
                                        that type (sync_labels)

A gated label belongs to its gated type only: an entry carries its own type's
and no other (refuse_misplaced_gated_labels on the label PUT, and
remove_misplaced_gated_labels in the invariant pass for what is stored).
Collections, franchises and series may carry any number.

Every function is idempotent.
"""

import logging
from typing import Iterable, Optional

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app import models

logger = logging.getLogger(__name__)


def _required_label_for_type() -> dict[str, str]:
    # Imported per call: the rbac layer imports the domain layer's models,
    # and this module is loaded while app.services.domain initialises.
    from app.services.rbac.gated_types import REQUIRED_LABEL_FOR_TYPE

    return REQUIRED_LABEL_FOR_TYPE


def _franchise_type_tokens(value) -> list[str]:
    """A franchise's comma-separated franchise_type, as tokens."""
    raw = (value or "").strip() if isinstance(value, str) else ""
    return [t.strip() for t in raw.split(",") if t.strip()]


def label_for_franchise_type() -> dict[str, str]:
    """{franchise type: the label key it brings}, for every gated type."""
    from app.services.domain.hierarchy import FRANCHISE_TYPE_FOR

    out: dict[str, str] = {}
    for media_type, label_key in _required_label_for_type().items():
        franchise_type = FRANCHISE_TYPE_FOR.get(media_type)
        if franchise_type is not None:
            out[str(getattr(franchise_type, "value", franchise_type))] = label_key
    return out


def franchise_label_keys(franchise) -> list[str]:
    """The label keys a franchise's types require, in type-list order."""
    by_type = label_for_franchise_type()
    out: list[str] = []
    for token in _franchise_type_tokens(getattr(franchise, "franchise_type", None)):
        key = by_type.get(token)
        if key and key not in out:
            out.append(key)
    return out


def ensure_label(db: Session, key: str) -> models.ContentLabel:
    """
    The `content_label` row for code label `key`, created if it is missing.
    Found by KEY, so a row that predates the code is adopted rather than
    duplicated. The row holds only its id and key - name, description and
    display order are read from the code - so an existing row has nothing to
    bring back in line.

    Called from the lifespan as well as by the write paths below, because API
    tests build the schema with create_all and never run Alembic. Which modes
    show the label is derived (cache.mode_sets), so nothing is granted here.
    """
    from app.services.rbac.labels import label_by_key

    if label_by_key(key) is None:
        raise KeyError(f"{key!r} is not a content label")
    label = (
        db.query(models.ContentLabel)
        .filter(models.ContentLabel.key == key)
        .first()
    )
    if label is None:
        label = models.ContentLabel(key=key)
        db.add(label)
        db.flush()
        from app.services.rbac import cache

        cache.bump()
    return label


def ensure_labels(db: Session) -> None:
    """Every code label as a row. What the lifespan calls. Never deletes: a
    row whose key the code does not name is the migration's to handle, and it
    refuses rather than guesses."""
    from app.services.rbac.labels import LABEL_KEYS

    for key in LABEL_KEYS:
        ensure_label(db, key)


def ensure_entry_label(db: Session, media_id, key: str) -> None:
    """Attach label `key` to one entry unless it already carries it - and,
    for a label that brings nsfw, nsfw with it (label_rules)."""
    from app.services.domain.label_rules import NSFW
    from app.services.rbac.labels import brings_nsfw

    if brings_nsfw(key):
        ensure_entry_label(db, media_id, NSFW)
    label = ensure_label(db, key)
    exists = (
        db.query(models.MediaContentLabel.system_id)
        .filter(
            models.MediaContentLabel.media_id == media_id,
            models.MediaContentLabel.label_id == label.system_id,
        )
        .first()
    )
    if exists is None:
        db.add(
            models.MediaContentLabel(
                media_id=media_id, label_id=label.system_id, position=0
            )
        )
        db.flush()


def ensure_franchise_labels(db: Session, franchise) -> None:
    """Attach the label of every gated type the franchise's types name."""
    if franchise is None:
        return
    from app.services.domain.label_rules import NSFW
    from app.services.rbac.labels import brings_nsfw

    keys = franchise_label_keys(franchise)
    for key in ([NSFW] if any(brings_nsfw(k) for k in keys) else []) + keys:
        label = ensure_label(db, key)
        exists = (
            db.query(models.FranchiseContentLabel.system_id)
            .filter(
                models.FranchiseContentLabel.franchise_id == franchise.system_id,
                models.FranchiseContentLabel.label_id == label.system_id,
            )
            .first()
        )
        if exists is None:
            db.add(
                models.FranchiseContentLabel(
                    franchise_id=franchise.system_id,
                    label_id=label.system_id,
                    position=0,
                )
            )
            db.flush()


def franchises_of_type(db: Session, franchise_type: str) -> list:
    """Every franchise whose type list names `franchise_type`, as a token."""
    return [
        franchise
        for franchise in db.query(models.Franchise).filter(
            models.Franchise.franchise_type.ilike(f"%{franchise_type}%")
        )
        if franchise_type in _franchise_type_tokens(franchise.franchise_type)
    ]


def refuse_label_removal_on_entry(
    db: Session, media_type: str, entry_id, wanted_keys: Iterable[str]
) -> None:
    """
    422 when a whole-set replace of a gated entry's labels would drop its
    required label. Called by the content-label endpoints before they delete
    anything.
    """
    key = _required_label_for_type().get(media_type)
    if key is None:
        return
    if key not in set(wanted_keys):
        raise HTTPException(
            status_code=422,
            detail=f"Every {media_type} carries the '{key}' label; it cannot be removed.",
        )


def misplaced_gated_labels(media_type: str, keys: Iterable[str]) -> list[str]:
    """
    The gated labels among `keys` an entry of `media_type` may not carry,
    sorted. A gated label belongs to its own gated type: a hentai carries
    `hentai` and never `h-game`, and an entry of an ungated type carries
    none. Groups are not asked - a collection, franchise or series may carry
    any number.
    """
    gated = set(_required_label_for_type().values())
    own = _required_label_for_type().get(media_type)
    return sorted(key for key in set(keys) if key in gated and key != own)


def refuse_misplaced_gated_labels(media_type: str, wanted_keys: Iterable[str]) -> None:
    """422, naming the label and the type, when a whole-set replace of an
    entry's labels names a gated label its type may not carry. Called by the
    entry label endpoint before it deletes anything."""
    misplaced = misplaced_gated_labels(media_type, wanted_keys)
    if misplaced:
        own = _required_label_for_type().get(media_type)
        allowed = f"only '{own}'" if own else "none"
        raise HTTPException(
            status_code=422,
            detail=(
                f"'{misplaced[0]}' is a gated label; a {media_type} entry may "
                f"carry {allowed}."
            ),
        )


def remove_misplaced_gated_labels(
    db: Session, media_types: Optional[Iterable[str]] = None
) -> int:
    """
    Delete every gated label an entry carries that its type may not
    (misplaced_gated_labels) - rows a Pull or older data left - on the
    entries of `media_types` when it is given. The nsfw that came with it
    stays. Returns how many rows went; flushes, never commits.
    """
    gated = set(_required_label_for_type().values())
    if not gated:
        return 0
    rows = (
        db.query(models.MediaContentLabel, models.Media.media_type, models.ContentLabel.key)
        .join(models.Media, models.Media.system_id == models.MediaContentLabel.media_id)
        .join(
            models.ContentLabel,
            models.ContentLabel.system_id == models.MediaContentLabel.label_id,
        )
        .filter(models.ContentLabel.key.in_(gated))
    )
    if media_types is not None:
        rows = rows.filter(models.Media.media_type.in_(list(media_types)))
    removed = 0
    for row, media_type, key in rows.all():
        if misplaced_gated_labels(media_type, [key]):
            db.delete(row)
            removed += 1
    if removed:
        db.flush()
        logger.info("Removed %d misplaced gated label(s) from entries", removed)
    return removed


def refuse_label_removal_on_franchise(
    db: Session, franchise_id, wanted_keys: Iterable[str]
) -> None:
    """The same refusal for a franchise whose types name a gated type."""
    franchise = db.get(models.Franchise, franchise_id)
    if franchise is None:
        return
    wanted = set(wanted_keys)
    missing = [k for k in franchise_label_keys(franchise) if k not in wanted]
    if missing:
        type_for_label = {v: k for k, v in label_for_franchise_type().items()}
        raise HTTPException(
            status_code=422,
            detail=(
                f"Every {type_for_label[missing[0]]} franchise carries the "
                f"'{missing[0]}' label; it cannot be removed."
            ),
        )


# ---------------------------------------------------------------------------
# The paths that bypass the router: Pull, sheet restore, Calculate
# ---------------------------------------------------------------------------


def enforce_gated_label_invariants(
    db: Session, media_types: Optional[Iterable[str]] = None
) -> dict[str, int]:
    """
    The Labels part, in its order: a gated label on an entry of a type that
    cannot take it removed (its nsfw stays); every entry of a gated type and
    every franchise of its franchise type carrying the type's label; a label
    that brings nsfw given nsfw, on entries, collections, franchises and
    series; label tags made to match labels, the label winning. Idempotent.

    `media_types` narrows it to one type's Sync: that type's entries, and
    its franchise type's franchises; the nsfw rule always runs over every
    record, being one statement each. None is every type - what Pull runs
    after the tabs land, where no write hook ran. Returns {media type:
    entries checked}. Does not commit - the caller owns the transaction.
    """
    # The label rows themselves first: a Pull of a sheet without one leaves
    # it missing.
    ensure_labels(db)
    # A gated label stored on an entry it does not belong to goes; its nsfw
    # stays.
    remove_misplaced_gated_labels(db, media_types)
    wanted = None if media_types is None else set(media_types)
    counts: dict[str, int] = {}
    for media_type, key in _required_label_for_type().items():
        if wanted is not None and media_type not in wanted:
            continue
        ids = [
            media_id
            for (media_id,) in db.query(models.Media.system_id).filter(
                models.Media.media_type == media_type
            )
        ]
        for media_id in ids:
            ensure_entry_label(db, media_id, key)
        counts[media_type] = len(ids)

    from app.services.domain.hierarchy import FRANCHISE_TYPE_FOR

    franchise_types = (
        None
        if wanted is None
        else {
            str(getattr(FRANCHISE_TYPE_FOR.get(t), "value", FRANCHISE_TYPE_FOR.get(t)))
            for t in wanted
        }
    )
    for franchise_type in label_for_franchise_type():
        if franchise_types is not None and franchise_type not in franchise_types:
            continue
        for franchise in franchises_of_type(db, franchise_type):
            ensure_franchise_labels(db, franchise)
    db.flush()
    # Then the nsfw rule over every row a Pull or a migration wrote, the
    # gated labels just attached included.
    from app.services.domain.label_rules import add_missing_nsfw

    add_missing_nsfw(db)
    # Last, once every label is settled: each entry's Label tags follow
    # its labels, the label winning.
    from app.services.domain.label_tags import reconcile_label_tags

    reconcile_label_tags(db, media_types)
    return counts
