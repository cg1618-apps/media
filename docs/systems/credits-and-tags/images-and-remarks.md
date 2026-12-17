# Entity remarks, photos and logos

Last verified: 2026-12-16

## Remarks on an entity

A studio, publisher, person, character or identity has no `remark` column. Its
備註 remarks are `note` rows of the `remark` section owned by that entity, a
list of text rows with links, beside its 資源 Resources and each account's
個人筆記 Personal Notes - the three note sections an entity owns
([notes.md](../notes.md)). Each detail
page draws them in its Notes card, and nothing else on the page or in the Add
and Modify forms carries a remark. The cast rows' and voices' own `remark`
columns, and a company relation's, are columns: they say something about that one link, not about the
entity.

## Photo fallback

A character or person with no `photo_file` of its own still shows a picture:
one of the entries it is linked to stands in. The choice is made on the
server, for the viewer asking, by `app/services/domain/entity_photos.py`, and
returned as `display_photo_file` on every character and person response (list,
detail, `PUT`, `PATCH`, and the person bucket of `/api/search`).

Only entries the viewer may see are ever used - the same
`filter_visible_pairs` pass `casting_count`, `credit_count` and `/entries` go
through - so a card never shows the cover of an entry its own page would not
list.

Character, first hit wins. A casting `photo_file` is how the character looks
in that entry, so it beats the entry's cover at every step:

1. `character.photo_file`.
2. The chosen `photo_fallback_entry_id` entry's casting `photo_file`, while the
   character is cast on it and it is visible.
3. That chosen entry's cover (`media.cover_image_file`), when its casting has
   no photo.
4. The newest visible casting `photo_file` of this character.
5. The newest visible cast entry that has a cover.
6. `null`; the SPA draws its placeholder.

An **identity's** displayed photo is simpler: its own `photo_file`, else the
character's `display_photo_file` as resolved above (`display_photo_focus` with
it). A **cast row's** displayed photo is not this chain at all - it resolves at
read time as `display_photo_file`: the row's own `photo_file`, then its
identity's `photo_file`, then the character's own `photo_file`, and is never run
through the entry fallbacks. The row's own `photo_file` is returned beside it
unresolved, so the cast editor round-trips only what was chosen for the row.

Person - a casting photo is the character's picture, not the seiyuu's, so
there are no casting steps:

1. `person.photo_file`.
2. The chosen entry's cover, while the person is credited on it or voices a
   character cast on it, and it is visible.
3. The newest visible credited or voiced entry that has a cover.
4. `null`.

The picture's focal point comes with it as `display_photo_focus`: the focus
stored beside whichever source won - the entity's own `photo_focus`, the
casting's `photo_focus`, or the entry's `media.cover_image_focus` - and
`null` when there is no picture. A focus is never borrowed from a source that
lost ([data-model/images.md](../../data-model/images.md#image-focal-points)).

"Newest" is the order `/entries` uses: the entry's primary release date
(`RELEASE_PRIORITY`), descending, undated last, ties in casting or credit
position order. The chosen id has no FK, like `franchise.cover_entry_id`; one
that no longer names a visible linked entry - the entry was deleted or
un-cast, or this viewer cannot see it - falls through to step 4 (character)
or 3 (person) silently, and the response reports `photo_fallback_entry_id` as
`null` for that viewer. `PUT` and `PATCH` refuse (422) a non-null id the
record is not linked to or the editor cannot see, and a null from an editor
who cannot see the stored choice keeps it, as `PUT /api/person` keeps role
rows scoped to a hidden type.

The same pass returns `media_types` - the sorted, distinct hyphenated types of
the visible linked entries - and `restricted`, true when one of them is a
gated type. Every query in it is per page or per media type, never per row;
`tests/api/test_entity_photos.py` walks each step, proves a hidden entry's
cover is not used by reading one record as the guest and as the admin, and
counts the list's queries.

## Logo fallback

A studio or publisher with no `logo_file` of its own shows the cover of an
entry it is credited on instead, returned as `display_logo_file` /
`display_logo_focus` on its list, detail, `PUT`, `PATCH` and `/api/search`
responses. It is the person rule's automatic step and nothing more - there is
no chosen entry and no column for one:

1. `logo_file`, with `logo_focus`.
2. The newest visible credited entry that has a cover, with its
   `media.cover_image_focus` - "newest" as above, ties in `media_credit`
   position order.
3. `null`.

`credits.credit_summaries` resolves it from the same visible pairs as
`credit_count`, through `entity_photos.newest_covers`, so a hidden entry's
cover is never shown and the list costs the same queries for 5 rows as for
500. The real `logo_file` is still what every form edits; the fallback is
never written back. `tests/api/test_studio_publisher_logo_fallback.py` walks
the order, proves the hidden-entry refusal on one record read as the guest
and as the owner, and counts the list's queries.
