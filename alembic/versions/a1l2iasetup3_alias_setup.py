"""The reviewed MAL and TMDB aliases - data only, no schema change

The owner's alias review of the MAL and TMDB genres and themes production
has recorded, applied in one pass:

- the options the review creates are created in their category, scoped to
  the media types they are used on, after the category's last value;
- every reviewed alias is added with source All, limited to the media types
  the option is used on. A value the review maps to two options is aliased
  to each;
- every media entry that recorded an aliased value is tagged with the option,
  as the Alias Review page's Map tags it: beside what the field holds,
  recording the alias, and an option whose scope names other types gains the
  tagged media entry's type;
- the values the review blocks are blocked, with source All, on the media
  types it names.

Values the review left pending are not touched, and nor are the four game
categories, whose IGDB aliases are already set.

Idempotent: an option, alias, alias type, tag, scope or block type that is
already there is left as it is and nothing is added twice. An option the
review names as existing but that this database does not hold is skipped,
with its aliases, and logged; so is the review row the vocabulary could not
settle (see SKIPPED). `scripts/alias_setup_dry_run.py` lists what this would
do to a database without writing anything.

Irreversible. What this adds cannot be told from what the database already
held - an option, an alias or a tag may have existed before it ran - so a
downgrade could only remove what it may not have added. Restore the dump the
deploy takes instead.

Revision ID: a1l2iasetup3
Revises: c1a2tstruct3
Create Date: 2026-12-03 00:00:00.000000

"""

import logging
from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = "a1l2iasetup3"
down_revision: Union[str, Sequence[str], None] = "c1a2tstruct3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# See the module docstring: a downgrade cannot tell its own rows from the
# ones already there.
irreversible = True

logger = logging.getLogger(f"alembic.runtime.migration.{revision}")

ALL = "all"
TAIPEI_NOW = "(now() AT TIME ZONE 'Asia/Taipei')"

# The tag field each category backs. All three are on every type below.
FIELDS = {"Genre Main": "genre_main", "Genre Sub": "genre_sub", "Label": "label"}

# Never recorded and never tagged by an alias (gated_types()).
GATED = ("h-comic", "h-game", "hentai")

# The kinds an alias in these categories reaches: a mode or a platform lands
# only in its own game category (alias_categories_for_kind).
KINDS = ("genre", "theme")

_EVERY = ("anime", "anime-movie", "movie", "tv-show", "cartoon", "manga", "book")
_A_AM_M = ("anime", "anime-movie", "manga")
_A_AM_M_B = ("anime", "anime-movie", "manga", "book")
_A_M = ("anime", "manga")
_A_M_B = ("anime", "manga", "book")

