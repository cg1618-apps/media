# Add page: system option and alias tabs

Last verified: 2026-12-25

The vocabulary itself is in [options.md](../../options.md) and
[options/system-options.md](../../options/system-options.md); aliases are in
[systems/aliases.md](../../systems/aliases.md).

## Options tab

Three sub-tabs (`OPTION_SUB_TABS` in `OptionSubTabBar`), the same three on Add,
Modify and Delete: **Options**, **Tags** and **Common Options**. All create
system options (category + value + scopes) through the same form and endpoint;
only the categories the Category picker offers differ (`categoriesForSubTab` in
`lib/optionCategoryGroups.js`: Tags takes `TAG_CATEGORIES`, Common Options
takes `COMMON_OPTION_CATEGORIES`, Options takes what neither claims).

People and studios are **not** here — each has its own Entity tab.

### The category picker

`forms/OptionCategorySelect.jsx`, the same closed picker the Modify and Delete
pages browse with. It is deliberately not a text box with suggestions: that
lets a category be coined by typing, and a typo then makes a category of its
own that no other page lists. `POST /api/system-option` accepts any category
string; the restriction is the form's.

It arranges its categories with `groupTier2Categories`
(`lib/optionsPageGroups.js`, see
[/options](vocabulary.md#options-systemoptionsjsx)), with unclaimed categories
under **Other**; a list that yields a single section renders flat.

| Sub-tab | Group | Categories |
| --- | --- | --- |
| Tags | **Tags** | `Genre Main`, `Genre Sub`, `Label` |
| Tags | **Game** | `Game Genre`, `Game Theme`, game's alone |
| Tags | **H Game** | `H Game Genre`, `H Game Theme`, offered only to a session that can see h-game |
| Tags | **H Genre** | the three gated H Genre categories, offered only to a session that can see a type they serve |
| Tags | **Character** | `Character Appearance`, `Character Trait` |
| Common Options | **Note Suggestion** | the seven game guide categories |
| Common Options | **Music** | `Song Type`, `Song Source` |
| Common Options | **Guides and Notes** | `Guide Source` |
| Common Options | **Needs Work** | `Needs Work Note` |
| Common Options | **Studio & Publisher** | `Country` |

### Scopes

The Common Options form has no **Scopes** picker on Add, and the Modify editor
has none for a common option: its scope is its category's
(`COMMON_OPTION_SCOPES`), which the API applies on create and leaves untouched
on update.

### Usages

The usage picker (`forms/UsagePicker.jsx`) appears **only for `Platform`**
(`USAGE_CATEGORIES`), the one category it can apply to. Its hint spells out the
two choices: `watch` is Main Sources only, `origin` is Official Source only,
none is both. Both pages send an empty `usages` list for any other category, so
a usage picked before switching the category away from Platform is dropped
rather than refused.

### Aliases

`forms/AliasPicker.jsx`, below the scope and usage pickers: `source` +
external-value rows, each with media type chips (`AliasTypePicker`) for the
types the alias is limited to - none chosen reads *every type*.

- It appears **only for the categories in `ALIAS_CATEGORIES`** (Game Genre,
  Game Theme, Game Mode, Game Platform, Genre Main, Genre Sub and Label;
  [why the list is code](../../options/system-options.md)). `H Game Genre` and
  `H Game Theme` are not among them: a gated vocabulary is hand-entered and
  carries no aliases. It is hidden rather than disabled, because nothing the
  admin does to this form would make it apply.
- It **is** disabled, and explained, while more than one option value is being
  added: the form creates N values at once, and an alias belongs to one value,
  not to the category.
- It offers the category's
  [sources and types](../../systems/aliases.md#sources-and-media-types-by-category)
  alone (`ALIAS_CATEGORY_SOURCES` and `aliasTypesFor`). A new row starts at the
  first source, All or IGDB. The game categories show no type chips. A stored
  source the category does not take still shows on its row, so the row reads as
  it is; the server refuses saving it.
- Its hint says the opposite of the scope and usage pickers' on purpose: no
  scopes means *offered everywhere* and no usages means *every usage*, but no
  aliases means *nothing maps to this*.
- A row's types are sent as `media_types` only when it is limited
  (`cleanAliases`).

### Moving a tag value

`forms/OptionMove.jsx`, on the Modify editor only, under the read-only
category: **Move to category** for a value whose option serves `move_targets`,
nothing for any other. Picking one asks the server for a preview and shows how
many media entries move, whether the value merges with one already there, what
stays behind and which aliases are dropped; **Move** does it. The editor then
reopens on the option in its new category. It moves the saved value, so edits
not saved yet are not part of it. The rules are in
[Moving a tag value](../../systems/credits-and-tags/moving-values.md).

### A category's values on Modify and Delete

A chosen category's values are listed grouped by the media type each is scoped
to (`forms/OptionValueGroups.jsx` over `lib/optionScopeGroups.js`), so a shared
vocabulary such as Label reads as Anime's values and Game's values rather than
one list:

- A type's group holds only the values scoped to that type alone, in
  `MEDIA_TYPES` order.
- A value scoped to two or more types is listed once, under **Shared**, in a
  sub-group headed by its exact set of types (`Anime · Manga · Book`) — Genre
  Main serves eight types, and a copy of 奇幻 under each would bury every type's
  own values.
- Values with no scope — offered everywhere — come last under **All types**.
- A category whose values all fall in one type's group renders as a plain grid
  with no heading; the Shared group always keeps its headings, since they are
  the only place a value's types are shown.

## Alias tab

`forms/AliasTab.jsx`, shared verbatim with Modify. An alias row has no endpoint
of its own, so the tab picks the option that owns it (category select, then
value select) and `PUT`s that whole option.

- The category select offers only the `ALIAS_CATEGORIES` that have values, in
  that constant's order rather than alphabetically.
- The body carries the option's `scopes`, `usages`, `sort_order` and `remark`
  back unchanged — the `PUT` replaces those lists wholesale too, so an
  aliases-only body would silently unscope the value.
- Choosing a different value shows that option's aliases rather than carrying
  the previous one's rows over.
- The page-level **Append Entry** button is hidden here; the tab saves through
  its own.
- A save mapping a value on a type it is blocked on is refused with the
  server's message, which the toast shows.

**Blocked values** (`forms/BlockedAliases.jsx`), below the form, folds open on
demand and only then reads `GET /api/aliases/blocked`. Each block reads its
source, its value and one chip per type it is blocked on; a chip unblocks that
type (`POST /api/aliases/unblock`).

**Block a value** takes a source, the source's spelling and at least one type.
**Block…** asks for a preview (`POST /api/aliases/block` with `preview: true`)
and a confirm dialog lists
[what the cleanup does](../../systems/aliases/review.md#block) before the block is
sent. Every block or unblock asks the nav badge to read its count again.

The Delete page's alias tab is its own:
[Alias tab](delete.md#alias-tab).
