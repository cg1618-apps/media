# Entity libraries

Last verified: 2026-12-16

## StudioLibrary — `/library/studio`

Behaviour: [P4](../../business-logic/P4-reading-pages.md#entity-libraries-studio-publisher-person-character).

File `pages/library/StudioLibrary.jsx`. A studio is a public **entity**, not a
media type, so this sits outside `LIBRARY_CONFIGS` as its own component,
alongside `CollectionLibrary`, `FranchiseLibrary` and `SeriesLibrary`; its route is declared
before `/library/:type` so the generic library page never claims it.

Raw `fetch` of `/api/studio/` alone — the response already carries
`display_name`, `credit_count`, `logo_file`, `display_logo_file`, `countries`, `my_rating` and
`media_types`, so no per-studio request and no entry lists are needed, and
every filter runs client-side. Search runs over **all four** name fields
(`STUDIO_NAME_FIELDS`), not just the displayed one, so typing "Kyoto
Animation" finds a studio displayed as "KyoAni". Sort
`name (default) | credit_count | my_rating`, the last — the viewer's own
rating — offered only to a holder of `self.list` (without it the list sorts by
name). The four entity libraries are one component, `components/layout/EntityLibrary.jsx`:
each page fetches its list and passes its title, filter defs, search
match, sorts (`entitySorts` in `lib/entitySorts.js`: Name, the count, My
rating, a tie falling through to the name), card and list columns, and the
component draws the title and count, the toolbar, the filter panel, the empty
state and the grid or the table.

**List view.** The grid / table toggle switches to a `LibraryTable` of
`studioColumns()` (`components/layout/entityColumns.jsx`): **Studio** (a
small logo thumbnail and the display name), **Country** (`md`, the countries
joined), **Entry types** (`lg`, a chip per `media_types` entry), **Credits**,
**My** (personal, dropped without `self.list`). A row opens the studio's page.

The **Filters** button (`FilterToggleButton`, with the active-chip count)
toggles a `FilterPanel` over `studioFilterDefs(auth)` from
`lib/entityFilters.js`, open when the page loads. Every entity library's
filters open with **Entry type**, and every one draws **My Rating** in its
advanced section (behind **Advanced filters**): last there on the studio,
publisher and person libraries, right after Identities on the character
one. The studio library's ordinary filters are Entry type and Country; its
advanced ones are Content rating, Relation and My Rating:

- **Entry type** — anime, anime movie, game, **No entries**, then a
  **Restricted** parent chip over hentai and h-game, matched against
  `media_types` (the types of the visible entries the studio is credited
  on). No entries matches a studio credited on nothing the viewer can see.
- **Country** — a chip for each country more than five of the loaded studios
  name (a studio naming several counts for each), the most-named first and
  ties by name; then **Others**, for a studio naming any country without a
  chip of its own, and **Not set**, for one naming none, each only when a
  studio needs it. A studio matches every chip one of its countries falls
  under, so one from Japan and Poland is found under Japan and under Others.
- **Content rating** (advanced) — the content ratings the active access
  mode can be served (`contentRatingsVisibleIn(auth.mode.key)` in
  `config/fieldOptions.js`): Normal and Borderline (15+) in the borderline
  mode, those and Unrestricted (18+) in unrestricted. The server withholds
  every record rated above the active mode, so a wider chip could match
  nothing; in safe and normal only Normal is left, and the group is not
  drawn. A row with no `content_rating` counts as Normal. The person and
  publisher libraries have the same filter.
- **Relation** (advanced) — Has relation / No relation, off
  `has_relations`, which counts only related companies the viewer may see.
  The publisher library has the same filter.
- **My Rating** (advanced) — `MY_RATINGS` plus Unrated (null), the viewer's
  own rating (`myRatingFilter({ advanced: true })` in
  `lib/libraryFilterDefs.js`, the media libraries' def); only for a holder
  of `self.list` (`studioFilterDefs(auth, { ownData })`).

Every entity library opens with nothing ticked. An empty Entry type group is
not "no filter": its `idle` rule keeps every row except one whose entries are
all of restricted types, so it reads exactly as every plain entry type and No
entries ticked would. A studio credited only on a gated type is hidden until
Restricted (or one of its children) is ticked, while a studio nobody has
credited yet is still listed. **Clear all** and **Reset** (drawn once the
state is off the default) both return to that empty state. The empty state's **show
everything** link clears the search and every filter.

Each `StudioCard` (`components/cards/StaffCard.jsx`, shared with `/search`)
shows the logo — `display_logo_file`, the studio's own or else the newest
visible credited entry's cover, falling back to `logo_file` — with the `my_rating` stamp in its corner (none when unrated),
the display name and the credit count, and links to `/studio/:publicId`.

## PublisherLibrary — `/library/publisher`

Behaviour: [P4](../../business-logic/P4-reading-pages.md#entity-libraries-studio-publisher-person-character).

File `pages/library/PublisherLibrary.jsx`. Same shape and the same reasoning as
`StudioLibrary`: a publisher is a public **entity**, not a media type, so it
sits outside `LIBRARY_CONFIGS` with its route declared before `/library/:type`.

One raw `fetch`, but through `endpoints.publisher.list()` rather than the
literal URL `StudioLibrary` still hardcodes — the deliberate divergence, so the
route lives in one place. The response already carries `display_name`,
`credit_count`, `logo_file`, `country`, `my_rating`, `media_types` and
`scopes`, so there is no per-publisher request. Search reuses
`STUDIO_NAME_FIELDS` (`lib/naming.js`, shared by studio, person and
publisher) and runs over **all four** name fields, so a publisher displayed
as 木棉花 is still found by typing "Muse Communication". Sort
`name (default) | credit_count | my_rating`, the last as on the studio
library.

**List view**, `publisherColumns()`: **Publisher** (thumbnail and name),
**Kind** (`md`, a chip per kind it falls under, `publisherKindLabels`),
**Country** (`md`), **Entry types** (`lg`), **Credits**, **My** (personal).

The filter panel is the studio library's, over `publisherFilterDefs(auth)`,
open on the same default, with the same Clear all and Reset, in the order
Entry type, Kind, Country, then in the advanced section Content rating,
Relation, My Rating. **Kind** — 遊戲發行商 (game), 台灣出版社 (manga, book),
台灣代理商 (anime, anime movie) and 其他 (every other type; comic, today).
It reads the same `media_types` **or** `scopes` as Entry type, a publisher
covering several kinds matches each of them, and it starts empty. The kinds
follow the backend's publisher credit labels and live in `PUBLISHER_KINDS`
(`lib/entityFilters.js`). **Entry type**
offers the six publisher types — anime, anime movie, manga, book, comic,
game — and No entries, with no Restricted parent (no publisher type is
gated), and matches `media_types` **or** `scopes`: a publisher offered on
manga but not yet credited on one is still found under Manga. No entries
still means no visible credits, whatever the scopes. **Content rating**,
**Relation** and **My Rating** are the studio library's. **Country** is simpler than the studio one, because a
publisher names one country: every country on record, the one the most
publishers name first (`valuesByCount`, ties by name), plus Not set last
when a publisher has none.

Each `PublisherCard` (`components/cards/StaffCard.jsx`, beside `StudioCard`)
shows the logo — `display_logo_file`, as on `StudioCard` — with the `my_rating` stamp in its corner (none when unrated),
the display name and the credit count, and links to `/publisher/:publicId`.

## PersonLibrary — `/library/person`

Behaviour: [P4](../../business-logic/P4-reading-pages.md#entity-libraries-studio-publisher-person-character).

File `pages/library/PersonLibrary.jsx`. Same shape and the same reasoning as
`StudioLibrary` — a person is a public **entity**, not a media type, so it sits
outside `LIBRARY_CONFIGS` with its route declared before `/library/:type`.

Raw `fetch` of `/api/person/` alone: the response carries `display_name`,
`credit_count`, `display_photo_file`, `media_types`, `my_rating`, `gender`,
`content_rating` and the `roles` each person holds, which is what lets every filter run
client-side — one request serves every filter, where a per-filter request
would refetch on each click. Search runs over all four name columns
(`PERSON_NAME_FIELDS`), not just the displayed one. Sort
`name (default) | credit_count | my_rating`, the last as on the studio
library.

**List view**, `personColumns()`: **Person** (thumbnail and name), **Type**
(a chip per person type held, in Chinese - `personTypeLabel`, below),
**Gender** (`md`), **Entry types** (`lg`), **Credits**, **My** (personal).

The **Filters** button opens a `FilterPanel` over `personFilterDefs(auth)`
from `lib/entityFilters.js`, open when the page loads and on the studio
library's default (no entry type ticked, which leaves out only the people
credited on restricted types alone), with the same **Clear all** and **Reset**; OR within a group,
AND across groups:

- **Entry type** — every non-gated media type, **No entries**, then a
  **Restricted** parent chip over h-comic, hentai and h-game, matched against
  `media_types` (the types of the entries the viewer can see the person
  credited or cast on). A gated child the session cannot see is left out,
  and the parent with it once none is left.
- **Type** — the `PERSON_SUB_TABS` roles, matched against `roles`, each
  named in Chinese by `personTypeLabel` (`components/forms/PersonSubTabBar.jsx`,
  `PERSON_TYPE_LABELS_ZH`): 導演 director, 製片 producer, 作曲 composer, 作家
  author, 畫家 illustrator, 聲優 seiyuu, and Club and Cosplayer, which have no
  Chinese name;
  the Club chip only for a session that can see h-comic. The admin sub-tabs
  keep their English labels.
- **Gender** — `PERSON_GENDERS` (男, 女) plus Not set (null).
- **Content rating** (advanced) — the studio library's: the ratings the
  active access mode can be served, not drawn in safe and normal.
- **My Rating** (advanced) — `MY_RATINGS` plus Unrated (null); only for a
  holder of `self.list`, as on the studio library.

Each `PersonCard` (`components/cards/StaffCard.jsx`, shared with `/search`)
shows `display_photo_file` — the photo, or the server-resolved fallback
cover — with the `my_rating` stamp in its corner (none when unrated), the
display name and credit count, and links to `/person/:publicId`.

A seiyuu is a person like any other: there is no separate seiyuu library,
the Type group's **聲優** chip lists them, and `/library/seiyuu` redirects
here. A person holding the `seiyuu` role but never yet cast is listed by
default, under No entries: `person_role` exists precisely so a seiyuu can
show up before their first casting, and hiding them here would defeat that.

## CharacterLibrary — `/library/character`

Behaviour: [P4](../../business-logic/P4-reading-pages.md#entity-libraries-studio-publisher-person-character).

File `pages/library/CharacterLibrary.jsx`. Same shape as `PersonLibrary` and
`StudioLibrary` — a character is a public **entity**, not a media type, so it
sits outside `LIBRARY_CONFIGS` with its route declared before `/library/:type`.

Raw `fetch` of `/api/character/` alone (server-side `?name=` search is what
the cast editor's combobox uses instead; this page searches client-side over
all four name columns). Sort `name (default) | casting_count` ("Appearances")
`| my_rating`, the last as on the studio library.

**List view**, `characterColumns()`, one row per card: **Character**
(thumbnail and name), **Card** (`md`, Character, or a dashed Identity chip
over its character's name), **Role** (`md`), **Gender** (`lg`), **Entry
types** (`lg`), **Appearances** (`casting_count`), **My** (personal; "-" on
an identity card, which carries no rating of its own). A row opens the
character's page, or the identity's.

**Cards.** The list is flattened by `characterCards` (`lib/characterCards.js`)
into one card per character and one per identity in the response's nested
`identities`, each identity emitted right after its character (the library's
sort then decides the order shown); the count line counts cards. An identity card
is drawn as one: a **dashed** border and a dashed divider between cover and
footer, where a character's card is solid. Neither card has a type spine.
Its cover is the identity's own
`display_photo_file`, with nothing laid over it (no rating stamp); its footer
is the identity's display name, then its character's face (an 18px circle,
`character_photo_file` / `character_photo_focus`) beside the character's name,
then a dashed **Identity** chip — no casting count. It links to the identity's
own page, `/identity/<public_id>/<slug>`: the card's `public_id` is the
identity's, with the character's beside it as `character_public_id`. It sorts by its **own**
name, and filters by the identity's resolved gender (`display_gender`) but the
**character's** tags, rating, role and entry types - it is the same character.
Search matches every card of a character on the names of the character and of
all its identities, so "Conan" finds the Shinichi card too.

The **Filters** button opens a `FilterPanel` over
`characterFilterDefs(auth)` (`lib/entityFilters.js`): **Entry type** — anime,
anime movie, manga, book, game, No entries, then a **Restricted** parent chip
over h-comic and hentai (not h-game: nobody is cast on an h-game) — then
**Role** — Main, Core, Important Supporting, Supporting, Other, plus Not set
for null, matched against the character's own `role` field and never against
the roles its castings carry — then **Gender**; and in the advanced section
**Card** (Characters, Identities: tick one to show only that kind; empty
shows both), **Identities** (Has identities, No identities: an identity card
always counts as having them), **My Rating** (only for a holder of
`self.list`), **Appearance** and **Trait** —
the last two `set-dynamic` groups over the values the loaded characters
hold, the one the most characters carry first (`valuesByCount`, ties by
name), plus Not set last when a character's list is empty; a character
matches when it holds any ticked value, with the same OR/AND rule. The panel is open when
the page loads, on the shared default, with the same Clear all and Reset.

Each character `CharacterCard` shows `display_photo_file` — the photo, or the
server-resolved fallback — with the `my_rating` stamp in its corner (none
when unrated), the display name and casting count, and links to
`/character/:publicId`.
