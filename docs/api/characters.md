# API: characters

Last verified: 2026-12-16

## Character — `/api/character`

Tier 3 entity CRUD for fictional characters, mirroring `/api/person` almost
line for line, plus one deliberate departure — see the `POST` row.

| Method   | Path                   | Auth   | Description                                                                          |
| -------- | ---------------------- | ------ | ------------------------------------------------------------------------------------- |
| `GET`    | `/`                    | `view.character` | List characters, sorted by resolved `display_name`. `?name=` does a case-insensitive substring match against all four name columns, so the cast editor's character combobox can offer suggestions without downloading the whole table. `?franchise_id=` / `?series_id=` (UUIDs; both given means both hold) keep only the characters cast on an entry of that franchise or series which the viewer may see (`filter_visible_pairs`), and narrow each character's `identities` to the ones cast on those entries - the franchise and series hubs' Characters tab. `casting_count` keeps its unscoped meaning. |
| `GET`    | `/search-mal`      | `manage.catalog` | `?q=`, `limit`. Searches MAL characters. Returns `ExternalSearchResult[]` (see [Add-tab picker searches](search.md#add-tab-picker-searches)); 502 with a `detail` when the source fails. |
| `GET`    | `/{system_id}`         | `view.character` | Get one character by `public_id` or UUID. 404 if absent or hidden. |
| `GET`    | `/{system_id}/entries` | `view.character` | The entries this character is cast on, grouped by media type only — a character holds no role, unlike a person. Each entry carries `seiyuu`: everyone who voiced the character there, in voice order, as `[{display_name, system_id, public_id, remark}]` — empty when nobody did. One entry appears **once per identity** the character is cast under in it, so each row also carries `casting_id`, `identity_id`, `identity_name` and `identity_public_id` (null for the main identity), `credited_name`, the name the casting gives the character in that entry (null for none), and `remark`, the casting's own remark (null for none); `casting_id`, not the entry's `system_id`, tells two appearances apart. 404 if the character is absent or hidden; a visible character's castings on label-hidden entries are omitted, group and all. |
| `POST`   | `/`                    | Admin  | Create a character. **Always a plain create**: no name is matched or refused — unlike `POST /api/person`, which refuses a known name, and a person typed into a credit field, which `resolve_person` safely resolves onto one row. Character names carry no unique constraint (see `docs/data-model.md`): the "Yuki" of one anime and the "Yuki" of another are different characters, and silently returning the first match on a POST would fuse two unrelated casts under one `system_id`. Disambiguation happens in the cast editor's combobox instead, which lists existing matches together with the entries they already appear in and requires an explicit "Create new character named X" choice before minting a row. Body: `CharacterCreate`. A body with no name at all is 422, mirroring `ck_character_has_a_name`. `mal_id` is derived from `mal_link`; nothing is fetched - the Add page calls `POST /{system_id}/autofill` after the save. `appearance` and `trait` are written once the row exists (see **Tags** below). A null `display_name_field` becomes `cn` when `name_cn` is filled ([R5](../business-logic/R05-names-shown.md#which-name-a-person-studio-publisher-or-character-shows)). The body may carry `rating` and `image_id` (the photo), saved in the same commit. |
| `PUT`    | `/{system_id}`         | Admin  | Fully update a character. Body: `CharacterUpdate`. A non-null `photo_fallback_entry_id` must name an entry this character is cast on and the editor can see — 422 otherwise; a null keeps a stored choice the editor cannot see. `mal_id` is derived from `mal_link`; nothing is fetched - the Modify tab's **Save & Replace** follows the save with `POST /{system_id}/autofill`. `appearance` and `trait` each replace their list whole; one left out or `null` is unchanged. A null `display_name_field` becomes `cn` when `name_cn` is filled, as on `POST`. The body may carry `rating` and `image_id`, saved in the same commit. |
| `PATCH`  | `/{system_id}`         | Admin  | Partially update a character — the detail page's inline edits. Body: any subset of the `CharacterBase` columns as a JSON object; only the keys sent change; the viewer's rating is written through `PUT /api/me/ratings/character/{id}`. The `PUT` rules are checked before anything is written: `gender` and `role` are fixed choices, checked when the patch changes them (`""` is null), `display_name_field` is `en`/`cn`/`jp`/`alt`, at least one name survives the patch, and `photo_fallback_entry_id` follows the `PUT` rule — each a 422. `system_id`, `public_id`, `created_at` and `updated_at` are a 422; a key that is not a column is ignored — except `appearance` and `trait`, which replace their lists as on `PUT` (`null` is unchanged; anything but a list of strings is a 422). A `mal_link` in the body re-derives `mal_id`; `PATCH` never calls MAL. Returns the full `CharacterResponse`. |
| `POST`   | `/{system_id}/autofill` | Admin  | The detail page's **Autofill & update**, the Add page's after its save, and the second half of the Modify tab's **Save & Replace**: `mal_id` is derived from `mal_link`, the empty columns are filled from MAL's character record (a column that holds a value is never overwritten), and a null `display_name_field` becomes `cn` when `name_cn` is filled. **422**, with nothing fetched, when the character has no MAL link. A failed MAL fetch is not an error: the unchanged character comes back with 200 and the reason in `autofill_warnings`, empty when nothing failed. 404 if absent or hidden. Returns `CharacterAutofillResponse` (`CharacterResponse` plus `autofill_warnings: string[]`). |
| `DELETE` | `/{system_id}?castings=N` | Admin | Delete a character. Cascades its `character_casting` rows, and their voices with them, and its `character_tag` rows. `castings` is **required**: the count the confirmation dialog showed, and a mismatch is a **409** — the same guard shape as `DELETE /api/person?credits=N`. Its photo and its identities' go too: each attachment, and each downloaded file unless anything else uses it; an uploaded picture stays in the library. |
| `POST`   | `/{system_id}/merge`   | Admin  | Merge `source_id` into this character: repoints every casting, then deletes the loser. The loser's identities move to the survivor, after its own, with their cast rows. Castings are matched per identity: only where the survivor already holds a casting of the **same identity** on the same entry (a main row meeting a main row) is the loser's casting there dropped, its voices the survivor's casting lacks are appended to the survivor's, so no seiyuu is lost, and the survivor's casting fills its blank role, credited name, remark and photo from it. Every column the survivor leaves blank is then filled from the loser's, and one it holds is never overwritten; the picture (photo or logo) comes with its focus, a downloaded one renamed onto the survivor's own key (`app/services/domain/merge_fill.py`). The loser's notes - its Remark and Resources rows and every account's personal rows - move onto the survivor, after the survivor's own rows in each section. Each tag list ends as the union of both: the survivor's values in their order, then the loser's it lacked. This — not delete — is the fix for a duplicate, since deleting cascades the castings away. Body: `MergeRequest` (`{source_id}`). 400 if merging into self. |
| `POST`   | `/{system_id}/sync-from-cast` | `manage.catalog` | The character page's **Sync from cast**: one of this character's cast rows replaces the role and photo (with its focus) of the record it casts - the identity it names, else the character; an identity has no role - and its remark is **added** to that record's Remark list (a `remark` note row, written as the caller; `entity_remarks.add_remark`), never twice: a row with the same trimmed text already there is not added again. A value the row does not hold - no role, a blank remark, no photo of its own - leaves the record's alone. A photo that is a library image is attached as well as written to `photo_file`. Body: `{casting_id}`. Returns the `CharacterResponse`. 404 for a cast row that is not this character's or is on an entry the caller cannot see. |

**Response model:** `CharacterResponse` — the four name columns,
`display_name_field`, the resolved `display_name`, `gender`, `my_rating` (the
viewer's own),
`photo_file`, `photo_focus`, `photo_fallback_entry_id`, `role`, `first_mention`,
`first_appearance`, `first_encounter`, `mal_id`, `mal_link`, `anilist_link`, `system_id`, the tag
lists `appearance` and `trait` (`string[]`, in stored order, `[]` when none —
always present), `identities` (the character's other identities, below), and five
fields resolved **for the viewer** from the entries they may see
(`filter_visible_pairs`), none of them stored — the same reasoning as
`person.credit_count`:

- `casting_count` — how many visible entries the character is cast on.
- `display_photo_file` — the storage key to show: `photo_file`, else the
  chosen `photo_fallback_entry_id` entry's casting `photo_file`, else that
  entry's cover, else the newest visible casting `photo_file`, else the newest
  visible cast entry with a cover, else `null`
  ([systems/credits-and-tags/images-and-remarks.md](../systems/credits-and-tags/images-and-remarks.md#photo-fallback)).
- `display_photo_focus` — the focal point stored beside whichever source
  `display_photo_file` came from: the character's `photo_focus`, the casting's
  `photo_focus`, or the entry's `cover_image_focus`. Never one source's focus
  on another source's picture.
- `media_types` — the hyphenated media types of those visible entries, sorted
  and distinct.
- `restricted` — `true` when one of `media_types` is a gated type.

`my_rating` and `photo_fallback_entry_id` follow the same rules as on
`PersonResponse`; `gender` is the wider character vocabulary, one of `男`,
`女`, `中性/無性`, `雙性混和`, `其他` or null (`GENDERS`, served as `gender`), and the list resolves every row in one pass. `role` is
what the character is overall — `Main`, `Core`, `Important Supporting`, `Supporting`, `Other` or null
(`CHARACTER_ROLES`, served as `character_role` by `/api/constants`); a write
outside it is a 422 and `""` is null. While it is null it is filled from the
character's castings: the highest-ranked casting `role` (`CHARACTER_ROLES`
order, Main first) is written on every cast `PUT` and by Calculate All. A set
role is never overwritten. Calculate All's cast sync also fills a casting's
empty role from it (see [systems/credits-and-tags/characters.md](../systems/credits-and-tags/characters.md#a-cast-row-and-its-original)).

**Tags.** `appearance` and `trait` are lists of values from the
`system_option` categories `Character Appearance` and `Character Trait`
(`CHARACTER_TAG_FIELDS`), stored in `character_tag`. `POST`, `PUT` and `PATCH`
take either as `string[]`: values are trimmed, blanks dropped and duplicates
(by normalized name) folded onto the first; each resolves to an existing value
of its category by normalized name, and a value with none **creates** it —
the same `resolve_option` the entry tag fields use. The vocabularies are not
gated and not scoped, so every viewer sees the same values. The list reads
every character's tags in one query
([systems/credits-and-tags/characters.md](../systems/credits-and-tags/characters.md#character-tags)).

**Firsts.** `first_mention`, `first_appearance` and `first_encounter` are free
text in whatever notation the work uses (`第1卷 第13章`, `1-13`, `S1 ep 8`),
null when unrecorded, and written by `POST`, `PUT` and `PATCH`.
`first_mention` is where the character is first talked about or named before
being seen; `first_appearance` where they are first shown at all, even a
glimpse with no real part; `first_encounter` where the main character first
actually faces them — meets, talks, fights — whether or not the name is known
by then. An identity carries its own three, never the character's.

**MAL.** `mal_link` is the character's `myanimelist.net/character/<id>` page;
`mal_id` is derived from it on every `POST`, `PUT` and `PATCH` that carries
one (`apply_extract_mal_id_character`), and is what the MAL cast import matches
a character on. It is indexed but not unique: a duplicate is fixed by `merge`.
No save fetches; `POST /{system_id}/autofill` fills a character with a
`mal_id` from Tenrai's
`GET /characters/{id}/full`, **fill-only**: a blank `name_en` (MAL's name in
western order), a blank `name_jp` (`name_kanji`, with its spaces removed), a blank `name_alt` (the
nicknames, comma-joined) and the photo when `cover_needs_download` says so.
There is no name-collision check, unlike a person: character names are not
unique. A Tenrai failure is reported in `autofill_warnings`, not raised.
The bulk equivalent is `POST /api/data-control/fill/character`; the field
mapping is in
[external-sources/tenrai.md](../external-sources/tenrai.md#mapping-for-character--map_tenrai_to_character_data).

**`identities`** — `IdentityResponse[]` in `position` order, `[]` when the
character has none, always present; the character itself is the main identity
and is not repeated. Each carries the identity's own `system_id`, `character_id`,
`public_id` (what the identity page's URL carries), four names,
`display_name_field`, resolved `display_name`, `gender` (raw, null
when it inherits), `display_gender` (the identity's, else the character's),
its own `first_mention` / `first_appearance` / `first_encounter`
(null when unset — never the character's), `photo_file` / `photo_focus`, `display_photo_file` /
`display_photo_focus` (the identity's own photo with its focus, else the
character's displayed ones) and `position`. This is how the public reads
identities: the library builds its identity cards from the one list response.
`GET /api/character/?name=` matches characters only.

A character is a shared record
([authorization/shared-and-gated.md](../authorization/shared-and-gated.md#shared-records)) whose connections are
its castings: one cast only on label-hidden entries is absent from the list
and answers 404 on `/{system_id}`, `/entries`, `PUT`, `DELETE` and `merge`.

---

## Character Identity — `/api/character-identity`

A character's other identities — an alter ego, a disguise, a civilian name. The
`character` row is the main identity; these rows are the rest
([data-model/characters.md](../data-model/characters.md#character_identity)). Two reads are
**public** — one identity and the entries it is cast on, for the identity's
own page (`/identity/<public_id>/<slug>`), behind `view.character`; both take the identity's
`public_id` or its UUID, and answer 404 "Identity not found." when the
identity is absent or its character is hidden from the caller. Listing and
every write are admin-only (`require_manage_catalog`) and serve the admin tabs
and the cast editor's Identity box. Every identity also reaches the public
nested in its character, through `GET /api/character`. There is no `PATCH`.

| Method   | Path             | Auth             | Description |
| -------- | ---------------- | ---------------- | ----------- |
| `GET`    | `/`              | `manage.catalog` | List identities, ordered by their character's `display_name` then `position`. `?character_id=` keeps one character's; `?name=` is a case-insensitive substring match on any of the four name columns. Only identities of characters the caller can see. |
| `GET`    | `/{ref}`         | `view.character`           | One identity, by `public_id` or UUID. Returns `IdentityDetailResponse`. 404 "Identity not found." when absent, or when its character is hidden from the caller. |
| `GET`    | `/{ref}/entries` | `view.character`           | The entries this identity is cast on: the cast rows naming it, none of its character's main-identity rows. The same shape and visibility rule as `GET /api/character/{system_id}/entries` (`casting_entry_groups`, `app/services/domain/casting_entries.py`). 404 as above. |
| `POST`   | `/`              | `manage.catalog` | Create an identity under an existing character. Body: `IdentityCreate` — the identity's fields (names, `display_name_field`, `gender`, `first_mention`, `first_appearance`, `first_encounter`, `photo_file`, `photo_focus`) plus a **required** `character_id`. A plain create (no find-or-create); `position` is the character's highest plus one. 404 "Character not found." for an unknown or hidden `character_id`; 422 with no name, an unknown `display_name_field` or an unknown `gender`. A null `display_name_field` becomes `cn` when `name_cn` is filled, as on a character. |
| `PUT`    | `/{system_id}`   | `manage.catalog` | Replace the identity's fields. Body: `IdentityUpdate`; a null `position` keeps the current one, and a `character_id` in the body is ignored — an identity never changes character. 404 and 422 as above. A null `display_name_field` becomes `cn` when `name_cn` is filled, as on `POST`. |
| `DELETE` | `/{system_id}?castings=N` | `manage.catalog` | Delete an identity. Its cast rows are **folded into the main identity**, not deleted: where the character's main identity has no row in that entry the row's `identity_id` becomes null and it keeps its role, photo, credited name, remark and seiyuu; where it has one, the identity's row is absorbed into it (its blanks filled from the identity's, the seiyuu it lacked appended) and deleted. `castings` is **required**: the cast-row count the confirmation showed, and a mismatch is **409**. Its photo goes too: the attachment, and the downloaded file unless anything else uses it; an uploaded photo stays in the library. Returns `{status, castings_folded}`. |

**Response models:** `IdentityDetailResponse`, the public `GET /{ref}` —
`IdentityResponse` (above) plus `character_public_id` and
`character_display_name`, enough to name and link the character, and
`my_rating`, the **caller's own** rating of the identity (null for a guest);
its
`display_photo_file` falls back to the character's photo as resolved **for the
caller**. `IdentityAdminResponse`, the list and every write — `IdentityResponse`
plus `character_display_name`, `character_public_id`, `my_rating` (the
caller's own, as on the detail) and `casting_count`, the number of cast rows a
delete would fold: the count `DELETE` checks `?castings=` against. The rating
is written through `PUT /api/me/ratings/identity/{id}`, never through `POST`
or `PUT` here. The identities nested in a character carry no rating.

The check that an identity belongs to the character it is cast under lives in
the casting payload's validation (see [Casting](credits-and-casting.md#casting--apicasting)).

---
