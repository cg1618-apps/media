# Changes to make

## Code

- [ ] **Label rows hold id and key only** (R9): drop name and description from the content label table (migration); every reader (picker, chips, /content-labels, mode descriptions) takes them from the code; the rewrite at start-up, in Sync and after Pull goes, making sure the six rows exist stays; the Content Label sheet tab carries id and key
- [ ] **Image detach checks visibility** (R10): DELETE /api/images/{id}/attach/{attachment_id} runs the same owner check as attach (hidden owner → 404); the image library list leaves out attachments to records hidden from the viewer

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
- [ ] README.md: Integrations row drops Google Cloud Storage (covers on local disk only, R10)
