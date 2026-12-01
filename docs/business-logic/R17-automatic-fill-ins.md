# R17. Automatic fill-ins

## What a save fetches and derives

- A save fetches nothing, on every type (Add and Modify)
- Anime Add (create), without fetching, derives: MAL id from the MAL link; episode total capped to a sane value (episode clamp); Bahamut availability from its Bahamut source; season from the release month; season part from the title, else Season 1; previous-episode counts for its franchise and series; missing seasonal rows
    - On Add: a failure in these does not block the save; one empty music-status note per song list
    - Anime's local derivations, previous-episode counts and seasonal buckets: Add only, never on Modify's save (a partial update, PATCH), nor on the Seasonal page's bulk edits; Save & Replace re-derives through Autofill and Sync: Anime [GAP]

## Blank fields filled in after a fetch or save (post-processing)

| Type | Counts cleaned up | Bahamut link marked available | Season from Japanese release month | Season part from name | Season part set to "Season 1" when it is the only one | Other |
| --- | --- | --- | --- | --- | --- | --- |
| Anime | episodes | yes | TV only | EN name; Roman only when EN is blank | TV, only TV anime in the franchise | — |
| Anime Movie | — | yes | — | — | — | — |
| Movie | — | — | — | — | — | — |
| TV Show | episodes | — | — | EN name | only TV show in the franchise | — |
| Cartoon | episodes | — | — | EN name | TV, only TV cartoon in the franchise | — |
| Manga | volumes, chapters | — | — | — | — | — |
| Book, Comic | — | — | — | — | — | — |
| Game | — | — | — | — | — | SteamDB link from the Steam appid |
| H-Comic | — | — | — | — | — | — |
| Hentai | episodes (Replace only) | — | — | — | — | — |
| H-Game | — | — | — | — | — | SteamDB link from the Steam appid |

| Type | Post-processing runs on save | On Fill (every entry of the type) | On Replace / Autofill | On Calculate |
| --- | --- | --- | --- | --- |
| Anime | yes | yes | yes | yes |
| Anime Movie, TV Show, Cartoon, Manga | no | yes | yes | yes |
| Game | no | yes | yes | no |
| Hentai | no | no | count cleanup only | no |
| H-Game | no | yes | yes | no |

