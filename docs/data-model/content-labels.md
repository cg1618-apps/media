# Data model: content labels

Last verified: 2026-12-16

## `content_label`

The row for one content label — a reason an entry, a collection, a
franchise or a series might be restricted (e.g. `nsfw`). Anything carrying a label the viewer's active
**access mode** does not show disappears for that viewer. It is **not** a role permission: object scoping lives on the
mode axis, because a role cannot express "minus this label" — permission
resolution is a union. Kept out of
`system_option` because the Fill pipeline writes that table. Model:
`ContentLabel`.

| Column | Type | Null | Default | Description |
|---|---|:-:|---|---|
| `system_id` | UUID | no | uuid4 | PK |
| `key` | String | no | | UNIQUE, indexed |

**The labels are defined in code**, not here: `CONTENT_LABELS` in
`app/services/rbac/labels.py` names six — `nsfw`, `ecchi`, `erotica`,
`hentai`, `h-game`, `h-comic` — each with a name, a description and the lowest
access mode that shows it, and `hentai`, `h-game` and `h-comic` with the gated
type that requires them. The rows exist because `media_content_label`, the
three group join tables (`collection_content_label`,
`franchise_content_label`, `series_content_label`) and
`user_access_mode_denial` cite labels by id, so a row holds its id and key
only. Its name, description and display order are read from the code by key
(the model's `label`, `description` and `sort_order` properties; `sort_order`
is the label's position in `CONTENT_LABELS`), and a row whose key the code
does not name shows its key as its name and sorts last.
`gated_labels.ensure_labels` inserts a missing label on every start, in Sync
and after a Pull; it never rewrites or deletes a row. No route creates,
renames or deletes one.

## `media_content_label`

One content label on one media entry. Deliberately **not** stored in
`media_tag` so a pipeline run can never change who can see an entry.

| Column | Type | Null | Default | Description |
|---|---|:-:|---|---|
| `system_id` | UUID | no | uuid4 | PK |
| `media_id` | UUID | no | | FK `media.system_id` ON DELETE CASCADE - see [Tables that hang off an entry or a group](../data-model.md#tables-that-hang-off-an-entry-or-a-group) |
| `label_id` | UUID | no | | FK `content_label` ON DELETE CASCADE, indexed |
| `position` | Integer | no | `0` (server default) | |
| `created_at` | DateTime | yes | now | |

Constraints: `uq_media_content_label_row` UNIQUE (`media_id`, `label_id`);
index `ix_media_content_label_entry` (`media_id`).

**An entry carrying any label but `nsfw` also has an `nsfw` row.** No
constraint states it; every write path does, through
`app/services/domain/label_rules.py` — see
[authorization.md](../authorization.md). The same holds for each of the three
group join tables below.

## `franchise_content_label`

One content label on one franchise. The label **cascades down**: a franchise
carrying a label the viewer's mode lacks hides the franchise, every series
whose `series.franchise_id` points at it, and every entry whose
`media.franchise_id` points at it or whose series is one of those. It does not
hide the franchise's collection. Nothing is copied onto anything below — the
cascade is a read-time join in
[`enforcement.py`](../authorization/enforcement.md#visibility-enforcement-enforcementpy) — so
moving an entry or a series out of the franchise reveals it at once.

A second table rather than a nullable owner pair on `media_content_label`,
whose `media_id` is a real FK up to the `media` supertable that a franchise has
no row in. A pair of nullable owner columns could name both owners or neither,
and no constraint in the database would say which was meant.

| Column | Type | Null | Default | Description |
|---|---|:-:|---|---|
| `system_id` | UUID | no | uuid4 | PK |
| `franchise_id` | UUID | no | | FK `franchise.system_id` ON DELETE CASCADE |
| `label_id` | UUID | no | | FK `content_label` ON DELETE CASCADE, indexed |
| `position` | Integer | no | `0` (server default) | |
| `created_at` | DateTime | yes | now | |

Constraints: `uq_franchise_content_label_row` UNIQUE (`franchise_id`,
`label_id`); index `ix_franchise_content_label_franchise` (`franchise_id`).

## `collection_content_label`

One content label on one collection, with `franchise_content_label`'s shape
one tier up, in a table of its own for the same reason. Model:
`CollectionContentLabel`. The label cascades through the whole tree below: a
collection carrying a label the viewer's mode lacks hides the collection,
every franchise whose `franchise.collection_id` points at it, those
franchises' series, and every entry under them. Read-time, nothing copied, so
moving a franchise out of the collection reveals it and everything under it.

| Column | Type | Null | Default | Description |
|---|---|:-:|---|---|
| `system_id` | UUID | no | uuid4 | PK |
| `collection_id` | UUID | no | | FK `collection.system_id` ON DELETE CASCADE |
| `label_id` | UUID | no | | FK `content_label` ON DELETE CASCADE, indexed |
| `position` | Integer | no | `0` (server default) | |
| `created_at` | DateTime | yes | now | |

Constraints: `uq_collection_content_label_row` UNIQUE (`collection_id`,
`label_id`); index `ix_collection_content_label_collection`
(`collection_id`).

## `series_content_label`

One content label on one series, the same shape again. Model:
`SeriesContentLabel`. A series carrying a label the viewer's mode lacks hides
the series and every entry whose `media.series_id` points at it — not its
franchise and not its sibling series. A series is also hidden by its
franchise's labels and that franchise's collection's, but those are not
stored here either.

| Column | Type | Null | Default | Description |
|---|---|:-:|---|---|
| `system_id` | UUID | no | uuid4 | PK |
| `series_id` | UUID | no | | FK `series.system_id` ON DELETE CASCADE |
| `label_id` | UUID | no | | FK `content_label` ON DELETE CASCADE, indexed |
| `position` | Integer | no | `0` (server default) | |
| `created_at` | DateTime | yes | now | |

Constraints: `uq_series_content_label_row` UNIQUE (`series_id`, `label_id`);
index `ix_series_content_label_series` (`series_id`).

A collection or a series has **no required label**: the gated-type rule
(a type's label kept on every entry of it and on a franchise whose type list
names it) has no type to read on either. Any group may carry any of the
three gated labels; a media entry carries only its own type's
([authorization.md](../authorization.md)). No group has a 標籤 `Label` tag
field either — that vocabulary is on the entry tables only.
