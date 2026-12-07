"""
The relation checks of the Control Center, and the counts Calculate All
reports from them (steps 11 and 12):

* Sequels not linked: in the franchises Seed Sequel Relations skips because
  some relation already names one of their media entries, every neighbouring
  pair the seed's rule finds (neighbouring_sequel_pairs) with no stored
  relation of any kind between them, in either direction. The seed never
  writes into a curated franchise, so a season added after the curating
  started is linked by hand; this is the list of those still waiting.
* Relations breaking the pair rules: every stored relation in a pair of
  media entries related more than once, and every DLC with a media entry
  that is not a Game or an H-Game at either end. Create refuses both
  (routers/media_relation.py); rows stored before those rules, or restored
  by a Pull, are kept and listed here.

Each check is read-only, logs nothing and changes nothing; each row carries
what the SPA needs to name both media entries and link to them. A row naming
a media entry the viewer cannot see - a gated type's included, since every
media entry of one carries its label - is left out and not counted
(enforcement.filter_visible_pairs). A None viewer - not a request - sees
everything.
"""

from typing import Optional

from sqlalchemy.orm import Session

from app import models
from app.services.domain.derivation import season_part_sort_key
from app.services.domain.display_name import title_sort_key
from app.services.domain.media_relation import (
    curated_franchise_ids,
    neighbouring_sequel_pairs,
    related_pairs,
    sequel_rule_franchise_ids,
)
from app.services.rbac.enforcement import filter_visible_pairs
from app.utils.relation_kinds import RELATION_KINDS, kind_allowed_between


def _entries(db: Session, ids) -> dict:
    """{system_id: {media_type, system_id, public_id, name}} from `media`."""
    if not ids:
        return {}
    return {
        m.system_id: {
            "media_type": m.media_type,
            "system_id": str(m.system_id),
            "public_id": m.public_id,
            "name": m.display_name,
        }
        for m in db.query(models.Media).filter(models.Media.system_id.in_(ids))
    }


def find_sequels_not_linked(db: Session, viewer: Optional[object]) -> dict:
    """
    `{count, rows: [{franchise: {system_id, public_id, name}, media_type,
    earlier, later}]}`, `earlier` and `later` each `{media_type, system_id,
    public_id, name}`, sorted by franchise name, media type and season.
    """
    franchise_ids = sequel_rule_franchise_ids(db)
    curated = curated_franchise_ids(db, franchise_ids)
    pairs, _tied = neighbouring_sequel_pairs(db, list(curated))
    joined = related_pairs(db)
    pairs = [
        p
        for p in pairs
        if frozenset((
            (p.media_type, p.earlier.system_id),
            (p.media_type, p.later.system_id),
        )) not in joined
    ]
    visible = filter_visible_pairs(
        db,
        viewer,
        [(p.media_type, e.system_id) for p in pairs for e in (p.earlier, p.later)],
    )
    pairs = [
        p
        for p in pairs
        if (p.media_type, p.earlier.system_id) in visible
        and (p.media_type, p.later.system_id) in visible
    ]

    entries = _entries(
        db, [e.system_id for p in pairs for e in (p.earlier, p.later)]
    )
    franchises = {
        f.system_id: f
        for f in db.query(models.Franchise).filter(
            models.Franchise.system_id.in_({p.franchise_id for p in pairs})
        )
    } if pairs else {}

    pairs.sort(key=lambda p: (
        title_sort_key(franchises[p.franchise_id].sort_name),
        p.media_type,
        season_part_sort_key(p.earlier.season_part),
    ))
    rows = [
        {
            "franchise": {
                "system_id": str(p.franchise_id),
                "public_id": franchises[p.franchise_id].public_id,
                "name": franchises[p.franchise_id].display_name,
            },
            "media_type": p.media_type,
            "earlier": entries[p.earlier.system_id],
            "later": entries[p.later.system_id],
        }
        for p in pairs
    ]
    return {"count": len(rows), "rows": rows}


def find_relations_breaking_pair_rules(
    db: Session, viewer: Optional[object]
) -> dict:
    """
    `{count, pairs: [{a, b, relations}], dlc: [relation]}`: `pairs` holds
    every pair of media entries with more than one stored relation, `a` and
    `b` each `{media_type, system_id, public_id, name}`; `dlc` every DLC
    with a media entry that is not a Game or an H-Game at either end. A
    relation is `{system_id, relation_type, label, from, to}`, `from` and
    `to` media entries as above, read "`from` is the {label} of `to`".
    `count` is the number of distinct relations listed; a DLC in a pair
    related more than once is listed in both and counted once.
    """
    rows = (
        db.query(models.MediaRelation)
        .order_by(models.MediaRelation.created_at)
        .all()
    )
    by_pair: dict = {}
    for row in rows:
        key = frozenset(((row.from_type, row.from_id), (row.to_type, row.to_id)))
        by_pair.setdefault(key, []).append(row)
    multi = [group for group in by_pair.values() if len(group) > 1]
    dlc = [
        row
        for row in rows
        if row.relation_type == "dlc"
        and not kind_allowed_between("dlc", row.from_type, row.to_type)
    ]

    listed = [row for group in multi for row in group] + dlc
    visible = filter_visible_pairs(
        db,
        viewer,
        [(r.from_type, r.from_id) for r in listed]
        + [(r.to_type, r.to_id) for r in listed],
    )

    def seen(row) -> bool:
        return (row.from_type, row.from_id) in visible and (
            row.to_type, row.to_id
        ) in visible

    multi = [group for group in multi if seen(group[0])]
    dlc = [row for row in dlc if seen(row)]

    entries = _entries(
        db,
        {r.from_id for g in multi for r in g}
        | {r.to_id for g in multi for r in g}
        | {r.from_id for r in dlc}
        | {r.to_id for r in dlc},
    )

    def relation(row) -> dict:
        kind = RELATION_KINDS.get(row.relation_type)
        return {
            "system_id": str(row.system_id),
            "relation_type": row.relation_type,
            "label": kind.label if kind else row.relation_type,
            "from": entries[row.from_id],
            "to": entries[row.to_id],
        }

    def name_key(entry) -> tuple:
        return (title_sort_key(entry["name"]), entry["media_type"])

    pairs = []
    for group in multi:
        a, b = sorted(
            (entries[group[0].from_id], entries[group[0].to_id]), key=name_key
        )
        pairs.append({"a": a, "b": b, "relations": [relation(r) for r in group]})
    pairs.sort(key=lambda p: (name_key(p["a"]), name_key(p["b"])))
    dlc_rows = sorted(
        (relation(r) for r in dlc),
        key=lambda r: (name_key(r["from"]), name_key(r["to"])),
    )

    counted = {r["system_id"] for p in pairs for r in p["relations"]}
    counted |= {r["system_id"] for r in dlc_rows}
    return {"count": len(counted), "pairs": pairs, "dlc": dlc_rows}
