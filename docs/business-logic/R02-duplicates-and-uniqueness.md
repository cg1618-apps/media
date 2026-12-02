# R2. Duplicates and uniqueness

## What the system refuses

- Server: never refuses a duplicate entry, franchise or series name
- Database (unique constraints):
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

## Found while checking

1. **Duplicate warning runs on Add only**, not Modify (`frontend/src/pages/admin/Add.jsx`; Modify has none); and it is page behaviour, not a rule — rec: move it to P1, heading "Duplicate warning on Add"
2. **Warning and Find Duplicates disagree**: warning covers 4 of 12 types (Anime, Anime Movie, Movie, TV Show), compares one name against existing EN/CN only (no Alt, no franchise, series, season) — rec: one duplicate key; Add and Modify warn on every type with the Find Duplicates key (table above)
3. **Find Duplicates skips entries and series with no franchise** (`_with_franchise` in `app/services/domain/duplicates.py`) — rec: compare them too, a blank franchise counting as equal
4. **Collections and characters never checked for duplicates** (`find_duplicate_entities` covers person, studio, publisher only; characters are merged, R10) — rec: collections by any name; characters by any name + same franchise
5. **Same-named series allowed in one franchise**, but a typed series name is now matched within the franchise (R1), so two such series make it ambiguous — rec: refuse a series sharing any name (ignoring case, each Alt piece) with another series in its franchise, on every path (Pull: row skipped, reported); franchise names stay unrefused (Find Duplicates flags them)
6. **"Merged ratings move per account" line** belongs to R10, not R2 — rec: move it there
7. **Option value unique per category is case-sensitive** (`uq_system_option_value` in `app/models/system.py`), while Find Duplicates compares options ignoring case — rec: make the constraint ignore case and spaces, as the alias one does (`uq_system_option_alias_normalised`: lower + trim)
8. **Person, studio, publisher name constraint only stops an exact repeat of all four names** (`uq_person_name`, `uq_studio_name`, `uq_publisher_name`: EN, CN, JP, Alt together, nulls not distinct): "Yuki" vs "Yuki" + a CN name passes; two real people with identical names are refused — rec: keep it as the backstop for one name being created twice at once; Find Duplicates + Merge stay the duplicate rule
