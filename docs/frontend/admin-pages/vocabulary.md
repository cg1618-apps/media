# Options and aliases

Last verified: 2026-12-16

## /options (`SystemOptions.jsx`)

Rules: [P2](../../business-logic/P2-editors.md#system-options-page).

Read-only, in four tiers. The page has no description under its title; each tier
carries one note saying where its lists are edited.

| Tier | Title | Holds | Edited |
|---|---|---|---|
| 1 | Internal Keys | every `/api/constants` list, the ungrouped ones under **Other** included, then an **Entities** table | in code; entity records on their own Add / Modify tabs |
| 2 | System Options | the `system_option` categories of the Options sub-tab | System → System Option → Options on Add / Modify |
| 3 | Tags | the categories in `TAG_CATEGORIES` | the Tags sub-tab |
| 4 | Common Options | the categories in `COMMON_OPTION_CATEGORIES` | the Common Options sub-tab |

Tiers 2-4 are one table split the way
[the Add / Modify sub-tabs](add-system-tabs.md#options-tab) split it
(`categoriesForSubTab`), so the page and the forms agree on where a category
lives. The page's tiers are its own arrangement; [options.md](../../options.md)
defines the three architectural ones (code, `system_option`, entity tables) that
the first tier and the other three map onto.

### Entities

The rows `/api/options/entity-records` serves, one per record kind - Studio,
Publisher, each person role (Director, Producer, Music / Composer, Author,
Illustrator, Club, Seiyuu) and Character - with its label, table and role, scopes
and count.

- The route - like `/aliases` and `/external-apis` - asks `manage.options`,
  because the admin holds none of the entity view keys, and returns no record's
  name.
- A role that exists only for a gated type the session cannot see (Club) is not
  served, so it is not drawn, and a hidden type is no row's scope.

### Groups

No tier is one alphabetical wall: `lib/optionsPageGroups.js` sorts each into
named groups, with everything unclaimed under a final **Other**.

- **Tier 1** (`TIER1_GROUPS`, keyed by enum name): **Franchise**, **Media Type**
  (`media_type`, `person_role`), **Entry Type** (the "what kind of work is this"
  lists), **Entities**, **Region**, **Publication Status**, **My Progress**,
  **Game**, **Production Status**, then Other. It files the game lists by the
  question they answer (`game_release_status` under Publication Status,
  `playing_status` under My Progress) and keeps only the game_copy vocabularies
  in Game. The three category lists (`option_categories`, `tag_categories`,
  `common_option_categories`, `TIER1_HIDDEN_KEYS`) are not shown: the split of
  tiers 2-4 already is what they say.
- **Tiers 2-4** (`TIER2_GROUPS`, keyed by `system_option.category`): Tags, Game,
  **H Game**, **H Genre**, Comic, Source & Platform, **Character**, then the
  common options' **Note Suggestion**, **Music**, **Guides and Notes**, **Needs
  Work** and **Studio & Publisher** - each tier showing the groups whose
  categories it holds. Publishers and distributors are not among them: they are
  entities.

A group the data leaves with a single member is demoted into Other rather than
printed as a heading over one card; a group declared with one member is the
exception, and stands whenever its category is present. Grouping is presentation
only - no business logic reads it. The
[category picker](add-system-tabs.md#the-category-picker) arranges its dropdown
with the same `groupTier2Categories`.

The left-hand section index lists the tiers and their group headings, not every
card and table; cards and tables keep their ids for saved links.

Each category table numbers its values by position in the dropdown, 1 to n - not
by the stored `sort_order`, which most rows leave at 0. A category of more than
ten values shows its first ten and a **Show all (n)** button that opens every
value in a popup.

## /aliases (`Aliases.jsx`)

Read-only, and the inverse of `/options`: that page answers "what values does
this category offer?", this one answers the question Fill actually asks - "IGDB
just said *Role-playing (RPG)*; what does that become?". Both read the same
`GET /api/options/?limit=5000`; `lib/aliasGroups.js` turns the rows into source
-> category -> rows.

- A category appears under a source only if at least one of its values carries a
  row for it - otherwise every category would list under `igdb` with all its
  values unconverted, which says nothing.
- Within a listed category **every value is a row**, in the vocabulary's own
  order (so Game Platform's main platforms come first): one row per alias, and a
  value with none reads **No conversion - set by hand**. Those are the gap the
  page exists for, invisible from the options side.
- There is no scopes column. An **On** column names the media types a conversion
  is limited to, or *every type*.
- Last, a **Blocked** table lists every block from `GET /api/aliases/blocked` -
  source, the source's value and the types it is blocked on - drawn only when
  there is one.

**Game Platform stores two values.** A console arrives with its main platform,
main platform first
([options/game-platforms.md](../../options/game-platforms.md#game-platform-families-and-consoles)),
so IGDB's `Android` is stored as `Mobile, Android`. A short note above that
table says so, and **What it becomes** lists the stored values minus the one
that only repeats the API's name: `Android` reads `Mobile`, `PlayStation 4`
reads `PlayStation, PS4`. A value left alone (a main platform) is shown even
when it repeats the name.

## /alias-review (`AliasReview.jsx`)

The source values no alias resolves yet, and the three actions that settle one:
**Map**, **New option** and **Block**. What each changes and refuses, and the
preview, are in
[systems/aliases/review.md](../../systems/aliases/review.md). The route asks
`manage.options`, as `/api/aliases` does; the page is listed under the **System**
tab with a count badge.

**Layout**: a header with the pending count (`GET /api/aliases/pending`), then
one table per source and kind (`MAL genre`, `MAL theme`, `TMDB genre`, `IGDB
genre`, ...), in the API's order. A row is the value, **Seen on** (the entry
count, a button that opens links to the entries, each labelled with its type),
the types as chips, when it was last seen, and the three actions. Nothing pending
reads *Nothing is pending*.

**The action form** opens in a dialog whose confirm reads **Preview**:

| Field | Map | New option | Block |
| --- | --- | --- | --- |
| Category | those the value's kind may land in and its source may alias into | the same | none |
| Value | a checkbox per value of that category | the new value, starting at the source's spelling | none |
| Source | All first, and the default, then the value's own source, each only where the category takes it - a game category offers IGDB alone | the same | keeps the value's own |
| Media types | the category's types, none on a game category (it is on game alone); starts at none (*every type*), or at the types it is pending on when the value is blocked somewhere | the same | starts at the types it is pending on; needs at least one |

- The category starts at `defaultCategory` (`lib/aliasReview.js`): Game Genre or
  Game Theme for a value seen on games alone, Game Mode or Game Platform for a
  mode or a platform, Genre Main otherwise.
- Changing the category keeps the chosen source when the new category takes it
  and falls back to the first otherwise.
- A value blocked somewhere says on which types.

**The preview** opens a second dialog listing what would change; its confirm
carries the action out, and cancelling it returns to nothing written. A refusal
(a 422) is shown as a toast. After an action the pending list, the options lists
and the nav badge are read again.
