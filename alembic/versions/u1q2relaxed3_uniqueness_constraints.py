"""Option values unique ignoring case and spaces; name and game copy constraints dropped

  system_option
          uq_system_option_value (category, value) is replaced by the unique
          index uq_system_option_value_normalised on (category,
          lower(btrim(value))). The new index refuses everything the old
          constraint refused, so keeping both would only be a second index.
  person, studio, publisher
          uq_person_name, uq_studio_name and uq_publisher_name (the four names
          together, NULLS NOT DISTINCT) are dropped. Two records may share
          their names; Find Duplicates lists them and Merge joins them.
  game_copy
          uq_game_copy_row (user_id, game_id, storefront, copy_format) is
          dropped. One account may hold several copies of a game on one
          storefront and format.

The index is built only after a pre-check: two values of one category that
differ only in case or surrounding spaces would make it fail with an opaque
error, so the upgrade aborts first and names them. Merge or rename all but one
of each group in the Options admin page and upgrade again.

The downgrade restores the four constraints. uq_system_option_value always
fits: every pair the new index allows, the exact constraint allows too. The
other three refuse data this revision allows - two people, studios or
publishers holding the same four names, or two copies of one game on one
storefront and format for one account - so the downgrade checks first and
aborts, naming them, while any exist. Merge (or delete) them and downgrade
again. Nothing is lost by the downgrade itself, so it is not marked
irreversible.

Revision ID: u1q2relaxed3
Revises: a1l2rework3
Create Date: 2026-12-02 00:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = "u1q2relaxed3"
down_revision: Union[str, Sequence[str], None] = "a1l2rework3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

NORMALISED = "lower(btrim(value))"
NAME_COLUMNS = ("name_en", "name_cn", "name_jp", "name_alt")
# (table, constraint) for the three name constraints, written out rather than
# derived from the models: a migration keeps meaning what it meant.
NAME_CONSTRAINTS = (
    ("person", "uq_person_name"),
    ("studio", "uq_studio_name"),
    ("publisher", "uq_publisher_name"),
)
COPY_COLUMNS = ("user_id", "game_id", "storefront", "copy_format")


def assert_option_values_unique_ignoring_case(conn) -> None:
    """Abort, naming them, if two values of one category differ only in case
    or surrounding spaces."""
    clashes = conn.execute(
        sa.text(
            "SELECT category || ': ' "
            "|| string_agg(quote_literal(value), ', ' ORDER BY value) "
            "FROM system_option "
            f"GROUP BY category, {NORMALISED} "
            "HAVING count(*) > 1 "
            "ORDER BY 1"
        )
    ).scalars().all()
    if clashes:
        raise RuntimeError(
            "Cannot make option values unique without regard to case and "
            "surrounding spaces: these differ only in that - "
            + "; ".join(clashes)
            + ". Merge or rename all but one of each group, then upgrade again."
        )


def _same_named(conn, table: str) -> list[str]:
    """Each group of rows in `table` holding the same four names."""
    names = ", ".join(NAME_COLUMNS)
    shown = " || ' / ' || ".join(f"coalesce({c}, '-')" for c in NAME_COLUMNS)
    return conn.execute(
        sa.text(
            f"SELECT '{table} ' || min({shown}) || ' (' || count(*) || ')' "
            f"FROM {table} GROUP BY {names} HAVING count(*) > 1 ORDER BY 1"
        )
    ).scalars().all()


def _repeated_copies(conn) -> list[str]:
    """Each group of copies one account holds of one game on one storefront
    and format, more than once. A blank storefront or format never collides:
    uq_game_copy_row is a plain constraint, so its NULLs are distinct."""
    columns = ", ".join(COPY_COLUMNS)
    return conn.execute(
        sa.text(
            "SELECT 'game copy ' || game_id::text || ' / ' "
            "|| storefront || ' / ' || copy_format || ' (' || count(*) || ')' "
            "FROM game_copy "
            "WHERE storefront IS NOT NULL AND copy_format IS NOT NULL "
            f"GROUP BY {columns} HAVING count(*) > 1 ORDER BY 1"
        )
    ).scalars().all()


def assert_constraints_can_return(conn) -> None:
    """Abort the downgrade, naming them, while rows the restored constraints
    would refuse exist."""
    clashes = [
        group for table, _name in NAME_CONSTRAINTS for group in _same_named(conn, table)
    ] + _repeated_copies(conn)
    if clashes:
        raise RuntimeError(
            "Cannot restore the name and game copy constraints while these "
            "repeat: " + "; ".join(clashes)
            + ". Merge or delete all but one of each group, then downgrade again."
        )


def upgrade() -> None:
    conn = op.get_bind()
    assert_option_values_unique_ignoring_case(conn)

    op.drop_constraint("uq_system_option_value", "system_option", type_="unique")
    op.create_index(
        "uq_system_option_value_normalised",
        "system_option",
        ["category", sa.text(NORMALISED)],
        unique=True,
    )
    for table, name in NAME_CONSTRAINTS:
        op.drop_constraint(name, table, type_="unique")
    op.drop_constraint("uq_game_copy_row", "game_copy", type_="unique")


def downgrade() -> None:
    conn = op.get_bind()
    assert_constraints_can_return(conn)

    op.create_unique_constraint(
        "uq_game_copy_row", "game_copy", list(COPY_COLUMNS)
    )
    for table, name in NAME_CONSTRAINTS:
        op.create_unique_constraint(
            name, table, list(NAME_COLUMNS), postgresql_nulls_not_distinct=True
        )
    op.drop_index("uq_system_option_value_normalised", table_name="system_option")
    op.create_unique_constraint(
        "uq_system_option_value", "system_option", ["category", "value"]
    )
