# Visibility enforcement (`enforcement.py`)

Last verified: 2026-12-13

Two gates, always applied together, reading **different axes**: the viewer's
ROLE holds `media_type.<key>` or the whole type disappears; the viewer's
active MODE shows every label the entry carries **and every label on every
group above it**, or the entry disappears. Both run in SQL — filtering in
Python after `limit/offset` would shrink pages and shift the next page's start.

**The group half is a read-time cascade, not a stored copy.** No label row is
written onto anything below a labelled group, so moving an entry, a series or
a franchise changes what hides it at once, and clearing a group's labels
reveals everything it covered. Each tier's condition is built from the one
above it, so the question is spelled once:

| Condition | True when |
|---|---|
| `_collection_hidden(collection_id, hidden)` | the collection carries a hidden label |
| `_franchise_hidden(franchise_id, hidden)` | the franchise carries one, **or** `_collection_hidden` of its `collection_id` |
| `_series_hidden(series_id, hidden)` | the series carries one, **or** `_franchise_hidden` of its `franchise_id`. A series with no franchise answers on its own labels |
| `_hidden_by_label(entry_id, hidden)` | the entry carries one, **or** `_franchise_hidden` of `media.franchise_id`, **or** `_series_hidden` of `media.series_id` |

An entry is asked through its series *in full* — the series' franchise chain
included — as well as through its own franchise. The two normally name the
same franchise; where `media.franchise_id` and `series.franchise_id` disagree,
hiding on either is the direction that cannot leak. Every gate below calls
these conditions — a second spelling is how one of them would end up asking
only part of the question.

