"""H-Game's genres and themes move to the gated H Game Genre and H Game Theme

Game Genre and Game Theme served h-game as well as game. Gated and ungated
vocabularies are now separate, so h-game's genre and theme become two gated
categories of their own, H Game Genre and H Game Theme, and game's two serve
game alone. For each pair (Game Genre -> H Game Genre on the `game_genre` ->
`h_game_genre` field, Game Theme -> H Game Theme on `game_theme` ->
`h_game_theme`):

  system_option
          every Game value h-game used - scoped to h-game, or tagged on an
          h-game entry whatever its scopes - gains an H twin with the same
          value, sort_order and remark, scoped to h-game. No alias is copied:
          a gated vocabulary carries none, its values are hand-entered.
  media_tag
          every h-game entry's tag under the old field moves to the new field
          and points at the H twin. Position is kept. A game entry's tags do
          not move.
  system_option_scope
          the h-game scope rows of every Game Genre and Game Theme value are
          deleted. A value left with no scope that was offered on h-game alone
          is deleted too when nothing is tagged with it any more and it has no
          alias - its H twin replaces it. One with an alias is IGDB's
          vocabulary for game in effect, so it is kept and scoped to game: an
          unscoped value would be offered in every picker of its category.

Idempotent: a twin that exists is reused, a moved tag is not found again.

The downgrade puts it back. Every H value becomes, by value, a Game value
offered on h-game - the existing Game value of that name, or a new one with
the H value's sort_order and remark - every h-game tag moves back to the old
field and the Game value, and the H values are deleted. What it cannot give
back is the system_id of a Game value the upgrade deleted (recreated under a
new uuid, which nothing outside these tables cites), the absence of an
h-game scope on a Game value that h-game was tagged with but not offered
(it gains one), and the game scope the upgrade gave an aliased h-game-only
value (kept). None of the three loses a tag, a value or an alias, so the
revision is not marked irreversible.

Revision ID: h1g2genrthm3
Revises: h1l2tbmissed3
Create Date: 2026-12-02 00:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = "h1g2genrthm3"
down_revision: Union[str, Sequence[str], None] = "h1l2tbmissed3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

H_GAME = "h-game"
GAME = "game"

# (game category, h-game category, game field, h-game field)
PAIRS: tuple[tuple[str, str, str, str], ...] = (
    ("Game Genre", "H Game Genre", "game_genre", "h_game_genre"),
    ("Game Theme", "H Game Theme", "game_theme", "h_game_theme"),
)


def _option_id(conn, category: str, value: str):
    return conn.execute(
        sa.text(
            "SELECT system_id FROM system_option WHERE category = :c AND value = :v"
        ),
        {"c": category, "v": value},
    ).scalar()


def _ensure_option(conn, category: str, value: str, sort_order: int, remark):
    """The option of this category and value, created when missing."""
    found = _option_id(conn, category, value)
    if found is not None:
        return found
    return conn.execute(
        sa.text(
            "INSERT INTO system_option "
            "(system_id, category, value, sort_order, remark, created_at, updated_at) "
            "VALUES (gen_random_uuid(), :c, :v, :s, :r, now(), now()) "
            "RETURNING system_id"
        ),
        {"c": category, "v": value, "s": sort_order, "r": remark},
    ).scalar()


def _ensure_scope(conn, option_id, scope: str) -> None:
    conn.execute(
        sa.text(
            "INSERT INTO system_option_scope (option_id, scope) VALUES (:o, :s) "
            "ON CONFLICT ON CONSTRAINT uq_system_option_scope DO NOTHING"
        ),
        {"o": option_id, "s": scope},
    )


def _move_tags(conn, old_field: str, new_field: str, old_option, new_option) -> None:
    """Every h-game tag on (old_field, old_option) moves to (new_field,
    new_option), keeping its position."""
    conn.execute(
        sa.text(
            "UPDATE media_tag t SET field = :nf, option_id = :no "
            "FROM media m "
            "WHERE m.system_id = t.media_id AND m.media_type = :h "
            "AND t.field = :of AND t.option_id = :oo"
        ),
        {"nf": new_field, "no": new_option, "h": H_GAME, "of": old_field, "oo": old_option},
    )


def _upgrade_pair(conn, game_category, h_category, game_field, h_field) -> None:
    used = conn.execute(
        sa.text(
            "SELECT o.system_id, o.value, o.sort_order, o.remark, "
            "  EXISTS (SELECT 1 FROM system_option_scope s "
            "          WHERE s.option_id = o.system_id AND s.scope = :h) "
            "  AND NOT EXISTS (SELECT 1 FROM system_option_scope s "
            "          WHERE s.option_id = o.system_id AND s.scope <> :h) "
            "  AS h_game_only "
            "FROM system_option o "
            "WHERE o.category = :c AND ("
            "  EXISTS (SELECT 1 FROM system_option_scope s "
            "          WHERE s.option_id = o.system_id AND s.scope = :h) "
            "  OR EXISTS (SELECT 1 FROM media_tag t JOIN media m ON m.system_id = t.media_id "
            "             WHERE t.option_id = o.system_id AND t.field = :f "
            "             AND m.media_type = :h)) "
            "ORDER BY o.sort_order, o.value"
        ),
        {"c": game_category, "h": H_GAME, "f": game_field},
    ).all()
    for option_id, value, sort_order, remark, h_game_only in used:
        twin = _ensure_option(conn, h_category, value, sort_order, remark)
        _ensure_scope(conn, twin, H_GAME)
        _move_tags(conn, game_field, h_field, option_id, twin)
        conn.execute(
            sa.text(
                "DELETE FROM system_option_scope WHERE option_id = :o AND scope = :h"
            ),
            {"o": option_id, "h": H_GAME},
        )
        # Only a value offered on h-game alone is left with no scope. One
        # offered on game too keeps that scope, and one with no scope at all -
        # offered everywhere, game included - is left as it was.
        if not h_game_only:
            continue
        still_tagged = conn.execute(
            sa.text("SELECT EXISTS (SELECT 1 FROM media_tag WHERE option_id = :o)"),
            {"o": option_id},
        ).scalar()
        aliased = conn.execute(
            sa.text("SELECT EXISTS (SELECT 1 FROM system_option_alias WHERE option_id = :o)"),
            {"o": option_id},
        ).scalar()
        if still_tagged or aliased:
            _ensure_scope(conn, option_id, GAME)
        else:
            conn.execute(
                sa.text("DELETE FROM system_option WHERE system_id = :o"),
                {"o": option_id},
            )


def _downgrade_pair(conn, game_category, h_category, game_field, h_field) -> None:
    twins = conn.execute(
        sa.text(
            "SELECT system_id, value, sort_order, remark FROM system_option "
            "WHERE category = :c ORDER BY sort_order, value"
        ),
        {"c": h_category},
    ).all()
    for twin, value, sort_order, remark in twins:
        option_id = _ensure_option(conn, game_category, value, sort_order, remark)
        _ensure_scope(conn, option_id, H_GAME)
        _move_tags(conn, h_field, game_field, twin, option_id)
        conn.execute(
            sa.text("DELETE FROM system_option WHERE system_id = :o"), {"o": twin}
        )


def apply_upgrade(conn) -> None:
    for pair in PAIRS:
        _upgrade_pair(conn, *pair)


def apply_downgrade(conn) -> None:
    for pair in PAIRS:
        _downgrade_pair(conn, *pair)


def upgrade() -> None:
    apply_upgrade(op.get_bind())


def downgrade() -> None:
    apply_downgrade(op.get_bind())
