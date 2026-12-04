"""
What hides a person, studio or publisher by itself, as opposed to by what it
is connected to (shared_visibility.py has both rules and the reasoning).

Its own module, importing nothing but SQLAlchemy, because the domain services
that name these records on another record's page - credits, casting - sit
below shared_visibility in the import graph and need the type at import time
for their defaults. shared_visibility.own_hiding builds one for a viewer.
"""

from dataclasses import dataclass
from typing import Iterable
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.orm import Session


@dataclass(frozen=True)
class OwnHiding:
    """
    What hides a person, studio or publisher by ITSELF: its content rating.
    The connection rule is left out on purpose - a record named on a visible
    entry's page is connected to it.

    The readers that name such a record on another record's page leave out
    what this hides, and the writers that replace such a list wholesale keep
    it, because the writer was never shown it. Falsy when it hides nothing,
    so `if keep:` still reads "is there anything to keep".
    """

    ratings: frozenset[str] = frozenset()

    def __bool__(self) -> bool:
        return bool(self.ratings)

    def condition(self, model):
        """"This row of `model` is hidden by itself", as SQL - false when
        nothing is hidden, so `~condition` keeps every row."""
        if self.ratings:
            return model.content_rating.in_(sorted(self.ratings))
        return sa.false()

    def hidden_ids(self, db: Session, records: Iterable) -> set[UUID]:
        """The system_ids among `records` - loaded rows of any rated model,
        mixed - that this hides, the rating read off the row. `db` is unused;
        it keeps the signature every caller already passes."""
        return {
            record.system_id
            for record in records
            if record is not None and record.content_rating in self.ratings
        }
