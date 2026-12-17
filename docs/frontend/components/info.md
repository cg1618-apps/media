# Components: info slips

Last verified: 2026-12-16

- **`components/info`** — `InfoCard` (+`InfoRow`), `NamingCard`, `GenresCard`, `TimeToBeatCard`, `ScoreBlock`,
  `SourcesCard`, `RatingDistributionBlock`, `AnnouncementBoard`,
  `ClubMembership` (see [Entity components](entity-forms.md)),
  `RelatedRecords` (`type` "studio", "publisher", "franchise" or "series": the
  record's related records through GET/PUT `/api/{type}/{id}/related`, each
  row a link to its own kind's page with this side's remark; for an admin an
  Edit mode of rows with a remark input and a remove button, plus a
  `ComboBox` over every kind the type relates to - studios and publishers
  together for a company, each option marked `· Studio` or `· Publisher`;
  every franchise, `?limit=2000`, past the list route's default page, for a
  franchise - fetched when editing starts. A row is named by its
  `display_name`, or `getDisplayName` for a list that carries none (the
  franchise list); draws nothing for a reader when nothing is related. What
  differs per type is one `KINDS` entry - title, routes, the kinds it relates
  to - and per offered kind one `CANDIDATES` entry. The same box sits on the
  detail pages, saving through its own Save, and under the franchise, series,
  studio and publisher Modify forms, where `onChange` makes it a part of the
  form: it opens in editing with no buttons, writes nothing, and hands every
  change up as the save's `related` list; the page remounts it (`key`) after
  a save),
  `AffiliatedPeople` (a studio's people from `GET /api/studio/{id}/people`,
  each a person link; nothing at all when there are none),
  `RecordSummaryCard` (one record of any type the Delete page handles - entry,
  group or entity - summarised so that two similarly named records can be told
  apart: its picture, every name it holds, label/value facts, filled external
  links, its `system_id`, and for an entity the entries it is credited on or
  cast in, read from its own `/entries` endpoint under
  `["record-summary-entries", type, id]` and listed newest first, the first
  five by name with type and year, then "+N more". `heading` captions it,
  children are drawn under the facts. What each type shows is
  `lib/recordSummary.js`; the card only draws it. `RecordSummaryOption` is the
  same record as a search-dropdown row: a small picture, the name, and one line
  of other names, type and count).
  `NamingCard` lists the type's name fields (`getNamingFields`) that hold a
  value: a null or blank name gets no row rather than a "—", and with none
  set the card is not rendered at all, on every page that uses it. The
  fields it draws from are an h-comic's own region's name only (JP or KR),
  and a character's, person's, studio's or publisher's four unprefixed
  names — the displayed one included — (`NAMING_CONFIGS.character` /
  `.person` / `.studio` / `.publisher`). Its named export `namingRows(type,
  item)` is the same list as `InfoCard` rows, for the person page, which
  leads its Profile card with the names instead of drawing a Naming card.
  `TimeToBeatCard` is the game and h-game pages' **Time to Beat** card: one
  row of the recorded figures from `timeToBeatFields` (`lib/gameHours.js`),
  and nothing at all when none is recorded.
  `SourcesCard` exports its link row, `SourceLink` (icon, name, external-link
  mark), which `EntityLinksCard` draws its rows with.
  `SourcesCard` reads the entry's `sources` array (server-ordered — access
  rows in `sort_order`/insertion order, never re-sorted client-side), splits
  it into `access`/`reference` sections by `row.kind` - and, on a game or an
  h-game, a **Guides and Notes** section of its `guide` rows (both buckets,
  drawn as the other rows are, with no icon: their names are free text) after Where to Look Up, left out when there are
  none and on every other type (`GUIDE_HEADING`) - titles the access
  section by media type through `accessHeading(mediaType)` — "Where to Watch",
  "Where to Read", or **"Where to Play"** for a game or an h-game — and renders the
  column-backed
  `malLink`/`anidbLink`/`imdbLink`/`comicvineLink`/`openLibraryLink`/`igdbLink`
  props beside the reference rows (`anidbLink` is a hentai's AniDB page, drawn after MyAnimeList as
  "AniDB"), `steamLink` (a storefront, not a reference
  database) beside the **access** rows instead — the access section renders
  for a `steamLink` alone, so a game whose only place to play is its Steam
  page still gets one; a game's `gameExclusive` (its `exclusive_platform`)
  leads the card in an **Exclusive Source** section of its own, above Where to
  Play, with a Font Awesome mark - the PlayStation, Xbox and Nintendo Switch
  brand icons, a desktop for PC, a phone for Mobile; an h-game's `dlsiteLinkJp` / `dlsiteLinkTw` render
  beside it the same way, as "DLsite (JP)" / "DLsite (TW)" — and the tag-field props (`originalSource`,
  `exclusiveSource`) as `Tag` chips above them — except
  an `exclusiveSource` that names one of the `main` access rows, which moves that
  row to the head of its section as "Netflix (Exclusive)" (the icon still looked
  up by the bare name) and is not drawn as a chip too; one no row matches keeps
  its chip. A TV show and a cartoon pass `originalSourceAsAccess`, and their
  `originalSource` is then never a chip: each of its values leads the access
  section after any exclusive row, as "Disney+ (Original)" - the matching
  `main` row, marked, when there is one, and otherwise a plain source row of
  its own with the platform's icon, since the original source vocabulary is
  much wider than the main sources. A movie's and an h-comic's
  `originalSource` stay chips. A manga's and a book's `serializationPlatform`
  is read the same way and is never a chip: each value leads Where to Read,
  marked "週刊少年Jump (連載平台)" - the matching `main` row (its main sources
  draw from the Serialization Platform vocabulary, so a platform normally has
  one) or a row of its own; an entry may name several — one
  component composing from both the `media_source` table and the
  columns/tag fields. The split follows one rule (`app/services/domain/sources.py`):
  a link the system acts on (`mal_link`, `imdb_link`, `comicvine_link`,
  `openlibrary_link`) is a column, and a link that is only ever displayed is a
  `media_source` row ([data-model/credits-tags-sources.md](../../data-model/credits-tags-sources.md#media_source)).
  An `available === false` row still renders (muted, no link) — that state
  means "known not to be there", not "hide this row".
  Each row leads with its site's icon, looked up by exact name in
  `lib/sourceIcons.js` — the favicons are files under
  `src/assets/source-icons/`, bundled with the SPA and never fetched from the
  sites. Only `main` rows and the column-backed links are looked up: an
  Other or Restricted row's name is typed text, so it never gets an icon even
  when it matches one. `Official site` is the one exception to the map: every
  work has its own, so its icon is the entry's cover, passed in as `coverUrl`
  by each detail page — the same `/api/covers/` URL the page already shows,
  cropped to the square, so nothing is stored or fetched twice. An entry with
  no cover leaves the slot empty rather than shrinking the "No Image"
  placeholder into it. A name with no entry — `Cinema`, `Other`, or a
  vocabulary value added later — keeps an empty 16 px slot, so the names in a
  section stay aligned. A new `Platform` or `Reference Source`
  value gets an icon by saving its favicon there and adding its name to the
  map. The icon is what names the site, so no source link carries a `Tag`
  box beside it — the `Tag` chips are only the tag-field row above.
  Those chips wear the same icons: each tag field arrives as one string of
  values joined by ", ", so the card splits it back into one `Tag` per value
  (duplicates across the three fields drawn once), and a value the map knows
  — every `Platform` value in use but `Cinema` and `Other` — leads with its
  site's 12 px icon.
