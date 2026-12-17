# API: what entity and group routes share

Last verified: 2026-12-16

The four entities are [person](person.md), [studio](studio.md),
[publisher](publisher.md) and [character](characters.md). The three groups are
[collection, franchise and series](groups.md). Their pages state only what
differs from this one.

## A hidden record

A record hidden from the caller is absent from the list, the search and the
pickers, and answers **404** on every route that names it — detail,
`/entries`, `/related`, `PUT`, `PATCH`, `DELETE`, `/autofill`, `/merge` — with
the words of a record that does not exist. What hides an entity is
[shared records](../authorization/shared-and-gated.md#shared-records); what
hides a group is
[enforcement](../authorization/enforcement.md#visibility-enforcement-enforcementpy).

## Adding an entity

- **A known name is refused**, on person, studio and publisher: a first name (EN, CN, JP, then the first `name_alt` piece) already held by another record, ignoring case, width and spaces, is a **422** `Not saved: a person named "<name>" already exists: <name> (#<public_id>).`, nothing written. A name typed into a media entry's credit field is the find-or-create path instead (`resolve_person`, `resolve_studio`, `resolve_publisher`).
- **`POST /name-matches`** (`manage.catalog`), on the same three, asks the same question before the save. Body `{names}`, the form's name columns; answers the visible records the first name already belongs to, `[{system_id, public_id, name}]`, for the Add page to link to. Read-only.
- **At least one name.** A body with none is 422 on `POST` and `PUT`, mirroring the table's `ck_…_has_a_name`, so the database's error never surfaces as a 500. So is a `display_name_field` outside `en` / `cn` / `jp` / `alt`.
- **`rating` and `image_id`** may ride in a `POST` or `PUT` body, saved in the same commit ([conventions](conventions.md#an-add-or-modify-save-is-one-request)).
- **Ids are derived from links** on every `POST`, `PUT` and `PATCH`. No save fetches anything; that is [autofill](#autofill).

## Editing an entity inline

`PATCH /{system_id}` (`manage.catalog`) is the detail page's inline edits
(`_entity_patch.prepare_patch`). Body: any subset of the record's own columns
as a JSON object; only the keys sent change.

- The `PUT` rules are checked before anything is written, each a **422**: `display_name_field` is `en` / `cn` / `jp` / `alt`, at least one name survives the patch, and the checks the record's own page names.
- `system_id`, `public_id`, `created_at` and `updated_at` are a **422**. A key that is not a column is ignored.
- The viewer's rating is not a column: it is written through [`PUT /api/me/ratings/{owner_type}/{id}`](personal.md#my-ratings--apime).
- A link in the body re-derives its id; `PATCH` never calls a source.
- Returns the record's full response.

## Autofill

`POST /{system_id}/autofill` (`manage.catalog`), on the four entities, is
three things: the detail page's **Autofill & update**, the Add page's call
after its save, and the second half of the Modify tab's **Save & Replace**.

- The ids are derived from the links, then the empty columns are filled from the sources. A column that holds a value is **never overwritten**.
- **422**, with nothing fetched, when the record has no source link.
- A failed fetch is not an error: the record comes back with **200** and what the other source wrote. Each failure's reason (`"MAL: fetch failed (no such record)"`) is in `autofill_warnings`, empty when nothing failed.
- **404** if absent or hidden.
- Returns the record's response plus `autofill_warnings: string[]` (`PersonAutofillResponse`, `StudioAutofillResponse`, …).

| Record | Sources, in order | Filled |
|---|---|---|
| person | MAL, then TMDB | MAL: `photo_file`, `mal_link`, `name_en`, `name_jp`, `name_alt`. TMDB: `name_en`, `photo_file`, `gender` (`男` / `女` only) |
| studio | MAL, then IGDB | MAL: `logo_file`, `mal_link`, `founded_date`, `name_jp`, `website_url`. IGDB: the logo, `igdb_link`, `founded_date`, `website_url`, `countries` |
| publisher | IGDB | the logo, `igdb_link`, `founded_date`, `website_url`, `country` |
| character | MAL | `name_en`, `name_jp`, `name_alt`, the photo |

The second source fills only what the first left blank. A filled name is
written even when it equals another record's: names are not unique, and Find
Duplicates lists the pair. The bulk equivalents are the
[Fill routes](data-control.md#fill).

## Deleting an entity

`DELETE /{system_id}?credits=N` (`?castings=N` on a character). The count is
**required**: it is the one the confirmation dialog showed, and a mismatch is
a **409**, so the deletion that happens is the one the admin agreed to.

- The record's credits (a character's cast rows) are cascaded, and the delete is logged to `deleted_record` (`Person`, `Studio`, `Publisher`, `Character`).
- **Its picture goes too** (`image_release.release_owner_images`): the attachment, and the downloaded file after the commit, unless another record's image column, an attachment or a cast photo still names it (`image_usage.file_in_use`). An uploaded picture stays in the library.
- **Merge, not delete, is the fix for a duplicate**, since deleting cascades the credits away.

## Merge

`POST /{system_id}/merge` (`manage.catalog`). Body `MergeRequest`
(`{source_id}`): record `source_id` is merged into this one and deleted,
logged to `deleted_record`. What moves, for every kind, is
[R11](../business-logic/R11-people-characters-credits.md#merging-two-duplicate-records).

- **400** into itself. **404** when either record is missing or hidden from the caller.
- Every column the survivor leaves blank is filled from the loser's, and one it holds is never overwritten. The picture comes with its focus, a downloaded one renamed onto the survivor's own key (`app/services/domain/merge_fill.py`).
- The loser's notes — its Remark and Resources rows and every account's personal rows — move onto the survivor, after the survivor's own rows in each section.
- Names are not unique, so a person, studio, publisher or character filled with a name equal to another record's is no clash.
- Person, studio and publisher return `credits_moved`, a character `castings_moved`, a group `{status, system_id}`, the survivor's.

## Related records

`GET` and `PUT /{system_id}/related` on studio, publisher, franchise and
series. A studio and a publisher share one list, the related **companies**; a
franchise relates to franchises and a series to series. Both routes take a
`public_id` or a UUID.

**`GET`** answers the related records the viewer may see, by display name:
`PeerRelationRef[]`. 404 if the record asked about is absent or hidden.

| Key | Value |
|---|---|
| `kind` | `studio`, `publisher`, `franchise` or `series` |
| `system_id`, `public_id`, `display_name` | the other record |
| `remark` | the remark **this side** gives the relation, null when none |
| `related_to` | `[{"kind", "id"}]`, the other records on this list it is related to — what the editor's ticks start from |

**`PUT`** (`manage.catalog`) replaces this side's list — the detail page's
Related box. Body `PeerRelationsReplace`:

```json
{"relations": [{"kind": "studio", "id": "...", "remark": null,
                "also_related_to": [{"kind": "publisher", "id": "..."}],
                "not_related_to": []}]}
```

- `kind` omitted is the kind of the record whose list this is. Only a company list mixes two kinds.
- A new relation also appears on the other record, with no remark there. One left out is removed from both sides.
- A blank remark is stored as null. A repeated item keeps its first remark.
- `also_related_to` names other records on the same list to relate the item to as well: each pair gets both rows with no remark, and a pair already related is left as it is.
- `not_related_to` removes both rows of a related pair on the list, remarks with them. A pair named in neither is left as it is.
- **422** for the record itself, for a kind the list does not take, and for a record absent or hidden from the writer — an id sent under the wrong kind names no such record. Also for a pair naming a record not on the list, or the item itself, or a pair in both lists.
- Relations to records the writer cannot see are kept.
- Answers as `GET`.

**From Modify.** The record's own `PUT` may carry `related`, the whole list as
this route takes `relations`, written in the same commit. Left out, the
relations stay as they are, and a refused save writes none.

**`has_relations`** on the record's response is `true` when it relates to at
least one record the viewer may see. The library's Relation filter reads it.
