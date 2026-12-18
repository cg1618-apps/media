# Options: scopes, usage, aliases and writes

Last verified: 2026-12-16

How the rows of [Tier 2](system-options.md) behave. Three axes narrow a value:
scope says *which media types* it is offered on, usage says *for what*, and an
alias says *what an external source calls it*.

## Scopes

One vocabulary per category; each value carries the media types it is offered
in as `system_option_scope` rows. A value with **no** scope rows is offered
everywhere. `GET /api/options?scope=cartoon` and
`GET /api/options/{category}?scope=cartoon` return values that are unscoped
*or* scoped to that key, ordered by `category`, `sort_order`, `value`. Scopes
must be one of `MEDIA_TYPE_KEYS` (validated in `app/schemas/system.py`,
duplicates dropped).

**Tag scopes widen, never narrow.** Every tag write (`replace_tags`, so a
save, Fill, Replace, Autofill and Pull alike) runs `add_tag_scopes`
(`app/services/domain/options_extraction.py`): a value that carries any scope
row gains the media entry's type, and an unscoped value stays unscoped - a
first row would narrow it from every type to one, which is how an unscoped
`Disney+` used on one TV show would drop out of the Cartoon dropdown.

`extract_system_options` applies the same rule to every stored `media_tag`. It
is the Tag scopes part of each type's Sync (run once, after the last type, in
a multi-type run - `deferring_tag_scopes`) and runs after credit backfill. It
skips tags whose `field` is not in `TAG_FIELDS` or whose option no longer
exists, and two entries sharing a genre cannot insert a duplicate. Nothing but
an admin removes a scope row.

## Usage

`system_option_usage` (model `SystemOptionUsage`) narrows `Platform` further,
orthogonally to scope. A value with no usage rows serves both usages:

- `origin` (Fox, ABC, The CW, and the same growing set of broadcast-only
  networks for TV and cartoons): filtered out of every `media_source`
  access-row picker, still offered on `original_source` / `exclusive_source`.
- `watch`: the reverse.

