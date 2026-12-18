# Entity libraries

Last verified: 2026-12-16

Behaviour: [P4](../../business-logic/P4-reading-pages.md#entity-libraries-studio-publisher-person-character).

## What the four share

A studio, publisher, person or character is a public **entity**, not a media
type, so the four entity libraries sit outside `LIBRARY_CONFIGS` as their own
components; their routes are declared before `/library/:type` so the generic
library page never claims them. The shared page is
`components/layout/EntityLibrary.jsx`: the title and count, the toolbar, the
filter panel, the empty state and the grid or the table.

- **One request.** Each page fetches its list (`/api/studio/`, …) and nothing
  per record; search, filters and sort all run client-side.
- **Search** runs over **all four** name fields, not just the displayed one,
  so typing "Kyoto Animation" finds a studio displayed as "KyoAni".
- **Sort** `name (default) | credit_count | my_rating` (`lib/entitySorts.js`),
  the last — the viewer's own rating — only for a holder of `self.list`. A tie
  falls through to the name.
- **The filter panel** (`lib/entityFilters.js`) is open when the page loads
  with nothing ticked. OR within a group, AND across groups. Filters open with
  **Entry type**, and **My Rating** (`MY_RATINGS` plus Unrated, only with
  `self.list`) is in the collapsed advanced section: last there on the studio,
  publisher and person libraries, right after Identities on the character one.
- **An empty Entry type group is not "no filter"**: it keeps every row except
  one whose entries are all of restricted types, so it reads exactly as every
  plain entry type and No entries ticked would. A record credited only on a
  gated type is hidden until **Restricted** (or one of its children) is
  ticked, while one nobody has credited yet is still listed. A gated child the
  session cannot see is left out, and the parent with it once none is left.
- **Clear all** and **Reset** (drawn once the state is off the default) both
  return to that empty state. The empty state's **show everything** link
  clears the search and every filter.
- **Each card** shows the record's server-resolved picture (its own, else a
  visible credited entry's cover) with the `my_rating` stamp in its corner
  (none when unrated), the display name and the count, and links to the
  record's page. Person, studio and publisher cards are
  `components/cards/StaffCard.jsx`, shared with `/search`.
- **List view**: the grid / table toggle switches to a `LibraryTable`
  (`components/layout/entityColumns.jsx`). A row opens the record's page; the
  **My** column is dropped without `self.list`.

## StudioLibrary — `/library/studio`

File `pages/library/StudioLibrary.jsx`.

**List view**: **Studio** (a small logo thumbnail and the display name),
**Country** (`md`, the countries joined), **Entry types** (`lg`, a chip per
`media_types` entry), **Credits**, **My**.

Its ordinary filters are Entry type and Country; its advanced ones are Content
rating, Relation and My Rating:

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

## PublisherLibrary — `/library/publisher`

File `pages/library/PublisherLibrary.jsx`.

**List view**: **Publisher** (thumbnail and name), **Kind** (`md`, a chip per
kind it falls under), **Country** (`md`), **Entry types** (`lg`), **Credits**,
**My**.

Filters, in order; Content rating, Relation and My Rating are advanced, as on
the studio library:

- **Entry type** — the six publisher types (anime, anime movie, manga, book,
  comic, game) and No entries, with no Restricted parent, since no publisher
  type is gated. It matches `media_types` **or** `scopes`: a publisher offered
  on manga but not yet credited on one is still found under Manga. No entries
  still means no visible credits, whatever the scopes.
- **Kind** — 遊戲發行商 (game), 台灣出版社 (manga, book), 台灣代理商 (anime,
  anime movie) and 其他 (every other type; comic, today). It reads the same
  `media_types` **or** `scopes`, and a publisher covering several kinds
  matches each of them. The kinds follow the backend's publisher credit labels
  (`PUBLISHER_KINDS`).
- **Country** — every country on record, the one the most publishers name
  first (ties by name), plus Not set last when a publisher has none. Simpler
  than the studio one, because a publisher names one country.

## PersonLibrary — `/library/person`

File `pages/library/PersonLibrary.jsx`.

**List view**: **Person** (thumbnail and name), **Type** (a chip per person
type held, in Chinese), **Gender** (`md`), **Entry types** (`lg`),
**Credits**, **My**.

Filters:

- **Entry type** — every non-gated media type, **No entries**, then a
  **Restricted** parent chip over h-comic, hentai and h-game, matched against
  `media_types` (the types of the entries the viewer can see the person
  credited or cast on).
- **Type** — the `PERSON_SUB_TABS` roles, matched against `roles`, each
  named in Chinese by `personTypeLabel` (`components/forms/PersonSubTabBar.jsx`,
  `PERSON_TYPE_LABELS_ZH`): 導演 director, 製片 producer, 作曲 composer, 作家
  author, 畫家 illustrator, 聲優 seiyuu, and Club and Cosplayer, which have no
  Chinese name; the Club chip only for a session that can see h-comic. The admin sub-tabs
  keep their English labels.
- **Gender** — `PERSON_GENDERS` (男, 女) plus Not set (null).
- **Content rating** (advanced) — the studio library's: the ratings the
  active access mode can be served, not drawn in safe and normal.
- **My Rating** (advanced)

A seiyuu is a person like any other: there is no separate seiyuu library,
the Type group's **聲優** chip lists them, and `/library/seiyuu` redirects
here. A person holding the `seiyuu` role but never yet cast is listed by
default, under No entries: `person_role` exists precisely so a seiyuu can
show up before their first casting, and hiding them here would defeat that.

## CharacterLibrary — `/library/character`

File `pages/library/CharacterLibrary.jsx`. Its
count is castings, so it sorts `name (default) | casting_count`
("Appearances") `| my_rating`.

**List view**, `characterColumns()`, one row per card: **Character**
(thumbnail and name), **Card** (`md`, Character, or a dashed Identity chip
over its character's name), **Role** (`md`), **Gender** (`lg`), **Entry
types** (`lg`), **Appearances** (`casting_count`), **My** (personal; "-" on
an identity card, which carries no rating of its own). A row opens the
character's page, or the identity's.

**Cards.** One card per character and one per identity of it, each identity
right after its character before the library's sort decides the order shown;
the count line counts cards (`lib/characterCards.js`). An identity card is
drawn as one: a **dashed** border and a dashed divider between cover and
footer, where a character's card is solid. Its cover is the identity's own,
with no rating stamp; its footer is the identity's display name, then its
character's face beside the character's name, then a dashed **Identity** chip —
no casting count. It links to the identity's own page.

An identity card sorts by its **own** name and filters by its own resolved
gender, but by the **character's** tags, rating, role and entry types - it is
the same character. Search matches every card of a character on the names of
the character and of all its identities, so "Conan" finds the Shinichi card
too.

Filters:

- **Entry type** — anime, anime movie, manga, book, game, No entries, then a
  **Restricted** parent chip over h-comic and hentai (not h-game: nobody is
  cast on an h-game).
- **Role** — Main, Core, Important Supporting, Supporting, Other, plus Not set,
  matched against the character's own `role` field and never against the roles
  its castings carry.
- **Gender**
- **Card** (advanced) — Characters, Identities: tick one to show only that
  kind; empty shows both.
- **Identities** (advanced) — Has identities, No identities; an identity card
  always counts as having them.
- **My Rating** (advanced)
- **Appearance** and **Trait** (advanced) — the values the loaded characters
  hold, the one the most characters carry first (ties by name), plus Not set
  last when a character's list is empty; a character matches when it holds any
  ticked value.
