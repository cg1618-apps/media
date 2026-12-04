# Changes implementing now

## Code

- [ ] **Which labels bring nsfw** (R9): each label in the code says whether it brings nsfw (today all five others do); the nsfw rules (added with it, removal refused, Pull and Calculate adding a missing one) read that instead of "any other label"; no change in behaviour today
- [ ] **Gated labels only where they belong** (R9): a media entry may carry only its own type's gated label (none on the nine ungated types); collections, franchises, series any number; any other refused on every save, and removed by Pull and Calculate's gated-label sync where already stored (nsfw left)
- [ ] **H-Comic animation status: JP only** (R9): derived only for a JP H-Comic; no region → the value set by hand shows
- [ ] **No labels on people** (R9, P1, Access): remove person content labels (table and its migration, the picker on person Add / Modify, GET / PUT /api/content-labels/person, the Person Content Label sheet tab, the People column on /content-labels, the label half of a person's own hiding, merge of label sets); a person's content rating and the connection rule stay

## Docs
