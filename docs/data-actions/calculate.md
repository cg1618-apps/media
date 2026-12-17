# Calculate All and the checks

Last verified: 2026-12-12

## 6. Calculate All

Steps, in order: [D3](../business-logic/D3-post-processing-sync-calculate-all.md#calculate-all-steps-in-order).

`run_calculate_all(db, action_type="Manual")` in `app/services/calculation.py` runs Calculate All's four work steps (`calculate_work_steps()`, through `run_calculate_steps`), in this order. Each step is one transaction: it is committed whole when it ends, or rolled back whole when it raises. Each logs a `Calculate` row of its own, named in the first column, under the `Calculate All` run's row (`parent_id`), the way Fill All's types do, and its stored details in `details_json`. `action_type` is the log's trigger - `Manual` from the button.

| Step | Function | What it does |
|---|---|---|
| Ids Read from Links | `run_read_ids_from_links` | `link_ids.read_all_ids_from_links` - every media entry's ids from its links (`MEDIA_ID_READERS`), and every person's, studio's, publisher's and character's (`ENTITY_ID_READERS`). Details: `ids_read`, rows read per kind |
| Post-processing | `run_post_processing`, `run_derive_ep_previous` | every media entry of all twelve types through its type's post-processing (`post_processing.POST_PROCESSORS`), with the catalogue editors read once; then `derive_ep_previous_all_anime` - empty previous-episode counts filled for every anime franchise |
| Seed Sequel Relations | `run_seed_sequel_relations` | `seed_sequel_relations(db)` — in every franchise typed Anime, TV or Cartoon that no `media_relation` row touches yet, one `sequel` row per adjacent pair of TV/ONA anime, TV Shows of airing type TV and Cartoons of airing type TV, grouped by media type and series and ordered by season/part; a group with a tied season/part is skipped. A seeded franchise has rows, so later runs skip it ([systems/relations.md](../systems/relations.md#sequel-seed--seed_sequel_relations-in-appservicesdomainmedia_relationpy)). Details: `sequel_relations`, its counts |
| Sync | `run_sync` | `run_sync_types` - every type's Sync in `MEDIA_TABLES` order (`sync_type`, below), with each Sync's Tag scopes part deferred and run once after the last (`deferring_tag_scopes`, then `extract_system_options`) - then `sync_cast` (Sync Cast) and `prefer_cn_display_names` (Sync Display Names). Details: `cast`, the fields filled and `person_roles` added; `display_names`, the rows set; `no_installation_owner`, when there is none (below) |

**Each type's Sync** (`sync_type(db, media_type)`; `run_sync_<type>` is the same, as a pipeline after-step) runs the parts [D3](../business-logic/D3-post-processing-sync-calculate-all.md#sync-per-type) lists for its type, Labels always last. What each part does: [D1](../business-logic/D1-logic-that-does-work.md#sync-parts). The functions:

- **Seasonal rows** (Anime): `create_missing_seasonal`, `sync_seasonal_counts`.
- **Tag scopes**: `sync_tag_scopes`.
- **Book totals and the reader's position** (Book): `derive_book_catalog`, `derive_book_list`.
- **Region rule** (H-Comic): `enforce_h_comic_invariants`.
- **Size groups**: `derive_size_groups`, for the franchises and series that hold a media entry of the type.
- **Built-in orders**: `built_in_orders.sync_built_in_orders_for_type` ([systems/orders.md](../systems/orders.md)).
- **Labels**: `enforce_gated_label_invariants(db, [type])`; the label-over-tag part is `reconcile_label_tags`.

**Sync Cast** (`sync_cast`): `fill_cast_and_characters`, `app/services/domain/casting_sync.py` ([systems/credits-and-tags/characters.md](../systems/credits-and-tags/characters.md#a-cast-row-and-its-original)), then `person_roles.grant_credited_roles` (a cast voice as `seiyuu`; a role's unscoped row gives way to its first scoped one).

**Sync Display Names** (`prefer_cn_display_names`, `app/services/domain/character_display_names.py`): sets `display_name_field` to `cn` where it is NULL and `name_cn` is filled.

The [report-only checks](#9-the-read-only-checks) are not Calculate All steps; each runs from its own Control Center button.

Each step's row records `started_at`.

- **A step that raises** is rolled back - none of its changes are kept, the steps before it keep theirs - and logged `Failed` with its error. The run's row is `Failed` with `{step}: {error}`, and the route answers **500** with the same text as its `detail`. The later steps do not run, since they read what the earlier ones derive.
- **Success** logs the run's row `Calculate` / `Calculate All` / `{action_type}` / `Success` and answers `{"status": "success", "message": "Full calculation complete. Created N sequel relation(s) in M franchise(s); K group(s) skipped (tied season/part).", "owner_missing": 0}`, which the admin page shows as its toast.

**With no [installation owner](../external-sources/google-sheets.md#the-installation-owner)**, `run_sync_book` still derives every book's catalogue half but files no reader's half — the owner's list row is whose progress it derives — and counts each book it could not. The run still succeeds, but `owner_missing` carries the count, the message gains `no installation owner: N row(s) skipped (book list rows).`, and the Sync step's row carries the same line in `details_json` under `no_installation_owner`.

### When it runs, and when it is refused

- **Its button** (`POST /calculate/all`): under the pipeline lock, so **409** "already running" while a Fill, Replace, Calculate, Pull or Backup runs. Its rows are `Manual`.
- **After a Fill or bulk Replace of one type** whose row is Success or Partial (a Replace with nothing linked included): on a worker of its own that inherits the run's lock (`then_calculate` in `runner.py`), so the page's Force Stop or leaving the page does not stop it.
- **Inside Fill All / Replace All**, after the types and before the Backup, when no type crashed.
- **After a Pull** (all or an area) that neither crashed nor left a tab unread - rows not restored and ambiguous names still trigger it - on the Pull's thread, under the Pull's lock (`start_pull`).
- Never after a save or Autofill.

The three automatic ones call `run_auto_calculate` (`auto_calculate.py`): Calculate All as a run of its own, `run_calculate_all(db, action_type="Auto")`, so its run row and its step rows are logged `Auto`. It is part of the run that started it, which already holds the lock it would be refused by, so it claims nothing.

### 6.1 Calculate & Review

`run_calculate_and_review(db, viewer)` in `app/services/review_summary.py`, behind `POST /calculate/review`, runs the same four work steps (`run_calculate_steps`), each logged under its own run row `Calculate` / `Calculate & Review`, then counts every run and check of the Calculate & Fix block **list-only** - nothing removed, set or marked - with `review_counts`. Under the pipeline lock, as Calculate All: **409** "already running" while a Fill, Replace, Calculate, Pull or Backup runs. A failed step fails the run exactly as it fails Calculate All (`{step}: {error}`, **500**) and counts nothing.

`REVIEW_LOGICS` maps each logic to the list function its own route answers with, so a count is the length of the list that count opens, for this caller: gated rows a session cannot see are left out of both. The logics and the numbers each returns are in [api/calculate.md](../api/calculate.md), and `not_needed_note_sections` is one more: the sections marked Not needed that hold notes. Clean Orphans is counted by `clean.count_orphans`.

A logic whose count raises is `{error}`; the others are still counted, and the run is `Partial` with `rows_failed` the logics that failed. Clean Orphans' scan aborting (a tab unreadable, or empty while its table holds rows) is `{unreadable}`, not an error. The run's row carries the counts in `details_json`. `GET /check/review-counts` counts again without the work steps - every logic, or each `logic` named - takes no lock and logs nothing; the Review summary asks it for a logic once that logic's pop-up closes.

---

## 9. The read-only checks

What each lists is [D2](../business-logic/D2-will-create-reviewable-results.md#checks); each route's response is [api/checks.md](../api/checks.md). They change nothing and write no log row. A check that lists media entries, groups or what they credit leaves out, and does not count, what the caller's access mode cannot see. The modules are under `app/services/domain/`.

| Route | Function | Module |
|---|---|---|
| `GET /check/duplicates` | `find_all_duplicates` | `duplicates.py` |
| `GET /check/without-franchise` | `find_without_franchise` | `structure_checks.py` |
| `GET /check/franchises-without-type` | `find_franchises_without_type` | `structure_checks.py` |
| `GET /check/empty-groups` | `find_empty_groups` | `structure_checks.py` |
| `GET /check/values-not-on-list` | `find_values_not_on_list` | `off_list_values.py` |
| `GET /check/progress-above-total` | `find_progress_above_total` | `count_checks.py` |
| `GET /check/book-totals` | `find_book_totals_over` | `count_checks.py` |
| `GET /check/order-steps-beyond-total` | `find_order_steps_beyond_total` | `order_checks.py` |
| `GET /check/without-known-total` | `find_entries_without_known_total` | `unknown_totals.py` |
| `GET /check/companies-without-igdb-link` | `find_companies_without_igdb_link` | `company_checks.py` |
| `GET /check/mal-names-not-matched` | `find_mal_names_not_matched` | `mal_unmatched.py` |
| `GET /check/sequels-not-linked` | `find_sequels_not_linked` | `relation_checks.py` |
| `GET /check/relation-pair-rules` | `find_relations_breaking_pair_rules` | `relation_checks.py` |
| `GET /check/completeness` | `find_entries_by_tier` | `completeness.py` |
| `GET /check/completeness/{media_type}/{entry_id}` | `entry_tier_row`: one row of that list, recomputed, asked for after a mark | `completeness.py` |
| `GET /check/music` | `find_flagged_music` | `music_review.py` |
| `GET /check/alone-groups` | `find_alone_groups` | `alone_groups.py` |
| `GET /check/uncast-characters` | `find_uncast_characters` | `uncast_characters.py` |
| `GET /check/orphan-seasonal-rows` | `find_orphan_seasonal_rows` | `seasonal.py` |
| `GET /check/free-games-with-list-price` | `find_free_games_with_list_price` | `game_price_checks.py` |
| `GET /check/bought-copies-without-list-price` | `find_bought_copies_without_list_price` | `game_price_checks.py` |
| `GET /check/not-needed-note-sections` | `find_marked_sections_with_rows` | `note_section_marks.py` |

- **Duplicates**: media entries and series with no franchise are compared with each other.
- **Values not on their list** reads media entries, every account's list rows, game copies, book units (against their type's kinds), franchise type tokens, characters and identities, order steps and follows, Plan rows, notes and note marks ([options.md](../options.md#the-values-not-on-their-list-check)). Tags are left out.
- **Progress above total** uses `progress_overruns`, the rule an edit is refused by ([R7](../business-logic/R07-counts-and-totals.md#what-the-server-checks-on-counts-and-totals)).
- **Order steps beyond their total**: the order editor and the server refuse such a range, but a Pull restores a step as it was backed up, and a total can be lowered after the step was written. `RANGE_UNITS` are the types with a range.
- **Sequels not linked** reads the franchises Seed Sequel Relations skips ([systems/relations.md](../systems/relations.md#check-sequels-not-linked--find_sequels_not_linked-in-appservicesdomainrelation_checkspy)).
- **Completeness**: the tier is computed for every media entry on every call ([R3](../business-logic/R03-data-completeness.md#tiers)), in one batch of queries per type.
- **Music**: `Not Done` flags nothing, because every list starts there. The rows are catalogue, the statuses each account's own, so another account's statuses list nothing.

Two of them have actions that write a little and log nothing:

- `POST /check/alone-groups/{kind}/{system_id}/reviewed` (`mark_alone_group_reviewed`) records the group's current lone member in `alone_reviewed_media_id`, or a collection's franchise in `alone_reviewed_franchise_id`.
- `POST /mal-names-not-matched/{id}/link` and `/create` (`link_to_existing`, `create_from`) settle one held MAL name ([D2](../business-logic/D2-will-create-reviewable-results.md#mal-names-not-matched)).
