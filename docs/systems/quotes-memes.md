# Quotes and memes

Last verified: 2026-12-08

## What this is for

Quotes are memorable lines pulled from a media entry; memes are pictures or
one-liners that belong to an entry *or* to a whole series, franchise or
collection. They are rows of their own, not a list inside each entry's
`notes` JSONB, which could not be filtered, searched or listed across the
library. They are now two small tables with their own routers, a shared
grouped-feed page component, and admin pickers that resolve the owner
references. This doc covers the tables, the owner-type vocabulary, the
endpoints, how visibility (RBAC) applies, the public pages, the admin tabs,
image storage and the Google Sheets tabs.

## Tables

Both models are in `app/models/quote.py` and `app/models/meme.py`. Column
declaration order is also the Google Sheets column order
(`format_model_for_sheet` walks `__table__.columns`).

### `quote`

| Column | Type | Notes |
|---|---|---|
| `system_id` | UUID PK | |
| `media_id` | UUID, indexed | FK → `media.system_id`, **`ON DELETE SET NULL`**. The entry this line is said in; null on a general quote or on one whose entry was deleted |
| `author_id` | UUID, indexed, nullable | FK → `users.id`, `ON DELETE SET NULL`: a deleted account's quotes stay, unattributed. Who added the line. Quotes are universal — shared, unfiltered, no per-user copies — so this is provenance and nothing else; no read consults it |
| `text` | text | the line itself |
| `translation` | text | |
| `language` | text | free text (`JP / CN / EN` placeholder) |
| `speaker` | text | |
| `original_source` | text | set when the speaker is quoting someone else |
| `episode` | text | where in the work |
| `link` | text | |
| `image_file` | text | file name under `static/quotes/` |
| `tags` | JSONB list | |
| `is_general` | bool | quote is not tied to a specific entry |
| `needs_review` | bool | |
| `sort_index` | float | manual order inside one entry's bucket |
| `remark` | text | |
| `created_at` / `updated_at` | datetime | Taipei time |

### `meme`

| Column | Type | Notes |
|---|---|---|
| `system_id` | UUID PK | |
| `media_id` | UUID, indexed | FK → `media.system_id`, `ON DELETE CASCADE`. Set when the owner is one of the twelve media types |
| `collection_id` / `franchise_id` / `series_id` | UUID, indexed | FK to the matching tier table, `ON DELETE CASCADE`. Set when the owner is a grouping tier. `ck_meme_one_owner` CHECKs that exactly one of the four is set |
| `author_id` | UUID, indexed, nullable | FK → `users.id`, `ON DELETE SET NULL`. Provenance only, as on `quote` |
| `text` | text | one text and/or one image — never a list |
| `image_file` | text | file name under `static/quotes/` (shared folder) |
| `quote_id` | UUID FK → `quote.system_id`, `ON DELETE SET NULL`, **unique** | set when the meme's text *is* a quote |
| `episode`, `link` | text | |
| `sort_index` | float | |
| `remark` | text | |
| `created_at` / `updated_at` | datetime | |

**Both owner references are real foreign keys**, through the `media`
supertable and the three tier tables — not the `(media_type, entry_id)` /
`(owner_type, owner_id)` pairs the API still speaks. The database cleans up
after a delete, and the two tables do it differently on purpose:

- **`quote.media_id` is `SET NULL`, not `CASCADE`**, and that is the point:
  a quote carries its own text, translation, speaker and episode, so deleting
  an entry must never destroy hand-written content. The quote survives,
  unattached. That is not the same as a deliberately general quote — `is_general`
  is its own flag.
- **`meme`'s four owner columns are `CASCADE`**, so a deleted owner takes its
  memes with it and `missing: true` never appears on one.
- A **dangling** reference can no longer exist on either table: an id that
  points at nothing is not representable. What a deleted entry leaves behind is
  an *unattached* quote — `media_id` NULL — which `entry_ref_for` reports as
  `missing: true` exactly as it reports a general quote, since neither names an
  entry. So the flag survives, but it now means "no entry", not "broken
  pointer".

The API still speaks the old pair, and nothing in the SPA or the sheet changed:
`quote.entry_id` is a **synonym** for `media_id` (readable, writable,
filterable) and `quote.media_type` is a read-only `column_property` off the
`media` row (`app/models/__init__.py`), so the two can no longer disagree — the
old pair could store `media_type="manga"` beside an anime's `entry_id` and
nothing would object. `meme.owner_type` / `owner_id` are the same idea as
read-only properties over its four columns, exactly as `note`'s are.

`quote_id` was always a real FK because it points at exactly one table; its
`unique=True` is what guarantees a quote belongs to at most one meme.