- Count cleanup: R6; season from Japanese release month and season part: R5
- Season / part derivations (season from month, season / part from title, "Season 1"): Anime on Add, Replace, Calculate; TV Show, Cartoon on Replace and Calculate only
- Bahamut: a Bahamut access link with no availability set → marked available; a set value never changed
- SteamDB link: added only when the entry has none; a hand-entered one wins
- Only blank fields filled: nothing holding a value overwritten; never marks anything completed (completion lives on each person's list row)

## Episodes before this season (Anime previous-episode count, R6)

- Runs on: an anime Add (that entry's franchise + series group); anime Fill and Replace, Calculate (every franchise)

## Autofill: what it fetches, derives locally and syncs after the save

| Type | Fetches from | Derived locally | After the save |
| --- | --- | --- | --- |
| Anime | MAL, AniList | Episode clamp, Bahamut, season from month (TV), Season 1; previous-episode counts for every anime franchise | Sync: Anime (seasonal rows) |
| Anime Movie | MAL, AniList | Bahamut | Sync: Anime Movie (option sync) |
| Movie | TMDB / OMDb by IMDb id | — | — |
| TV Show | TMDB / OMDb by IMDb id | Episode clamp, Season 1 | — |
| Cartoon | TMDB / OMDb | Episode clamp, Season 1 | Sync: Cartoon (option sync) |
| Manga | MAL, AniList | Volume / chapter checks | Sync: Manga (option sync) |
| Book | Open Library when no MAL link, else MAL, AniList | — | Sync: Book (option sync) |
| Comic | Comic Vine, blanks only (hourly budget spent → warning) | — | Sync: Comic (option sync) |
| Game | IGDB, Steam, HowLongToBeat, covers | — | Sync: Game (option sync) |
| H-Comic | MAL | — | Sync: H-Comic, Sync: Gated labels |
| H-Game | DLsite, IGDB, Steam, HowLongToBeat, covers | — | Sync: Game, Sync: Gated labels |
| Hentai | MAL | Episode clamp | Sync: Hentai, Sync: Gated labels |

## Fill and Replace: local derivations and after-steps

- Fill's local derivations over every entry of the type: Anime, Anime Movie, TV Show, Cartoon, Manga, as the Autofill table's Derived locally column; Game, H-Game add the SteamDB row for every entry
- Replace: no local derivations over entries not picked

| Type | After-steps, once per run |
| --- | --- |
| Anime | Previous-episode counts for all anime; Sync: Anime |
| Anime Movie | Sync: Anime Movie |
| Movie | — |
| TV Show | Sync: TV Show |
| Cartoon | Sync: Cartoon |
| Manga | Sync: Manga |
| Book | Sync: Book |
| Comic | Sync: Comic |
| Game | Sync: Game |
| Studio | — |
| Person (MAL) | — |
| Person (TMDB) | — |
| Character | — |
| H-Comic | Sync: H-Comic, Sync: Gated labels |
| H-Game | Sync: Game, Sync: Gated labels |
| Hentai | Sync: Hentai, Sync: Gated labels |

## What Calculate's Sync does, per type

| Type | Adds its type to tag scopes | Extra step for this type |
| --- | --- | --- |
| Anime | yes | seasonal rows: create, recount |
| Anime Movie, TV Show, Cartoon, Manga, Comic | yes | — |
| Movie | no sync of its own | — |
| Book | yes | units → totals; owner's list row |
| Game | yes (not part of Calculate) | — |
| H-Comic | yes | region clears; JP highlight orders dropped |
| Hentai | yes | — (its label set by Gated labels) |
| H-Game | through Game's Sync | — |

- Tag scopes: R7; seasonal rows: R5; Book: R6 / R11; H-Comic region: R8; gated labels: R8; size groups: R15; cast: R10; display names: R4
- Seasonal rows run on: Calculate; anime Fill, Replace, Autofill; an anime Add only creates missing rows
- Sync Cast (R10) and Sync Display Names (R4): both also run as part of Calculate All

## Pull All: nothing derived afterwards

- No post-processing, Fill or Calculate; derived values wait for Calculate All

## Found while checking

1. **Calculate skips Game and H-Game post-processing** (SteamDB link) **and Hentai's count cleanup** (episode clamp): they run on Replace only — rec: Calculate runs every type's post-processing
2. **Only Anime post-processes on Add**: Anime Movie, TV Show, Cartoon, Manga wait for Fill, Replace or Calculate — rec: every save runs its type's post-processing, as Anime (touches R5)
3. **Plain Save skips the local derivations and syncs Add runs**: Anime episode clamp, season, previous-episode counts, seasonal rows; option sync; h-* label sync — stale until Save & Replace or Calculate — rec: local derivations and syncs on every save; only the fetch belongs to Save & Replace
4. **TV Show Autofill skips Sync: TV Show**: bulk Fill and Replace run it — rec: add it to Autofill, as Cartoon
5. **Hentai Fill does not clamp episodes**: Replace and Autofill do — rec: clamp in Fill's post-processing
6. **Anime save commits mid-save**: new seasonal rows are committed inside the save, before its list row; a later failure leaves an entry without its list row — rec: one commit at the end of the save

Corrected from the inventory: saves fetch nothing on every type — no write hooks, Anime's pre-commit keeps only local derivations; Anime save fetches nothing, and its mid-save commit is now the seasonal rows'; Anime's episode clamp and season derivations run on Anime Add (not on Modify's partial save), not only in the follow-up steps after a fetch; post-processing also runs on every Fill of its type, and on Add for Anime only
