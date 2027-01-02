# Components: info slips

Last verified: 2027-01-02

`src/components/info`. The entity pages' slips are in
[Entity components: display](entity-display.md), the cast slip and its cards in
[cast](cast.md).

| Component | What it is for |
|---|---|
| `InfoCard` (and `InfoRow`) | A slip of label/value fields on one column grid |
| `NamingCard` | The names a record holds - see [NamingCard](#namingcard) |
| `GenresCard` | Genre (Main), Genre (Sub) and Label ([GenresCard](entity-display.md)) |
| `ScoreBlock` (and `Figure`, `FigureRow`) | The display figures (scores, ranks) on hairlines; the game page sets its Metacritic figures in a `FigureRow` |
| `EntityColumns` | An entity page's columns and its Profile card, wide and narrow ([Entity pages](../pages/entity-detail.md)) |
| `SourcesCard`, `SourceLink` | Where to watch, read or play, and where to look up - see [SourcesCard](#sourcescard) |
| `RelatedRecords` | Related franchises, series or companies, read and edited - see [RelatedRecords](#relatedrecords) |
| `RecordSummaryCard`, `RecordSummaryOption` | One record summarised on the Delete page - see [RecordSummaryCard](#recordsummarycard) |
| `AffiliatedPeople` | A studio's people (`GET /api/studio/{id}/people`), each a person link; nothing when there are none |
| `ClubMembership` | Club membership on the person page ([ClubMembership](entity-display.md)) |
| `RatingDistributionBlock` | How many of each rating |
| `AnnouncementBoard` | The dashboard's announcement cards |

## NamingCard

It lists the type's name fields (`getNamingFields`) that hold a value. A null or
blank name gets no row rather than a "—", and with none set the card is not
drawn. An h-comic lists its own region's name only (JP or KR); a character,
person, studio or publisher its four unprefixed names, the displayed one
included.

`namingRows(type, item)` is the same list as `InfoCard` rows, for the person
page, which leads its Profile card with the names instead of drawing a Naming
card.

## RelatedRecords

`type` is "studio", "publisher", "franchise" or "series". It reads and writes
`/api/{type}/{id}/related`. Each row links to its own kind's page with this
side's remark. A reader is shown nothing when nothing is related.

An admin gets an Edit mode: a remark input and a remove button per row, and a
`ComboBox` over every kind the type relates to. A company offers studios and
publishers together, each marked `· Studio` or `· Publisher`; a franchise
offers every franchise (`?limit=2000`, past the list route's default page).

The box sits in two places:

- **On a detail page** it saves through its own Save.
- **Under a Modify form** `onChange` makes it a part of the form. It opens in
  editing with no buttons, writes nothing, and hands every change up as the
  save's `related` list. The page remounts it (`key`) after a save.

What differs per type is one `KINDS` entry (title, routes, the kinds it relates
to), and per offered kind one `CANDIDATES` entry.

## RecordSummaryCard

One record of any type the Delete page handles, summarised so that two
similarly named records can be told apart: its picture, every name it holds,
label/value facts, filled external links and its `system_id`. An entity also
lists the entries it is credited on or cast in, from its own `/entries`
endpoint, newest first: the first five by name with type and year, then "+N
more". `heading` captions it, and children are drawn under the facts.

What each type shows is [`lib/recordSummary.js`](lib.md#recordsummaryjs); the
card only draws it. `RecordSummaryOption` is the same record as a
search-dropdown row: a small picture, the name, and one line of other names,
type and count.

## SourcesCard

It composes from two places, the `media_source` rows and the columns and tag
fields on the entry. A link the system acts on is a column, and a link only ever
displayed is a row ([`media_source`](../../data-model/credits-tags-sources.md#media_source)).

**Sections, in order**

1. **Exclusive Source** - a game's `gameExclusive` (its `exclusive_platform`),
   with a Font Awesome mark: the PlayStation, Xbox and Nintendo Switch brand
   icons, a desktop for PC, a phone for Mobile.
2. **The access section**, titled by media type (`accessHeading`): "Where to
   Watch", "Where to Read", or **"Where to Play"** for a game or an h-game.
3. **Where to Look Up** - the reference rows beside the column-backed links
   (`malLink`, `anidbLink`, `imdbLink`, `comicvineLink`, `openLibraryLink`,
   `igdbLink`). `anidbLink` is a hentai's AniDB page, after MyAnimeList.
4. **Guides and Notes** (`GUIDE_HEADING`) - the `guide` rows of both buckets, on
   a game or an h-game only, left out when there are none. Their names are free
   text, so they have no icon.

Rows keep the server's order and are never re-sorted. An `available === false`
row still shows, muted, its icon greyed, and without a link: it means "known not to be there", not
"hide this row".

**Storefront links sit with the access rows**, because a storefront is not a
reference database: `steamLink`, and an h-game's `dlsiteLinkJp` /
`dlsiteLinkTw` as "DLsite (JP)" / "DLsite (TW)". The access section shows for a
`steamLink` alone, so a game whose only place to play is its Steam page still
gets one.

**Tag fields: a marked row or a chip**

- **`exclusiveSource`** naming one of the `main` access rows moves that row to
  the head of its section as "Netflix (Exclusive)" and draws no chip. One no
  row matches keeps its `Tag` chip above the rows.
- **`originalSource`** on a TV show and a cartoon (`originalSourceAsAccess`) is
  never a chip. Each value leads the access section after any exclusive row, as
  "Disney+ (Original)": the matching `main` row, marked, or a plain row of its
  own with the platform's icon, since the original source vocabulary is much
  wider than the main sources. A movie's and an h-comic's stay chips.
- **`serializationPlatform`** on a manga and a book is never a chip either. Each
  value leads Where to Read, marked "週刊少年Jump (連載平台)", by the same rule.
  An entry may name several.
- A chip field arrives as one string joined by ", ", and is drawn as one `Tag`
  per value, duplicates across the three fields once.

**Icons**

- Each row leads with its site's icon, looked up by exact name in
  `lib/sourceIcons.js`. The favicons are files under `src/assets/source-icons/`,
  bundled with the SPA and never fetched from the sites. The icon names the
  site, so no source link carries a `Tag` beside it.
- Only `main` rows and the column-backed links are looked up. An Other or
  Restricted row's name is typed text, so it never gets an icon even when it
  matches one.
- `Official site` is the one exception to the map: every work has its own, so
  its icon is the entry's cover (`coverUrl`). With no cover the slot stays
  empty.
- A name with no icon (`Cinema`, `Other`, or a value added later) keeps an empty
  slot, so the names in a section stay aligned. The chips wear the same icons.
- **A new `Platform` or `Reference Source` value gets an icon** by saving its
  favicon there and adding its name to the map.

`SourceLink` (icon, name, external-link mark) is exported, and `EntityLinksCard`
draws its rows with it.
