# To do next

Last verified: 2026-12-01

**Decided work that is not built yet, in the order it is to be built.** An
item here has been settled with the owner — what to build is known — but
nobody has started it. Unmade decisions and known defects are
[open-items.md](open-items.md) instead.

Like that page, there is **no status column, no claiming and no
lifecycle**. Work starts by cutting a branch, and an item is closed by
deleting it in the same change that builds it; the commit and the pull
request are the record. If the order changes, the list is reordered.

Each item is a short statement and the detail it needs. Where a design
document exists — under `superpowers/specs/` while it is being built — the
item points at it instead, and the present-tense pages take over once it
ships.

## Business-rule review

The owner is reviewing every existing business rule: each rule is
documented, checked for suggestions, and changed, fixed or built where the
review decides. External sources were reviewed first, on their own, in the
"Media external sources" document; what that review decided is being built
now. The rest of the review is split into three parts, by one test: a
statement that would still be true if the page or button it is seen on did
not exist is a **rule**; one that is about the page itself is a **page**
point; who may see or do what is **access**.

1. **Rules**, one section per subject, each covering non-gated types first
   and gated types last:
   1. R1. Catalogue structure
   2. R2. Duplicates and uniqueness
   3. R3. Deleting
   4. R4. Names shown
   5. R5. Dates and seasons
   6. R6. Counts and totals
   7. R7. Fixed choices and options
   8. R8. Labels and gated types
   9. R9. Images
   10. R10. People, characters, credits
   11. R11. Personal tracking
   12. R12. Ratings
   13. R13. Game copies and prices
   14. R14. Relations
   15. R15. Orders and plan next
   16. R16. Notes, quotes, requests, Needs Work
   17. R17. Automatic fill-ins
2. **Pages**, each page's own behaviour on top of the rules it uses:
   1. P0. Common to every page
   2. P1. Add, Modify, Delete
   3. P2. Editors
   4. P3. Control Center
   5. P4. Reading pages
3. **Access**: sign-in, registration, roles, modes, who sees what.

Sections may still be regrouped as the review goes. Where docs and code
disagree, the disagreement is listed and settled inside the section its
subject belongs to.

Two artifacts on claude.ai carry the review. Both are private to the owner.
Read them through the Artifact tool and the Claude Docs connector, never by
fetching the URL:

- **The inventory**, https://claude.ai/artifact/LKXnhUAHabEMaQXtuiyWJx. It is
  the technical list of everything found in the code, regrouped into the
  review's rules, pages and access sections, with numbered steps, [GAP] / [FB] / [CC] tags and one checkbox per point.
  The checkboxes are the review's progress: a point is ticked once it has
  been reviewed. Its ticks live in the artifact's database (collection
  `ticks`), readable with the ArtifactData tool.
- **The reviewed rules**, the Claude Docs document "Media business logic",
  https://claude.ai/artifact/FPFtGCCWfQCuZLGa9Wof27: a Contents tab, a
  "Changes to make" tab (the code and doc work the review decides), a
  Rules, a Pages and an Access tab, with one sub-tab per section. **It is the
  source of truth while the review runs**, above
  `docs/business-rules.md` and the other pages. A section's tab is written as
  that section is reviewed; sections may still be regrouped as the review
  goes.

As each section is settled, the matching pages under `docs/` are updated or
created from the reviewed document, and any fix the review decides lands
with its doc change, as usual. The inventory was built from the code on
2026-11-27. Re-check a point against the code before acting on it, since a
later merge may have moved it.

## Page and entry-type walkthrough

The owner is going through every page and every entry type, one batch of
changes at a time. **Non-gated types first.** Most changes to a non-gated
type also fit its gated counterpart — Hentai ↔ Anime, H-Comic ↔ Manga,
H-Game ↔ Game — so whenever a change would also make sense on a gated type,
**ask the owner whether to apply it there too** before building it; do not
carry it over silently, and do not leave it out silently.

Standing rule from the walkthrough: **every filter set has a "Clear all"**
that resets every filter in it at once.

## Split `docs/frontend/pages.md`

`docs/frontend/pages.md` is split into one page per area under
`docs/frontend/pages/`, as a pure move — sections are moved, not reworded,
so the diff reads as moved lines. Do it when no open branch edits
`pages.md`, since every one of them would otherwise conflict.

| File | Sections |
| --- | --- |
| `dashboard.md` | Index |
| `search.md` | Search |
| `libraries.md` | Library (media), CollectionLibrary, FranchiseLibrary, SeriesLibrary, StudioLibrary, PublisherLibrary, PersonLibrary, CharacterLibrary |
| `entity-detail.md` | Entity detail pages, Person, Character, Identity, Publisher, Studio |
| `entry-detail.md` | Detail pages (the twelve media types) |
| `hubs-and-orders.md` | Hubs, OrderPage |
| `plan.md` | Plan, FutureReleases |
| `seasonal.md` | SeasonalOverall, SeasonalDetail |
| `statistics.md` | Statistics, Completions |
| `random-picker.md` | RandomPicker |
| `other-pages.md` | Quotes and Memes, Resources, MyRequests, Login, ResetPassword, Settings, UnderDevelopment, Pages in two versions |

`pages.md` keeps the route map, the guest scope, the navigation model, the
shared page plumbing and the known rough edges, and links to each file.
Every `pages.md#…` link elsewhere in `docs/`, `docs/README.md` and the
documentation map in `CLAUDE.md` are repointed in the same change.
