# Entity components: display

Last verified: 2026-12-16

Cards, info slips and library helpers for studios, publishers, people,
characters and identities. The entity cards themselves (`StaffCard`,
`CharacterCard`) are in [cards](layout-and-cards.md#componentscards); the cast's
cards in [cast](cast.md#cards).

## On an entity's page

| Component | What it is |
|---|---|
| `info/EntityHeading.jsx` | The head of every entity page: one mono line with the kind (Person, Studio, …) and `count`, then the name as the `h1`. `creditedEntries(n)` ("3 credited entries") and `appearances(n)` ("1 appearance") word the count |
| `info/EntityProfileControls.jsx` | `AdminToolbar` and `RatingSelect` - see [EntityProfileControls](#entityprofilecontrols) |
| `info/EntityLinksCard.jsx` | The **Links** slip: one `SourceLink` row per set field of `links` (`[{ field, site }]`), in the list's order; nothing when no field is set. `ENTITY_LINKS` holds each type's list: person IMDb, MyAnimeList, AniList, Twitter, Instagram, pixiv; studio MyAnimeList, AniList, IGDB, Website; publisher IGDB, Website; character (and an identity, reading its character) MyAnimeList, AniList |
| `info/CompanyCredits.jsx` | A studio's or publisher's credits: the credit sort, then one section per `/entries` group, each entry a `MediaCard variant="credit"`; "No credited entries" for none. Its named export `CreditSortControl({ creditSort })` is the `SortControl` the person page draws above its own groups too |
| `info/tagChips.jsx` | `tagChips(values)`: an appearance or trait list as `Chip`s, or null for an empty list so the `InfoCard` row shows its "—" |
| `info/WorkGallery.jsx` | An author's or illustrator's works on the person page - see [WorkGallery](#workgallery) |
| `info/ClubMembership.jsx` | Club membership on the person page - see [ClubMembership](#clubmembership) |
| `add-tabs/PersonAddTab.jsx` | Exports `PersonFields` (the editor) and `useRoleScopes` (the legal role → media-type map from `GET /api/person/role-scopes`), both reused by `modify-tabs/PersonModifyTab.jsx` |

The studio and publisher pages draw their credits as `MediaCard`s. The person
page keeps a small local card (cover, title and media type), and the character
and identity pages `CastingCard`, because what they list is a work credited or a
part cast, not the work's library card.

### EntityProfileControls

- **`AdminToolbar`** is the dashed admin strip: **Edit** to
  `/modify?id=<system_id>&type=<type>`, plus **Autofill & update** when the page
  passes `onAutofilled`. That POSTs `endpoints.{character|person|studio}.autofill(id)`,
  reads **Autofilling…** while it runs, hands the response to `onAutofilled` and
  toasts **Autofill completed** or the server's `detail`.
- **`RatingSelect`** is the viewer's own rating, Unrated plus `MY_RATINGS`,
  saving on change. The pages draw it for a holder of `self.list` and save it
  through `useMyRatingSaver`.
- There is no remark control: an entity's remarks are its Notes card.

### WorkGallery

A **Works** slip with the count, then a grid of square library thumbnails, each
with its caption, from `GET /api/person/{id}/work-images`.

- It asks only for a person whose `roles` hold `author` or `illustrator`, and
  draws nothing while loading or for an empty gallery. A failed read says "Works
  could not be loaded."
- The app has no lightbox, so a tile links to the full picture in a new tab.
- A gallery picture has no focal point, so its thumbnail says
  `data-focus="none"`.
- It is edited in the person form (`WorkImagesEditor`).

### ClubMembership

Over `GET`/`PUT /api/person/{id}/clubs` and `/members`. It renders and fetches
nothing for a session that cannot see h-comic.

- **A club** (a person holding the `club` role) lists its **Members** in the
  club's order. An admin edits them in a draft (a grip per member, remove, a
  search to add), and Save PUTs the whole ordered `member_ids`.
- **A person** lists the **Clubs** they belong to, ordered by name, so with no
  grips. An admin is offered that editor on anyone holding an `h-comic`-scoped
  role.

## On a media entry's page

| Component | What it is |
|---|---|
| `info/PersonLinks.jsx` | `creditValue(item, role, legacyValue)` for an InfoCard credit row: links built from `credit_refs` (plain names without `view.person`), or the legacy comma-joined string when the entry has none, which is also what a viewer without the Credits permission sees. `creditLabel(item, role, fallback)` takes the heading from the ref, so 原作 / Author / Writer stays owned by `credit_label()` on the backend |
| `info/StudioLinks.jsx` | The same for studios and publishers - see [StudioLinks](#studiolinks) |
| `info/GenresCard.jsx` | `GenresCard({ item })`: the **Genres** `InfoCard` of anime, anime movie, movie, TV, cartoon, manga, book and comic - Genre (Main) and Genre (Sub) side by side, Label below. Nothing when none of the three holds a value (`hasGenreTags(item)`); one set and another not gives the unset one the card's "—". It sits directly below Information, on manga and book below Production, on comic after Events. Content labels are not these and stay with `ContentLabelChips` |
| `info/BookUnitParts.jsx` | A book unit wherever units are listed (the book page's Units slip, Future Releases' Books tab): `unitName(unit)` (`name_cn` / `name_en` joined, else `display_key`), `UnitCoverThumb` (nothing without a cover) and `UnitReleaseDates` ("JP 2027-03 · TW 2027-09-15", an unset date left out, nothing with neither) |

### StudioLinks

- `StudioLinks` takes a `base` prop (default `/studio`). `studioValue(item)`
  reads `studio_refs`, `publisherValue(item)` reads `publisher_refs` with
  `base="/publisher"`. Names are plain text without `view.studio` (studios and
  developers) or `view.publisher` (publishers).
- A game's Production & Release card uses both: Developer through `studioValue`,
  since a developer *is* a studio, and the publisher row through
  `publisherValue`. The same publisher row is on Anime, AnimeMovie, Manga, Book
  and Comic.
- `publisherLabel(item, fallback)` returns `publisher_refs[0].label`, the
  backend's `credit_label("publisher", media_type)`, so no page hard-codes
  台灣代理商 or 發行商. The fallback is reached only with no publisher credited.

## Library helpers (`lib/`)

| File | What it is |
|---|---|
| `characterCards.js` | The character library's cards - see [characterCards.js](#charactercardsjs) |
| `entityFilters.js` | The entity libraries' FilterDefs - see [entityFilters.js](#entityfiltersjs) |
| `entitySorts.js` | `entitySorts({ count, countLabel, ownData })`: an entity library's sorts as `SortControl` options - Name (A to Z), the count it shows (most first) and, with `ownData`, My rating (best first). `EntityLibrary` falls a tie through to the name |
| `groupSort.js` | `groupSortOptions(ownData)`: Title, then for a viewer with a list My rating and Expectation (both best first) - the sorts of the three group libraries and the collection hub's members |
| `creditSorts.js` | The credit lists' sorts - see [creditSorts.js](#creditsortsjs) |
| `sortDirection.js` | `directed(compare, reversed)`: the comparator, run backwards when reversed. `effectiveDirection(descending, reversed)`: "asc" or "desc", what `SortControl` shows |

### characterCards.js

`characterCards(characters)` flattens the `/api/character/` list into one card
per character, and one per identity of its `identities`, each right after its
character. The library sorts them afterwards, an identity card by its own name.

- **An identity card has its own** `public_id` (so it links to the identity
  page), `display_name`, `display_photo_file` / `display_photo_focus` and
  `display_gender`, plus `card_kind: "identity"`, `identity_id` and a unique
  `card_id`.
- **It carries its character's** `public_id` as `character_public_id`,
  `character_display_name`, face for its footer (`character_photo_file` /
  `character_photo_focus`), and `my_rating`, `role`, `media_types`,
  `restricted`, `appearance`, `trait` and `casting_count`, so it filters as the
  character does.
- **Every card of a character** carries `search_names`, the names of the
  character and of all its identities, and `has_identities`.

It exports the `Characters` / `Identities` / `Has identities` / `No identities`
filter option labels.

### entityFilters.js

What each group offers and matches is in
[Entity libraries](../pages/entity-libraries.md). The groups, in order:

| Defs | Ordinary | Advanced |
|---|---|---|
| `characterFilterDefs(auth)` | Entry type, Role, Gender | Card, Identities, My Rating, Appearance, Trait |
| `personFilterDefs(auth)` | Entry type, Type, Gender | Content rating, My Rating |
| `studioFilterDefs(auth, { studios })` | Entry type, Country | Content rating, Relation, My Rating |
| `publisherFilterDefs(auth)` | Entry type, Kind, Country | Content rating, Relation, My Rating |

- **Entry type** offers the entity's plain types, **No entries** (an empty
  `media_types`), then a **Restricted** parent over the gated types the entity
  can have, keeping only those `canSeeGatedType` allows. A publisher's matches
  `media_types` ∪ `scopes`, so one offered on a type but not yet credited on it
  is still found.
- **Entry type's `idle(item)`** is why a library opening with nothing ticked
  still hides a row whose entries are all of restricted types: `applyFilterDefs`
  honours it for a def with nothing chosen.
- **My Rating** is left out without `ownData`.
- **Content rating** (`contentRatingDefs(auth)`) offers
  `contentRatingsVisibleIn(auth.mode.key)`, a row with none counting as normal.
  It is left out where only normal could occur: safe, normal, or no mode.
- **Relation** reads the list's `has_relations`, which counts only related
  companies the viewer may see.
- **Country** on a studio has a chip for each country more than five studios name
  (`studioChipCountries`), then Others and Not set.
- `valuesByCount` orders a `set-dynamic` group's values most-carried first, ties
  by name. Unrated / Not set is added for null.
- `publisherKindLabels(item)` names the kinds a publisher falls under, for its
  list view.

### creditSorts.js

- `creditSortOptions(ownData)`: Release date (the default, newest first), My
  rating (best first, only with `ownData`), Public rating (highest first).
- `publicRating(type, entry)`: Metacritic on a game and an h-game, MAL on every
  other type.
- `sortCredits(entries, type, sort, reversed)`: a sorted copy. An entry with no
  value for the sort is last in both directions, so it does not use `directed`,
  which would bring the blanks to the top. A tie goes by release date, newest
  first.
