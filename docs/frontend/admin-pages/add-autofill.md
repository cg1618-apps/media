# Add page: autofill and external search

Last verified: 2026-12-16

Rules:
[P1](../../business-logic/P1-add-modify-delete.md#filling-the-form-from-an-existing-media-entry-or-an-external-search-media-entries).
Routes and their answers:
[api/search.md](../../api/search.md#add-tab-picker-searches).

## Auto-fill from an existing entry

Every media tab has this box (`EntryAutofillSearch`). Typing filters that tab's
own list in the browser; picking a row copies its fields into the form
(`lib/autofill.js`, driven by `config/formFields/fieldMeta.js` and the
[auto-fill ticks on `/defaults`](tools.md#defaults-formdefaultsjsx)). It
fetches nothing from external APIs.

On h-comic a copied region carries the untouched suggested restricted sources
over to it (`mergeHComicAutofill`), as choosing the region by hand does, unless
the sources were copied too.

## External search box

Directly below the auto-fill box - and, on the person and character tabs, the
only kind of box - `components/forms/ExternalSearchBox.jsx` links the new
record to its record on an outside source. Which source each tab searches, and
what a pick writes:

| Tab | Source | Endpoint (`api/endpoints.js`) | Writes |
| --- | --- | --- | --- |
| Anime | MAL | `anime.searchMal` | `mal_id`, `mal_link`, blank `anime_name_roman`, then the MAL prefill (below) |
| Anime Movie | MAL (Movie and ONA) | `animeMovie.searchMal` | `mal_id`, `mal_link`, blank `anime_movie_name_roman`, then the MAL prefill |
| Manga | MAL (no novels) | `manga.searchMal` | `mal_id`, `mal_link`, blank `manga_name_roman`, then the MAL prefill |
| Hentai | MAL (Rx only) | `hentai.searchMal` | `mal_id`, `mal_link`, blank `hentai_name_roman`, then the MAL prefill |
| H-Comic | MAL (Hentai genre, no novels) | `hComic.searchMal` | `mal_id`, `mal_link` - no name, as h-comic has no Romaji column - then the MAL prefill |
| Book | MAL (light novels and novels) **and** Open Library, two boxes | `book.searchMal`, `book.searchOpenLibrary` | MAL: `mal_id`, `mal_link`, blank `book_name_roman`, then the MAL prefill; Open Library: `openlibrary_id` (a string), `openlibrary_link`, blank `book_name_en` |
| Movie / TV Show / Cartoon | TMDB | `movie` / `tvShow` / `cartoon` `.searchTmdb` | `imdb_id`, `imdb_link`, blank `*_name_en`, after a resolve (below) |
| Comic | Comic Vine, **on Enter** | `comic.searchComicVine` | `comicvine_id`, `comicvine_link`, blank `comic_name_en` |
| Game / H-Game | IGDB | `game.searchIgdb` / `hGame.searchIgdb` | `igdb_id`, `igdb_link`, blank `game_name_en` / `h_game_name_en`, then a blank CN and JP name from IGDB (below) |
| Person | MAL, then IMDb (TMDB's people), two boxes | `person.searchMal`, `/api/person/search-imdb` | MAL: as Character; IMDb: `imdb_link` only (the server reads the `nm` id from it) and a blank English name |
| Character | MAL | `character.searchMal` | `mal_link`, blank `name_jp` from the native name, blank `name_en` from the name in western order |

**Searching.** A search runs as you type, from two characters on, and a slow
answer to an earlier query never overwrites a newer one. Enter never submits
the Add form from the box. A failing source shows the server's `detail` (a
network failure, a generic line); "No matches" is shown only for a genuine
empty answer. **Comic Vine searches on Enter only**, with a hint under the box:
it allows 200 requests an hour.

## What a pick writes

A pick goes to a handler built in `Add.jsx` from `lib/externalPick.js`
(`makeExternalPick`). It writes the id (an integer for MAL, IGDB and Comic
Vine, a string for Open Library and IMDb), the link and the one name column the
table names, each **only where the form holds none**, and toasts "Linked to
<source>: <title>". The name column is the one the source's title actually is:
MAL's `title` is the romaji one.

- **A form already linked to a different record of that source is left as it
  is**, nothing is fetched, and a yellow toast says "Already linked to <source>
  <held> - clear it first to link another." Different means another id, or a
  link to another page (`pickConflict`; scheme, `www.`, query, fragment, a
  trailing slash and a trailing slug are ignored when comparing links).
- A form holding one half of the picked record (its id or its link) gets the
  other half.
- Every source's pick copies nothing beyond its id, link and name, MAL's and
  IGDB's extras below aside: the rest is the enrichment that runs after the
  create (see [Submit](add-saving.md#submit)), or, for a person or character,
  the record's own Autofill.

### MAL: the prefill

On anime, anime movie, manga, book, hentai and h-comic, `makeMalPick` writes
the id, link and romaji name at once, then fetches
`GET /api/<type>/mal-prefill/{mal_id}` (`endpoints.<type>.malPrefill`) and
merges the answer into **only the fields the admin has not filled**: a field
that is `null`, empty or whitespace, or that still holds the type's starting
value (`freshForm`, so a `/defaults` value or anime's `airing_status` "Not Yet
Aired"). A value the admin typed or changed is never replaced.

The answer carries what the type's MAL autofill would write, plus names and, on
the four ungated types, credits; the field list per type is in
[api/search.md](../../api/search.md#mal-prefill). An anime movie's release type
replaces only the form's untouched `Cinema`.

An answer that arrives after the admin picked another result is dropped. On
success the toast says how many fields were filled; when the prefill fails, the
id and link stay and an error toast says the details could not be loaded.

### IGDB: the CN and JP names

On game and h-game, `makeIgdbPick` writes the id, link and English name at
once, then calls `GET /api/game/igdb-names/{igdb_id}` or
`/api/h-game/igdb-names/{igdb_id}` (`endpoints.game.igdbNames` /
`endpoints.hGame.igdbNames`; [api/search.md](../../api/search.md#igdb-names),
[which names qualify](../../external-sources/igdb.md#cn-and-jp-names-for-a-pick)).
Each name goes into the form's CN field (`game_name_cn` / `h_game_name_cn`) or
JP field (`game_name_jp` / `h_game_name_jp`) **only while that field is
blank**.

- The green toast says what was filled: "Linked to IGDB: <title> (CN and JP
  names filled)", "(CN name filled)", "(JP name filled)", or "(no CN or JP name
  filled)" when IGDB held neither or both fields were already filled.
- An answer that arrives after another game was picked is dropped with no
  toast.
- When the request fails, the id, link and English name stay and an error toast
  says "Linked to IGDB: <title>, but its CN and JP names could not be loaded."
  followed by the server's `detail` when there is one.

The search itself asks IGDB for no such names, so the extra request is spent
only on the picked result.

### TMDB: resolved to IMDb first

Movie, TV show and cartoon rows are keyed by IMDb, and a TMDB result's
`external_id` is a TMDB ref (`movie/603`, `tv/1399`; a person's is
`person/6384`). `makeTmdbPick` first calls
`GET /api/<prefix>/tmdb-imdb-id?ref=<ref>` (`endpoints.<type>.tmdbImdbId`) and
only on an answer writes the two fields, under the same rules. A 404 (TMDB
holds no IMDb id) or a 502 writes nothing and shows an error toast telling the
admin to enter the IMDb link by hand. The person tab's IMDb box resolves the
same way, with `idField: null`.

### Comic Vine: the id has its own input

The pick sets `comicvine_id` beside the link. The form carries it
(`defaultComic`; hidden on `/defaults`) in a **Comic Vine ID** input beside
**Comic Vine Link**, and both pages send it as typed, with or without a link; a
link that reads overwrites it on the save
([D1](../../business-logic/D1-logic-that-does-work.md#ids-read-from-links)).

### Person and character

`makeEntityMalPick` writes MAL's native name into a blank `name_jp`, and MAL's
`title`, family-name-first ("Hanazawa, Kana"), turned to western order ("Kana
Hanazawa"; a name with no comma or with several stays as MAL wrote it) into a
blank `name_en` - no further request.

On the person form the English name is skipped when the four names would then
be another person's (`personNamesTaken` over `GET /api/person/`; the table does
not enforce it, as names are not unique), with a yellow toast saying so; the
link and the Japanese name still land.

Person and character forms carry only `mal_link`; the server derives `mal_id`
from it on save.
