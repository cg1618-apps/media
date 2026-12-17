# The vocabulary: `app/utils/credit_roles.py`

Last verified: 2026-12-16

Shaped like `relation_kinds.py` — a frozen dataclass per entry, a dict keyed by
the stored value, tuple of keys for validation.

## `CREDIT_ROLES` (values of `media_credit.role`)

| key | label | target | media types |
|---|---|---|---|
| `studio` | Studio | studio | anime, anime-movie, game, h-game (its only credit), hentai |
| `publisher` | Publisher | publisher | anime, anime-movie, manga, book, comic, game |
| `director` | Director | person | anime, anime-movie, movie, game, hentai |
| `producer` | Producer | person | anime |
| `composer` | Music / Composer | person | anime, game |
| `author` | Author | person | manga, book, comic, h-comic, hentai |
| `illustrator` | Illustrator | person | manga, book, comic, h-comic |
| `club` | Club | person | h-comic |
| `seiyuu` | Seiyuu 聲優 | person | anime, anime-movie, hentai, game |
| `cosplayer` | Cosplayer | person | none |

**`cosplayer` is credited on no media type.** A person is filed under it with
a `person_role` row whose `scope` is NULL, and that is the only way to hold it:
`legal_scopes("cosplayer")` is empty, so every scope is a 422. No entry form
carries a cosplayer field, no sheet tab a cosplayer column, and
`credit_roles_for()` returns it for no type. It is still a person type
everywhere people are listed: the person library's Type filter, the admin
Modify / Delete sub-tabs, `/api/person/role-scopes` (as `[]`),
`/api/person/role-counts` and `/api/constants`' `person_role`. An empty scope
list is not "every scope hidden" (`only_for` is false on an empty set), so
the role hides from nobody, as a role naming no gated type should; a
cosplayer is hidden only by the person's own content rating and credits, like
any person.

