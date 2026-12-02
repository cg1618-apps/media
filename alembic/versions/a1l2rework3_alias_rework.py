"""Source values are kept per entry; aliases can be limited by type or block

  source_value
          new. One row per (entry, source, kind, value) an external source
          returned for a non-gated entry - genre, theme, mode or platform -
          with when it was first and last seen. Unique on (media_id, source,
          kind, lower(btrim(value))). A value no alias resolves is "pending".
  system_option_alias.option_id
          becomes nullable. A row with no option is a BLOCK: the value maps
          to nothing. uq_system_option_alias_blocked keeps one block per
          (source, lower(btrim(value))); the existing
          uq_system_option_alias_normalised still keeps one mapped row per
          (option, source, value).
  system_option_alias_type
          new. The media types an alias row is limited to, mirroring
          system_option_scope; none means every type, so every existing alias
          keeps covering every type.
  media_tag.alias_id
          new, nullable, ON DELETE SET NULL. The alias that put the tag
          there; NULL is a tag set by hand. Existing tags are all NULL.

No data is written: the IGDB aliases keep working as they are, and the MAL
and TMDB values arrive as pending once Fill records them.

The downgrade drops the three new things and makes option_id NOT NULL
again, which first deletes every block. What it loses is everything this
revision introduced - the recorded source values, the type limits, the
blocks and which tags an alias gave - and nothing that existed before it, so
it is not marked irreversible. An alias that was limited to some types covers
every type again after a downgrade.

Revision ID: a1l2rework3
Revises: h1g2genrthm3
Create Date: 2026-12-02 00:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "a1l2rework3"
down_revision: Union[str, Sequence[str], None] = "h1g2genrthm3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

NORMALISED = "lower(btrim(value))"


def upgrade() -> None:
    op.create_table(
        "source_value",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("media_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("media_type", sa.String(), nullable=False),
        sa.Column("source", sa.String(), nullable=False),
        sa.Column("kind", sa.String(), nullable=False),
        sa.Column("value", sa.String(), nullable=False),
        sa.Column("first_seen_at", sa.DateTime(), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["media_id"],
            ["media.system_id"],
            name="source_value_media_id_fkey",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="source_value_pkey"),
    )
    op.create_index("ix_source_value_media_id", "source_value", ["media_id"])
    op.create_index(
        "uq_source_value_normalised",
        "source_value",
        ["media_id", "source", "kind", sa.text(NORMALISED)],
        unique=True,
    )
    op.create_index(
        "ix_source_value_lookup",
        "source_value",
        ["source", sa.text(NORMALISED)],
    )

    op.alter_column(
        "system_option_alias",
        "option_id",
        existing_type=postgresql.UUID(as_uuid=True),
        nullable=True,
    )
    op.create_index(
        "uq_system_option_alias_blocked",
        "system_option_alias",
        ["source", sa.text(NORMALISED)],
        unique=True,
        postgresql_where=sa.text("option_id IS NULL"),
    )

    op.create_table(
        "system_option_alias_type",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("alias_id", sa.Integer(), nullable=False),
        sa.Column("media_type", sa.String(), nullable=False),
        sa.ForeignKeyConstraint(
            ["alias_id"],
            ["system_option_alias.id"],
            name="system_option_alias_type_alias_id_fkey",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="system_option_alias_type_pkey"),
        sa.UniqueConstraint(
            "alias_id", "media_type", name="uq_system_option_alias_type"
        ),
    )
    op.create_index(
        "ix_system_option_alias_type_alias_id",
        "system_option_alias_type",
        ["alias_id"],
    )

    op.add_column("media_tag", sa.Column("alias_id", sa.Integer(), nullable=True))
    op.create_foreign_key(
        "media_tag_alias_id_fkey",
        "media_tag",
        "system_option_alias",
        ["alias_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index("ix_media_tag_alias_id", "media_tag", ["alias_id"])


def downgrade() -> None:
    op.drop_index("ix_media_tag_alias_id", table_name="media_tag")
    op.drop_constraint("media_tag_alias_id_fkey", "media_tag", type_="foreignkey")
    op.drop_column("media_tag", "alias_id")

    op.drop_index(
        "ix_system_option_alias_type_alias_id",
        table_name="system_option_alias_type",
    )
    op.drop_table("system_option_alias_type")

    # A block has no option, and option_id is about to refuse NULL.
    op.execute("DELETE FROM system_option_alias WHERE option_id IS NULL")
    op.drop_index("uq_system_option_alias_blocked", table_name="system_option_alias")
    op.alter_column(
        "system_option_alias",
        "option_id",
        existing_type=postgresql.UUID(as_uuid=True),
        nullable=False,
    )

    op.drop_index("ix_source_value_lookup", table_name="source_value")
    op.drop_index("uq_source_value_normalised", table_name="source_value")
    op.drop_index("ix_source_value_media_id", table_name="source_value")
    op.drop_table("source_value")