## Owner types

Defined in `app/utils/media_resolver.py` and mirrored in the frontend pickers.

| Registry | Keys | Used by |
|---|---|---|
| `MEDIA_TABLES` | `anime`, `anime-movie`, `movie`, `tv-show`, `cartoon`, `manga`, `book`, `comic`, `game` | `quote.media_type` (derived from `media_id`) |
| `TIER_TABLES` | `series`, `franchise`, `collection` (`is_tier=True`) | — |
| `OWNER_TABLES` = both | all twelve | `meme.owner_type` (derived from its four owner columns) |

The stored key doubles as the frontend `MEDIA_CONFIG` key (hyphenated
spelling), so no translation table exists. Every owner has a page, so
`owner_nav_path` is set whenever the owner resolves (`/series/<uuid>` for a
series); tiers have no cover column, so `owner_is_tier` tells the UI to skip
the thumbnail.

Quotes are entry-only. A meme owned by a tier therefore cannot link a quote,
and `MemeForm` hides the quote control for tier owners.

## Endpoints

Routers: `app/routers/quote.py` (`/api/quote`) and `app/routers/meme.py`
(`/api/meme`). Reads need the caller's account to have the `quotes_memes`
feature switched on (`require_feature_quotes_memes`,
`app/services/rbac/features.py`) — a per-account switch on the Users page
that only a `user` or `super` account can hold. A guest, a shared account
and the admin account never read them. Writes
need `manage.catalog`. The SPA asks the same feature through `hasFeature`
for the `/quote` and `/meme` routes, their nav rows, and the Quotes and
Memes sections of a detail page
([authorization.md](../authorization.md#per-account-feature-switches)).

### Quotes

| Method | Path | Notes |
|---|---|---|
| GET | `/api/quote/` | filters `media_type`, `entry_id`, `is_general`, `is_favorite` (the viewer's own), `needs_review`, `tag`, `search_query` (text, translation, speaker, original_source); `limit` ≤ 2000 (default 500), `offset`; newest first; returns `QuoteResolved[]` |
| GET | `/api/quote/grouped` | same filters minus `entry_id`; `limit` ≤ 5000 (default 2000); ordered by media_type, entry_id, `sort_index` NULLS LAST, created_at; returns `QuoteGroup[]` — one bucket per entry with the resolved header |
| GET | `/api/quote/{quote_id}` | 404 if the row is missing **or** its entry is hidden from the viewer |
| POST | `/api/quote/` | admin; `media_type` validated against `MEDIA_TABLES` → 400 on unknown; 422 "A quote needs text or an image." when neither `text` nor `image_file` holds anything (whitespace counts as empty) |
| PUT / PATCH | `/api/quote/{quote_id}` | admin; PATCH follows the shared `_patching.py` rules; the same 422 when the quote as it would be saved — the stored values with the edit applied — has neither text nor an image |
| DELETE | `/api/quote/{quote_id}` | admin; not recorded in Data History; `image_file` is left on disk |

`QuoteResolved` adds `missing`, `entry_display_name`, `cover_image_file`,
`cover_image_focus`, `franchise_id`, `entry_nav_path` and `meme_id`. `meme_id` is a reverse lookup
on `meme.quote_id` (`_meme_membership`), never stored on the quote, so there
is no second copy to keep in sync.

### Memes

| Method | Path | Notes |
|---|---|---|
| GET | `/api/meme/` | filters `owner_type`, `owner_id`, `is_favorite` (the viewer's own), `search_query`; `limit`/`offset` as quotes; returns `MemeResolved[]` |
| GET | `/api/meme/grouped` | one `MemeGroup` per `(owner_type, owner_id)` with resolved owner header |
| GET | `/api/meme/{meme_id}` | 404 if missing or owner hidden |
| POST | `/api/meme/` | admin; `owner_type` validated against `OWNER_TABLES` → 400; 422 "A meme needs an owner." with no `owner_id`, before the database; 422 "A meme needs text or an image." when neither holds anything (whitespace counts as empty); `quote_id` already owned by another meme → 400 with the other meme's id (`_quote_conflict`); an IntegrityError (quote missing / already linked) → 400 |
| PUT / PATCH | `/api/meme/{meme_id}` | admin; same checks, excluding the meme itself from the conflict lookup; the owner and text-or-image checks run on the meme as it would be saved (stored values with the edit applied) |
| DELETE | `/api/meme/{meme_id}` | admin; the linked quote is **not** deleted; image left on disk |

`MemeResolved` folds in `quote_speaker` and `quote_translation` from the
linked quote - only when the viewer may see that quote's media entry; a linked
quote on a hidden media entry is left out whole, `quote_id` included - plus `owner_display_name`, `owner_label` (`"Anime"`,
`"Franchise"`, …), `owner_is_tier`, `cover_image_file`, `cover_image_focus`, `franchise_id`,
`owner_nav_path`, `missing`.

Grouping is done server-side because only the server can turn a
`(type, id)` pair into a name and cover.

### Favourites

Whether a quote or a meme is a favourite is **each account's own**, in
`user_favorite`, and a granted feature (`favourites`). Every response's
`is_favorite` is the viewer's own (`services/domain/user_favorite.py`,
`attach_favorites`) and false for anyone without the feature - a guest, the
admin, an account with the switch off. The `is_favorite` filter asks the
same rows. The catalogue writes do not carry the field (a key sent is
ignored); the one write is

| Method | Path | Notes |
|---|---|---|
| PUT | `/api/me/favorites/{kind}/{id}` | `kind` `quote` or `meme`; body `{"is_favorite": bool}`; idempotent; behind the `favourites` and `quotes_memes` features (401 without either); 404 for a missing item or one whose entry or owner the caller cannot see |

Deleting the quote, the meme or the account deletes the favourite with it.

## Visibility

Quotes and memes carry their own text, so hiding the referenced entry is not
enough — the row itself is the leak.

Quote lists (`/api/quote/`, `/api/quote/grouped`) filter in the query, before
`limit` / `offset`, with `apply_media_ref_visibility(query, db, viewer,
Quote.media_id)`: a quote with no media entry is kept, one whose media entry is
of a type the role lacks or carries a hidden label (its own or a group's above
it) is dropped. So a hidden quote never takes a place on a page, and every page
is full. The same filter decides which linked quotes a meme read may show
(`_hydrate_quotes`).

Meme reads call `drop_hidden_rows(db, viewer, rows, type_attr, id_attr)` from
`app/services/rbac/enforcement.py`:

- A `None` viewer — an internal caller, not a request — gets everything. No
  role is exempt.
- Otherwise the distinct `(type, id)` pairs are checked with
  `filter_visible_pairs` and rows whose pair is hidden are **dropped**, not
  degraded to `missing: true` (the UI reads `missing` as "dangling reference,
  go fix it", which would be a lie).
- Rows with no reference at all (general quotes) belong to no entry and are
  always kept.
- Detail endpoints turn a dropped row into a plain 404, matching the
  hidden-equals-missing rule in `authorization.md`.

## Public pages

| Route | File | Feed |
|---|---|---|
| `/quote` | `frontend/src/pages/public/Quotes.jsx` | `GET /api/quote/grouped` |
| `/meme` | `frontend/src/pages/public/Memes.jsx` | `GET /api/meme/grouped` |

Both render through `components/layout/GroupedEntryPage.jsx` and differ only
in their row component and filter bar. Filters are applied server-side (media
type / owner type, general-only, favourites-only, needs-review, search) so the
grouped shape and entry headers stay intact; the React Query keys are
`["quotes-grouped"]` and `["memes-grouped"]`. When an admin is logged in each
row offers inline edit (PATCH) and delete, via `endpoints.quotes.*` /
`endpoints.memes.*` in `frontend/src/api/endpoints.js`. The favourites-only
filter and each row's star - on these pages and in the notes page's Quotes
and Memes sections - show only for an account holding the `favourites`
feature (`components/ui/FavoriteStar.jsx`); see [Favourites](#favourites).

## Admin UI

| Page | Tab | Component |
|---|---|---|
| Add | `quote` | `pages/add-tabs/QuoteAddTab.jsx` → `POST /api/quote/` |
| Add | `meme` | `pages/add-tabs/MemeAddTab.jsx` → `POST /api/meme/` |
| Modify / Delete | `quote` | `pages/modify-tabs/QuoteManageTab.jsx` (one component, `mode` prop) |
| Modify / Delete | `meme` | `pages/modify-tabs/MemeManageTab.jsx` (same pattern) |

`mode="modify"` lists on mount and filters per keystroke. `mode="delete"`
queries nothing until there is a search (debounced 250 ms) or a picked entry
or owner, and says so in its empty state - see
[../frontend/admin-pages.md](../frontend/admin-pages.md#delete-deletejsx).

### Pickers and forms (`frontend/src/components/forms/`)

| Component | Role |
|---|---|
| `ComboBox` | generic search-or-type control. Contract: `items: [{id,label}]`, `selectedId`, `inputText`, **`onSelect(id, label)`** when an existing item is picked, `onType(text)`, `onClear()`, `allowNew`, `required`. |
| `QuoteEntryPicker` | media-type `<select>` (`MEDIA_TYPE_OPTIONS`, nine keys) + a `ComboBox` over that type's list from `useMediaList`; calls `onChange(mediaType, id)`. Loads only the chosen type so admin pages don't fetch every library up front. |
| `MemeOwnerPicker` | same shape but `OWNER_TYPE_OPTIONS` (twelve keys, `tier` flag) and exports `isTierOwner()`. |
| `QuoteForm` | field editor; exports `emptyQuote()` and `toQuotePayload()`. |
| `MemeForm` | field editor; exports `emptyMeme()` / `toMemePayload()`. Given `ownerType`/`ownerId` it lists that entry's quotes (`endpoints.quotes.byEntry`) in a `ComboBox` for `quote_id`, and offers "create a quote from this text" which POSTs a quote for the same entry and links it. Hidden for tier owners. |

## Images

Both `QuoteForm` and `MemeForm` edit the image through
`components/forms/ImagePicker.jsx`: upload
(`POST /api/images`) and attach (`POST /api/images/{id}/attach`,
`owner_type` `quote` or `meme`) are two separate calls the picker makes in
sequence, and the image library (`docs/data-model.md#image-library`) is the
source of truth. `image_file` is kept written-through by attach/detach for
every existing reader, and holds one of two shapes: a bare file name under
`static/quotes/` — placed by hand, pre-dating upload, `app/main.py` still
creates the folder at startup — or `library/<checksum>.jpg` for anything
attached through the picker. `getQuoteImageUrl()` in
`frontend/src/lib/covers.js` resolves a `library/`-prefixed value to
`/static/<value>` on every host; a bare legacy file name still resolves to
`/static/quotes/<file>` only on localhost and `null` otherwise, a hold that
existed only because there was no way to get a file onto the machine at all.
Deleting a quote or meme never touches the file or its library row — the
image stays in the library, unattached.

A brand-new quote or meme has no `system_id` until first saved, so
`ImagePicker` cannot attach yet; it uploads anyway and hands the form the
storage key, which the form persists on the create `POST` itself. Once the
row exists, a picker call that fails — an unsupported owner type, for
instance — surfaces as an error rather than being swallowed. `quote` and
`meme` carry no content label of their own, so attach, detach and clear ask
whether the quote's entry, or the meme's entry or group, is visible (see
`docs/authorization.md`).

**A quote or meme always holds text, an image, or both.** Text only and
image only are both fine; neither is refused with 422 on create and on every
edit, checked against the record as it would be saved
(`app/services/domain/quote_meme_content.py`). For the same reason, taking
the image off a quote or meme with no text — detach
(`DELETE /api/images/{id}/attach/{attachment_id}`) or the picker's Remove
(`DELETE /api/images/owners/{owner_type}/{owner_id}/{role}`) — is a 422; add
text first. Pull keeps what the sheet holds.

## Google Sheets

`app/services/pipelines/tabs.py` registers `SheetTab("Quote", …)` then
`SheetTab("Meme", …)` — memes name quotes, so they are imported after them.
Parsers are `parse_quote_from_sheet` / `parse_meme_from_sheet`. On Pull
(`pipelines/pull.py`) an id-less row is matched on `(media_id, text)` for
quotes and on the owner column plus `text` for memes — neither has a name of
its own to match on — so re-importing the same sheet updates rather than
duplicates. The **tab headers are unchanged**: the sheet still carries the
`(media_type, entry_id)` and `(owner_type, owner_id)` pair a human reads during
an environment switch, and the parser translates it onto the columns (a Meme
row's pair is renamed to `_legacy_*` on the way in). The author travels as
`username` in place of `author_id`, whose uuid is minted per database, and Pull
resolves it back to the local account. A blank `username` is an unattributed
row and restores with `author_id` null; a row whose author is unknown here, or
a sheet with no `username` column, falls back to the installation owner
rather than failing — and with no owner either is skipped and reported as
`no installation owner` ([google-sheets.md](../external-sources/google-sheets.md#the-installation-owner));
a sheet written before the column existed is resolved by
its `author_id` uuid first. Blank timestamp
cells parse to `None`, which is why `created_at`/`updated_at` are optional in
the response schemas.

Favourites travel on their own **User Favorite** tab, after Meme, by
`username` - see [google-sheets.md](../external-sources/google-sheets.md). An old backup's
`is_favorite` column on the Quote and Meme tabs is filed as the installation
owner's favourites.

## Related

- `authorization.md` — `drop_hidden_rows`, 404-not-403.
- `systems/notes.md` — the notes registry that quotes were carved out of.
