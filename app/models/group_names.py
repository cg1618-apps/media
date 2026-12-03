"""
Every collection, franchise and series has at least one name.

The write routes refuse a nameless one with a 422 and Pull skips and reports a
nameless row; a group created implicitly - a franchise or series made from a
media entry's names, a merge - is built from names. This is the backstop for
every other path: a flush that would store a group with every name blank
fails, rather than leave a row that shows as "Unknown" and that no search
matches.
"""

from sqlalchemy import event
from sqlalchemy.orm import Session

from app.models.collection import Collection
from app.models.franchise import Franchise, Series

GROUP_MODELS = (Collection, Franchise, Series)

_NOUN = {Collection: "collection", Franchise: "franchise", Series: "series"}


def _is_nameless(group) -> bool:
    return not any(
        isinstance(value, str) and value.strip()
        for value in (getattr(group, field, None) for field in group._name_fields)
    )


@event.listens_for(Session, "before_flush")
def _refuse_nameless_groups(session: Session, flush_context, instances):  # noqa: ARG001
    for group in list(session.new) + list(session.dirty):
        if type(group) not in _NOUN:
            continue
        if group in session.dirty and not session.is_modified(
            group, include_collections=False
        ):
            continue
        if _is_nameless(group):
            raise ValueError(
                f"Every {_NOUN[type(group)]} needs at least one name; this one "
                f"(system_id {group.system_id}) has none."
            )
