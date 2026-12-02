# R1. Catalogue structure

## The two families

- Two families, never mixed:
    - restricted = H-Comic, Hentai, H-Game
    - mainstream = every other type, and untyped franchises

## Franchise type field

- Comma list of media types; one franchise may hold several; at least one required
- Each type one of the 12 franchise types: Anime, Anime Movie, Movie, TV, Cartoon, Manga, Book, Comic, Game, H-Comic, H-Game, Hentai; anything else refused, on every path
    - Pull: Franchise row with an unknown type → row skipped, reported
- Franchise without a type: refused on Add, Modify and direct saves
    - Only Pull leaves one (Franchise row with a blank type), until fixed; counts as mainstream meanwhile
    - Listed by the check "Franchises without a type" (P3)
- Refused: any actions that will mix both families
    - types from both families in one list
    - retyping a franchise into the other family while it holds an entry
    - saving an entry into a franchise of the other family

## Which franchise an entry is saved into

- Franchise picked is refused if it is of the other family, on Add and on Modify
- Franchise box left blank → server searches by the entry's own names
    - Every name field (EN, CN, Roman, JP) and each comma piece of Alt; exact, ignoring case
- Franchise name typed, or the name search, matching two or more franchises → save refused (422), on Add and Modify; no first-match guess (decided)
- Nothing found → new franchise created from the entry's names, its type set by the media type (table)
- Every entry belongs to a franchise
    - Exceptions, until fixed: its franchise deleted with Cascade Delete unticked (R4); a Pull whose franchise name matched more than one franchise
    - Such entries listed by the check "Entries and series without a franchise" (P3)
    - Fixed by a save that sends the franchise (Modify): picked, or blank → the name search above
- Franchise or series an entry leaves: kept, even when left empty; empty ones listed by the check "Empty franchises and series" (P3)

| Media type | New franchise's type | Can have a series |
| --- | --- | --- |
| Anime | Anime | Yes |
| Anime Movie | Anime Movie | No |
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

- Entry's franchise resolved first; the series always within it
- Series picked from the list → that series; refused if it belongs to another franchise
- Series name typed, not picked → matched within the entry's franchise only: EN, CN and each Alt piece, ignoring case
- No match → new series created under the entry's franchise, every name field taken from the entry's names (as a new franchise); every type with a series, on every path (Add, Modify, Pull)
    - The form asks first (series dialog, P1), prefilled the same way (decided)
- Series box blank → no series

## Where series and franchises sit

- Every series belongs to a franchise
    - Add, Modify (Series tab, or an entry's series): franchise required; a series saved without one refused
    - Pull: Series row whose franchise cell is blank, not found or matches more than one franchise → series kept without a franchise until fixed; no franchise created
    - Also left without one: its franchise deleted with Cascade Delete unticked (R4)
    - Listed by the check "Entries and series without a franchise" (P3)
- Franchise → collection: optional; an entry belongs to a collection only through its franchise

## Pull: franchise, series and collection found by name

| Sheet cell | Found by | When not found |
| --- | --- | --- |
| Entry's franchise (all 12 types) | Name in the entry's family; blank → the entry's own names | Franchise created, typed for the media type |
| Entry's series | Name, within the entry's franchise | Series created under that franchise |
| Series tab's franchise | Name | Series kept without a franchise (P3 check) |
| Franchise's collection | Name | Kept with no collection |

- Two or more records match a name → no guess: link left empty and reported; an entry or series left without a franchise this way shows in the P3 check
- Every created franchise or series, every empty link and every ambiguous name reported in the Pull result, with counts and names; nothing skipped silently
