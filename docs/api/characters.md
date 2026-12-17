# API: characters

Last verified: 2026-12-16

## Character — `/api/character`

Tier 3 entity CRUD for fictional characters.

What character shares with person, studio and publisher — `PATCH`, autofill,
the delete count, merge — is in
[API: what entity and group routes share](entity-and-group-routes.md). One
deliberate departure: `POST` never refuses a known name.

| Method   | Path                   | Auth   | Description                                                                          |
| -------- | ---------------------- | ------ | ------------------------------------------------------------------------------------- |
| `GET`    | `/`                    | `view.character` | List characters, sorted by resolved `display_name`; `?name=`, `?franchise_id=`, `?series_id=` ([below](#filtering-the-list)). |
| `GET`    | `/search-mal`      | `manage.catalog` | `?q=`, `limit`. Searches MAL characters. Returns `ExternalSearchResult[]` (see [Add-tab picker searches](search.md#add-tab-picker-searches)); 502 with a `detail` when the source fails. |
| `GET`    | `/{system_id}`         | `view.character` | Get one character by `public_id` or UUID. 404 if absent or hidden. |
| `GET`    | `/{system_id}/entries` | `view.character` | The entries this character is cast on ([below](#a-characters-entries)). 404 if absent or hidden. |
| `POST`   | `/`                    | Admin  | Create a character. Body: `CharacterCreate` ([below](#writing-a-character)). |
| `PUT`    | `/{system_id}`         | Admin  | Full update. Body: `CharacterUpdate` ([below](#writing-a-character)). |
| `PATCH`  | `/{system_id}`         | Admin  | [Partial update](entity-and-group-routes.md#editing-an-entity-inline) of the `CharacterBase` columns, plus `appearance` and `trait` ([below](#writing-a-character)). |
| `POST`   | `/{system_id}/autofill` | Admin  | [Autofill](entity-and-group-routes.md#autofill) from MAL. 422 when the character has no MAL link. A null `display_name_field` becomes `cn` when `name_cn` is filled. |
| `DELETE` | `/{system_id}?castings=N` | Admin | [Delete](entity-and-group-routes.md#deleting-an-entity) a character ([below](#deleting-and-merging-a-character)). |
| `POST`   | `/{system_id}/merge`   | Admin  | [Merge](entity-and-group-routes.md#merge) `source_id` into this character ([below](#deleting-and-merging-a-character)). |
| `POST`   | `/{system_id}/sync-from-cast` | `manage.catalog` | The character page's **Sync from cast**. Body: `{casting_id}` ([below](#sync-from-cast)). Returns the `CharacterResponse`. |

### Filtering the list

- `?name=` is a case-insensitive substring match against all four name columns, so the cast editor's combobox can offer suggestions without downloading the whole table. It matches characters only, never an identity's names.
- `?franchise_id=` / `?series_id=` (UUIDs; both given means both hold) keep only the characters cast on an entry of that franchise or series which the viewer may see, and narrow each character's `identities` to the ones cast on those entries — the franchise and series hubs' Characters tab. `casting_count` keeps its unscoped meaning.

### A character's entries

Grouped by media type only — a character holds no role, unlike a person. A
visible character's castings on label-hidden entries are omitted, group and
all. One entry appears **once per identity** the character is cast under in
it. Each row carries:

- `casting_id` — this, not the entry's `system_id`, tells two appearances apart
- `identity_id`, `identity_name`, `identity_public_id` — null for the main identity
- `credited_name` — the name the casting gives the character in that entry, null for none
- `remark` — the casting's own remark, null for none
- `seiyuu` — everyone who voiced the character there, in voice order, as `[{display_name, system_id, public_id, remark}]`, empty when nobody did

### Writing a character

- **`POST` is always a plain create**: no name is matched or refused. Character names carry no unique constraint: the "Yuki" of one anime and the "Yuki" of another are different characters, and silently returning the first match would fuse two unrelated casts under one `system_id`. Disambiguation happens in the cast editor's combobox, which lists existing matches with the entries they already appear in and requires an explicit "Create new character named X" choice.
- **`photo_fallback_entry_id`**, on `PUT` and `PATCH`: a non-null value must name an entry this character is cast on and the editor can see — 422 otherwise. A null keeps a stored choice the editor cannot see.
- **`display_name_field`** left null becomes `cn` when `name_cn` is filled, on `POST` and `PUT` ([R5](../business-logic/R05-names-shown.md#which-name-a-person-studio-publisher-or-character-shows)).
- **`gender`** is one of `男`, `女`, `中性/無性`, `雙性混和`, `其他` or null (`GENDERS`, served as `gender`) — wider than a person's.
- **`role`** is what the character is overall: `Main`, `Core`, `Important Supporting`, `Supporting`, `Other` or null (`CHARACTER_ROLES`, served as `character_role` by `/api/constants`). A null one is filled with the highest-ranked role of the character's castings, on every cast `PUT` and by Calculate All; a set role is never overwritten ([systems/credits-and-tags/characters.md](../systems/credits-and-tags/characters.md#character-and-character_casting)). `gender` and `role` are fixed choices: a write off the list is a 422, and `""` is null.
- **`mal_id`** is derived from `mal_link`, the character's `myanimelist.net/character/<id>` page, and is what the MAL cast import matches a character on. It is indexed but not unique: a duplicate is fixed by `merge`. The autofill mapping is in [external-sources/tenrai.md](../external-sources/tenrai.md#mapping-for-character--map_tenrai_to_character_data).
- **`first_mention`, `first_appearance`, `first_encounter`** are free text in whatever notation the work uses, null when unrecorded ([what each means](../data-model/characters.md#character)). An identity carries its own three, never the character's.
- **`appearance` and `trait`** are `string[]`, values of the `system_option` categories `Character Appearance` and `Character Trait` (`CHARACTER_TAG_FIELDS`).
    - Each sent list replaces the stored one whole; one left out or `null` is unchanged. On `PATCH` anything but a list of strings is a 422.
    - Values are trimmed, blanks dropped and duplicates (by normalized name) folded onto the first. Each resolves to an existing value of its category by normalized name, and a value with none **creates** it.
    - The vocabularies are not gated and not scoped, so every viewer sees the same values ([systems/credits-and-tags/characters.md](../systems/credits-and-tags/characters.md#character-tags)).

### Deleting and merging a character

- **A delete** cascades its `character_casting` rows, and their voices with them, and its `character_tag` rows. Its identities' photos go as its own does.
- **A merge** repoints every casting. The loser's identities move to the survivor, after its own, with their cast rows.
    - Castings are matched per identity. Only where the survivor already holds a casting of the **same identity** on the same entry is the loser's casting there dropped; its voices the survivor's casting lacks are appended, so no seiyuu is lost, and the survivor's casting fills its blank role, credited name, remark and photo from it.
    - Each tag list ends as the union of both: the survivor's values in their order, then the loser's it lacked.

### Sync from cast

One of this character's cast rows replaces the role and photo (with its
focus) of the record it casts — the identity it names, else the character; an
identity has no role.

- Its remark is **added** to that record's Remark list (a `remark` note row, written as the caller), never twice: a row with the same trimmed text already there is not added again.
- A value the row does not hold — no role, a blank remark, no photo of its own — leaves the record's alone.
- A photo that is a library image is attached as well as written to `photo_file`.
- 404 for a cast row that is not this character's or is on an entry the caller cannot see.

### The character response

`CharacterResponse` — the four name columns, `display_name_field`, the
resolved `display_name`, `gender`, `my_rating` (the viewer's own),
`photo_file`, `photo_focus`, `photo_fallback_entry_id` (as on
[`PersonResponse`](person.md#the-response)), `role`, `first_mention`,
`first_appearance`, `first_encounter`, `mal_id`, `mal_link`, `anilist_link`,
`system_id`, the tag lists `appearance` and `trait` (`string[]`, in stored
order, `[]` when none — always present), `identities` (below), and five fields
resolved **for the viewer** from the entries they may see, none of them
stored:

- `casting_count` — how many visible entries the character is cast on.
- `display_photo_file` — the storage key to show: the character's own photo, else a visible casting's photo or entry's cover, else `null`. The order is in [systems/credits-and-tags/images-and-remarks.md](../systems/credits-and-tags/images-and-remarks.md#photo-fallback).
- `display_photo_focus` — the focal point stored beside whichever source `display_photo_file` came from. Never one source's focus on another source's picture.
- `media_types` — the hyphenated media types of those visible entries, sorted and distinct.
- `restricted` — `true` when one of `media_types` is a gated type.

The list resolves every row in one pass.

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

A character is a
[shared record](../authorization/shared-and-gated.md#shared-records) whose
connections are its castings: one cast only on label-hidden entries
[is absent](entity-and-group-routes.md#a-hidden-record).

---

## Character Identity — `/api/character-identity`

A character's other identities — an alter ego, a disguise, a civilian name. The
`character` row is the main identity; these rows are the rest
([data-model/characters.md](../data-model/characters.md#character_identity)).

- Two reads serve the identity's own page (`/identity/<public_id>/<slug>`), behind `view.character`: one identity, and the entries it is cast on. Both take the identity's `public_id` or its UUID, and answer 404 "Identity not found." when the identity is absent or its character is hidden from the caller.
- Listing and every write are `manage.catalog` and serve the admin tabs and the cast editor's Identity box.
- There is no `PATCH`.

| Method   | Path             | Auth             | Description |
| -------- | ---------------- | ---------------- | ----------- |
| `GET`    | `/`              | `manage.catalog` | List identities, ordered by their character's `display_name` then `position`. `?character_id=` keeps one character's; `?name=` is a case-insensitive substring match on any of the four name columns. Only identities of characters the caller can see. |
| `GET`    | `/{ref}`         | `view.character`           | One identity. Returns `IdentityDetailResponse`. |
| `GET`    | `/{ref}/entries` | `view.character`           | The entries this identity is cast on: the cast rows naming it, none of its character's main-identity rows. The same shape and visibility rule as [a character's entries](#a-characters-entries). |
| `POST`   | `/`              | `manage.catalog` | Create an identity under an existing character. Body: `IdentityCreate` ([below](#writing-an-identity)). |
| `PUT`    | `/{system_id}`   | `manage.catalog` | Replace the identity's fields. Body: `IdentityUpdate` ([below](#writing-an-identity)). |
| `DELETE` | `/{system_id}?castings=N` | `manage.catalog` | Delete an identity, folding its cast rows into the main one ([below](#deleting-an-identity)). Returns `{status, castings_folded}`. |

### Writing an identity

The fields: the four names, `display_name_field`, `gender`, `first_mention`,
`first_appearance`, `first_encounter`, `photo_file`, `photo_focus`.

- `POST` also takes a **required** `character_id`: 404 "Character not found." for an unknown or hidden one. A plain create (no find-or-create); `position` is the character's highest plus one.
- On `PUT`, a null `position` keeps the current one, and a `character_id` in the body is ignored — an identity never changes character.
- 422 with no name, an unknown `display_name_field` or an unknown `gender`.
- A null `display_name_field` becomes `cn` when `name_cn` is filled, as on a character.

### Deleting an identity

Its cast rows are **folded into the main identity**, not deleted:

- where the main identity has no row in that entry, the row's `identity_id` becomes null and it keeps its role, photo, credited name, remark and seiyuu
- where it has one, the identity's row is absorbed into it (its blanks filled from the identity's, the seiyuu it lacked appended) and deleted

`castings` is **required**: the cast-row count the confirmation showed, and a
mismatch is **409**. Its photo goes
[as any entity's does](entity-and-group-routes.md#deleting-an-entity).

### The identity responses

- **`IdentityDetailResponse`**, the public `GET /{ref}`: `IdentityResponse` (above) plus `character_public_id` and `character_display_name`, enough to name and link the character, and `my_rating`, the **caller's own** rating of the identity (null for a guest). Its `display_photo_file` falls back to the character's photo as resolved **for the caller**.
- **`IdentityAdminResponse`**, the list and every write: the same, plus `casting_count`, the number of cast rows a delete would fold — the count `DELETE` checks `?castings=` against.
- The rating is written through `PUT /api/me/ratings/identity/{id}`, never through `POST` or `PUT` here. The identities nested in a character carry no rating.

The check that an identity belongs to the character it is cast under lives in
the casting payload's validation (see [Casting](credits-and-casting.md#casting--apicasting)).