# (category, option, created here, the source values aliased to it, the media
# types it is used on), in the review's order.
ALIASES: tuple[tuple[str, str, bool, tuple[str, ...], tuple[str, ...]], ...] = (
    ("Genre Main", "冒險", False, ("Action & Adventure", "Adventure"), _EVERY),
    ("Genre Main", "動作", False, ("Action", "Action & Adventure"), _EVERY),
    ("Genre Main", "喜劇", False, ("Comedy",), _EVERY),
    ("Genre Main", "奇幻", False, ("Fantasy", "Sci-Fi & Fantasy", "Urban Fantasy"), _EVERY),
    ("Genre Main", "戲劇", False, ("Drama",), _EVERY),
    ("Genre Main", "神秘", True, ("Mystery",), _EVERY),
    ("Genre Main", "科幻", False, ("Sci-Fi", "Sci-Fi & Fantasy", "Science Fiction"), _EVERY),
    ("Genre Main", "恐怖", False, ("Horror",),
     ("anime", "anime-movie", "movie", "tv-show", "manga")),
    ("Genre Main", "音樂", False, ("Music",), ("anime", "anime-movie", "movie", "manga")),
    ("Genre Main", "戀愛", False, ("Love Polygon", "Love Status Quo", "Romance"),
     ("anime", "anime-movie", "movie", "manga", "book")),
    ("Genre Main", "超自然", False, ("Supernatural",),
     ("anime", "anime-movie", "movie", "tv-show", "manga", "book")),
    ("Genre Main", "運動", False, ("Sports", "Team Sports"), _A_AM_M),
    ("Genre Main", "懸疑", False, ("Suspense",), _A_AM_M_B),
    ("Genre Main", "異世界", False, ("Isekai",), _A_AM_M_B),
    ("Genre Main", "超能力", False, ("Super Power",), _A_AM_M_B),
    ("Genre Main", "太空", False, ("Space",), ("anime", "movie")),
    ("Genre Main", "偵探", False, ("Detective",), _A_M),
    ("Genre Main", "美食", False, ("Gourmet",), _A_M),
    ("Genre Main", "日常", False, ("Slice of Life",), _A_M_B),
    ("Genre Main", "轉生", False, ("Reincarnation",), _A_M_B),
    ("Genre Main", "偶像", False, ("Idols (Female)",), ("anime",)),
    ("Genre Main", "驚悚", True, ("Thriller",), ("movie",)),
    ("Genre Sub", "歷史", False, ("Historical", "History"),
     ("anime", "anime-movie", "movie", "manga")),
    ("Genre Sub", "犯罪", True, ("Crime", "Organized Crime"),
     ("anime", "movie", "tv-show", "manga")),
    ("Genre Sub", "機甲", True, ("Mecha",), _A_AM_M),
    ("Genre Sub", "神話", False, ("Mythology",), _A_AM_M),
    ("Genre Sub", "學校", True, ("School",), _A_AM_M_B),
    ("Genre Sub", "心理", True, ("Psychological",), _A_AM_M_B),
    ("Genre Sub", "軍事", False, ("Military",), _A_AM_M_B),
    ("Genre Sub", "不良少年", True, ("Delinquents",), _A_M),
    ("Genre Sub", "武士", True, ("Samurai",), _A_M),
    ("Genre Sub", "武術", True, ("Martial Arts",), _A_M),
    ("Genre Sub", "生存", False, ("Survival",), _A_M),
    ("Genre Sub", "職場", True, ("Workplace",), _A_M),
    ("Genre Sub", "萌妹", False, ("CGDCT",), _A_M),
    ("Genre Sub", "表演藝術", True, ("Performing Arts",), _A_M),
    ("Genre Sub", "魔法少女", True, ("Mahou Shoujo",), _A_M),
    ("Genre Sub", "百合", False, ("Girls Love",), _A_M),
    ("Genre Sub", "後宮", False, ("Harem",), _A_M_B),
    ("Genre Sub", "惡搞", False, ("Parody",), _A_M_B),
    ("Genre Sub", "遊戲", False, ("Video Game",), _A_M_B),
    ("Genre Sub", "政治", False, ("War & Politics",), ("anime", "tv-show")),
    ("Genre Sub", "戰爭", True, ("War", "War & Politics"), ("movie", "tv-show")),
    ("Genre Sub", "家庭", False, ("Family",), ("movie", "tv-show", "cartoon")),
    ("Genre Sub", "惡役千金", True, ("Villainess",), ("anime",)),
    ("Genre Sub", "比賽", True, ("Racing",), ("anime",)),
    ("Genre Sub", "逆後宮", True, ("Reverse Harem",), ("anime",)),
    ("Genre Sub", "醫療", True, ("Medical",), ("anime",)),
    ("Genre Sub", "西方", True, ("Western",), ("movie",)),
    ("Label", "時間穿越", True, ("Time Travel",), _A_AM_M_B),
    ("Label", "梗", True, ("Gag Humor",), _A_M),
    ("Label", "血腥", True, ("Gore",), _A_M),
    ("Label", "輕微色情", False, ("Ecchi",), _A_M_B),
    ("Label", "擦邊肉番", False, ("Erotica",), ("anime",)),
    ("Label", "寵物", True, ("Pets",), ("manga",)),
)

