# Detail pages — `/{type}/:publicId`

Last verified: 2027-01-02

Behaviour: [P4](../../business-logic/P4-reading-pages/entries-and-groups.md#media-entry-page).

Files `pages/detail/Anime.jsx`, `AnimeMovie.jsx`, `Movie.jsx`, `TV.jsx`,
`Cartoon.jsx`, `Manga.jsx`, `Book.jsx`, `Comic.jsx`, `Game.jsx`, `HComic.jsx`,
`HGame.jsx`, `Hentai.jsx`.

What each type's page does differently is in
[Detail pages: per type](entry-detail-types.md).

**Tab title and contents.** The tab reads the entry's displayed title, the
`<h1>`'s, and the type's name ("Anime") while it loads or when it fails. A
sticky **Contents** column on the right on `xl:` screens, and below `xl` a bar
of chips pinned under the nav, lists the main-column sections this viewer was
actually shown, in page order, then the note cards. The header and the left
column are not listed. See
[table-of-contents.md](../components/table-of-contents.md#in-page-table-of-contents).

## Two kinds of write

By whose value it is:

- **The viewer's own** - status, my rating, progress counters, Paused at
  (`time_fin`), usefulness, Book's `progress_display`, the pin (`is_pinged`)
  and the plan flags (`watch_next` / `to_rewatch` and each type's spelling).
  `saveOwn` (`hooks/useOwnTrackerSave.js`) sends plan flags to
  `PUT /api/me/plan-flags/{id}` and everything else to
  `PUT /api/me/list/{id}`; without `self.list` it does nothing.
- **The work's** - an editor's (`isAdmin`) - through the catalogue PATCH
  `endpoints.resource(type).patch(id)`: the release step, Game's and H-Game's
  completion axes and Book's units editor.

Both show the change at once and then take the server's answer. On failure the
page toasts "Update failed" and refetches. `/api/me/list` finishes a row whose
count reaches the total, and the toast then reads "Marked as Completed!".
Quick steps are sent one at a time, in click order, and only the last one's
answer is applied, so the count never falls back while a later step is in
flight.

## Breadcrumb and admin actions

**Breadcrumb** `/library/{type}` → title. At the row's right-hand end sit the
**待補充** badge for a `manage.requests` holder - red with its note while the
entry is marked Needs Work, dashed **+ 待補充** while it is not - which opens
the mark-and-note control
([inboxes.md](../admin-pages/inboxes.md#needs-work-needsworkjsx)), then
**Report a problem** for a `self.requests` holder
([MyRequests](other-pages.md#myrequests--requests)).

**Admin actions** (`isAdmin`) are the dashed strip
`components/layout/AdminActions.jsx` draws, with no caption. At the left end
are the editing actions, **Edit** then **Autofill & update**, both plain
buttons - Autofill is not a primary action. At the right end are the status
steps, the release button then **Mark completed**, always last. On a narrow
screen the right group wraps to a line of its own, still right-aligned.

- **Edit** → `/modify?id={id}`.
- **Autofill & update** → `POST /api/data-control/replace/{type}/{id}`
  (`runAutofill`, `lib/enrich.js`), reading **Autofilling…** while it runs. A
  green toast on success; when a source failed or warned, the entry is still
  saved with what the others wrote and the server's "<name> saved, but:
  <reasons>" shows as a yellow toast; a 404 or 500 is an error toast.
    - On Game and H-Game it runs every source (H-Game with DLsite first):
      IGDB, fill-only (release date, credits, tags, cover, the Steam pair when
      the entry has none; the id looked up by the link's slug when only a
      public link is stored), then Steam (SteamDB link, store figures,
      progress), skipped with a yellow "storefront limit reached" warning when
      the storefront window has no room.
    - On Comic it is one Comic Vine fetch, fill-only; when the hourly budget
      is spent it sends nothing and answers the yellow warning.
    - No entry save fetches anything: Add calls the same route after a create,
      and Modify's Save & Replace after a save.
- **Mark completed** (`components/tracker/MarkCompletedButton.jsx`) →
  `POST {apiEndpoint}/{id}/complete`, then a refetch. When it is hidden, and
  what it sets per type, is in
  [P4](../../business-logic/P4-reading-pages/entries-and-groups.md#entry-detail-page-mark-completed-button).
  It asks `manage.catalog`, since it also writes the work's status; a list
  holder who is not an editor finishes an entry by choosing Completed in the
  status select.

### The release button

`components/tracker/MarkReleaseButton.jsx`, rules in `lib/releaseAction.js`. It
moves the entry one step along its release axis. Which step each type shows,
the details dialog, when there is no button and which status each step moves:
[P4](../../business-logic/P4-reading-pages/entries-and-groups.md#entry-detail-page-release-status-button).

It is the one control that edits the work and the viewer's row together, so
the save splits it: the release fields go to the catalogue PATCH, and the
viewer's own (`RELEASE_PERSONAL_FIELDS` - the status move, and anime's **My
watch day**) to `PUT /api/me/list/{id}`. Without `self.list` the step moves no
status and the dialog does not ask for My watch day.

The release step, not the finishing one, first opens `ReleaseDetailsModal` for
the details still missing: the type's release-date columns (`RELEASE_PRIORITY`
in `releaseDate.js`), plus `broadcast_day`, `broadcast_time` and
`my_watch_day` on a non-movie Anime. With nothing missing it writes at once.
(`MarkAiringModal` is `MediaCard`'s alone; no detail page opens it.)

**A film's release.** Movie and Anime Movie show **Release Status** (`Not
Released` / `Released` / `Canceled`) where the airing types show Airing Status,
and their status picker offers **Watch When Released** where the airing types
offer Watch When Airs. Anime Movie also shows **Release Type** (Cinema / ONA /
Other). An ONA has one release date: its Information card shows one **Release
Date** row (`release_date_jp`, falling back to `release_date_tw`) in place of
the JP and TW rows, and the release dialog asks for that one date. Movie's
`original_source` tags are labelled **Exclusive Source**.

## Left column

Below `lg` the page is one column: the header and scores first, then a small
cover with Sources to its right, then Related Entries
([Detail page columns](../design-system.md#detail-page-columns)).

- The poster card: my_rating badge, cover, and a hover progress overlay
  (percent or "{n} ep").
- **Sources** (`SourcesCard`, [info.md](../components/info.md)): where to
  watch, read or play, then the reference links, the official source and the
  serialization platform.
- **Related Entries** (`RelationsSection`, GET
  `/api/media-relation/for-entry?media_type=&entry_id=`), sorted by relation
  family, hidden when empty; not on Comic, Game and H-Game.
- An admin-only **System Info** card with the system id.

## Right column

In order:

1. **Header**: the h1 title (cn → en → roman) and h2 subtitle, with no eyebrow
   line above them - type, status and dates are on the Information card and
   the breadcrumb names the type. Then `ContentLabelChips`: the entry's OWN
   content labels, only when it has some, and never its franchise's, which are
   shown on the franchise where they can be changed. Then the franchise /
   series bar linking to the hubs.
2. **Scores**: `ScoreBlock` on Anime, AnimeMovie, Manga and Book (MAL score,
   MAL rank, AniList score, AniList rank, AniList popularity), every figure
   labelled with the source it came from, since AniList's score is an integer
   on its own 0–100 scale and MAL's is 0–10. Movie, TV and Cartoon have an
   inline IMDb block, and Game its two Metacritic figures; the other types
   none.
3. **Following order** (`FollowedOrderPanel`), on all twelve types: the
   viewer's followed orders that step through this entry and what is next in
   each. Nothing when none does, or without `self.list`. See
   [following.md](../../systems/orders/following.md#ui).
4. The **tracker** (below), then the **Naming** card.
5. **Information**, **Genres** and **Production**, per type. The Genres card
   holds Genre (Main), Genre (Sub) and Label, not repeated inside Information,
   and is left out when none of the three is set.
    - A studio or publisher is one link per credited row, plain text for a
      viewer without its kind's `view.*` key. It falls back to the plain
      comma-joined names for a viewer without the Credits permission and for
      an entry whose name never resolved to a row.
    - The publisher heading (台灣代理商, 發行商, …) is the server's credit
      label, so no page hard-codes it
      ([entity-display.md](../components/entity-display.md)).
6. **Cast** (Anime, AnimeMovie, Manga, Book, Game, H-Comic, Hentai; GET
   `/api/casting/{media_type}/{entry_id}`), only when the entry has one. Rows
   go by role, then position; the slip starts collapsed to the Main characters
   and identity rows of a character that also has a main row start hidden. The
   tiers, the toggles and how a row reads are in
   [cast.md](../components/cast.md#castsection).
7. The **notes** ([Notes](entry-detail-types.md#notes)).

## Tracker

Every tracker slip is the viewer's own list row, so it is drawn for a holder
of `self.list` (`canTrack`) and not at all for anyone else, an editor without
`self.list` included. Every control in it is enabled and saves through
`saveOwn`, never the catalogue PATCH.

| Types | Component | Holds, besides status and rating |
|---|---|---|
| Anime, TV, Cartoon | `MyTrackerCard` | episode stepper (cumulative counts on Anime), Paused at, Pinged, `watch_next`, `to_rewatch` |
| Anime Movie, Movie | `MyTrackerCard` | Paused at (placeholder `1:10:00`), Pinged, `watch_next`, `to_rewatch`; no stepper |
| Comic | `MyTrackerCard` | `issue_fin` stepper, Pinged, `to_reread` |
| Game, H-Game | `MyTrackerCard` | `play_next`, `to_replay`, the platform group; Pinged on Game only; no stepper - a game has no unit to count off, and playtime lives in its own Progress slip |
| Manga | `MangaTrackerBlock` (local) | `ch_fin`, `vol_fin`, `vol_fin_page`, Pinged, `read_next`, `to_reread` |
| Book | `components/tracker/BookTrackerBlock` | `ch_fin` / `vol_fin` / `arc_fin` by `progress_display`, Pinged, `read_next`, `to_reread` |
| H-Comic, Hentai | local blocks | see [per type](entry-detail-types.md#h-comic) |

- While a game or h-game is queued to play next, a **Platform group** select
  after the Play Next toggle files the viewer's own plan row under PC,
  Console, Handheld Console or Switch, the same picker the Plan page's card
  carries.
- The viewer's copies are not on the card: they are edited in the page's
  [Copies slip](entry-detail-types.md#the-copies-slip).

**Game's completion block** (`GameCompletionBlock`), directly below the
tracker, holds `completion_level` plus three axes as four selects:
`all_endings` and `all_collected` over `GAME_COMPLETION_FLAGS`,
`all_achievements` over its own `GAME_ACHIEVEMENT_FLAGS` (Fully before Yes).
Each saves the one field it changed, and the unset option as null. The axes
are columns on the game, so they are an editor's: a select for `isAdmin`,
written through the catalogue PATCH, a read-only chip for any other signed-in
viewer, and nothing at all for a logged-out visitor.
