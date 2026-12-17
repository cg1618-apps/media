# 8. Clean (delete rows the sheet has forgotten)

Last verified: 2026-12-12

Steps: [D2](../business-logic/D2-will-create-reviewable-results.md#clean-orphans).

`scan_orphans(db)`, `count_orphans(db)` and `apply_clean(db, items)` in
`app/services/pipelines/clean.py`. Routes: `GET /api/data-control/clean/scan`
and `POST /api/data-control/clean/apply`.

`count_orphans` is the same scan, list-only: it skips the per-row costs and
never raises, returning `{"status": "ok", "count": n}` for a finished scan
and `{"status": "aborted", "message": ...}` for one a refusal stopped.

## 8.1 The problem it exists for

**Pull only ever inserts and updates.** `execute_pull_specific` upserts each
sheet row and nothing in `pull.py` deletes, so a local row the sheet no longer
mentions survives every Pull, forever. That is the normal consequence of
the two-machine workflow: delete an entry on **personal**, Backup, then
`git pull` + Pull All on **company**, and the entry is still there and no
future Pull will remove it. Deletions do not propagate. Clean is what makes
them propagate, under review.

## 8.2 Scope — sixteen tabs

`Collection`, `Franchise`, `Series`, `Media`, and the twelve detail tabs
(`Anime`, `Anime Movie`, `Movies`, `TV Shows`, `Cartoons`, `Manga`, `Book`,
`Comic`, `Game`, `H-Comic`, `H-Game`, `Hentai`).

Everything else in `SHEET_TABS` is deliberately out of scope. The vocabulary
and entity tabs (`System Options`, `Person`, `Studio`, `Publisher`,
`Character`) are excluded because deleting one of those rows does not remove a
row the operator reviewed — it silently rewrites every entry citing it through
`ON DELETE CASCADE` on `media_credit` and `media_tag`. An unused option is
clutter; an orphaned entry is divergence, and only the second is a correctness
problem. The authorization tabs are excluded because the sheet is an ordinary
Google Sheet anyone with access can edit, and a delete path into `Users` would
let a sheet edit remove an account. The per-user tabs are excluded because
those rows belong to somebody.

## 8.3 The two refusals

Both abort the **entire run**, not the current tab:

| Condition | Why |
|---|---|
| `SheetsUnavailableError` on any in-scope tab | A partial read is indistinguishable from "everything the unread tabs cover is orphaned". |
| An in-scope tab with fewer than 2 rows while its local table holds rows | An empty tab over a non-empty table means "delete this entire table". `bulk_overwrite_sheet` already refuses to *write* one, so reading one back means the sheet is wrong, not the database. |

An empty tab whose local table is empty too has nothing to compare: the scan
goes on past it. The local table is the tab's model in `TAB_MODELS`
(`app/services/pipelines/tabs.py`).

Pull's policy for both is to continue and report. That is right for an upsert
and catastrophic for a delete, and it is the single most important difference
between the two pipelines.

## 8.4 What makes a row a candidate

A row is a candidate only when the sheet knows it by **none** of its
identities. Any single hit spares it.

| Group | Identities, all must miss |
|---|---|
| Entries (found on `Media`) | `system_id`; `(media_type, public_id)`; `display_name` |
| Tiers | `system_id`; `public_id`; `<prefix>_name_en`; `<prefix>_name_cn` |

The arms are **not** equally strong and the code says so. `(media_type,
public_id)` is load-bearing: Backup writes `public_id` on every entity tab and
Pull restores it unchanged, which is what keeps the two machines agreeing on
the ids in URLs. `display_name` is weak and *not* independent — it is
denormalized from the detail tables' `*_name_*` columns — so a rename kills
exactly that one arm.

**Names alone would destroy data.** An entry renamed on the other machine misses on
`system_id` and on both names, so a names-only rule would read it as orphaned and
cascades away its credits, sources, notes and every user's list rows. In
`pull.py` the same failed match is harmless — the row simply inserts. **Upsert
forgives a bad match; delete does not.** Whenever an identity rule moves from a
read or upsert path to one that deletes, re-derive it from what actually
round-trips between the two databases.

## 8.5 Entries are found on `Media`, deleted on `Media`

Backup writes both the `media` row and its detail row, so an entry deleted
elsewhere vanishes from both; scanning `Media` alone is sufficient and better,
because `Media` carries the portable pair while the twelve detail tabs carry twelve
irregular name prefixes (`tv_name_en`, not `tv_show_name_en`).

Deletion targets `media.system_id` because the FK runs
`detail.system_id → media.system_id ON DELETE CASCADE`. Deleting the detail row
alone would leave an orphaned `media` row — a fresh orphan made by the orphan
cleaner.

A detail row with **no** `media` parent is reported as an **anomaly**, never as
a candidate: the FK should make it impossible, and Clean is not the right tool
for a corruption it did not cause.

## 8.6 Blast radius — deleted vs detached

Each candidate carries counts of its collateral, computed before anything is
deleted, split by what the database actually does:

| Group | Rows | On delete |
|---|---|---|
| `deleted` | `credits` (`media_credit`), `tags` (`media_tag`), `sources` (`media_source`), `content_labels` (`media_content_label`), `notes` (`note`), `memes` (`meme`), `needs_work` (`needs_work`), `order_steps` (`order_item`), `plan_rows` (`plan_next`), `list_rows` (`user_media_list`, every person's), `relations` (`media_relation`, either end), `game_copies` (`game_copy`), `book_units` (`book_unit`), `ratings` (`user_book_unit_rating` on those units), `cast_rows` (`character_casting`), `image_attachments` (`image_attachment`) | `CASCADE`, or deleted by the delete itself |
| `deleted` | `cover_file`: 1 when the delete removes the media entry's cover file from disk, else 0 | the file is on this machine and nothing else uses it |
| `detached` | `quotes` (`quote`) | `SET NULL` |

`cover_file` asks the delete's own guard: `media_entry_cover_would_go`
(`app/services/domain/image_release.py`) runs
`release_media_entry_images` inside a SAVEPOINT it always rolls back, then
checks which of the media entry's own files it released are on disk.

**A quote survives its entry.** `quote.media_id` is nullable by design — "a
quote may belong to no entry, either because it was written that way or because
its entry was later deleted". Reporting it as deleted would be false, and the
review screen is the one place where that precision is the entire point.

A tier candidate carries a `children` count instead: `collection_id`,
`franchise_id` and `series_id` are all `SET NULL`, so children survive their
deleted parent orphaned-but-alive.

## 8.7 Apply re-scans

`apply_clean` re-runs the scan and deletes an id only if it is **still** a
candidate; the rest come back in `skipped` with a reason. This is not redundant
with the scan the operator looked at: a stale review page produces a perfectly
successful delete of rows that stopped being orphans in the meantime. The
question is never "did the delete run" but "is what got deleted still the set
that was reviewed". Re-scanning makes the deleted set a subset of the reviewed
set by construction, and makes a Sheets outage a no-op rather than a
catastrophe.

Tiers delete child-first (`Media`, `Series`, `Franchise`, `Collection`).

Apply is refused (**409**, nothing deleted) while a Pull or a Backup runs: a
Pull is restoring the rows apply would judge, and a Backup is rewriting the
sheet the re-scan reads. A Fill, Replace or Calculate does not refuse it. The
review screen shows the refusal as a yellow toast and keeps its list.

## 8.8 Logging

One `deleted_record` row per deleted media entry, series, franchise or
collection via `log_deleted_record`, staged in the same transaction as the
delete so they land or roll back together. A media entry is deleted as its
Delete deletes one: its cast rows go by `fk_casting_media`, its image
attachments are deleted, and its downloaded cover file and any image only it
used are removed after the commit, each only while nothing else uses it
(`image_release.release_media_entry_images`); then one
`data_control_logs` row — `Clean` / `Clean Orphans` / `Manual` — with
`rows_deleted` and a per-tab `details_json`. `scan` writes nothing; it is
read-only, like `check/duplicates`. It leaves out a media entry of a gated
type the caller cannot see, and an anomaly naming one (`scan_orphans(db,
viewer)`); apply's re-scan is unfiltered, since no action is limited by the
access mode.

## 8.9 The review pop-up

`CleanOrphansModal` in `frontend/src/pages/admin/CleanOrphans.jsx`, opened
from the Control Center's Calculate & Fix block; what it shows and selects is
[D2](../business-logic/D2-will-create-reviewable-results.md#clean-orphans).
Select-all skips rows created since the last **successful** Backup because a
row made ten minutes ago is indistinguishable from an orphan here. Once apply
answers, each row it spared is listed by name and tab with the server's reason
(`skipped`) above the new scan.

There is deliberately **no freshness gate**: in the workflow that creates the
garbage the sheet is *ahead* of the database, so "back up first" would rewrite
the garbage into the sheet and destroy the evidence.

---
