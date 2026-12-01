"""Option aliases are unique ignoring case and surrounding spaces

  * Stored alias values are trimmed.
  * uq_system_option_alias (option_id, source, value) is replaced by the unique
    index uq_system_option_alias_normalised on (option_id, source,
    lower(btrim(value))). The new index refuses everything the old constraint
    refused, so keeping both would only be a second index to maintain.
  * ix_system_option_alias_lookup moves from (source, value) to (source,
    lower(btrim(value))), the expression every lookup now compares.

Built only after a pre-check: two aliases of one option and one source that
differ only in case or surrounding spaces would make the index fail with an
opaque error, so the upgrade aborts first and names them. Delete all but one
of each group in the Options admin page and upgrade again.

The downgrade restores the exact constraint and the old lookup index; every
row the new index allows, the old constraint allows too. Values stay trimmed.

Revision ID: a1l2iascase3
Revises: p1e2rlabel3
Create Date: 2026-12-01 00:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = "a1l2iascase3"
down_revision: Union[str, Sequence[str], None] = "p1e2rlabel3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

NORMALISED = "lower(btrim(value))"


def assert_aliases_unique_ignoring_case(conn) -> None:
    """Abort, naming them, if two aliases of one option and source collide."""
    clashes = conn.execute(
        sa.text(
            "SELECT o.category || ' / ' || o.value || ' / ' || a.source || ': '"
            " || string_agg(quote_literal(a.value), ', ' ORDER BY a.value) "
            "FROM system_option_alias a "
            "JOIN system_option o ON o.system_id = a.option_id "
            "GROUP BY o.category, o.value, a.option_id, a.source, "
            "lower(btrim(a.value)) "
            "HAVING count(*) > 1"
        )
    ).scalars().all()
    if clashes:
        raise RuntimeError(
            "Cannot make option aliases unique without regard to case and "
            "surrounding spaces: these differ only in that - "
            + "; ".join(clashes)
            + ". Delete all but one of each group, then upgrade again."
        )


def upgrade() -> None:
    conn = op.get_bind()
    assert_aliases_unique_ignoring_case(conn)

    op.execute(
        "UPDATE system_option_alias SET value = btrim(value) "
        "WHERE value <> btrim(value)"
    )
    op.drop_constraint(
        "uq_system_option_alias", "system_option_alias", type_="unique"
    )
    op.drop_index("ix_system_option_alias_lookup", table_name="system_option_alias")
    op.create_index(
        "uq_system_option_alias_normalised",
        "system_option_alias",
        ["option_id", "source", sa.text(NORMALISED)],
        unique=True,
    )
    op.create_index(
        "ix_system_option_alias_lookup",
        "system_option_alias",
        ["source", sa.text(NORMALISED)],
    )


def downgrade() -> None:
    op.drop_index("ix_system_option_alias_lookup", table_name="system_option_alias")
    op.drop_index(
        "uq_system_option_alias_normalised", table_name="system_option_alias"
    )
    op.create_index(
        "ix_system_option_alias_lookup",
        "system_option_alias",
        ["source", "value"],
    )
    op.create_unique_constraint(
        "uq_system_option_alias",
        "system_option_alias",
        ["option_id", "source", "value"],
    )
