# R3. Data completeness

## Pages

| Page | Holds |
|---|---|
| [Anime, film and television](R03-data-completeness/screen-types.md) | the fields each tier needs: Anime, Anime Movie, Movie, TV Show, Cartoon, Hentai |
| [Manga, books, comics and games](R03-data-completeness/reading-and-games.md) | the same: Manga, Book, Comic, Game, H-Comic, H-Game |

## Tiers

1. Complete
2. Sufficient
3. Temporarily complete
4. Minimum
5. Incomplete

- Temporarily complete: Manga, Book and Comic only, while the Serialization Status is on-going (the 連載中 family, 停更, 可能更多, 未出); the other types have no such tier (it would equal Complete), so their tables leave the column out
- Temporarily complete and Sufficient are not steps of one another: each needs fields the other doesn't; an entry meeting both shows Temporarily complete; a finished series goes from Sufficient to Complete
- The tier is always computed, never set by hand
- A media entry's date short of a day (year only, or year and month) counts as not filled, for every tier and the Data Completeness list, on every media entry date field; studio and publisher founded / defunct, book unit and game copy acquired dates unchanged; a partial date may take the Does not exist mark ("No day": no fuller date exists) and then counts as filled; the input stays, a complete date clears the mark

## Fields each tier needs

- ✓ = the field must be filled (or marked Does not exist) for the entry to reach that tier
- A field shown only on some entries (JP / KR region, DLC, a book type): needed only where shown
- A field no tier needs is not listed; personal data, notes, Restricted Sources left out

## Does not exist mark

- Marks a blank field that has no value and never will (e.g. no MAL page); counts as filled for every tier
- Set by hand only; typing a value or clicking the mark clears it; Fill and Replace never count a marked field as empty and never write into it (D4)
- Edit form: a mark button beside each field in the type's table; fields not in the table get none. A marked field shows its mark, greyed, in place of the input (e.g. "MAL Link — does not exist"). The form shows the tier the entry would reach on Save.
- Control Center: Data Completeness shows every media entry by its tier, each row with its missing fields and the same mark buttons, to mark without opening each edit page (D2)
- Storage: one field-marks value per entry holding only the marked fields (e.g. `{"mal_link": "does_not_exist"}`); Backup and Pull carry it as one extra column in each type's tab
- No "Not out yet" mark: Temporarily complete's own column already leaves out what is not out yet (End Date, chapter / volume / issue totals)
