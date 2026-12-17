# Plan Next

Last verified: 2026-12-10

## What this is for

The Plan page answers two questions: *what do I watch or read next?* and *what do I want to watch or read again?* Both answers are rows in one table, `plan_next`. A row is a mark placed on one thing (an entry, a series, or a franchise) under one media type and one kind (`next` or `rewatch`).

Around that table sit:

- a vocabulary module that says which media types may be marked at which tier;
- "size buckets" (12 EP / 24 EP / 30+ EP and so on), derived by Calculate, that the Plan page groups by;
- virtual plan flags (`watch_next`, `to_rewatch`, ...) on the entry APIs, so forms and filters read a mark like a column;
- a hand-maintained JavaScript copy of the vocabulary.

## Model

### The `plan_next` table

Owner: `app/models/plan_next.py`. The revisions that built it are in [notes/migrations-history.md](../notes/migrations-history.md).

Every column, constraint and index is in [data-model/relations-orders-planning.md](../data-model/relations-orders-planning.md#plan_next). What they mean here:

- **`media_type`** is a hyphenated key from `MEDIA_TABLES` (`app/utils/media_resolver.py`), stored on every row, group scopes included, because it is the Plan page tab. It is **not** the owner kind.
- **`kind`** is validated in the router against `KINDS` (`app/utils/plan_next_kinds.py`), not by a DB enum.
- **`platform_group`** may be held only by a game's or an h-game's `next` row: what a game is played on decides when it can be picked up, which is not true of a replay mark or of another type.
- **`uq_plan_next_target`** includes `kind` because a franchise can be both queued and marked for rewatch, and is `NULLS NOT DISTINCT` because two owner columns are NULL on every row.
- **`ix_plan_next_user_kind_type`** is exactly how the Plan page reads one tab of one section for one user.

There is **no collection scope**: the API rejects any scope outside `SCOPES`, so a `collection_id` here could never be written. `meme` and `note` do carry that fourth owner column.

`scope` and `target_id` are **derived read-only properties** on the model. `OWNER_COLUMN` maps a scope to its column, `owner_kwargs(scope, target_id)` builds the constructor argument, and `scope_for_columns(...)` reads the direction back - all in `app/utils/plan_next_kinds.py`. They exist because they are the API's wire format, the key `drop_hidden_rows` reads, and what the Google Sheets tab carries: the fact is stored once and read two ways.

Four design points worth knowing:

- **Row existence is the flag.** There is no `is_next` column. Marking inserts, un-marking deletes, so the table only ever holds what is actually planned.
- **The owner is three real foreign keys** - `media_id` / `franchise_id` / `series_id` - not an FK-less `(scope, media_type, target_id)` pair. Every owner, and the user, cascades in the database (an entry's through its `media` row), so no delete path removes plan rows by hand and a dangling plan row cannot exist: `missing: true` is unreachable for these rows, though the field stays on the schema.
- **A plan queue is private.** Every `/api/plan-next` route is gated on `self.list` and answers only with the caller's own rows; `/plan` redirects a logged-out visitor to `/login` ([api/personal.md](../api/personal.md#plan-next--apiplan-next)).
- **`kind` has a server default, and that is load-bearing.** A Google Sheets "Plan Next" tab backed up before `kind` existed has no `kind` header, and `app/services/pipelines/pull.py` drops every parsed key the header did not carry, so the ORM builds the row with `kind` unset. SQLAlchemy sends an unset NOT NULL column as an explicit `NULL` - which fails the NOT NULL check, and which a database-side `SET DEFAULT` alone does not catch - unless the *model* declares a default. `server_default="next"` on the model makes SQLAlchemy omit the column so PostgreSQL fills it. A row carrying no `kind` is a queue entry rather than a rewatch mark, so `next` is the right answer. The column carries the same default, so the database and the model agree.

### Size buckets on franchise and series

Owner: `app/services/domain/size_group.py` (pure arithmetic), `app/services/domain/plan_next.py` (the Calculate sweep), columns on `app/models/franchise.py` (both `Franchise` and `Series` live in that file).

A bucket is a standing property of a grouping tier ("this series *is* 2 Seasons"), not of the plan row, and it must vary per media type because one franchise can hold anime and TV shows. So each of `franchise` and `series` carries two JSONB maps keyed by media type:

| Column | Written by | Example |
| --- | --- | --- |
| `size_group_derived` | Calculate (`derive_size_groups`), rewritten every run | `{"anime": "24ep", "tv-show": "1season"}` |
| `size_group_manual` | Admin only (Modify tab); Calculate never reads or writes it | `{"anime": "12ep"}` |

Effective bucket = `manual[media_type]` if present, else `derived[media_type]` (`effective_bucket`). Two maps instead of one map plus an "overridden" flag means Calculate can never stomp an edit and clearing an override is just deleting a key.

Media entries have no stored bucket; the Plan page resolves one at display time (`entryBucket`, `frontend/src/utils/planNext.js`): a comic and an anime media entry are sized by their own total and never inherit; every other type takes its series' effective bucket, then its franchise's. A series or franchise row (`groupRowBucket`) reads its group's effective bucket; a comic series row is filed by its series' size group, never by an issue total of its own.

`app/schemas/franchise.py` exposes both fields on the Franchise and Series schemas; the derived one is Calculate-owned and the API does not write it back.

## Rules

What may be marked, and how size groups are counted: [R12](../business-logic/R12-personal-tracking.md#plan-marks-next--redo).

### Allowed scopes

`ALLOWED_SCOPES` in `app/utils/plan_next_kinds.py`, keyed by kind then media type; the whole table is in [options/kinds.md](../options/kinds.md#plan-next-vocabulary-apputilsplan_next_kindspy). Module-level asserts guarantee every media type in `MEDIA_TYPE_KEYS` appears under every kind. `scope_allowed(kind, media_type, scope)` is the check the API uses.

The `next` and `rewatch` maps differ on purpose: anime and cartoon are queued by series too but rewatched one media entry or a whole franchise at a time, never by series; books and games are queued one at a time but reread or replayed at any tier; comic has no franchise scope at all. A game's Play Next lives on the entry - the detail page's My tracker and the library's Play Next column - never on its franchise or series.

### Size thresholds and measures

`SIZE_THRESHOLDS` and `SIZE_MEASURE` in `app/utils/plan_next_kinds.py`. What each type counts is in [R12](../business-logic/R12-personal-tracking.md#size-groups-how-big-a-franchise-series-or-media-entry-is); the bands are in [options.md](../options.md) ("Size thresholds"), and the keys with their labels in [options/kinds.md](../options/kinds.md#plan-next-vocabulary-apputilsplan_next_kindspy).

- `bucket_for` in `app/services/domain/size_group.py` reads the bands in order and returns the first whose upper bound the measure does not exceed (`None` bound = open-ended last band). A missing or zero measure yields no bucket.
- **Anime** (`sum_ep_total`) sums the `ep_total` of the group's TV anime and ONA anime of 6+ episodes (`anime_counts_toward_size`). Movies, OVAs, OADs, specials, shorter ONAs, no airing type and a row with `ep_special` are not counted.
- **Comic** (`sum_issue_total`) is derived for a series only.
- **Anime movie, manga, book, game** and the gated types have no size bucket; the Plan page groups some of them [another way](#frontend-only-groupings).
- A fraction is banded by its value: anime's `24ep` band runs from just above 12 to just below 30 (its bound is `_BELOW_30`, the largest number below 30), so 12.5 and 29.5 are 24 EP and 30 is 30+ EP.
- Comic thresholds were chosen from real data, to split the collection into three roughly equal bands.

### Calculate derivation

`derive_size_groups(db)` in `app/services/domain/plan_next.py`, called from `app/services/calculation.py`. For every franchise and series it rebuilds the full derived map from the five bucketed types (`_DERIVABLE`), skipping comic at franchise tier (`_SERIES_ONLY`), and writes `size_group_derived` only when it changed. It never touches `size_group_manual`.

### Virtual entry flags

Owner: `PLAN_FLAG_FIELDS` in `app/utils/plan_next_kinds.py` (the map) and `pop_plan_flag` / `attach_plan_flag` / `set_entry_flag` / `planned_entry_ids` in `app/services/domain/plan_next.py`, wired through `app/routers/_factory.py`.

The entry Pydantic schemas expose boolean flags so Add/Modify forms, detail pages and library filters read and write them like columns, but no entry table has such a column. Each flag is an entry-scope `plan_next` row of one kind. Every type has a `next` flag and a `rewatch` flag, named `watch_next` / `to_rewatch`, `read_next` / `to_reread` or `play_next` / `to_replay` by type ([options/kinds.md](../options/kinds.md#plan-next-vocabulary-apputilsplan_next_kindspy)).

An assertion in `plan_next_kinds.py` enforces that a type has an entry-level rewatch flag if and only if `entry` is in its `rewatch` scopes.

How the factory uses them:

- **List**: one query per kind, not per entry.
- **Get one**: every flag is set on the entry before serialization.
- **Create / Update**: the flags are split out of the payload and their rows upserted or deleted. Only flags actually present count, so a PATCH that omits a flag leaves its row alone, and one that sends `false` deletes it.
- **Delete**: nothing to do; the entry's plan rows cascade.

## API

Router: `app/routers/plan_next.py`, prefix `/api/plan-next`, registered in `app/main.py`. Schemas in `app/schemas/plan_next.py`. The endpoints, their bodies and who may call them are in [api/personal.md](../api/personal.md#plan-next--apiplan-next). There is no additional admin gate on the writes: every route acts on the caller's own rows.

Refusals:

| Status | When |
| --- | --- |
| `400` | an unknown scope, or a scope not allowed for that type and kind |
| `404` | create: the target does not exist or is hidden from the caller. `DELETE /target`: "Not planned." `PATCH` and `DELETE` by id: "Plan not found.", for another user's row and for a hidden target too |
| `409` | already planned |
| `422` | an unknown kind, or a `platform_group` outside `PLATFORM_GROUPS` or on anything but a game's or an h-game's `next` row |

Notes:

- `DELETE /target` exists so a toggle needs one call without knowing the row id. It takes **query params only**: `scope`, `media_type`, `target_id` (required) and `kind` (default `next`). It is declared before `/{system_id}` so the literal path wins. Both deletes answer `{"status": "success"}`.
- Neither delete is recorded in Data History.
- `GET /` runs `drop_hidden_rows` (`app/services/rbac/enforcement.py`) on entry-scope rows only; group-scope rows are always returned.
- `PlanNextRead` adds resolved display data: `missing` (default `True`; set `False` only when the target row is found), `display_name`, `sort_name`, `label`, `is_tier`, `cover_image_file`, `cover_image_focus`, `nav_path`, and `expectation` - the caller's own expectation of a franchise or series target, `null` for an entry, so the browser can sort without knowing the tier. Franchise and series carry no `cover_image_file` or `cover_image_focus`, so the frontend resolves their covers itself.
- Nothing here derives plans automatically; every row is curated from the admin forms, the franchise/series pages, or the entry flags.

## UI

### Plan page

Route `/plan`, page shell `frontend/src/pages/public/Plan.jsx`; a nav entry under the "Track" section. What it shows, its cards and its table of contents are in [pages/plan.md](../frontend/pages/plan.md#plan--plan). It renders three sections from `frontend/src/pages/plan/`:

| Section | File | Source of rows |
| --- | --- | --- |
| Do next | `PlanWatchNext.jsx` | `planRows` where `kind === "next"`, tabs from `PLAN_TABS` |
| To redo | `PlanToRewatch.jsx` | `planRows` where `kind === "rewatch"`, tabs from `REWATCH_TABS` |
| Plan to do for future releases | `PlanToWatchFuture.jsx` | unreleased entries, not `plan_next` |

`usePlanData.js` keeps `["plan-next"]` as its own React Query key, separate from `["media-list", *]`, so the list-cache writers never touch it. It attaches a `bucket` and, for group rows, a cover to each plan row. A franchise row's cover is borrowed from its media entries of every type the viewer may see, in type order.

Within a tab, rows are grouped by bucket - every vocabulary bucket always renders, even empty, plus a trailing ungrouped pile - and sorted by the `expectation` the API resolved, `EXPECTATION_WEIGHT = { Highest: 0, High: 1, Medium: 2, Low: 3 }` (unknown → 99).

### Frontend vocabulary copies (keep in sync by hand)

| Frontend file | Mirrors | What it holds |
| --- | --- | --- |
| `frontend/src/config/planNextGroups.js` | `ALLOWED_SCOPES`, `KINDS`, `SIZE_GROUPS`, `PLATFORM_GROUPS`, `PLATFORM_GROUP_MEDIA_TYPES` in `app/utils/plan_next_kinds.py` | `SIZE_GROUPS`, `PLATFORM_GROUPS`, `PLATFORM_GROUP_TYPES`, `ANIME_AIRING_GROUPS` (frontend only), `planNextGroups`, `KINDS`, `ALLOWED_SCOPES`, `scopesFor`, `PLAN_TABS`, `REWATCH_TABS`, `SCOPE_LABELS`, `UNGROUPED_LABELS` |
| `frontend/src/utils/planNext.js` | `app/services/domain/size_group.py`; `COMIC_BANDS` mirrors the comic row of `SIZE_THRESHOLDS` | `effectiveBucket`, `entryBucket`, `groupRowBucket`, `groupByBucket` |

There is no runtime guard; `GET /api/plan-next/kinds` is unused by the frontend so the page renders without a vocabulary round-trip. `frontend/src/utils/planNext.test.js` has a table-driven test that guards the two copies. When either side changes, update both and re-run the tests.

### Frontend-only groupings

Some tabs group by something Calculate never derives:

- **Manga** groups by the entry's `serialization_status` (完結 / 連載中 / 腰斬 / 停更, empties under "其他") and **book** by the entry's `type` (網路小說 / 輕小說 / 小說 / 短篇集 / 指南/設定集 / 其他, empties under 其他). Both vocabularies live only in `planNextGroups.js` (`SELF_GROUP_COLUMN` in `usePlanData.js` picks the column).
- **Anime movie, h-comic and hentai** have no vocabulary and render one ungrouped list.
- **Game and h-game** group by the plan row's own `platform_group`, empties under "Ungrouped". It is the one bucket the caller chooses, through a picker under the Do next card and beside the detail page's Play Next toggle while the entry is queued.

**The anime tab** has the headings **12 EP**, **24 EP**, **30+ EP**, **Movie** and **Other**. An anime media entry's group is computed from itself, never stored, never set by hand and never inherited from its series or franchise:

- a Movie is **Movie**;
- a TV anime, or an ONA of 6+ episodes not numbered as a special episode, is banded by its own `ep_total`;
- a TV anime whose total is unknown is **12 EP**;
- an OVA, OAD, Special, an ONA under 6 episodes, and a media entry with no airing type are **Other**.

A series or franchise row takes the group's size group, its hand-set one first, and **Other** when it has none. Movie and Other (`ANIME_AIRING_GROUPS`) are absent from `SIZE_GROUPS`, which the size override dropdown reads: Calculate cannot derive them and an admin cannot set them.

### PlanKindToggles

`frontend/src/components/plan/PlanKindToggles.jsx` is the per-media-type checkbox control on the franchise and series detail pages and Modify tabs. It offers the media types the group actually holds that `scopesFor(kind, type)` allows, and renders nothing when none apply. Its label is "Watch/Read Next" for `next`; for `rewatch` it is "To Replay" when every applicable type is a game or h-game, **"To Reread"** when every one is manga, book, comic or h-comic, else "To Rewatch". Toggling calls `POST /api/plan-next/` or `DELETE /api/plan-next/target`.

## Sheets

The "Plan Next" tab is registered in `SHEET_TABS` in `app/services/pipelines/tabs.py`, after the group and entry tabs and Media Relation, because its targets must already exist on restore.

- **Backup** writes `kind` and `platform_group` as columns alongside `media_type`, `scope`, `target_id`, `remark` and the timestamps (`app/services/pipelines/backup.py`).
- **Pull** (`parse_plan_next_from_sheet`, `app/utils/formatter.py`):
  - keeps `media_type` and `scope` as written (no coercion, so a newer vocabulary survives an older app);
  - turns an unparseable `target_id` into `None` rather than failing the parse; the row then names no owner, which `ck_plan_next_one_owner` rejects;
  - reads a blank `kind` as `next`, and `platform_group` as written (a blank cell, or a backup older than the column, is ungrouped);
  - keeps only keys the sheet header carried, which is why the model's `server_default` is needed for pre-`kind` backups.
- **Stale boolean columns.** A backup whose entry, franchise or series tabs carry `watch_next`, `read_next`, `to_rewatch`, `to_reread` or `watch_next_group` headers: `pull.py` silently drops them; the flags are not restored from those columns.
- **Size groups** travel as `size_group_derived` and `size_group_manual` on the Franchise and Series tabs. Both parsers must carry both keys through `_safe_json`.

`plan_next` is the only place a plan is stored: no entry, series or franchise table carries a plan column.

## Related

- `app/utils/media_resolver.py`: `MEDIA_TABLES`, `MEDIA_TYPE_KEYS`, `OWNER_TABLES` (the read-time resolver and the source of media type keys).
- `app/utils/relation_kinds.py`: the registry `plan_next_kinds.py` is modelled on.
- `app/services/calculation.py`: where `derive_size_groups` runs in the Calculate pipeline.
- `../data-model.md`, `../api.md`, `../options.md`, `../frontend/pages.md`: the table, the endpoints, the plan-scope vocabulary and the Plan page.
