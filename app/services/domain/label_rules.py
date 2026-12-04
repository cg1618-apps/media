"""
The rule every label write obeys: a label that brings `nsfw` is always stored
together with `nsfw`.

Which labels bring it is said by each label in the code
(app/services/rbac/labels.py, `brings_nsfw`); today every label but `nsfw`
does. `nsfw` is what such a label implies - anything erotica, ecchi or a gated
type marks is unfit for a public place too - and it is STORED rather than
implied, so a reader asking "does this carry nsfw" never has to know the
rule. Every write path goes through here:

  the label PUT, entry and groups    routers/content_labels._replace_labels:
                                      with_required_labels + refuse_nsfw_removal
  the gated auto-label                gated_labels.ensure_entry_label /
                                      ensure_franchise_labels
  Pull and Calculate                  gated_labels.enforce_gated_label_invariants
                                      calls add_missing_nsfw

Migration n1s2fwrule34 ran the same backfill once over existing rows.
"""

from typing import Iterable

from fastapi import HTTPException
from sqlalchemy import bindparam, text
from sqlalchemy.orm import Session

from app.services.rbac.labels import brings_nsfw, keys_bringing_nsfw

NSFW = "nsfw"


def with_required_labels(keys: Iterable[str]) -> set[str]:
    """`keys` plus `nsfw` when a label that brings it is among them."""
    out = set(keys)
    if any(brings_nsfw(key) for key in out):
        out.add(NSFW)
    return out


def nsfw_bringers(keys: Iterable[str]) -> list[str]:
    """The keys among `keys` that bring nsfw, sorted - what holds it on."""
    return sorted(key for key in set(keys) if brings_nsfw(key))


def refuse_nsfw_removal(old: Iterable[str], new: Iterable[str]) -> None:
    """422 when a write takes `nsfw` off while a label that brings it stays.

    Only a write that HAD nsfw can drop it; a write adding a first such label
    gets nsfw added instead (with_required_labels). Removing every label at
    once is fine - nothing then requires nsfw.
    """
    old, new = set(old), set(new)
    holding = nsfw_bringers(new)
    if NSFW in old and NSFW not in new and holding:
        raise HTTPException(
            status_code=422,
            detail=(
                f"'{holding[0]}' requires 'nsfw'; remove "
                f"{', '.join(repr(k) for k in holding)} first, or keep 'nsfw'."
            ),
        )


_ADD_MISSING = {
    "media": """
        INSERT INTO media_content_label (system_id, media_id, label_id, position)
        SELECT gen_random_uuid(), owner.media_id, nsfw.system_id,
               COALESCE(MAX(owner.position), 0) + 1
        FROM media_content_label owner
        JOIN content_label other ON other.system_id = owner.label_id
        CROSS JOIN content_label nsfw
        WHERE other.key IN :bringers AND nsfw.key = 'nsfw'
          AND NOT EXISTS (
              SELECT 1 FROM media_content_label has
              WHERE has.media_id = owner.media_id AND has.label_id = nsfw.system_id
          )
        GROUP BY owner.media_id, nsfw.system_id
    """,
}

_ADD_MISSING_TO_GROUP = """
    INSERT INTO {tier}_content_label
        (system_id, {tier}_id, label_id, position)
    SELECT gen_random_uuid(), owner.{tier}_id, nsfw.system_id,
           COALESCE(MAX(owner.position), 0) + 1
    FROM {tier}_content_label owner
    JOIN content_label other ON other.system_id = owner.label_id
    CROSS JOIN content_label nsfw
    WHERE other.key IN :bringers AND nsfw.key = 'nsfw'
      AND NOT EXISTS (
          SELECT 1 FROM {tier}_content_label has
          WHERE has.{tier}_id = owner.{tier}_id
            AND has.label_id = nsfw.system_id
      )
    GROUP BY owner.{tier}_id, nsfw.system_id
"""
for _tier in ("collection", "franchise", "series"):
    _ADD_MISSING[_tier] = _ADD_MISSING_TO_GROUP.format(tier=_tier)


def add_missing_nsfw(db: Session) -> dict[str, int]:
    """Attach `nsfw` to every entry and group carrying a label that brings it
    without it. Idempotent; returns how many of each it added. Does not
    commit - the caller owns the transaction."""
    bringers = list(keys_bringing_nsfw())
    if not bringers:
        return {owner: 0 for owner in _ADD_MISSING}
    added = {
        owner: db.execute(
            text(sql).bindparams(bindparam("bringers", expanding=True)),
            {"bringers": bringers},
        ).rowcount
        for owner, sql in _ADD_MISSING.items()
    }
    if any(added.values()):
        db.expire_all()
    return added