| Helper | Use | Behaviour |
|---|---|---|
| `hidden_label_ids(db, viewer)` | building block | ids of labels the viewer's ACTIVE MODE does not carry; `[]` is the common case and every caller short-circuits on it. **No role is exempt** — labels are an object question, and holding a capability does not answer one |
| `apply_entry_visibility(query, model, media_type, db, viewer)` | list routes | `filter(false)` if the type is not held; otherwise `NOT EXISTS` on `_hidden_by_label`: the entry's own labels and every group above it, reached through `media.franchise_id` and `media.series_id` |
| `apply_collection_visibility(query, db, viewer)` / `collection_visible(db, viewer, collection_id)` | collection list and search bucket; collection detail and its writes; the collection assignment routes | `NOT EXISTS` on `_collection_hidden`. A collection has no tier above it, so its own labels are the whole of it; bool callers **404 with their normal not-found message** |
| `apply_franchise_visibility(query, db, viewer)` | franchise list, franchise search bucket | `NOT EXISTS` on `_franchise_hidden` — its own labels and its collection's. No media-type half: a franchise has no type of its own and may hold entries of several |
| `franchise_visible(db, viewer, franchise_id)` | franchise detail and its writes | bool; callers **404 with their normal not-found message** |
| `apply_series_visibility(query, db, viewer)` / `series_visible(db, viewer, series_id)` | series list, search bucket, detail and writes; series-scope plan targets | `NOT EXISTS` on `_series_hidden` — its own labels, its franchise's and that franchise's collection's, reached read-time via `series.franchise_id` |
| `tier_visible(db, viewer, tier_id)` / `require_visible_owner(db, viewer, owner_id, detail)` | note and meme owners | `tier_visible` resolves a collection, franchise or series **from the id**, never from a caller-supplied tier type, and answers True for anything else. `require_visible_owner` is `require_visible_media` plus that tier half, raising the caller's own 404 |
| `apply_owner_visibility(query, db, viewer, *, collection_id_column, franchise_id_column, series_id_column)` / `visible_scope(db, viewer, *, franchise_id, collection_id, series_id)` | orders; the order candidates and the relations scope reads | `apply_owner_visibility` narrows rows owned through three nullable owner columns to those whose owner is visible, each tier with its cascade. `visible_scope` resolves exactly one franchise, collection or series scope to `(franchise_ids, series_ids)`, 404 for a hidden scope, dropping a collection's hidden members; a series resolves to itself and never widens to its franchise |
| `apply_media_visibility(query, db, viewer)` | anything spanning every type at once | The same two gates over the `media` supertable rather than one detail table: the media-type check becomes an `IN` over the types the viewer holds, and the label anti-join is `_hidden_by_label` over `media.system_id`, so the groups above each entry count. `group_counts.py` uses it to count across all twelve types in one query. The query must already select from or join `Media` |
| `entry_visible(db, viewer, media_type, entry_id)` | detail and per-entry sub-routes | bool; callers **404 with their normal not-found message** |
| `filter_visible_pairs(db, viewer, pairs)` | cross-type batches | one query for many `(media_type, id)` pairs. A pair naming a grouping tier passes the media-type half (a tier holds no such permission) and meets the label half as a tier, through that tier's condition above: a `collection`, `franchise` or `series` pair is hidden by its own labels and by every group above it |
| `label_hidden_entry_ids(db, viewer, ids)` | shared-record sub-routes | the ids hidden by a **label** alone, without the media-type half. A person's or character's `/entries` drops these rows whole, group and all, because a label-hidden appearance is a hidden connection; a row withheld only by a type gap is not (see [Shared records](shared-and-gated.md#shared-records)) |
| `drop_hidden_rows(db, viewer, rows, type_attr, id_attr)` | quotes, memes, plan-next | rows are **dropped**, not degraded to `missing=True` (the text itself is the leak; `missing` means "dangling reference, fix it"); rows with no reference are kept |

`viewer=None` returns input untouched everywhere, and that half of the guard
**must stay**: internal callers pass `None` to mean "not a request", and
`_factory._finish(db, entry, viewer=None)` relies on it. No role is exempt:
object scoping lives on the mode axis, which no capability reaches, and
every viewer — the admin included — is narrowed by it. The media-type half
goes through `has()`, because `media_type.*` is a role permission; the admin
holds none, so every type disappears for it.

**404, not 403.** A hidden entry answers exactly as an absent one, so a viewer
cannot enumerate what exists. Admin routes use **401**, never 403, so the SPA
sees one error shape.

## Covered surfaces

| Surface | Where wired |
|---|---|
| media lists, detail (every type, incl. gating) | `app/routers/_factory.py` (`apply_entry_visibility`, `entry_visible`, `gate`) |
| credits for an entry | `routers/credits.py` → 404; hidden entries' credits not counted on person/studio |
| people, characters, character identities, studios, publishers (list, detail, `/entries`, `role-counts`, `role-scopes`, writes) | `routers/person.py`, `character.py`, `character_identity.py`, `studio.py`, `publisher.py` — every read behind its kind's key (`view.person`, the seiyuu list included; `view.character` for characters and identities; `view.studio`; `view.publisher`), then [Shared records](shared-and-gated.md#shared-records); `my_rating` is the viewer's own - see [Ratings and expectations](field-gating.md#ratings-and-expectations-user_rating) |
| option lists (`/api/options/`, `/api/options/{category}`) and option writes | `routers/options.py` (`_visible_options`) — [Shared records](shared-and-gated.md#shared-records) |
| collections (list, detail, writes) | `routers/collection.py` (`apply_collection_visibility`, `collection_visible`) — hidden by its own labels; 404 "Collection not found." on detail, `PUT` and `PATCH`, "Collection not found" on `DELETE` |
| series (list, detail, writes) | `routers/series.py` (`apply_series_visibility`, `series_visible`) — hidden by its own labels or a hidden franchise above it; rating and expectation are the viewer's own, as on franchises and collections - see [Ratings and expectations](field-gating.md#ratings-and-expectations-user_rating) |
| notes for an owner | `routers/note.py` → 404 for a hidden entry, collection, franchise or series owner (`tier_visible`, `require_visible_owner`), and for an entity owner (studio, publisher, person, character, identity) that is missing, is claimed as the wrong entity type, lacks the viewer's view permission (`view.studio`, `view.publisher`, `view.person`, `view.character` - an identity answers to `view.character`) or fails `shared_record_visible` (`_entity_visible`; for an identity, its character's, through `identity_visible`), on reads and writes alike; personal sections - the six highlight sections among them - return only the viewer's own rows (none for a logged-out viewer) |
| quotes (list, grouped, by id) | `routers/quote.py` — every read behind the `quotes_memes` feature (`require_feature_quotes_memes`); the lists filter in SQL before paging (`apply_media_ref_visibility`), the by-id read asks `entry_visible` |
| memes (list, grouped, by id) | `routers/meme.py` — every read behind the `quotes_memes` feature; a meme on a hidden entry, collection, franchise or series is dropped, and a linked quote whose media entry is hidden is left out of a visible meme (speaker, translation, `quote_id`); writes use `require_visible_owner` |
| plan-next rows | `routers/plan_next.py` |
| the Resources page | `routers/resources.py` — every read and write is behind `manage.resources`; past that there is nothing to filter: a node names no entry, franchise or label, so every viewer holding the key reads the whole tree |
| random picker defaults (`/api/random-picker-defaults/{mode}`) | `routers/random_picker_defaults.py` — the read is behind `view.random_picker`, writes `require_manage_catalog` |
| relations `for-entry`, `scope`, `graph` | `routers/media_relation.py` — hidden anchor → 404; a hidden scope (collection, franchise or series) → 404; an edge naming a hidden entry is dropped whole; graph is viewer-filtered |
| a game's choice graph and its marks | `routers/game_choice.py` (`require_visible_media`) — a hidden game → 404 "Game not found." on the read and on every write; graph writes are `require_manage_catalog`, marks need `self.personal_notes` and the read returns only the viewer's own |
| attaching, detaching or clearing an image on a media entry, an entity, a quote or a meme | `routers/images.py` → 404 ("Entry not found." on attach and clear, "Attachment not found." on detach). An entity owner is asked through `shared_record_visible`, a quote through its entry and a meme through its entry or group. On detach an owner that no longer exists is not hidden, so its attachment can still be taken off |
| the image library list and delete | `routers/images.py` → an attachment or cast photo whose owner is hidden is left out of the image, the `owner_type` filter, the cast photo count and the delete refusal's count; an image every use of which is hidden is left out of the list and `total`, and 404s on delete |
| serving a cover image (`/api/covers/{owner_type}/{id}.jpg`) | `routers/covers.py` → 404, with its viewer from `cover_viewer.get_cover_viewer` ([cached for 5 s](viewer.md#the-cover-routes-viewer-cache-cover_viewerpy)). The media type is resolved from the `media` row, never read out of the path: both halves of the pair are caller-supplied there, so trusting the folder would gate an entry under another type's permission. An id naming no `media` row is an entity owner (staff, character, publisher, studio), a shared record asked through `shared_record_visible` (a `character-identity` owner is asked through its character, `identity_visible`); its folder is read from the path, which is safe because the folder names the file |
| orders, their items, addable candidates, follows | `routers/order.py` (`apply_owner_visibility`, `tier_visible`, `resolve_items`, `list_candidate_entries`, `build_release_items`, `apply_media_visibility`) — an order whose owning group is hidden is absent from `/lists` and `/follows` and 404 on its detail, follow and unfollow; candidates for a hidden owner are 404; a built-in order's steps, its `/lists` count and a follower's progress through it leave out every media entry hidden from the viewer, as a hand-built order's steps do |
| search | `routers/search.py` — behind `view.search`; entries, collections, franchises, series and the person/studio/publisher buckets, each bucket carrying the viewer's own ratings as its own list route does ([Ratings and expectations](field-gating.md#ratings-and-expectations-user_rating)). A bucket the viewer may not see has **no key** in `results` (`_viewer_may_search`, `services/domain/search.py`): a media type needs `media_type.<type>` (and a gated one also the mode), `person`, `studio`, `publisher` and `character` need `view.person`, `view.studio`, `view.publisher` and `view.character`; `collection`, `franchise`, `series` and `seasonal` are always present. An empty bucket would still say the type exists, so the key goes. In the SPA the nav search offers a scope only on the same rule, and an entity row or card links through its kind's key |
| own game copies (`/api/me/copies/{media_id}`) | `routers/me_copies.py`, behind `self.list` on the router **and** `entry_visible` on the game or h-game: 404 "Entry not found" for a hidden one, any other type, or none. Reads and writes only the caller's rows (`write_game_copies`), and the entry responses' `copies` are the viewer's own (`attach_own_copies`) |
| own-list reads and writes (`/api/me/list/{media_id}`) | `routers/me_list.py`, behind `self.list` **and** `entry_visible` in `_media_or_404`. Both are needed: the capability gate alone lets an account holding `self.list` rate an entry it cannot see, or a media type it does not hold, by knowing the uuid. Writes follow reads: 404 with the not-found message, never 403 |
| own values on catalogue note rows (`PUT /api/notes/{note_id}/mark`, `POST /api/notes/ng-reset`) | `routers/note.py`, behind `self.personal_notes` **and** the router's `_require_visible_owner` on the note's owner - a media entry, a group, or an entity (person, studio, publisher, character, identity) alike: 404 "Note not found." / "Owner not found." for a hidden one, before any 422 about the values. The NG reset also 404s an entity id named as another entity type. Reads overlay only the viewer's own marks (`note_marks.notes_out`) |
| own highlight group order (`/api/me/highlight-group-order/{media_id}`) | `routers/me_highlights.py`, behind `self.personal_notes` on the router **and** `entry_visible` on the h-comic or h-game: 404 "Entry not found." for a hidden one, any other type, or none. The order is read back on the h-comic and h-game responses as the viewer's own (`highlight_group_order.attach_group_orders`) |
| own ratings (`/api/me/ratings/{owner_type}/{owner_id}`, `/api/me/book-units/{unit_id}`) | `routers/me_ratings.py`, behind `self.list` on the router **and** the owner's own read check (`franchise_visible`, `series_visible`, the kind's view key (`view.studio`, `view.publisher`, `view.person`, `view.character`) plus `shared_record_visible` for an entity, `entry_visible` on the unit's book). Writes follow reads: 404 with the owner's not-found message |
| own favourites (`PUT /api/me/favorites/{kind}/{id}`) | `routers/me_favorites.py`, behind the `favourites` **and** `quotes_memes` features on the router **and** the item's own read check (`entry_visible` on a quote's entry, `drop_hidden_rows` on a meme's owner): 404 "Quote not found." / "Meme not found." for a hidden or missing one. Read back as each quote's and meme's `is_favorite` (`user_favorite.attach_favorites`) |
| account settings (`/api/account/settings`) | `routers/account.py` - a read of the caller's own username and role; no path takes a user id, and there is no write |
| requests and reports (`/api/requests`) | `routers/requests.py` — filing and the caller's own behind `self.requests`, the inbox behind `manage.requests`. Filing checks the target is visible to the filer (404 as missing, `requests._target_visible`); the inbox serves every target unfiltered - see [Accepted residuals](writes-and-notes.md#accepted-residuals) |
| 待補充 Needs Work marks (`/api/needs-work`) | `routers/needs_work.py` — every route behind `manage.requests` on the router. The page (`GET /api/needs-work`) leaves out every mark on an owner the session may not see (`needs_work.grouped`, `filter_visible_pairs`); the one-owner routes ask only that the owner exists - see [Accepted residuals](writes-and-notes.md#accepted-residuals) |
| `data_control` / `system` GETs | behind `require_manage_pipelines` |
| Pull's six authorization tabs (`Users`, `Content Label`, `Media Content Label`, `Franchise Content Label`, `Collection Content Label`, `Series Content Label`) | `routers/data_control.py` passes `may_restore_authz=viewer.has(PERM_ADMIN_AUTHZ)` into `pull.py`. Without it each returns `status: "skipped"` and is named in `unresolved_refs`, so the rest of the restore still lands and the gap is visible. Stops a `manage.pipelines` holder promoting themselves by typing `admin` into the sheet's Users tab. **Backup is not gated** - it writes local -> sheet and cannot change this database |

## The two-spellings trap

`MEDIA_REGISTRY` (router configs, `_factory.py`) uses underscore keys
(`anime_movie`, `tv_show`); `MEDIA_TABLES`/`OWNER_TABLES`
(`app/utils/media_resolver.py`) and every stored `media_type` column use
hyphens (`anime-movie`, `tv-show`). Permissions are keyed on the hyphenated
form. Always pass `spec.owner_type` (hyphenated) into the rbac helpers — a
registry key would never match a grant and would hide the whole type.
