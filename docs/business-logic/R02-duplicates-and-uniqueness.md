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

## What counts as a duplicate

- Duplicate key (as Find Duplicates [P3] uses it): two records flagged when they share a name (ignoring case; each Alt piece counts) and every field in the table's right column is equal

| Record type | Must also be equal |
| --- | --- |
| Anime | Franchise, series, airing type, season, main flag, original / remake, special |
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
| Franchise | Each of its types |
| Series | Franchise |
| Option | Category + value, ignoring case |
| Person, studio, publisher | Any name equal after folding width, case, spaces |

- Duplicates fixed by Merge (R11): entries (same type), collections, franchises, series, characters, people, studios, publishers

## Duplicate warning on Add and Modify: a quick name check

- Every type, on Add and Modify
- Every name of the record (EN, CN, each Alt piece) against every name of the other entries of its type; ignoring case, spaces, punctuation
- Nothing else compared (franchise, season…): the full duplicate key stays with Find Duplicates
- Match → "Potential Duplicate" popup listing the matching entries with franchise and season; Proceed Anyway or Cancel; nothing refused

Corrected from the inventory: merged ratings move per account (R11)

## Found while checking

1. **Duplicate warning is page behaviour, not a rule** (today on Add only, `frontend/src/pages/admin/Add.jsx`) — rec: move it to P1
2. **Find Duplicates skips entries and series with no franchise** (`_with_franchise` in `app/services/domain/duplicates.py`) — rec: compare them too, a blank franchise counting as equal
3. **Collections and characters never checked for duplicates** (`find_duplicate_entities` covers person, studio, publisher only; characters are merged, R11) — rec: collections by any name; characters by any name + same franchise
4. **"Merged ratings move per account" line** belongs to R11, not R2 — rec: move it there
