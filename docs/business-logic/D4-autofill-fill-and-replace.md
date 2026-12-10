# D4. Autofill, Fill, and Replace

## Which Control Center runs fetch from external sources

- Fill / Replace per type, Fill All, Replace All
- Check & Download Covers' Download (D2): the type's fill, per missing cover

## Autofill & Update (media)

- This is the Single-Replace pipeline

- Runs on:
    - Autofill & update on the media entry's detail page
    - Add save, every media type: after the media entry, cover, credits, labels and cast are saved (D5)
    - Modify: Save & Replace, every media type (Save fetches nothing)
    - Seasonal page: bulk Autofill & update, each anime with a MAL link, one at a time

1. Media entry not found → 404 (not found)
2. Read each source's id out of the media entry's links (MAL id from the MAL link, …)
3. Fetch from the type's sources in order (table below; what each source writes: tab A)
4. Post-processing (D3); Anime: then previous-episode counts (D1)
5. Save (commit)
6. Run the type's Sync (table below): Sync: Anime rebuilds seasonal rows; most others add new values to the system options
7. Result shown: green success; yellow "\<name\> saved, but: \<reasons\>" when a source failed or warned, with what the other sources wrote kept

- Crash before the commit → this Autofill's writes rolled back; the saved media entry stands
- Sync fails after the save → fetched values kept; yellow warning naming the Sync, not an error
- Never written to the Data Control log, from any page
- Comic, Comic Vine's hourly request limit used up: nothing fetched, yellow warning

| Type | Sources, in order |
|---|---|
| Anime | MAL, AniList |
| Anime Movie | MAL, AniList |
| Movie | TMDB + OMDb |
| TV Show | TMDB + OMDb |
| Cartoon | TMDB + OMDb, by airing type |
| Manga | MAL, AniList |
| Book | MAL, AniList; no MAL link + Open Library id → Open Library only |
| Comic | Comic Vine |
| Game | IGDB, SteamDB row, Steam, HowLongToBeat (misses retried), Steam capsule, Steam header |
| H-Comic | MAL |
| H-Game | DLsite, IGDB (no cover), SteamDB row, Steam, HowLongToBeat, Steam capsule, IGDB cover, Steam header |
| Hentai | MAL |

| Type | After the save |
| --- | --- |
| Anime | Sync: Anime (seasonal rows) |
| Anime Movie | Sync: Anime Movie (option sync) |
| Movie | Sync: Movie |
| TV Show | Sync: TV Show |
| Cartoon | Sync: Cartoon (option sync) |
| Manga | Sync: Manga (option sync) |
| Book | Sync: Book (option sync) |
| Comic | Sync: Comic (option sync) |
| Game | Sync: Game (option sync) |
| H-Comic | Sync: H-Comic |
| H-Game | Sync: H-Game |
| Hentai | Sync: Hentai |

- Count cleanup (R7) on every type: Autofill, Fill, Replace, Pull, Calculate

## Autofill & Update (entity)

- Its own route per entity (`/api/studio|publisher|person|character/{id}/autofill`), not the Single-Replace pipeline

- Runs on: Autofill & update on its detail page; Add save; Modify: Save & Replace

1. Not found → 404 (not found)
2. Read its source ids out of its links
3. No source id → 422 ("… has no … link to autofill from."), nothing fetched
4. Fetch from its sources, in order, blank fields only (R11): person MAL, then TMDB (by the IMDb id); studio MAL, then IGDB; publisher IGDB; character MAL
    - Studio, publisher: an IGDB page link with no id → the id looked up by the page's slug first (one request), then IGDB
5. Character only: display name prefers a filled CN name, as on save
6. Save (commit)
7. Result shown: green "Autofill completed"; yellow "Autofill ran, but: <reasons>" when a source failed, with what the other source wrote kept

- No post-processing, no Sync as not needed
- Never written to the Data Control log

## Fill (per type)

1. Game, H-Game: the cached Steam library forgotten
2. Read every media or entity entry's source ids out of its links; save
3. Genre values recorded from a source that are all mapped or blocked by now: cleared, so the tag fields alone decide whether the source is asked again
4. Pick the media or entity entries to fetch by the type's rule (What Fill and Replace pick, below); none → "No entries need filling."
5. Anime, Anime Movie, Manga, Book: AniList scores pre-loaded for the picked media entries
6. Per picked media or entity entry: page closed → stop; source's rate limit used up → stop; fetch; save
7. Local derivations (post-processing) over every media entry of the type, not just those fetched; a failure is logged and skipped (D3, Post-processing)
8. The type's after-steps (table under Replace)
9. One row written to the Data Control log

- Media or entity entry crash → it is rolled back, counted failed, run goes on
- Source failure → other sources' writes kept, media or entity entry counted failed with its reasons
- Warning only → media or entity entry counted filled, warning kept in Details
- Log row status: Success; Partial (some failed, or some skipped for a used-up rate limit); Failed (every tried media or entity entry failed, or a crash); Aborted (page left or Force Stop)
- Fill writes only into blank fields, MAL rating / rank, AniList and IMDb scores included; Replace rewrites them
- Every source's date write (Tenrai, TMDB, IGDB, DLsite, Comic Vine, Open Library) replaces a partial date only with a fuller one that agrees on the parts already stored, never a less complete one; a partial TW date may be completed from the JP date where TW takes JP (anime TW from MAL's JP date, Book TW from Open Library's JP copy)
- Pause between media entries: 1 s for MAL types and Comic; 0.5 s for Game, H-Game; none for TMDB types

