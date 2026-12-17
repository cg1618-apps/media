# Add page: autofill and external search

Last verified: 2026-12-16

**Autofill search box (anime, anime movie, movie, TV show, cartoon, manga,
book, comic, game, h-comic, h-game, hentai).** Typing filters that tab's list
client-side; picking a row copies its fields into the form (`lib/autofill.js`,
driven by `config/formFields/fieldMeta.js` and the auto-fill ticks on
`/defaults`). Nothing is fetched from external APIs by this box. Every tab
draws it with `EntryAutofillSearch`, which holds its own query and dropdown,
and hands a pick to its `apply<Type>EntryAutofill` handler, built in `Add.jsx`
by `applyEntryAutofill(setForm, type)`. On h-comic a
copied region carries the untouched suggested restricted sources over to it
(`mergeHComicAutofill`), as choosing the region by hand does, unless the
sources were copied too.

**External search box.** Directly below the auto-fill box (and, on the person
and character tabs, the only box), `components/forms/ExternalSearchBox.jsx`
links the new entry to its record on an outside source. Which source each tab
searches, and what a pick writes:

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
| Person / Character | MAL | `person.searchMal` / `character.searchMal` | `mal_link`, blank `name_jp` from the native name, blank `name_en` from the name in western order |

Every search answers the same rows (`external_id`, `link`, `title`,
`title_alt`, `year`, `detail`, `cover_url`), so one component draws them all:
cover (or a placeholder block), title, second title, year and a detail line.
As-you-type it debounces 350 ms, fires nothing under two characters, and marks
an in-flight answer cancelled when the term changes, so a slow reply to an
earlier query never overwrites a newer one. Enter never submits the Add form
from the box. A failing source answers 502 with a human `detail`, which the
dropdown shows (a network failure gets a generic line); "No matches" is shown
only for a genuine empty answer. **Comic Vine searches on Enter only**
(`submitOnEnter`, with a hint under the box): it allows 200 requests an hour.

The box never touches form state; a pick goes to a handler built in `Add.jsx`
from `lib/externalPick.js`. `makeExternalPick` writes the id (an integer for
MAL, IGDB and Comic Vine, a string for Open Library and IMDb), the link and
the one name column the table names, each **only where the form holds
none**, and toasts "Linked to <source>: <title>". A form already linked to a
different record of that source - an id that is not the picked one, or a link
to another page (`pickConflict`; scheme, `www.`, query, fragment, a trailing
slash and a trailing slug are ignored when comparing links) - is left as it
is, and a yellow toast says "Already linked to <source> <held> - clear it
first to link another." A form holding one half of the picked record (its id
or its link) gets the other half. The name column is the
column the source's title actually is: MAL's `title` is the romaji one.
Person and character take their pick through `makeEntityMalPick`: MAL's
native name into a blank `name_jp`, and MAL's `title`, family-name-first
("Hanazawa, Kana"), turned to western order ("Kana Hanazawa"; a name with no
comma or with several stays as MAL wrote it) into a blank `name_en` - no
further request. On the person form the English name is skipped when the
four names would then be another person's (`personNamesTaken` over
`GET /api/person/`; the table does not enforce it, as names are not unique), with a yellow
toast saying so; the link and the Japanese name still land. Person and
character forms carry only `mal_link`; the server derives `mal_id` from it on
save and, on the create, fills names and photo from MAL then, whatever role a
person holds. The person form also
carries an **IMDb Link** field under **MAL Link** (`imdb_link`, placeholder
`https://www.imdb.com/name/...`, no picker): the server derives `imdb_id`
from it and, after MAL, fills what is still blank — the English name, the
photo, and the gender when TMDB says male or female — from TMDB.

