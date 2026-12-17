# Credits and tags (people, studios, vocabulary links)

Last verified: 2026-12-16

Rules: [R11](../business-logic/R11-people-characters-credits.md), [R8](../business-logic/R08-fixed-choices-and-options.md).

## Pages

| Page | Holds |
|---|---|
| [Credit roles and tag fields](credits-and-tags/vocabulary.md) | `credit_roles.py` |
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

**Deleting a media entry.** `media_credit.media_id` and `media_tag.media_id`
are foreign keys to `media.system_id` with `ON DELETE CASCADE`, so no cleanup
call is needed. The factory's delete endpoint (`app/routers/_factory.py`)
deletes the detail row; that table's `AFTER DELETE` trigger
(`app/models/media_sync.py`) deletes its `media` row, and the credit and tag
rows cascade from it.

## Name matching: `app/utils/name_normalize.py`

`name_slot_for(name, role=, scope=, book_type=None)` decides **which** of a
person's four name columns an automatically created name lands in - the rule
is [R11](../business-logic/R11-people-characters-credits.md#names-given-to-a-person-studio-or-publisher-created-from-a-credit). The
book type reaches it from every writer that creates an author:
`replace_credits`, `fill_credits_by_name` and the MAL names not matched
review's Create (`mal_unmatched.create_from`) read the
book's stored `type` (`book_type_of` — each runs after the book is saved,
a book's own save included, which writes its credits after the book), and
`POST /api/person/` takes a `book_type` beside one unslotted `name`. It never returns `"alt"` — that slot means "a name
that is none of these three", which only a human can assert. The rule lives in
one place because `resolve_person` mints a person whenever Fill/Pull, the
Sheets restore or a media entry's credit field names somebody unknown, and
`POST /api/person/` places an unslotted name with it too. Resolution and display do not depend on the
choice — `_find_by_name` matches on all four columns and `display_name` falls
back through all four — so only the label is at stake. `name_alt` is a
comma-separated list, and `_find_by_name` matches each of its fragments as a
name of its own, never the whole value (`names_of`, see
[R11](../business-logic/R11-people-characters-credits.md#credits-each-entry-type-takes-and-how-credited-names-are-matched)).

`normalize_name(raw)` = NFKC fold (full-width Latin → half-width), strip **all**
whitespace, `casefold()`. It is a comparison key only — the original spelling is
what gets stored. `split_names(raw)` splits a comma-joined cell, drops empty
fragments and de-duplicates on the normalized key, keeping the first spelling.

## Service layer: `app/services/domain/credits.py`

Every writer goes through this module — `/api/credits`, a media entry's
save, Fill/Pull, Sheets restore — so a Tenrai name and a hand-typed name land on the same row.

| Function | What it does |
|---|---|
| `find_person` / `find_studio` / `find_publisher` | Linear scan matching `normalize_name` against any of the model's `_name_fields` — all four names, for a person as for a studio or a publisher; returns the row or None, and raises `AmbiguousNameError` when several rows match. Python-side because the fold is not expressible in portable SQL and the tables are small. |
| `resolve_person(db, name, role=, scope=, book_type=None)` | Find-or-create, then ensure the `(role, scope)` `person_role` row exists. A newly created person's name goes into the column `name_slot_for` picks, not a fixed one; `book_type` is the credited book's type, for an author. |
| `resolve_studio(db, name)` | Find-or-create. |
| `resolve_publisher(db, name, *, scope=None)` | Find-or-create, under `name_en` when new, and — when a scope is given — make sure the publisher holds a `publisher_scope` row for that media type. Additive, never subtractive, exactly like `resolve_person`: crediting a publisher on a manga can only widen where it is offered. Safe precisely because zero scope rows means "offered nowhere". `replace_credits` dispatches to it by name rather than through `_RESOLVERS`, since it takes a scope and `resolve_studio` does not. |
| `resolve_option(db, category, value, scope=None)` | Find-or-create the `system_option`; adds a scope row only when `scope` is passed explicitly (backfill seeding, admin edits) — never derived from the caller's media type. |
| `replace_credits(db, media_type, media_id, role, names)` | Whole-set replace for one role, preserving order in `position`. The person role is scoped to the entry's own media type. Dispatches on `spec.target` through `_RESOLVERS` / `_TARGET_COLUMNS` — three explicit entries, no `else` meaning person. |
| `replace_tags(...)` | Whole-set replace for one field. Deliberately does **not** auto-scope the option to the media type: doing so once silently narrowed an unscoped "Disney+" to TV-only after one TV use. On `game_platform` alone it first adds each console's family and moves the families ahead of the consoles (`with_platform_families`), so `Switch` is stored as `Nintendo, Switch` - see [options/game-platforms.md](../options/game-platforms.md#game-platform-families-and-consoles). Keeps `media_tag.alias_id` on every option the field already held, and takes an `alias_ids` map for the options it adds - the alias tagger's provenance ([aliases.md](aliases.md#provenance)). |
| `credit_names` / `tag_values` | One entry, one role/field, stored order. |
| `link_values_for_entries(db, media_type, ids)` | Batch read: `{entry_id: {key: [names]}}` in a **fixed five queries** regardless of entry count (the N+1 avoider). |
| `credit_usage(db, viewer)` | Per media type, how many visible entries use each studio, publisher, person (per role) and vocabulary value, keyed by `system_id` — the Add/Modify suggestion order. Two `GROUP BY` queries (`media_credit`, `media_tag`) plus the hidden-label lookup; label-hidden entries and types the viewer lacks are not counted. Served by `GET /api/credits/usage` ([api/credits-and-casting.md](../api/credits-and-casting.md#credits--apicredits)). |
| `legacy_link_fields(media_type)` | `(payload_attr, "credit"/"tag", key)` triples using the legacy names. |
| `attach_link_fields(db, media_type, entries)` | Sets the legacy-named, comma-joined attributes (`studio`, `director`, `music`, `distributor_tw`, `era` …) on ORM entries in place, like `attach_plan_flag`, plus the three linkable shapes: `credit_refs` (`{role: [{system_id, display_name, label}]}`, every type), `studio_refs` (every type with a `studio` role: anime, anime-movie, game, h-game, hentai) and `publisher_refs` (any media type whose `credit_roles_for` includes `publisher` — derived, not hand-listed). Both come out of the same batched fetch, so they cost no extra query. Called from `_factory.py` on detail (one entry) and list (many) so public pages keep reading one response. These live on `*Response` schemas only, never on Create/Update bases — a write naming them is rejected, not silently stored. |
| `sheet_link_headers(media_type)` / `sheet_link_values` / `sheet_link_rows` | Sheets export: headers via `sheet_column_for`, appended at the **end** of each entry tab (restore matches by header name, not position). `sheet_link_rows` is the batched form Backup uses. |
| `names_from_sheet_value` | The names in one credit or tag cell, a JSON list or comma-joined (`names_from_cell`), for Pull. |
| `backfill_credits(db)` | One-time, idempotent migration body over `BACKFILL_MAP` (26 legacy columns). Reads each legacy column through `information_schema` + raw SQL, not the ORM — the models no longer define these columns, so an attribute read makes the whole backfill a silent no-op. Reports counts and an `unplaced` list rather than guessing; then runs `extract_system_options`. `manga.anime_studio` is deliberately excluded (it names the adaptation's studio — belongs in relations). |
| `verify_backfill_lossless(db)` | Compares legacy raw columns (via `information_schema`, not the ORM) against link tables as normalized sets; only names *missing* on the link side count as mismatches. |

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

| Writer | Path |
|---|---|
| Add / Modify forms | The media entry's one request carries the form's `credits` and `tags`; inside its commit, after the media entry, a typed vocabulary value the category lacks is created (scoped to the type, a common option to its category's types, a platform value unscoped) and one scoped to other types only is widened to this one (`add_new_tag_values`), and each typed person, studio or publisher is found or created through `resolve_*` with the field's role and the media type as scope. A game's developer and publisher are among them, as Anime's studio is. A typed name several records answer to is a 422 naming the clash, and nothing in the save is written. |
| Fill (autofill, `app/services/domain/autofill.py`) | Movie director from TMDB, comic writer/artist/publisher from Comic Vine, book author from Open Library — only when the role has no credits yet (`credit_names` empty). Comic Vine and Open Library go through `fill_credits_by_name`: a name several rows answer to is skipped with a warning and the others are credited, and a person found who held the role in no scope is given it and named in a warning. Anime and anime-movie studios, and manga and book authors and illustrators, from MAL through Tenrai (`fill_mal_credits`, matched by MAL id then by name; a name not matched is held for review). An h-game's studio from DLsite, by name, only while it has none. A game's and an h-game's developers and publishers from IGDB (`fill_igdb_company_credits`): an empty role is written, each company found by IGDB id, then by name, and created when none matches; a role with credits keeps them, its companies IGDB names only given IGDB's id. A name several companies answer to, or an id another company holds, is skipped with a warning - see [external-sources/igdb.md](../external-sources/igdb.md#companies). |
| Pull (`app/services/pipelines/pull.py`) | Legacy headers are popped from the parsed row into `pending_credits` / `pending_tags` and applied via `replace_credits` / `replace_tags` after the entry row is upserted. |
| Alias tagging (`app/services/domain/aliases.py`) | The genres, themes, modes and platforms MAL, TMDB and IGDB return, resolved through `system_option_alias` for the entry's type and added by `add_alias_tags` with the alias recorded in `media_tag.alias_id` - by Fill and Replace alike, only on an entry whose tag fields are all empty; the Alias Review page's Map and New option tag the recorded entries beside what they hold, and Block removes the tags its aliases gave. See [aliases.md](aliases.md). |
| Backup (`app/services/pipelines/backup.py`) | Appends `sheet_link_headers` + `sheet_link_rows` to every entry tab. |
| Sheets tabs (`app/services/pipelines/tabs.py`) | Dedicated `Person`, `Person Role`, `Studio`, `Publisher` and `Publisher Scope` tabs restored **before** any media tab so credits can resolve against them. The two scope tabs matter beyond ordering: `replace_credits` re-adds a scope additively for every credited entity, so only an entity credited **nowhere** — `bilibili`, `Crunchyroll` — and a scope set ahead of its first credit depend on the tab surviving the round trip. Zero rows means offered nowhere, so losing them hides the entity in every picker. |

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

`tests/unit/test_credit_roles.py`, `test_name_normalize.py`;
`tests/api/test_credits_service.py`, `test_credits_sheets.py`,
`test_fill_credit_resolution.py`, `test_movie_autofill_credits.py`,
`test_options_extraction.py`, `test_media_credit_model.py`,
`test_person_model.py`, `test_studio_model.py`,
`test_person_studio_uniqueness.py`; `tests/api/test_credits_router.py`,
`test_person_router.py`, `test_person_entries.py`, `test_studio_router.py`,
`test_options_router.py`, `test_entry_link_fields.py` (including the
query-count guard on `credit_refs`), `test_field_gating.py`;
`tests/unit/test_person_name_slots.py`;
`src/lib/naming.test.js`, `src/components/forms/PersonSubTabBar.test.jsx`,
`src/pages/library/PersonLibrary.test.jsx`.

Character and casting: `tests/api/test_character_model.py`
(`ck_character_has_a_name`, the `display_name` fallback chain, and that no
unique constraint rejects two same-named characters ([character names are not unique](../notes/decisions/2026-09-05-casting-is-the-only-cast-record.md)), asserted so
a future "fix" fails loudly), `test_character_casting_model.py`
(`uq_character_casting`, `ck_casting_voice_scope` rejecting a seiyuu on a
manga casting, deleting the seiyuu keeping the casting and deleting the
character removing it — [deleting a seiyuu keeps the casting](../notes/decisions/2026-10-01-casting-voices-child-table.md)), `test_casting_voices.py` (several seiyuu
on one character in order, one seiyuu on several characters, a person twice
on one row as a 422, a repeated `PUT` replacing the voices, `/entries`
listing every seiyuu, the composite FK refusing a voice that disagrees with
its casting, `ck_casting_voice_scope` on the voice table, and both merges
moving or folding voices), `test_character_router.py` (two `POST`s of the
same name create **two** characters — the API-level half of the same decision —
plus merge and the `?castings=N` 409 guard), `test_casting_router.py`
(GET/PUT wholesale replace, visibility), `test_casting_credited_name.py`
(a cast row's credited name through the cast save - trimmed, blank as none -
the entry cast, the character's and the identity's appearances, Backup and
Pull, Calculate, a character merge and an identity fold; MAL import leaving it
alone is in `test_character_mal.py`), and the round-trip and ordering
assertions in `test_credits_sheets.py`
(`test_every_character_tab_is_registered`,
`test_character_restores_before_every_media_tab`,
`test_character_round_trips_through_the_sheet`,
`test_casting_round_trips_through_the_sheet`,
`test_a_casting_voice_round_trips_through_the_sheet`). Character tags:
`tests/api/test_character_tags.py` (both categories served and kept out of
`TAG_FIELDS`; `POST`, `PUT` replace-or-unchanged, `PATCH` writing a list and
refusing a non-list; trimming, blanks and case-folded duplicates; an existing
value reused by normalized name and a missing one created; the list in a fixed
number of queries; character and option deletes cascading; the merge union; a
characters-only value visible to a guest; and the Character tab's Backup
headers, Pull round trip, empty-cell clear and absent-column no-op). The person behaviours
that read voices are regression-tested in `test_person_router.py`
(`test_credit_count_includes_castings`,
`test_person_delete_guard_counts_castings`) and `test_person_entries.py`
(`test_a_seiyuus_entries_come_from_castings`,
`test_a_seiyuu_cast_only_on_a_hidden_entry_is_404`). The MAL link and the cast
import: `tests/api/test_character_mal.py` (the id from a link, both mappers,
Japanese voices only, the Sheet columns, the fill on `POST` and `PUT`, `PATCH`
deriving without fetching, an import writing nothing - marking new what is
missing and reusing what is not -, a main-only import returning no side
cast, a manga cast without voices, the
422 and 502, and a guest refused). Frontend:
`frontend/src/components/forms/CastEditor.test.jsx` (the seiyuu column absent
on manga/book, a second seiyuu with its own remark, a blank seiyuu line
that adds no voice, and Import from MAL: offered only with a MAL link,
reporting what the save will create, showing the server's refusal, and the main-cast
button sending `main_only`), `src/components/info/CastSection.test.jsx` (the
Main / Core / full-cast collapse, and every seiyuu of a row with its remark),
`src/pages/library/CharacterLibrary.test.jsx`,
`src/pages/detail/Character.test.jsx`, and the `role="seiyuu"` cases in
`PersonLibrary.test.jsx`.

Vocabularies, PATCH and the photo fallback:
`tests/unit/test_entity_vocab.py` (the write schemas refuse a gender outside
its vocabulary — a person a character-only one — and carry no rating, `""` is null, and a Pull folds old free
text),
`tests/api/test_character_person_patch.py` (PATCH on both,
the at-least-one-name rule, server columns, non-admins refused, and the
fallback-must-be-linked check on `PUT`, `PATCH` and `POST`),
`test_entity_photos.py` ([Photo fallback](credits-and-tags/images-and-remarks.md#photo-fallback)), and in
`test_casting_router.py` the optional cast role (blank or null stores no role;
an unknown role is still a 422) and the role fill (a cast save fills a
role-less character, never overwrites a held role, and Calculate takes the
highest-ranked casting role). `character.role` is covered by the same
unit file (vocabulary, blank as null, Sheets restore) and by
`test_character_person_patch.py` (POST / PUT / PATCH, and that setting it
leaves every casting's role alone).
