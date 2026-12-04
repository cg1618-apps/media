# Changes implementing now

## Code

- [ ] **Which labels bring nsfw** (R9): each label in the code says whether it brings nsfw (today all five others do); the nsfw rules (added with it, removal refused, Pull and Calculate adding a missing one) read that instead of "any other label"; the browser reads it from /api/content-labels/ instead of its own copy; no change in behaviour today
- [ ] **Gated labels only where they belong** (R9): a media entry may carry only its own type's gated label (none on the nine ungated types); collections, franchises, series any number; any other refused on every save, and removed by Pull and Calculate's gated-label sync where already stored (nsfw left); a media entry's label picker hides the gated labels its type cannot take, and the server answers 422 to one; group pickers show all
- [ ] **H-Comic animation status: JP only** (R9): derived only for a JP H-Comic; no region, or one not on its list (e.g. CN) → the value set by hand shows
- [ ] **No labels on people** (R9, P1, Access): remove person content labels (table and its migration, the picker on person Add / Modify, GET / PUT /api/content-labels/person, the Person Content Label sheet tab, the People column on /content-labels, the label half of a person's own hiding, merge of label sets); a person's content rating and the connection rule stay; person labels already stored are dropped with the table, not carried into the content rating (irreversible migration)

## Docs
