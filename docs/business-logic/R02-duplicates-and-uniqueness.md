# R2. Duplicates and uniqueness

## What the server refuses

- Server: never refuses a duplicate entry, franchise or series name
- Duplicates the database refuses (unique constraints):
  - Same four names on a person, studio or publisher
  - Option value per category
  - Username (ignoring case)
  - Role name
  - Option alias per option + source + value (ignoring case, spaces)
  - List row per person and entry
  - Rating row per person and record
  - Game copy per person, game, storefront, format
  - Media relation per pair and kind
  - Related-record pair
  - Cast row per character + identity
  - Voice per person in a cast row
  - Image by checksum
  - Public id per kind

## What counts as a duplicate

- Duplicate key (as Find Duplicates [P3] uses it): two records flagged when they share a name (ignoring case; each Alt piece counts) and every field in the table's right column is equal

| Record type | Must also be equal |
| --- | --- |
| Anime | Franchise, series, airing type, season, main flag, original / remake, special |
| Anime Movie | Franchise |
| Movie | Franchise, series |
| TV Show, Cartoon | Franchise, series, season, main flag |
| Manga, Book | Franchise, series, main flag |
| Comic | Franchise, series; same Comic Vine id counts as a match |
| Game | Franchise, series, game type, main flag |
| H-Comic | Franchise, series, region, series number |
| Hentai | Franchise, series, series number |
| H-Game | Franchise, series, game type, main flag, series number |
| Franchise | Each of its types |
| Series | Franchise |
| Option | Category + value, ignoring case |
| Person, studio, publisher | Any name equal after folding width, case, spaces |

- Duplicate people, studios, publishers, characters: fixed by Merge (R10)

## Duplicate warning on Add and Modify: which name is compared

| Type | Duplicate warning compares |
| --- | --- |
| Anime, Anime Movie, Movie | EN, else CN |
| TV Show | CN, else EN |
| Cartoon, Manga, Book, Comic, Game, H-Comic, H-Game, Hentai | None |

Corrected from the inventory: merged ratings move per account (R10)
