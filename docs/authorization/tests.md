# Tests

Last verified: 2026-12-13

Refusals are tested beside a mirror — the same call from an account
or a mode that gets through — and with rows, labels or files that make refusal
possible. Those fixtures (`nsfw_label`, `hidden_anime`, a populated table) are
load-bearing: see
[Tests that pass for the wrong reason](../testing/pitfalls.md).

## Roles and permissions

| File | Covers |
|---|---|
| `tests/unit/test_rbac_permissions.py` | catalog, naming, `split_perm` |
| `tests/unit/test_rbac_viewer.py` | `Viewer.has` as plain membership, the admin holding no permission nobody granted, guest |
| `tests/api/test_rbac_core.py` | seed idempotence, `/me` never raises, deleted-user and de-admined tokens rejected |
| `tests/api/test_rbac_admin_api.py` | roles, users and labels routes, 409/422 guards |
| `tests/api/test_role_locks.py` | the lock table and its three readers; the admin row wholly fixed |
| `tests/api/test_fixed_roles.py` | exactly five roles, no route creates or deletes one, an unknown name locked out of everything, `shared`'s and `user`'s locks, boot reconciling locked grants and the gated types both ways |
| `tests/api/test_users_router.py` | `/users`' role guards: 422 for any role but `user` / `super`, 409 on the admin's and a shared account's role, delete and access modes |
| `tests/api/test_admin_not_root.py` | the admin is not root: refused every catalogue read and write, option write, catalogue note and other people's personal notes (404); reaches each of its own pages; has no mode, takes none and cannot be deleted |
| `tests/api/test_admin_page_permissions.py` | each of the four admin-page keys opens its own page alone; form and picker defaults and every `/api/options` write stay on `manage.catalog` |
| `tests/api/test_admin_compat.py` | every route, enumerated from the app itself, stays gated by a capability, so one that loses its guard in a refactor fails here |
| `tests/api/test_capability_dependencies.py` | the capability gates answer 401, never 403 |
| `tests/api/test_catalog_router_gates.py` | one representative route per router family, pinning that the *right* capability was chosen |
| `tests/api/test_no_bare_admin_permission.py` | no bare `admin` permission in `static_catalog()`, and no module imports a single all-powerful admin dependency |
| `tests/api/test_view_permissions.py` | the `view` family: the seven keys and their seed defaults, each key opening exactly its own reads, entity writes needing `manage.catalog` and not the read; ratings, expectations and remarks the viewer's own |
| `tests/api/test_view_random_picker.py`, `test_view_statistics.py` | the two locked `view.*` keys: the locks, the seed following them, 409 on a save that disagrees, and who reads the route |
| `tests/api/test_account_features.py` | the feature switches: quotes and memes with and without one, `/me`'s `features`, 409 on a shared or admin account, a stored switch on a shared account opening nothing |
| `tests/api/test_shared_accounts.py` | the two shared accounts: what the seed creates, restores and leaves alone; what one may do; narrowing free, widening with the password, nothing past the ceiling |

## Modes and labels

| File | Covers |
|---|---|
| `tests/api/test_mode_ceiling.py` | `set_mode_ceiling`'s refusals, denial pruning, a switch above the ceiling 404, a live override above a just-lowered ceiling resolving nothing, `/me`'s modes, a denial applying in every mode, the three `ck_users_mode_*` constraints |
| `tests/api/test_user_mode_constraint.py` | `ck_users_mode_keys`: no account can be given a mode that does not exist |
| `tests/api/test_labels_in_code.py` | the six labels and their lowest modes, each mode containing the one below, restricted sources withheld in `safe`, the absent create/delete/regrant routes, who reads the reference, `ensure_labels` |
| `tests/api/test_group_content_labels.py` | labels on collections and series and the cascade, moving a franchise out of a labelled collection, lists and search, per-tier assignment and its refusals, the reference counting each tier |
| `tests/api/test_person_carries_no_labels.py` | a person carries no labels: no table, route, response field, count or sheet tab |

## Visibility

