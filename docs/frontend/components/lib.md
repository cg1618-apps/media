# `lib/` utilities

Last verified: 2026-12-16

What each file in `src/lib/` is for. The cast helpers (`castSave.js`,
`castOrder.js`) are in [cast.md](cast.md), the entity libraries' helpers in
[entity-display.md](entity-display.md).

## Names, dates and numbers

| File | Purpose |
|---|---|
| `naming.js` | The one place a name is chosen - see [naming.js](#namingjs) |
| `releaseDate.js` | `releaseYear`, `releaseScore` for truncated-ISO dates; `todayIso` (the viewer's local date); `isUpcomingReleaseDate(value, today)`, true while the last day of the period a value names has not passed (a bare year through 31 December, a year-month through its last day, today included; never for a blank or malformed value); `earliestUpcomingReleaseDate(values, today)`, which Future Releases' Books and Manga tabs use |
| `gameHours.js` | `hours(value)` (`"32.5 h"`, null for a missing or unreadable figure) and `timeToBeatFields(entry)`: the recorded HowLongToBeat figures as `InfoCard` fields Main, Main + Extra, Completionist, `[]` when none is recorded. Shared by the game and h-game pages |
| `progressStep.js` | The one rule every progress stepper follows - see [progressStep.js](#progressstepjs) |
| `bookUnits.js` | A book's units and the arc cursor: `BOOK_UNIT_KINDS_BY_TYPE` (hand-mirrored from `app/utils/constants.py`, pinned by `config/bookUnitKinds.test.js`), `kindsForType`, `unitDisplayKey`, `arcStep` (frontend mirror of `normalize_arc_progress`), `arcProgressView` / `arcCursorFromView` (the arc being read as screens show it, and back to the stored cursor), `arcCursorForChapters` (a typed chapter total folded into the arcs) |
| `textFit.js` | Width measurement for `FittedName` |

### naming.js

Every page that shows or sorts by a media entry's or a group's name calls one
of these two rather than chaining columns itself. Both read the orders in
`config/nameOrder.js`, the browser's copy of `app/utils/name_order.py`
([R5](../../business-logic/R05-names-shown.md#which-name-a-media-entry-shows)):

- `getDisplayName` - the first filled name in the display order. With no name,
  a media entry type reads `""`, a franchise or collection "Unknown Title", a
  series "Unknown Series", or the `fallback` passed. Only an empty form draft
  gets there.
- `getSortName` - the first filled name in the sort order.

Also `entitySortName`, `compareTitles` (every library's title comparator,
collating as `en`), `cleanString`, the name-field lists, and `entryHasName` /
`entryNameRefusal` (Add's and Modify's at-least-one-name check, worded as the
server's 422).

### progressStep.js

The rule is [R7, Fractional counts](../../business-logic/R07-counts-and-totals.md#fractional-counts).

- `stepUp(value, total)` and `stepDown(value)` go to the next whole number,
  stopped at the total (a fractional one included) and at 0. A value within
  `STEP_TOLERANCE` (`1e-9`) of an integer counts as that integer.
- `stepBy(value, steps)` is the unclamped multi-step form that `arcStep` and
  `wholeArcStep` carry with, over `nextIntegerAbove` / `nextIntegerBelow`.
- `parseProgressTotal` reads a total; `null`, blank, `"?"` and unparseable are
  no total.
- `formatProgress` shows a progress number: whole values without `.0`, a sum's
  float noise rounded away.
- `FLOAT_PROGRESS_FIELDS` names the counters whose Add-tab inputs take
  `step="any"`.

## Suggestions and ordering

| File | Purpose |
|---|---|
| `suggest.js` | What a type-or-choose input offers: `rankByMatch(items, typed, keyOf)` (exact, then prefix, then contains, each tier in the given order) and `suggest(options, text)`, `SuggestInput`'s matcher (case-insensitive, the option already typed left out) |
| `suggestionOrder.js` | How an Add/Modify tags field orders its values - see [suggestionOrder.js](#suggestionorderjs) |
| `peopleOrder.js` | `byRatingThenAppearances(people)`: a person picker's best-first order before typed-text matching - `my_rating` (unrated last), then `credit_count`, most first; stable. The cast editor's seiyuu box uses it |
| `sources.js` | `fetchAllSources()`, the suggestion bag every Add/Modify dropdown draws from - see [sources.js](#sourcesjs) |
| `formatters.js` | Display formatters; `getSourceValues(sources, source)`, which filters that bag by category, scope and **usage** for a `ComboBox` or `MultiSelect` (a scoped descriptor keeps the values scoped to its type or to none); and `getIdleSourceValues(sources, source)`, a studio field's empty-box list: the studios credited on the form's media type, most first (`undefined`, meaning the whole list, for any other field or without counts) |

### sources.js

**Not** related to `media_source` / `SourcesCard` despite the name.
`fetchAllSources()` is the generic `{options, studios, publishers, people,
usage}` bag.

- `usage` is `GET /api/credits/usage`, one request beside the lists, and `null`
  when it cannot be read, which leaves every list in its own order.
- `people` and `publishers` are **maps**, not flat lists: people fan out by
  `{role, scope}` and publishers by media type, one `/api/publisher/?scope=`
  request per scope. A publisher is offered only where its `publisher_scope`
  rows say, because a games publisher must not be suggested as an anime
  distributor.
- Studios stay one flat list. A studio has no declared scope, so a studio field
  narrows only its empty box, on `usage`.

### suggestionOrder.js

What is ordered by what, per field, is in
[Suggestion order](../admin-pages/add.md#suggestion-order).

- `usageCounts(sources, source)` - the counts for the descriptor's media type
  (its own `scope`, else `sources.mediaType`) and kind: studios, publishers,
  people per role, and the vocabularies in `APPEARANCE_ORDERED_CATEGORIES`
  (Genre Main, Genre Sub, Label, Game Genre, H Game Genre and the three H
  genres). `null` for every other vocabulary, which keeps its admin
  `sort_order`.
- `byAppearances(items, counts)` - most-used first, ties by name ignoring case.
- `withMediaType(sources, type)` - the bag Add and Modify hand the open tab.

## Forms and saving

| File | Purpose |
|---|---|
| `payloads.js` | Form state to request body for every media type - see [payloads.js](#payloadsjs) |
| `entrySave.js` | The one request of an Add or Modify save - see [entrySave.js](#entrysavejs) |
| `recordRating.js` | `ratingSaveExtra(ownerType, form, loaded, ownData)`: `{rating}`, what the form changed of the editor's own rating, for a record's save body; `{}` when nothing changed or the viewer keeps no list. `invalidateRatingReads(queryClient, ownerType)` refetches the lists and searches that sort or filter on a rating |
| `enrich.js` | The single-entry Replace and what a page says about it - see [enrich.js](#enrichjs) |
| `autofill.js` | Fill a form from a picked row |
| `labelTags.js` | Content labels and their Label tags kept in step - see [labelTags.js](#labeltagsjs) |
| `groupQuickCreate.js` | The names and types of a franchise or series created from an entry's save: `entryGroupNames(form, prefix, keys)` (the entry's `<prefix>_name_<key>`, `""` for any key not in `keys`), `hasAnyName`, `franchiseCreateBody` / `seriesCreateBody` (trimmed names, blank as `null`, types comma-joined), `offeredFranchiseTypes(visible, implied)` (the implied type's family only) and `orderTypes` |
| `genreLabelFields.js` | The Genre Main, Genre Sub and Label fields of the eight types that share them (`GENRE_LABEL_TYPES`: anime, anime-movie, movie, tv-show, cartoon, manga, book, comic): `GENRE_LABEL_FIELDS` (form key, option category, label, placeholder) and `genreLabelSource(mediaType, category)`, always scoped to the type. `fieldMeta.js` builds its entries from the same list, except anime's, which it keeps as its own |
| `gamePlatforms.js` | A game's main platforms and their consoles - see [gamePlatforms.js](#gameplatformsjs) |
| `hentaiForm.js` | `HENTAI_SOURCES`: the option sources of the hentai form - the studio (counted and scoped under the form's type), the director and the author (each with its role and the `hentai` scope) and h-comic's three H genre vocabularies under the `hentai` scope. `fieldMeta.js` reads it too, so `/defaults` suggests from the same lists |
| `hComicAnimation.js` | An h-comic's animation status, hand-set or derived: `isDerivedAnimationStatus(entry)` (`animation_status_source === "derived"`: a hentai adapts it) and `adaptingHentai(rows)` (the stored, reverse-direction `adaptation` rows whose far end is a hentai, as their `other` endpoints) |
| `hComicRegion.js` | Which h-comic fields a region uses - see [hComicRegion.js](#hcomicregionjs) |
| `restrictedSources.js` | The restricted sources each media type offers - see [restrictedSources.js](#restrictedsourcesjs) |
| `characterForm.js` | A character's two tag lists and three firsts between the API and the form - see [characterForm.js](#characterformjs) |
| `newPassword.js` | `newPasswordProblem(password, again)`: what is wrong with a new password typed twice, or `null` - empty, more than `MAX_PASSWORD_BYTES` (72) UTF-8 bytes, or the two differ. The server's only two checks, repeated so `/reset` and Settings → Password can answer before a round trip; there is no minimum length, and the server stays authoritative |

### payloads.js

Add's create and Modify's save build each entry body through the same function:
`buildAnimePayload`, `buildAnimeMoviePayload`, and `<type>FieldsPayload` for
the other ten (`movie`, `tvShow`, `cartoon`, `manga`, `book`, `comic`, `game`,
`hComic`, `hGame`, `hentai`).

- A `<type>FieldsPayload` returns the entry's own fields only. The page
  resolves (and may create) the franchise and series and adds `franchise_id` /
  `series_id` to the result.
- `movie` through `comic` take the status default as `{ defaultStatus }`, the
  page's `/defaults`-resolved value, since this module holds no page state, and
  fall back to the type's built-in one.
- **A blank finished count is `null`, never `0`**, in every builder: `ep_fin`
  (the watching types), manga `vol_fin` / `vol_fin_page` / `ch_fin`, book
  `vol_fin` / `arc_fin` / `ch_fin`, comic `issue_fin`, and h-comic `page_fin` /
  `ch_fin`.
- Every progress count and total is sent as a float, a fraction kept;
  `vol_fin_page` stays a whole number.
- Every body's `sources` (the `SourcesEditor` array) goes through the one
  `sourcesPayload`.
- `hComicFieldsPayload` and `hGameFieldsPayload` never send
  `highlight_group_order`: it is each viewer's own, written through `PUT
  /api/me/highlight-group-order/{media_id}`.
- `hGameFieldsPayload` sends a multi-choice list through `choiceList(value,
  vocabulary)`: `null` stays `null`, a list (`[]` included) goes in vocabulary
  order.
- `hComicFieldsPayload` leaves `animation_status` out while
  `animation_status_source` is `"derived"`, since the server refuses (422) any
  value but the served one.
- `hentaiFieldsPayload` and `hComicFieldsPayload` send `mal_id` only beside a
  `mal_link`: the single-entry Replace, Fill and Replace derive the id from the
  link.

### entrySave.js

- `entrySaveBody(mediaType, payload, form, {cast, contentLabels, needsWork})` -
  a media entry's columns plus `credits` and `tags` (`buildCreditsPayload`),
  `cast` (`castSavePayload`), `cover_image_id` (the form's
  `pending_image_id`), `needs_work` and `content_labels` (`entryLabelKeys`),
  each left out when not given.
- `groupSaveBody(kind, payload, {rating, needsWork, contentLabels,
  franchiseType})` - the same for a collection, franchise or series.
- `entitySaveBody(payload, {rating, imageId})` - the same for a studio,
  publisher, person or character.
- `saveToast(type, kind)` - "<Type> added successfully.", "<Type> updated
  successfully." or "<Type> updated and enriched successfully."
- `franchiseMissing(form)` - the form names no franchise, picked or typed.

### enrich.js

Used by Add after every create and by Modify's Save & Replace, over `POST
/api/data-control/replace/<type>/<id>`.

- `runAutofill(type, id)` resolves `{status: "success" | "warning" | "error",
  message}` (plus the server's `warnings` on a warning) and never rejects. A
  200 with `status: "warning"` is a warning; any non-2xx is an error carrying
  the server's `detail`.
- `enrichEntry(type, id)` runs it and re-reads the entry: `{entry, status,
  message}`, `entry` null when the Replace or the re-read failed.
- `showEnrichToast(showToast, result, successMessage)` toasts green on
  success, the server's message in yellow on a warning, and "Saved, but
  autofill failed: <message> - run Autofill later." in yellow on an error.

### labelTags.js

Three content labels have a Label tag (`TAG_FOR_LABEL`, mirroring
`app/services/domain/label_tags.py`) on the nine types with the field
(`LABEL_FIELD_TYPES`, `hasLabelField`).

- The pure sync functions: `tagsForLabels`, `labelsForTags`, `applyLabelEdit`
  and `applyTagEdit`, which refuses removing NSFW while 輕微色情 or 擦邊肉番
  stays.
- `withNsfw` and `NSFW` live here and are re-exported from
  `ContentLabelPicker`, whose `onEdit` prop receives the admin's ticks while
  `onChange` receives loads.
- Which labels bring nsfw the picker reads from the label list it loads
  (`nsfwBringers` over each row's `also_carries`). `NSFW_BRINGERS` is a copy of
  the code's `brings_nsfw` kept only for what runs without that list: the
  Label-tag sync (through `hooks/useLabelTagSync.js`) and the picker's savers,
  whose set the server puts through the same rule anyway.

### gamePlatforms.js

- `platformFamilies(options)` - `{console: family}`, read off the loaded `Game
  Platform` options' `family`.
- `withPlatformFamilies(raw, families)` - the tags string with each console's
  family added and the main platforms first, the browser half of
  `with_platform_families` in `app/utils/game_vocabulary.py`. The Game form's
  Platform field runs every change through it.
- `MAIN_PLATFORMS` - the six families, in order, kept equal to
  `GAME_PLATFORMS` by a unit test.
- `mainPlatformsFirst(values)` - the main platforms in that order, then every
  other value in the order it had. The library's Platform filter orders with it
  too.

### hComicRegion.js

- `REGION_ONLY_FIELDS` - JP: `h_comic_name_jp`, originality, animation status,
  series number, page total and `page_fin`. KR: `h_comic_name_kr`, chapter
  total, `ch_behind`, `ch_fin`, author, official source and
  `highlight_group_order`. The catalogue and reader columns mirror the server's
  `REGION_CLEARS` / `LIST_REGION_CLEARS`.
- `showsField(region, field)` - a region-only field shows on its region, and on
  none while the region is unset.
- `clearedForRegion(form)` - blanks the other region's fields before a save.
  Names are kept. The KR-only author and official source are credits the
  server does not clear, so they are cleared here.
- `progressFor(entry)` - pages on JP, chapters on KR.

### restrictedSources.js

The names are fixed in code per media type and variant (`all`, or h-comic's
`JP` and `KR`); the table is in [/add](../admin-pages/add.md#add-addjsx).
`picks` is the type's `restricted_prefill` from `/defaults`, null for the
built-ins.

- `prefillVariants(mediaType)` - `[{ key, label, names, builtIn }]`, for
  `/defaults`.
- `restrictedSourcesFor(mediaType, region, picks)` - `{ prefill, suggestions }`:
  the picked names, then those plus every other name. `region` matters only to
  h-comic, where an unset region gets what both regions prefill.
- `withRestrictedSources(rows, names)` - adds the missing ones.
- `defaultRestrictedSources(mediaType)` - the built-in rows every
  `formFactories.js` factory with a list starts from.
- `startingSources(mediaType, rows, region, picks)` - a configured `sources`
  default with its restricted rows replaced by the pick.
- `followRegion(rows, from, to, picks)` - h-comic's Add form region change: it
  drops the old region's prefilled names only while untouched (no url) and adds
  the new region's.
- `mergeHComicAutofill(form, patch, picks)`.

### characterForm.js

- `CHARACTER_TAG_FIELDS` (`appearance` → `Character Appearance`, `trait` →
  `Character Trait`), `characterTagsToForm(character)` (each array comma-joined
  for `MultiSelect`) and `characterTagsPayload(form)` (trimmed, non-empty
  values, `[]` when empty, since the server replaces a list wholesale). Shared
  by Add's `POST` and the Modify tab's load and `PUT`.
- The three firsts a character and an identity both carry:
  `CHARACTER_FIRST_FIELDS` (`first_mention`, `first_appearance`,
  `first_encounter`, each with its label and hint),
  `CHARACTER_FIRST_PLACEHOLDER` (`第1卷 第13章, 1-13, S1 ep 8`),
  `firstsToForm(record)` (`""` when unset), `firstsPayload(form)` (trimmed, a
  blank one as `null`) and `firstsRows(record)` (the detail pages' `InfoCard`
  rows, only the firsts that are set).

## Covers and images

| File | Purpose |
|---|---|
| `covers.js` | Every image URL and focal point - see [covers.js](#coversjs) |
| `clipboardImage.js` | Copy an image to the clipboard (quotes, memes); `copyTextToClipboard(text)` for plain text (a quote line, `OnceLinkModal`'s link) |

### covers.js

- `getCoverUrl` and `FALLBACK_SVG` - `/api/covers/<key>` on every host, since
  that route applies the same visibility gates the API does. A
  `library/`-prefixed key (an uploaded image) resolves to `/static/<key>`
  instead, because its content-hash name says nothing about an entry. Images
  come off local disk, so there is no hostname switch and no bucket URL.
- `thumbUrl(url)` - the small version, for anything at card size or smaller
  ([design rule 8](../design-system.md#rules)).
- `withMediaType` - tags a fetched list, so the convention-filename fallback
  knows which folder to look in. An untagged entry falls back to the
  placeholder rather than a broken URL.
- `getFranchiseCover` / `getSeriesCover` / `getCollectionCover` - `{ url, focus
  }` (`NO_COVER` is the centred placeholder). A borrowed cover keeps the focal
  point of the entry it came from; a convention-filename cover is centred.
- **`getSeriesCover` takes one flat combined list, and its caller must pass
  every entry list the page loaded.** A series whose `cover_entry_id` points at
  a type left out silently falls back to the placeholder. Passing fewer lists
  than the page loaded is the standing bug here, and it fails silently.
- `focusStyle(focus)` (the style a cropped `<img>` takes, undefined when
  centred), `entryCover(entry)` (an entry's own `{ url, focus }`), and
  `parseFocus` / `formatFocus` (the stored string to `{ x, y, zoom, fit }` and
  back; the centre at zoom 1 is stored as null).
- `isLocalHost`, and `getQuoteImageUrl`: quote images live under
  `static/quotes/`, and a `library/` key resolves as `getCoverUrl` resolves
  one.

## Lists, trees and graphs

| File | Purpose |
|---|---|
| `status.js` | Status button configs (`getStatusButtonConfig`, `getReadingButtonConfig`, `getPlayingButtonConfig`) and `getCardStatusConfig(type, status)`, which picks between them from two `Set`s (`READ_TYPES`, `PLAY_TYPES`), so a new media type is one entry |
| `mediaTabs.js` | `buildMediaTabs(rows)`: the franchise and series hubs' "Media" tab row from `{ label, type, entries, offered }` rows → `{ tabs, countOf, total, completed }`. A tab shows when offered and non-empty, and its count and the hero's totals come from the same rows, so no tab is shown without being counted. `isCompleted(type, entry)`: the entry's own status field holds one of `COMPLETED_STATUSES` |
| `gatedTypes.js` | The gated-type question - see [Gated media types](../components.md#gated-media-types). `GATED_TYPES`, `canSeeGatedType`, the list filters, `REQUIRED_LABEL_FOR_TYPE` (mirrors the backend's) with `requiredLabelsForType` / `requiredLabelsForFranchiseType`, and `FRANCHISE_FAMILY_FOR_TYPE` with `inFranchiseFamily(franchiseType, family)`: `H-Comic`, `Hentai` and `H-Game` are one family, `RESTRICTED_FAMILY` (`restricted`) |
| `recordSummary.js` | What `RecordSummaryCard` shows per type - see [recordSummary.js](#recordsummaryjs) |
| `requests.js` | The words the request pages print: `requestKindLabel` / `requestStatusLabel` (a code with no label prints as itself), `DELETED_ACCOUNT` ("deleted account", for a null username) and `formatRequestDate` |
| `resourceTree.js` | The Resources tree's move arithmetic, pure: `findNode`, `parentIdOf`, `childrenOf`, `countDescendants`, `countByKind`, `flattenGroups`, `canDropInto` (refuses a group into itself or any descendant, and an item as a parent), `moveAmongSiblings` and `moveInto` (each the reorder body `{parent_id, ordered_ids}`, the complete new child list, or `null`), and `applyReorder` for the optimistic cache update |
| `relationLayout.js`, `relationHandles.js`, `relationUndo.js` | Pure graph layout (union-find clusters on a hand-rolled grid; no dagre), handle geometry, undo stack |
| `choiceLayout.js` | `choiceLayout(nodes, edges, marks)` → `{items, arrows}`: one story of a game's choice graph laid out top to bottom, pure and unit-tested. The steps are in [Game choices: layout](../../systems/game-choices/ui.md#layout---frontendsrclibchoicelayoutjs) |

### recordSummary.js

Read off the list row, so nothing is fetched:

- `summarySpec(type)` - `kind` (entity / entry / group), the picture, the
  count, the `/entries` endpoint and the link list.
- `summaryNames`, `summaryLinks`, and `summaryOptionLine` (a picker row's
  second line).
- `summaryFacts(type, record, {franchise, series})` - an entity's gender, roles
  with their media types, affiliations, countries, active span, scopes or
  identities; an entry's type columns, primary release date, status columns,
  franchise and series; a group's type and franchise.
- `flattenEntryGroups(groups)` - an `/entries` answer as distinct entries,
  newest first, each carrying every group label it sits under.
