# RandomPicker — `/random` · `/random/:type`

Last verified: 2026-12-16

Behaviour: [P4](../../business-logic/P4-reading-pages.md#random-picker-and-picker-defaults).

Files `pages/public/RandomPicker.jsx`, `lib/randomPicker.js`,
`lib/pickerWeights.js`, `hooks/usePickerData.js`,
`components/picker/ModeStrip.jsx`, `components/picker/PickerWeights.jsx`. Behind
`view.random_picker`; it draws from the same lists the library pages read, so
it can only offer what the viewer may already see.

**Two versions.** With a list (`self.list`), everything below. A **shared
account** — `view.random_picker` without `self.list` — gets the **same
modes and filters with every personal def dropped**: the catalogue half
only (`filterDefsForMode(mode, { personal })`, `personal` being
`useViewScope`'s `ownData`). The draw is uniform, the Weights tab and the
**Weighted** checkbox are not drawn (a `?tab=weights` link opens the
picker), a saved default naming a personal filter is ignored, and
`/api/plan-next/` is never asked. The page waits for the session before it
decides (it renders nothing while `/api/auth/me` loads). Without
`view.random_picker` the page is unreachable (`<ProtectedRoute>`).

The page is headed by its title alone. A strip of mode links runs across
the top: **Franchise**, then one per media type the session may see
(`visibleMediaTypes`), in `PICKER_TYPES` order — Anime, Anime Movie, Movie,
TV Show, Cartoon, Manga, Book, Comic, Game, then Hentai, H-Comic and H-Game.
There is no mode over every type: `/random` is the Franchise mode, and an
unknown `/random/<type>` goes back to it. Each mode has its own filters,
rendered by the library's `FilterPanel` with **no advanced section** — every
def is drawn in layout order, consecutive defs sharing a `row` side by side.
Each mode opens on its **default filters**, saved on the admin Picker
Defaults page ([frontend/admin-pages/tools.md](../admin-pages/tools.md#random-defaults-pickerdefaultsjsx))
and read from `/api/random-picker-defaults/<mode>` by every viewer the page
opens for; a mode with none saved, or whose defaults cannot be read, opens
with every filter empty. Switching mode starts over from that mode's
defaults, with no pick.

- **One type** (`/random/<type>`) fetches only that type. Its filters are
  `PICKER_LAYOUTS[type]` in `lib/randomPicker.js`, each key naming the
  type's library def, a picker override, or one of the picker's own defs; a
  layout naming a key nothing defines throws. The order is the same on every
  type, each type keeping what it has: exclusive source, type, region,
  airing type, airing status (or release or serialization status), release
  decade, the external scores (IMDb, then MAL, then AniList), my rating, the
  viewer's other list values (a gated type's Usefulness), status, **Do
  Next** and **Redo** side by side, then the genres — Genre Main, Genre Sub
  and Label on the eight mainstream types; Genre, Theme and Label on game;
  the three adult genre groups on hentai and h-comic, after Genre and Theme
  on h-game. Type-specific descriptors sit beside the nearest of those: a
  film's release type with the type, a game's Mode, Combat Mode and Platform
  before its genres. On a TV show, Region sits to the right of Airing Type
  and offers the edit form's vocabulary (`TV_REGIONS`). On a game, Exclusive
  Source reads `exclusive_platform`, Release Status offers the whole
  `GAME_RELEASE_STATUSES` vocabulary, and Ownership sits beside Play Status.
  A stored default naming a filter the layout does not have is dropped on
  read by `resolveDefaultFilters`.
- **Franchise** (`/random/franchise`, and `/random`) draws a franchise, not
  an entry. It fetches every franchise and every visible type's list; the
  lists give each franchise its cover (the franchise library's
  `getFranchiseCover`). It filters on franchise type (each type of a
  multi-type franchise counts, its chips in the strip's order —
  `FRANCHISE_TYPE_ORDER`), my rating and expectation, the last two the
  viewer's own and flagged `personal`. It always draws evenly - the weights
  are an entry's own status, rating, plan marks and release, which a
  franchise does not have - so it shows no **Weighted** checkbox. The pick is
  a `FranchiseCard`.

**External scores** are catalogue filters: IMDb Score on movie, TV show and
cartoon (`imdb_rating`, a season's own on a TV show or cartoon), MAL Score
and AniList Score on anime, anime movie, manga and book (`mal_rating`, and
`anilist_rating` read out of 10), and Metacritic and Metacritic User on game
(`metacritic_score`, and `metacritic_user_score` read out of 100). Each
offers five minimums and the band below them — `9+` … `5+` and `<5`, or
`90+` … `50+` and `<50` on the two Metacritic filters — and **No score** for
a null or `N/A` score. Minimums OR like every chip, so two on together keep
the lower one.

**Do Next** (`Do next` / `Not do next`) and **Redo** (`To redo` / `Not to
redo`) read the viewer's plan marks — the `next` and `rewatch` kinds — on the
entry itself or through its series or franchise (`hasPlanMark`). The page
reads them once into each entry (`withPlanMarks`) from the same
`/api/plan-next/` rows the weights use, so both are personal.

Within one filter the chosen chips OR; across filters they AND, exactly as
on the library page. **Pick** draws from the pool, weighted or evenly as the
**Weighted** checkbox beside the pool count says (see below), and the pick
shows the chance it had ("1 in 37 (2.7%) chance"); **Pick again** never
repeats the entry on screen while the pool holds another, and its chance is
out of the pool without it. The filter panel's header holds **Clear all**,
which turns every filter off and drops the pick, and **Reset to Default**
(shown only when the mode saved filters, or saved weighting off), which puts
the saved filters and weighting back and drops the pick. The pick is a
`MediaCard` whose `onUpdated` patches the `["media-list", type]` cache, and
the page reads the pick back from that cache by key, so a status change made
on the card shows at once. The lists share the library pages' cache keys
(`mediaListQueryKey(type, LIST_OPTIONS.params)`), so visiting either one
warms the other. Nothing is persisted.

**The weighted draw** (`lib/pickerWeights.js`, on unless the mode saved it
off) has two stages. First a status group is chosen among the groups the
filtered pool holds, in fixed proportions (In Progress, Planned, Might,
Completed, Stopped, Dropped, heaviest first; Stopped 0.3, Dropped 0.1), so a
group's share of the draw does not grow with its size. The weighting groups
statuses as the Status filter does - Paused and Temp Dropped are Stopped -
except that Watch When Airs, Watch When Released and Play When Released
count as Might. Then one entry of that group is chosen by the product
of its entry factors: my rating and a summary completion (Completed only),
the larger of its plan marks (next over rewatch, whether marked on the entry,
its series or its franchise), release decade (2000s and later over earlier or
undated), and, on manga, book and h-comic, serialization
status. Because every entry factor applies inside the group already chosen,
none can move an entry into another group's share. A status, rating or
serialization value the tables do not name weighs 1. Status group, rating
and plan marks are the viewer's own, flagged `personal` in `WEIGHT_INPUTS`:
with `personal: false` in its context `entryFactors` sets them to 1 and
`drawChances` keeps the pool in one group. The page asks `/api/plan-next/`
for the series and franchise marks (under the Plan page's `["plan-next"]`
key) only with a list. The numbers are the tables in `lib/pickerWeights.js`, and
the **Weights** tab (`?tab=weights`, `PickerWeights.jsx`) renders those same
tables, so it lists exactly what the draw uses.
