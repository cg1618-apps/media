# Changes implementing now

## Code

- [ ] **Merge for media entries, collections, franchises, series** (R2, R11): fixes their duplicates as people's are; what moves per R11's merge table (decided) — in progress (feat/merge-groups)
- [ ] **Group needs at least one name on the server** (R5): refuse a collection, franchise or series with every name blank on Add, Modify and any direct save (422), as media entries and people already are; Pull reports and skips such a row; check existing data first
- [ ] **One display order and one sort order for names** (R5): display (detail page title, stored search name, group pages, series on cards and pickers, library franchise column) CN, EN, Roman, Alt, JP, KR; sort (every title and series sort) EN, Roman, CN, Alt, JP, KR; Comic displays in sort order; one definition shared by server and browser; recompute the stored search names
- [ ] **Alias source and media types by category** (aliases): source choice gains All (any source), the default; Genre Main, Genre Sub: sources All, MAL, TMDB (no IGDB), media types without Game; Label: sources All, IGDB, MAL, TMDB, every media type; Game Genre, Game Theme, Game Mode, Game Platform: source IGDB only, no media-type choice (Game only); one alias editor for Add and Modify (Alias tab, Options tab), as today; server enforces the same
- [ ] **Set up the reviewed aliases in production** (aliases): from `alias-setup.md` (the owner's review in A16): one idempotent data migration, built after the alias source item: creates the (new) options, adds each alias with source All and the table's media types, blocks the block rows, leaves pending rows alone; the PR carries a dry-run list for the owner to check; runs on the next gated deploy the owner approves (decided)
- [ ] **Fill checks the fields before source values; settled source values cleared** (P3 #36): Fill fetches a media entry for its genres only when every field source values fill is empty (Genre Main, Genre Sub, Label; Game: Game Genre, Game Theme, Game Mode, Game Platform) and it has no source values; once every source value of a media entry is mapped or blocked, its source values are deleted; pending ones stay

## Docs