**Usage is a `Platform`-only axis** (`USAGE_CATEGORIES` in
`app/utils/source_fields.py`): Platform is the one category that feeds two
pickers, so it is the only one a usage can narrow. The API refuses usage rows
on any other category, and the Add / Modify forms show `UsagePicker` only when
the category is Platform. Columns:
[data-model/vocabulary.md](../data-model/vocabulary.md#system_option_usage).
The `System Option Usage` sheet tab carries the rows to the other machine.

## Aliases

Values are stored in Chinese because that is what the pickers show, so a
source's English - MAL's and TMDB's genres and themes, IGDB's genres, themes,
modes and platforms - is a wire format resolved on the way in, ignoring case
and surrounding spaces. Recording, resolution, blocks, the categories that take
aliases with their sources and media types, and Backup / Pull are in
[systems/aliases.md](../systems/aliases.md); the rows in
[data-model/vocabulary.md](../data-model/vocabulary.md#system_option_alias).
What belongs to the vocabulary:

- **Absence is not permissive here**: a source value with no alias row is not
  "matched by everything", it cannot be resolved, and it waits as **pending**
  on the Alias Review page (`/alias-review`). No option is ever created from a
  source value by a fetch.
- **One value in another field for one type is two options**, one per
  category, each with an alias limited to its types.
- **Seven categories may carry aliases** (`ALIAS_CATEGORIES`,
  `app/utils/source_fields.py`). An alias on any other is a 422, `H Game Genre`
  and `H Game Theme` included: a gated type's vocabulary is hand-entered, and
  no source value is recorded for a gated entry. The list is code rather than
  an admin setting because an alias is only useful where a pipeline asks for
  one; left open, an admin could alias a value into `Comic Imprint` and watch
  it do nothing forever, with nothing to say why.
- **`source` must be one of `ALIAS_ROW_SOURCES`** - `all`, `igdb`, `mal` and
  `tmdb` - since a typo'd source saves happily and then never matches. There is
  no `steam`: the Steam sync writes columns only (prices, Metacritic score,
  playtime, achievements), so it never resolves a vocabulary value.
- **Two spellings of one alias.** Values are stored trimmed, and of one
  option's aliases no two of one source may differ only in case or surrounding
  spaces. The validator drops an exact repeat, since either copy is the same
  row, and refuses two spellings with a 422 naming both, since which one to
  keep is the admin's call. The same value under another source or on another
  option is allowed.
- **A value may be blocked on one type and mapped on another, never both on
  one type** (422).
- **Where the aliases come from.** The MAL and TMDB ones come from the owner's
  review of the values Fill recorded; every later value arrives as pending. The
  IGDB ones are seeded and cover every type, as every alias with no type rows
  does. All are editable by hand - a new console is exactly the case where
  waiting for a code change would be silly. Which family a console belongs to
  is **not** editable ([game platforms](game-platforms.md#game-platform-families-and-consoles)).

**Deleting a conversion** removes only the external name, never the value it
points at. There is no alias endpoint, so it is a `PUT` of the option without
that row (`optionWithoutAlias` in `frontend/src/components/forms/AliasPicker.jsx`),
matched on the `(source, value)` pair. The tags the alias gave read as set by
hand from then on (`media_tag.alias_id` is set to NULL). Once gone, a fetch
meeting that name records it as pending review.

Aliases are read on **`/aliases`** (Alias Conversion), edited under
**System → Alias** on Add / Modify, where the blocked values are too, and
settled on **`/alias-review`** for the values no alias resolves yet. See
[frontend/admin-pages.md](../frontend/admin-pages.md).

## The game vocabulary seed

`app/utils/game_vocabulary.py` holds `GAME_VOCABULARY` (the five tag
categories `Game Genre`, `Game Theme`, `Game Mode`, `Combat Mode` and
`Game Platform`, with their IGDB aliases), `GAME_REFERENCE_SOURCES` (`SteamDB`,
`HowLongToBeat`, `Metacritic`) and `GAME_SHARED_REFERENCE_SOURCES`
(`Official site` - a value the seed does not own, which only gains a `game`
scope). `seed_game_vocabulary` lives in code rather than in a revision because
the test fixtures call it too: the suite builds its schema with `create_all`
and never runs Alembic, so a seed buried in a revision could not be tested at
all. It is idempotent on every row.

**The seed refuses to scope a value it did not create.** Adding a `game` scope
to an already-shared unscoped value (`Wikipedia`, `Fandom wiki`) would
**narrow** it to games and silently remove it from every other media type's
picker. `_ensure_scope` therefore returns early for a value it did not create
that carries no scopes.

## Hidden values

Both reads apply the shared-record rule
([authorization/shared-and-gated.md](../authorization/shared-and-gated.md#shared-records)):

- A value every `media_tag` row of which is on a label-hidden entry, and that
  is scoped to no gated type the viewer can see, is left out for that viewer.
  A value used nowhere and scoped to no gated type stays.
- A scope naming a gated type the viewer cannot see is dropped from a visible
  value's `scopes`, and a `?scope=` naming one answers `[]`.

## Writes

`POST /api/options/`, `PUT /api/options/{id}` and `DELETE /api/options/{id}`
need `manage.catalog` (`require_manage_catalog`), the key of the Add and Modify
forms where an option is written, which `super` holds and the admin does not.
`manage.options`, the Note pages' key, opens only reads.

- Add and update reject a value the category already holds, ignoring case and
  surrounding spaces (`uq_system_option_value_normalised`), with a 400.
- Update replaces the scope, usage and alias lists wholesale with the ones in
  the payload. Alias rows are diffed by source and value, so a row that stays
  keeps its id and the provenance of the tags it gave. A common option keeps
  its scope rows ([Common option scopes](kinds.md#common-option-scopes)).
- Delete cascades to the scope rows and is not recorded in Data History.

Scopes are edited under System → System Option on Add / Modify
(`frontend/src/components/forms/ScopePicker.jsx`), beside `UsagePicker.jsx` and
`AliasPicker.jsx`, for every category but a common option, whose scope is its
category's.