| File | Covers |
|---|---|
| `tests/api/test_visibility.py` | label hiding on lists and detail — asserts on `response.text`, so an id cannot leak through any field |
| `tests/api/test_visibility_aggregates.py` | quotes, memes, credits, notes, plan, relations, orders, person counts |
| `tests/api/test_visibility_graph.py` | `/graph` filtering |
| `tests/api/test_media_type_gating.py` | a whole type disappears, 404 on detail |
| `tests/api/test_order_hidden_owner.py` | an order owned by a hidden group is absent from every order route; a hidden relations scope is 404 |
| `tests/api/test_shared_record_visibility.py` | the shared-record rule, for every kind: hidden, kept visible by one connection, no connections, a type gap hiding nothing, entity photos, notes on a hidden series, scope connections through a gated type registered for the test (`manga` pointed at `nsfw`), independent of h-comic |
| `tests/api/test_cover_images_are_gated.py` | a hidden entry's cover 404s, the lying-folder case, and `/static/covers/` not answering. The written file is load-bearing: a missing one 404s too |
| `tests/api/test_cover_viewer_cache.py` | a warm cover request runs no viewer query (by statement count); one session lends nothing to another; labelling, denials and deleted accounts reach the next request; an unbumped change expires on the TTL; an entry never outlives its token; an answer resolved across a bump is not kept |
| `tests/api/test_resources.py` | the Resources page refused without `manage.resources`, read and write |
| `tests/unit/test_field_groups.py` | every declared column and link field exists |
| `tests/api/test_field_gating.py` | link and source stripping; the narrowest viewer still gets credits, both timestamps and `system_id`; a probe group keeps the copy-not-setattr rule tested with no real column group left |

## Gated types

| File | Covers |
|---|---|
| `tests/api/test_h_comic_entries.py`, `test_hentai_entries.py`, `test_h_game_entries.py` | per type: the label stamped on every write path and refused removal (422), narrow modes 404 and absent from list and search while `unrestricted` sees it, its franchise family. H-game's adds CRUD, the vocabularies, the DLC chain and purchase records |
| `tests/api/test_h_comic_shared_records.py`, `test_hentai_shared_records.py`, `test_h_game_shared_records.py` | people, clubs, studios, characters and vocabulary values connected only to the type are hidden; `/api/constants`, the notes registry and the external-API catalogue leave it out; a session seeing one gated type but not the other |
| `tests/api/test_mal_search_routes.py`, `test_mal_prefill_routes.py` | the hentai and h-comic MAL picker and prefill: 404 in every narrow mode for a `manage.catalog` account, with no call reaching Tenrai. Each refusal first asserts the type's label row exists |
| `tests/api/test_franchise_family.py`, `test_franchise_families.py` | a `franchise_id` of another family refused on create, `PUT` and `PATCH`, both directions; a type list spanning two families refused; which restricted combinations are accepted and the labels they carry |
| `tests/unit/test_search_gated_buckets.py` | every gated type's `SearchBuckets` field defaults to absent, so a new gated type cannot put its key back |

## Personal data

| File | Covers |
|---|---|
| `tests/api/test_private_user_data.py` | no profile, community or settings-write route; an `author` parameter ignored; `sources_restricted` the only field group; an older Users tab carrying `list_is_public` Pulls cleanly |
| `tests/api/test_note_scope_reads.py`, `test_note_scope_writes.py` | personal note sections filter by author, catalogue sections do not; who may write which |
| `tests/api/test_user_rating.py`, `test_user_rating_sheets.py` | two accounts rating one row each read their own, a guest null; writes refused without `self.list` change nothing; writes follow reads; merges move rows; the two Sheets tabs |
| `tests/api/test_guest_has_no_list.py` | a guest reads no status, rating or progress; a personal-column filter matches nothing rather than cross-joining; `installation_owner_id` answers the flag holder over every fallback |
| `tests/api/test_viewer_user_id.py` | `Viewer.user_id`, and that `acting_user_id` does **not** fall back |
| `tests/api/test_owner_not_admin.py` | no admin-role account is the installation owner, on any path that writes the flag or a role |
| `tests/api/test_pull_users_first.py` | Pull All restores the Users tab before every tab that files rows under the installation owner |
| `frontend/src/components/info/ScoreBlock.test.jsx` | the "Last updated" figure is dropped, not blanked to `—` |
| `frontend/src/components/tracker/trackerGuard.test.jsx` | the "My tracker" card is withheld from a logged-out visitor |
