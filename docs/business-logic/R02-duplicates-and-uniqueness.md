# R2. Duplicates and uniqueness

## What the system refuses

- Server: never refuses a duplicate entry or franchise name; refuses a series sharing any name (ignoring case; each Alt piece counts) with another series in its franchise, on every path (Pull: row skipped, reported)
- Database (unique constraints):
  - Option value per category (ignoring case, spaces)
  - Username (ignoring case)
  - Role name
  - Option alias per option + source + value (ignoring case, spaces)
  - List row per person and entry
  - Rating row per person and record
  - Media relation per pair and kind
  - Related-record pair
  - Cast row per character + identity
  - Voice per person in a cast row
  - Image by checksum
  - Public id per kind
- Person, studio, publisher names: no database rule; Find Duplicates and Merge (R11) only
- Pull: each person, studio or publisher row pairs with one local namesake, never folding two namesakes into one; Game Copy matched by id only (decided)

## What counts as a duplicate

- Duplicate key (as Find Duplicates [D2] uses it): two records flagged when they share a name (ignoring case; each Alt piece counts) and every field in the table's right column is equal; a blank franchise or series counts as equal, so entries and series with no franchise are compared too

| Record type | Must also be equal |
| --- | --- |
| Anime | Franchise, series, airing type, season, main flag, remake flag, special |
| Anime Movie | Franchise, release type |
| Movie | Franchise, series, main flag, movie type |
| TV Show | Franchise, series, season, main flag, airing type, region |
| Cartoon | Franchise, series, season, main flag, airing type |
| Manga | Franchise, series, main flag, region |
| Book | Franchise, series, main flag, region, type, version |
| Comic | Franchise, series; same Comic Vine id counts as a match |
| Game | Franchise, series, game type, main flag |
| H-Comic | Franchise, series, region, series number |
| Hentai | Franchise, series, series number |
| H-Game | Franchise, series, game type, main flag, series number |
| Franchise | Each of its types; an untyped franchise: name only, against every franchise |
| Series | Franchise |
| Collection | Nothing else |
| Character | A franchise in common (through the entries it is cast in) |
| Option | Category + value, ignoring case |
| Person, studio, publisher | Any name equal after folding width, case, spaces |

- Duplicates fixed by Merge (R11): entries (same type), collections, franchises, series, characters, people, studios, publishers

## Duplicate warning on Add and Modify

- Quick name check on every type; nothing refused; details in P1
