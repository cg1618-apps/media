# Publisher — `/api/publisher`

Last verified: 2026-12-16

Tier 3 entity CRUD for publishers and distributors — a games publisher, or a
Taiwanese licensor — plus the reverse-credit read the public publisher page
uses. `app/routers/publisher.py` mirrors `/api/studio` endpoint for endpoint,
`PATCH` included, with two differences noted below; its one source is IGDB.

| Method   | Path                  | Auth   | Description                                                                       |
| -------- | --------------------- | ------ | ------------------------------------------------------------------------------------ |
| `GET`    | `/?scope=`            | `view.publisher` | List publishers, sorted by `display_name` case-insensitively (in Python — the display name is a per-row choice among four nullable columns). `scope` is a hyphenated media-type key and narrows the list to publishers offered on that type; omitted, it returns **everything, including publishers holding no scope at all** — the admin list page must be able to see a publisher in order to give it one. There is no `/role-scopes` counterpart to person's: one role means `legal_scopes("publisher")` is a constant the frontend holds. |
| `GET`    | `/{system_id}`        | `view.publisher` | Get one publisher by public_id or UUID. 404 if absent or hidden.                              |
| `GET`    | `/{system_id}/entries`| `view.publisher` | The entries this publisher is credited on, grouped by media type, each a credit card - the shape and rules of [`GET /api/studio/{system_id}/entries`](studio.md#get-apistudiosystem_identries) (`company_credit_groups`). 404 if the publisher is absent or hidden. |
| `GET`    | `/{system_id}/related`| `view.publisher` | The related companies - studios and publishers - the viewer may see, as the studio route answers them (`PeerRelationRef[]`, each with its `kind`), with this publisher's side's remark. 404 if the publisher is absent or hidden. Takes a public_id or UUID. |
| `PUT`    | `/{system_id}/related`| Admin  | Replace this side's related companies, with the studio route's body and rules; an item's `kind` defaults to `publisher` here. Answers as `GET`. |
| `POST`   | `/name-matches`       | Admin  | The Add page's check, as person's. |
| `POST`   | `/`                   | Admin  | Create a publisher with its scopes. A first name already held by a publisher (ignoring case, width and spaces) is a **422** naming it, as on person, nothing written; a name typed into a media entry's credit field is the find-or-create path (`resolve_publisher`). Body: `PublisherCreate` plus `rating` and `image_id` (the logo), saved in the same commit. `igdb_id` is derived from an `api.igdb.com` `igdb_link`; nothing is fetched - the Add page calls `POST /{system_id}/autofill` after the save. |
| `PUT`    | `/{system_id}`        | Admin  | Fully update a publisher. Every credit points at the row by id, so a rename here changes what every credited entry shows — no propagation step. Body: `PublisherUpdate`. `igdb_id` follows `igdb_link` as on the studio's `PUT`. The body may carry `rating` and `image_id`, saved in the same commit. It may also carry `related`, the whole related list as `PUT /{system_id}/related` takes its `relations` (the same items and rules), written in the same commit; left out, the relations stay as they are, and a refused save writes none. |
| `PATCH`  | `/{system_id}`        | Admin  | Partially update a publisher's own columns — the detail page's inline edits. Body: any subset of the `PublisherBase` columns as a JSON object; `scopes` is not a column (edit it through `PUT`). Only the keys sent change; the viewer's rating is written through `PUT /api/me/ratings/publisher/{id}`. The `PUT` rules are checked before anything is written: `display_name_field` is `en`/`cn`/`jp`/`alt`, and at least one name survives the patch, and `founded_date` / `defunct_date` are dates on the calendar — each a 422. `system_id`, `public_id`, `created_at` and `updated_at` are a 422; a key that is not a column is ignored. Same checks as person's `PATCH` (`_entity_patch.prepare_patch`). An `igdb_link` in the body re-derives `igdb_id`; nothing is fetched. Returns the full `PublisherResponse`. |
| `POST`   | `/{system_id}/autofill` | Admin  | The detail page's **Autofill & update**, and the Add page's after its save: `igdb_id` is derived from `igdb_link` (an IGDB page link has it looked up by the slug), then the empty columns are filled from IGDB's company record - the logo, `igdb_link`, `founded_date`, `website_url` (the official site) and `country`; a column that holds a value is never overwritten. **422**, with nothing fetched, when the publisher has no IGDB link. A failed fetch is not an error: the publisher comes back with 200 and the reason in `autofill_warnings`. 404 if absent or hidden. Returns `PublisherAutofillResponse` (`PublisherResponse` plus `autofill_warnings: string[]`). See [external-sources/igdb.md](../external-sources/igdb.md#a-companys-own-record). |
| `DELETE` | `/{system_id}?credits=N` | Admin  | Delete a publisher. `credits` is **required**: the credit count the confirmation showed (the `credit_count` the publisher's response carries for the editor), and a mismatch is a **409**, as for a person. Cascades its `media_credit` rows; logs to `deleted_record` as type `Publisher`. Merge, not delete, is the fix for a duplicate. **Also deletes the publisher's downloaded logo file** unless anything else uses it (see below). |
| `POST`   | `/{system_id}/merge`  | Admin  | Merge `source_id` into this publisher: repoints every `media_credit` (dropping one that would duplicate a credit the survivor already holds), then deletes the loser. Every column the survivor leaves blank is then filled from the loser's, and one it holds is never overwritten; the picture (photo or logo) comes with its focus, a downloaded one renamed onto the survivor's own key (`app/services/domain/merge_fill.py`). The loser's notes - its Remark and Resources rows and every account's personal rows - move onto the survivor, after the survivor's own rows in each section. Names are not unique, so filled names equal to another record's are no clash. Body: `MergeRequest`. 400 if merging into self. Returns `credits_moved`. |

**Response model:** `PublisherResponse` (`app/schemas/publisher.py`) —
`PublisherBase` fields (the four names, `display_name_field`,
`logo_file`, `logo_focus`, `founded_date`, `defunct_date`, `country`,
`website_url`, `igdb_id`, `igdb_link`, `scopes`, `content_rating`) plus `system_id`, the viewer's own `my_rating`, the resolved `display_name`, and
the viewer-resolved fields `StudioResponse` carries — `credit_count`,
`media_types`, `restricted`, `display_logo_file` and `display_logo_focus` (the
publisher's own logo, else the newest visible credited entry's cover) — from
the same `credit_summaries` pass — and `has_relations`, as the studio's: true
when it relates to at least one company the viewer may see.
`PublisherBase` rejects a payload with no name at all and a
`display_name_field` outside `en` / `cn` / `jp` / `alt` with a 422, mirroring
`ck_publisher_has_a_name`. `PublisherCreate` and `PublisherUpdate` refuse a
`founded_date` or `defunct_date` that is not `YYYY`, `YYYY-MM` or `YYYY-MM-DD`
on the calendar with a 422, as `StudioCreate` and `StudioUpdate` do; the
response does not check, so a stored value off the calendar still reads.

**`scopes` — which media types this publisher is offered on.** A bare
`list[str]` of hyphenated media-type keys, not the `{role, scope}` pairs
`PersonResponse.roles` carries: a publisher holds exactly one role, so there is
no second axis to name. A value outside `legal_scopes("publisher")` is a 422.
The write semantics differ per writer, deliberately:

- `POST` creates a new publisher with the scopes sent; a known name is
  refused (above), so it never touches an existing publisher's scopes.
- Crediting a publisher on a media entry is **additive** — the entry's type
  is added to the publisher's scopes and none is removed (`resolve_publisher`).
- `PUT` is a **full replace** — this is the one path an admin uses to take a
  scope away, so it must be able to.
- `merge` **unions** both sides' scopes onto the survivor: a merge must never
  narrow.

Zero scope rows means offered *nowhere*, not everywhere — the opposite of
`system_option_scope`. Writing a credit also auto-scopes, additively, through
`resolve_publisher(db, name, scope=media_type)`. See
[data-model/companies.md](../data-model/companies.md#publisher_scope).

**No MAL enrichment, unlike `/api/studio`.** There are no `mal_id` / `mal_link`
fields on the schema at all, and neither `POST` nor `PUT` calls an autofill:
MAL has no record of a games publisher or a Taiwanese distributor, so there is
nothing to fetch from it; the bulk fill is IGDB's, `POST /api/data-control/fill/publisher`.

**`DELETE` removes the logo, as `DELETE /api/studio/{id}` does.** Both release
the record's images through `image_release.release_owner_images`: its image
attachments are deleted (an uploaded logo stays in the library, a downloaded
one goes), and its downloaded logo file `publisher/<id>.jpg` (or
`studio/<id>.jpg`) is deleted after the commit - unless another record's image
column, an attachment or a cast photo still names it, when the file is kept
(`image_usage.file_in_use`). Both write a Data History row.

**A hidden publisher is absent.** A publisher is a shared record
([authorization/shared-and-gated.md](../authorization/shared-and-gated.md#shared-records)) whose connections are its
credits and its scopes naming gated types. One whose every connection is
hidden, or rated above the viewer's access mode ([content rating](person.md#content-rating)), is left out of the list and search and answers 404 on `/{system_id}`,
`/entries`, `PUT`, `DELETE` and `merge`. A visible publisher's `scopes` omit a
gated type the viewer cannot see, a `?scope=` naming one answers `[]`, and
`PUT` keeps the scope rows the editor cannot see.

---
