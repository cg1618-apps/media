"""The reviewed MAL and TMDB aliases - data only, no schema change

The owner's alias review of the MAL and TMDB genres and themes production
has recorded, applied in one pass:

- the options the review creates are created in their category, scoped as
  the review scopes them, after the category's last value. 太空 and 家庭,
  and the unaliased 超級英雄, 黑色幽默, 有創意 and LGBTQ, are created only
  when missing; when present they are only aliased and rescoped;
- every reviewed alias is added with source All, limited to the media types
  the option is used on. A value the review maps to two options is aliased
  to each;
- every media entry that recorded an aliased value is tagged with the option,
  as the Alias Review page's Map tags it: beside what the field holds,
  recording the alias;
- every option the review lists - aliased or not - has its scope rewritten
  to the review's: "Same as Usage" is the types it is used on, "All" is no
  scope rows. Every alias's types fall inside its option's review scope, so
  a tagged media entry's type is always one the option is offered on;
- the values the review blocks are blocked, with source All, on the media
  types it names.

Values the review left pending are not touched, and nor are the four game
categories, whose IGDB aliases are already set.

Idempotent: an option, alias, alias type, tag or block type that is already
there is left as it is and nothing is added twice, and a scope already as
the review has it is not rewritten. An option the review names as existing
but that this database does not hold is skipped, with its aliases and its
scope, and logged. `scripts/alias_setup_dry_run.py` lists what this would do
to a database without writing anything.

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
_NINE = _EVERY + ("comic", "game")

# The order a report lists media types in.
TYPE_ORDER = _NINE + GATED

# (category, option, created when missing, the source values aliased to it,
# the media types it is used on), in the review's order. The review's (new)
# options are created when missing, and so are 太空 and 家庭.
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
    ("Genre Main", "太空", True, ("Space",), ("anime", "movie")),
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
    ("Genre Sub", "溫馨 / 療癒", False, ("Iyashikei",), _A_M),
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
    ("Genre Sub", "家庭", True, ("Family",), ("movie", "tv-show", "cartoon")),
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

# The aliased options whose review scope is not their Used on ("Same as
# Usage"): () is "All", no scope rows.
SCOPE_OVERRIDES: dict[tuple[str, str], tuple[str, ...]] = {
    ("Genre Sub", "百合"): (),
    ("Label", "輕微色情"): _NINE,
    ("Label", "擦邊肉番"): _NINE,
}

# (category, option, scope) for the review's rows with no alias, in its order.
SCOPE_ONLY: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    *(("Genre Main", o, ("anime",)) for o in ("悲傷", "校園", "校園戀愛喜劇", "百合", "色情", "黑暗", "樂團")),
    ("Genre Sub", "超級英雄", ("movie", "tv-show")),
    *(
        ("Genre Sub", o, ("anime",))
        for o in ("中古奇幻", "勵志", "悠閒", "感人", "樂團", "熱血", "純愛", "青春", "黨爭")
    ),
    ("Genre Sub", "輕百合", ()),
    ("Genre Sub", "黑色幽默", ("tv-show",)),
    ("Label", "NSFW", _NINE),
    *(
        ("Label", o, ("anime",))
        for o in ("4:3比例", "中國動畫", "吃飯不宜觀看", "完結篇", "很多福利", "有創意", "韓國原作")
    ),
    ("Label", "原創", ("anime", "anime-movie")),
    ("Label", "戰鬥", ("anime", "anime-movie")),
    ("Label", "真人版", ("movie",)),
    ("Label", "LGBTQ", ("tv-show",)),
    ("Label", "有生之年", ("manga",)),
    *(("Label", o, ("game",)) for o in ("3A", "GOTY", "indie", "台灣製作", "多結局")),
    *(
        ("Label", o, ("anime",))
        for o in ("3D動畫", "前情提要", "小劇場", "打破第4道牆", "會跳OP", "有無修版", "泡麵番", "腦洞大開", "電波")
    ),
    *(("Label", o, ("anime", "anime-movie")) for o in ("冷門神作", "意識流", "碎片化敘事", "非常規美術")),
)


# The review's unaliased options created when a database lacks them, with
# their scope; every other unaliased one a database lacks is skipped.
SCOPE_ONLY_CREATED = frozenset(
    {
        ("Genre Sub", "超級英雄"),
        ("Genre Sub", "黑色幽默"),
        ("Label", "有創意"),
        ("Label", "LGBTQ"),
    }
)


def review_scopes() -> list[tuple[str, str, tuple[str, ...]]]:
    """(category, option, scope) for every option the review lists, aliased
    ones first; an empty scope is "All"."""
    aliased = [
        (category, option, SCOPE_OVERRIDES.get((category, option), types))
        for category, option, _new, _values, types in ALIASES
    ]
    return aliased + list(SCOPE_ONLY)


def _ordered(types) -> list[str]:
    return sorted(types, key=lambda t: (TYPE_ORDER.index(t) if t in TYPE_ORDER else len(TYPE_ORDER), t))


def _types_label(types) -> str:
    return ", ".join(_ordered(types)) if types else "all types"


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
_DELETE_SCOPES = sa.text("DELETE FROM system_option_scope WHERE option_id = :option_id")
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


def _ensure_option(bind, category, value, create, scope, report) -> object:
    option_id = bind.execute(_FIND_OPTION, {"category": category, "value": value}).scalar()
    if option_id is not None:
        return option_id
    if not create:
        report.append(
            f"SKIP  {category} {value}: no such option here; "
            f"its aliases and scope are not set"
        )
        return None
    sort_order = bind.execute(_NEXT_SORT, {"category": category}).scalar()
    option_id = bind.execute(
        _INSERT_OPTION, {"category": category, "value": value, "sort_order": sort_order}
    ).scalar()
    for media_type in scope:
        bind.execute(_INSERT_SCOPE, {"option_id": option_id, "scope": media_type})
    report.append(f"CREATE option {category} {value}, offered on {_types_label(scope)}")
    return option_id


def _rewrite_scope(bind, category, option, option_id, scope, report) -> None:
    """Set the option's scope rows to exactly `scope`; a scope already so is
    left untouched."""
    have = [r[0] for r in bind.execute(_SCOPES, {"option_id": option_id})]
    if set(have) == set(scope):
        return
    bind.execute(_DELETE_SCOPES, {"option_id": option_id})
    for media_type in scope:
        bind.execute(_INSERT_SCOPE, {"option_id": option_id, "scope": media_type})
    report.append(
        f"SCOPE {category} {option}: {_types_label(have)} -> {_types_label(scope)}"
    )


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
    """Tag what the alias reaches - _map's work on the review page. The
    option's scope is the review's, set by _rewrite_scope, and covers every
    type the alias does, so nothing here widens it."""
    field = FIELDS[category]
    targets = bind.execute(
        _TARGETS,
        {"value": value, "kinds": list(KINDS), "types": list(types), "gated": list(GATED)},
    ).all()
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
    thing it created, aliased, widened, tagged, rescoped, blocked or
    skipped. A second run on the same database returns only the SKIP lines.

    Split out so the tests and scripts/alias_setup_dry_run.py run the SHIPPED
    statements: the dry run calls this in a transaction it rolls back.
    """
    report: list[str] = []
    scopes = {(c, o): scope for c, o, scope in review_scopes()}
    aliased = set()
    for category, option, create, values, types in ALIASES:
        aliased.add((category, option))
        scope = scopes[(category, option)]
        option_id = _ensure_option(bind, category, option, create, scope, report)
        if option_id is None:
            continue
        for value in values:
            alias_id = _ensure_alias(bind, category, option, option_id, value, types, report)
            if alias_id is not None:
                _tag(bind, category, option, option_id, alias_id, value, types, report)
    for category, option, scope in review_scopes():
        if (category, option) in SCOPE_ONLY_CREATED:
            _ensure_option(bind, category, option, True, scope, report)
        option_id = bind.execute(_FIND_OPTION, {"category": category, "value": option}).scalar()
        if option_id is not None:
            _rewrite_scope(bind, category, option, option_id, scope, report)
        elif (category, option) not in aliased:
            report.append(
                f"SKIP  {category} {option}: no such option here; its scope is not set"
            )
    for value, types in BLOCKS:
        _ensure_block(bind, value, types, report)
    return report


def upgrade() -> None:
    for line in apply_alias_setup(op.get_bind()):
        logger.info(line)


def downgrade() -> None:
    # See `irreversible` above: what this added cannot be told from what was
    # already there.
    pass
