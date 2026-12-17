# Field gating and personal fields

Last verified: 2026-12-13

### Field groups

| Key | Label | What it gates | How |
|---|---|---|---|
| `sources_restricted` | Restricted Sources | `media_source` rows with `bucket='restricted'`, on every media type | the `source_buckets` flavour, `source_buckets=("restricted",)`; filtered inside `attach_sources` before the response is built (not `field_gate.gate()` — see below) |

One group, and it is genuinely object-scoped. The `columns` and `link_fields`
flavours remain as mechanism, used by no group. What is deliberately not a
field group:

- **The `other` source bucket is ungated.** Every viewer, `safe` and a
  logged-out visitor included, gets the other sources.
- **Personal notes are not a field group.** Everything per user is private to
  its account, so there is no read of another account's personal notes for a
  mode to carry. See [Note scope](writes-and-notes.md#note-scope).
- **`credits` is ungated.** Studio, director and the rest are what an entry
  *is*, and nothing withholds them from anyone — not a role permission either.
- **`created_at` / `updated_at` are ungated.** When the catalogue *row* was
  last edited is a fact about the database rather than about the work, and no
  page displays it. Nor does any page print an entry's `system_id`; see
  [The entry id](#the-entry-id).

**`sources_restricted` is withheld in `safe`.**
`FIELD_GROUP_LOWEST_MODE` in `app/services/rbac/seed_modes.py` names `normal`
as its lowest mode, so `safe`, the mode a logged-out visitor resolves, does not
show it, and every wider mode does. The same map is the only place a field
group's modes are decided: `field_groups_shown_in` reads nothing else, so a
group with no entry there is shown by no mode, `unrestricted` included.

**Gating a `media_source` bucket is not the "real columns" copy-and-strip
path described below** — it happens earlier, inside
`services.domain.sources.attach_sources`, because the filter is *partial*: a
viewer gets the `main` and `other` buckets whether or not it holds
`sources_restricted`, so the whole `sources` attribute cannot simply be
blanked. `attach_sources` queries
`media_source` with the withheld buckets excluded and sets `entry.sources` to
the result; `field_gate.gate()` never sees it.

`tests/unit/test_field_groups.py` asserts every declared column and link
field still exists (drift test).

**There is no `ui_block` field.** Nothing in `app/` maps a group to an SPA
component: the server withholds the rows, and the SPA draws what it is given,
with the component named in JSX. A string documenting a mapping the code does
not make is worse than no string, because the next reader changes it and
expects an effect.

#### The entry id

**`system_id` is not gated at all.** That id is the route
parameter of the page the viewer is already on (`/anime/<system_id>`), as well
as the query cache key, the notes owner and every link out, so withholding it
would break navigation while concealing nothing. This is not a hole — an id is
not a credential here; a hidden entry is protected by `entry_visible`
answering 404, and a viewer can only learn an id for an entry they were
already allowed to see. Removing it from the UI entirely would mean routing on
slugs instead of UUIDs.

No page prints it: a detail page's cover carries no spine strip, so neither
the type label nor the id is drawn beside it.

Withheld fields are **absent, not blanked**, in the UI as well as the API: the
"Last updated" figure is dropped rather than showing `—`, for the same reason
`note.py` drops a withheld section instead of serving an empty card.

#### Changing which columns a group hides — code only

> **There is no admin page for this.** *What a field group contains* is
> `FIELD_GROUPS` in `app/services/rbac/field_groups.py`, and *which modes show
> it* is `FIELD_GROUP_LOWEST_MODE`; changing either is a commit and a deploy.
> No role holds a field group, and `PUT /api/roles/{id}/permissions` answers
> **422** to a `field_group.*` name, so a group cannot be granted or invented
> from the UI.

Edit the `columns` mapping on a group. `ALL` (`"*"`) means every media type;
otherwise key by the **hyphenated** media type. Both forms merge.

```python
"some_group": FieldGroup(
    ...
    columns={ALL: ("some_column",)},   # every type
),
# or, for columns that only exist on some types:
    columns={"anime": ("mal_rank",), "tv-show": ("imdb_rating",)},
```

A new `FieldGroup` entry appears on `/access-modes` by itself, under every
mode that shows it (`field_group_keys`). No migration — nothing about it is a
row. Restart to pick it up.

**Three rules before adding a column.**

1. **It must be `Optional` in that media type's Response schema.** The gated
   response is a copy with the column set to `None`, and FastAPI re-validates
   it against the route's `response_model`. A required field means the route
   answers **500** instead of a blanked entry.
2. **Never gate a column the SPA routes on.** `system_id` is the route
   parameter, the query cache key and the notes owner id; withholding it breaks
   navigation and conceals nothing, since it is the page's own URL.
3. **Check the frontend for a placeholder.** The API blanking a value is the
   gate, but a component that renders `—` in its place still announces that
   something is being withheld. Drop the element instead.

`tests/unit/test_field_groups.py` is a drift test: it fails if a group names a
column or link field that does not exist, so a typo surfaces in CI rather than
as a silent no-op.

**Both edits take effect on deploy, in every database alike.** Adding a column
to an existing group hides it at once in every mode below the group's lowest
mode. Creating a new group needs its entry in `FIELD_GROUP_LOWEST_MODE`;
without one the group is hidden in every mode, which is the safe direction
but a group nobody can see.

## Field gating (`field_gate.py`)

`gate(viewer, media_type, payload, schema)` applies withheld field groups to
one entry or a list. **`_withheld(viewer)` reads `viewer.field_groups` — the
active MODE's set — not `viewer.has(field_group.<key>)`, and no role is
exempt from it.** A `None` viewer
still withholds nothing, because internal callers pass `None` to mean "not a
request".

- **Link fields** (credits) are plain attributes attached at read time by
  `attach_link_fields`, so they are blanked in place — nothing to flush.
- **Real columns** (no group gates one today; `created_at`/`updated_at` are
  served to everyone) are
  stripped from a **copy**: `schema.model_validate(entry).model_copy(update=
  {col: None})`. Never `setattr` on a live ORM row — autoflush would persist
  the blank and gating would become silent data loss.
- **`media_source` buckets** are the third flavour, and the only one a group
  uses, gated earlier and
  differently: `attach_sources` (called before `gate()` runs) excludes the
  withheld buckets at the query level, so `entry.sources` never carries the
  rows in the first place. `gate()` and `gated_columns()` know nothing about
  `source_buckets` — see [Field groups](#field-groups) above.
- Returns the ORM instances untouched when nothing is withheld (the common case).
- **No field group names a note section.** Personal sections - the
  highlight sections among them - are filtered by author in
  `app/routers/note.py` - see [Note scope](writes-and-notes.md#note-scope).
- **`remark` is not gated here at all.** It is a catalogue-scope note
  section, read through the notes API by everyone who can see the owner. See
  [R17](../business-logic/R17-notes-quotes-memes.md#notes-which-sections-and-what-a-write-must-pass).

## Ratings and expectations (`user_rating`)

The rating of a collection, franchise, series, character, character identity,
person, studio or publisher, the expectation of the three tiers, and a book unit's rating and
remark are **each account's own**, not catalogue columns. They live on
`user_rating` and `user_book_unit_rating` (see
[data-model.md](../data-model.md)), and no permission reveals one account's to
another.

- **Read as the viewer's own.** The responses keep the field names
  (`my_rating`, `collection_expectation`, `franchise_expectation`,
  `series_expectation`, a unit's `my_rating` and `remark`), filled per
  request by `app.services.domain.user_rating.attach_ratings` (and
  `user_list.attach_unit_ratings` for units) from the caller's own rows. A
  logged-out visitor, and any account with no row, reads **null** - the key
  is always present, so every viewer gets one shape.
- **Written under `self.list`**, through
  `PUT /api/me/ratings/{owner_type}/{owner_id}` and
  `PUT /api/me/book-units/{unit_id}` (`routers/me_ratings.py`), or under
  `rating` in a collection's, franchise's, series', studio's, publisher's,
  person's or character's own Add or Modify request - written as the
  caller's own `user_rating` row, inside the record's commit, and refused
  with a 401 (the whole save with it) for a caller without `self.list`. The
  catalogue columns of the tiers and entities carry no rating, so a
  `manage.catalog` write cannot make one account's opinion everybody's. A book's `units` payload (`POST` / `PUT` / `PATCH
  /api/book`, `manage.catalog`) carries no personal values either:
  `BookUnitWrite` has no `my_rating` or `remark`, an item naming one has it
  ignored, and `write_book_units` writes only the unit's own columns - so a
  units save neither files the writer's opinion nor clears anybody's.
- **The admin keeps none.** It holds no `self.*` key, so `admin` gets 401 on both `/api/me` writes and the SPA draws no
  group, entity or book unit rating, expectation or remark editor for it.
- **Writes follow reads.** An owner the caller's GET would answer 404 for is
  a 404 on the write too, in the same words, so a hidden row cannot be
  confirmed by rating it.
- **Attached where the rows leave:** the list and detail reads of
  `routers/collection.py`, `franchise.py` and `series.py`; the response
  builders of the four entity routers; the media factory's book reads (unit
  ratings); every search bucket; and Plan Next's
  expectation (`own_expectations`). No list route filters or sorts on these
  fields; the SPA's sorts, filters and statistics run on the response, so
  they work on the viewer's own values.

## Favourite quotes and memes (`user_favorite`)

Whether a quote or a meme is a favourite is **each account's own**, on
`user_favorite` (see [data-model.md](../data-model.md)), and a **granted
feature**: only an account holding `favourites` keeps any.

- **Read as the viewer's own.** Every quote and meme response keeps
  `is_favorite`, filled per request by
  `app.services.domain.user_favorite.attach_favorites` from the caller's own
  rows. A logged-out visitor, the admin, and any account without the
  `favourites` switch read **false** on every row, whatever is stored - even
  rows of its own from while the switch was on.
- **The filter is the viewer's.** `is_favorite=true` on the quote and meme
  list and grouped reads finds the caller's own favourites; `false` finds the
  rest. Without the feature the caller has none, so `true` finds nothing.
- **Written under the feature**, through `PUT /api/me/favorites/{kind}/{id}`
  (`routers/me_favorites.py`), behind `favourites` and `quotes_memes` - the
  second is the switch every quote and meme read is behind, so a caller who
  cannot read quotes gets the same **401** the read gives. The catalogue
  create and update schemas do not carry `is_favorite`, and a `PATCH` naming
  it has the key ignored, so a `manage.catalog` write cannot make one
  account's favourite everybody's.
- **Writes follow reads.** A quote or meme the caller's GET would answer 404
  for is a 404 on the write too, in the same words.
