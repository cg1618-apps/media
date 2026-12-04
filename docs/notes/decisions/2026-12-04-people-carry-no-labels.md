# A person carries no content labels

A person, studio or publisher is hidden by two things and nothing else: its
content rating, and the connection rule (hidden when every entry it is linked
to is hidden). Content labels are for media entries and the groups above them
(collection, franchise, series). The `person_content_label` table, its routes,
its sheet tab and the picker on the person form were removed, and revision
`p1l2abelrm3` dropped the table with its rows; nothing was carried over.

## Why

A person's label had exactly the footprint of a content rating: it hid the
person on their own routes, lists, search, pickers and covers, left their name
off the entries that credit them, and did not cascade to those entries. The
rating already answers "hide this person, keep the entries", in three steps
that line up with the access modes. A second control with the same effect
meant two places to set one thing, two places to check when a person is
missing, and a second sheet tab whose absence fails open. And a person
credited only on hidden entries is already hidden by the connection rule, so
the common case - a voice actor known only for hentai - needs neither.

Studios and publishers never carried labels; the rule is now the same for all
three.

## Rejected

- **Keeping the labels and dropping the rating.** The rating is the one that
  covers studios and publishers too, and it has the access modes' order built
  in; six labels on a person would have to be mapped onto that order anyway.
- **Converting each person's labels to a rating on the way out.** The labels
  were few and recent; a hand-set rating is a deliberate choice, and a guess
  made by a migration would look like one.
- **Leaving the table in place, unused.** A table no code reads still travels
  in no sheet tab and is restored by nothing, so it would only mislead.