**`club` is the circle an h-comic comes out of.** Studio-like as an idea, an
author as a schema: a `person` row, so a club and its artists live in one
table and `person_membership` can link them. Its only scope is `h-comic`, the
gated type, which is what hides a club created before its first credit from a
session that cannot see h-comic (a scope naming a gated type is a connection -
see [authorization/shared-and-gated.md](../../authorization/shared-and-gated.md#shared-records)).

**`target` is a three-value axis, not a person/company boolean**: `"person"`,
`"studio"` or `"publisher"`. **Anything reading it as "studio else person" is
a latent bug** — a publisher credit reaching that `else` silently mints a
`Person`. `credits.py` dispatches through a `{target: resolver}` /
`{target: column}` pair instead, so a fourth target is a one-line change and
nothing falls through to person.

**`seiyuu` is a `CreditRole` whose credits are not stored in
`media_credit`.** `CreditRole` carries a `credited_via` field, `"media_credit"`
for every other role and `"character_casting"` for `seiyuu`. `credit_roles_for()`
filters to `credited_via == "media_credit"`, so `/api/credits` and the sheet
link-column builder never ask `media_credit` for seiyuu rows that will never
exist there — a seiyuu's actual work lives in `character_casting_voice`, under
the castings it voices, and is read through `/api/casting` instead. `seiyuu`
still counts toward `PERSON_ROLES`
(so it appears in dropdowns and under the person library's 聲優 type) and toward
`CREDIT_ROLE_KEYS`, so every `CREDIT_ROLES` / `CREDIT_ROLE_KEYS` call site
needs auditing for the same "lives in media_credit" assumption — the one
filter in `credit_roles_for()` is not assumed to catch every site. See
[Character and character_casting](characters.md#character-and-character_casting) below for
the table and the reasoning.

**One vocabulary, not two.** Credit roles and person roles are the same person
keys — six plus `seiyuu` and `cosplayer`, plus the two company keys `studio`
and `publisher` — so `media_credit.role` and `person_role.role` (where they
store rows at all) store the same strings, and `PERSON_ROLES` is `CREDIT_ROLES`
filtered to `target == "person"`, `seiyuu` and `cosplayer` included, minus
both company keys.

**Labels are derived, not stored.** `credit_label(role, media_type)` is the
single owner of the reader-facing word: the same `author` credit reads 原作 on
a manga, Author on a book and Writer on a comic, and `illustrator` reads 作畫 /
Illustrator / Artist / 繪師 on manga / book / comic / h-comic. A small `{(role, media_type): label}` override map falls
back to `CreditRole.label`; nothing else in the codebase — no page, no form —
may hard-code these words.

`publisher` is the role that leans hardest on this: one vocabulary, six
reader-facing words. It reads **台灣代理商** on an anime or anime movie and
**台灣出版社** on a manga or book — both name a *Taiwanese* licensor — while a
comic's publisher is the work's original one (Marvel), so it reads **出版商**
without the 台灣, and a game's reads **發行商**. All six types have an override,
so the role's own `"Publisher"` label is never rendered; it survives only for
admin tooling that holds no media type. "Publisher / Distributor" names the
concept in code comments and never reaches a reader.

**Scope is the media type.** A person role's scope is a hyphenated
media-type key, or NULL for a role held in no media type.
`legal_scopes(role)` returns the media types a role may be held in - its
credited `media_types`, then its `extra_scopes` - and both `PersonRoleIn` and the admin form read it, so a
form cannot offer — and the API cannot store — a pair like (composer, manga)
that names a credit which does not exist.

## `TAG_FIELDS` (values of `media_tag.field`)

| key | label | `system_option.category` | media types |
|---|---|---|---|
| `genre_main` | Genre Main | Genre Main | anime, anime-movie, movie, tv-show, cartoon, manga, book, comic |
| `genre_sub` | Genre Sub | Genre Sub | anime, anime-movie, movie, tv-show, cartoon, manga, book, comic |
| `label` | Label | Label | anime, anime-movie, movie, tv-show, cartoon, manga, book, comic, game |
| `original_source` | Original Source (labelled Exclusive Source on movie) | Platform | tv-show, cartoon, movie, h-comic (the KR official source) |
| `exclusive_source` | Exclusive Source (single-valued; needs an available `main` access row on the same Platform option, matched by `option_id` - `exclusive_source_problem` in `sources.py`) | Platform | anime, anime-movie |
| `serialization_platform` | Serialization Platform | Serialization Platform | manga, book |
| `comic_imprint` | Imprint | Comic Imprint | comic |
| `comic_continuity` | Continuity | Comic Continuity | comic |
| `comic_era` | Era | Comic Era | comic |
| `comic_event` | Events | Comic Event | comic |
| `game_genre` / `game_theme` | Genre / Theme | Game Genre / Game Theme | game |
| `game_mode` / `combat_mode` / `game_platform` | Mode / Combat Mode / Platform | Game Mode / Combat Mode / Game Platform | game |
| `exclusive_platform` | Exclusive Source (single-valued; the one platform family a game is exclusive to) | Exclusive Platform | game |
| `h_game_genre` / `h_game_theme` | Genre / Theme | H Game Genre / H Game Theme | h-game |
| `h_genre_plot` | Genre Plot | H Genre Plot | h-comic, h-game, hentai |
| `h_genre_appearance` | Genre Appearance | H Genre Appearance | h-comic, h-game, hentai |
| `h_genre_relation` | Genre Relation | H Genre Relation | h-comic, h-game, hentai |

**Three Label values are not ordinary tags.** NSFW, 輕微色情 and 擦邊肉番 are
kept in step with the content labels `nsfw`, `ecchi` and `erotica`
([R9](../../business-logic/R09-labels-and-gated-types.md#labels-and-their-matching-tags-kept-in-step));
the code is `app/services/domain/label_tags.py`. Each is scoped to all nine
Label-field types. 很多福利 and the rest are ordinary tags.

The three H genre vocabularies are admin-managed and shared by the gated
types - one vocabulary per axis, not one per type; they serve gated types
alone, so a value is hidden from a session that can see none of them.

**Gated and ungated genre vocabularies are separate.** h-game's genre and
theme are its own fields, `h_game_genre` and `h_game_theme`, reading the
gated `H Game Genre` and `H Game Theme`; `game_genre` and `game_theme` serve
game alone. So no h-game ever shares a genre value, its usage count or its
picker with a game, and the two H Game categories, serving h-game alone, are
a connection of every value in them: a value is hidden from a session that
cannot see h-game whatever its scopes or uses (`gated_tag_categories`,
derived from `TAG_FIELDS`). `Game Genre` and `Game Theme`, serving only the
ungated game, keep the ordinary rule - a value is hidden only through its
uses and gated scopes. The H Game two carry **no aliases** and are
hand-entered: h-game is a gated type, and the alias layer records and tags
nothing for a gated entry ([aliases.md](../aliases.md)), so IGDB tags an h-game
with nothing and never creates a value from an IGDB name; DLsite writes no
genre. A value typed into the H-Game form is
created by `resolve_option` on save, like any tag value.

No h-comic, h-game or hentai credit or tag has a legacy sheet header, so
each travels under its own key, in the sheet and the API alike
(`illustrator`, `author`, `club`, `original_source`, `studio`, `director`,
`h_game_genre`, `h_game_theme`, `h_genre_*`). Pull alone also reads an older
H-Game tab's `game_genre` and `game_theme` columns into `h_game_genre` and `h_game_theme`,
when the sheet carries no column under the current key
(`OLDER_SHEET_HEADERS` and `older_sheet_headers` in
`app/utils/credit_roles.py`). Backup never writes them.

**Hentai shares anime's studio and director.** Both roles gain the `hentai`
scope rather than a hentai-only role, so a studio credited on a mainstream
anime and on a hentai is one studio row. The shared-record rule then does the
rest: credited only on hentai, it is hidden with them; credited on an anime
too, it stays visible through that anime, with the hentai credit omitted.

**Hentai shares h-comic's author.** The `author` role gains the `hentai`
scope for the same reason: a hentai and the h-comic it adapts name the same
writer, so one person row carries both credits and their page lists both. It
reads **Author** on a hentai, as on an h-comic - neither has a label override.
A session that sees h-comic but not hentai sees that person through the
h-comic, with the hentai credit and the `author|hentai` role omitted; one
credited only on hentai is hidden with it.

`FILTER_ONLY_CATEGORIES = ("Reference Source",)` exists as a vocabulary but
backs no tag field: it is the `main` rows of the `reference` source kind.
**There is no `publisher_tw` or
`comic_publisher` TagField**: a publisher names an outside company rather than
a fact about the work, so it is a `publisher` credit on `media_credit`. The
sheet shape is unaffected — `LEGACY_SHEET_COLUMN` maps the credit back onto
the header.
`OPTION_CATEGORIES` = every TagField category, the two character tag
categories (`CHARACTER_OPTION_CATEGORIES`), the filter-only one, the note
registry's and the common options no section names.
Helpers: `credit_roles_for(media_type)`, `tag_fields_for(media_type)`.

## `LEGACY_SHEET_COLUMN` — the header trap

Keyed by `(media_type, key)`, **not** by key alone, because the same key can
have a different legacy header per type: the one `publisher` credit writes
under `distributor_tw` on anime and anime-movie, `publisher_tw` on manga and
book, and `publisher` on comic and game. Other renames:
`composer → music`, manga's `author → author_plot` and `illustrator →
author_draw`, book's `author → author` and `illustrator → illustrator`,
comic's `author → writer` and `illustrator → artist`, `comic_* → publisher /
imprint / continuity / era / events`. `tests/unit/test_credit_roles.py`
asserts every header against a hand-written table. A pair absent from the map (movie
`original_source`, `label` on every type, `genre_main` / `genre_sub` on every
type but anime) uses the key itself as header.
`sheet_column_for(media_type, key)` is the single accessor; the same names are
used as the entry payload attributes (below), so the API edge, the form state
and the sheets share one vocabulary.
