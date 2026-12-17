# Options and aliases

Last verified: 2026-12-16

## /options (`SystemOptions.jsx`)

Behaviour: [P2](../../business-logic/P2-editors.md#system-options-page).

Read-only, in four tiers. The page has no description under its title; each
tier carries one note saying where its lists are edited.

| Tier | Title | Holds | Edited |
|---|---|---|---|
| 1 | Internal Keys | every `/api/constants` list, the ungrouped ones under **Other** included, then an **Entities** table | in code; entity records on their own Add / Modify tabs |
| 2 | System Options | the `system_option` categories of the Options sub-tab | System → System Option → Options on Add / Modify |
| 3 | Tags | the categories in `TAG_CATEGORIES` | the Tags sub-tab |
| 4 | Common Options | the categories in `COMMON_OPTION_CATEGORIES` | the Common Options sub-tab |

Tiers 2-4 are one table split the way the Add / Modify sub-tabs split it
(`groupOptionTiers`, over `categoriesForSubTab` in
`lib/optionCategoryGroups.js`), so the page and the forms agree on where a
category lives without either listing category names. The page's tiers are
its own arrangement; [options.md](../../options.md) defines the three
architectural ones (code, `system_option`, entity tables) that the first
tier and the other three map onto.

**Entities** draws the rows `/api/options/entity-records` serves, one per
record kind - Studio, Publisher, each person role (Director, Producer,
Music / Composer, Author, Illustrator, Club, Seiyuu) and Character - with its
label, table and role, scopes and count; the page holds no row, label or note
of its own. The route - like `/aliases` and `/external-apis` - asks
`manage.options`, because the admin holds none of the entity view keys, and
returns no record's name. A role that exists only for a gated type the
session cannot see (Club) is not served, so it is not drawn, and a hidden
type is no row's scope.

No tier is one alphabetical wall: `lib/optionsPageGroups.js` sorts each into
named groups, with everything unclaimed under a final **Other**. Tier 1
(`TIER1_GROUPS`, keyed by enum name) reads **Franchise**, **Media Type**
(`media_type`, `person_role`), **Entry Type** (the "what kind of work is
this" lists), **Entities**, **Region**, **Publication Status**, **My
Progress**, **Game**, **Production Status**, then Other. It files the game
lists by the question they answer (`game_release_status` under Publication
Status, `playing_status` under My Progress) and keeps only the game_copy
vocabularies in Game. The three category lists (`option_categories`,
`tag_categories`, `common_option_categories`, `TIER1_HIDDEN_KEYS`) are not
shown: the split of tiers 2-4 already is what they say. Entities is drawn
whatever `/api/constants` serves. Tiers 2-4 (`TIER2_GROUPS`, keyed by
`system_option.category`) read as Tags, Game, **H Game**, **H Genre**, Comic, Source &
Platform, **Character**, then the common options' **Note Suggestion**,
**Music**, **Guides and Notes**, **Needs Work** and **Studio & Publisher** - each tier showing the
groups whose categories it holds. Publishers and distributors are not among
them: they are entities.

A group the data leaves with a single member is demoted into Other rather
than printed as a heading over one card; a group declared with one member is
the exception, and stands whenever its category is present. The left-hand
section index lists the tiers and their group headings, not every card and
table; individual cards and tables keep their ids for saved links, but only
the tiers and their groups carry `data-section-anchor`, since those are the
entries the index can highlight. Grouping is presentation only - no business
logic reads it. `TIER2_GROUPS` is not this page's alone: the Add / Modify /
Delete category picker (`forms/OptionCategorySelect.jsx`) arranges its
dropdown with the same `groupTier2Categories`.

Each category table numbers its values by position in the dropdown, 1 to
n - not by the stored `sort_order`, which most rows leave at 0. A category
of more than ten values (`VISIBLE_VALUES`) shows its first ten and a **Show
all (n)** button that opens every value in a popup; Escape, Close or a click
outside closes it.

## /aliases (`Aliases.jsx`)

Read-only, and the inverse of `/options`: that page answers "what values does
this category offer?", this one answers the question Fill actually asks -
"IGDB just said *Role-playing (RPG)*; what does that become?". Both read the
same `GET /api/options/?limit=5000`; `lib/aliasGroups.js` turns the rows inside
out into source -> category -> rows of `{external, value, family, types}`.

A category appears under a source only if at least one of its values carries a
row for it - otherwise every category would list under `igdb` with all its
values unconverted, which says nothing. Within a listed category **every value
is a row**, in the vocabulary's own order (so Game Platform's main platforms
come first): one row per alias, and a value with none reads **No conversion -
set by hand**. Those are the gap the page exists for, invisible from the
options side. There is no scopes column. An **On** column names the media
types a conversion is limited to, or *every type*. Last, a **Blocked** table
lists every block from `GET /api/aliases/blocked` - source, the source's
value and the types it is blocked on - drawn only when there is one.

## /alias-review (`AliasReview.jsx`)

The source values no alias resolves yet, and the three actions that settle
one. `manage.options`, the key `/api/aliases` and the route ask; listed under
the **System** tab with a count badge. The rules behind every action are
[systems/aliases.md](../../systems/aliases.md).

- **Reads** `GET /api/aliases/pending` (`useAliasPending`,
  `api/mutations/useAliasReview.js`) and, for the Map form's option list,
  `GET /api/options/?limit=5000`.
- **Layout**: a header with the pending count, then one table per source and
  kind (`pendingSections`, `lib/aliasReview.js`: `MAL genre`, `MAL theme`,
  `TMDB genre`, `IGDB genre`, ...), in the API's order. A row is the value,
  **Seen on** (the entry count, a button that opens a row of links to the
  entries, each labelled with its type), the types as chips, when it was last
  seen, and **Map**, **New option** and **Block**. Nothing pending reads
  *Nothing is pending*.
- **The action form** opens in a dialog whose confirm reads **Preview**.
  Map offers a category - the ones the value's kind may land in and its
  source may alias into (`categoriesForKind(kind, source)`), starting at `defaultCategory`: Game Genre or Game
  Theme for a value seen on games alone, Game Mode or Game Platform for a mode
  or a platform, Genre Main otherwise - and a checkbox per value of that
  category. New option offers the category and the new value, starting at the
  source's spelling. Map and New option both offer a **Source**
  (`reviewSourcesFor(category, source)`): All first, and the default, then
  the value's own source, each only where the category takes it - a game
  category offers IGDB alone. Changing the category keeps the chosen source
  when the new category takes it and falls back to the first otherwise. Block
  keeps the value's own source. Every form has the media type chips - on Map and New
  option the chosen category's types (`aliasTypesFor`), and none on a game
  category, which is on game alone: Map and New option
  start at none (*every type*) unless the value is blocked somewhere, when
  they start at the types it is pending on; Block starts at those types and
  needs at least one. A value blocked somewhere says on which types.
- **The preview** - the same request with `preview: true` - opens a second
  dialog listing what would change (`previewLines`): a new option and its
  scope, each option's scope additions, the tags added and to how many
  entries, or for a block the tags removed and each alias narrowed or
  deleted. Its confirm carries the action out; cancelling it returns to
  nothing written. A refusal (a 422) is shown as a toast.
- **After an action** the pending list and every options list are refetched,
  and the nav badge reads its count again (`announceAliasReviewChanged`).

**Game Platform stores two values.** A console arrives with its main platform,
main platform first (`with_platform_families`, see
[options/game-platforms.md](../../options/game-platforms.md#game-platform-families-and-consoles)), so IGDB's
`Android` is stored as `Mobile, Android`. A short note above that table says
so, and **What it becomes** (`storedValues`) lists the stored values minus the
one that only repeats the API's name: `Android` reads `Mobile`, `PlayStation 4`
reads `PlayStation, PS4`. A value left alone (a main platform) is shown even
when it repeats the name.