**A MAL pick on anime, anime movie, manga, book, hentai and h-comic prefills the form.**
On a form already linked to a different MAL record it writes nothing, fetches
nothing and shows the "Already linked" toast. Otherwise
`makeMalPick` writes the id, link and romaji name at once, as above, then
fetches `GET /api/<type>/mal-prefill/{mal_id}` (`endpoints.<type>.malPrefill`)
and merges the answer into **only the fields the admin has not filled**: a
field that is `null`, empty or whitespace, or that still holds the type's
starting value (`freshForm`, so a `/defaults` value or anime's `airing_status`
"Not Yet Aired"). A value the admin typed or changed is never replaced. The answer carries what
the type's MAL autofill would write (dates, status, totals, ratings, airing
type and season; an anime movie's length and release type, which replaces only
the form's untouched `Cinema` - MAL's ONA is `ONA`, any type but Movie
`Other`), MAL's English and Japanese titles, its synonyms as the
alternative name, and - not on hentai or h-comic - the studio or author
credits as comma-joined names; the field list per type is in
[api/search.md](../../api/search.md#mal-prefill). An answer that arrives after the admin picked
another result - the form's `mal_id` has moved on - is dropped. On success the
toast says how many fields were filled; when the prefill fails, the id and
link stay and an error toast says the details could not be loaded. Every other
source's pick copies nothing beyond its id, link and name: the rest is the
enrichment that runs after the create (see **Submit**), or, for a person or
character, the create's own MAL autofill. The IGDB pick is the one other
exception (below).

**An IGDB pick on game and h-game fills the CN and JP names.**
`makeIgdbPick` (`lib/externalPick.js`) writes the id, the link and the
English name at once, exactly as `makeExternalPick` does - only where blank,
and nothing at all, with the "Already linked to IGDB …" toast, on a form
already linked to a different IGDB game, in which case nothing is fetched
either. It then calls `GET /api/game/igdb-names/{igdb_id}` or
`/api/h-game/igdb-names/{igdb_id}` (`endpoints.game.igdbNames` /
`endpoints.hGame.igdbNames`), which answers `{name_cn, name_jp}` - the
Traditional Chinese and Japanese names IGDB holds, either `null`
([api/search.md](../../api/search.md#igdb-names); the rule is in
[external-sources/igdb.md](../../external-sources/igdb.md#cn-and-jp-names-for-a-pick)).
Each goes into the form's CN field (`game_name_cn` / `h_game_name_cn`) or JP
field (`game_name_jp` / `h_game_name_jp`) **only while that field is blank**;
a name the admin typed is kept. The green toast says what was filled:
"Linked to IGDB: <title> (CN and JP names filled)", "(CN name filled)",
"(JP name filled)", or "(no CN or JP name filled)" when IGDB held neither or
both fields were already filled. An answer that arrives after the admin
picked another game - the form's `igdb_id` has moved on - is dropped with no
toast. When the request fails (a 404 or 502, or the network), the id, link
and English name stay and an error toast says "Linked to IGDB: <title>, but
its CN and JP names could not be loaded." followed by the server's `detail`
when there is one. The picker search itself asks IGDB for no names, so the
extra request is spent only on the picked result.

**TMDB picks resolve before they write.** Movie, TV show and cartoon rows are
keyed by IMDb, and a TMDB result's `external_id` is a TMDB ref (`movie/603`,
`tv/1399`; a person's is `person/6384`). `makeTmdbPick` first calls
`GET /api/<prefix>/tmdb-imdb-id?ref=<ref>` (`endpoints.<type>.tmdbImdbId`)
and only on `{imdb_id, imdb_link}` writes the two fields, under the same
rules: only where blank, and nothing on a form already holding a different
IMDb id or link ("Already linked to IMDb ..."). A 404 (TMDB holds no
IMDb id) or a 502 writes nothing and shows an error toast telling the admin to
enter the IMDb link by hand.

**Comic Vine writes `comicvine_id` too.** The save path does not derive it
from `comicvine_link` (only Fill does), so the pick sets it, the form carries
it (`defaultComic`; hidden on `/defaults`) in a **Comic Vine ID** input beside
the link, and both pages send it as typed, with or without a link.
