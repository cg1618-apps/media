"""
What a collection's, franchise's or series' Add and Modify save shares (D5):
the request body - the group's write schema plus its rating and
expectation, content labels, 待補充 mark and (franchise, series) related
list - and the writing of those
extras inside the group's one commit, the labels last.
"""

from pydantic import create_model
from sqlalchemy.orm import Session

from app.schemas.record_save import GroupSaveExtras
from app.services.domain.content_label_writes import write_group_labels
from app.services.domain.gated_labels import franchise_label_keys
from app.services.domain.peer_relation import write_related
from app.services.domain.record_save import write_needs_work_mark, write_record_rating


def group_save_body(schema):
    """The Add or Modify request of a group: `schema` plus GroupSaveExtras."""
    return create_model(f"{schema.__name__}Save", __base__=(schema, GroupSaveExtras))


def write_group_extras(db: Session, viewer, tier: str, group, extras: GroupSaveExtras) -> None:
    """
    The editor's rating and expectation, the 待補充 mark, the related list,
    and the content labels - last, since a label can hide the group from the editor's own
    mode. A franchise keeps the label of every gated type it names, sent or
    not. Nothing is committed.
    """
    write_record_rating(db, viewer, tier, group.system_id, extras.rating)
    write_needs_work_mark(db, viewer, tier, group.system_id, extras.needs_work)
    write_related(db, viewer, tier, group.system_id, extras.related)
    if extras.content_labels is None:
        return
    keys = list(extras.content_labels)
    if tier == "franchise":
        keys += [k for k in franchise_label_keys(group) if k not in keys]
    write_group_labels(db, tier, group.system_id, keys)
