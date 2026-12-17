# API: credits and casting

Last verified: 2026-12-16

## Credits — `/api/credits`

Read and replace one media entry's `media_credit` / `media_tag` rows as a
single payload, matching how the Add/Modify forms already submit a whole
field's values at once.

| Method | Path                        | Auth   | Description                                                                    |
| ------ | --------------------------- | ------ | ---------------------------------------------------------------------------------- |
| `GET`  | `/usage`                    | Public | How many visible entries of each media type use each value: `{media_type: {studio: {id: n}, publisher: {id: n}, person: {role: {id: n}}, option: {id: n}}}`, ids being the `system_id`s the studio, publisher, person and options lists carry. A count is of **entries**, not rows (a studio credited twice on one entry counts once; a vocabulary value counts every `media_tag` field of the entry together); a person is counted per role. A value no visible entry of a type uses has no key under that type. An entry hidden from the viewer by a content label is not counted, and a type the viewer lacks `media_type.<type>` for is absent — the `credit_count` rule. A person, studio or publisher rated above the viewer's access mode ([content rating](person.md#content-rating)) has no key at all. Two `GROUP BY` queries (`media_credit`, `media_tag`, each joined to `media`) plus the hidden-label lookup, whatever the number of values. Only the Add/Modify forms read it, to order their suggestions — see [Admin Pages](../frontend/admin-pages/add.md#suggestion-order); every list endpoint keeps its own order. |
| `GET`  | `/{media_type}/{entry_id}`  | Public | Returns `{credits: {role: [names...]}, tags: {field: [values...]}}` — only roles/fields with rows are included; a bare entry returns two empty maps. A person, studio or publisher rated above the viewer's access mode ([content rating](person.md#content-rating)) is left out; the entry still answers. 400 for an unknown `media_type`, 404 if the entry doesn't exist. |
| `PUT`  | `/{media_type}/{entry_id}`  | Admin  | Replaces the named roles/fields. Body: `{credits: {role: [names...]}, tags: {field: [values...]}}`. A role/field absent from the body is left untouched; one present with an empty list is cleared - except that a credit naming a person, studio or publisher rated above the editor's access mode is kept at its stored position, since `GET` never showed it. Resolves each name to a `person`/`studio`/`publisher`/`system_option` row, creating on miss (dispatched on the role's `target`, which is a three-value axis); a credited publisher is offered on the entry's media type. A name several people, studios or publishers answer to is a **422** naming the name and every record it matches (`AmbiguousNameError`), and nothing in the body is written. **422** for a role/field not valid on this `media_type`. `tags.label` also rewrites the entry's content labels to match its NSFW, 輕微色情 and 擦邊肉番 tags (`nsfw`, `ecchi`, `erotica`), applying the `nsfw` rule - so the stored tags may gain NSFW - and **422** when NSFW is dropped while 輕微色情 or 擦邊肉番 stays, before anything is written ([authorization.md](../authorization.md), "A label and its Label tag"). `tags.exclusive_source` on `anime` and `anime-movie` is checked against the sources already stored - **422** naming the platform when it has no available `main` access row there, and nothing in the body is written ([P1](../business-logic/P1-add-modify-delete.md#pressing-append-entry-media-entries)). 404 when the entry is hidden from the caller. |

`media_type` is one of the hyphenated `MEDIA_TABLES` keys (`anime`,
`anime-movie`, `movie`, `tv-show`, `cartoon`, `manga`, `book`, `comic`,
`game`, `h-comic`, `hentai`, `h-game`).
Valid roles/fields per media type come from `credit_roles_for()` /
`tag_fields_for()` in `app/utils/credit_roles.py`. The tag fields
`genre_main`, `genre_sub` and `label` are valid on the eight mainstream types
(`anime` through `comic`); `game` takes `label` alone, and the gated types
none of the three, so a `PUT` naming one there is a 422.

### Reading credits: the entry payload, not this endpoint

Every media entry response — list AND detail — carries its credits and tags as
comma-joined strings under their legacy sheet column names
(`anime.studio`, `anime.music` for the composer credit, `comic.era` for the
`comic_era` tag, and so on; `sheet_column_for()` owns that mapping and the
Sheets export uses the same one). They are attached by
`credits.attach_link_fields()` and defined by the mixins in
`app/schemas/link_fields.py`. `genre_main`, `genre_sub` and `label` are served
under those same keys on every type that carries them.

This is what the public detail, library, card and statistics pages read. They
render an entry from ONE response and must not issue a second request per row:
a library page lists hundreds of entries, so `link_values_for_entries()` reads
a whole batch in a fixed number of queries.

These keys are READ-ONLY. They sit on the `*Response` schemas only, never on
the `Create` / `Update` bases, so a write naming one is rejected rather than
silently stored; they are written under the `credits` and `tags` keys of a
media entry's Add or Modify body, or by `PUT /api/credits` with the same two
maps. The one exception is
`exclusive_source` on `anime` and `anime-movie`, which their write schemas
accept so that it lands in the same request as `sources` (above) - it is a
nested collection, written to `media_tag`, never to the entry.

**The entry-payload key and the `/api/credits` key are not always the same
string.** `sheet_column_for(media_type, key)` is what names an entry
response's attribute: the legacy sheet header from `LEGACY_SHEET_COLUMN` when
one exists for that `(media_type, key)` pair, otherwise the key itself. `GET
/api/credits/{media_type}/{entry_id}`, by contrast, always keys its `tags`
map by the canonical field key (`field_spec.key`), with no substitution. Most
of the time these coincide, but `original_source` is the field where they
diverge: `movie.original_source` on the entry payload (no legacy
pair for `movie`, so the key is used verbatim) versus `tv_show.source_official`
and `cartoon.source_official` (their sheet header) — while
`GET /api/credits/tv-show/{id}` and `GET /api/credits/cartoon/{id}` both
report it as `original_source`. A page must read the right key for the
endpoint it calls: `original_source` is `undefined` on a TV show's or a
cartoon's entry payload. See
[data-model/virtual-fields.md](../data-model/virtual-fields.md#virtual-fields-on-media-entries) for the full
table.

The linkable `credit_refs`, `studio_refs` and `publisher_refs` beside these
strings are under [Studio](studio.md#credit_refs-and-studio_refs-on-every-media-payload).

There is deliberately no `cast_refs` alongside `credit_refs` on entry
payloads. Cast is fetched separately via `/api/casting/...` on the detail
page — `credit_refs` rides every list payload and carries its own
query-count guard test precisely because it does, but a cast list is long,
needed on exactly one page, and would make every library list pay for it.

---

## Casting — `/api/casting`

Read and wholesale-replace one media entry's cast (`character_casting` rows,
each with its `character_casting_voice` rows). Shaped after `/api/credits`,
but deliberately **not** folded into it: a credits payload is
`Dict[str, List[str]]`, bare names keyed by role, while a cast row names a
character, a list of seiyuu each with a remark, a role, a display position, a
photo and a remark — forcing that shape into `/api/credits` would break the
simpler contract for every other role, and it would pull character casting
into a role vocabulary (`credit_roles_for`) that only some media types have.
The castable types are `CASTING_MEDIA_TYPES`: anime, anime-movie, manga, book,
h-comic, hentai and game; voices are refused (422) on any but anime,
anime-movie, hentai and game (`VOICED_MEDIA_TYPES`). H-game is not cast.

| Method | Path                       | Auth   | Description                                                                    |
| ------ | -------------------------- | ------ | ------------------------------------------------------------------------------- |
| `GET`  | `/sources?franchise_id=&exclude=` | `manage.catalog` | What the cast editor can import a cast from: `{sources: [{media_type, entry_id, public_id, display_name, cast_count}]}`, every entry of `franchise_id`, of any castable type, that has at least one casting and that the caller can see (`filter_visible_pairs`), newest-created first. `exclude` leaves out the entry being edited. Keyed on the franchise rather than an entry because the Add form has a franchise before its entry exists. |
| `POST` | `/mal` | `manage.catalog` | Builds a cast from MyAnimeList, for the cast editor to append. **Writes nothing.** Body: `{media_type, mal_link, character_ids, main_only}`, where `mal_link` is the entry's own MAL page: `/anime/<id>` for anime, anime-movie and hentai (Tenrai `GET /anime/{id}/characters`), `/manga/<id>` for manga, book and h-comic (`GET /manga/{id}/characters`). A game is a **422**: it is a cast type with voices, but MAL has no game records. Returns `{cast, new_characters, new_people, warnings}`: `cast` rows have the shape of `GET /{media_type}/{entry_id}` rows (no casting photo, credited name or remark), in MAL's order. `character_ids` (optional, default `[]`) is every character the editor's form holds. `main_only` (optional, default `false`) keeps only the characters MAL calls Main. A character is matched by `character.mal_id` among the characters the caller can see, never by name across the database; failing that, by name (`normalize_name`, any name column, either name order) among the visible `character_ids` characters that have no `mal_id` - exactly one match is reused, two or more drop the row with a `warnings` entry. Any other character comes back as a row with `character_id: null` and `new_character: {key: "mal:<id>", name_en, mal_id, mal_link, photo_url}`, counted in `new_characters`. Only Japanese voice actors are taken: one matched by `person.mal_id`, then by name, who already holds the `seiyuu` role for `media_type` is that person; any other comes back as a voice with `person_id: null` and `new_person: {name, mal_id, mal_link}`, counted in `new_people`. A name that matches more than one person is a `warnings` entry and is skipped. A matched seiyuu rated above the caller's access mode is left out of `cast`. Manga, book and h-comic rows carry no voices. The marked characters and people are created by the cast's save, not here. 422 for an unknown `media_type` or a link of the wrong kind; 502 when Tenrai answers with no cast. Keyed on the link rather than an entry, like `/sources`, so Add can use it. See [systems/credits-and-tags.md](../systems/credits-and-tags.md). |
| `GET`  | `/{media_type}/{entry_id}` | Public | The entry's cast, ordered by `position`. A voice by a person rated above the viewer's access mode ([content rating](person.md#content-rating)) is left out; its row stays. 400 for an unknown `media_type`; missing **or hidden** entry → 404 (`entry_visible`), exactly as `/api/credits` behaves. |
| `POST` | `/originals` | `manage.catalog` | What each cast row would sync to, for the cast editor's **Sync from original** buttons. Body: `{media_type, entry_id?, rows: [{character_id, identity_id?}]}`; returns `{originals: [{character_id, identity_id, role, voices: [{person_id, person_public_id, person_name, remark}], fallback_photo_file, fallback_photo_focus}]}` in the rows' order. A row's original is the identity it names, else the character: `role` is the character's (an identity has none), and the fallback pair is the picture the synced row - its own photo cleared - falls back to (the identity's, else the character's), for the editor to show, never to save. There is no row-level `remark`: a remark travels from cast row to original only, never back. `voices` are the voice list used most often across the same character and identity's cast rows on **other** entries the caller can see (`filter_visible_pairs`), ties to the oldest row, less any seiyuu rated above the caller's access mode; `entry_id` is left out so the entry being edited never votes, and a non-voiced `media_type` gets `[]`. Read-only - the editor's `PUT` saves. 422 for a `media_type` outside the casting types. |
| `PUT`  | `/{media_type}/{entry_id}` | Admin  | Replaces the whole cast in the submitted order. A stored voice by a person rated above the editor's access mode is kept on the row for the same character and identity, at its stored voice position; a row the editor removes takes its voices with it. Body: `{cast: [{character_id, identity_id?, voices?: [{person_id, remark?}], role?, position?, photo_file?, photo_focus?, credited_name?, remark?}]}`. `voices` are the row's seiyuu in display order (default `[]`); a voice `remark` says which voice it is (`child`, `ep 13-`). `photo_focus` is the cast photo's focal point (`"X% Y%"`, optionally zoomed (`"X% Y% 1.5"`) or fitted (`"X% Y% fit"`), 422 otherwise, `""` stored as null). `position` defaults to list index when omitted. `role` is optional: null, `""` and whitespace all store no role. `credited_name` (the name the character goes by in this entry) is trimmed, and null, `""` and whitespace store none. Every character in the cast whose own `role` is null then takes the highest-ranked role its castings carry (see `character.role` above). Rejects (422), in Python, voices on a media type outside `anime`/`anime-movie`/`hentai`, the same `person_id` twice within one row's voices, an unknown `character_id` or `person_id`, an unknown `identity_id`, an `identity_id` that belongs to another character, the same `(character_id, identity_id)` twice in one payload, or a non-blank `role` outside `CHARACTER_ROLES` — before a row ever reaches `ck_casting_voice_scope` or `uq_casting_voice` in the database. Nothing is created before the save (P2): a row may name `new_character` (`{key?, name_en?, name_cn?, name_jp?, name_alt?, display_name_field?, gender?, remark?, mal_id?, mal_link?, photo_url?}` - rows sharing a `key` share the one character) instead of `character_id`, `new_identity` (its names, or `same_as_character: true`) instead of `identity_id`, and a voice may name `new_person` (`{name, mal_id?, mal_link?}`) instead of `person_id`. The save creates them first: a new character's `mal_id` is derived from its link and a MAL portrait is fetched after the response; a new seiyuu is the person already answering to the name, else a new one, and takes the `seiyuu` role for `media_type`. A media entry's Add and Modify carry the same `cast` in their own request. |

`identity_id` is null for the character's main identity. The main identity
and each of the character's other identities may each have one row in an entry,
so one character may appear several times in a cast, each row with its own
role, photo, credited name, remark and seiyuu.

A character may have several seiyuu in one entry, and one seiyuu may voice
several characters: that is one `person_id` in several rows' `voices`, which
is allowed.

Each cast row in the response carries `character_name` (resolved
`display_name`) and `identity_id` / `identity_name` / `identity_public_id`
(null for the main identity; the last is what the cast slip links the
identity's page by) alongside the raw ids, `voices` — `[{person_id,
person_public_id, person_name, remark}]` in voice order, empty on an unvoiced
row or type — and three photo pairs. `photo_file` / `photo_focus` are the
row's **own** values, null when it has none: that is what the cast editor loads
and sends back, so a save never freezes a resolved picture into the row.
`display_photo_file` / `display_photo_focus` are the resolved pair readers
show — the casting's own value if set, otherwise the row's identity's
`photo_file` when it names an identity with one, otherwise the character's
canonical `photo_file` — so every reader gets the same answer without
repeating the fallback. The focus is the focus of whichever photo won.
`credited_name` is the name the character goes by in this entry, null when
the entry gives it none; the cast slip shows it as the row's name, with
`identity_name` (else `character_name`) beneath it.
`fallback_photo_file` / `fallback_photo_focus` are what the row shows when it
has no photo of its own - the identity's, else the character's - whether or
not it has one: the cast editor draws it, dimmed, in an empty photo cell. Both
read-only pairs are dropped on the way back in.

---
