# Detail pages — `/{type}/:publicId`

Last verified: 2026-12-16

Behaviour: [P4](../../business-logic/P4-reading-pages/entries-and-groups.md#media-entry-page).

Files `pages/detail/Anime.jsx`, `AnimeMovie.jsx`, `Movie.jsx`, `TV.jsx`,
`Cartoon.jsx`, `Manga.jsx`, `Book.jsx`, `Comic.jsx`, `Game.jsx`, `HComic.jsx`,
`HGame.jsx`, `Hentai.jsx`.

**Tab title and contents.** The tab reads the entry's displayed title - the
`<h1>`'s - through `usePageTitle`, and the type's name ("Anime") while it
loads or when it fails. The page sits in `DetailContents`, which draws a
sticky **Contents** column on the right on `xl:` screens and, below `xl`, a
**Sections** bar of chips at the top of the page, pinned under the nav. Its
rows are the main-column sections this viewer was actually shown,
in page order - Orders, My tracker (or the type's own tracker block),
Naming, Information, Genres, Production, Cast and each type's further
sections - then the note cards: Notes, each group card (攻略 Guides, never
its Beginner and Controls) and each standalone section. The header and the
left column are not listed. See
[frontend/components/table-of-contents.md](../components/table-of-contents.md#in-page-table-of-contents).

**Common skeleton.** Data: `useMediaItem(type, id)` mirrored into local
state, `useMediaList("franchise", LIST_OPTIONS)`, `useMediaList("series")`
(not AnimeMovie), and `useMediaCacheUpdate(type, id)` for
`setMediaItem / fetchMediaItem / invalidateMedia`. Two kinds of write, by
whose value it is:

- **The viewer's own** - status, my rating, progress counters, Paused at
  (`time_fin`), usefulness, Book's `progress_display`, the pin (`is_pinged`)
  and the plan flags
  (`watch_next` / `to_rewatch` and each type's spelling) - go through
  `saveOwn(fields, msg)` from `hooks/useOwnTrackerSave.js`, which calls
  `useStatusToggle(type)`: plan flags to `PUT /api/me/plan-flags/{id}`, every
  other key to `PUT /api/me/list/{id}`. It is a no-op without `self.list`
  (`useViewScope().ownData`), merges optimistically, then replaces the held
  entry with the answer - the entry with the saved row folded in - and calls
  `setMediaItem`. `/api/me/list` keeps the tracker's rule that reaching the
  total finishes the row, so the toast is `progressToast`'s: "Marked as
  Completed!" when the answered status became Completed. On failure, toast
  "Update failed" and refetch. Quick steps are sent one at a time, in click
  order, and only the last one's answer (or failure) is applied, so the count
  never falls back while a later step is in flight.
- **The work's** - an editor's (`isAdmin`) - go through the catalogue PATCH
  `endpoints.resource(type).patch(id)`: the release step (below), Game's and
  H-Game's completion axes and Book's units editor (those three pages keep a
  local `performPatch` for them), with the same optimistic merge, replace and
  failure handling.

Top to bottom:

1. **Breadcrumb** `/library/{type}` → title, with **Report a problem** at
   the row's right-hand end for a `self.requests` holder (see MyRequests),
   and before it the **待補充** badge for a `manage.requests` holder - red
   with its note while the entry is marked Needs Work, dashed **+ 待補充**
   while it is not - which opens the mark-and-note control
   ([frontend/admin-pages/inboxes.md](../admin-pages/inboxes.md#needs-work-needsworkjsx)).
2. **Admin actions** (`isAdmin`), the dashed strip
   `components/layout/AdminActions.jsx` draws, with no caption. It has two
   groups: at the left end the editing actions, **Edit** then **Autofill &
   update**, both the plain default `Button` - Autofill is not a primary
   action; at the right end the status steps, the release button then
   **Mark completed**, which is always last. On a narrow screen the right
   group wraps to a line of its own and stays right-aligned. Every page
   passes its own buttons and handlers; the strip owns only the layout.
   **Edit** → `/modify?id={id}`; **Autofill & update** runs the type's
   single-entry fill; **Mark completed** → `POST {apiEndpoint}/{id}/complete`
   then refetch. It is `components/tracker/MarkCompletedButton.jsx`, and it
   is absent while the viewer's status on the entry - the type's
   `MEDIA_CONFIG[type].statusField` - is already a completed one
   (`isCompleted` in `lib/mediaTabs.js`: Completed or Completed (解說)).
   The game page also leaves it out for a game with no finish line
   (`hasNoEnd` in `pages/detail/Game.jsx`): playing status Play Anytime,
   or release status Ongoing.
   The **release button** (`components/tracker/MarkReleaseButton.jsx`, rules
   in `lib/releaseAction.js`) moves the entry one step along its release
   axis, and is absent when there is no next step. It is the one control
   that edits the work and the viewer's row together, so `saveRelease` (from
   `useOwnTrackerSave`) splits it: the release fields go to the catalogue
   PATCH and `RELEASE_PERSONAL_FIELDS` - the Watch When Airs → Active
   Watching move on **Mark airing**, and anime's **My watch day** in the
   dialog - to `PUT /api/me/list/{id}`, in one `useStatusToggle` mutation.
   The page passes `canTrack={ownData}`; without `self.list` the step moves
   no status and the dialog does not ask for My watch day:

   Which step each type shows, the details dialog and which status each
   step moves: [P4](../../business-logic/P4-reading-pages/entries-and-groups.md#entry-detail-page-release-status-button).
   The steps per type are `lib/releaseAction.js`. The release step (not the
   finishing one) first opens `ReleaseDetailsModal` for the details still
   missing - the type's release-date columns (`RELEASE_PRIORITY` in
   `releaseDate.js`), plus on a non-movie Anime `broadcast_day`,
   `broadcast_time` and `my_watch_day` - and with nothing missing writes at
   once.

   **A film's release.** Movie and Anime Movie show **Release Status**
   (`Not Released` / `Released` / `Canceled`) where the airing types show
   Airing Status, in the Information card, and their
   status picker offers **Watch When Released** where the airing types offer
   Watch When Airs. Anime Movie also shows **Release Type** (Cinema / ONA / Other), directly below Watch Status.
   An ONA has one release date: its Information card shows one **Release
   Date** row (`release_date_jp`, falling back to `release_date_tw`) in
   place of the JP and TW rows, and the release dialog asks for that one
   date. Movie's `original_source` tags are labelled **Exclusive Source**.
   **Autofill & update** → `POST /api/data-control/replace/{type}/{id}`
   (`runAutofill`, `lib/enrich.js`), reading **Autofilling…** while it runs.
   A green toast on success; when a source failed or warned, the entry is
   still saved with what the others wrote and the server's "<name> saved,
   but: <reasons>" shows as a yellow toast; a 404 or 500 is an error toast.
   On Game and H-Game it runs every source (H-Game with DLsite first): IGDB,
   fill-only (release date, credits, tags, cover, the Steam pair when the
   entry has none; the id looked up by the link's slug when only a public
   link is stored), then Steam (SteamDB link, store figures, progress - skipped
   with a yellow "storefront limit reached" warning when the storefront window
   has no room). On Comic it
   is one Comic Vine fetch, fill-only; when the hourly budget is spent it
   sends nothing and answers the yellow warning. No entry save fetches anything:
   the same route is what Add runs after a create and Modify's Save & Replace
   after a save.
3. **Left column**: poster card (my_rating badge, cover, hover progress
   overlay — percent or "{n} ep"), `SourcesCard` (Baha/Netflix/other,
   MAL/AniList/official/Twitter/IMDb links, official source, serialization
   platform), `RelationsSection` (GET
   `/api/media-relation/for-entry?media_type=&entry_id=`, hidden when empty,
   "Related Entries" sorted by relation family; omitted on Comic), and an
   admin-only **System Info** card with the system id.
4. **Right column**: nothing above the title - no eyebrow line; type,
   status and dates are on the Information card and the breadcrumb names
   the type - then the h1 title (cn → en → roman), h2 subtitle, `ContentLabelChips` — the entry's OWN content labels,
   rendered only when it has some, and never its franchise's, which are shown
   on the franchise where they can be changed — franchise/series bar linking
   to the hubs,
   `ScoreBlock` (MAL score, MAL rank, AniList score, AniList rank, AniList
   popularity — every figure labelled with the source it came from, since
   AniList's score is an integer on its own 0–100 scale and MAL's is 0–10)
   on Anime,
   AnimeMovie, Manga, Book (Movie has an inline IMDb block; TV/Cartoon/Comic
   none), then — directly under the header, on all twelve entry types —
   `FollowedOrderPanel` (the viewer's followed orders that step
   through this entry: order, group, step N / total and the follow's
   importance, then the direct next step and, under "Coming up", the next
   Recommended and/or Essential steps, each with a skip toggle; a next step
   not released yet carries a **Not released** chip, followed by the next
   released step or "No released entry ahead." - see
   [systems/orders/following.md](../../systems/orders/following.md#what-is-next);
   nothing when none does, or for a viewer without `self.list`; its eyebrow
   reads "Following order" on every type), the tracker,
   `NamingCard`, `InfoCard "Information"`, on Manga, Book, Movie, TV and
   Cartoon a **Genres** card (`GenresCard`: Genre (Main), Genre (Sub) and
   Label in a card of their own, directly after Information and not
   repeated inside it, left out when none of the three is set), `InfoCard
   "Production"` — whose Studio row on Anime and AnimeMovie is built by
   `studioValue()` (`components/info/StudioLinks.jsx`): one link to
   `/studio/{system_id}` per entry in `studio_refs` (plain text, not a link,
   for a viewer without `view.studio` — every entity name on an open page
   follows that rule for its own kind's key, through `useEntityHref`), falling back to the plain
   comma-joined `studio` string when there are none, which is what a viewer
   without the Credits permission and an entry whose studio never resolved to
   a row both get — and beside it, on **all six** types that credit a publisher
   (Anime, AnimeMovie, Manga, Book, Comic, Game), `publisherValue()`: the same
   rule over `publisher_refs` with the route swapped to `/publisher`, under a
   heading `publisherLabel(entry, fallback)` reads off `publisher_refs[0].label`
   — the backend's `credit_label("publisher", media_type)`, so no page
   hard-codes 台灣代理商 or 發行商 and the fallback literal only shows on an
   entry with no publisher credited yet — a **Cast** slip (Anime, AnimeMovie, Manga, Book; GET
   `/api/casting/{media_type}/{entry_id}` via `useCasting`), drawn by the
   shared `components/info/CastSection.jsx` and rendered only when the entry
   has a cast. Rows are sorted by role in `CHARACTER_ROLES` order — Main,
   Core, Important Supporting, Supporting, Other, then no role (`castRoleRank`) — then by
   `position` (`sortCast`, `lib/castOrder.js`), and each shows a small
   cover-or-portrait thumbnail, a role chip, a link to the character (the
   name as plain text for a viewer without `view.character`, as is the
   identity name, and the seiyuu names below without `view.person`), and — on the voiced types (anime, anime movie, hentai, game)
   — "voiced by" and every seiyuu of the casting as a link to their person
   page, separated by "·", each followed by its voice remark in brackets
   ("voiced by A · B (child)"). The slip starts collapsed to the Main
   characters; **Show core cast (+N)** widens it to Main and Core and
   **Show main cast only** narrows it back; **Show full cast (N)** opens a
   dialog listing every row, every role. With no Main character the collapsed
   view starts at Core, and a cast with no Main or Core character is shown
   whole with no tier controls. A row cast as one of the character's other
   identities is drawn as one — a dashed frame on its thumbnail and a dashed
   **Identity** chip after the role chip — and reads "<identity> identity of
   <character>", the identity linking to its page and the character to its
   own. A row with a credited name — what this entry calls the character —
   shows it as the linked name, with the identity's (else the character's)
   own name in small faint text beneath it. It is **hidden by
   default** when its character also has a main row in the cast: **Show
   identities (N)** brings those back and **Hide identities** folds them
   again, one toggle shared by the slip and the full-cast dialog, not
   persisted. An identity row whose character has no main row is how that
   character appears at all, so it is always shown and never counted in N.
   The tiers and their counts are worked out over the rows the toggle leaves
   visible. Then `{Type}Notes` →
   `pages/notes/NotesTemplate.jsx` — except Game, which composes
   `NotesProvider` / `NotesGroup` / `NotesBlocks` itself (see **Notes** below).

**Tracker**: every tracker slip is the viewer's own list row, so it is drawn
for a holder of `self.list` (`useViewScope().ownData`, passed as `canTrack`)
and not at all for anyone else - an editor without `self.list` included -
and every control in it is enabled and saves through `saveOwn`, never the
catalogue PATCH. `MyTrackerCard` (`components/tracker/MyTrackerCard.jsx`:
progress stepper with cumulative counts, status select, rating select,
an optional **Paused at** text input (`time_fin`, `PausedAtInput`), an
optional **Pinged** checkbox (`is_pinged`, drawn when the page passes
`onPingedChange` - all seven of its ordinary-type pages do), optional
Watch/Read Next and To Rewatch/Reread checkboxes) on Anime, TV and Cartoon
(`watch_next` + `to_rewatch`), AnimeMovie and Movie (no stepper,
`watch_next` + `to_rewatch`, Paused at placeholder `1:10:00`) - those five
pass `onTimeFinChange` - Comic (`issue_fin`, `reading_status`, `to_reread`),
Game and H-Game (`playing_status`, `play_next`, `to_replay`). Game and H-Game pass **no**
`onEpChange`, which is what drops the stepper: a game has no unit to count
off, and playtime lives in its own Progress slip instead. Both pass
`watchNextGroup`: while the entry is queued to play next, a **Platform
group** select after the Play Next toggle (`PlanPlatformGroupField`) files
the viewer's own plan row under PC, Console, Handheld Console or Switch, the
same picker the Plan page's card carries. The viewer's copies are not on the
card: they are edited in the page's Copies slip (`GameCopiesSection`, below).
Game also renders `components/tracker/GameCompletionBlock` directly below the
tracker: `completion_level` plus the three completion axes as four selects -
`all_endings` and `all_collected` over `GAME_COMPLETION_FLAGS`,
`all_achievements` over its own `GAME_ACHIEVEMENT_FLAGS` (Fully before Yes) -
each patching the one field it changed and sending `null` rather than `""`
for the unset option. The axes are columns on the game, so they are an
editor's: a select for `isAdmin`, written through the catalogue PATCH, and a
read-only `Chip` for any other signed-in viewer; nothing at all for a
logged-out visitor.
Manga uses a local `MangaTrackerBlock` (`ch_fin`, `vol_fin`, `vol_fin_page`,
`is_pinged`, `read_next`, `to_reread`); Book uses `components/tracker/BookTrackerBlock`
(`ch_fin/vol_fin/arc_fin` by `progress_display`, and the Pinged checkbox); H-Comic and Hentai use the
local blocks described below. All take `canTrack` and draw nothing without
it. **Mark completed** stays in the admin actions: `POST /{id}/complete`
asks `manage.catalog` and also writes the work's airing status. A list
holder who is not an editor finishes an entry by choosing Completed in the
status select, which goes through `/api/me/list`.
