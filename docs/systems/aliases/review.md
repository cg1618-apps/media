# Reviewing source values

Last verified: 2026-12-12

What a pending value is, how a value resolves and what a source may tag are in
[Aliases and source values](../aliases.md).

## The Alias Review page

`/alias-review` lists the pending values in one table per source and kind. It
asks `manage.options`, as `/api/aliases` does: super and the admin hold it.
The layout, the forms and what each one starts at are in
[frontend/admin-pages/vocabulary.md](../../frontend/admin-pages/vocabulary.md#alias-review-aliasreviewjsx);
the requests are in
[api/vocabulary.md](../../api/vocabulary.md#alias-review--apialiases).

Every row offers three actions. Each opens a form; **Preview** asks the server
what the action would change (the same request with `preview: true`, which
writes nothing) and shows it; the second confirm carries it out.

### Map

Alias the value to one or more **existing** options of one category
(`map_value`), on the chosen media types - none selected being every one.

An `all` alias tags the media entries that recorded the value under any
source, except one whose own source has a row of the value covering its type.
An alias of the value's own source tags only the media entries that source
recorded it on.

- **Refused** (422) when an option's category is not one the kind may land
  in, when the category does not take the source or a chosen type
  ([Sources and media types by category](../aliases.md#sources-and-media-types-by-category)),
  or when the alias would cover a type the value is blocked on - a value
  cannot be blocked and mapped on one type.
- **Aliases**: each option gets an alias of `(source, value)` limited to the
  chosen types. An option that already has that alias keeps it and gains the
  types; one already covering every type stays so.
- **Scopes**: an option whose scope names some types but not the type of an
  entry it is about to tag gains that type, so the value is offered on the
  entry's type from then on. The preview lists every addition. An option with
  no scope rows is offered everywhere already and gains none.
- **Tags**: every entry that recorded the value - in a kind allowed into the
  option's category, of a covered type that has a field for it - is tagged
  with the option, beside what it holds - whatever else the entry holds: the
  review is a decision, not a fetch, and a hand-set tag is never touched. The preview counts the
  tags it adds and the entries.

### New option

Create a value in a chosen category and map to it (`new_option`). The option
is created scoped to the types of the recorded entries it will tag, then
everything Map does follows. Refused when the category already holds a value of that spelling,
ignoring case (Map is the action for that), when the category may not take
the kind, the source or a chosen type, or carries no aliases, and on a blocked
type as Map is.

### Block

Make the value nothing on the chosen media types (`block_value`), whatever
kind it comes as - a block is per `(source, value)`, not per kind. At least
one type is required. A blocked value is dropped by every later fetch on those types and is no
longer pending there. It may still be mapped on other types. A block of
`all` blocks the value for every source that has no row of its own for it on
the type; its cleanup reaches the tags the value's All aliases gave.

Blocking runs its **cleanup** in the same request, in this order:

1. **Tags** - every tag a mapped alias of the value gave
   (`media_tag.alias_id` naming one of the value's aliases) to an entry of a
   blocked type is removed. A tag set by hand carries no alias and is never
   removed, even when it is the same option. The preview counts the tags and
   entries.
2. **Aliases** - every mapped alias of the value stops covering the blocked
   types: one covering every type is limited to every other ungated type, one
   limited to some has the blocked ones taken off, and one left covering
   nothing is deleted. The preview lists each change.
3. **The block** - the value's block row is created, or gains the types.

**Unblock** (`unblock_value`) takes types off a block; the row goes when none
is left. The value is pending again on those types wherever no alias maps it.
Nothing is tagged until it is mapped.

## The alias editor and the listing

- **Add / Modify → System → Alias** (`forms/AliasTab.jsx`): pick a value of
  an alias category and edit its aliases. The same picker appears on the
  option forms (Options / Tags) for every value of an alias category. Both are
  described in
  [add-system-tabs.md](../../frontend/admin-pages/add-system-tabs.md), **Blocked
  values** included: the list of every block, where a type is unblocked or a
  value blocked through the same preview and confirm as the review page.
- **The save is the option's own `PUT`**, which keeps the alias rows that
  stay - matched by source and value ignoring case - so the tags they gave
  keep their provenance. An alias on a type its value is blocked on is refused
  with a 422 naming the value and the types, and so is a stored source the
  category no longer takes.
- **Alias Conversion** (`/aliases`), read-only: every value of each aliased
  category per source, with the types each conversion covers, and every block
  ([admin-pages/vocabulary.md](../../frontend/admin-pages/vocabulary.md#aliases-aliasesjsx)).
