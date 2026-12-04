# Changes to make

## Code

- [ ] **Which labels bring nsfw** (R9): each label in the code says whether it brings nsfw (today all five others do); the nsfw rules (added with it, removal refused, Pull and Calculate adding a missing one) read that instead of "any other label"; no change in behaviour today
- [ ] **Gated labels only where they belong** (R9): a media entry may carry only its own type's gated label (none on the nine ungated types); people, studios, publishers none; collections, franchises, series any number; any other refused on every save, and removed by Pull and Calculate's gated-label sync where already stored (nsfw left)
- [ ] **H-Comic animation status: JP only** (R9): derived only for a JP H-Comic; no region → the value set by hand shows
- [ ] **Labels on studios and publishers** (R9): studios and publishers carry the six labels as people do (own label table, edit pages, nsfw added with any other label, sheet tab, merge unions the sets); a label hides the studio or publisher only, not the media entries it is credited on; rating and connection rule unchanged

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