## Replace (per type)

1. Game, H-Game: the cached Steam library forgotten
2. Pick every media entry with the type's source id or link (What Fill and Replace pick, below); none → "No … entries found to replace", the run goes on
3. Anime, Anime Movie, Manga, Book: AniList scores pre-loaded for the picked media entries
4. Per media entry (its source ids read from its links as part of its Autofill): page closed → stop; rate limit used up → stop; the type's Autofill minus its after-syncs (Anime: also minus the franchise-wide previous-episode pass); save
5. Post-processing over every media entry of the type, not just those fetched; a failure is logged and skipped (D3, Post-processing), as Fill
6. The type's after-steps, once for the run (table below)
7. One Data Control log row, same statuses as Fill

- Media entry crash, source failure, warning: handled as in Fill
- No bulk Replace: Comic (Autofill only); no Replace at all: Studio, Publisher, Person (MAL), Person (TMDB), Character


## What Fill and Replace pick (per type)

- Each row: Fill picks the media or entity entry when it has what "Fill needs" says and any one field of the row is empty; Replace picks every media entry with the id or link in its column, whatever is empty
- Replace overwrites only what its column names, with the source's value; every other field is written only when empty, by Fill and Replace alike (full list per source: tab A)
- Genre tags: Fill writes them only into an empty field; Replace adds them beside what each field holds
- Empty: blank, an empty list, or a date short of a day; 0 is a value
- Not counted as empty:
    - A date short of a day on a Comic, or a Book on the Open Library row (both sources give only a year)
    - A date marked "No day" (R3)
    - A field marked Does not exist (R3); Fill and Replace never write into it either
    - MAL rating / rank and every AniList field, while not out yet (Not Yet Aired, Not Released, 未出)
    - Manga, Book volume and chapter totals, until 完結
    - H-Comic chapter total, unless KR and 完結
    - Anime previous-episode count, unless a TV or ONA with a season part and no special episode
    - A genre field, unless every genre field of the media entry is empty and it has no source values
    - Label, on Game (H-Game counts no genre field)
    - Alt name (people, characters)
    - HowLongToBeat link and times, after a search missed (Fill only; Replace and Autofill retry it), or with no Latin name to search by
- Genres (Genre Main, Genre Sub, Label; Game: Game Genre, Game Theme, Game Mode, Game Platform): at the start of each run, a media entry with no pending source value loses all its source values; one whose source returns nothing or only blocked values is picked again each run
- Picked every run, nothing new to fetch: a person TMDB has no gender for; a game missing a time HowLongToBeat does not have (a zero time is never written)
- Fill's own rule, never mixed with the completeness tier (R3)
- Rate limits: Comic stops when Comic Vine's hourly limit is used up; Game, H-Game when the Steam store window is (When a source's rate limit is used up, below)

