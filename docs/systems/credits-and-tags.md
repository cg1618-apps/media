# Credits and tags (people, studios, vocabulary links)

Last verified: 2026-12-25

Rules: [R11](../business-logic/R11-people-characters-credits.md), [R8](../business-logic/R08-fixed-choices-and-options.md).

## Pages

| Page | Holds |
|---|---|
| [Credit roles and tag fields](credits-and-tags/vocabulary.md) | `credit_roles.py` |
| [Moving a tag value](credits-and-tags/moving-values.md) | a value and its media entries go to another category |
| [Characters and casting](credits-and-tags/characters.md) | castings, character tags, identities, a row and its original |
| [MAL: a character's link and a cast import](credits-and-tags/mal-import.md) | how a cast is imported |
| [Entity remarks, photos and logos](credits-and-tags/images-and-remarks.md) | the fallback photo and logo |

## What this is for

A credit or a tag is a **row**, never a comma-joined string in a column. The
alternative — `anime.studio = "MAPPA, Studio 4°C"` — makes two spellings of one
studio into two studios, makes renaming an edit of every row, and gives a
studio nowhere to hold a profile.

The entity tables (`person`, `person_role`, `studio`, `publisher`,
`publisher_scope`) and two link tables (`media_credit`, `media_tag`, both
addressing an entry through a real `media_id` foreign key) hold it, while every
public page, the Add/Modify forms and the Google Sheets tabs read the **same
legacy column names** — so `studio` is still a header and still a field on a
form.

Related: [options.md](../options.md) (the Tier 2 `system_option` vocabulary
`media_tag` points at), [data-model.md](../data-model.md),
[google-sheets.md](../external-sources/google-sheets.md) (Backup/Pull carry the links),
[authorization.md](../authorization.md) (credit counts are viewer-filtered).

## Tables

The columns, constraints and keys of `person`, `person_role`,
`person_membership`, `studio`, `publisher`, `publisher_scope`, `media_credit`,
`media_tag` and the character tables are in
[data-model/people.md](../data-model/people.md).

**Names are not unique.** Two people, studios or publishers may hold the same
four names; no database rule refuses them. The `resolve_*` helpers - what a
media entry's credit fields, a cast's new seiyuu, Fill and Pull go through -
find the existing row first (`_find_by_name`) and stop with
`AmbiguousNameError` when several match, so they do not mint a second row for
a known name; on a route it is a 422 naming the typed name and every record it
matches (the handler in `app/main.py`), and nothing is written. The Add
routes `POST /api/person`, `/api/studio` and `/api/publisher` are stricter: a
first name a record of that kind already answers to is refused with a 422
naming it (`refuse_known_name`, `app/routers/_entity_save.py`); Find Duplicates lists a pair that exists anyway and Merge joins
it. Pull pairs a sheet person, studio or publisher with one local row of the
same names (`_match_name_twin`,
[external-sources/google-sheets/pull.md](../external-sources/google-sheets/pull.md#pull-restore-from-google-sheets)).

**Deleting a media entry** needs no cleanup call: the credit and tag rows
cascade from its `media` row.

## Name matching: `app/utils/name_normalize.py`

`name_slot_for(name, role=, scope=, book_type=None)` decides **which** of a
person's four name columns an automatically created name lands in - the rule
is [R11](../business-logic/R11-people-characters-credits.md#names-given-to-a-person-studio-or-publisher-created-from-a-credit).

- It lives in one place because every writer mints people with it: Fill, Pull,
  a media entry's credit field, and `POST /api/person/` for one unslotted
  `name`.
- The book type comes from the book's stored `type` (`book_type_of`), read
  after the book is saved; `POST /api/person/` takes a `book_type`.
- It never returns `"alt"` — that slot means "a name that is none of these
  three", which only a human can assert.
- Resolution and display do not depend on the choice, so only the label is at
  stake: `_find_by_name` matches on all four columns and `display_name` falls
  back through all four.

`name_alt` is a comma-separated list, and `_find_by_name` matches each of its
fragments as a name of its own, never the whole value (`names_of`).

`normalize_name(raw)` = NFKC fold (full-width Latin → half-width), strip **all**
whitespace, `casefold()`. It is a comparison key only — the original spelling is
what gets stored. `split_names(raw)` splits a comma-joined cell, drops empty
fragments and de-duplicates on the normalized key, keeping the first spelling.

## Service layer: `app/services/domain/credits.py`

Every writer goes through this module — `/api/credits`, a media entry's
save, Fill/Pull, Sheets restore — so a Tenrai name and a hand-typed name land on the same row.

| Function | What it does |
|---|---|
| `find_person` / `find_studio` / `find_publisher` | Matches `normalize_name` against all four names; returns the row or None, and raises `AmbiguousNameError` when several rows match. A Python-side scan, because the fold is not expressible in portable SQL and the tables are small. |
| `resolve_person(db, name, role=, scope=, book_type=None)` | Find-or-create, then ensure the `(role, scope)` `person_role` row exists. A new person's name goes into the column `name_slot_for` picks. |
| `resolve_studio(db, name)` | Find-or-create. |
| `resolve_publisher(db, name, *, scope=None)` | Find-or-create, under `name_en` when new, and — when a scope is given — make sure the publisher holds a `publisher_scope` row for that media type. Additive, never subtractive, like `resolve_person`: safe precisely because zero scope rows means "offered nowhere". |
| `resolve_option(db, category, value, scope=None)` | Find-or-create the `system_option`; adds a scope row only when `scope` is passed explicitly (backfill seeding, admin edits) — never derived from the caller's media type. |
| `replace_credits(db, media_type, media_id, role, names)` | Whole-set replace for one role, preserving order in `position`. The person role is scoped to the entry's own media type. |
| `replace_tags(...)` | Whole-set replace for one field. Never auto-scopes the option ([below](#what-replace_tags-does-beyond-replacing)). |
| `credit_names` / `tag_values` | One entry, one role/field, stored order. |
| `link_values_for_entries(db, media_type, ids)` | Batch read: `{entry_id: {key: [names]}}` in a **fixed five queries** regardless of entry count (the N+1 avoider). |
| `credit_usage(db, viewer)` | Per media type, how many visible entries use each studio, publisher, person (per role) and vocabulary value, keyed by `system_id` — the Add/Modify suggestion order, served by `GET /api/credits/usage` ([api/credits-and-casting.md](../api/credits-and-casting.md#credits--apicredits)). |
| `legacy_link_fields(media_type)` | `(payload_attr, "credit"/"tag", key)` triples using the legacy names. |
| `attach_link_fields(db, media_type, entries)` | Sets the legacy-named, comma-joined attributes (`studio`, `director`, `music`, …) and the linkable refs on entries in place ([below](#what-attach_link_fields-sets)). |
| `sheet_link_headers(media_type)` / `sheet_link_values` / `sheet_link_rows` | Sheets export: headers via `sheet_column_for`, appended at the **end** of each entry tab (restore matches by header name, not position). `sheet_link_rows` is the batched form Backup uses. |
| `names_from_sheet_value` | The names in one credit or tag cell, a JSON list or comma-joined (`names_from_cell`), for Pull. |
| `backfill_credits(db)` | One-time, idempotent migration body over `BACKFILL_MAP` (26 legacy columns) ([below](#the-backfill)). |
| `verify_backfill_lossless(db)` | Compares legacy raw columns (via `information_schema`, not the ORM) against link tables as normalized sets; only names *missing* on the link side count as mismatches. |

### What `replace_tags` does beyond replacing

- It deliberately does **not** auto-scope the option to the media type: doing
  so silently narrows an unscoped "Disney+" to TV-only after one TV use.
- On `game_platform` alone it first adds each console's family and moves the
  families ahead of the consoles (`with_platform_families`), so `Switch` is
  stored as `Nintendo, Switch`
  ([options/game-platforms.md](../options/game-platforms.md#game-platform-families-and-consoles)).
- It keeps `media_tag.alias_id` on every option the field already held, and
  takes an `alias_ids` map for the options it adds - the alias tagger's
  provenance ([aliases.md](aliases.md#provenance)).

### What `attach_link_fields` sets

Beside the comma-joined strings, three linkable shapes, all out of the same
batched fetch, so they cost no extra query:

- `credit_refs` - `{role: [{system_id, display_name, label}]}`, every type;
- `studio_refs` - every type with a `studio` role;
- `publisher_refs` - every type whose `credit_roles_for` includes `publisher`,
  derived, not hand-listed.

It is called on detail and on list, so public pages keep reading one response.
These live on `*Response` schemas only, never on Create/Update bases: a write
naming them is rejected, not silently stored.

### The backfill

`backfill_credits` reads each legacy column through `information_schema` + raw
SQL, not the ORM: the models no longer define these columns, so an attribute
read makes the whole backfill a silent no-op. It reports counts and an
`unplaced` list rather than guessing, then runs `extract_system_options`.
`manga.anime_studio` is deliberately excluded (it names the adaptation's studio
— belongs in relations).

### `extract_system_options` (`app/services/domain/options_extraction.py`)

Purely additive reconcile: for every `media_tag` whose field is in `TAG_FIELDS`,
ensure a `system_option_scope (option_id, media_type)` row exists. Never removes
a scope, and never gives an unscoped option its first one - no rows means
offered on every type, so that row would narrow it. Reads existing pairs once into a set — reading them through a
relationship collection instead goes stale mid-run, adds duplicates and 500s
the first Calculate after a restore. Called by the backfill and by Calculate
All.

## Endpoints

The routes are in [api.md](../api.md): [Person](../api/person.md#person--apiperson),
[Studio](../api/studio.md#studio--apistudio),
[Publisher](../api/publisher.md#publisher--apipublisher),
[Credits](../api/credits-and-casting.md#credits--apicredits),
[Character](../api/characters.md#character--apicharacter),
[Character Identity](../api/characters.md#character-identity--apicharacter-identity) and
[Casting](../api/credits-and-casting.md#casting--apicasting).

## Duplicate entity check

`find_duplicate_entities` (`app/services/domain/checking.py`) is part of
`find_all_duplicates` under the `"entities"` key. It clusters people,
studios and publishers (each table separately) by union-find over the normalized keys of all
four name columns, since `_find_by_name` matches on any of them - `name_alt`
split into its comma-separated fragments, so two rows sharing one fragment are
flagged.
The fix it points at is the merge endpoint, never delete.

## Where credits are written

- **Add / Modify forms.** The media entry's one request carries the form's
  `credits` and `tags`, written inside its commit, after the media entry:
  - a typed vocabulary value the category lacks is created, scoped to the type
    (a common option to its category's types, a platform value unscoped), and
    one scoped to other types only is widened to this one
    (`add_new_tag_values`);
  - each typed person, studio or publisher is found or created through
    `resolve_*` with the field's role and the media type as scope. A typed name
    several records answer to is a 422 naming the clash, and nothing in the
    save is written.
- **Fill** (`app/services/domain/autofill.py`) writes a role only while it has
  no credits, and reports a name it skips as a warning:
  - movie director from TMDB;
  - comic writer, artist and publisher from Comic Vine, and book author from
    Open Library, through `fill_credits_by_name`: a name several rows answer to
    is skipped and the others are credited, and a person found who held the
    role in no scope is given it and named in a warning;
  - anime and anime-movie studios, and manga and book authors and illustrators,
    from MAL through Tenrai (`fill_mal_credits`, matched by MAL id then by
    name; a name not matched is held for review);
  - an h-game's studio from DLsite, by name;
  - a game's and an h-game's developers and publishers from IGDB
    (`fill_igdb_company_credits`,
    [external-sources/igdb.md](../external-sources/igdb.md#companies)).
- **Alias tagging** (`app/services/domain/aliases.py`): the genres, themes,
  modes and platforms MAL, TMDB and IGDB return, and what the Alias Review page
  maps and blocks ([aliases.md](aliases.md)).
- **Pull** (`app/services/pipelines/pull.py`) pops the legacy headers from the
  parsed row and applies them via `replace_credits` / `replace_tags` after the
  entry row is upserted. **Backup** appends `sheet_link_headers` +
  `sheet_link_rows` to every entry tab.
- **Sheets tabs** (`app/services/pipelines/tabs.py`): `Person`, `Person Role`,
  `Studio`, `Publisher` and `Publisher Scope` restore **before** any media tab
  so credits can resolve against them. The two scope tabs matter beyond
  ordering: `replace_credits` re-adds a scope additively for every credited
  entity, so only an entity credited **nowhere** — `bilibili`, `Crunchyroll` —
  and a scope set ahead of its first credit depend on the tab surviving the
  round trip. Zero rows means offered nowhere, so losing them hides the entity
  in every picker.

## Admin UI

The System Options sub-tabs, the Entity tabs (Person, Studio, Publisher with
`PublisherScopePills`) and the credit pickers are in
[frontend/admin-pages.md](../frontend/admin-pages.md); the linked credit
rows (`PersonLinks.jsx`, `StudioLinks.jsx`) are in
[frontend/components.md](../frontend/components.md).

## Migrations

The revision-by-revision account of how these tables were built lives in
[notes/migrations-history.md](../notes/migrations-history.md); `alembic
history` is the authoritative chain.

## Tests

Credits, names and vocabulary: `tests/unit/test_credit_roles.py`,
`test_name_normalize.py`, `test_person_name_slots.py`;
`tests/api/test_credits_service.py`, `test_credits_sheets.py`,
`test_credits_router.py`, `test_fill_credit_resolution.py`,
`test_movie_autofill_credits.py`, `test_options_extraction.py`,
`test_options_router.py`, `test_media_credit_model.py`,
`test_person_model.py`, `test_studio_model.py`,
`test_person_studio_uniqueness.py`, `test_person_router.py`,
`test_person_entries.py`, `test_studio_router.py`, `test_field_gating.py`,
and `test_entry_link_fields.py`, which holds the query-count guard on
`credit_refs`. Frontend: `src/lib/naming.test.js`,
`src/components/forms/PersonSubTabBar.test.jsx`,
`src/pages/library/PersonLibrary.test.jsx`.

Characters and casting, all under `tests/api/`:

- `test_character_model.py` asserts that no unique constraint rejects two
  same-named characters, so a future "fix" fails loudly
  ([why](../notes/decisions/2026-09-05-casting-is-the-only-cast-record.md));
  `test_character_router.py` is the API-level half (two `POST`s of one name
  create two characters), plus merge and the `?castings=N` 409 guard.
- `test_character_casting_model.py` and `test_casting_voices.py`: the casting
  and voice constraints, several seiyuu per row, and that deleting a seiyuu
  keeps the casting
  ([why](../notes/decisions/2026-10-01-casting-voices-child-table.md)).
- `test_casting_router.py`: the wholesale replace, visibility, the optional
  cast role and the role fill. `test_casting_credited_name.py`: a row's
  credited name through save, Backup and Pull, Calculate, merge and fold.
- `test_character_tags.py`, `test_character_mal.py` (the MAL link and the cast
  import), `test_character_person_patch.py`, and `test_entity_photos.py`
  ([Photo fallback](credits-and-tags/images-and-remarks.md#photo-fallback)).
- The round trips and the restore order are in `test_credits_sheets.py`; the
  person behaviours that read voices are in `test_person_router.py` and
  `test_person_entries.py`.

`tests/unit/test_entity_vocab.py` covers the gender and role vocabularies.
Frontend: `src/components/forms/CastEditor.test.jsx`,
`src/components/info/CastSection.test.jsx`,
`src/pages/library/CharacterLibrary.test.jsx` and
`src/pages/detail/Character.test.jsx`.
