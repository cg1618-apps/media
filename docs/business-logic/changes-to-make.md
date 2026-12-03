# Changes to make

## Code

- [ ] **Group needs at least one name on the server** (R5): refuse a collection, franchise or series with every name blank on Add, Modify and any direct save (422), as media entries and people already are; Pull reports and skips such a row; check existing data first
- [ ] **One display order and one sort order for names** (R5): display (detail page title, stored search name, group pages, series on cards and pickers, library franchise column) CN, EN, Roman, Alt, JP, KR; sort (every title and series sort) EN, Roman, CN, Alt, JP, KR; Comic displays in sort order; one definition shared by server and browser; recompute the stored search names
- [ ] **Alias source and media types by category** (aliases): source choice gains All (any source), the default; Genre Main, Genre Sub: sources All, MAL, TMDB (no IGDB), media types without Game; Label: sources All, IGDB, MAL, TMDB, every media type; Game Genre, Game Theme, Game Mode, Game Platform: source IGDB only, no media-type choice (Game only); one alias editor for Add and Modify (Alias tab, Options tab), as today; server enforces the same


## Docs

- [ ] catalogue.md ← R1, R2, R4
- [ ] data-completeness.md (new) ← R3
- [ ] entry-types.md ← R5, R6, R7
- [ ] options.md ← R8
- [ ] systems/labels.md (new) ← R9
- [ ] systems/images.md (new) ← R10
- [ ] systems/credits-and-tags.md, systems/people-and-characters.md (new) ← R11
- [ ] systems/tracking.md (new) ← R12, R13
- [ ] systems/game-copies.md (new) ← R14
- [ ] systems/relations.md ← R15
- [ ] systems/orders.md, systems/plan-next.md ← R16
- [ ] systems/notes.md, systems/quotes-memes.md, systems/requests.md ← R17
- [ ] systems/derived-data.md (new) ← R18
- [ ] frontend/pages.md ← P0, P4
- [ ] frontend/admin-pages.md ← P1, P2
- [ ] data-actions.md ← P3
- [ ] authentication.md, authorization.md, account.md, viewers.md ← Access
- [ ] business-rules.md: deleted once split
- [ ] docs/README.md index updated
