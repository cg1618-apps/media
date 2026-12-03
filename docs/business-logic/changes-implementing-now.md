# Changes implementing now

## Code

- [ ] **Merge for media entries, collections, franchises, series** (R2, R11): fixes their duplicates as people's are; what moves per R11's merge table (decided) — in progress (feat/merge-groups)
- [ ] **Group needs at least one name on the server** (R5): refuse a collection, franchise or series with every name blank on Add, Modify and any direct save (422), as media entries and people already are; Pull reports and skips such a row; check existing data first
- [ ] **One display order and one sort order for names** (R5): display (detail page title, stored search name, group pages, series on cards and pickers, library franchise column) CN, EN, Roman, Alt, JP, KR; sort (every title and series sort) EN, Roman, CN, Alt, JP, KR; Comic displays in sort order; one definition shared by server and browser; recompute the stored search names
- [ ] **Alias source and media types by category** (aliases): source choice gains All (any source), the default; Genre Main, Genre Sub: sources All, MAL, TMDB (no IGDB), media types without Game; Label: sources All, IGDB, MAL, TMDB, every media type; Game Genre, Game Theme, Game Mode, Game Platform: source IGDB only, no media-type choice (Game only); one alias editor for Add and Modify (Alias tab, Options tab), as today; server enforces the same
- [ ] **Set up the reviewed aliases in production** (aliases): from `alias-setup.md` (the owner's review in A16): map each value to its option, creating the (new) ones in their category; block the block rows on their From types; leave pending rows alone; the owner approves the way it is applied before anything touches production

## Docs
