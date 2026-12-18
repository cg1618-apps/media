# Plan and Future Releases

Last verified: 2026-12-16

## FutureReleases — `/future-releases`

Behaviour: [P4](../../business-logic/P4-reading-pages.md#future-releases-page-and-its-release-button-bolt).

File `pages/public/FutureReleases.jsx`. Tabs Anime / Anime Movies / Movies /
TV Shows / Cartoons / Games / Books / Manga, each loading its list when it is
opened. Each type's list is the ordinary list endpoint, so a viewer without its
`media_type.*` key reads an empty list and the tab says there is nothing
upcoming, as every tab does.

**What each tab keeps.** The first six keep what is not out yet the way orders
read it (`isUnreleased` in `lib/comingNext.js`): the type's status when one is
set (`Not Yet Aired`; `Not Released`; a game's `Unreleased`, so `Early Access`
is already out and `Cancelled` never comes), and with no status set, a main
release date after today. Beyond that:

- **Anime**: from the current season onward, grouped "Spring 2025" / year /
  TBD, with type chips.
- **Anime Movies**: grouped by release year.
- **Movies**: the main date is `release_date_tw`, else `release_date_usa`.
  Grouped by that date's year, every group ordered by it in both views, an
  undated `Not Released` movie under TBD, last.
- **TV Shows**: also an `Airing` show.
- **Games**: grouped by the year of `release_date`, TBD last, and sorted inside
  a year by that date, so a full date precedes a bare year.
- **Books** and **Manga**: see [below](#books-and-manga).

**The card**, on every tab, is `FutureReleaseCard`, the one the Plan page's
future-releases section draws too: the type at the cover's top left, the
viewer's own franchise expectation at its top right, and each type's dates
under the title. The status select is drawn for a holder of `self.list` and the
release bolt for an editor (`isAdmin`).

**The bolt** runs the detail page's release flow
([The release button](entry-detail.md#the-release-button)): the missing release
details are asked first, all optional, Cancel writing nothing. What it sets on
the work and on the editor's own status, per type, is in
[P4](../../business-logic/P4-reading-pages.md#future-releases-page-and-its-release-button-bolt).

**Order.** With a list, anime and anime-movie groups are ordered by the
viewer's status (Watch When Airs or Watch When Released, Plan to Watch, Might
Watch) and then franchise expectation, and under each card a **Planned** chip
(any plan flag) is drawn; being on the list at all is not marked, since the
card's status select already says it. Without one, every group is in
release-date order, undated last, and no chip is drawn.

### Books and manga

They have no release status, so they are upcoming by date alone, against today
in the viewer's own calendar (`isUpcomingReleaseDate` in `lib/releaseDate.js`):
a partial date stays upcoming through the last day of the period it names -
`2026-11` until November is over, `2026` until the year is - and a date that is
today still counts. A date that has passed drops off; the detail page still
shows it.

- **Books** lists a book whose own `release_date_jp` or `release_date_tw` is
  upcoming, and a book with a unit whose `release_date_jp` or
  `release_date_tw` is. The card carries the book's type and date; under it is
  each upcoming unit by its name (`name_cn` / `name_en`, else its
  `display_key`), its cover thumbnail and its dates. A unit already out is not
  listed, though its book is.
- **Manga** lists a manga whose `next_vol_release_date_jp` or
  `next_vol_release_date_tw` is upcoming; its card carries "Next vol." with
  both dates.

Both group by the year of the row's earliest upcoming date - the book's own
or a unit's, whichever comes first - and order a year by that date, then by
name; every row is dated, so there is no TBD group. A book or a manga has
no waiting status and no release status, so its card keeps the
reading-status button and draws no bolt.

## Plan — `/plan`

Behaviour: [P4](../../business-logic/P4-reading-pages.md#plan-page-plan).

Files `pages/public/Plan.jsx`, `pages/plan/usePlanData.js`, `PlanWatchNext.jsx`,
`PlanToRewatch.jsx`, `PlanToWatchFuture.jsx`, `PlanNextCard.jsx`. How plan rows
are fetched, bucketed and sorted is in
[systems/plan-next.md](../../systems/plan-next.md#ui).

The three sections have a contents on the right on xl+ screens and, below xl, a
line of chips pinned under the nav, as on a detail page. Its rows are **Do
next**, **To redo** and **Future releases**, then one level-2 row per year
group the future-releases section draws; Do next and To redo list nothing under
them, since their groups change with the tab.

Every card's name takes up to two lines and reserves both, so a row of cards
lines up. A series or franchise row carries a **Series** or **Franchise** badge
at the cover's top left; an entry row carries none. Each gated tab is drawn
only for a session that can see the type.

- **Do next** (`PLAN_TABS`), a tab per type. What each tab groups by is in
  [P4](../../business-logic/P4-reading-pages.md#plan-page-plan) and
  [plan-next.md](../../systems/plan-next.md#frontend-only-groupings); hentai is
  queued at entry scope only. On the **Game** and **H-Game** tabs each card
  carries a platform-group picker beneath it, outside the card's link
  (`components/plan/PlatformGroupSelect.jsx`), that PATCHes
  `/api/plan-next/{id}`; the game's or h-game's detail page offers the same
  picker.
- **To redo** (`REWATCH_TABS`), scopes Franchise → Series → Entries via
  `scopesFor`; h-comic and hentai at entry scope only, h-game at all three as
  game.
- **Plan to do for future releases**, grouped by year, TBD last, with two
  filters:
    - **Do when released** - Watch When Airs and Watch When Released, by status
      alone;
    - **Plan to do** - Plan to Watch on a title not out yet, read as orders
      read it (`isUnreleased`), an anime of a season before the current one
      left out.

Plan flags are toggled on hubs, detail pages and Modify, not here; a game's
platform group is the one thing set here as well as on its detail page.