# (source value, the media types it is blocked on).
BLOCKS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("Award Winning", _A_AM_M),
    ("Otaku Culture", _A_AM_M),
    ("Showbiz", _A_AM_M),
    ("Adult Cast", _A_AM_M_B),
    ("Childcare", _A_M),
    ("High Stakes Game", _A_M),
    ("Vampire", _A_M),
    ("Strategy Game", _A_M_B),
    ("Animation", ("movie", "tv-show", "cartoon")),
    ("TV Movie", ("movie", "cartoon")),
    ("Kids", ("tv-show", "cartoon")),
    ("Combat Sports", ("anime",)),
    ("Crossdressing", ("anime",)),
)

# Review rows this revision does not apply, with why.
SKIPPED: tuple[tuple[str, str], ...] = (
    (
        "Genre Sub: Iyashikei -> 溫馨 / 療癒",
        "ambiguous - the review reads the cell as two options, 溫馨 and 療癒, "
        "while the vocabulary it was drawn from holds one value spelled "
        "'溫馨 / 療癒'; not applied, left for the owner",
    ),
)


def _norm(column: str) -> str:
    return f"lower(btrim({column}))"


_FIND_OPTION = sa.text(
    f"SELECT system_id FROM system_option "
    f"WHERE category = :category AND {_norm('value')} = lower(btrim(:value))"
)
_NEXT_SORT = sa.text(
    "SELECT coalesce(max(sort_order), -1) + 1 FROM system_option WHERE category = :category"
)
_INSERT_OPTION = sa.text(
    f"INSERT INTO system_option (system_id, category, value, sort_order, created_at, updated_at) "
    f"VALUES (gen_random_uuid(), :category, :value, :sort_order, {TAIPEI_NOW}, {TAIPEI_NOW}) "
    f"RETURNING system_id"
)
_SCOPES = sa.text("SELECT scope FROM system_option_scope WHERE option_id = :option_id")
_INSERT_SCOPE = sa.text(
    "INSERT INTO system_option_scope (option_id, scope) VALUES (:option_id, :scope)"
)
_FIND_ALIAS = sa.text(
    f"SELECT id FROM system_option_alias WHERE option_id = :option_id "
    f"AND source = '{ALL}' AND {_norm('value')} = lower(btrim(:value))"
)
_FIND_BLOCK = sa.text(
    f"SELECT id FROM system_option_alias WHERE option_id IS NULL "
    f"AND source = '{ALL}' AND {_norm('value')} = lower(btrim(:value))"
)
_INSERT_ALIAS = sa.text(
    "INSERT INTO system_option_alias (option_id, source, value) "
    "VALUES (:option_id, :source, :value) RETURNING id"
)
_ALIAS_TYPES = sa.text(
    "SELECT media_type FROM system_option_alias_type WHERE alias_id = :alias_id"
)
_INSERT_ALIAS_TYPE = sa.text(
    "INSERT INTO system_option_alias_type (alias_id, media_type) VALUES (:alias_id, :media_type)"
)
# The All-sourced mapped aliases of a value covering a media type, other than
# one option's: what an All block of the value on that type would contradict.
_MAPPED_ALL_COVERING = sa.text(
    f"""
    SELECT count(*) FROM system_option_alias a
    WHERE a.option_id IS NOT NULL AND a.source = '{ALL}'
      AND {_norm('a.value')} = lower(btrim(:value))
      AND (
        NOT EXISTS (SELECT 1 FROM system_option_alias_type t WHERE t.alias_id = a.id)
        OR EXISTS (SELECT 1 FROM system_option_alias_type t
                   WHERE t.alias_id = a.id AND t.media_type = :media_type)
      )
    """
)
_BLOCK_COVERING = sa.text(
    f"""
    SELECT count(*) FROM system_option_alias a
    WHERE a.option_id IS NULL AND a.source = '{ALL}'
      AND {_norm('a.value')} = lower(btrim(:value))
      AND (
        NOT EXISTS (SELECT 1 FROM system_option_alias_type t WHERE t.alias_id = a.id)
        OR EXISTS (SELECT 1 FROM system_option_alias_type t
                   WHERE t.alias_id = a.id AND t.media_type = :media_type)
      )
    """
)
# The media entries an All alias of the value limited to :types tags: every
# one that recorded the value as a genre or theme, of a covered ungated type,
# unless its own source has an alias row or a block of the value covering its
# type - that row, not the All alias, resolves it (resolve_rows).
_TARGETS = sa.text(
    f"""
    SELECT DISTINCT ON (sv.media_id) sv.media_id, sv.media_type
    FROM source_value sv
    WHERE {_norm('sv.value')} = lower(btrim(:value))
      AND sv.kind IN :kinds
      AND sv.media_type IN :types
      AND sv.media_type NOT IN :gated
      AND NOT EXISTS (
        SELECT 1 FROM system_option_alias a
        WHERE a.source = sv.source
          AND {_norm('a.value')} = {_norm('sv.value')}
          AND (
            NOT EXISTS (SELECT 1 FROM system_option_alias_type t WHERE t.alias_id = a.id)
            OR EXISTS (SELECT 1 FROM system_option_alias_type t
                       WHERE t.alias_id = a.id AND t.media_type = sv.media_type)
          )
      )
    ORDER BY sv.media_id
    """
).bindparams(
    sa.bindparam("kinds", expanding=True),
    sa.bindparam("types", expanding=True),
    sa.bindparam("gated", expanding=True),
)
_TAGGED = sa.text(
    "SELECT 1 FROM media_tag WHERE media_id = :media_id AND field = :field "
    "AND option_id = :option_id"
)
_INSERT_TAG = sa.text(
    f"""
    INSERT INTO media_tag (system_id, media_id, field, option_id, position, created_at, alias_id)
    SELECT gen_random_uuid(), :media_id, :field, :option_id,
           coalesce(max(position), -1) + 1, {TAIPEI_NOW}, :alias_id
    FROM media_tag WHERE media_id = :media_id AND field = :field
    """
)
_DISPLAY_NAME = sa.text("SELECT display_name FROM media WHERE system_id = :media_id")


