# R13. Ratings

## What a rating is stored on

- Entry: rating stored on the list row (S, A+, A, B, C, D, E, F, Unrated)
- Collection, franchise, series, character, identity, person, studio, publisher: own rating row per account; collection, franchise, series also take an expectation; the others refuse one
    - Each identity rated separately

## Saving a rating or expectation

- Saved as the viewer's own; save writes only the fields sent; rating and expectation both empty → row deleted
- Rating outside S..F or expectation outside the vocabulary → refused
- Refused (as not found) when the rated record is hidden from the viewer, collections included (same check as the collection page)
- Merging two records: ratings move per account (R11)

## Book unit ratings

- Unit rating and remark: one per reader; clearing both deletes it; only while the reader can see the book

## External ratings and ranks (MAL, AniList, IMDb)

- Limits on the forms and the server (MAL and IMDb rating 0–10, AniList 0–100, AniList ranks ≥ 1; MAL rank free text, e.g. "#1234"); 0 and the maximum allowed
- IMDb rating and IMDb series rating stored as numbers (a non-number becomes empty)
- Pull and Fill keep a source's value even out of range
