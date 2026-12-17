# API conventions

Last verified: 2026-12-16

Rules that hold on many routers. Two narrower sets have pages of their own:
[what every media entry route shares](media-entry-routes.md) and
[what entity and group routes share](entity-and-group-routes.md).

## Authentication

- **Public endpoints** — accessible by any visitor (guest or admin).
- **Capability-gated endpoints** — require a valid JWT in the `access_token` HTTP-Only cookie plus the capability the route names: `require_manage_catalog`, `require_manage_pipelines`, `require_admin_authz`, or one of the admin's page keys — `require_manage_announcements`, `require_manage_options`, `require_manage_images`, `require_manage_resources` (`app/services/rbac/resolver.py`).
- **No role passes every gate**, and there is no single "is an admin" dependency. The admin account holds `admin.authz`, `manage.pipelines`, `manage.requests` and the four page keys. It holds no `manage.catalog`, no `media_type.*` and no mode, so every catalogue write and every catalogue read is refused to it.
- **View-gated reads** — an Auth cell naming a `view.*` permission (`view.studio`, `view.publisher`, `view.person`, `view.character`, `view.search`, `view.random_picker`, `view.statistics`) is a read the `guest` role does not hold as seeded, so a logged-out visitor gets **401**. A signed-in `user` holds `view.search`, `view.random_picker` and `view.statistics` as seeded; the four entity keys are the admin's to switch on per role. See [authorization/permissions.md](../authorization/permissions.md#permission-catalog-code).
- **"Admin" in an Auth cell means `manage.catalog`** — a catalogue write, which `super` holds — and not the admin account, which every such route answers **401**. A cell naming another key (`manage.options`, `manage.resources`, …) means that key.
- **Feature-gated reads** — an Auth cell naming `feature quotes_memes` is a read the caller's **account** must have switched on (`users.feature_quotes_memes`), answered **401** otherwise, the same shape as a permission refusal. See [authorization/permissions.md](../authorization/permissions.md#per-account-feature-switches).
- Login flow: `POST /api/auth/login` sets the cookie, and every later request carries it.
- A missing or invalid cookie on an admin endpoint is **401**, never 403. The one 403 in the app is the login route's, for a pending or disabled account that gave the right password.
- Public read endpoints resolve a *viewer* and hide what the viewer may not see, as **404** — see [API: authorization](authorization.md#authorization) and [authorization.md](../authorization.md).

## Conventions shared by many routers

### `limit` and `offset`

On the list endpoints of collection, franchise, series, the twelve media
types, order lists, quote, meme and options: `limit` defaults to 500, range
1–2000; `offset` defaults to 0.

### `PATCH` with a raw JSON dict

Collection, franchise, series, media entries, order lists, items and
sections, quote, meme. Handled by `apply_column_patch`
(`app/routers/_patching.py`).

- Any of `system_id`, `id`, `created_at`, `updated_at` in the body → **422**.
- Keys that are not real columns of the row (relationship names, virtual fields such as `watch_next`, typos) are **silently ignored** and logged at debug level, so an older bundle sending an extra key does not break.

### Detail `GET` takes a `public_id` or a UUID

Where:

- the single-record `GET` of the twelve media types, collection, franchise, series, person, studio, publisher, character, character identity (and its `/entries`) and `/api/order/lists/{ref}`
- the related-records routes; a person's clubs, members and work images; `PUT /api/me/ratings/{owner_type}/{owner_id}`

One parser, `parse_entity_ref` in `app/utils/entity_ref.py`, decides which
form the segment is: a positive decimal integer with no sign or separators is
a `public_id`, anything else is parsed as a UUID.

- **Every other route takes the UUID** — every catalogue write, and the nested person, studio and publisher `/entries`, credits, relations, sources and cover routes.
- A reference that parses as neither, or that resolves to no row, is a **404** with the router's normal not-found message — never a 422, because a hand-mangled detail URL is a missing page rather than a bad request.

### Hidden means missing

On every public read, an entry the viewer may not see answers **404** with the
router's normal not-found message.

### Fixed choices are checked on change

Where: the twelve media types (`POST`, `PUT`, `PATCH`), `PUT
/api/me/list/{media_id}`, game copies, book units, franchise
`franchise_type`, character and identity `gender` / `role`, order step and
follow `importance`. The fields are listed in
[options.md](../options.md#fixed-choice-fields-refused-on-change); the check
is `app/services/domain/fixed_choices.py`.

- `POST` checks every value it sends. `PUT`, `PATCH` and the tracker check a value only when it differs from the stored one — the row's column, or for a personal value the caller's own list row — so a stored value no list offers any more, sent back unchanged, saves.
- A list field or `franchise_type` checks each value it adds.
- A value off its list is **422** naming the field, the value and the list: `{"detail": "Airing status 'Airng' is not on its list (Not Yet Aired, Airing, Finished Airing, Canceled)."}`.
- A required field (`release_type`, h-comic `region`) blanked is **422** `"<Field> is required (...)."`.

### Ratings and expectations are the viewer's

Where: collection, franchise, series, person, studio, publisher and character
(list, detail, the write responses and their search buckets); character
identity (detail, the admin list and the write responses).

- `my_rating`, and the tier's `*_expectation` on a collection, franchise or series, are read from the **viewer's own** `user_rating` row (`app/services/domain/user_rating.py`, `attach_ratings`). A logged-out visitor, and an account with no row, reads **`null`** — the key kept.
- The Add and Modify save carries the editor's own in `rating` (below). `PATCH` does not, and every other writer uses [`PUT /api/me/ratings/{owner_type}/{owner_id}`](personal.md#my-ratings--apime).
- No list endpoint filters or sorts on them.

### An Add or Modify save is one request

`POST` and `PUT` of the twelve media types, collection, franchise, series,
studio, publisher, person and character. Everything the form saves travels in
its one request and is written in one commit. Any refusal leaves nothing
saved, and a failure that is not a refusal is the plain **500** every route
answers ("An unexpected server error occurred."), its detail in the log only.

Beside the record's own columns a body may carry (`app/schemas/record_save.py`):

| Record | Keys |
|---|---|
| media entry | `credits`, `tags`, `cast`, `cover_image_id`, `needs_work`, `content_labels` |
| collection, franchise, series | `rating` (`{my_rating?, expectation?}`), `needs_work`, `content_labels` |
| studio, publisher, person, character | `rating` (`{my_rating?}`; an expectation is **422**), `image_id` |

- `credits` and `tags` are as [`PUT /api/credits`](credits-and-casting.md#credits--apicredits) takes them. New vocabulary values and typed people, studios and publishers are created inside the save, after the media entry.
- `cast` is as [`PUT /api/casting`](credits-and-casting.md#casting--apicasting) takes it, new characters, identities and seiyuu included.
- `cover_image_id` is a library image picked before the media entry existed; `image_id` the logo or photo picked before the record existed.
- `rating` is the editor's own, as [`PUT /api/me/ratings`](personal.md#my-ratings--apime).
- `needs_work` is `{flagged, note?}`, the 待補充 mark; `flagged: false` clears it.
- `content_labels` is the whole set, as [`PUT /api/content-labels/...`](authorization.md#apicontent-labels). It is written last, because a label can hide the record from the editor's own mode.
- A key left out leaves that part as it is.
- Each part asks its own permission (`self.list` for a rating, `manage.images` for an image, `manage.requests` for the mark): **401** without it.
- Autofill and the single-entry Replace stay separate steps after the save.

### Deletes

Deleting a note, a user, a request, a Needs Work mark, a game choice group,
item or connection, an image, an image attachment or a gallery picture
answers **204** with no body, and so does clearing an owner's image. Every
other delete returns a JSON `{status, message}` or the deleted row.
