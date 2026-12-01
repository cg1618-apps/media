# R12. Ratings

## What a rating is stored on

- Entry: rating stored on the list row (S, A+, A, B, C, D, E, F, Unrated)
- Collection, franchise, series, character, identity, person, studio, publisher: own rating row per account; collection, franchise, series also take an expectation; the others refuse one
    - Each identity rated separately

## Saving a rating or expectation

- Saved as the viewer's own; save writes only the fields sent; rating and expectation both empty → row deleted
- Rating outside S..F or expectation outside the vocabulary → refused
- Refused (as not found) when the rated record is hidden from the viewer; collections excepted
- Merging two records: ratings move per account (R10)

## Book unit ratings

- Unit rating and remark: one per reader; clearing both deletes it; only while the reader can see the book

## External ratings and ranks (MAL, AniList, IMDb)

- Limits in the forms only (MAL and IMDb rating 0–10, AniList 0–100, AniList ranks ≥ 1; MAL rank free text, e.g. "#1234")

## Found while checking

1. **MAL / AniList / IMDb ratings and ranks unchecked on the server** — rec: server enforces the forms' ranges
2. **A hidden collection can still be rated**: the collection page hides a collection whose labels the mode lacks; the rating write checks nothing for a collection; every other owner refused (not found) — rec: refuse, with the same check as the page, as franchise and series

Corrected from the inventory: merged ratings move per account and are lost only where the account rated both; collections are hidden by their labels on read, only the rating write skips it