def _ensure_option(bind, category, value, created_here, types, report) -> object:
    option_id = bind.execute(_FIND_OPTION, {"category": category, "value": value}).scalar()
    if option_id is not None:
        return option_id
    if not created_here:
        report.append(f"SKIP  {category} {value}: no such option here; its aliases are not added")
        return None
    sort_order = bind.execute(_NEXT_SORT, {"category": category}).scalar()
    option_id = bind.execute(
        _INSERT_OPTION, {"category": category, "value": value, "sort_order": sort_order}
    ).scalar()
    for scope in types:
        bind.execute(_INSERT_SCOPE, {"option_id": option_id, "scope": scope})
    report.append(f"CREATE option {category} {value}, offered on {', '.join(types)}")
    return option_id


def _ensure_alias(bind, category, option, option_id, value, types, report):
    """The option's All alias of `value`, created or widened to `types`, as
    the review page's Map does it; None when an All block of the value
    covers one of the types."""
    alias_id = bind.execute(_FIND_ALIAS, {"option_id": option_id, "value": value}).scalar()
    if alias_id is None:
        blocked = [
            t for t in types
            if bind.execute(_BLOCK_COVERING, {"value": value, "media_type": t}).scalar()
        ]
        if blocked:
            report.append(
                f"SKIP  alias all '{value}' -> {category} {option}: "
                f"blocked on {', '.join(blocked)}"
            )
            return None
        alias_id = bind.execute(
            _INSERT_ALIAS, {"option_id": option_id, "source": ALL, "value": value}
        ).scalar()
        for media_type in types:
            bind.execute(_INSERT_ALIAS_TYPE, {"alias_id": alias_id, "media_type": media_type})
        report.append(f"ALIAS all '{value}' -> {category} {option} on {', '.join(types)}")
        return alias_id
    have = [r[0] for r in bind.execute(_ALIAS_TYPES, {"alias_id": alias_id})]
    if have:
        added = [t for t in types if t not in have]
        for media_type in added:
            bind.execute(_INSERT_ALIAS_TYPE, {"alias_id": alias_id, "media_type": media_type})
        if added:
            report.append(
                f"WIDEN alias all '{value}' -> {category} {option} to {', '.join(added)}"
            )
    return alias_id


