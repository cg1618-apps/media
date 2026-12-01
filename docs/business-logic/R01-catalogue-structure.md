# R1. Catalogue structure

## The two families

- Two families, never mixed:
    - restricted = H-Comic, Hentai, H-Game
    - mainstream = every other type, and untyped franchises

## Franchise type field

- Comma list of media types; one franchise may hold several or none
- Refused: any actions that will mix both families
    - types from both families in one list
    - retyping a franchise into the other family while it holds an entry
    - saving an entry into a franchise of the other family

## Which franchise an entry is saved into

- Franchise picked is refused if it is of the other family, on Add and on Modify
- Franchise box left blank → server searches by the entry's own names
    - Every name field (EN, CN, Roman, JP) and each comma piece of Alt; exact, ignoring case
- Nothing found → new franchise created from the entry's names, its type set by the media type (table)
- Every entry belongs to a franchise
    - Only exception: its franchise deleted with Cascade Delete unticked (R3) → entry kept with no franchise until fixed
    - Such entries listed by the check "Entries without a franchise" (P3)
    - Fixed by a save that sends the franchise (Modify): picked, or blank → the name search above
- Franchise or series an entry leaves: not re-checked or cleaned up

| Media type | New franchise's type | Can have a series |
| --- | --- | --- |
| Anime | Anime | Yes |
| Anime Movie | Anime | No |
| Movie | Movie | Yes |
| TV Show | TV | Yes |
| Cartoon | Cartoon | Yes |
| Manga | Manga | Yes |
| Book | Book | Yes |
| Comic | Comic | Yes |
| Game | Game | Yes |
| H-Comic | H-Comic | Yes |
| H-Game | H-Game | Yes |
| Hentai | Hentai | Yes |

## Which series an entry is saved into

- Series picked from the list → that series
- Series name typed, not picked → matched against every series' EN, CN and each Alt piece, ignoring case, in any franchise
- No match → entry saved with no series; the server never creates a series for an entry

## Where series and franchises sit

- Series saved with no franchise → franchise found by the series' own names, in either family; none found → new franchise typed Anime
- Franchise → collection: optional; an entry belongs to a collection only through its franchise

## Adding a collection, franchise or series

| Record | What the server does on Add |
| --- | --- |
| Collection | Created |
| Franchise | Mixed families refused; gated type's label attached |
| Series | Created under it |

## Pulling a single sheet tab: franchise, series and collection found by name

| Sheet tab or cell | Local record found by | When not found |
| --- | --- | --- |
| Entry's franchise cell (not Anime) | Name in the entry's family; blank → entry's own names | Franchise created, typed for the type |
| Anime's franchise cell, any other franchise name | Name | Skipped, not reported |
| Franchise's collection | Name | Kept uncollected |
| Series name | Name | Skipped, not reported |

## Found while checking

1. **Franchise type tokens not checked**: any text stored; only the family is checked — rec: refuse tokens outside the franchise-type list
2. **Series not tied to the entry's franchise on the server**: picked by id or matched by name across every series; only the browser refuses a mismatch — rec: server refuses a series of another franchise; typed name matched within the entry's franchise only
3. **Typed series, blank franchise** (Movie / TV Show on Add, any type on Modify): series filed under a franchise from its own names in any family, or a new Anime one; entry filed separately by its own names — the two can differ, the series can land in the restricted family — rec: one resolution: entry's franchise first, series created under it
4. **New series typed Anime by default**: Modify's Series tab and the server fallback — rec: type from the series' entries; none → no type
