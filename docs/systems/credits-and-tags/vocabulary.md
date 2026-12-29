# The vocabulary: `app/utils/credit_roles.py`

Last verified: 2026-12-29

Shaped like `relation_kinds.py` — a frozen dataclass per entry, a dict keyed by
the stored value, tuple of keys for validation.

Every role and tag field, with its label, its target or category and its media
types, is in [options/credits-and-tags.md](../../options/credits-and-tags.md),
with what `target`, scope and the gated categories mean. This page holds what
to know when reading or changing the code.

## `CREDIT_ROLES` (values of `media_credit.role`)

**`cosplayer` is credited on no media type.** A person is filed under it with
a `person_role` row whose `scope` is NULL, and that is the only way to hold it:
`legal_scopes("cosplayer")` is empty, so every scope is a 422. It is still a person type
everywhere people are listed: the person library's Type filter, the admin
Modify / Delete sub-tabs, `/api/person/role-scopes` (as `[]`),
`/api/person/role-counts` and `/api/constants`' `person_role`. An empty scope
list is not "every scope hidden" (`only_for` is false on an empty set), so
the role hides from nobody, as a role naming no gated type should; a
cosplayer is hidden only by the person's own content rating and credits, like
any person.

**`club` is the circle an h-comic comes out of.** Studio-like as an idea, an
author as a schema. Its only scope is the gated `h-comic`, which is what hides a club created before its first credit from a
session that cannot see h-comic (a scope naming a gated type is a connection -
see [authorization/shared-and-gated.md](../../authorization/shared-and-gated.md#shared-records)).

**`target` is a three-value axis, not a person/company boolean.** Anything
reading it as "studio else person" is a latent bug: a publisher credit
reaching that `else` silently mints a `Person`. `credits.py` dispatches
through a `{target: resolver}` / `{target: column}` pair instead, so a fourth
target is a one-line change and nothing falls through to person.

**`seiyuu` is a `CreditRole` whose credits are not stored in
`media_credit`.** `credited_via` says so, and `credit_roles_for()` filters on
it; the work itself is read through `/api/casting`. `seiyuu` still counts
toward `PERSON_ROLES` and `CREDIT_ROLE_KEYS`, so every `CREDIT_ROLES` /
`CREDIT_ROLE_KEYS` call site needs auditing for the same "lives in
media_credit" assumption — the one filter in `credit_roles_for()` is not
assumed to catch every site. The table and the reasoning are in
[Character and character_casting](characters.md#character-and-character_casting).

**Labels are derived, not stored.** `credit_label(role, media_type)` is the
single owner of the reader-facing word. A small `{(role, media_type): label}`
override map falls back to `CreditRole.label`; nothing else in the codebase —
no page, no form — may hard-code these words.

**Scope is the media type.** A person role's scope is a hyphenated
media-type key, or NULL for a role held in no media type.
`legal_scopes(role)` returns the media types a role may be held in - its
credited `media_types`, then its `extra_scopes` - and both `PersonRoleIn` and the admin form read it, so a
form cannot offer — and the API cannot store — a pair like (composer, manga)
that names a credit which does not exist.

## `TAG_FIELDS` (values of `media_tag.field`)

**Three Label values are not ordinary tags.** NSFW, 輕微色情 and 擦邊肉番 are
kept in step with the content labels `nsfw`, `ecchi` and `erotica`
([R9](../../business-logic/R09-labels-and-gated-types.md#labels-and-their-matching-tags-kept-in-step));
the code is `app/services/domain/label_tags.py`. 很多福利 and the rest are
ordinary tags.

**`exclusive_source` and `exclusive_platform` are single-valued.** The first
goes with an available `main` access row on the same Platform option, matched by
`option_id`: writing the tag writes the row (`ensure_exclusive_source_row` in
`sources.py`), and writing the sources alone may not take it away
(`exclusive_source_problem`). The second is the one
platform family a game is exclusive to.

**Gated and ungated genre vocabularies are separate.** No h-game ever shares a
genre value, its usage count or its picker with a game
([why, and what hides them](../../options/credits-and-tags.md)). The alias
layer records and tags nothing for a gated entry ([aliases.md](../aliases.md)),
so a value typed into the H-Game form is the only way one is made:
`resolve_option` creates it on save, like any tag value.

**Every gated credit and tag travels under its own key**, in the sheet and the
API alike, because none has a legacy sheet header. Pull alone also reads an
older H-Game tab's `game_genre` and `game_theme` columns into `h_game_genre`
and `h_game_theme`, when the sheet carries no column under the current key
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
There is no `publisher_tw` or `comic_publisher` TagField: a publisher is a
credit, and `LEGACY_SHEET_COLUMN` maps it back onto the header.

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
used as the entry payload attributes, so the API edge, the form state
and the sheets share one vocabulary.