def _tag(bind, category, option, option_id, alias_id, value, types, report) -> None:
    """Tag what the alias reaches, and widen a scoped option to the tagged
    types - _map's work on the review page."""
    field = FIELDS[category]
    targets = bind.execute(
        _TARGETS,
        {"value": value, "kinds": list(KINDS), "types": list(types), "gated": list(GATED)},
    ).all()
    scopes = [r[0] for r in bind.execute(_SCOPES, {"option_id": option_id})]
    if scopes:
        for media_type in dict.fromkeys(t for _m, t in targets):
            if media_type not in scopes:
                bind.execute(_INSERT_SCOPE, {"option_id": option_id, "scope": media_type})
                scopes.append(media_type)
                report.append(f"SCOPE {category} {option} also offered on {media_type}")
    for media_id, media_type in targets:
        params = {"media_id": media_id, "field": field, "option_id": option_id}
        if bind.execute(_TAGGED, params).first() is not None:
            continue
        bind.execute(_INSERT_TAG, {**params, "alias_id": alias_id})
        name = bind.execute(_DISPLAY_NAME, {"media_id": media_id}).scalar()
        report.append(f"TAG   {media_type} '{name}' {field} += {option} (from '{value}')")


def _ensure_block(bind, value, types, report) -> None:
    block_id = bind.execute(_FIND_BLOCK, {"value": value}).scalar()
    have = [r[0] for r in bind.execute(_ALIAS_TYPES, {"alias_id": block_id})] if block_id else []
    if block_id is not None and not have:
        return  # blocked on every type already
    wanted = []
    for media_type in types:
        if media_type in have:
            continue
        if bind.execute(_MAPPED_ALL_COVERING, {"value": value, "media_type": media_type}).scalar():
            report.append(f"SKIP  block all '{value}' on {media_type}: an All alias maps it there")
            continue
        wanted.append(media_type)
    if not wanted:
        return
    if block_id is None:
        block_id = bind.execute(
            _INSERT_ALIAS, {"option_id": None, "source": ALL, "value": value}
        ).scalar()
    for media_type in wanted:
        bind.execute(_INSERT_ALIAS_TYPE, {"alias_id": block_id, "media_type": media_type})
    report.append(f"BLOCK all '{value}' on {', '.join(wanted)}")


def apply_alias_setup(bind) -> list[str]:
    """
    Apply the review to the database behind `bind` and return one line per
    thing it created, aliased, widened, tagged, blocked or skipped. A second
    run on the same database returns only the SKIP lines.

    Split out so the tests and scripts/alias_setup_dry_run.py run the SHIPPED
    statements: the dry run calls this in a transaction it rolls back.
    """
    report: list[str] = []
    for category, option, created_here, values, types in ALIASES:
        option_id = _ensure_option(bind, category, option, created_here, types, report)
        if option_id is None:
            continue
        for value in values:
            alias_id = _ensure_alias(bind, category, option, option_id, value, types, report)
            if alias_id is not None:
                _tag(bind, category, option, option_id, alias_id, value, types, report)
    for value, types in BLOCKS:
        _ensure_block(bind, value, types, report)
    for row, reason in SKIPPED:
        report.append(f"SKIP  {row}: {reason}")
    return report


def upgrade() -> None:
    for line in apply_alias_setup(op.get_bind()):
        logger.info(line)


def downgrade() -> None:
    # See `irreversible` above: what this added cannot be told from what was
    # already there.
    pass