| Type | Fill needs | Fill picks when any is empty | Replace overwrites | Replace picks |
| --- | --- | --- | --- | --- |
| Anime | MAL id | type, airing status, JP release date, TW release date, release season, MAL rating, MAL rank, episodes, runtime, studio, cover | MAL rating, MAL rank | MAL id or link |
|  | MAL id | AniList rating, AniList rank, AniList popularity rank, AniList link | AniList rating, AniList rank, AniList popularity rank |  |
|  | MAL id | genres (MAL) | genre tags added beside |  |
|  | MAL id; TV or ONA with a season part, no special episode | previous-episode count | — |  |
| Anime Movie | MAL id | release status, JP release date, length, MAL rating, MAL rank, studio, cover | MAL rating, MAL rank | MAL id or link |
|  | MAL id | AniList and genres, as Anime | as Anime |  |
| Movie | IMDb id | length, release status, US release date, IMDb rating, cover, director | IMDb rating | IMDb id or link |
|  | IMDb id | genres (TMDB) | genre tags added beside |  |
| TV Show | IMDb id; TV or no airing type | airing status, release date, IMDb rating, IMDb series rating, episodes, runtime, cover | IMDb rating, IMDb series rating | IMDb id or link |
|  | IMDb id; any other airing type (Special) | release date, IMDb rating, cover | IMDb rating |  |
|  | IMDb id | genres (TMDB) | genre tags added beside |  |
| Cartoon | IMDb id; TV | as TV Show, TV | as TV Show, TV | Movie / TV + IMDb id or link |
|  | IMDb id; Movie | airing status, release date, IMDb rating, runtime, cover | IMDb rating |  |
|  | IMDb id; any other airing type | as TV Show, Special | as TV Show, Special |  |
|  | IMDb id | genres (TMDB) | genre tags added beside |  |
| Manga | MAL id | serialization status, release date, end date, MAL rating, MAL rank, author, illustrator, cover | MAL rating, MAL rank | MAL id or link |
|  | MAL id; 完結 | volume total, chapter total | — |  |
|  | MAL id | AniList and genres, as Anime | as Anime |  |
| Book | MAL link | serialization status, JP release date, end date, MAL rating, MAL rank, author, illustrator, cover | MAL rating, MAL rank | MAL or Open Library id or link |
|  | MAL link; 完結 | original volume total, chapter total | — |  |
|  | MAL id | AniList and genres, as Anime | as Anime |  |
|  | Open Library id, no MAL link | JP release date, TW release date, cover, author | — |  |
| Comic | Comic Vine id | release date, issue total, cover, author, illustrator, publisher | — (no Replace) | — |
| Game | IGDB id | IGDB link, release date, studio, 發行商, cover | — | Steam or IGDB id or link |
|  | IGDB id | genres (IGDB) | genre tags added beside |  |
|  | IGDB link, no IGDB id | always picked, to look the id up | — |  |
|  | Steam appid | Metacritic score, US price and achievement total, all three | Metacritic score, hours played, achievements earned |  |
|  | a Latin name to search by | HowLongToBeat link, main, main + extras, completionist | main, main + extras, completionist |  |
|  | IGDB id | IGDB id of a credited studio or 發行商 | — |  |
| H-Game | as Game, no genres row | as Game | as Game (no Metacritic score) | as Game, or a DLsite link |
|  | DLsite product id | release date, cover, studio | — |  |
| H-Comic | MAL id | serialization status, release date, end date, cover | — | MAL id or link |
|  | MAL id; KR, 完結 | chapter total | — |  |
| Hentai | MAL id | airing status, release date, episodes, cover | — | MAL id or link |
| Studio | MAL id | MAL link, founded date, JP name, website, logo | — (no Replace) | — |
|  | IGDB id, or an IGDB link to look it up | IGDB link, logo, countries, founded date, website | — (no Replace) |  |
| Publisher | IGDB id, or an IGDB link to look it up | IGDB link, logo, country, founded date, website | — (no Replace) | — |
| Person (MAL) | MAL id | MAL link, EN name, JP name, photo | — (no Replace) | — |
| Person (TMDB) | IMDb id | EN name, photo, gender | — (no Replace) | — |
| Character | MAL id | MAL link, EN name, JP name, photo | — (no Replace) | — |

## After-steps of Fill and Replace (per type)

- Once per run, after post-processing

- A Control Center Fill or Replace of one type that ends Success or Partial → Calculate All after its after-steps (D3), trigger Auto, in the background on the server: leaving the page or Force Stop does not stop it, the page shows "Calculating…" until it ends; Autofill (the Replace a save or the Autofill button runs) never

| Type | After-steps, in order |
| --- | --- |
| Anime | Previous-episode counts for all anime; Sync: Anime |
| Anime Movie | Sync: Anime Movie |
| Movie | Sync: Movie |
| TV Show | Sync: TV Show |
| Cartoon | Sync: Cartoon |
| Manga | Sync: Manga |
| Book | Sync: Book |
| Comic | Sync: Comic |
| Game | Sync: Game |
| Studio | — |
| Publisher | — |
| Person (MAL) | — |
| Person (TMDB) | — |
| Character | — |
| H-Comic | Sync: H-Comic |
| H-Game | Sync: H-Game |
| Hentai | Sync: Hentai |

## Fill All / Replace All: every type in turn, then Calculate All, then Backup

1. Run each type in order: Anime, Anime Movie, Movie, TV Show, Cartoon, Manga, Book, Game, H-Comic, Hentai, H-Game; Fill All then Studio, Publisher, Person (MAL), Person (TMDB), Character
2. Between types: page closed → stop
3. A type that crashes logs Failed; the run goes on
4. Any crashed type → no Calculate All, no Backup; the run's log row Failed with the errors
5. Otherwise Calculate All runs (D3), logged with trigger Auto
6. Then Backup runs, logged with trigger Auto; refused or failed → the run's log row Failed
7. The run's log row Success, or Partial when some media or entity entries failed; each type's row and the Backup row listed under it

- Comic never in Fill All; Replace All also leaves out Studio, Publisher, both Persons, Character
- Gated types (H-Comic, H-Game, Hentai) always run, whatever the access mode of the person running them; the admin account (no access mode) does not see their buttons, but Fill All / Replace All still run them
- Person (MAL) before Person (TMDB), so MAL's values win

## When a source's rate limit is used up

- Comic Vine (~200 requests / hour) used up: Fill Comic stops, the remaining media entries named as skipped; Autofill skips with a warning
- Steam store (~200 requests / 5 min) used up: Fill / Replace Game, H-Game stop, the remaining media entries named as skipped; Autofill skips Steam with a warning
- OMDb (1000 requests / day, counted per server process) used up: Fill / Replace Movie, TV Show, Cartoon stop, the remaining media entries named as skipped; Autofill skips OMDb with a warning; never waited out
- Every other source: paced, never stops a run
- Media entries skipped for a used-up limit: named in the closing status line and counted in the log row's Details; the row Partial
