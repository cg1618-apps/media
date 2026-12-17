# API: calculate

Last verified: 2026-12-16

Under `/api/data-control`, and every route needs `manage.pipelines`
([why](data-control.md#every-route-on-apidata-control-and-apisystem-needs-one-thing)).
The single checks and the runs that fix what they list are in
[API: checks](checks.md). What each step does is in
[data-actions.md](../data-actions.md).

| Method   | Path                                 | Description                                                                                 |
| -------- | ------------------------------------ | ------------------------------------------------------------------------------------------- |
| `POST` | `/calculate/all` | Run Calculate All's four work steps. Returns `{status, message, owner_missing}`. |
| `POST` | `/calculate/review` | Calculate & Review: Calculate All's four work steps, then every Calculate & Fix run and check list-only. Returns `{status, counts: {logic: {name: n}}}`. |
| `GET`    | `/check/review-counts`               | The same counts without the work steps: every logic's, or each one named by a repeated `logic` query parameter (**422** for an unknown one) - what the Review summary asks once a logic's pop-up closes. Takes no lock. |
| `GET` | `/calculate/check-cover-image` | Report on missing and orphaned cover images. |
| `POST`   | `/calculate/set-cover-image-fields`  | Set the empty image field of every media entry, person, character, character identity, publisher and studio whose file already exists in storage. Returns `{status, updated_count}`; writes a `Set Cover Image Fields` Data Control row. |
| `POST` | `/calculate/download-missing-covers` | Re-download missing cover images. Body: `{system_ids?: string[]}`. |
| `DELETE` | `/calculate/delete-orphaned-covers`  | Delete orphaned cover image files from storage, each asked once more whether anything names it. Returns `{status, deleted_count}`; writes a `Delete Orphaned Covers` Data Control row. |

**`POST /calculate/all`**

- Each step is one transaction: Ids Read from Links, Post-processing, Seed Sequel Relations, Sync (every type's Sync, then Sync Cast and Sync Display Names).
- A failed step keeps none of its changes and stops the run: **500** with `detail` `"<step>: <error>"`, as the run's log row reads; the steps before it stay.
- The report-only checks are not part of it; each has [its own route](checks.md).

**`POST /calculate/review`**

- Nothing is removed, set or marked by the list-only half.
- `counts` holds one entry per logic in the Control Center's order: `data_completeness` (one number per tier), `music_to_track`, `uncast_characters`, `orphan_seasonal_rows`, `covers` (`missing`, `not_linked`, `orphaned`), `alone_groups` (`franchise`, `series`, `collection`), `without_known_total` (`finished`, `not_finished`), `mal_names_not_matched` (`none_found`, `several_found`), `free_games_with_list_price`, `bought_copies_without_list_price`, `not_needed_note_sections`, `duplicates` (groups), `clean_orphans`, and each check (`without_franchise`, `franchises_without_type`, `empty_groups`, `progress_above_total`, `book_totals`, `values_not_on_list`, `companies_without_igdb_link`, `relation_pair_rules`, `order_steps_beyond_total`, `sequels_not_linked`); a one-number logic is `{count}`.
- Each count is the length of the list that logic's own route returns for the caller, gated rows left out as that route leaves them out.
- A logic whose count raised is `{error}`, the rest unaffected; `clean_orphans` is `{unreadable: message}` when the sheet cannot be read.
- One log row `Calculate` / `Calculate & Review`, its steps as operations under it and the counts in `details_json`; Partial when a logic could not be counted.
- A failed step is **500** `"<step>: <error>"` and counts nothing.
- **409** while another pipeline, a Pull or a Backup runs.
- `app/services/review_summary.py`.

**`GET /calculate/check-cover-image`**

- Report on missing and orphaned cover images: `{status, total_checked, missing_count, missing: [{system_id, name, entry_type}], should_use_count, should_use: [{system_id, name}], orphaned_count, orphaned: [key]}`.
- `entry_type` is an anime's airing type, any other media entry's type (`anime_movie`, `tv_show`, `movie`, `h-comic`, …).
- Optional query param `entry_type` narrows `missing` to anime of that airing type.
- A media entry of a gated type the caller cannot see is left out of `missing`, `should_use` and `total_checked`; an orphaned file has no record and is always listed.
- Writes a `Check Cover Images` Data Control row.

**`POST /calculate/download-missing-covers`**

- Each media entry's cover field is cleared and its type's Fill is run for it alone, so any other blank field is filled too, a Does not exist field is never written, and a used-up rate limit stops that type ([external-sources/cover-images.md](../external-sources/cover-images.md#download-missing-covers)).
- Skips, and counts, an entry with no source id; skips an entry whose cover attachment points at an uploaded `image` (`uploaded_by` set) rather than re-fetching over it — an uploaded file cannot be re-fetched by anything, so overwriting the reference would destroy it.
- Each media entry is saved as it is done; one that fails is rolled back, named, and the run goes on.
- Response: `{status, message, downloaded, total, skipped_uploads, skipped_no_source, skipped_rate_limit: [name], failed: [{system_id, name, entry_type}]}`, `message` being `Downloaded X of Y missing cover images.` plus the two skip counts, the media entries a rate limit left, and the failed media entries when non-zero.
- Writes a `Download Missing Covers` Data Control row, Partial when a rate limit left any.

**SSE response format** (streaming endpoints): `text/event-stream` — each event is a JSON string with `{status, current_entry, processed, total}`.
