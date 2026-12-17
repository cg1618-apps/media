# API: checks

Last verified: 2026-12-16

Each check of the Control Center's Calculate & Fix block, under
`/api/data-control`, and each run that fixes what a check lists. The buttons
are in [P3](../business-logic/P3-control-center.md) and the rules in
[D2](../business-logic/D2-will-create-reviewable-results.md).
Calculate All, Calculate & Review and the cover runs are in
[API: calculate](calculate.md).

**What every `GET /check/…` shares.** It needs `manage.pipelines`, is
read-only, changes nothing and writes no log row. A record the caller's access
mode cannot see — a media entry of a gated type, a group whose label it hides,
and a row or pair naming either — is left out and not counted, so the answer
never says such a record exists. None is a Calculate All step. Media entry
rows carry `{system_id, public_id, media_type, name}`, `media_type` the
hyphenated owner type and `name` the display name.

**What every list-and-fix `POST /calculate/…` shares.** The body names the
rows (required), each is **checked again** and skipped when it no longer
qualifies, and the answer is `{status, message, …_count, skipped_count}`. Each
writes one `Calculate` row in the Data Control Log.

| Method   | Path                                 | Description                                                                                 |
| -------- | ------------------------------------ | ------------------------------------------------------------------------------------------- |
| `GET`    | `/check/uncast-characters`           | Every character with no casting, sorted by display name: `{status, count, characters: [{system_id, public_id, name, identity_count, identities, has_photo}]}`, `identities` the names of the identities that go with it, by display name. |
| `POST`   | `/calculate/remove-uncast-characters` | Body `{system_ids: uuid[]}` (required). Deletes each listed character still uncast, with its identities, image attachments and own downloaded portraits (each file kept while anything else uses it), and logs each to `deleted_record` as type `Character`; a character cast since the list was drawn is skipped. Returns `{status, message, removed_count, skipped_count}`; logged `Calculate` / `Remove Uncast Characters`. See [systems/credits-and-tags/mal-import.md](../systems/credits-and-tags/mal-import.md#mal-a-characters-link-and-a-cast-import). |
| `GET`    | `/check/orphan-seasonal-rows`        | Every seasonal row whose season no anime holds (any airing type; the anime's season year), with all four counts zero and no rating, newest season first: `{status, count, rows: [{user_id, username, seasonal}]}`. |
| `POST`   | `/calculate/remove-orphan-seasonal-rows` | Body `{rows: [{user_id, seasonal}]}` (required). Deletes each listed row that **still** qualifies; one an anime now holds, or with a count or a rating, is skipped. Returns `{status, message, removed_count, skipped_count}`; logged `Calculate` / `Remove Seasonal Rows No Anime Holds` with `rows_deleted`. |
| `GET` | `/check/free-games-with-list-price` | Free games with a list price ([D2](../business-logic/D2-will-create-reviewable-results.md#game-price-checks)). |
| `POST` | `/calculate/zero-free-games-list-price` | Body `{system_ids: uuid[]}` (required). |
| `GET` | `/check/bought-copies-without-list-price` | Bought copies whose game has no list price. |
| `GET`    | `/check/not-needed-note-sections`    | Every game and h-game section marked Not needed that still holds rows, counted over every row as Mark empty sections counts ([D2](../business-logic/D2-will-create-reviewable-results.md#not-needed-note-sections-with-rows)): `{status, count, rows: [{system_id, public_id, media_type, name, section, section_label, external, row_count}]}`, by name, then by the section's place on the page. |
| `POST`   | `/calculate/clear-note-section-marks` | Body `{rows: [{system_id, section}]}` (required). Clears the Not needed mark on each named section that **still** qualifies - a game, or an h-game the caller's mode can see, the section still marked and still holding rows; any other is skipped. Returns `{status, message, cleared_count, skipped_count}`; writes a `Clear Not Needed Marks` Data Control row with the count. |
| `GET`    | `/check/without-franchise`           | Every media entry, of all twelve types, and every series whose `franchise_id` is NULL ([D2](../business-logic/D2-will-create-reviewable-results.md#entries-and-series-without-a-franchise)). `{entry_count, series_count, entries: [{system_id, public_id, media_type, name}], series: [{system_id, public_id, name}]}`: media entries sorted by media type, then by name, `media_type` the hyphenated owner type and `name` the media entry's `media.display_name`; series sorted by name. `find_without_franchise` in `app/services/domain/structure_checks.py`. |
| `GET`    | `/check/franchises-without-type`     | Every franchise whose `franchise_type` is NULL or nothing but spaces and commas, by name: `{count, franchises: [{system_id, public_id, name}]}`. `find_franchises_without_type`. |
| `GET` | `/check/values-not-on-list` | Every stored fixed-choice value its list does not offer. |
| `GET`    | `/check/empty-groups`                | Every franchise and every series no media entry points at, by name: `{franchise_count, series_count, franchises: [{system_id, public_id, name}], series: [...]}`. `find_empty_groups`. |
| `GET`    | `/check/progress-above-total`        | Every list row, of every account, above the total it displays, by the rule an edit is refused by ([R7](../business-logic/R07-counts-and-totals.md#what-the-server-checks-on-counts-and-totals)): `{count, rows: [{username, system_id, public_id, media_type, name, field, label, value, total, total_label, message}]}`, one row per value above its total, sorted by account, media type and name. `find_progress_above_total` in `app/services/domain/count_checks.py`. |
| `GET` | `/check/book-totals` | Books whose unit rows disagree with their totals or their type ([D2](../business-logic/D2-will-create-reviewable-results.md#book-totals-and-unit-rows)). |
| `GET`    | `/check/order-steps-beyond-total`    | Every order step of an anime, TV show, cartoon or comic whose `ep_start` or `ep_end` passes its media entry's known total (`ep_total`, a comic's `issue_total`; an unknown total sets no limit): `{count, steps: [{step_id, order_public_id, order_name, system_id, public_id, media_type, name, ep_start, ep_end, total, unit}]}`, `unit` `episode` or `issue`, by order name and then the step's position. `find_order_steps_beyond_total` in `app/services/domain/order_checks.py`. |
| `GET` | `/check/without-known-total` | Every media entry with a progress counter and no known total. |
| `GET`    | `/check/companies-without-igdb-link` | Every studio and publisher credited on a Game or H-Game that has an `igdb_id`, where the company has none: `{count, companies: [{kind, system_id, public_id, name, entries: [{system_id, public_id, media_type, name}]}]}`, `kind` `studio` or `publisher`, studios first, then by name. `find_companies_without_igdb_link` in `app/services/domain/company_checks.py`. |
| `GET`    | `/check/mal-names-not-matched`       | Every MAL name a fill held instead of creating ([D2](../business-logic/D2-will-create-reviewable-results.md#mal-names-not-matched)): `{count, none_found: [row], several_found: [row]}`, row `{id, mal_name, mal_id, mal_link, role, role_label, target, media: {system_id, public_id, media_type, name}, candidates: [{system_id, public_id, name}]}`, `target` `studio` or `person`, by media entry then MAL name. `find_mal_names_not_matched` in `app/services/domain/mal_unmatched.py`. |
| `POST` | `/mal-names-not-matched/{id}/link` | Link the held name to a studio or person. Body `{target_id}`. |
| `POST`   | `/mal-names-not-matched/{id}/create` | Creates the studio or person as R11 names one, with MAL's id and link, adds it to the media entry's role beside the credits there, and drops the row; same response. 404 as above; 409 when a row already holds the MAL id. Logs nothing. |
| `GET`    | `/check/sequels-not-linked`          | In the franchises Seed Sequel Relations skips because a relation names one of their media entries, every neighbouring pair its rule finds with no relation of any kind between the two: `{count, rows: [{franchise: {system_id, public_id, name}, media_type, earlier, later}]}`, each media entry `{media_type, system_id, public_id, name}`. `find_sequels_not_linked` in `app/services/domain/relation_checks.py`. |
| `GET`    | `/check/relation-pair-rules`         | Every stored relation in a pair related more than once, and every DLC with a media entry that is not a Game or an H-Game: `{count, pairs: [{a, b, relations}], dlc: [relation]}`, a relation `{system_id, relation_type, label, from, to}`; `count` is the distinct relations listed. `find_relations_breaking_pair_rules` in `app/services/domain/relation_checks.py`. |
| `GET` | `/check/completeness?media_type=&tier=&page=` | Every media entry by its data completeness tier. |
| `GET`    | `/check/completeness/{media_type}/{entry_id}` | One row of that list, recomputed - what the Control Center asks for after a mark. An unknown type is **422**; a missing media entry, or one of a gated type the caller cannot see, is **404**. `entry_tier_row`. |
| `GET` | `/check/duplicates` | Every duplicate group, one key per check ([R2](../business-logic/R02-duplicates-and-uniqueness.md#what-counts-as-a-duplicate)). |
| `GET` | `/check/alone-groups` | Single-Entry Groups ([D2](../business-logic/D2-will-create-reviewable-results.md#single-entry-groups)). Returns `{franchise: [...], series: [...], collection: [...]}`. |
| `POST` | `/check/alone-groups/{kind}/{system_id}/reviewed` | Record the group's current lone member as reviewed. |
| `GET` | `/check/music` | Every anime whose music is waiting: a song list or a song on Need, Pending or No Full Version. |

**`GET /check/free-games-with-list-price`**

- Every game and h-game the **installation owner** holds a copy of with `acquisition = 'Free'`, whoever calls, whose list price (`price_original_us` / `_jp` / `_tw`) is not exactly 0 in all three regions — NULL counts as not 0.
- By name: `{status, count, owner_found, entries: [{system_id, public_id, media_type, name, price_original_us, price_original_jp, price_original_tw, storefronts}]}`, prices as decimal strings or `null`, `storefronts` the owner's Free copies' storefronts.
- With no installation owner `owner_found` is false and nothing is listed.
- Rules: [D2](../business-logic/D2-will-create-reviewable-results.md#game-price-checks).

**`POST /calculate/zero-free-games-list-price`**

- Sets all three `price_original_*` to 0 on each listed game or h-game that **still** qualifies for the check above - an h-game only for a caller whose mode can see the type; one that no longer does is skipped, and with no installation owner every one is.
- Returns `{status, message, updated_count, skipped_count}`; logged `Calculate` / `Zero Free Games' List Price`.

**`GET /check/bought-copies-without-list-price`**

- Every copy the **installation owner** holds with `acquisition = 'Bought'`, whoever calls, whose game or h-game has no list price in any region (all three `price_original_*` NULL or 0), one row per copy, by name: `{status, count, owner_found, copies: [{copy_id, system_id, public_id, media_type, name, storefront, copy_format, price_paid, price_currency}]}`, `price_paid` a decimal string or `null`.
- With no installation owner `owner_found` is false and nothing is listed.

**`GET /check/values-not-on-list`**

- Every stored fixed-choice value its list does not offer: `{count, rows: [{record, name, link_type, link_id, field, value, list}]}` - `record` says what holds it (`Media entry`, `List row (<username>)`, `Game copy`, `Book unit`, `Franchise`, `Character`, `Identity`, `Order step`, `Order follow (<username>)`, `Plan (...)`, `Note (<section>)`, `Note mark (...)`), `link_type` / `link_id` the Modify page to open (null for a record with none).
- Tags are left out.
- `find_values_not_on_list` in `app/services/domain/off_list_values.py`.

**`GET /check/book-totals`**

- Every book with more arc rows than its `arc_total`, or whose arc rows' `ch_count`s add up to more than its `ch_total` - each only when that total is set; fewer rows than the total is not listed - and every book holding unit rows of a kind its book type does not take (`BOOK_UNIT_KINDS_BY_TYPE`, through `unit_kinds_for_type`): `{count, books: [{system_id, public_id, name, arc_rows, arc_total, arcs_over, ch_sum, ch_total, chapters_over, book_type, wrong_kinds}]}`, by name, `wrong_kinds` the kinds held that the type does not take, sorted, empty when none ([D2](../business-logic/D2-will-create-reviewable-results.md#book-totals-and-unit-rows)).
- `find_book_totals_over` in `app/services/domain/count_checks.py`.

**`GET /check/without-known-total`**

- Every media entry of a type with a progress counter none of whose totals is set - anime, TV show, cartoon and hentai `ep_total`; manga `vol_total`, `ch_total`; book `ch_total`, `vol_total_original`, `vol_total_tw`; comic `issue_total`; h-comic `page_total`, `ch_total` (`TOTALS`); one known total leaves it out: `{count, finished: [...], not_finished: [...]}`, each row `{system_id, public_id, media_type, name, release_status}`, by media type and then name.
- `finished` holds the release statuses Finished Airing, 完結 and 腰斬, `not_finished` any other, a blank one included.
- `find_entries_without_known_total` in `app/services/domain/unknown_totals.py`.

**`POST /mal-names-not-matched/{id}/link`**

- Body `{target_id}`: links the held name to that studio or person (MAL id, link, spelling in Alt; a person the role), adds it to the media entry's role unless it is already credited there (beside the role's credits, which are never removed), and drops the row: `{status, entity: {system_id, public_id, name}, credited}`, `credited` false when it was already there.
- 404 for an unknown or unseeable row or target; 409 when the target carries a different MAL id or another row holds it.
- Logs nothing.

**`GET /check/completeness?media_type=&tier=&page=`**

- Every media entry, of all twelve types or of `media_type` alone, by its data completeness tier.
- `{media_type, page_size, counts: {tier: n}, sections: [{tier, page, entries: [{system_id, public_id, media_type, name, tier, needs: [{tier, fields: [{key, label, lacks_day}]}], marks}]}]}`: `counts` holds every tier; `sections` is one tier's page when `tier` is given, otherwise every tier's in the order Complete, Sufficient, Temporarily complete, Minimum, Incomplete.
- `page` (default 1) is 50 rows of each section, sorted by media type then name.
- `needs` names each tier ranked above the media entry's own - Temporarily complete ranks above Sufficient and applies only to on-going Manga, Book and Comic - with the fields it still needs for it, `lacks_day` on a date short of a day; a Complete row's is empty.
- An unknown `tier` or `media_type` is **422**.
- A gated type is left out, and not counted, for a caller whose access mode cannot see it (`unseeable_gated_types`).
- `find_entries_by_tier` in `app/services/domain/completeness.py`.

**`GET /check/duplicates`**

- Every duplicate group, one key per check: `franchise`, `series`, `collection`, `character`, the twelve media types (`anime`, `anime_movie`, `movie`, `tv_show`, `cartoon`, `manga`, `book`, `comic`, `game`, `h_comic`, `h_game`, `hentai`), `system_options`, `entities`.
- Each group is a list of rows carrying `system_id` and the columns its key was built from (an `entities` group is one `{kind, key, ids, names}`).
- A gated type the caller's access mode cannot see is left out: its key is absent.
- `find_all_duplicates` in `app/services/domain/duplicates.py`; the rules are [R2](../business-logic/R02-duplicates-and-uniqueness.md#what-counts-as-a-duplicate).

**`GET /check/alone-groups`**

- Single-Entry Groups: every franchise holding exactly one media entry when that media entry is a Movie or an Anime Movie, every series holding exactly one media entry (any of the twelve types), and every collection holding exactly one franchise, less those whose lone member was marked reviewed, by sort name: `{franchise: [...], series: [...], collection: [...]}`.
- A franchise or series row is `{system_id, public_id, display_name, entry: {system_id, media_type, public_id, display_name}}`; a collection row carries `franchise: {system_id, public_id, display_name}` instead of `entry`.
- A group whose lone member the caller cannot see is left out too.
- `find_alone_groups` in `app/services/domain/alone_groups.py`; the rules are [D2](../business-logic/D2-will-create-reviewable-results.md#single-entry-groups).

**`POST /check/alone-groups/{kind}/{system_id}/reviewed`**

- `kind` is `franchise`, `series` or `collection` (422 otherwise).
- Records the group's current lone member - the media entry in `alone_reviewed_media_id`, a collection's franchise in `alone_reviewed_franchise_id` - so the group is listed again once that member is replaced.
- Returns `{system_id, reviewed_id}`; 404 for an unknown group, 409 when it no longer holds exactly one member ("This series no longer holds exactly one media entry.", "This collection no longer holds exactly one franchise.").

**`GET /check/music`**

- One row per anime with `system_id`, `public_id`, `anime_name_cn`, `anime_name_en`, `display_name`, the flagged `lists` (`[{kind, status}]`) and the flagged `songs` (`[{section, title, status, locator}]`).
- **Per caller**: the songs and lists are catalogue rows, but each status is the caller's own note mark, so only the caller's own statuses list an anime, and a caller without the `music_status` feature is listed nothing.
