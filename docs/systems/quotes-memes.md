# Quotes and memes

Last verified: 2026-12-10

Rules: [R17](../business-logic/R17-notes-quotes-memes.md#quotes-and-memes).

## What this is for

Quotes are memorable lines pulled from a media entry; memes are pictures or
one-liners that belong to an entry *or* to a whole series, franchise or
collection. They are rows of their own, not a list inside each entry's
`notes` JSONB, which could not be filtered, searched or listed across the
library.

## Tables

Models: `app/models/quote.py` and `app/models/meme.py`. Every column and
constraint is in
[data-model/notes-quotes-resources.md](../data-model/notes-quotes-resources.md#quote)
([`meme`](../data-model/notes-quotes-resources.md#meme)).

- `author_id` on both is provenance only: quotes and memes are universal -
  shared, unfiltered, no per-user copies - and no read consults the author.
- `image_file` is a file name under `static/quotes/` (the folder is shared by
  both) or a library key ([Images](#images)).
- A meme holds one text and/or one image, never a list. `meme.quote_id` is set
  when the meme's text *is* a quote; it is a real FK because it points at
  exactly one table, and its `unique=True` is what guarantees a quote belongs to
  at most one meme.

**Both owner references are real foreign keys**, through the `media`
supertable and the three tier tables — not the `(media_type, entry_id)` /
`(owner_type, owner_id)` pairs the API speaks. The database cleans up
after a delete, and the two tables do it differently on purpose:

- **`quote.media_id` is `SET NULL`, not `CASCADE`**, and that is the point:
  a quote carries its own text, translation, speaker and episode, so deleting
  an entry must never destroy hand-written content. The quote survives,
  unattached. That is not the same as a deliberately general quote — `is_general`
  is its own flag.
- **`meme`'s four owner columns are `CASCADE`**, so a deleted owner takes its
  memes with it and `missing: true` never appears on one.
- A **dangling** reference cannot exist on either table: an id that
  points at nothing is not representable. What a deleted entry leaves behind is
  an *unattached* quote — `media_id` NULL — which `entry_ref_for` reports as
  `missing: true` exactly as it reports a general quote, since neither names an
  entry. So the flag means "no entry", not "broken
  pointer".

The API speaks an `entry_id` / `media_type` pair over the one column:
`quote.entry_id` is a **synonym** for `media_id` (readable, writable,
filterable) and `quote.media_type` is a read-only `column_property` off the
`media` row (`app/models/__init__.py`), so the two cannot disagree.
`meme.owner_type` / `owner_id` are the same idea as read-only properties over
its four columns, exactly as `note`'s are.

## Owner types

Defined in `app/utils/media_resolver.py` and mirrored in the frontend pickers.

| Registry | Keys | Used by |
|---|---|---|
| `MEDIA_TABLES` | the twelve media types | `quote.media_type` |
| `TIER_TABLES` | `series`, `franchise`, `collection` (`is_tier=True`) | — |
| `OWNER_TABLES` = both | all fifteen | `meme.owner_type` |

The stored key doubles as the frontend `MEDIA_CONFIG` key (hyphenated
spelling), so no translation table exists. Every owner has a page, so
`owner_nav_path` is set whenever the owner resolves; tiers have no cover column,
so `owner_is_tier` tells the UI to skip the thumbnail.

Quotes are entry-only. A meme owned by a tier therefore cannot link a quote,
and `MemeForm` hides the quote control for tier owners.

## Endpoints

Routers: `app/routers/quote.py` (`/api/quote`) and `app/routers/meme.py`
(`/api/meme`). Every endpoint, its filters, response fields and refusals:
[api/quotes-memes-resources.md](../api/quotes-memes-resources.md).

**Gates.** Writes need `manage.catalog`. Reads need the caller's account to
have the `quotes_memes` feature switched on (`require_feature_quotes_memes`,
`app/services/rbac/features.py`) — a per-account switch on the Users page that
only a `user` or `super` account can hold. A guest, a shared account and the
admin account never read them. The SPA asks the same feature for the `/quote`
and `/meme` routes, their nav rows, and the Quotes and Memes sections of a
detail page
([authorization/permissions.md](../authorization/permissions.md#per-account-feature-switches)).

**Paging and order.**

- The plain lists return 500 rows unless `limit` (≤ 2000) says otherwise,
  newest first.
- `/grouped` returns 2000 unless `limit` (≤ 5000) says otherwise. Quotes are
  read by media type, entry, `sort_index` (NULLS LAST) and creation time; memes
  by owner, then the same two.
- Grouping is done server-side because only the server can turn a `(type, id)`
  pair into a name and cover.

**Two links resolved on read.**

- A quote's `meme_id` is a reverse lookup on `meme.quote_id`, never stored on
  the quote, so there is no second copy to keep in sync.
- A meme folds in its linked quote's `quote_speaker` and `quote_translation`
  only when the viewer may see that quote's media entry. A linked quote on a
  hidden media entry is left out whole, `quote_id` included.

**Refusals the API page does not spell out.** A quote already owned by another
meme is a 400 with the other meme's id; the conflict lookup leaves out the meme
being edited. A meme detail is 404 when missing or when its owner is hidden, a
quote's when missing or when its entry is hidden.

### Favourites

Whether a quote or a meme is a favourite is **each account's own**, in
`user_favorite`, and a granted feature (`favourites`). How `is_favorite` is read
and filtered is in
[api/quotes-memes-resources.md](../api/quotes-memes-resources.md#quote--apiquote);
the one write, with its gates and 404s, is
[`PUT /api/me/favorites/{kind}/{id}`](../api/personal.md#my-favourites--apime).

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

`/quote` and `/meme`. What they filter by and what a row offers:
[frontend/pages/other-pages.md](../frontend/pages/other-pages.md#quotes--quote--memes--meme).
Filters are applied server-side so the grouped shape and the entry headers stay
intact.

## Admin UI

The Add page's `quote` and `meme` tabs create
(`pages/add-tabs/QuoteAddTab.jsx`, `MemeAddTab.jsx`); the Modify and Delete
pages share one component each (`pages/modify-tabs/QuoteManageTab.jsx`,
`MemeManageTab.jsx`). Modify lists at once and filters as you type; Delete lists
nothing until there is a search or a picked entry or owner
([frontend/admin-pages/delete.md](../frontend/admin-pages/delete.md#quote-and-meme-tabs)).

### Pickers and forms (`frontend/src/components/forms/`)

- **`QuoteEntryPicker`**: a media type, then search-or-type over that type's
  list. It offers the eight mainstream types but not game, and loads only the
  chosen type, so admin pages don't fetch every library up front.
- **`MemeOwnerPicker`**: the same, over those eight and the three tiers.
- **`QuoteForm`**, **`MemeForm`**: the field editors. Given an owner, `MemeForm`
  lists that entry's quotes to link, and offers "create a quote from this text",
  which POSTs a quote for the same entry and links it. Both are hidden for a
  tier owner.

## Images

Both forms edit the image through `components/forms/ImagePicker.jsx`
([how it uploads and attaches](../frontend/components/forms.md#imagepicker)),
and the [image library](../data-model/images.md) is the source of truth.

- `image_file` is kept written-through by attach and detach for every reader. It
  holds a bare file name under `static/quotes/` - placed by hand; `app/main.py`
  creates the folder at startup - or a library key, `library/<checksum>.jpg`, for
  anything attached through the picker.
- `getQuoteImageUrl()` in `frontend/src/lib/covers.js` resolves a
  `library/`-prefixed value to `/static/<value>` and a `covers/`-prefixed one to
  `/api/<value>` on every host; a bare file name resolves to
  `/static/quotes/<file>` only on localhost and `null` otherwise.
- Deleting a quote or meme never touches the file or its library row — the
  image stays in the library, unattached.
- A brand-new quote or meme has no `system_id` until first saved, so the picker
  uploads without attaching and hands the form the storage key, which the form
  persists on the create `POST` itself.
- `quote` and `meme` carry no content label of their own, so attach, detach and
  clear ask whether the quote's entry, or the meme's entry or group, is visible
  ([authorization/enforcement.md](../authorization/enforcement.md)).

**A quote or meme always holds text, an image, or both.** Text only and
image only are both fine; neither is refused with 422 on create and on every
edit, checked against the record as it would be saved
(`app/services/domain/quote_meme_content.py`). For the same reason, taking
the image off a quote or meme with no text — detach
(`DELETE /api/images/{id}/attach/{attachment_id}`) or the picker's Remove
(`DELETE /api/images/owners/{owner_type}/{owner_id}/{role}`) — is a 422; add
text first. Pull keeps what the sheet holds.

## Google Sheets

The Meme tab follows the Quote tab, because memes name quotes. Parsers are
`parse_quote_from_sheet` / `parse_meme_from_sheet`.

- On Pull an id-less row is matched on `(media_id, text)` for quotes and on the
  owner column plus `text` for memes — neither has a name of its own to match
  on — so re-importing the same sheet updates rather than duplicates.
- The tabs carry the owner columns themselves: `media_id` on Quote, the four
  owner columns on Meme. A sheet carrying the `(media_type, entry_id)` or
  `(owner_type, owner_id)` pair still Pulls.
- The author travels as `username` in place of `author_id`, whose uuid is minted
  per database, and Pull resolves it back to the local account.
  - A blank `username` is an unattributed row and restores with `author_id`
    null.
  - A row whose author is unknown here, or a sheet with no `username` column,
    falls back to the installation owner rather than failing, and with no owner
    either is skipped and reported as `no installation owner`
    ([google-sheets.md](../external-sources/google-sheets.md#the-installation-owner)).
  - A sheet carrying `author_id` instead is resolved by that uuid first.
- Blank timestamp cells parse to `None`, which is why
  `created_at`/`updated_at` are optional in the response schemas.
- Favourites travel on their own **User Favorite** tab, after Meme, by
  `username`. An `is_favorite` column on the Quote and Meme tabs is filed as the
  installation owner's favourites
  ([tabs-personal.md](../external-sources/google-sheets/tabs-personal.md)).

## Related

- `authorization.md` — `drop_hidden_rows`, 404-not-403.
- `systems/notes.md` — the notes registry.
