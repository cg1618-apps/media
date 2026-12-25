# Moving a tag value to another category

Last verified: 2026-12-25

An editor can move a value from one tag category to another, and every media
entry tagged with it moves too: `中古奇幻` goes from Genre Sub to Genre Main,
and each media entry that had it in Genre Sub has it in Genre Main instead.

- Page: the option's editor on Modify
  ([Options tab](../../frontend/admin-pages/add-system-tabs.md#moving-a-tag-value)).
- Endpoint: [`POST /api/options/{id}/move`](../../api/vocabulary.md#options--apioptions).
- Code: `move_option` in `app/services/domain/option_move.py`.

## Where a value can go

A value moves within its group, in any direction, and never across two
(`TAG_MOVE_GROUPS` in `app/utils/credit_roles.py`):

| Group | Categories |
| --- | --- |
| Mainstream | Genre Main, Genre Sub, Label |
| Game | Game Genre, Game Theme, Label |
| H-Game | H Game Genre, H Game Theme |
| H Genre | H Genre Plot, H Genre Appearance, H Genre Relation |

- **NSFW, 輕微色情 and 擦邊肉番 do not move**, into Label or out of it: each is
  kept in step with a content label, which decides who can see a media entry
  ([Credit roles and tag fields](vocabulary.md)).
- Every other category's values stay where they are. An ordinary update
  (`PUT`) refuses to change a movable value's category, since that alone would
  leave its media entries tagged in the old field.

## What moves

The media entries whose type carries both fields. Their tags go after the ones
already in the target field.

**Label is on games and on mainstream types**, so a Label value can be on both.
Moved to Genre Main or Genre Sub, it moves on the mainstream media entries and
stays in Label for the games; moved to Game Genre or Game Theme, the reverse.
The value is then two options, one per category, each scoped to its own types.
With nothing on the target's side - no media entry of those types, and either
media entries on the other side or scopes that name only it - the move is
refused.

**The target category already holds the value**, ignoring case and surrounding
spaces: the two merge. The one in the target survives with its own spelling and
order, and takes the other's remark if it has none. A media entry tagged with
both keeps one tag. Scopes are joined; if either had none (offered everywhere)
the result has none.

## Aliases

An alias goes with the value for the types that move, and a tag keeps the
alias that gave it (`media_tag.alias_id`).

- Moved into Label, an alias that covered every type of its old category is
  limited to those types, so it does not start to cover games.
- An All alias moved to a game category becomes an IGDB alias, the only source
  a game category takes, unless IGDB's value of that name is blocked on games.
- Where both options have the alias, the two become one covering both sets of
  types.
- Where part of the value stays in Label, an alias stays with it for the types
  left, if its source can reach them.
- An alias the target cannot take, by source or by type, is dropped. The
  preview lists it before the move.

## Counts

The preview and the answer count every media entry, those the editor's mode
hides included, as Alias Review's do. They name none.

## What does not follow

A value set as a default on [Form Defaults](../../frontend/admin-pages/tools.md)
is stored as text under its field. A move leaves it there, and a media entry
added with it creates the value in the old category again.
