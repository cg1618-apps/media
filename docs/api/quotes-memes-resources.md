# API: quotes, memes and resources

Last verified: 2026-12-16

## Quote — `/api/quote`

Memorable lines attached to a media entry. Reads need the caller's account to
have the `quotes_memes` feature switched on, which only a `user` or `super`
account can hold; every write needs `manage.catalog`.

| Method   | Path            | Auth   | Description                                                                                                                                                                                    |
| -------- | --------------- | ------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `GET`    | `/`             | feature `quotes_memes` | List quotes. Optional params: `media_type`, `entry_id`, `is_general`, `is_favorite` (the viewer's own favourites), `needs_review`, `tag`, `search_query`, `limit` (≤2000), `offset`. Newest first.                     |
| `GET`    | `/grouped`      | feature `quotes_memes` | The Quote page feed: quotes bucketed by entry, each bucket carrying its resolved entry header. Same filters minus `entry_id`. Named entries sort first; unresolvable ones sink to the bottom.    |
| `GET`    | `/{quote_id}`   | feature `quotes_memes` | One quote with its entry's display data.                                                                                                                                                        |
| `POST`   | `/`             | Admin  | Create. Body: `QuoteCreate`. 400 on an unknown `media_type`; 422 "A quote needs text or an image." when neither `text` nor `image_file` holds anything (whitespace is empty). PUT and PATCH answer the same 422 when the quote as it would be saved has neither.                                                                                                                                    |
| `PUT`    | `/{quote_id}`   | Admin  | Full update. Body: `QuoteUpdate`.                                                                                                                                                               |
| `PATCH`  | `/{quote_id}`   | Admin  | Partial update (inline edits). Body: raw JSON dict. `is_favorite` is not a column; the viewer's own is written through `PUT /api/me/favorites/quote/{id}`.                                         |
| `DELETE` | `/{quote_id}`   | Admin  | Delete. Not recorded in Data History. `image_file` is left alone — quote images are hand-managed local files.                                                                        |

**Response models:** `QuoteResponse`, `QuoteResolved` (adds `missing`,
`entry_display_name`, `cover_image_file`, `cover_image_focus`, `franchise_id`, `entry_nav_path`, and
a derived `meme_id` when the quote is also a line of a meme),
`QuoteGroup` (an entry header plus its `quotes`).

**Entry resolution.** A quote points at its media entry by `media_id`, a
foreign key to `media` (`ON DELETE SET NULL`), read as the
`(media_type, entry_id)` pair, and every read enriches rows through
`app/utils/media_resolver.py`. That issues one query per media type present,
never one per quote. A quote whose entry no longer resolves comes back with
`missing: true` rather than being dropped, so the row stays fixable.

`search_query` searches `text`, `translation`, `speaker`, and `original_source`.
`tag` uses JSONB containment against the `tags` list.

---

## Meme — `/api/meme`

Jokes, catchphrases and running gags attached to a media entry. A sibling of
Quote with its own shape: one text, one image, or one of each.
Reads need the `quotes_memes` feature, as Quote's do; every write is
admin-only.

| Method   | Path           | Auth   | Description                                                                                                                                       |
| -------- | -------------- | ------ | -------------------------------------------------------------------------------------------------------------------------------------------------- |
| `GET`    | `/`            | feature `quotes_memes` | List memes. Optional params: `owner_type`, `owner_id`, `is_favorite` (the viewer's own favourites), `search_query` (matches `text`), `limit` (≤2000), `offset`.                   |
| `GET`    | `/grouped`     | feature `quotes_memes` | The Meme page feed: memes bucketed by owner, each bucket carrying its resolved owner header. Named owners sort first; unresolvable ones last.       |
| `GET`    | `/{meme_id}`   | feature `quotes_memes` | One meme with its entry and linked-quote data resolved.                                                                                            |
| `POST`   | `/`            | Admin  | Create. Body: `MemeCreate`. 400 on an unknown `owner_type`, an unknown `quote_id`, or a quote already claimed by another meme. 422 "A meme needs an owner." with no `owner_id`, before the database; 422 "A meme needs text or an image." when neither holds anything.                      |
| `PUT`    | `/{meme_id}`   | Admin  | Full update, same validation, the owner and text-or-image checks run on the meme as it would be saved (PATCH too).                                                                                                                      |
| `PATCH`  | `/{meme_id}`   | Admin  | Partial update. Body: raw JSON dict. `is_favorite` is not a column; the viewer's own is written through `PUT /api/me/favorites/meme/{id}`.          |
| `DELETE` | `/{meme_id}`   | Admin  | Delete. Not recorded in Data History. **Linked quotes are not deleted** — a quote stands on its own.                                     |

**Response models:** `MemeResponse`, `MemeResolved` (adds the resolved owner
fields — `owner_display_name`, `owner_label`, `owner_is_tier`, `owner_nav_path`,
`cover_image_file` and `cover_image_focus`
— plus `quote_speaker` / `quote_translation` when the text is also a quote),
`MemeGroup` (an owner header plus its `memes`).

**Resolution.** A meme's owner is one of four foreign keys - `media_id`,
`collection_id`, `franchise_id`, `series_id` - read as the
`(owner_type, owner_id)` pair and resolved through
`app/utils/media_resolver.py` against **`OWNER_TABLES`** — the twelve media
tables plus Series, Franchise and Collection — one query per table present.
Quote and order pass the narrower default map, so they keep rejecting a
tier. `quote_id` is hydrated in a single batched query for the whole response,
so the page can show whose line it is without fetching per meme.

Because `quote_id` is a real FK with `ON DELETE SET NULL` and `UNIQUE`, there is
no dangling-quote state to represent: deleting a quote simply unlinks it.

Quotes are entry-only, so a tier-owned meme has no quotes of its own to link;
the frontend hides the quote-link control in that case.

**Hidden owners.** A meme whose owner is hidden from the viewer is dropped from
every read, and its `/{meme_id}` and writes answer 404: a label-hidden entry,
or a collection, franchise or series hidden by its own labels or by a group
above it.

---

## Resources — `/api/resources`

The site-wide Resources page: one tree of groups and items (links, plain text,
text with links in it). Reads and writes alike need `manage.resources`,
which only the `admin` and `super` roles hold: a guest and a `user` get
**401** on every route. See [systems/resources.md](../systems/resources.md).

| Method   | Path            | Auth             | Description |
| -------- | --------------- | ---------------- | ----------- |
| `GET`    | (root)          | `manage.resources` | The whole page as a tree: the top-level nodes, each with `children` nested to any depth, every level sorted by `sort_index` (groups and items interleaved). |
| `POST`   | (root)          | `manage.resources` | Create. Body: `{kind, parent_id?, title?, content?}`. **201** with the node (`children: []`), appended after its siblings (`max(sort_index) + 1`). **422** when a group has no title or has content, an item has no content, `kind` is not `group`/`item`, or `parent_id` names no node or an item. |
| `PATCH`  | `/reorder`      | `manage.resources` | Body: `{parent_id: uuid\|null, ordered_ids: [uuid, ...]}`. Moves every listed node under `parent_id` and sets its `sort_index` to its position (0.0, 1.0, …), so it both reorders and moves between groups. **422** on a duplicate id, an unknown id, a parent that is missing or an item, a list that leaves out any node already under that parent, or a group moved inside itself or its own descendant. Returns `{"status": "success", "reordered": n}`. |
| `PATCH`  | `/{system_id}`  | `manage.resources` | Edit `title` and/or `content`. `kind` and `parent_id` are not editable here (extra keys are ignored); moves go through `/reorder`. Same **422** shape rules as create; **404** on an unknown id. |
| `DELETE` | `/{system_id}`  | `manage.resources` | Delete the node and, by the cascading `parent_id` FK, everything under it. Not recorded in Data History. Returns `{"status": "success", "message": ...}`. |

**Response model:** `ResourceNodeResponse` - `system_id`, `parent_id`, `kind`,
`title`, `content`, `sort_index`, `created_at`, `updated_at`, `children`.

`/reorder` is declared before `/{system_id}`, because FastAPI matches in
declaration order and the dynamic route would otherwise take "reorder" as an
id.

---
