# API Reference

Last verified: 2026-12-15

Where a row here and the live route table disagree, the route table wins: `venv/Scripts/python.exe -c "from app.main import app;[print(sorted(r.methods),r.path) for r in app.routes]"`.

All endpoints are prefixed under `/api/`. The app is a SPA — all non-API routes are caught by a FastAPI catch-all that serves `index.html`.

## Authentication

- **Public endpoints** — accessible by any visitor (guest or admin).
- **Capability-gated endpoints** — require a valid JWT in the `access_token` HTTP-Only cookie plus the capability the route names: `require_manage_catalog`, `require_manage_pipelines`, `require_admin_authz`, or one of the admin's page keys — `require_manage_announcements`, `require_manage_options`, `require_manage_images`, `require_manage_resources` (`app/services/rbac/resolver.py`). There is no single "is an admin" dependency, and no role passes every gate: the admin account holds `admin.authz`, `manage.pipelines`, `manage.requests` and the four page keys, and no `manage.catalog`, so every catalogue write — and every catalogue read, since it holds no `media_type.*` and no mode — is refused to it.
- **View-gated reads** — an Auth cell naming a `view.*` permission (`view.studio`, `view.publisher`, `view.person`, `view.character`, `view.search`, `view.random_picker`, `view.statistics`) is a read the `guest` role does not hold as seeded, so a logged-out visitor gets **401**. A signed-in `user` holds `view.search`, `view.random_picker` and `view.statistics` as seeded; the four entity keys are the admin's to switch on per role. See [authorization.md](authorization.md#permission-catalog-code).
- **"Admin" in an Auth cell means `manage.catalog`** — a catalogue write, which `super` holds — and not the admin account: the `admin` role holds no `manage.catalog`, so every such route answers it **401**. A cell naming another key (`manage.options`, `manage.resources`, …) means that key.
- **Feature-gated reads** — an Auth cell naming `feature quotes_memes` is a read the caller's **account** must have switched on (`users.feature_quotes_memes`), answered **401** otherwise, the same shape as a permission refusal. See [authorization.md](authorization.md#per-account-feature-switches).
- Login flow: `POST /api/auth/login` → sets cookie → all subsequent admin requests carry it automatically.
- A missing or invalid cookie on an admin endpoint is **401**, never 403. The one 403 in the app is the login route's, for a pending or disabled account that gave the right password. Public read endpoints additionally resolve a *viewer* and hide what the viewer's role may not see (as 404) — see [Authorization](#authorization) at the end of this file and `docs/authorization.md`.

## Conventions shared by many routers

| Convention | Where | Behaviour |
|---|---|---|
| `limit` / `offset` on list endpoints | collection, franchise, series, all twelve media types, order lists, quote, meme, options | `limit` defaults to 500, range 1–2000; `offset` defaults to 0. |
| `PATCH` with a raw JSON dict | collection, franchise, series, media entries, order lists/items/sections, quote, meme | Handled by `apply_column_patch` (`app/routers/_patching.py`). Any of `system_id`, `id`, `created_at`, `updated_at` in the body → **422**. Keys that are not real columns of the row (relationship names, virtual fields such as `watch_next`, typos) are **silently ignored** and logged at debug level, so an older bundle sending an extra key does not break. |
| A save fetches nothing | media entries (`POST` / `PUT` / `PATCH`) | No external source is asked inside a save. Before its commit every save runs the save derivations - ids read from links, the type's post-processing, built-in orders, size groups, and for anime the previous-episode counts and seasonal rows ([D5](business-logic/D5-saves.md#every-save), [D1](business-logic/D1-logic-that-does-work.md)). Enrichment is the single-entry Replace, `POST /api/data-control/replace/<type>/{entry_id}` (see [Data Control](#data-control--apidata-control)), which the Add page calls after a create and Modify's **Save & Replace** after a save; it ends in the type's Sync. |
| Personal fields are the viewer's | all twelve media types: `GET` list and detail, `POST`, `PUT`, `PATCH`, `POST /{id}/complete` | The status, rating and progress fields - `watching_status` / `reading_status` / `playing_status`, `my_rating`, `ep_fin`, `vol_fin`, `ch_fin`, `issue_fin`, `my_watch_day`, `completed_at` and the rest - are stored on `user_media_list` and resolved for the **acting user**, not read off the entry. `time_fin` (Paused at, on the six watching types) is personal the same way. A write splits into a catalogue half and a personal half (`split_list_payload`) and creates the acting user's list row if it does not exist. These endpoints are the admin edit form's save, so a status they carry never stamps `completed_at`: it is left as it was, null or set ([R12](business-logic/R12-personal-tracking.md#completed-date-and-paused-at)). An entry with **no list row** reads back as the type's default status (`Might Watch` / `Might Read` / `Might Play`), `null` for the rest, and `0` for the progress counters - which is also how a row holding `null` for one of them reads back. Those counters accept `null` on every write (`vol_fin`, `vol_fin_page`, `ch_fin`, `arc_fin`, `issue_fin`, `page_fin` are `Optional[...] = 0` in the manga, book, comic and h-comic schemas, as `ep_fin` is on the watching types), and the admin forms send a blank one as `null`. A logged-out visitor has **no list**: `acting_user_id` returns None, no personal field is attached, and the status reads back `null` rather than the default, which would be a claim about a person (see [authorization.md](authorization.md), "Which LIST"). A `?watching_status=` filter goes through an OUTER join rather than a column comparison, so it still matches entries that have no list row. |
| Progress numbers are floats | the eight types with a progress counter (anime, tv-show, cartoon, hentai, manga, book, comic, h-comic) and `PUT /api/me/list` | Every progress count and total is a JSON number that may carry a fraction - `ep_fin`, `ep_total`, `ep_previous`, `issue_fin`, `issue_total`, `page_fin`, `page_total`, `vol_fin`, `vol_total`, `ch_fin`, `ch_total` and book's counters (`Optional[float]` in every schema) - and is served as stored, so a whole value reads back as `12.0`. A string is still **422**. Not `vol_fin_page`, which is an integer. Rules: [R7](business-logic/R07-counts-and-totals.md#fractional-counts). |
| Ratings and expectations are the viewer's | collection, franchise, series, person, studio, publisher, character (list, detail, the write responses and their search buckets); character identity (detail, the admin list and the write responses) | `my_rating` and the tier's `*_expectation` on a collection, franchise or series, and `my_rating` on a person, studio, publisher, character or identity, keep their names but are read from the **viewer's own** `user_rating` row (`app/services/domain/user_rating.py`, `attach_ratings`). A logged-out visitor, and an account with no row, reads **`null`** - the key kept. The Add and Modify save carries the editor's own in `rating` (see "An Add or Modify save is one request" above); `PATCH` does not, and every other writer uses [`PUT /api/me/ratings/{owner_type}/{owner_id}`](#my-ratings--apime). No list endpoint filters or sorts on them. |
| A quote's and a meme's `is_favorite` are the viewer's | quote, meme (list, grouped, detail and the write responses) | `is_favorite` keeps its name but is read from the **viewer's own** `user_favorite` rows (`app/services/domain/user_favorite.py`, `attach_favorites`), and only for an account holding the `favourites` feature: a logged-out visitor, the admin and any account without the switch read **`false`**. The `is_favorite` filter asks the same rows. The catalogue `POST` / `PUT` / `PATCH` bodies do not carry it - a key sent is ignored; it is written through [`PUT /api/me/favorites/{kind}/{id}`](#my-favourites--apime). |
| A book unit's `my_rating` and `remark` are the reader's | `/api/book` | Same idea one level down: served on each unit for the viewer from their own `user_book_unit_rating` row, `null` for anyone with none. The `units` items of the catalogue `POST` / `PUT` / `PATCH` do not carry them - a client still sending either has the key ignored - and they are written only through [`PUT /api/me/book-units/{unit_id}`](#my-ratings--apime). A row left holding neither stores nothing. |
| Fixed choices are checked on change | all twelve media types (`POST`, `PUT`, `PATCH`), `PUT /api/me/list/{media_id}`, game copies, book units, franchise `franchise_type`, character and identity `gender` / `role`, order step and follow `importance` | A fixed-choice field ([options.md](options.md#fixed-choice-fields-refused-on-change), `app/services/domain/fixed_choices.py`) is checked only where the save changes it: `POST` checks every value it sends; `PUT`, `PATCH` and the tracker check a value only when it differs from the stored one - the row's column, or for a personal value the caller's own list row - and a list field or `franchise_type` checks each value it adds. A value off its list is **422** naming the field, the value and the list: `{"detail": "Airing status 'Airng' is not on its list (Not Yet Aired, Airing, Finished Airing, Canceled)."}`. A required field (`release_type`, h-comic `region`) blanked is **422** `"<Field> is required (...)."`. So a stored value no list offers any more, sent back unchanged, saves. |
| `PATCH` dates are checked | all twelve media types' `PATCH`, `PUT /api/me/list/{media_id}` | A `PATCH` body never passes through a schema, so its date fields are checked and normalised the way the `PUT` schema does it (`coerce_patch_dates`, `app/routers/_patching.py`): each release date the type's schema declares (`release_date_jp`, `end_date`, ...) reads the same forms (`JUL 2001` -> `2001-07`), and `completed_at` is a date (`YYYY-MM-DD`) or an ISO date-time (`YYYY-MM-DDTHH:MM[:SS]`), as every write schema takes it ([R12](business-logic/R12-personal-tracking.md#completed-date-and-paused-at)). A value neither reads is **422** `"<key>: ..."`. |
| Every entry needs at least one name | all twelve media types: `POST`, `PUT`, `PATCH` | A write whose **result** leaves every one of the type's name columns blank after trimming is **422** `{"detail": "<A/An> <Label> entry needs at least one name."}` - `A Movie entry ...`, `An Anime Movie entry ...`, `An H-Comic entry ...`, the label being the type's (`spec.label` in `app/registry.py`), the same shape the character, person, studio and publisher routes answer with. The name columns are the model's own `_name_fields`: EN, CN and Alt on movie, TV show, cartoon and comic; EN, CN, Romaji, JP and Alt on anime, anime movie, manga, book, game, hentai and h-game; EN, CN, Alt, JP and KR on h-comic. The check (`_check_names` in `app/routers/_factory.py`) runs before anything is applied, on the payload's value where the body carries a column and the stored one where it does not, so a refused write leaves the entry and the hierarchy untouched. Rules: [R5](business-logic/R05-names-shown.md#names-required). |
| Every group needs at least one name | collection, franchise, series: `POST`, `PUT`, `PATCH` | A write whose **result** would leave every one of the group's five name columns (EN, CN, Romaji, JP, Alt) blank after trimming is refused with **422** `{"detail": "A collection needs at least one name."}` (`"A franchise ..."`, `"A series ..."`). Judged as for a media entry: the body's value where it carries a column, the stored one where it does not, so a `PATCH` may not clear the last name. Checked before anything is applied. Rules: [R5](business-logic/R05-names-shown.md#names-required). |
| An Add or Modify save is one request | all twelve media types (`POST`, `PUT`); collection, franchise, series (`POST`, `PUT`); studio, publisher, person, character (`POST`, `PUT`) | Everything an Add or Modify form saves travels in its one request and is written in one commit; any refusal leaves nothing saved, and a failure that is not a refusal is the plain **500** every route answers ("An unexpected server error occurred."), its detail in the log only. Beside the record's own columns a body may carry (`app/schemas/record_save.py`): a media entry - `credits` and `tags` (as [`PUT /api/credits`](#credits--apicredits); new vocabulary values and typed people, studios and publishers are created inside the save, after the media entry), `cast` (as [`PUT /api/casting`](#casting--apicasting), new characters, identities and seiyuu included), `cover_image_id` (a library image picked before the media entry existed), `needs_work` (`{flagged, note?}`, the 待補充 mark; `flagged: false` clears it) and `content_labels` (the whole set, as [`PUT /api/content-labels/...`](#apicontent-labels)); a collection, franchise or series - `rating` (`{my_rating?, expectation?}`, the editor's own, as [`PUT /api/me/ratings`](#my-ratings--apime)), `needs_work` and `content_labels`; a studio, publisher, person or character - `rating` (`{my_rating?}`; an expectation is **422**) and `image_id` (the logo or photo picked before the record existed). A key left out leaves that part as it is. The content labels are written last, because a label can hide the record from the editor's own mode. Each part asks its own permission (`self.list` for a rating, `manage.images` for an image, `manage.requests` for the mark): **401** without it. Autofill and the single-entry Replace stay separate steps after the save. |
| Every media entry names its franchise | all twelve media types: `POST`, `PUT` | A body whose **result** leaves the media entry with no franchise - `franchise_id` missing on `POST`, or `null` / blank on either - is **422** `{"detail": "Franchise is required."}` before anything is written. The route never makes a franchise from the media entry's names; a typed franchise is created first by the Add and Modify pages' dialog. The Google Sheets Pull keeps its name search (`app/services/domain/hierarchy.py`). `PATCH` keeps the stored franchise when it names none. |
| Delete returning `204` | notes, content labels, users, roles | No body. Every other delete returns a JSON `{status, message}` or the deleted row. |
| Hidden = missing | every public read | An entry the viewer may not see answers **404** with the router's normal not-found message. |
| Detail GET takes a `public_id` **or** a UUID | the single-record GET of the twelve media types, collection, franchise, series, person, studio, publisher, character, character identity (and its `/entries`) and `/api/order/lists/{ref}`; also the related-records routes, a person's clubs, members and work images, and `PUT /api/me/ratings/{owner_type}/{owner_id}` | One parser, `parse_entity_ref` in `app/utils/entity_ref.py` (through `find_entity`, or `media_entity_ref_filter` on the media types), decides which form the segment is: a positive decimal integer with no sign or separators is a `public_id`, anything else is parsed as a UUID. **Every other route takes the UUID** - every catalogue write, and the nested person, studio and publisher `/entries`, credits, relations, sources and cover routes. A reference that parses as neither, or that resolves to no row, is a **404** with the router's normal not-found message - never a 422, because a hand-mangled detail URL is a missing page rather than a bad request. |

---

## Table of Contents

- [Health — `/api/health`](#health--apihealth)
- [Auth — `/api/auth`](#auth--apiauth)
- [Collection — `/api/collection`](#collection--apicollection)
- [Franchise — `/api/franchise`](#franchise--apifranchise)
- [Series — `/api/series`](#series--apiseries)
- [Anime — `/api/anime`](#anime--apianime)
- [Anime Movie — `/api/anime-movie`](#anime-movie--apianime-movie)
- [Movie — `/api/movies`](#movie--apimovies)
- [TV Show — `/api/tv-shows`](#tv-show--apitv-shows)
- [Cartoon — `/api/cartoon`](#cartoon--apicartoon)
- [Manga — `/api/manga`](#manga--apimanga)
- [Book — `/api/book`](#book--apibook)
- [Comic — `/api/comic`](#comic--apicomic)
- [Game — `/api/game`](#game--apigame)
- [H-Comic — `/api/h-comic`](#h-comic--apih-comic)
- [Hentai — `/api/hentai`](#hentai--apihentai)
- [H-Game — `/api/h-game`](#h-game--apih-game)
- [Order — `/api/order`](#order--apiorder)
- [Media Relation — `/api/media-relation`](#media-relation--apimedia-relation)
- [Game Choice — `/api/game-choice`](#game-choice--apigame-choice)
- [Plan Next — `/api/plan-next`](#plan-next--apiplan-next)
- [Quote — `/api/quote`](#quote--apiquote)
- [Meme — `/api/meme`](#meme--apimeme)
- [Resources — `/api/resources`](#resources--apiresources)
- [Covers — `/api/covers`](#covers--apicovers)
- [Images — `/api/images`](#images--apiimages)
- [Note — `/api/notes`](#note--apinotes)
- [Seasonal — `/api/seasonal`](#seasonal--apiseasonal)
- [Statistics — `/api/statistics`](#statistics--apistatistics)
- [Dashboard — `/api/dashboard`](#dashboard--apidashboard)
- [Add-tab picker searches](#add-tab-picker-searches)
- [Search — `/api/search`](#search--apisearch)
- [FX Rates — `/api/fx-rates`](#fx-rates--apifx-rates)
- [Constants — `/api/constants`](#constants--apiconstants)
- [Options — `/api/options`](#options--apioptions)
- [Alias Review — `/api/aliases`](#alias-review--apialiases)
- [Person — `/api/person`](#person--apiperson)
- [Studio — `/api/studio`](#studio--apistudio)
- [Publisher — `/api/publisher`](#publisher--apipublisher)
- [Credits — `/api/credits`](#credits--apicredits)
- [Character — `/api/character`](#character--apicharacter)
- [Character Identity — `/api/character-identity`](#character-identity--apicharacter-identity)
- [Casting — `/api/casting`](#casting--apicasting)
- [Announcements — `/api/announcements`](#announcements--apiannouncements)
- [Form Defaults — `/api/form-defaults`](#form-defaults--apiform-defaults)
- [Random Picker Defaults — `/api/random-picker-defaults`](#random-picker-defaults--apirandom-picker-defaults)
- [Data Completeness — `/api/completeness`](#data-completeness--apicompleteness)
- [Note Section Marks — `/api/note-section-marks`](#note-section-marks--apinote-section-marks)
- [Data Control — `/api/data-control`](#data-control--apidata-control)
- [System — `/api/system`](#system--apisystem)
- [Order — Sections](#order--sections)
- [My List — `/api/me`](#my-list--apime)
- [My Copies — `/api/me`](#my-copies--apime)
- [My Ratings — `/api/me`](#my-ratings--apime)
- [My Favourites — `/api/me`](#my-favourites--apime)
- [My Highlight Group Order — `/api/me`](#my-highlight-group-order--apime)
- [Account — `/api/account`](#account--apiaccount)
- [Requests — `/api/requests`](#requests--apirequests)
- [Needs Work — `/api/needs-work`](#needs-work--apineeds-work)
- [Authorization](#authorization) — `/api/roles`, `/api/users`, `/api/content-labels`

---

## Health — `/api/health`

| Method | Path      | Auth   | Description |
| ------ | --------- | ------ | ----------- |
| `GET`  | `/api/health` | Public | `{status: "ok"}` when the database answers and its `alembic_version` matches the single head the running code ships; **503** `{status: "unavailable"}` otherwise. The deploy and the container's healthcheck probe it ([deployment-selfhost.md](deployment-selfhost.md)). |
| `GET`  | `/api/health/detail` | `manage.pipelines` | `{status, alembic_revision, expected_revision}` - the revision the database holds (`null` when it cannot be read) and the head the code expects (`null` when the chain has more than one). Always 200. |

---

## Auth — `/api/auth`

| Method | Path      | Auth   | Description                                                                                              |
| ------ | --------- | ------ | -------------------------------------------------------------------------------------------------------- |
| `POST` | `/login`  | Public | Authenticate with username + password (form data). Sets HTTP-Only JWT cookie. Returns `{message, role}`. |
| `GET`  | `/me`     | Public | The viewer's auth state, from the current cookie. Used by `AuthContext` on app boot. Full shape under [Authorization](#get-apiauthme-extended). |
| `POST` | `/logout` | Public | Clears the `access_token` cookie.                                                                        |
| `GET`  | `/reset?code=` | Public | Whose account a reset link is for, without spending it. `{username}`, or **404** for any unusable code. |
| `POST` | `/reset`  | Public | `{code, password}`: spend a reset link and set the password. `{username}`; clears the login cookie. |
| `GET`  | `/register?code=` | Public | Whether an invite link can be used, without spending it. `{valid: true}`, or **404** for any unusable code. |
| `POST` | `/register` | Public | `{code, username, password}`: spend an invite and create the account **`pending`** on the `user` role with no mode. **201** `{username}`; no cookie. **422** for a refused username or password, **409** `That username is taken.`, **404** for an unusable code; each refusal leaves the invite unspent. Reset and register are each limited to 10 requests per address per 15 minutes (**429** + `Retry-After`). |

**Login request:** `OAuth2PasswordRequestForm` — `username` and `password` fields. The username is lowercased before the lookup.

| Login answer | When |
| --- | --- |
| **200** `{message, role}` + cookie | Right password, `active` account. The token carries `sv` (see [authentication.md](authentication.md#sessions-and-their-revocation)) |
| **401** `Incorrect username or password` | No such account, or a wrong password - whatever the account's status |
| **403** `Your account is waiting for the admin's approval.` | Right password, `pending` account. No cookie |
| **403** `This account is disabled.` | Right password, `disabled` account. No cookie |
| **429** `Too many attempts. Try again in N minutes.` + `Retry-After` | 5 failed attempts for this username, or 20 from this address, in 15 minutes. A success clears the username's count |

**Reset.** The link is issued by `POST /api/users/{id}/reset-link` or on the box (`python -m app.cli reset-link <username>`); see [authentication.md](authentication.md#reset-links).

| Reset answer | When |
| --- | --- |
| **200** `{username}` | `GET`: the code is usable. `POST`: spent - password set, every session of the account ended, this browser's login and mode cookies cleared |
| **404** `This link is not valid. Ask the admin for a new one.` | The code is unknown, spent, expired, minted for another purpose, or its account is no longer active or is shared. One message for all of them |
| **422** | `POST` only: the password is empty, or longer than 72 UTF-8 bytes. The code stays unspent |
| **429** + `Retry-After` | 10 requests (`GET` and `POST` together) from this address in 15 minutes |

---

## Collection — `/api/collection`

The optional umbrella tier above Franchise (e.g. Marvel, Type-Moon).

| Method   | Path           | Auth   | Description                                                                                                                                    |
| -------- | -------------- | ------ | ---------------------------------------------------------------------------------------------------------------------------------------------- |
| `GET`    | `/`            | Public | List all collections, by sort name (EN, Romaji, CN, Alt, JP - the first filled; [R5](business-logic/R05-names-shown.md)). Optional query params: `search_query` (searches all five name fields), `limit` (≤2000), `offset`. |
| `GET`    | `/{system_id}` | Public | Get a single collection by public_id or UUID.                                                                                                               |
| `POST`   | `/name-matches` | Admin | The Add and Modify duplicate warning: `{names, exclude_id?}` as a media entry's [`POST /name-matches`](#anime--apianime), answering the visible collections sharing a name (`[{system_id, public_id, name, franchise: null, season: null}]`). Read-only. |
| `POST`   | `/`            | Admin  | Create a collection. Body: `CollectionCreate` plus `rating`, `needs_work` and `content_labels`, saved in the same commit (see "An Add or Modify save is one request"). A refusal is a **422** with a plain message. |
| `PUT`    | `/{system_id}` | Admin  | Full update - Modify's Save. Body: `CollectionUpdate` plus `rating`, `needs_work` and `content_labels`. A changed `no_built_in_orders` rebuilds the built-in orders under it in the same save. |
| `PATCH`  | `/{system_id}` | Admin  | Partial update (used by inline hub edits). Body: raw JSON dict.                                                                                |
| `DELETE` | `/{system_id}` | Admin  | Delete a collection. **Member franchises are NOT deleted** — their `collection_id` is set to `NULL` via the DB constraint. Logs to `deleted_record`. |
| `POST`   | `/{system_id}/merge` | `manage.catalog` | Merge collection `source_id` into this one: its franchises and everything else it holds move here, its blank fields fill this one's, and it is deleted and logged to `deleted_record` - see [R11](business-logic/R11-people-characters-credits.md#merging-two-duplicate-records). Body: `MergeRequest` (`{source_id}`). 400 into itself; 404 either collection missing or hidden from the caller. Returns `{status, system_id}`, the survivor's. |

**Response model:** `CollectionResponse` (`created_at`/`updated_at` are optional, since a Pull can produce rows without them). Every response carries `content_labels`, the labels on the collection itself, read-only here: the only writer is `PUT /api/content-labels/collection/{collection_id}` (see [`/api/content-labels`](#apicontent-labels)). `my_rating` and `collection_expectation` are the viewer's own, null without a rating row; `CollectionCreate` / `CollectionUpdate` do not carry them.

**A labelled collection is hidden.** A collection carrying a label the
viewer's mode lacks is absent from the list, the search and the `collection`
search bucket, and its detail, `PUT`, `PATCH` and `DELETE` answer **404
"Collection not found."** (`DELETE` without the full stop), exactly as for a
collection that does not exist. Its franchises, their series and every entry
under them are hidden with it, read-time — see
[authorization.md](authorization.md#visibility-enforcement-enforcementpy).

To list a collection's members, use `GET /api/franchise/?collection_id=<uuid>`.

---

## Franchise — `/api/franchise`

| Method   | Path           | Auth   | Description                                                                                                                                                                   |
| -------- | -------------- | ------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `GET`    | `/`            | Public | List all franchises, by sort name, as collections are. Optional query params: `collection_id` (UUID — filters to one collection's members), `search_query` (searches across all name fields), `limit`, `offset`. |
| `GET`    | `/{system_id}` | Public | Get a single franchise by public_id or UUID.                                                                                                                                               |
| `GET`    | `/{system_id}/related` | Public | The related franchises the viewer may see, by display name: `PeerRelationRef[]` - `system_id`, `public_id`, `display_name` and `remark`, the remark this franchise's side gives the relation (null when none), and `related_to`, the other franchises on this list it is related to (`[{"kind", "id"}]`). 404 if the franchise is absent or hidden. Takes a public_id or UUID. |
| `PUT`    | `/{system_id}/related` | Admin  | Replace this side's related franchises - the detail page's Related box; Modify sends the list as `related` in the franchise's own `PUT` instead. Body `PeerRelationsReplace`: `{"relations": [{"id", "remark", "also_related_to", "not_related_to"}]}`. The studio route's rules: a new relation also appears on the other franchise with no remark there, one left out is removed from both sides, a blank remark is null, 422 for this franchise itself or one absent or hidden from the writer, relations to franchises the writer cannot see are kept, `also_related_to` relates an item to other franchises on the list as well, and `not_related_to` unrelates it from them. Answers as `GET`. |
| `POST`   | `/name-matches` | Admin | The Add and Modify duplicate warning, as collection's. |
| `POST`   | `/`            | Admin  | Create a franchise. Body: `FranchiseCreate` plus `rating` (with `expectation`), `needs_work` and `content_labels`, saved in the same commit; the label of every gated type the franchise's types name is kept whatever the body sends. A refusal is a **422** with a plain message. |
| `PUT`    | `/{system_id}` | Admin  | Full update of a franchise - Modify's Save. Body: `FranchiseUpdate` plus `rating`, `needs_work` and `content_labels`. A move to another collection rebuilds the built-in orders of both collections, the franchise and its series in the same save. It may also carry `related`, the whole related list as `PUT /{system_id}/related` takes its `relations` (the same items and rules), written in the same commit; left out, the relations stay as they are, and a refused save writes none. |
| `PATCH`  | `/{system_id}` | Admin  | Partial update. Body: raw JSON dict. The viewer's rating and expectation are not columns here; they are written through `PUT /api/me/ratings/franchise/{id}`.                    |
| `DELETE` | `/{system_id}?cascade=` | Admin  | Delete a franchise. Without `cascade`, its series and media entries of every type keep existing with `franchise_id` set to `NULL` (ON DELETE SET NULL). With `cascade=true` (Cascade Delete), every media entry of the franchise the editor can see is deleted as its own `DELETE` would, then every series the editor can see, then the franchise - one commit, all or nothing: a failure part-way is a **500** "Cascade delete failed; nothing was deleted." and nothing is deleted. A media entry or series hidden from the editor stays, with no franchise. Returns `{status, message, entries_deleted, series_deleted}`. Logs each deleted record to `deleted_record`. |
| `POST`   | `/{system_id}/merge` | `manage.catalog` | Merge franchise `source_id` into this one: its series, media entries and everything else it holds move here, its blank fields fill this one's, and it is deleted and logged to `deleted_record` - see [R11](business-logic/R11-people-characters-credits.md#merging-two-duplicate-records). Body: `MergeRequest`. 400 into itself; 404 either franchise missing or hidden from the caller; 422 a franchise of the other family, whose combined types are not all franchise types, or one of whose series shares a name with one of this franchise's (the message names each pair), nothing changed. The survivor's types become both lists combined, its own first. Returns `{status, system_id}`. |

**Franchise families.** A `franchise_type` whose types span two families
(`FRANCHISE_FAMILY_FOR_TYPE`, see
[entry-types.md](entry-types.md#franchise-families-franchise_family_for_type-apputilsconstantspy)) is **422** on `POST`,
`PUT` and `PATCH` - `"Anime, H-Comic"`, `"Manga, Hentai"` and `"Anime, H-Game"` mix
mainstream and restricted, while any list of `H-Comic`, `Hentai` and `H-Game`
(`"H-Comic, Hentai, H-Game"`) is the one `restricted` family and accepted. So
is a `PUT` or `PATCH` that retypes a franchise into another family than an
entry it already holds. Both are checked before anything is written. A
franchise whose types include a gated type's (`H-Comic`, `Hentai`, `H-Game`)
gains that type's content label on every write.

**Response model:** `FranchiseResponse`. `my_rating` and `franchise_expectation` are the viewer's own, null without a rating row; `FranchiseCreate` / `FranchiseUpdate` do not carry them.

**A franchise is hidden by its own labels and by its collection's.** One
carrying a label the viewer's mode lacks, or sitting in a collection that
does, is absent from the list and search, and its detail and writes answer
404 as for a franchise that does not exist. Its series and entries are hidden
with it; its collection is not.

**`entry_count`.** The list (`GET /`) sets `entry_count` on every row: how many
entries in that franchise the viewer may see, counted over `media` through
`apply_media_visibility` in one grouped query (`app/services/domain/group_counts.py`).
A count that included hidden entries would say they exist, so a guest and an
admin can read different numbers for one franchise. `GET /{system_id}` leaves
it `null`. The series list sets the same field per series.

**`has_relations`.** The list and `GET /{system_id}` set it on every franchise:
`true` when it relates to at least one franchise the viewer may see
(`FRANCHISE_RELATIONS.attach_has_relations`, two queries for the whole page).
The franchise library's Relation filter reads it.

---

## Series — `/api/series`

| Method   | Path           | Auth   | Description                                                                        |
| -------- | -------------- | ------ | ---------------------------------------------------------------------------------- |
| `GET`    | `/`            | Public | List all series, by sort name, as collections are. Optional params: `franchise_id` (UUID), `search_query`. Each row carries a viewer-filtered `entry_count`, as the franchise list does. |
| `GET`    | `/{system_id}` | Public | Get a single series by public_id or UUID.                                                       |
| `GET`    | `/{system_id}/related` | Public | The related series the viewer may see, by display name: `PeerRelationRef[]` - `kind` (`"series"`), `system_id`, `public_id`, `display_name` and `remark`, the remark this series' side gives the relation (null when none), and `related_to`, the other series on this list it is related to. 404 if the series is absent or hidden. Takes a public_id or UUID. |
| `PUT`    | `/{system_id}/related` | Admin  | Replace this side's related series - the detail page's Related box; Modify sends the list as `related` in the series' own `PUT` instead. Body `PeerRelationsReplace`: `{"relations": [{"id", "remark", "also_related_to", "not_related_to"}]}`. The franchise route's rules: a new relation also appears on the other series with no remark there, one left out is removed from both sides, a blank remark is null, 422 for this series itself or one absent or hidden from the writer, relations to series the writer cannot see are kept, `also_related_to` relates an item to other series on the list as well, and `not_related_to` unrelates it from them. Answers as `GET`. |
| `POST`   | `/name-matches` | Admin | The Add and Modify duplicate warning, as collection's; each match names its franchise. |
| `POST`   | `/`            | Admin  | Create a series under the franchise named by `franchise_id` (required; **422** "A series needs a franchise."). Body: `SeriesCreate` plus `rating`, `needs_work` and `content_labels`, saved in the same commit. |
| `PUT`    | `/{system_id}` | Admin  | Full update - Modify's Save; stamps `updated_at`, as `PATCH` does. Body: `SeriesUpdate` plus `rating`, `needs_work` and `content_labels`. It may also carry `related`, the whole related list as `PUT /{system_id}/related` takes its `relations` (the same items and rules), written in the same commit; left out, the relations stay as they are, and a refused save writes none. |
| `PATCH`  | `/{system_id}` | Admin  | Partial update. Body: raw JSON dict. A body naming `franchise_id` is resolved as `PUT` resolves it - a UUID string is the id, any other string a franchise name - and a body not naming it leaves the franchise alone. The viewer's rating and expectation go through `PUT /api/me/ratings/series/{id}`. |
| `DELETE` | `/{system_id}?cascade=` | Admin  | Delete a series. Without `cascade`, its media entries keep existing with `series_id` set to `NULL`. With `cascade=true`, every media entry of the series the editor can see is deleted too, in one commit, all or nothing (as for a franchise). Logs to `deleted_record`. |
| `POST`   | `/{system_id}/merge` | `manage.catalog` | Merge series `source_id` into this one: its media entries and everything else it holds move here, its blank fields fill this one's, and it is deleted and logged to `deleted_record` - see [R11](business-logic/R11-people-characters-credits.md#merging-two-duplicate-records). Body: `MergeRequest`. 400 into itself; 404 either series missing or hidden from the caller; 422 a series of another franchise, nothing changed. A name of the source another series of the franchise holds is not filled. Returns `{status, system_id}`. |

**A series is hidden by its own labels and by every group above it.** A
series carrying a label the viewer's mode lacks, or whose franchise is hidden
(by the franchise's labels or its collection's), is absent from the list and
from search, and its detail, `PUT`, `PATCH` and `DELETE` answer **404 "Series
not found."**, exactly as for a series that does not exist. The join is
read-time through `series.franchise_id`. A series' labels hide its entries,
not its franchise or its sibling series.

**`has_relations`.** The list and `GET /{system_id}` set it on every series:
`true` when it relates to at least one series the viewer may see
(`SERIES_RELATIONS.attach_has_relations`), as on a franchise. The series
library's Relation filter reads it.

**`SeriesCreate` / `SeriesUpdate` body (= `SeriesBase`):** `franchise_id`, `series_name_en`, `series_name_cn`, `series_name_roman`, `series_name_jp`, `series_name_alt`, `cover_entry_id`, `type_slots`, `size_group_derived`, `size_group_manual`. No `to_rewatch` field — `series` has no rewatch column or virtual field at all; a series' rewatch marks are read and written through `POST` / `DELETE /api/plan-next/target` with `scope=series` directly (see Plan Next below).

**Response model:** `SeriesResponse` — `SeriesCreate`/`SeriesUpdate` fields above plus `system_id`, `created_at`, `updated_at`, `entry_count` (list only), `has_relations` (list and detail), the viewer's own `my_rating` and `series_expectation` (null without a rating row), and `content_labels`, the series' own labels, read-only here: the only writer is `PUT /api/content-labels/series/{series_id}`.

---

> **Media entry routers.** All twelve media types — `anime`, `anime-movie`, `movies`, `tv-shows`, `cartoon`, `manga`, `book`, `comic`, `game`, `h-comic`, `h-game`, `hentai` — are generated by `make_media_router` from their `MEDIA_REGISTRY` spec (`app/routers/_factory.py`, `app/registry.py`); a type's router file adds only what the factory does not generate, such as its picker search. Every type uses `/{entry_id}` for single-entry paths and exposes the same shape: list (`limit`/`offset`, `search_query`, plus the type's `list_filters`), get, `POST`, `PUT`, `PATCH`, `POST /{entry_id}/complete`, `DELETE`, `POST /name-matches`, and `POST /{entry_id}/merge` (`manage.catalog`; body `MergeRequest` `{source_id}`: media entry `source_id`, of the same type, merged into this one and deleted, logged to `deleted_record` - see [R11](business-logic/R11-people-characters-credits.md#merging-two-duplicate-records); 400 into itself, 404 either missing or hidden from the caller, 422 a media entry of another type; returns `{status, system_id}`). Most types add one or two Add-tab picker searches — `/search-mal`, `/search-tmdb` (with `/tmdb-imdb-id`), `/search-openlibrary`, `/search-comicvine`, `/search-igdb` — listed in each type's table and described under [Add-tab picker searches](#add-tab-picker-searches). Lists are ordered `created_at` descending. Every list and detail response carries the plan flags, the link fields (credits/tags) — see Credits below — and a `sources` list (`SourceRef[]`; every viewer gets `main` and `other`, and `restricted` only with the `sources_restricted` field group). `POST`, `PUT` and `PATCH` accept an optional `sources` key in the body (`SourceWrite[]`): omitted means leave the existing set alone, `[]` clears it, present-and-non-empty replaces the whole set in list order — the same `nested_collections` seam `units` uses on `book`, popped off the body before the columns are applied. A row's `kind` is `access`, `reference` or `guide` (Guides and Notes, whose `main` rows resolve against the `Guide Source` vocabulary); a body carrying a `guide` row on any type but `game` and `h-game` is a **422** ("Guides and Notes are kept on a game or an h-game only, not on anime."), before anything is written. On `anime` and `anime-movie` the body may also carry `exclusive_source` (one Platform value; `null` or blank clears it), written to its `media_tag` row through the same seam, and a body carrying either key is checked against the exclusive-source rule — **422** naming the platform when the tag has no available `main` access row on it, before anything is written ([P1](business-logic/P1-add-modify-delete.md#pressing-append-entry-media-entries)). See [data-model.md](data-model.md#media_source). Every list and detail response carries `cover_image_focus` beside `cover_image_file` — the cover's focal point and zoom, `"X% Y%"`, optionally zoomed (`"X% Y% 1.5"`) or fitted (`"X% Y% fit"`), or `null` for centred ([data-model.md](data-model.md#image-focal-points)); `POST`, `PUT` and `PATCH` all accept it (422 on any other shape, `""` stored as `null`; a `PATCH` without the key leaves it alone). `PATCH` writes it explicitly (`_patch_cover_focus`), because it is a `media` column proxied onto the entry and `apply_column_patch` would otherwise ignore it as it ignores `cover_image_file` — and `PATCH` is the tracker's, the detail pages' inline edits' and the Seasonal page's bulk edits' save; the Modify page saves every type by `PUT`. `franchise_id` and `series_id` are `media` columns proxied the same way, and `PATCH` writes them explicitly too (`_patch_parent_links`): a body naming either is resolved as `PUT` resolves it — a UUID string is the id, any other string a name — and family-checked first; a body naming neither leaves both alone. `anime-movie` has no series, so `series_id` in its body is ignored. A `PATCH` that carries one of the acting user's progress counters up to its total (`ep_fin` to `ep_total`; manga `ch_fin` to `ch_total` or `vol_fin` to `vol_total`; a 輕小說 / 小說 book's `vol_fin` to the volume total its row shows, any other book's `ch_fin` to `ch_total`; `issue_fin` to `issue_total`; h-comic's region counter) also finishes the entry as `POST /{entry_id}/complete` would, unless the same body sets a status — see [R12](business-logic/R12-personal-tracking.md#reaching-the-total-completes-the-row). `POST`, `PUT` and `PATCH` refuse three things with a **422** before anything is kept: an external rating or rank past its limit - `mal_rating`, `imdb_rating` and `imdb_series_rating` outside 0-10, `anilist_rating` outside 0-100, `anilist_rank` or `anilist_popularity_rank` below 1 ("AniList rating must be between 0 and 100." - [R13](business-logic/R13-ratings.md#external-ratings-and-ranks-mal-anilist-imdb)), where a `PATCH` reads a numeric string as its number, a blank string as `null`, and refuses any other string ("IMDb rating must be a number."); a negative count, total, previous-episode count, runtime, progress value or book unit `position` / `ch_count` ("Episode total cannot be below 0." - [R7](business-logic/R07-counts-and-totals.md#what-the-server-checks-on-counts-and-totals)), and a write that leaves the acting user's own list row above the total it displays, whether the body sent the progress or lowered the total ("Episodes watched (13) is above the episode total (12)." - [R7](business-logic/R07-counts-and-totals.md#what-the-server-checks-on-counts-and-totals)). Another account's row never blocks a write.

> **`POST /name-matches`** (`manage.catalog`) is the Add and Modify pages' duplicate warning. Body `{names: {column: value}, exclude_id?: uuid}`: `names` is the form's name columns (any column that is not one of the type's name columns is ignored), `exclude_id` the media entry being modified. Answers the media entries of the type sharing a name with the form, ignoring case, width, spaces and punctuation, each piece of an `*_alt` list a name of its own on both sides, sorted by name: `[{system_id, public_id, name, franchise, season}]` - `name` the display name, `franchise` its franchise's display name or `null`, `season` the `season_part` on the types that have one, else `null`. Only the media entries the caller may see are compared, so a gated type answers `[]` to a session that cannot see it. Read-only and refuses nothing; `[]` when no name is given. `find_name_matches` in `app/services/domain/duplicates.py`; the rule is [R2](business-logic/R02-duplicates-and-uniqueness.md#duplicate-warning-on-add-and-modify).

## Anime — `/api/anime`

| Method   | Path           | Auth   | Description                                                                                                    |
| -------- | -------------- | ------ | -------------------------------------------------------------------------------------------------------------- |
| `GET`    | `/`            | Public | List anime. Optional params: `franchise_id`, `series_id`, `watching_status`, `search_query`, `airing_season` (e.g. `"WIN 2026"`; a `WIN` anime dated December matches the next year), `limit`, `offset`. |
| `GET`    | `/search-mal`  | `manage.catalog` | `?q=` (required), `limit` (1-50, default 10). Searches MAL anime of every type. Returns `ExternalSearchResult[]` (see [Add-tab picker searches](#add-tab-picker-searches)); 502 with a `detail` when the source fails. |
| `GET`    | `/mal-prefill/{mal_id}` | `manage.catalog` | The Add form's fields from one MAL anime record — see [MAL prefill](#mal-prefill). 404 for an id MAL does not have, 502 when Tenrai fails. Read-only. |
| `GET`    | `/{entry_id}` | Public | Get a single anime entry by public_id or UUID.                                                                              |
| `POST`   | `/`            | Admin  | Create an anime entry. Runs episode math and domain rules. Body: `AnimeCreate`.                                |
| `PUT`    | `/{entry_id}` | Admin  | Full update. Runs episode math and domain rules. Body: `AnimeUpdate`. `is_remake` is a boolean that is never empty: a save sending anything else, `null` included, is 422; a create that omits it is `false`. Both write `ep_special` as text, a plain number in its shortest form (`17.0` or the JSON number `17.0` -> `"17"`) and anything else as typed (`"17.5A"`). |
| `PATCH`  | `/{entry_id}` | Admin  | Partial update (e.g. +1 episode). Body: raw JSON dict — see the shared PATCH semantics above.    |
| `POST`   | `/{entry_id}/complete` | Admin  | Sets completion fields (watching status to "Completed", episodes finished, timestamps).             |
| `DELETE` | `/{entry_id}` | Admin  | Delete an anime entry. Deletes its cast rows and voices and its image attachments; the attached image, and the downloaded cover file, go too unless anything else uses them. Logs to `deleted_record`.                                  |

**Response model:** `AnimeResponse` (includes computed fields `cum_ep_fin`, `cum_ep_total` - `ep_previous` plus `ep_fin` / `ep_total`, floats like both)

---

## Anime Movie — `/api/anime-movie`

| Method   | Path           | Auth   | Description                                                                                |
| -------- | -------------- | ------ | ------------------------------------------------------------------------------------------ |
| `GET`    | `/`            | Public | List all anime movies. Optional params: `franchise_id`, `watching_status`, `search_query`, `limit`, `offset`. |
| `GET`    | `/search-mal`  | `manage.catalog` | `?q=`, `limit`. Searches MAL anime of the Movie and ONA types, one request each, interleaved. Returns `ExternalSearchResult[]` (see [Add-tab picker searches](#add-tab-picker-searches)); 502 with a `detail` when the source fails. |
| `GET`    | `/mal-prefill/{mal_id}` | `manage.catalog` | The Add form's fields from one MAL anime record — see [MAL prefill](#mal-prefill). 404 / 502 as anime's. Read-only. |
| `GET`    | `/{entry_id}` | Public | Get a single anime movie entry by public_id or UUID.                                                    |
| `POST`   | `/`            | Admin  | Create an anime movie entry. Body: `AnimeMovieCreate`: `release_status` defaults to `Not Released` and `release_type` to `Cinema` (a required fixed choice: 422 on a change to anything but `Cinema` / `ONA` / `Other`). On an ONA, create, `PUT` and `PATCH` all keep `release_date_jp` and `release_date_tw` equal - the date the body changed wins, otherwise JP. |
| `PUT`    | `/{entry_id}` | Admin  | Full update. Body: `AnimeMovieUpdate`.                                                     |
| `PATCH`  | `/{entry_id}` | Admin  | Partial update (e.g. watching status, rating). Body: raw JSON dict.                        |
| `POST`   | `/{entry_id}/complete` | Admin  | Sets completion fields (watching status to "Completed", timestamps); `release_status` becomes `Released`. |
| `DELETE` | `/{entry_id}` | Admin  | Delete an anime movie entry. Deletes its cast rows and voices and its image attachments; the attached image, and the downloaded cover file, go too unless anything else uses them. Logs to `deleted_record`.        |

**Response model:** `AnimeMovieResponse`

---

## Movie — `/api/movies`

| Method   | Path                   | Auth   | Description                                                                                                             |
| -------- | ---------------------- | ------ | ----------------------------------------------------------------------------------------------------------------------- |
| `GET`    | `/`                    | Public | List all movie entries. Optional params: `franchise_id`, `series_id`, `watching_status`, `release_status`, `movie_type`, `search_query`. |
| `GET`    | `/search-tmdb`         | `manage.catalog` | `?q=`, `limit`. Searches TMDB movies; `external_id` is a TMDB ref such as `movie/603`. Returns `ExternalSearchResult[]` (see [Add-tab picker searches](#add-tab-picker-searches)); 502 with a `detail` when the source fails. |
| `GET`    | `/tmdb-imdb-id`        | `manage.catalog` | `?ref=movie/603`. Resolves a picked TMDB ref to `{imdb_id, imdb_link}`. 422 on a malformed ref, 404 when TMDB has no IMDb id, 502 when TMDB fails. |
| `GET`    | `/{entry_id}`          | Public | Get a single movie entry by public_id or UUID.                                                                                       |
| `POST`   | `/`                    | Admin  | Create a movie entry. Body: `MovieCreate`; `release_status` defaults to `Not Released`. |
| `PUT`    | `/{entry_id}`          | Admin  | Full update of a movie entry. Body: `MovieUpdate`. |
| `PATCH`  | `/{entry_id}`          | Admin  | Partial update (e.g. watching status, rating). Does not re-run pipeline. Body: raw JSON dict.                           |
| `DELETE` | `/{entry_id}`          | Admin  | Delete a movie entry. Deletes its cast rows and voices and its image attachments; the attached image, and the downloaded cover file, go too unless anything else uses them. Logs to `deleted_record`.                                |
| `POST`   | `/{entry_id}/complete` | Admin  | Sets completion fields (watching status to "Completed", timestamps); `release_status` becomes `Released`.               |

**Response model:** `MovieResponse`

**IMDb pipeline:** the single-entry Replace (`POST /api/data-control/replace/movie/{entry_id}`, which the Add and Modify pages call after a save) extracts the IMDb ID from `imdb_link`, then asks TMDB only while a column it fills is empty (length, US release date, director credit, the cover file, or a status still empty or `Not Released`) and OMDb only while `imdb_rating` is empty. TMDB's columns are fill-only; the IMDb rating is overwritten when OMDb answers with one, and `ratings_refreshed_at` is stamped. When the day's OMDb quota is spent the entry is saved with TMDB's answer and the route answers 200 with the warning `OMDb: daily quota spent; ratings not refreshed`. TV Show and Cartoon follow the same rule on their own columns, a Special of either routed by TMDB's Find ([external-sources/tmdb-omdb.md](external-sources/tmdb-omdb.md)). `POST /` and `PUT /{entry_id}` fetch nothing.

---

## TV Show — `/api/tv-shows`

| Method   | Path                    | Auth   | Description                                                                                                                    |
| -------- | ----------------------- | ------ | ------------------------------------------------------------------------------------------------------------------------------ |
| `GET`    | `/`                     | Public | List all TV shows. Optional params: `franchise_id`, `series_id`, `watching_status`, `airing_status`, `region`, `search_query`. |
| `GET`    | `/search-tmdb`          | `manage.catalog` | `?q=`, `limit`. Searches TMDB TV series; `external_id` is a ref such as `tv/1399`. Returns `ExternalSearchResult[]` (see [Add-tab picker searches](#add-tab-picker-searches)); 502 with a `detail` when the source fails. |
| `GET`    | `/tmdb-imdb-id`         | `manage.catalog` | `?ref=tv/1399`. As on Movie. |
| `GET`    | `/{entry_id}`         | Public | Get a single TV show entry by public_id or UUID.                                                                                            |
| `POST`   | `/`                     | Admin  | Create a TV show entry. Body: `TVShowCreate`.                       |
| `PUT`    | `/{entry_id}`         | Admin  | Full update of a TV show entry. Body: `TVShowUpdate`. |
| `PATCH`  | `/{entry_id}`         | Admin  | Partial update (e.g. inline ratings). Does not re-run pipeline. Body: raw JSON dict.                                           |
| `POST`   | `/{entry_id}/complete` | Admin  | Sets completion fields (watching status to "Completed", episodes finished, timestamps).                                        |
| `DELETE` | `/{entry_id}`         | Admin  | Delete a TV show entry. Deletes its cast rows and voices and its image attachments; the attached image, and the downloaded cover file, go too unless anything else uses them. Logs to `deleted_record`.                                        |

**Response model:** `TVShowResponse`

---

## Cartoon — `/api/cartoon`

| Method   | Path                    | Auth   | Description                                                                                                                        |
| -------- | ----------------------- | ------ | ---------------------------------------------------------------------------------------------------------------------------------- |
| `GET`    | `/`                     | Public | List all cartoons. Optional params: `franchise_id`, `series_id`, `watching_status`, `airing_status`, `search_query`. |
| `GET`    | `/search-tmdb`          | `manage.catalog` | `?q=`, `limit`. Searches TMDB movies and TV series together (`/search/multi`). Returns `ExternalSearchResult[]` (see [Add-tab picker searches](#add-tab-picker-searches)); 502 with a `detail` when the source fails. |
| `GET`    | `/tmdb-imdb-id`         | `manage.catalog` | `?ref=movie/…` or `tv/…`. As on Movie. |
| `GET`    | `/{entry_id}`         | Public | Get a single cartoon entry by public_id or UUID.                                                                                                |
| `POST`   | `/`                     | Admin  | Create a cartoon entry. Body: `CartoonCreate`.                          |
| `PUT`    | `/{entry_id}`         | Admin  | Full update of a cartoon entry. Body: `CartoonUpdate`.                    |
| `PATCH`  | `/{entry_id}`         | Admin  | Partial update. Does not re-run pipeline. Body: raw JSON dict.                                                                     |
| `POST`   | `/{entry_id}/complete` | Admin  | Sets completion fields (watching status to "Completed", episodes finished, timestamps).                                            |
| `DELETE` | `/{entry_id}`         | Admin  | Delete a cartoon entry. Deletes its cast rows and voices and its image attachments; the attached image, and the downloaded cover file, go too unless anything else uses them. Logs to `deleted_record`.                                            |

**Response model:** `CartoonResponse`

---

## Manga — `/api/manga`

| Method   | Path                   | Auth   | Description                                                                                                                          |
| -------- | ---------------------- | ------ | ------------------------------------------------------------------------------------------------------------------------------------ |
| `GET`    | `/`                    | Public | List all manga. Optional params: `franchise_id`, `series_id`, `reading_status`, `serialization_status`, `search_query`. |
| `GET`    | `/search-mal`          | `manage.catalog` | `?q=`, `limit`. Searches MAL manga, excluding light novels and novels. Returns `ExternalSearchResult[]` (see [Add-tab picker searches](#add-tab-picker-searches)); 502 with a `detail` when the source fails. |
| `GET`    | `/mal-prefill/{mal_id}` | `manage.catalog` | The Add form's fields from one MAL manga record — see [MAL prefill](#mal-prefill). 404 / 502 as anime's. Read-only. |
| `GET`    | `/{entry_id}`          | Public | Get a single manga entry by public_id or UUID.                                                                                                    |
| `POST`   | `/`                    | Admin  | Create a manga entry. Body: `MangaCreate`.                                  |
| `PUT`    | `/{entry_id}`          | Admin  | Full update of a manga entry. Body: `MangaUpdate`.                            |
| `PATCH`  | `/{entry_id}`          | Admin  | Partial update. Does not re-run pipeline. Body: raw JSON dict.                                                                       |
| `POST`   | `/{entry_id}/complete` | Admin  | Sets completion fields (reading status to "Completed", volumes/chapters finished, serialization status).                             |
| `DELETE` | `/{entry_id}`          | Admin  | Delete a manga entry. Deletes its cast rows and voices and its image attachments; the attached image, and the downloaded cover file, go too unless anything else uses them. Logs to `deleted_record`.                                                |

**Response model:** `MangaResponse`

`next_vol_release_date_jp` and `next_vol_release_date_tw` - when the next
volume comes out - are ordinary optional fields on every body and the
response, in the partial-ISO release format and validated by the same
`release_date_validator` as `release_date`: a value that is not `YYYY`,
`YYYY-MM` or `YYYY-MM-DD` (after normalising) is a 422, and a blank is `null`.

---

## Book — `/api/book`

| Method   | Path                   | Auth   | Description                                                                                                                           |
| -------- | ---------------------- | ------ | ------------------------------------------------------------------------------------------------------------------------------------- |
| `GET`    | `/`                    | Public | List all books. Optional params: `franchise_id`, `series_id`, `reading_status`, `serialization_status`, `search_query`. `units` are eagerly loaded (`selectinload`) on every row. |
| `GET`    | `/search-mal`          | `manage.catalog` | `?q=`, `limit`. Searches MAL light novels and novels. Returns `ExternalSearchResult[]` (see [Add-tab picker searches](#add-tab-picker-searches)); 502 with a `detail` when the source fails. |
| `GET`    | `/mal-prefill/{mal_id}` | `manage.catalog` | The Add form's fields from one MAL manga record (MAL files novels as manga) — see [MAL prefill](#mal-prefill). 404 / 502 as anime's. Read-only. |
| `GET`    | `/search-openlibrary`  | `manage.catalog` | `?q=`, `limit`. Searches Open Library works; `external_id` is the `OL…W` id. Returns `ExternalSearchResult[]` (see [Add-tab picker searches](#add-tab-picker-searches)); 502 with a `detail` when the source fails. |
| `GET`    | `/{entry_id}`          | Public | Get a single book entry by public_id or UUID.                                                                                                      |
| `POST`   | `/`                    | Admin  | Create a book entry. Body: `BookCreate`.                                      |
| `PUT`    | `/{entry_id}`          | Admin  | Full update of a book entry. Body: `BookUpdate`.                                |
| `PATCH`  | `/{entry_id}`          | Admin  | Partial update. Does not re-run pipeline. Body: raw JSON dict.                                                                        |
| `POST`   | `/{entry_id}/complete` | Admin  | Sets completion fields: reading status "Completed"; volumes finished = the volume total the row displays (TW or original), unchanged on a chapter or arc display; a volume-only book (輕小說, 小說) stops there, its arc and chapter progress untouched; otherwise with arc rows every arc closed and chapters = their counts' sum, otherwise chapters = the chapter total when known; serialization status 完結 unless it is 腰斬. No total is changed. |
| `DELETE` | `/{entry_id}`          | Admin  | Delete a book entry. `book_unit` rows cascade-delete (`ON DELETE CASCADE`), their cover attachments released with the book's. Deletes its cast rows and voices and its image attachments; the attached image, and the downloaded cover file, go too unless anything else uses them. Logs to `deleted_record`. |

**Response model:** `BookResponse`

**`units` — the `book_unit` child rows.** `POST`/`PUT` bodies accept an
optional `units: BookUnitWrite[]` array (`BookCreate`/`BookUpdate`, via
`BookBase.units`), and so does `PATCH`: the router lifts `units` out of
every write body before the row is touched (`MediaTypeSpec.nested_collections`)
and hands it to `write_book_units`. A missing `units` key leaves the
existing rows untouched; an empty array `[]` deletes them all. Each item:

- `system_id` (optional) — present on an item to update that existing row,
  absent to insert a new one. Separately: any **existing** row whose
  `system_id` appears in no item of the array is **deleted** — deletion is
  by the array omitting an id, not by an item lacking the field.
- `unit_kind` — one of `volume`, `arc`, `story`, `chapter`, and one the
  book's `type` holds: `輕小說` and `小說` volume only, `網路小說` arc only,
  `短篇集`, `指南/設定集` and `其他` volume, story and chapter
  (`check_book_unit_kinds`). Checked on change: a unit whose kind the save
  leaves as it is, under a type it leaves as it is, is not checked; a new or
  re-kinded unit, or every unit when the type changes, is. Anything else is
  **422** - `"A 小說 holds volume units, not arc; change or remove those
  units first."`, or `"Unit kind 'x' is not on its list (...)."` - before
  anything is written.
- `position` (float, required) — order within the book; not unique.
- `unit_key`, `name_cn`, `name_en` (all optional strings).
- `ch_count` (optional float) — only meaningful on `unit_kind = "arc"`; the
  router (`write_book_units`) forces it to `null` on any other kind before
  the row is written, regardless of what the client sent, so a re-kinded row
  cannot trip `ck_book_unit_ch_count_arc_only`.
- `release_date_jp`, `release_date_tw` (optional strings, any kind) — the
  unit's own release dates in the partial-ISO format. A malformed value is a
  422 on every write: `BookUnitWrite`'s `release_date_validator` answers it on
  `POST` / `PUT`, and `write_book_units` on `PATCH`, whose body is a raw dict.
  A blank is `null`.

Each unit in a response also carries `cover_image_file`, the unit's cover. It
is not a `units` item field: the cover is set and removed through the image
library ([`/api/images`](#images--apiimages), owner type `book-unit`), and a
units save leaves it as it is.

The list (`GET /`) carries every book's `units`, dates and covers included,
which is all Future Releases needs to list upcoming units under their books;
there is no separate units read.

An item carries **no** `my_rating` or `remark`: a unit's rating and remark
are each reader's own, written through
[`PUT /api/me/book-units/{unit_id}`](#my-ratings--apime). An item that still
names either has the key ignored, as every catalogue write ignores a personal
field, so a units save neither files the writer's opinion nor clears anybody's.

The response's `units` array (`BookUnitResponse[]`) mirrors the same fields
plus `system_id` and a computed field, **`display_key`**: an explicit
`unit_key` if set, otherwise a generated label like `"Vol 1"` / `"Arc 2"`
(`unit_display_key`, prefix from `BOOK_UNIT_KEY_PREFIX` — see
[options.md](options.md#book-unit-kinds-apputilsconstantspy)). `display_key`
is display-time only; it is never stored.

Every write (create, update and patch, whether or not it carries `units`) recomputes
`arc_total`, `ch_total`, `ch_fin` from the book's arc rows and normalises
`arc_fin`/`ch_fin_in_arc` — see
[R12](business-logic/R12-personal-tracking.md#book-progress-through-arcs-and-chapters).

---

## Comic — `/api/comic`

Western comic runs. Enriched from Comic Vine by volume ID — see the Comic
Fill/Replace notes under Data Control below.

| Method   | Path                   | Auth   | Description                                                                                                                           |
| -------- | ---------------------- | ------ | ------------------------------------------------------------------------------------------------------------------------------------- |
| `GET`    | `/`                    | Public | List all comics. Optional params: `franchise_id`, `series_id`, `reading_status`, `serialization_status`, `search_query`. |
| `GET`    | `/{entry_id}`          | Public | Get a single comic entry by public_id or UUID.                                                                                                     |
| `POST`   | `/`                    | Admin  | Create a comic entry. Body: `ComicCreate`. |
| `PUT`    | `/{entry_id}`          | Admin  | Full update of a comic entry. Body: `ComicUpdate`.        |
| `PATCH`  | `/{entry_id}`          | Admin  | Partial update. Does not re-run pipeline. Body: raw JSON dict.                                                                        |
| `POST`   | `/{entry_id}/complete` | Admin  | Sets completion fields (reading status to "Completed", serialization status to `完結` unless it is `腰斬`, issues finished/total snapped to the higher of the two). |
| `DELETE` | `/{entry_id}`          | Admin  | Delete a comic entry. Deletes its cast rows and voices and its image attachments; the attached image, and the downloaded cover file, go too unless anything else uses them. Logs to `deleted_record`.                                                 |
| `GET`    | `/search-comicvine`   | `manage.catalog` | `?q=`, `limit`. Searches Comic Vine volumes so the right run can be identified; `detail` carries the publisher and issue count. Returns `ExternalSearchResult[]` (see [Add-tab picker searches](#add-tab-picker-searches)); 502 with a `detail` when the source fails. |

**Response model:** `ComicResponse`

---

## Game — `/api/game`

One row is a **purchasable** — a base game, a DLC, an expansion or a bundle —
not a work; a DLC is an ordinary game row carrying `base_game_id`. Generated
by the router factory from `MEDIA_REGISTRY["game"]`, so it is the standard
media-entry surface with two additions: an `ownership` list filter and a
nested `copies` collection.

| Method   | Path                   | Auth   | Description |
| -------- | ---------------------- | ------ | ----------- |
| `GET`    | `/`                    | Public | List all games. Optional params: `franchise_id`, `series_id`, `playing_status`, `release_status`, `game_type`, `search_query`, plus **`ownership`** (see below). |
| `GET`    | `/search-igdb`         | `manage.catalog` | `?q=`, `limit`. Searches IGDB; `external_id` is the numeric IGDB id, `link` the public slug page (which `extract_igdb_id` cannot parse, so the form writes `igdb_id` itself). Returns `ExternalSearchResult[]` (see [Add-tab picker searches](#add-tab-picker-searches)); 502 with a `detail` when the source fails. |
| `GET`    | `/igdb-names/{igdb_id}` | `manage.catalog` | The CN and JP names IGDB holds for a picked game, for the Add form: `{"name_cn": str \| null, "name_jp": str \| null}` (see [IGDB names](#igdb-names)). `igdb_id` must be ≥ 1 (422 otherwise); 404 when IGDB has no game with the id; 502 with a `detail` when IGDB fails. |
| `GET`    | `/{entry_id}`          | Public | One game by public_id or UUID. |
| `POST`   | `/`                    | Admin  | Create. Body: `GameCreate` — every `games` column plus `copies` and the shared source-write fields. Fetches nothing: IGDB and Steam are the single-entry Replace's (`/replace/game/{entry_id}`). |
| `PUT`    | `/{entry_id}`          | Admin  | Full update. Body: `GameUpdate`. Fetches nothing. `is_main` is a fixed choice (`GAME_IS_MAIN`), checked on change (422). |
| `PATCH`  | `/{entry_id}`          | Admin  | Partial update, raw JSON dict. `copies` is honoured here too — the nested writer coerces a copy's `system_id` from a JSON string, since a PATCH body never passes through the schema. |
| `POST`   | `/{entry_id}/complete` | Admin  | Sets `playing_status = "Completed"` and **nothing else**: `completion_level`, the three `all_*` flags and the achievement pair are independent axes only the user can judge. |
| `DELETE` | `/{entry_id}`          | Admin  | Delete. Cascades to `game_copy`. Deletes its cast rows and voices and its image attachments; the attached image, and the downloaded cover file, go too unless anything else uses them. Logs to `deleted_record` under type `Game`. |

**Response model:** `GameResponse` — the columns, `display_name`, `copies`,
the `sources` / credit / tag link fields, and the two virtual plan flags
`play_next` and `to_replay` (declared on the schema explicitly: the router
factory sets them, but pydantic drops an undeclared field silently).

**`note_section_marks`** is a response field only: the note sections marked
Not needed, `{key: "not_needed"}` or `null`. A `PATCH` carrying it leaves it
alone (`OWN_ROUTE_COLUMNS` in `app/routers/_patching.py`); it is written
through [`/api/note-section-marks`](#note-section-marks--apinote-section-marks).

**`copies`** is a nested collection, on the contract `units` established for
books: a `GameCopyIO` item with a `system_id` updates that row, one without
inserts, and a row the payload omits is **deleted**. Omitting the key
entirely (`null`) means "not supplied" and leaves the rows alone; `[]` clears
them. Nothing beyond its `system_id` makes a copy unique: one account may
hold several copies of a game on one storefront and format, and two accounts
each hold their own. Beside the purchase, a copy carries `sell_price` / `sell_currency`
and `hours_played` (decimal hours); both are stored as sent and nothing
reads them back into the game's own `hours_played` or the spend checks.
The `copies` of these entry routes are the editor's own, written from the
Add / Modify form; every holder of `self.list` writes its own through
[`PUT /api/me/copies/{media_id}`](#my-copies--apime), on the same contract,
from the detail page's My tracker card. A caller without `self.list` has its
`copies` skipped and the rest of the save goes through.

**The `copies` array carries only the acting user's rows**, on the read side
of both the list and the detail route (`attach_own_copies`). A copy is a
purchase record, not a fact about the game, so the relationship holds every
account's rows and the response must not — and `GameCopyIO` exposes no
`user_id`, so nothing downstream could tell them apart. A caller with no
account sees an empty array rather than somebody else's purchases.

It is scoped by populating the loaded value, **never** by assigning a
filtered list to the relationship: `Game.copies` is `cascade="all,
delete-orphan"`, so an assignment would orphan every row the filter dropped
and delete it on the next flush.

**`?ownership=Owned`** filters on the derived value rather than a column:
there is no `games.ownership`, so the filter is an `EXISTS` over `game_copy`
for a row whose `ownership` equals the value passed. A game with a Wishlist
copy on one store and an Owned copy on another therefore matches **both**
`?ownership=Owned` and `?ownership=Wishlist`. The `ownership` field on
`GameResponse` is the single word `derive_game_ownership` computes from the
copies the response carries - the caller's own - with precedence Owned →
Subscription → Wishlist → Not Owned, and `null` when none of them holds one.

`steam_appid` / `steam_link` are normally adopted from IGDB by the fill, and
Steam's autofill keys off `steam_appid` - see
[external-sources/steam.md](external-sources/steam.md). The Fill pipeline
behind `igdb_id` is described in [external-sources/igdb.md](external-sources/igdb.md).
The three `hltb_*` times are typed by hand on Add and Modify; no pipeline
writes them.

---

## H-Comic — `/api/h-comic`

Adult comics, a **gated type**: every entry carries the `h-comic` content
label, so a session whose mode lacks it (every mode but `unrestricted`) gets
**404** on the detail route and never finds an entry in the list or in
search, as for any label-hidden entry
([authorization.md](authorization.md#gated-types)). Generated by the router
factory from `MEDIA_REGISTRY["h_comic"]`, plus a MAL picker and its prefill.
The single-entry Replace fills from Tenrai (keyed on `mal_id`),
fill-only ([external-sources/tenrai.md](external-sources/tenrai.md)).

| Method   | Path                   | Auth   | Description |
| -------- | ---------------------- | ------ | ----------- |
| `GET`    | `/search-mal`          | `manage.catalog`, and a mode that shows h-comic | `?q=`, `limit`. Searches MAL manga in the Hentai genre (`genres=12`), excluding light novels and novels. Returns `ExternalSearchResult[]` (see [Add-tab picker searches](#add-tab-picker-searches)); 502 with a `detail` when the source fails. **404** to a session whose mode hides h-comic, as a route that does not exist. |
| `GET`    | `/mal-prefill/{mal_id}` | `manage.catalog`, and a mode that shows h-comic | The Add form's fields from one MAL manga record — see [MAL prefill](#mal-prefill). 404 / 502 as anime's, and 404 to a session whose mode hides h-comic. Read-only. |
| `GET`    | `/`                    | Public | List. Optional params: `franchise_id`, `series_id`, `reading_status`, `serialization_status`, `region`, `search_query` (matched against all five name columns). |
| `GET`    | `/{entry_id}`          | Public | One entry, by `public_id` or UUID. |
| `POST`   | `/`                    | Admin  | Create. Body: `HComicCreate`; **`region` is required** (`JP` / `KR`). Fetches nothing: Tenrai is the single-entry Replace's (`/replace/h-comic/{entry_id}`). |
| `PUT`    | `/{entry_id}`          | Admin  | Full update. Body: `HComicUpdate`. `region` may be omitted, but not sent as `null` (422). |
| `PATCH`  | `/{entry_id}`          | Admin  | Partial update, raw JSON dict. The fixed choices are checked on change here too (422). `animation_status` follows the derived-status rule below. |
| `POST`   | `/{entry_id}/complete` | Admin  | `reading_status = "Completed"`; `serialization_status` becomes `完結` unless it is `腰斬`; the region's counter reaches its total (`page_fin = page_total` on JP, `ch_fin = ch_total` on KR). |
| `DELETE` | `/{entry_id}`          | Admin  | Delete. Deletes its cast rows and voices and its image attachments; the attached image, and the downloaded cover file, go too unless anything else uses them. Logs to `deleted_record` under type `H-Comic`. |

**Payload fields** (`HComicBase`): `franchise_id`, `series_id`,
`h_comic_name_en` / `_cn` / `_alt` / `_jp` / `_kr`, `region`, `originality`,
`animation_status`, `series_number`, `serialization_status`, `page_total`,
`ch_total`, `ch_behind`, `release_date`, `end_date`, `mal_id`, `mal_link`,
the personal `reading_status` (default `Might Read`),
`my_rating`, `page_fin`, `ch_fin`, `usefulness`, `completed_at`, the plan flags
`read_next` / `to_reread`, `cover_image_file`, `cover_image_focus`, and `sources`.
`region`, `originality`, `animation_status` and `usefulness` are fixed
choices, checked on change ([options.md](options.md#fixed-choice-fields-refused-on-change))
- a blank string reads as `null`, and a change to anything else unknown is
422; `region` may not be blank.

**Every write keeps two invariants** (`app/services/domain/h_comic.py` for the
region, `app/services/domain/gated_labels.py` for the label):

- **Region.** The columns the region does not use are cleared whatever the
  payload says - on KR `originality`, `animation_status`, `series_number`,
  `page_total` and the reader's `page_fin`; on JP `ch_total`, `ch_behind`
  and the reader's `ch_fin`, and every account's highlight group order on the
  entry is deleted.
- **Label.** The `h-comic` label is attached if missing.

**Franchise.** An h-comic auto-resolves only into a franchise of the
restricted family - `H-Comic`, `Hentai` or `H-Game` - and auto-creates one of
type `H-Comic`, labelled. A `franchise_id` naming a franchise of another
family is **422** - and so, the other way round, is a mainstream entry's
`franchise_id` naming a restricted-family franchise. The check is the factory's, for every media type, on
`POST` and `PUT` (see [entry-types.md](entry-types.md)). `PATCH` does not move
an entry - `franchise_id` is on `media`, not the entry's table, so it is
skipped - but a foreign `franchise_id` in a PATCH body is refused all the same.

**Derived `animation_status`.** While a JP entry has `adaptation` relations
from hentai entries, the served `animation_status` is derived - `Animated` if
any of those hentai is `Airing` or `Finished Airing`, otherwise `Announced` -
and `animation_status_source` is `"derived"`; otherwise it is the stored value
and the source is `"manual"` (`null` on KR). An entry with no region, or a
region off the list (older data, Pull), is never derived: it serves the
stored value as `"manual"`. On `POST` / `PUT` / `PATCH` while derived, sending the derived or the stored value changes nothing, and any other
value is **422**. See
[entry-types.md](entry-types.md#h-comic-animation-status-attach_animation_status-appservicesdomainh_comicpy).

**`highlight_group_order`** is a response field only: the VIEWER'S own order
of the KR highlight groups (see
[systems/notes.md](systems/notes.md#h-comic-highlights-h_comic_highlights)),
a list of female character names, or `null` for nobody signed in, for no
order, and always on a JP entry. It is written by
[`PUT /api/me/highlight-group-order/{media_id}`](#my-highlight-group-order--apime);
an entry write that sends it has the key ignored.

**Response model:** `HComicResponse` — the columns, the personal fields,
`display_name` (the display order: CN → EN → Alt → JP → KR), `public_id`, `content_labels`,
`sources`, `credit_refs`, `animation_status_source`, and the link fields
`illustrator`, `author`, `club`, `original_source`, `h_genre_plot`,
`h_genre_appearance`, `h_genre_relation`.

---

## Hentai — `/api/hentai`

Adult anime, one entry per episode, a **gated type**: every entry carries the
`hentai` content label, so a session whose mode lacks it (every mode but
`unrestricted`) gets **404** on the detail route and never finds an entry in
the list or in search ([authorization.md](authorization.md#gated-types)).
Generated by the router factory from `MEDIA_REGISTRY["hentai"]`, plus a MAL
picker and its prefill.

| Method   | Path                   | Auth   | Description |
| -------- | ---------------------- | ------ | ----------- |
| `GET`    | `/search-mal`          | `manage.catalog`, and a mode that shows hentai | `?q=`, `limit`. Searches MAL anime rated Rx (`rating=rx`). Returns `ExternalSearchResult[]` (see [Add-tab picker searches](#add-tab-picker-searches)); 502 with a `detail` when the source fails. **404** to a session whose mode hides hentai, as a route that does not exist. |
| `GET`    | `/mal-prefill/{mal_id}` | `manage.catalog`, and a mode that shows hentai | The Add form's fields from one MAL anime record — see [MAL prefill](#mal-prefill). 404 / 502 as anime's, and 404 to a session whose mode hides hentai. Read-only. |
| `GET`    | `/`                    | Public | List. Optional params: `franchise_id`, `series_id`, `watching_status`, `airing_status`, `source_material`, `search_query` (matched against all five name columns). |
| `GET`    | `/{entry_id}`          | Public | One entry, by `public_id` or UUID. |
| `POST`   | `/`                    | Admin  | Create. Body: `HentaiCreate`. Fetches nothing: Tenrai is the single-entry Replace's (`/replace/hentai/{entry_id}`). |
| `PUT`    | `/{entry_id}`          | Admin  | Full update. Body: `HentaiUpdate`. |
| `PATCH`  | `/{entry_id}`          | Admin  | Partial update, raw JSON dict. The hentai vocabularies are checked here too (422). |
| `POST`   | `/{entry_id}/complete` | Admin  | `watching_status = "Completed"`; `airing_status` becomes `Finished Airing` (the TV rule, `mark_tv_catalog`). |
| `DELETE` | `/{entry_id}`          | Admin  | Delete. Deletes its cast rows and voices and its image attachments; the attached image, and the downloaded cover file, go too unless anything else uses them. Logs to `deleted_record` under type `Hentai`. |

**Payload fields** (`HentaiBase`): `franchise_id`, `series_id`,
`hentai_name_en` / `_cn` / `_roman` / `_jp` / `_alt`, `source_material`,
`originality`, `series_number`, `airing_status`, `release_date`, `mal_id`,
`mal_link`, the personal `watching_status` (default `Might Watch`),
`my_rating`, `usefulness`, `completed_at`, the plan flags `watch_next` /
`to_rewatch`, `cover_image_file`, `cover_image_focus`, and `sources`. `source_material`
(`HENTAI_SOURCE_MATERIALS`), `originality` (`H_COMIC_ORIGINALITY`),
`airing_status` (`AiringStatus`) and `usefulness` (`H_COMIC_USEFULNESS`) are
fixed choices, checked on change ([options.md](options.md#fixed-choice-fields-refused-on-change))
- a blank string reads as `null`, and a change to anything else unknown is
422.

**Every write keeps the label on** (`app/services/domain/hentai.py`): the
`hentai` label is attached if missing.

**Franchise.** A hentai auto-resolves only into a franchise of the restricted
family - so a hentai named after an h-comic joins that h-comic's franchise -
and auto-creates one of type `Hentai`, labelled `hentai`. A `franchise_id`
naming a franchise of another family is **422** (the factory's check, as for
every type).

**Response model:** `HentaiResponse` — the columns, the personal fields,
`display_name` (the display order: CN → EN → Roman → Alt → JP), `public_id`, `content_labels`,
`sources`, `credit_refs`, `studio_refs`, and the link fields `studio`,
`director`, `author`, `h_genre_plot`, `h_genre_appearance`, `h_genre_relation`.

---

## H-Game — `/api/h-game`

Adult games, a **gated type**: every entry carries the `h-game` content label,
so a session whose mode lacks it (every mode but `unrestricted`) gets **404**
on the detail route and never finds an entry in the list or in search
([authorization.md](authorization.md#gated-types)). Generated by the router
factory from `MEDIA_REGISTRY["h_game"]`, plus Game's IGDB picker.

| Method   | Path                   | Auth   | Description |
| -------- | ---------------------- | ------ | ----------- |
| `GET`    | `/search-igdb`         | `manage.catalog`, and a mode that shows h-game | `?q=`, `limit`. Searches IGDB so the admin can pick the entry and store its `igdb_id` - Game's search, under this route. Returns `ExternalSearchResult[]` (see [Add-tab picker searches](#add-tab-picker-searches)); 502 with a `detail` when the source fails. **404** to a session whose mode hides h-game, as a route that does not exist. |
| `GET`    | `/igdb-names/{igdb_id}` | `manage.catalog`, and a mode that shows h-game | Game's `/igdb-names/{igdb_id}`, under this route, and **404** to a session whose mode hides h-game: the CN and JP names IGDB holds for the picked game (see [IGDB names](#igdb-names)). |
| `GET`    | `/`                    | Public | List. Optional params: `franchise_id`, `series_id`, `playing_status`, `release_status`, `game_type`, `playstyle`, `language_availability`, `ownership` (the acting user's copies, as for game), `search_query` (all five name columns). |
| `GET`    | `/{entry_id}`          | Public | One entry, by `public_id` or UUID. |
| `POST`   | `/`                    | Admin  | Create. Body: `HGameCreate`. Fetches nothing: DLsite, IGDB and Steam are the single-entry Replace's (`/replace/h-game/{entry_id}`). |
| `PUT`    | `/{entry_id}`          | Admin  | Full update. Body: `HGameUpdate`. |
| `PATCH`  | `/{entry_id}`          | Admin  | Partial update, raw JSON dict. The fixed choices are checked on change here too (422). |
| `POST`   | `/{entry_id}/complete` | Admin  | `playing_status = "Completed"`; nothing on the catalogue side, as for game. |
| `DELETE` | `/{entry_id}`          | Admin  | Delete. Deletes its cast rows and voices and its image attachments; the attached image, and the downloaded cover file, go too unless anything else uses them. Logs to `deleted_record` under type `H-Game`. The entry's `game_copy` rows go with its `media` row. |

**Payload fields** (`HGameBase`): `franchise_id`, `series_id`,
`h_game_name_cn` / `_en` / `_jp` / `_roman` / `_alt`, `series_number`,
`playstyle`, `game_type`, `is_main`, `base_game_id`, `release_status`, `release_date`,
`current_patch`, `completion_level`, `all_endings`, `all_cg`,
`steam_progress_sync`, `achievements_earned` / `_total`, the three `hltb_*`,
the six `price_*`, `language_availability`, `dialogue_audio` (list),
`sound_effect` (list), `h_presentation` (list), `art_style` (list),
`h_art_style` (list), `platform` (list), `igdb_id` / `igdb_link`, `steam_appid` / `steam_link`,
`dlsite_link_jp` / `_tw`,
`type_slots`, `cover_image_file`, `cover_image_focus`, the personal `playing_status` (default
`Might Play`), `my_rating`, `usefulness`, `completed_at`, the plan flags
`play_next` / `to_replay`, `sources` and `copies` (Game's
`GameCopyIO` rows and contract).

`playstyle`, `language_availability` and `usefulness` are single values from
their vocabularies ([options.md](options.md)); a blank string reads as `null`.
`dialogue_audio`, `sound_effect`, `h_presentation`, `art_style`,
`h_art_style` and `platform` are lists over theirs,
de-duplicated and stored in vocabulary order, a stored value off the list
after the listed ones - `[]` is kept, and differs from `null`. Each is a fixed
choice, checked on change: a value a save adds that is outside its
vocabulary is **422**, and so is a list field sent as anything but a list.

**Every write keeps the label on** (`app/services/domain/h_game.py`): the
`h-game` label is attached if missing.

**Franchise.** An h-game auto-resolves only into a franchise of the
`restricted` family - `H-Game`, `H-Comic` or `Hentai` - so an h-game named
like an existing h-comic or hentai franchise joins it, and otherwise
auto-creates one of type `H-Game`, labelled. A `franchise_id` naming an
`H-Comic` or `Hentai` franchise is accepted; one naming a mainstream franchise
(`Game`, `Anime`, ...) is **422**.

**`highlight_group_order`** is a response field only, the viewer's own order
of the highlight groups, as on h-comic; every h-game takes one.

**`note_section_marks`** is a response field only, as on game.

**Response model:** `HGameResponse` — the columns, the personal fields,
`display_name` (the display order: CN → EN → Roman → Alt → JP), `public_id`, `base_game`
(`GameRef`), `copies` (the acting user's own) and the derived `ownership`,
`content_labels`, `sources`, `credit_refs`, `studio_refs` and the link fields
`studio`, `h_game_genre`, `h_game_theme`, `h_genre_plot`, `h_genre_appearance`,
`h_genre_relation`. `h_game_genre` and `h_game_theme` are h-game's own gated
vocabularies (`H Game Genre`, `H Game Theme`), written through the credits
endpoint under the same keys and never filled by a pipeline.

---

## Order — `/api/order`

Named, ordered, cross-media-type viewing guides owned by a franchise or a
collection. Reads are public; every write to an order is admin-only, and a
member's own follows are written under `self.list`.

| Method   | Path                          | Auth   | Description                                                                                                                                        |
| -------- | ----------------------------- | ------ | -------------------------------------------------------------------------------------------------------------------------------------------------- |
| `GET`    | `/lists`                      | Public | List order summaries (no items). Optional params: `franchise_id`, `collection_id`, `series_id` (owner filters), `search_query`, `auto` (`exclude` hides generated lists, `only` shows just them), `limit` (≤2000), `offset`. Sorted most-recommended, then default, then `sort_index`, then name. An order whose owning collection, franchise or series the viewer's mode hides is left out. |
| `GET`    | `/lists/{system_id}`          | Public | One order with its items **resolved** to display data. A step naming a media entry hidden from the viewer is left out, on a hand-built and a built-in order alike. 404 when its owning group is hidden from the viewer, as for a missing order. |
| `GET`    | `/candidates`                 | Public | Every entry an order for this owner may include, flattened across the twelve media tables, in the resolver's shape (`display_name`, `cover_image_file`, `cover_image_focus`, `franchise_id`, `status`, `total_episodes`, `ep_special`). Exactly one of `franchise_id` / `collection_id` / `series_id` required (400 otherwise); a series owner is the entries whose own `series_id` is that series, not widened to its franchise. 404 when the owner is hidden from the viewer; a collection's hidden member franchises are skipped. |
| `POST`   | `/lists`                      | Admin  | Create an order. Body: `OrderListCreate`. 400 unless exactly one owner is given.                                                               |
| `PUT`    | `/lists/{system_id}`          | Admin  | Full update. Body: `OrderListUpdate`. 400 if it names a different owner - an order's owner is fixed at creation.                              |
| `PATCH`  | `/lists/{system_id}`          | Admin  | Partial update (inline edits). Body: raw JSON dict. 400 if it names a different owner.                                                             |
| `DELETE` | `/lists/{system_id}`          | Admin  | Delete an order. Items cascade; the media entries are untouched. Not recorded in Data History.                                    |
| `POST`   | `/lists/{system_id}/duplicate` | Admin | Copy an order and its steps into a new, editable list named `"<name> (Copy)"`. Keeps the owner, type, note and `sort_index`; clears `is_default` and `is_most_recommended`; always sets `auto_source` to null. A built-in source has its generated steps written out as real rows. 404 on an unknown id. |
| `POST`   | `/lists/{system_id}/items`    | Admin  | Add a step. Appends unless `position` is given. Body: `OrderItemCreate`. 400 on an unknown media type or a nonexistent entry; 422 on a negative `ep_start`, `ep_end` or `position` ("Start episode cannot be below 0."), and on a refused range: any range on a whole-only type, an end before the start, or a start or end past the media entry's known total (`ep_total`, or `issue_total` for a comic; none when unknown). |
| `PUT`    | `/items/{item_id}`            | Admin  | Full update of one step. Body: `OrderItemUpdate`. 422 on a negative range or position, or a refused range, as `POST` - checked on the step as it will be saved, when the body touches the range or the media entry.                                                |
| `PATCH`  | `/items/{item_id}`            | Admin  | Partial update (episode range, optional flag, note). Body: raw JSON dict. 422 on a negative range or position, or a refused range, as `PUT`.                                                                          |
| `DELETE` | `/items/{item_id}`            | Admin  | Remove one step.                                                                                                                                   |
| `GET`    | `/follows`                    | `self.list` | The caller's followed orders, each a `OrderFollowSummary`: `list`, `owner` (`tier`, `system_id`, `public_id`, `display_name`), `importance` (the follow's rung), `skipped` (the step ids it skips), `done` and `total` (over the steps the follow admits - at or above its importance, not skipped - `done` being those finished), `now` (every active step), `up_next` (the first pending, unskipped step at or above the follow's importance, or null) and `up_next_released` (only when `up_next` is unreleased: the first such step after it that is out, or null when there is none). |
| `GET`    | `/follows/entry/{entry_id}`   | `self.list` | The followed orders that step through one entry (`media.system_id`), each a `OrderEntryFollow`: `list`, `owner`, `importance`, `total` and one `occurrences` element per step naming the entry, with `step`, `next` (the direct next from that step), `coming_up` (the next Recommended and/or Essential steps after it) and `next_released` (only when `next` is unreleased: the first candidate after it that is out, or null when there is none). `[]` when none does. |
| `PUT`    | `/lists/{system_id}/follow`   | `self.list` | Follow the order (`public_id` or UUID), replacing the caller's follow of another order in the same group and dropping that follow's skips. Optional body `OrderFollowRequest` `{importance}`: a new follow takes it or `Normal`, an existing one changes to it or keeps its own. Idempotent. Answers the order's `OrderFollowSummary`. 404 on an unknown order, 422 on an importance changed to a value off its list. |
| `DELETE` | `/lists/{system_id}/follow`   | `self.list` | Unfollow; the follow's skips go with it. 404 when the order is unknown or not followed. |
| `PUT`    | `/lists/{system_id}/follow/skips/{step_id}` | `self.list` | Mark one step of a followed order to skip. `step_id` is the step's `system_id` from the order detail. Idempotent. Answers the order's `OrderFollowSummary`. 404 when the order is unknown or not followed, or the step is not one of its steps for this viewer. |
| `DELETE` | `/lists/{system_id}/follow/skips/{step_id}` | `self.list` | Clear a skip mark. Idempotent. Answers the order's `OrderFollowSummary`. 404 when the order is unknown or not followed. |
| `PUT`    | `/lists/{system_id}/reorder`  | Admin  | Renumber positions to 1..N, and optionally re-file each step into a part. Body: `OrderReorder` (`item_ids`, optional `section_ids`, optional `section_positions`). 400 unless the payload names every step the editor can see exactly once (a step on a media entry their mode hides keeps its position, and the steps sent take the remaining positions), if `section_positions` names a part twice or misses one, or if the order would split a part. Replies with the order's detail filtered as the editor's read is: a step on a media entry hidden from them is left out. |

`OrderReorder.section_ids` is optional and runs parallel to `item_ids` —
one entry per step, `null` for unfiled. Order and part travel in one request
because a drag changes both at once; committing them separately would leave the
guide reordered but still filed under the part the step was dragged out of.
Omitting it leaves every step filed where it already is. An order that would
split a part is rejected with 400 and nothing is written.

`OrderReorder.section_positions` is optional too: a list of
`{section_id, position}` naming **every** part of the list exactly once (400
otherwise, before anything is written), and each part's `position` is written
in the same commit as the steps. It carries positions rather than an id order
because an empty part is anchored by a fractional position between two steps'
1..N positions, and renumbering parts 1..N would draw every empty part after
the wrong step. The editor sends it on every move, so moving a part — steps
and all, or empty — is one request. Omitting it leaves every part where it
is.

**Built-in orders.** A list with an `auto_source` (`release` or `release-<type key>`) has no
`order_item` rows: `GET /lists/{id}` computes its steps from the entries'
release dates each time, so entries added later appear on their own. The
steps are built for the viewer: a media entry hidden from them by their
role's media-type permission or their mode's content labels is not a step,
and `GET /lists` counts the order's `item_count` and `media_types` the same
way. Every item
endpoint (add, update, delete, reorder) returns 400 for such a list, while the
list's own name, type, note and flags stay editable. The one exception is
`POST /lists/{id}/duplicate`, which is how a built-in becomes editable: it
materializes the generated steps into a hand-built copy. `GET /lists` accepts
`auto=exclude` / `auto=only`, since built-in lists would otherwise bury the
hand-built ones in any cross-owner view, and `series_id` as an owner filter.

Ordering reads the columns named in `release_date.RELEASE_PRIORITY` — JP then
TW for anime and anime movies, TW then USA for movies, and `release_date` for everything
else. A date missing precision resolves to the **first of that period**: a bare
year is 1 January, a month and year the 1st of that month, so a year-only manga
ties with a 1 January release rather than sorting just ahead of it, and the two
are separated by name. Entries with no parseable date at all sink to the bottom.

The built-in kinds are `release` (Release Order, every type) and one per
media type, `release-<type key>` (Release Order (<type label>), that type's
media entries only: `release-anime`, `release-tv-show`, ...). A per-type
order exists for a franchise or series only when the owner holds media
entries of 2+ media types and 2+ media entries of its type; a collection gets
Release Order only. A series-owned order cannot contain anime movies —
`anime_movies` has no `series_id` column. A per-type order is hidden as its
media type is: `GET /lists` leaves it out and its detail is 404 for a viewer
whose role lacks the type or whose mode hides the gated type.

A built-in order is refused when the scope holds fewer than **2** media
entries — a franchise that is a single movie, TV series or book has nothing
to order — and for a collection with `no_built_in_orders` set (迪士尼, whose
members are unrelated standalone works), its franchises and their series.

**Following.** The four follow routes are gated on `self.list` (401 otherwise,
an admin account included) and read or write only the caller's own
`order_follow` rows. A user follows at most one order per franchise,
series or collection, held by the database (`uq_order_follow_group`).
Each step in a follow response is a `OrderFollowStep`: `number` (1-based
over the steps the viewer can see), `state` (`done` / `active` / `pending`),
`media_type`, `entry_id`, `public_id`, `display_name`, `ep_start`, `ep_end`,
`importance`, `note`, `section_name` and `released` (whether the entry is
out yet, as of today in Taipei; null for a missing entry). The state rules
are in [systems/orders.md](systems/orders.md#progress), the release rule in
[systems/orders.md](systems/orders.md#what-is-next).

**Single-winner flags.** `is_default` (opens first) and `is_most_recommended`
(the one to follow) are independent, and each is limited to one list per owner:
setting either on create, `PUT`, or `PATCH` clears it on the same owner's
other lists only — the same collection, franchise or series. Another series,
or the franchise above a series, keeps its own. Listing sorts most-recommended first, then default, then `sort_index`,
then name.

**Derived scope.** Every list response carries `media_types` — the distinct
media types among its steps, in the fixed order of `MEDIA_TYPE_MODELS`
(`app/services/domain/order.py`: anime, anime-movie, movie, tv-show, cartoon,
manga, book, comic, game, h-comic, hentai, h-game). One entry means a single-type order,
several mean a cross-type one, and an empty list has none yet. It is computed
from the items rather than stored, so it cannot drift from them. For the
hand-built orders on `GET /lists` it and `item_count` come from one grouped
query over every step, a step on a media entry hidden from the viewer
included (an [accepted residual](authorization.md#accepted-residuals)); a
built-in order's are counted over the media entries the viewer may see
(above).

**Response models:** `OrderListResponse` (adds computed `item_count` and `media_types`),
`OrderListDetailResponse` (adds `items`), `OrderItemResponse`,
`OrderCandidate`.

**Item resolution.** `order_item` stores only a `media_id` foreign key
— `media_type` and `entry_id` are derived from it (see
[data-model.md](data-model.md#tables-that-hang-off-an-entry-or-a-group)) — so the
detail endpoint enriches each item
with `display_name`, `cover_image_file`, `cover_image_focus`, `franchise_id`, `status`,
`total_episodes` and `ep_special` (anime only, a string such as `"17.5A"`) via `app/services/domain/order.py`. That runs one query
per media type present, never one per item. An item whose entry is gone cannot
occur — the FK cascades — but a step written without an
entry still comes back with `missing: true` rather than being dropped.

---

## Media Relation — `/api/media-relation`

Typed links between two media entries. Reads are public; every write is
admin-only, matching orders. Rules: [R15](business-logic/R15-relations.md).

| Method   | Path                                     | Auth   | Description                                                                                                               |
| -------- | ---------------------------------------- | ------ | ------------------------------------------------------------------------------------------------------------------------- |
| `GET`    | `/kinds`                                 | Public | The relation vocabulary: `key`, `label`, `inverse_label`, `family` (`timeline`, `equivalence`, `branch`, `derivation`), `symmetric`, `stored_as`. Fifteen entries — the fourteen stored kinds (`sequel`, `alternative`, `corresponding`, `renew`, `directors_cut`, `extended`, `remake`, `remaster`, `side_story`, `spin_off`, `setting`, `dlc`, `related`, `adaptation`) plus `prequel`, which is stored as a swapped `sequel`. |
| `GET`    | `/for-entry?media_type=&entry_id=`       | Public | Every relation touching one entry, from **both** endpoints, each resolved to the far entry's display data and labelled for the side being viewed. |
| `GET`    | `/?franchise_id=`, `?collection_id=` or `?series_id=` | Public | Every relation with at least one endpoint among a scope's entries (a series scope: the entries whose own `series_id` is that series). Backs the admin page's count badges in one request. Exactly one scope param, else 400. 404 when the scope is hidden from the viewer; a collection's hidden member franchises are skipped. |
| `GET`    | `/graph?franchise_id=`, `?collection_id=` or `?series_id=` | Public | Everything the `/relations` canvas draws for one scope, in one request: `{nodes, edges}`. Exactly one scope param, else 400. A series scope resolves against `series_id` directly (an anime movie has no `series_id`, so it can only appear as a ghost). **Viewer-filtered**: nodes and edges touching an entry the viewer may not see are dropped. A hidden scope, at any tier, is 404. |
| `POST`   | `/`                                      | Admin  | Create. Body is the relation as typed; direction is normalized before writing. A pair already related, under any kind and either way round, is refused: one relation per pair. A DLC needs a Game or an H-Game at both ends. |
| `PATCH`  | `/{system_id}`                           | Admin  | Edit `kind`, `swap` and/or `remark`. Changing the kind re-normalizes, so Sequel → Prequel flips the stored endpoints; `swap: true` trades the endpoints over keeping the kind, which is the only way to turn an Adaptation or a Spin-off around. Swapping a symmetric kind is a no-op, and one that would duplicate an existing row is a 409. A change to `dlc` off games is a 422. A pair stored with several rows before the one-relation rule stays editable. |
| `DELETE` | `/{system_id}`                           | Admin  | Delete. Not recorded in Data History. The two entries are untouched.                                  |
| `DELETE` | `/scope?franchise_id=`, `?collection_id=` or `?series_id=` | Admin  | Reset: every relation the `/graph` endpoint would draw for that scope, deleted in one transaction. Returns `{status, deleted, message}`. Rows with only one endpoint in scope (the canvas's ghost links) go too. A row touching a media entry hidden from the editor is kept and not counted. Not recorded in Data History, and the page offers no undo for it. Exactly one scope param, else 400. Declared above `/{system_id}` so the path is not read as a relation id. |

**Create body**

```json
{
  "from_type": "anime", "from_id": "…",
  "kind": "prequel",
  "to_type": "anime-movie", "to_id": "…",
  "remark": null
}
```

`kind` accepts any of the fifteen user-facing keys. `prequel` is stored as a
`sequel` row with the endpoints swapped; a symmetric kind (`alternative`,
`corresponding`, `related`) has its two `(type, id)` pairs sorted. Both rewrites exist so one fact is one row.

**Errors**

- `400` — unknown `kind`, unknown media type, or an endpoint that does not exist.
- `409` — self-relation, or a duplicate. The duplicate message names the
  existing row's id and notes it may have been entered from the other side.
  Both mirror table constraints so neither surfaces as a 500. Also, on
  create, a pair already related under another kind: "These two media
  entries are already related (Sequel). A pair holds one relation: change
  its kind instead." Only stored rows count, not a pair a chain implies.
- `422` — a DLC with a media entry that is not a Game or an H-Game at
  either end, on create or on a PATCH to `dlc`; or a malformed body.

**Reading direction.** A row reads `from` → `to` ("`from` is the *label* of
`to`"). `/for-entry` labels the entry at the **far** end, so viewing `from`
returns the kind's `inverse_label` and viewing `to` returns its `label`: if A is
the Sequel of B, A's page shows B as "Prequel" and B's shows A as "Sequel".
`direction` is `"forward"` when the viewed entry is `from`.

Both endpoints are foreign keys onto `media`, ON DELETE CASCADE, so deleting
an entry deletes its relations and a far endpoint always exists. The `missing`
field stays in the response, from the resolver it shares with orders, and is
always false here.

**Transitive kinds.** `/for-entry` also returns rows no `media_relation` row
names directly. `alternative` and `corresponding` are transitive, so with
`A-corresponding-B` and `B-corresponding-C` stored, A's response includes C.
Those inferred rows carry `derived: true`, a null `system_id`, no `remark`, no
timestamps, and a `via` naming the neighbour the chain arrived through. They
sort after the stored rows. Chains cross kinds and resolve to their weakest
link, so `A-alternative-B` with `B-corresponding-C` gives A a `corresponding`
row for C; where several routes reach an entry, the strongest one any of them
supports wins. Chains are walked through entries the viewer may see only: a
hidden entry is neither listed nor passed through, so a far end reached only
by way of a hidden one is dropped and no `via` names a hidden entry. `/graph` is unaffected — it returns stored rows only, which is
what keeps the canvas from drawing a mesh.

**Graph response.** `nodes` covers every entry in the scope, including ones
with no relations, plus a "ghost" node for each relation endpoint outside the
scope (`in_scope: false`). `missing` is always false: a relation's endpoints
are foreign keys onto `media`, so no stored row names a deleted entry. Each node is keyed `"{media_type}:{entry_id}"` and carries
the entry's `cover_image_file` and `cover_image_focus`. `edges` mirror
the stored `media_relation` rows, with `from`/`to` as the same node keys and
both `label` and `inverse_label` carried along so the canvas can label an edge
from either end without a second copy of the kind vocabulary.

---

## Game Choice — `/api/game-choice`

One game's choice graph - its **items** (`nodes`: a `block`, a `choice` or a
`condition`), the **connections** between them (`edges`), its named
**groups** - and each viewer's own marks on its items. Router
`app/routers/game_choice.py`, schemas `app/schemas/game_choice.py`; the
system is [systems/game-choices.md](systems/game-choices.md). Kept apart
from the generic media factory, as Media Relation is.

Every route needs the game visible to the caller (`require_visible_media`): a
hidden or unknown game answers **404 "Game not found."**, and a visible entry
of any type but `game` or `h-game` answers **422**. Graph writes need
`manage.catalog`; a mark needs a signed-in account holding
`self.personal_notes`, which the `admin` role never holds - so the admin
account cannot write marks and reads none. The tables' `system_id` is sent as
`id` in every response.

An item's `type` is `block`, `choice` or `condition` (422 "Unknown item type
…"); only a block has a `kind`, `start`, `part` or `ending` (default `part`,
422 "Unknown block kind …"), and a choice or a condition stores none, whatever
was sent. Every item needs a `title` (422 "An item needs a title."); title is
trimmed, and blank `content` is stored as `null`. A new item takes the
`sort_index` after every item of the game and goes in the group of the item
it is made from. Each operation is one commit.

| Method   | Path                    | Auth | Description |
| -------- | ----------------------- | -------- | ----------- |
| `GET`    | `/graph?game_id=`       | Public   | `GameChoiceGraphResponse` `{groups, nodes, edges, marks}`. Groups (`id, game_id, name, sort_index`), items (`id, game_id, group_id, type, kind, title, content, sort_index`) and connections (`id, game_id, from_node_id, to_node_id, sort_index`) each ordered by `sort_index`, then creation. `marks` (`id, node_id, done, note`) holds only the caller's own rows, and is `[]` for a caller without `self.personal_notes` (a guest, the `admin` account). Saves are **not** sent: the page reads the viewer's own `saves` notes from `/api/notes`. |
| `GET`    | `/nodes/{node_id}/tree` | Public | `GameChoiceTreeResponse` `{node_ids}`: the item and every item of its group reachable from it that no root of the group (its start blocks; else its items nothing leads to; else its first by `sort_index`) reaches without passing through it - the item first, the rest in the graph read's order. What a `with_tree` delete, unlink or link acts on. |
| `POST`   | `/groups`               | `manage.catalog`  | Create a group (201). Body `GameChoiceGroupCreate`: `game_id`, `name`, `sort_index?` (default: after the game's groups). 422 "A group needs a name." on a blank name; stored trimmed. |
| `PATCH`  | `/groups/{group_id}`    | `manage.catalog`  | Partial update of `name`, `sort_index` (`GameChoiceGroupUpdate`). A group never moves to another game. |
| `DELETE` | `/groups/{group_id}`    | `manage.catalog`  | **204**. Deletes the group and every item in it, each as `DELETE /nodes/{id}?with_tree=true` deletes one, saves' links cleared first. |
| `POST`   | `/nodes`                | `manage.catalog`  | Create an item, connected to nothing (201). Body `GameChoiceNodeCreate`: `game_id`, `group_id?` (none: the main story), `type? = "block"`, `kind?`, `title`, `content?`, `sort_index?`. 422 "The group must be one of this game's groups.". |
| `PATCH`  | `/nodes/{node_id}`      | `manage.catalog`  | Partial update of `type`, `kind`, `title`, `content`, `sort_index` (`GameChoiceNodeUpdate`, only the keys sent); the merged type and kind are checked as a new item's. Turning a block into a choice or a condition drops its kind; turning one into a block gives it the `kind` sent, or `part`. An item never moves to another game or group. |
| `DELETE` | `/nodes/{node_id}`      | `manage.catalog`  | **204**. Query `with_tree? = false`. Alone, the item is first unlinked as `/unlink` with `with_tree: false` does, so its neighbours are joined, then deleted. With `with_tree`, every item of its tree is deleted and nothing is joined. Every connection into or out of a deleted item and every mark on it go by foreign key, and `choice_node` is removed from the `fields` of every note naming it, other users' saves included. Not recorded in Data History. |
| `POST`   | `/nodes/{node_id}/next` | `manage.catalog`  | **201** the new item. Body `GameChoiceItemFields`: `type? = "block"`, `kind?`, `title`, `content?`. Connected from this item, after its other connections. |
| `POST`   | `/nodes/{node_id}/insert` | `manage.catalog` | **201** the new item. Body `GameChoiceInsert`: as `/next`, plus `position` (`"after"` or `"before"`). After: the new item takes over every connection out of this one, in order, and this one leads to it - A → B and C becomes A → D → B and C. Before: every connection into this one leads to the new item, and the new item leads to this one. 422 "Insert an item 'after' or 'before' another.". |
| `POST`   | `/nodes/{node_id}/unlink` | `manage.catalog` | **204**. Body `GameChoiceUnlink`: `with_tree? = true`. The item is kept. With `with_tree`, every connection into it from outside its tree is deleted; the tree keeps its own. Alone, it loses every connection; when it led to exactly one other item, every connection into it goes on there instead (A → B → C becomes A → C), except one that would connect an item to itself or repeat a connection, which is deleted. |
| `POST`   | `/nodes/{node_id}/link` | `manage.catalog` | **204**. Body `GameChoiceLink`: `to_node_id`, `with_tree? = true`, `keep? = false`. Connects the item under `to_node_id`, another item of its group (422 "Link an item under an item of the same group.", "An item cannot connect to itself."). With `keep`, only that connection is added (**409** "These items are already connected."). Without it, the item is first unlinked, with what follows it or alone, so it moves; with `with_tree`, a target inside its tree is 422 "An item cannot be linked under what follows it.". A refusal changes nothing. |
| `PUT`    | `/nodes/{node_id}/mark` | `self.personal_notes` | The caller's whole mark on one item, of any type. Body `GameChoiceMarkWrite` `{done, note?}`. An upsert; `done: false` with a blank note deletes the row, and the response then carries `id: null`. Response `GameChoiceMarkResponse` `{id, node_id, done, note}`. |
| `POST`   | `/edges`                | `manage.catalog`  | Create a connection (201). Body `GameChoiceEdgeCreate`: `game_id`, `from_node_id`, `to_node_id`, `sort_index?` (default: after the connections already leaving `from_node_id`). 422 "Both ends of a connection must be items of the same game.", "Both ends of a connection must be in the same group.", "An item cannot connect to itself."; **409** "These items are already connected.". |
| `DELETE` | `/edges/{edge_id}`      | `manage.catalog`  | **204**. The one connection goes; the items it joins are untouched. Not recorded in Data History. |

A path id that is not a uuid, or names no row, answers **404** ("Node not
found." / "Edge not found." / "Group not found."). A mark route answers
**401** "You may not write personal notes." before it looks the item up.

---

## Plan Next — `/api/plan-next`

What is queued to watch or read (kind `next`), or marked for rewatch/reread
(kind `rewatch`), at entry, series, or franchise scope. **One table backs
both Plan-page queues** — the `plan_next` name covers both; see
data-model.md. **Per user, and gated on `self.list`:** every route requires an
account that may keep a queue (`401` otherwise) and answers only with the
caller's own rows. There is no site-owner fallback and no public view of
anybody's queue. The gate is `require_permission(PERM_SELF_LIST)` at the
router, so an **administrative** account is refused too — `self.*` is
ownership rather than privilege and an admin keeps no queue; see
authorization.md, "The admin account holds no user data". The wire format
sends and accepts `scope` and `target_id`, derived from the row's owner
foreign key.

Rules: [R12](business-logic/R12-personal-tracking.md#plan-marks-next--redo).

| Method   | Path           | Description |
| -------- | -------------- | ----------- |
| `GET`    | `/kinds`       | The vocabulary: `scopes`, `kinds`, `allowed_scopes` per kind and media type, `size_groups`, and `platform_groups` (`{"game": [...], "h-game": [...]}`, each `["PC", "Console", "Handheld Console", "Switch"]`). |
| `GET`    | `/`            | The caller's rows. Optional `media_type`, `scope`, `kind`. A row whose entry is hidden from the caller is left out; one whose target was deleted reads `missing: true`. Each row carries its target's `display_name` (the display order) and `sort_name` (the sort order, which the Plan page sorts by - [R5](business-logic/R05-names-shown.md)). |
| `POST`   | `/`            | Plan something. Body: `media_type`, `scope`, `target_id`, optional `remark`, `kind` (default `next`) and `platform_group`. 409 when already planned under that kind; 422 for an unknown kind, or a `platform_group` that is not one of `platform_groups` or sits on anything but a game's or an h-game's `next` row. |
| `PATCH`  | `/{system_id}` | Body `{platform_group}`: files one of the caller's own rows under a group, or `null` back under none. Same 422s as create; 404 for another user's row or a hidden target. |
| `DELETE` | `/target`      | Un-plan by `scope`, `media_type`, `target_id` and `kind`. |
| `DELETE` | `/{system_id}` | Un-plan by row id. |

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
**401** on every route. See [systems/resources.md](systems/resources.md).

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

## Covers — `/api/covers`

The only way bytes leave `static/covers/`. That folder is **not** mounted as
static: a cover's storage key is `<owner_type>/<system_id>.jpg`, so its URL is
constructible by anyone who learns an entry id, and a cover image is exactly
what a content label exists to hide. Library uploads and quote images keep
their plain `/static/` mounts, because a content hash cannot be derived from an
entry.

| Method | Path                            | Auth   | Description                                                                                                       |
| ------ | ------------------------------- | ------ | ----------------------------------------------------------------------------------------------------------------- |
| `GET`  | `/{owner_type}/{entry_id}.jpg`  | Public | One cover image, or **404**. Public means unauthenticated *reads*, not unguarded: the viewer's gates run first. Optional query `size=thumb` serves the small version (below). |

**`?size=thumb`** serves the cover with its long edge capped at
`image_library.THUMB_EDGE` (400 px, the same edge library uploads' thumbnails
use) — what a list card shows, at about 200 CSS px. Without `size`, the
original is served. Any other `size` value is a 404, like every other input
that does not name a cover. The visibility gate runs first, exactly as for the
original, so a refused request generates and caches nothing.

The thumbnail is made on the first request and cached at
`static/covers/thumbs/<owner_type>/<id>.jpg` (`image_manager.cover_thumbnail`).
A cached thumbnail carries its cover's mtime, and any other mtime on the cover
means the cover changed, so a re-downloaded, restored or moved cover gets a
fresh thumbnail on its next request. A cover already no bigger than the thumb
edge is served as itself rather than copied, and so is one Pillow cannot
decode. The write goes to a temporary file renamed into place, so concurrent
requests for one thumbnail never see a half-written file. Deleting or moving a
cover (`delete_cover_image`, `move_cover_image`) takes its thumbnail with it.

**The media type comes from the `media` row, never from the path.** Both halves
of the pair are caller-supplied here, and a caller-supplied type gates the
request under the wrong `media_type.<key>` permission — the trap
`require_visible_media` documents for writes. An id naming no `media` row is an
entity owner (`staff`, `character`, `publisher`, `studio`) — a shared record,
hidden when every connection it has is hidden, or (not a character) when it is
rated above the viewer's access mode (see
[authorization.md](authorization.md#shared-records)) — and its photo or logo
answers 404 to exactly the viewers its own page does. A `character-identity`
owner is answered as its character is: the identity is visible exactly when its
character is. For those the owner type
is read from the path, which is safe: the file opened is
`<owner_type>/<id>.jpg`, so naming another folder names another file.

**Everything that is not a hit answers 404** with the same body: an unknown
owner type, a filename that is not a UUID plus `.jpg`, an unknown `size`, an
absent file, and a refusal. A distinct status for any of them would be the existence oracle the
gate exists to close. Path traversal has nothing to traverse — the filename
opened is the canonical form of a parsed UUID, so no caller text reaches the
filesystem call.

**Caching:** `Cache-Control: private, max-age=86400` plus an `ETag` derived
from the served file's mtime and size; a thumbnail's ETag carries a `-thumb`
suffix, so it never equals its original's even when a small cover is served as
its own thumbnail. The browser keeps a cover for a day, and after
that a still-current cover costs a 304 rather than the bytes. A day because
every cover crosses the box's upload, the same one the tunnel serves the whole
site on; the cost is that a re-downloaded cover can show its old image for up
to a day in a browser that already held it, until a hard refresh. `private`
matters — the response depends on who is asking, and a shared cache holding one
would hand a narrowed session the image this route withholds, so Cloudflare
never caches a cover.

---

## Images — `/api/images`

Upload an image from the caller's own machine and attach it to anything else
in the catalogue. Every route is behind `require_manage_images`
(`manage.images`, held by the `admin` and `super` roles) — there is no public
read, and `manage.catalog` alone does not open it. The Auth column's
"Images" is that key.

| Method   | Path                          | Auth   | Description                                                                                                                                |
| -------- | ----------------------------- | ------ | ------------------------------------------------------------------------------------------------------------------------------------------- |
| `POST`   | `/`                           | Images | Upload one file (`multipart/form-data`, field `file`). Validates, re-encodes to JPEG, stores it, and returns the `image` row. Attaches it to nothing — upload and attach are separate calls. 413 over `MAX_IMAGE_UPLOAD_MB` (default 10), 422 if the bytes are not a PNG/JPEG/WebP image. |
| `GET`    | `/`                           | Images | The library, paginated (`limit` ≤200, `offset`). `?q=` matches `original_filename`; `?unused=true` restricts to images with no attachment and no cast row using them as a photo; `?missing=true` restricts to images whose file is not on this machine; `?duplicates=true` is always empty (checksum is unique) and exists to prove dedup rather than to filter anything. `?owner_type=` restricts to images with a visible attachment of that type. Only what the caller can see: an attachment or cast photo whose owner is hidden from them (the owner check below) is left out of each image's `attachments` and `cast_photo_count` and of the `owner_type` filter, and an image every attachment and cast photo of which is hidden is left out of the page and of `total`. |
| `POST`   | `/from-entry`                 | Images | Body: `{media_type, entry_id}`. Copies the entry's stored cover into the library as an upload of that file would be — re-encoded, stored at `library/<checksum>.jpg` with its thumbnail, `uploaded_by` the caller, `original_filename` `<entry display name>.jpg` — and returns the `image` row (201, `ImageOut`). Attaches it to nothing; the picker attaches it like any library pick. Deduplicated by checksum, so copying the same cover twice returns one row; an entry whose cover is already a library image returns that row. 404 "Entry not found." when the entry does not exist, is not of `media_type`, or is hidden from the caller (`entry_visible`); 404 when it has no cover or its cover file is not on this machine; 422 when that file is not an image. The copy is independent of the source and, as a library image, is not gated by the source's content labels — see the [decision](notes/decisions/2026-11-20-entry-covers-are-copied-into-the-library.md). |
| `POST`   | `/{image_id}/attach`          | Images | Body: `{owner_type, owner_id, role}`. Points an owner at this image; re-attaching the same `(owner_type, owner_id, role)` replaces rather than duplicating. Detach and clear refuse (422) to take the image off a `quote` or `meme` with no text, which would leave it empty. 400 on an `owner_type` outside `ATTACHABLE_OWNERS` - the twelve media types, `staff`, `character`, `character-identity`, `publisher`, `studio`, `quote`, `meme` and `book-unit`. |
| `DELETE` | `/{image_id}/attach/{attachment_id}` | Images | Detach. 404 "Attachment not found." when the owner is hidden from the caller (the owner check below, as for attach); an owner that no longer exists is not hidden, so its attachment can still be detached. An uploaded image (`uploaded_by` set) stays in the library for reuse. A downloaded one is deleted with its file once its last attachment goes: its file is keyed on the owner it was downloaded for, so the next download for that owner overwrites it, and kept in the library it would alias that owner's live cover. |
| `DELETE` | `/owners/{owner_type}/{owner_id}/{role}` | Images | Clear an owner's image, so it has none — the picker's **Remove**. Clears the attachment if there is one (by the rule detach follows), the mirror column, and — for `role` `cover` on a `COVER_OWNERS` type — the file downloaded for the owner at `covers/<owner_type>/<owner_id>.jpg` (or the suffixed name its column holds), unless anything else names it - another record's image column, an attachment, a cast photo (`image_usage.file_in_use`). Keyed on the owner because a cover downloaded after the library was introduced has no `image` row to detach. The next Replace downloads the cover of whatever external id the entry holds then. 204 when there was nothing to clear; 400 on an `owner_type` outside `ATTACHABLE_OWNERS`. |
| `DELETE` | `/{image_id}`                 | Images | Delete the file and its row. 409 while any attachment or cast photo still points at it, unless `?force=true`; the message counts only the attachments and cast photos the caller can see, and an image every use of which is hidden from the caller is a 404 "Image not found.", as the list leaves it out; a forced delete empties those owners' mirror columns and those cast rows' `photo_file`, and NULLs the focus beside each. The file is kept while another record's image column still names it without an attachment. |

**The 404 on attach, detach and clear.** `manage.images` says nothing about *which* entries a
holder may reach, so attaching to or clearing a media owner (one of `MEDIA_TABLES`) also
runs `entry_visible` — the same content-label check a detail read applies —
and answers **404 "Entry not found."** exactly as a genuinely missing entry
would, rather than a 403 that would confirm the entry exists. An entity owner
(`staff`, `character`, `publisher`, `studio`) is a shared record and is asked
the same way through `shared_record_visible`, with the same 404; a
`character-identity` owner is asked through its character
(`identity_visible`), with the same 404. `character-identity` is in
`ATTACHABLE_OWNERS` and `COVER_OWNERS`, mirrors to `photo_file` and
`photo_focus`, and its covers live under `static/covers/character-identity/`.
A `book-unit` owner is asked through its book (`book_unit_visible`, which
calls `entry_visible` with type `book`), with the same 404, and a unit id that
does not exist answers the same way. `book-unit` is in `ATTACHABLE_OWNERS`
but not `COVER_OWNERS` - a unit's cover is always an upload, so there is no
`static/covers/book-unit/` - and mirrors to `book_unit.cover_image_file`, with
no focus column. A `quote` owner is asked through its media entry and a `meme`
owner through its entry or group (`filter_visible_pairs`), with the same 404.
Detach and the library list ask the same question in batches
(`_hidden_owners`), one set of queries per owner type, and there an owner that
no longer exists counts as visible.

**Cast photos.** A cast row's `photo_file` holds an image's storage key
directly, with no attachment: castings are deleted and re-inserted on every
`PUT /api/casting/...`, so their ids cannot own one. The library reads
`character_casting.photo_file` as well as the attachments wherever it asks
whether an image is in use: each image in a response carries
`cast_photo_count`, `?unused=true` leaves those images out, and a delete
refuses them.

**Focal points reset with the picture.** Attach, detach, clear and a forced
delete write the owner's mirror column through `mirror_to_owner_column`;
whenever that changes the key, the owner's focus column
(`cover_image_focus`, `photo_focus`, `logo_focus`) goes back to `null` in the
same write, because a focal point belongs to the picture it was set on.
Re-attaching the image the owner already shows keeps it. `quote`, `meme`
and `book-unit` have no focus column. See
[data-model.md](data-model.md#image-focal-points).

**Response models:** `ImageOut` (adds `missing` — computed per request from
whether the file exists on this machine — and `attachments`, the list of
`AttachmentOut` rows pointing at it), `ImageListOut` (`images` + `total`).

---

## Note — `/api/notes`

Structured commentary on any owner: one row per bullet, linked resource or
episode comment. This is the only storage for them — there is no `notes` JSONB column on any
media table. Reads are public. Every write — create, reorder, edit and delete — asks its **section**'s capability, shown as "By scope" below: `manage.catalog` for a catalogue section, `self.personal_notes` for a personal one, where a row is edited and deleted by its author alone and anyone else, whatever the role, gets the 404 a missing note gets ([authorization.md](authorization.md#note-scope)). The admin account holds neither key, so it writes no note.

Like Meme, a note's owner may be a media entry **or** one of the three
grouping tiers — the same hyphenated `owner_type` values. A note may also be
owned by one of the five entities - `studio`, `publisher`, `person`,
`character`, `identity` - but only in the `remark`, `personal_notes` and
`resources` sections; any other section on an entity is refused as not
applying to that owner type (422).

A hidden owner answers **404 "Owner not found."** on the read and on every
write: a label-hidden entry, or a collection, franchise or series hidden by
its own labels or by a group above it. The tier on a write is resolved from
the id, never from the payload's `owner_type`. An entity owner is visible when
it exists, the viewer holds its view permission (`view.studio`,
`view.publisher`, `view.person`, `view.character`; an identity answers to
`view.character`) and `shared_record_visible` passes; otherwise it is the same
404, read or write. A write resolves the entity type from the id too: a claimed
entity `owner_type` is only ever used to refuse, so a missing id, or an id of
another kind of entity, is 404.

| Method   | Path           | Auth   | Description                                                                                                                                       |
| -------- | -------------- | ------ | -------------------------------------------------------------------------------------------------------------------------------------------------- |
| `GET`    | `/sections`    | Public | The section registry resolved for one owner type, in display order. Required param: `owner_type`. 400 on an unknown one, and on a gated type the viewer cannot see (`h-comic`, `h-game` or `hentai` outside `unrestricted`). Each section carries its `scope` (`catalog` or `personal`), which says who may write it, and `mixed` (`true` on the thirteen catalogue sections that also hold each viewer's own personal rows). |
| `GET`    | `""`           | Public | Every note for one owner, ordered the way the page renders them. Required params: `owner_type`, `owner_id`. Catalogue sections for everyone; personal sections only the viewer's own rows, and none for a logged-out viewer. There is no parameter that reads another account's personal notes, the admin's included. The six highlight sections are personal, so their rows are the viewer's own too. A mixed section returns its catalogue rows and then the viewer's own personal rows (`personal: true`), each kind by `sort_index`; nobody reads another account's. |
| `POST`   | `""`           | By scope | Create (201). Body: `NoteCreate`. In a mixed section the server picks the row's kind, never the payload (a `personal` key is ignored): a caller holding `manage.catalog` writes a catalogue row, any other caller holding `self.personal_notes` a personal row. In a `kind_choice` section (優點, 缺點, 優缺點) a `manage.catalog` holder gets the kind `personal` names, personal when it names none, and any other caller asking for `personal: false` is 401. 422 on a payload the registry rejects, on a catalogue row nesting under a personal one or a row nesting under another account's personal row, on a second row in a singleton section, or on a second `music_status` row for the same anime and `kind`. `sort_index` defaults to the end.     |
| `PATCH`  | `/reorder`     | By scope | Rewrite `sort_index` for one section of one owner. Body: `NoteReorder`. 400 unless `ordered_ids` names exactly that section's notes, each once - in a personal section, exactly the caller's own; in a mixed section exactly its catalogue rows for a `manage.catalog` holder and exactly the caller's own personal rows for anyone else. In a `kind_choice` section the body's `personal` names the kind renumbered (personal when absent), so an editor sends its public and its personal rows separately.                |
| `GET`    | `/tag-values`  | Public | A tag field's picker. Required params: `section`, `field`. Every value of the field's `tag_category` the viewer may see, as `[{value, count}]`, `count` the rows of that field naming the value - every account's rows, numbers only - most first, then by value. 404 for a field that is not a tag field, and for a section whose every owner type is a gated type the viewer cannot see. Declared before `/{note_id}`. The one tag field is the H-Comic highlight Label (`h_comic_highlights`, `label`). |
| `POST`   | `/rename-group` | By scope | Rename one group of one section of one owner, once. Body `{"owner_type", "owner_id", "section", "from", "to"}`; both names are trimmed. Every row filed under `from` is filed under `to`, in one transaction, and renaming onto an existing group merges the two. The group is `kind` on Resources, the `groupable_by` field's column on a section with one (on a hierarchical section, top-level rows only), and one name of the `group_by` names list on a section with one - replaced in each row's list, a repeat dropped, and in the caller's own stored group order. Only rows the caller could edit one by one change: every row of a catalogue section; in a mixed section the catalogue rows for a `manage.catalog` holder plus the caller's own personal rows; in a personal section the caller's own rows. `from` equal to `to` changes nothing. Returns `{"renamed": n}`, the rows changed. 400 unknown `owner_type` or section; 401 a caller who may not write the section; 404 owner not visible; 422 a section with no groups, a blank `from` (the nameless group has no stored name) or `to`, or a `to` outside a closed vocabulary. |
| `PATCH`  | `/{note_id}/kind` | `manage.catalog`, own rows | Switch a row of a `kind_choice` section (優點, 缺點, 優缺點) between personal and public. Body `{"personal": bool}`; the row moves to the end of its new kind. 401 without `manage.catalog` (or, to personal, without `self.personal_notes`); 422 on a section without `kind_choice` or a row somebody else wrote; 404 on another account's personal row. |
| `PATCH`  | `/{note_id}`   | By scope | Partial update. Body: `NoteUpdate`, validated as the row *will* be, so a partial update cannot land on an invalid combination. A PATCH that changes `section` without sending `sort_index` puts the row at the end of its new section. A personal row of a mixed section is edited only by its author, may move only to another mixed section (422 otherwise), and never changes kind. |
| `DELETE` | `/{note_id}`   | By scope | Delete, **204 No Content**. Asks the author rule and then the section's write capability, as a `PATCH` does; a row in a section the registry no longer knows is deletable by a `manage.catalog` holder. Not recorded in Data History. Every account's note marks on the row go with it.        |
| `PUT`    | `/{note_id}/mark` | `self.personal_notes` | Set or clear the caller's own personal values on one catalogue row. Body `{"values": {key: value \| null}}`: each key is one of the row's personal values (a personal field's key, or `status` for a section-level personal status); a value sets it, `null` or blank clears it, a key not named is left alone. Returns the `NoteResponse` as the caller now reads it. **401** without the permission - the `admin` account included, it keeps no personal data - and for a value granted by a feature the caller lacks; **404** for a missing note or an owner the caller may not see - an entry, a group or an entity (person, studio, publisher, character, identity) alike, checked before any 422; **422** for a key that is not personal on the row's section, or a value outside its vocabulary. |
| `POST`   | `/ng-reset`    | `self.personal_notes` | Start a new cycle of one owner for the caller. Body `{"owner_type", "owner_id"}`. Clears, from the caller's own marks only, `collected` and `amount_collected` on every 物品 row whose `ng_reset` is `yes` (a row without one reads `yes`), `beaten` on every 敵人 row and `done` on every 支線任務 row. Returns `{"cleared": n}`, the number of the caller's marks changed. 400 unknown `owner_type`, 401 as above, 404 when the owner is not visible - an entry, a group or an entity alike - or is an entity of another type than `owner_type` names. |

**Personal values on catalogue rows.** Some catalogue rows carry values that
are each viewer's own: `collected` and `amount_collected` on 武器&裝備 / 道具
/ 收集物, `beaten` on 敵人, `completion` on 結局, `my_value` on 屬性&配點, and
`status` on the four song lists, `music_status` and 模組&工具 (the last two
granted by the `music_status` and `mod_status` features). Every
`NoteResponse` - from the list, a create, a PATCH or a mark - carries the
**viewer's own** value in the place the field lives (`status`, or
`fields[key]`), or the field's default (`not collected`, `to beat`, `Not
Done`) when the viewer has none, else `null` / the key absent. A granted
value the viewer lacks the feature for is `null` / absent. A catalogue
`POST` / `PATCH` ignores a personal value it is sent: it is neither stored
nor checked. The detail is in [systems/notes.md](systems/notes.md).

**By scope** is the section's `scope`: a `catalog` section is written under
`manage.catalog`, a `personal` one under `self.personal_notes` (which the
`admin` account does not hold - its creates, edits and reorders there are
**401**). A personal row is edited, reordered and deleted only by its author;
another account's row is **404** to everyone, the `admin` account included. A
**mixed** section is decided by `manage.catalog`: its holders - `super` as
seeded - write, edit and reorder its catalogue rows (**401** for anyone else,
the `admin` account included), and every other account holding
`self.personal_notes` writes its own personal rows, which only it edits,
deletes, reorders, marks and nests under (**404** to anyone else). Personal sections include the six highlight sections and 下周目目標
(`ng_goals`) - [catalogue.md](catalogue.md) lists every section's scope.

**Response models:** `NoteResponse` (carries `personal`, true on a personal
row of a mixed section - always the viewer's own - and false on every other),
`NoteSectionOut` (one resolved registry
entry: `key`, `shape`, `scope` (`catalog`, `personal`, or `null` for quotes and
memes), `mixed`, `label`, `kinds`, `locator_placeholder`,
`locator_required`, `takes_links` (an `episode_text` section whose rows also
carry URL-string links - `op_ed_changes`), `singleton`, `desc_required`, and for a structured section
`fields` - each field's `type` may be `names`, a list of strings stored under
`fields[key]`, or `choice_node`, the uuid of an item of the owner game's
choice graph - of any type, in any group - also under `fields[key]` (a value
naming another game's item, or none, is a 422 on POST and PATCH); a free-text
`select` may carry `option_category`, the option category suggesting its
values (suggestions only - the value stays free text), and a `text` or
`names` field may carry `suggest_from`, the key of a section whose rows'
names (`title`) the page suggests (suggestions only, likewise) - `require_any`, `hierarchical`, `group_by` (the `names` field
the read view groups by, or `null`), `groupable_by` (the `select` field the
reader may toggle a one-group-per-value view on, or `null`; on a
`hierarchical` section only a top-level row may carry it, and a child
carrying one is a 422 "Only a top-level row carries a group."),
`move_targets` (`[{key, label}]`, the sections a row can be moved straight to
by a PATCH of `section` - the owner's other `quick_move` sections in the same
card, `[]` elsewhere), `owner_where` (`{owner column:
[allowed values]}`, `{}` for none), and the music-group fields:
`link_text_category` (the option category suggesting a link's title),
`kind_category` (`kind` is free text suggested from this option category),
`kind_is_group` (`kind` is a free-text group name the card draws a heading
per - Resources and 彩蛋 Easter Eggs; beside a `kind_category` the category
only suggests the group),
`default_status`, `one_per_kind` (one row per owner and `kind`), `hidden` (no
card of its own), and `type_status_section` / `type_statuses` /
`type_status_default` (the section holding this list's status row, keyed by
this section's key as `kind`, with that status's vocabulary and default);
and the personal-value keys: each field's `personal` (the value is the
viewer's own, written through `PUT /{note_id}/mark`) and `granted` (the
feature it is behind, or `null`), and each section's `personal_status` (its
row's `status` is the viewer's own, mark key `status`) and `status_granted`.
A value granted by a feature the viewer lacks is not listed: its field is
left out, and a personal status's `statuses` and `default_status` are empty,
as are a song list's `type_status_section` / `type_statuses` /
`type_status_default`).

`links` on `NoteCreate` / `NoteUpdate` / `NoteResponse` is a list of titled
links, `{"text": str | null, "url": str}`, on every section: `text` is the
link's optional title. A bare URL string in a request is read as a link with
no title, so it is stored - and read back - as `{"text": null, "url": ...}`.
A link with a blank `url` or a key other than those two is a 422, and so is
any link on a section that takes none (`Section '…' takes no links.`).

A section with `owner_where` refuses a row on any other owner with **422**, on
`POST` and on the merged row of a `PATCH`: `h_comic_highlights` is
`{"region": ["KR"]}`, so a JP h-comic takes no highlights.

A field naming a `tag_category` (the H-Comic highlight Label) takes a list of
labels under `fields`. `POST` and `PATCH` resolve each against the category,
store it as the category spells it, and create a label the category does not
hold, after every check, so a refused save creates none.

**The registry is the contract.** `app/utils/note_sections.py` is the single
authority on what a section is; `/sections` is how the frontend learns it, so
the page names no section keys of its own. `label`, `kinds`,
`locator_placeholder` and `desc_required` arrive already resolved for the
requested owner — on `highlight_episodes`, manga reads "神回", "Chapter(s), e.g.
ch 6" and an empty `kinds`, where TV and cartoon read the defaults plus the
神回/神片段/神篇章 dropdown — so the client needs no per-owner branching.

**Ordering.** A listing sorts by the section's position in the registry first,
then `sort_index` within it, which is exactly the page's render order.

`/reorder` is declared **before** `/{note_id}`: FastAPI matches in declaration
order, so the dynamic route would otherwise swallow `reorder` as a note id.
The `structured` shape's drag handles are its caller. `ordered_ids` must
name exactly that section's notes, which is what keeps a partial list from
quietly renumbering half a section, and must not name one twice — set equality
alone would accept `[a, a, b]` and let the later position win. So a
hierarchical section, whose drag moves a row only among its own siblings,
sends its whole tree flattened depth-first with the move applied. That also
leaves `sort_index` ascending in the order the page draws.

---

## Seasonal — `/api/seasonal`

| Method  | Path              | Auth   | Description                                                                                         |
| ------- | ----------------- | ------ | --------------------------------------------------------------------------------------------------- |
| `GET`   | `/current-season` | Public | Returns `{current_season}` from `system_configs` (null when unset). The calendar, not anybody's data, so it answers every viewer. |
| `GET`   | `/catalogue`      | Public | `SeasonCount[]` — `{season, entry_count}` for every season the viewer's visible anime aired in, newest first. A season is `release_season` plus its season year - the year of `release_date_jp`, the next one for a `WIN` dated December ([R6](business-logic/R06-dates-and-seasons.md#an-animes-season-year)) - the pair `?airing_season=` filters on. Narrowed to the viewer's media types and mode. |
| `GET`   | `/`               | `self.list` | List the CALLER'S OWN seasonal records, ordered by `seasonal` descending.                           |
| `GET`   | `/{seasonal_id}`  | `self.list` | Get the caller's own record for one season (e.g. `"WIN 2026"`). `404` when they have none.          |
| `PATCH` | `/{seasonal_id}`  | `self.list` | Update `my_rating` on the caller's own row. Any real account, not just an admin - the rating is theirs. Body: `SeasonalUpdate`. When the caller has no row for the season, it is created if `seasonal_id` is a `"<CODE> <YEAR>"` some anime holds (the anime's season year: a `WIN` anime dated December holds next year's winter); any other value is a `404` and creates nothing. |

**Response model:** `SeasonalResponse`.

**Per user, and behind `self.list`, except the two catalogue reads.** A
seasonal row is keyed `(user_id, seasonal)`, its four counters are aggregates
over that user's `user_media_list` rows, and `my_rating` is their own - so a
logged-out visitor gets `401` from `/`, `/{seasonal_id}` and the `PATCH` rather
than somebody else's numbers. `/current-season` and `/catalogue` are about the
catalogue, not an account, and sit on a separate router
(`seasonal.catalogue_router`, included first so `/catalogue` is not taken for a
`{seasonal_id}`). The Control Center writes the season value through
`/api/system/config/current_season`, which needs `manage.pipelines`. The
`seasonal` bucket of `/api/search` holds the caller's own rows, and is empty
for a searcher with no account.

## Statistics — `/api/statistics`

| Method | Path | Auth | Description |
| ------ | ---- | ---- | ----------- |
| `GET`  | `/catalogue` | `view.statistics` | `CatalogueStatistics` — `by_type` (`{media_type, entry_count, franchise_count}[]`, a type with no visible entry absent; `franchise_count` is the distinct franchises holding at least one visible entry of the type, through `media.franchise_id`), `by_season` (as `/api/seasonal/catalogue`), and `scores` — `mal`, `anilist`, `imdb` and `metacritic`, each `{media_type, bucket, entry_count}[]` over every type carrying that column (MAL and AniList: anime, anime movie, manga, book; IMDb: movie, TV show, cartoon; Metacritic: game, its critic score). `bucket` is the lower bound: MAL and IMDb in one-point buckets 0-9, AniList and Metacritic in ten-point buckets 0-90, a perfect score folded into the top one; an unscored entry is in none, and an `imdb_rating` that is not a plain number (`N/A`) counts as unscored. Every count is narrowed to the media types the role holds and the labels its mode shows (`services/domain/catalogue_stats.py`). **401** for a guest or the admin. |
---

## Dashboard — `/api/dashboard`

What the dashboard needs beyond the routes it links to (`app/routers/dashboard.py`).

| Method | Path | Auth | Description |
| ------ | ---- | ---- | ----------- |
| `GET`  | `/summary` | `manage.requests` | `DashboardSummary` — `{pending_registrations, open_requests}`: how many accounts wait for approval and how many requests and reports are open. Counts only. Any other viewer gets **401**. |
| `GET`  | `/recent` | Public | `RecentEntry[]` — `{system_id, media_type, public_id, display_name, cover_image_file, cover_image_focus, created_at}`: the newest `per_type` entries **of each** media type the viewer may see, newest first, in one query (a `row_number()` over `media_type`). `per_type` 1–24, default 6. A type the role lacks and an entry its mode hides are left out, and a type with nothing visible has no rows. |

---

## Add-tab picker searches

Each Add tab can identify a new entry against the outside database Fill reads
it from, so the admin picks the right record instead of pasting a link. Every
search is a `GET ?q=&limit=` on the type's own prefix, needs
`manage.catalog` - and, on hentai and h-comic, a mode that shows the type, or
it is a 404 (`app/routers/_gated_type.py`) - and answers with the same shape,
`ExternalSearchResult` (`app/schemas/external_search.py`):

| Field | Meaning |
| --- | --- |
| `external_id` | The source's id as a string — a MAL, IGDB or Comic Vine number, an Open Library `OL…W`, or a TMDB ref (`movie/603`, `tv/1399`). |
| `link` | The record's public page: the value the type's `*_link` column holds. |
| `title` | The source's main title or name. |
| `title_alt` | A second name that tells two results apart (English or native title, subtitle, kanji name), or `null`. |
| `year` | Release, first-air or first-publish year, or `null`. |
| `detail` | One short disambiguating line — `TV · 28 eps`, `Marvel · 75 issues`, an author, platforms — or `null`. |
| `cover_url` | A remote thumbnail, or `null`. Never downloaded; it is only shown in the picker. |

| Route | Source |
| --- | --- |
| `/api/anime/search-mal`, `/api/anime-movie/search-mal`, `/api/manga/search-mal`, `/api/book/search-mal`, `/api/hentai/search-mal`, `/api/h-comic/search-mal`, `/api/person/search-mal`, `/api/character/search-mal` | MyAnimeList, through Tenrai |
| `/api/book/search-openlibrary` | Open Library |
| `/api/movies/search-tmdb`, `/api/tv-shows/search-tmdb`, `/api/cartoon/search-tmdb` | TMDB |
| `/api/person/search-imdb` | TMDB people (IMDb has no public search) |
| `/api/comic/search-comicvine` | Comic Vine |
| `/api/game/search-igdb`, `/api/h-game/search-igdb` | IGDB |
| `/api/game/igdb-names/{igdb_id}`, `/api/h-game/igdb-names/{igdb_id}` | IGDB, the picked game's CN and JP names ([below](#igdb-names)) |

Movie, TV show and cartoon rows are keyed by IMDb id, which a TMDB search
result does not carry. So the SPA resolves only the result the admin picks,
with `GET /api/<type>/tmdb-imdb-id?ref=<external_id>` →
`{imdb_id, imdb_link}`: 422 on a malformed ref, 404 when TMDB knows no IMDb
id for the title, 502 when TMDB fails. A person picked in the IMDb search is
resolved the same way through `GET /api/person/tmdb-imdb-id?ref=person/<id>`,
which answers the IMDb **name** id (`nm…`) and its
`https://www.imdb.com/name/<nm>/` link.

### MAL prefill

A MAL pick on the anime, anime movie, manga, book, hentai or h-comic tab goes
one step further: `GET /api/<type>/mal-prefill/{mal_id}` (`anime`,
`anime-movie`, `manga`, `book`, `hentai`, `h-comic`; `manage.catalog`, and on
the two gated types a mode that shows the type) answers a flat object of **form field
names** to values, with every null left out, and the SPA fills only the
fields the admin left blank. It carries exactly what that type's MAL autofill
writes on Fill and Replace, under the same conditions, plus MAL's English and
Japanese titles, its synonyms as the alternative name, and - on the four
ungated types - the credits:

| Type | Fields |
| --- | --- |
| `anime` | `anime_name_en`, `anime_name_jp`, `anime_name_alt`, `airing_type`, `airing_status`, `release_season`, `release_date_jp`, `release_date_tw` (not on an `airing_type` of `Movie`), `ep_total`, `runtime_min`, `mal_rating`, `mal_rank`, `studio` |
| `anime-movie` | `anime_movie_name_en`, `anime_movie_name_jp`, `anime_movie_name_alt`, `release_status`, `release_date_jp`, `length_min` (MAL's duration in whole minutes), `release_type` (MAL's `Movie` → `Cinema`, `ONA` → `ONA`, any other type → `Other`), `release_date_tw` (an ONA only, equal to `release_date_jp`), `mal_rating`, `mal_rank`, `studio` |
| `manga` | `manga_name_en`, `manga_name_jp`, `manga_name_alt`, `serialization_status`, `release_date`, `end_date`, `vol_total` and `ch_total` (only when the status is `完結`), `mal_rating`, `mal_rank`, `author_plot` (MAL's Story), `author_draw` (Art) |
| `book` | `book_name_en`, `book_name_jp`, `book_name_alt`, `serialization_status`, `release_date_jp`, `end_date`, `vol_total_original` and `ch_total` (only when `完結`), `mal_rating`, `mal_rank`, `author` (Story), `illustrator` (Art) |
| `hentai` | `hentai_name_en`, `hentai_name_jp`, `hentai_name_alt`, `airing_status`, `release_date` (MAL's aired date), `ep_total` |
| `h-comic` | `h_comic_name_en`, `h_comic_name_jp`, `h_comic_name_alt`, `serialization_status`, `release_date`, `end_date`. Not `ch_total`: the autofill fills it on a KR entry alone, and the Add form has no region until the admin picks one, so the save's autofill decides. |

`mal_rank` is a string, as the column is; the credit fields are comma-joined
names, as the form holds them, and so is `<type>_name_alt`. A credited studio or person is matched the way
the MAL autofill matches it ([R11](business-logic/R11-people-characters-credits.md#credits-each-entry-type-takes-and-how-credited-names-are-matched)):
a match is named by one of its own names that the save path resolves back to
it — its display name when that does — and anything else by MAL's name, a
person's in western order. The cover and the Official/Twitter reference rows
are not in it; the single-entry Replace that runs after the save fetches those. The route never creates or links
a row. One attempt, no retry: 404 when MAL has no such id, 502 with a
`detail` when Tenrai fails.

### IGDB names

An IGDB pick on the game or h-game tab goes one step further:
`GET /api/game/igdb-names/{igdb_id}` or `/api/h-game/igdb-names/{igdb_id}`
(`manage.catalog`; `app/routers/_external_search.py`, `run_igdb_names`)
answers the Chinese and Japanese names IGDB holds for the picked game:

```json
{"name_cn": "巫師3：狂獵", "name_jp": "ウィッチャー3 ワイルドハント"}
```

Either value is `null` when IGDB holds no name that qualifies. `name_cn` is
a Traditional Chinese name only - the `zh-TW` localization, else an
alternative name whose comment says Chinese and traditional; `name_jp` is the
`ja-JP` localization, else an alternative name whose comment says Japanese
and is not a romanization. The rule and what IGDB actually holds are in
[external-sources/igdb.md](external-sources/igdb.md#cn-and-jp-names-for-a-pick).
The SPA fills each into the form's CN and JP name fields only where they are
blank. One IGDB request, one attempt, not cached: 404 when IGDB has no game
with the id, 502 with a `detail` when IGDB fails or is not configured, 422
for an id below 1. The route never writes anything.

A search that cannot be answered — the source is down, refuses the request,
or its key is not configured — is a **502** whose `detail` says which, never
an empty list, so the picker can tell "no such title" from "Comic Vine is
down". Results are cached per process for ten minutes; how each source is
called, and why a search does not retry, is in
[external-sources/README.md](external-sources/README.md#add-tab-picker-searches).

---

## Search — `/api/search`

Cross-type search. One request covers every named table, so the nav dropdown and
the `/search` page each make a single call instead of fanning out over twelve
list endpoints.

| Method | Path | Auth   | Description                                     |
| ------ | ---- | ------ | ----------------------------------------------- |
| `GET`  | `/`  | `view.search` | Every entry, group, season and staff record matching a query; characters on request. |

**Query parameters**

| Name    | Default | Description                                                                                    |
| ------- | ------- | ---------------------------------------------------------------------------------------------- |
| `q`     | `""`    | Search text. Empty or all-punctuation returns empty buckets, never the whole collection.       |
| `scope` | `all`   | One bucket key, or `all`. An unrecognised value is a `422`.                                    |
| `limit` | `500`   | Cap per bucket, 1–2000.                                                                        |
| `characters` | `false` | `true` adds a `character` bucket, searched at `scope=all` only. The `/search` page sends it; the nav dropdown does not. |

**Matching.** The query and every name column are lowercased and stripped of
whitespace and punctuation before the substring test, so `re zero` finds
`Re:Zero`. This mirrors the frontend's `cleanString` (`frontend/src/lib/naming.js`)
and runs in SQL via `translate()`; the two character lists are kept in step by
hand, in `app/services/domain/search.py`. Note that `%` is on the stripped list
and `_` is not, which is why the `LIKE` autoescapes.

**Ordering.** Within a bucket, whole-title matches come first, then the type's
name column ascending (`comic` sorts on `comic_name_en`, `seasonal` descending;
`person`, `studio`, `publisher` and `character` sort on
`COALESCE(name_en, name_cn, name_jp, name_alt)`,
because their display name is a per-row choice among four nullable columns and
no single column can order them).
Sorting in SQL rather than after the fact means an exact match cannot be cut by
`limit` before it is floated.

**Entry rows.** A media bucket's rows are the rows that type's list endpoint
returns, with the same non-column fields attached by the same helper
(`attach_entry_list_fields`, `app/services/domain/entry_fields.py`): the
caller's own status, progress and rating, sources, content labels, plan flags
and game copies. A search card and a library card therefore cannot
disagree; a logged-out caller gets the personal fields empty, as on the list
routes.

**Response:** `SearchResponse`

```
{
  "query": "gundam",
  "scope": "all",
  "results": {
    "collection": [...], "franchise": [...], "series": [...],
    "anime": [...], "anime-movie": [...], "movie": [...], "tv-show": [...],
    "cartoon": [...], "manga": [...], "book": [...], "comic": [...],
    "game": [...], "h-comic": [...], "h-game": [...], "hentai": [...],
    "seasonal": [...], "person": [...], "studio": [...], "publisher": [...],
    "character": [...]
  }
}
```

**Which buckets a response carries.** A bucket is present only for a type
the viewer may see, and a type it may not see has **no key at all** — not an
empty bucket, which would still say the type exists. This holds whatever the
scope and whether or not `q` is empty (`_viewer_may_search`,
`app/services/domain/search.py`; `SearchBuckets`, `app/routers/search.py`):

| Bucket | Present when |
| --- | --- |
| `collection`, `franchise`, `series`, `seasonal` | always |
| each media type (`anime` … `hentai`) | the role holds `media_type.<type>` |
| a gated type (`h-comic`, `h-game`, `hentai`) | as above, **and** the mode shows the type's label — which is `unrestricted` for all three |
| `person`, `studio`, `publisher` | the viewer holds `view.person`, `view.studio`, `view.publisher` |
| `character` | `characters=true` **and** the viewer holds `view.character` |

A present bucket is empty for the types the scope did not ask about. A
`scope` naming a bucket the viewer may not see is accepted and answers with
every present bucket empty. The admin account holds no `view.search`, so the
route answers it **401**, as it does a guest. The SPA reads every bucket as
`results[type] ?? []`, so an absent bucket draws no section, no tab and no
count. An h-comic row carries its derived `animation_status`,
as on its own list. Rows carry the same response schema as that type's own list endpoint —
plan flags, link fields, RBAC visibility, and field gating all included.

**People, studios and publishers.** `person`, `studio` and `publisher` are
searchable across all four name columns and carry the same
`PersonResponse` / `StudioResponse` / `PublisherResponse` the
library endpoints return, `credit_count` included — computed here for the whole
bucket in one `filter_visible_pairs` call rather than per row, so the number
matches `/api/person/` and `/api/studio/` without the N+1. Every row also
carries `media_types` and `restricted`, a person `display_photo_file` and `display_photo_focus`, and a studio or publisher `display_logo_file` and `display_logo_focus`, from
the same one-pass resolver its own list uses (`entity_photos.person_media` for
people, `credits.credit_summaries` for studios and publishers). The rows go through
the same shared-record rule as their lists
([authorization.md](authorization.md#shared-records)), so a person, studio or
publisher whose every connection is hidden, or which is rated above the
viewer's access mode, is absent from its bucket. The
`collection`, `franchise` and `series` buckets go through the tier's own
visibility gate, so a group hidden by its own labels or by a group above it is
absent, and each row carries its `content_labels`.

**Characters.** With `characters=true` the response carries a `character`
bucket for a viewer holding `view.character`; without either there is no such
key, so the nav dropdown never sees one.
The bucket matches `name_en`, `name_cn`, `name_jp` and `name_alt` with the
same normalisation and exact-first ordering as every other bucket, and is
filled at `scope=all` only — at any other scope it is present and empty.
`character` is not a scope: `scope=character` is a `422`. Rows are the
`CharacterResponse` `GET /api/character/` returns, `casting_count`, the
resolved picture, `media_types`, `restricted`, the tag lists and
`identities` included, built by the same helper
(`character_responses`, `app/services/domain/character_responses.py`) in
three queries for the whole bucket. A character goes through the same
shared-record rule as its list, so one whose every casting is on a hidden
entry is absent. Only character names are matched: an identity's names do
not find its character, and identities are not a bucket of their own.

**Franchise expansion.** At `scope=all`, a franchise whose name matched brings
its anime with it, so searching a franchise name finds the shows in it even when
none of their own titles contain the query. A scoped anime search does not
expand: that is a question about anime names.

---

## FX Rates — `/api/fx-rates`

The hand-maintained exchange rates the Statistics page converts game spend
with. Stored as one JSON string in `system_configs` under the key `fx_rates`
— one key rather than one per currency, so `as_of` cannot drift out of sync
with the numbers it describes. `system_configs` is a backed-up sheet tab, so
rates entered on one machine reach the other by Backup / Pull All.

Rates are typed by hand and stored, never fetched: a personal collection's
spend does not need live FX, and a stored rate printed beside its `as_of`
date is honest in a way a stale cached fetch is not.

| Method | Path | Auth               | Description                                                                     |
| ------ | ---- | ------------------ | ------------------------------------------------------------------------------- |
| `GET`  | `/`  | Public             | `{base, as_of, rates}`. All null/empty when no rates have been entered.          |
| `PUT`  | `/`  | `manage.pipelines` | Replace the whole table. Body: `{base, as_of, rates: {CODE: number}}`.           |

Not part of `/api/system` deliberately, and the reason is the gate: every
route there sits behind `manage.pipelines`, but `/statistics` asks only for
`view.statistics`. A viewer who can see the spend block has to be able to read the
rates it converts with, so the read is open and only the write is gated.

An unset table and an unparseable stored row answer the same way — no rates
at all. The page then prints per-currency subtotals and no converted total,
because a figure built from a rate nobody entered looks exactly like a real
one. `PUT` forces `rates[base] = 1`. The base and every rate must be one of
USD, TWD and JPY (`FX_CURRENCIES` in `app/schemas/system.py`), the three the
list prices are recorded in; any other code, a rate of zero and a non-ISO
`as_of` are refused with `422`. `GET` serves the stored table as it is, so a
rate saved earlier for another currency still reads back until the next
`PUT` replaces the table. Spend recorded in a currency with no rate keeps
its own subtotal and is left out of the converted totals.

---

## Constants — `/api/constants`

Read-only. Serves the Tier 1 closed enums from `app/utils/constants.py` (and
`ITEM_IMPORTANCE` from `order.py`), so the frontend keeps no copy of its own.
`docs/options.md` documents what each value means; this endpoint serves them.

| Method | Path             | Auth   | Description                                                                 |
| ------ | ---------------- | ------ | --------------------------------------------------------------------------- |
| `GET`  | `/`              | Public | Every Tier 1 enum as `{snake_case_field_name: [values...]}`.                 |
| `GET`  | `/external-apis` | Admin  | Which external API writes which field, and whether it fills or replaces it.  |

Keys served: `watching_status`, `reading_status`, `airing_status`,
`film_release_status`, `anime_movie_release_type`, `movie_type`, `tv_region`,
`anime_airing_type`, `cartoon_airing_type`, `tv_show_airing_type`, `franchise_type`,
`franchise_expectation`, `my_rating`, `gender`, `person_gender`, `content_rating` (`["normal", "borderline", "unrestricted"]`, narrowest first), `content_rating_label` (`["Normal", "Borderline (15+)", "Unrestricted (18+)"]`, in `content_rating`'s order), `character_role`, `is_main`, `game_is_main`, `movie_type`, `tv_region`,
`manga_region`, `book_region`, `book_type`, `comic_type`,
`playing_status`, `game_type`, `completion_level`, `game_completion_flag`,
`game_achievement_flag`, `game_release_status`, `game_storefront`,
`game_ownership`, `game_copy_format`, `game_acquisition`,
`manga_serialization_status`, `book_serialization_status`,
`h_comic_serialization_status`, `day_of_week`,
`music_status`, `music_type_status`, `order_importance`, `h_comic_region`,
`h_comic_originality`, `h_comic_animation_status`, `h_comic_usefulness`,
`hentai_source_material`, `h_game_playstyle`, `h_game_language_availability`,
`h_game_audio_availability`, `h_game_h_presentation`, `h_game_art_style`,
`h_game_h_art_style`, `h_game_platform`,
`person_role`, `media_type`, `option_categories`, `tag_categories`,
`common_option_categories`, `request_kind`, `request_status`. The
payload is viewer-scoped on the gated types: a key that serves gated types
only (`TYPE_ONLY_VOCABULARIES`) is served while at least one of its types is
seeable - `h_comic_originality` serves h-comic and hentai,
`h_comic_usefulness` h-comic, h-game and hentai, `hentai_source_material`
hentai alone, the seven `h_game_*` keys h-game alone, the other two
`h_comic_*` keys h-comic alone. `franchise_type` includes `H-Comic`,
`H-Game` or `Hentai` and `media_type` includes `h-comic`, `h-game` or
`hentai` only for a session that can see that type; for anyone else the
type's person roles (`club`) and the categories serving gated types only (the
H Genre categories, once no type they serve is seeable, and `H Game Genre`
and `H Game Theme` with h-game) are left out of `option_categories` and
`tag_categories` too
([authorization.md](authorization.md#what-a-narrow-session-is-not-told)).
`person_role`, `media_type`, `option_categories`, `tag_categories` and
`common_option_categories` are for the admin forms:
`person_role` is derived from `CREDIT_ROLES` in `app/utils/credit_roles.py`,
`media_type` is the
hyphenated `MEDIA_TABLES` keys the option scope picker offers, which are
also what a `person_role` scope holds (`GET /api/person/role-scopes` says
which of these keys each role may use) — and
`option_categories` is `OPTION_CATEGORIES`, the Tier 2 category **names** a
tag field reads (never their values, which stay on `GET /api/options`). The
Options form needs the declared names because it otherwise derives its
category list from the options already stored, and so could not offer a
category with no values yet — the state every new tag field starts in.
`tag_categories` is the subset of those categories the Add / Modify / Delete
pages group under their Tags sub-tab, and `common_option_categories`
(`COMMON_OPTION_CATEGORIES`) the suggestion-only subset - every category the
note registry suggests from, `Needs Work Note` and `Country` - grouped under their
Common Options sub-tab. Both group the same rows; the tag split is
navigation only, and a common option category also decides its values'
scope on `POST` and `PUT /api/options` (`COMMON_OPTION_SCOPES`). `franchise_type`
and `anime_airing_type` are served from the `FRANCHISE_TYPES` /
`ANIME_AIRING_TYPES` tuples rather than the `FranchiseType` / `AnimeAiringType`
Python `Enum` classes, because the frontend dropdown has diverged from those
enums — see [options.md](options.md#known-discrepancies).

### `GET /api/constants/external-apis`

Behind `manage.options` (`require_manage_options`), unlike the enum list
above — the key the Note pages ask, held by the `admin` and `super` roles: it
is an inventory of the integrations
rather than a vocabulary a form needs, and it names the environment variable
behind each service. Read-only in the strong sense — every rule it reports is a
property of the code in `app/services/domain/autofill.py`, so there is nothing
here an admin could edit that would change what a Fill run does. Rendered by
the **External APIs** admin page (`/external-apis`).

Served from `EXTERNAL_APIS` in `app/services/integrations/catalog.py`. Body:

| Key | What it holds |
|---|---|
| `services` | One row per API — `key`, `label`, `base_url`, `auth` (the env var), `rate_limit` (with OMDb's daily quota, Comic Vine's hourly budget and Steam's storefront window, and what each does when spent), `docs_anchor`, and `feeds`, the media keys it supplies. Viewer-scoped like `media`: a gated type the session cannot see is dropped from every service's `feeds`, and a service that feeds hidden types only (DLsite) has no row. |
| `media` | One row per `PIPELINES` key the viewer may see - a gated type the session cannot see has no row ([authorization.md](authorization.md#what-a-narrow-session-is-not-told)): `keyed_by` (the column the lookup runs on), `combination` (`single` / `merged` / `as-needed` / `either-or`), `requests_per_entry`, `note`, and a `sources` list of `{source, label, writes}`. Each write is `{field, target, rule, note}`. |
| `rules`, `targets`, `combinations` | The vocabularies the three fields above draw on, each with a description, so the page needs no second copy. |
| `when_asked` | `{key, description}` rows, one per action that asks a source: a save, Autofill & update, Fill, Replace and Download missing covers. |
| `key_missing_behaviour` | One sentence: a missing key is never fatal, and the source is reported as unavailable. |

A write's `rule` is the answer to "filled or replaced": `fill-only` (written
only into an empty column, by Fill and Replace alike), `overwrite` (rewritten
by Replace, written only when empty by Fill), `conditional` (fill-only behind
a further gate), `if-absent` (a credit or source row added only when none
exists), `if-empty` (an image downloaded only when there is none),
`alias-tag` (a tag resolved through the alias layer, written by Fill and
Replace alike only to an entry whose tag fields are all empty) and `never` (mapped but deliberately not
stored). Only `overwrite` can change something already there, and ten
fields carry it: the ratings and ranks `mal_rating`, `mal_rank`,
`imdb_rating`, `imdb_series_rating`, `anilist_rating`, `anilist_rank` and
`anilist_popularity_rank`; the game `metacritic_score`; and the two
personal-progress columns `hours_played` and `achievements_earned` (which
carry extra guards on top — see [external-sources/steam.md](external-sources/steam.md)).

Each `media` row also carries `in_fill_all`, `has_bulk_replace`, `fill_only`
and `budget_limited`. Those four are **read off `PIPELINES` at request time**,
never declared in the catalog, so flipping a flag on a spec changes the page
without anyone editing this inventory.

---

## Options — `/api/options`

Tier 2 open vocabularies (`system_option` / `system_option_scope` /
`system_option_usage` / `system_option_alias`).

| Method   | Path           | Auth   | Description                                                                     |
| -------- | -------------- | ------ | ---------------------------------------------------------------------------------- |
| `GET`    | `/`            | Public | List all system options across all categories. `?scope=` filters to values with no scope rows or a matching one. `?limit=&offset=` paginate. |
| `GET`    | `/{category}`  | Public | List options for a specific category (e.g. `"Genre Main"`, `"Comic Imprint"`). Same `?scope=` filter. |
| `GET`    | `/entity-records` | `manage.options` | System Options' Entities table: one row per record kind, in page order - `[{record, table, role, scopes, count}]`: Studio, Publisher, each person role (`table: "person"`, `role` its key, `count` distinct people), Character. `record` is the `CREDIT_ROLES` label, `scopes` the media types it is credited or cast in (a person role's legal scopes); a hidden gated type is left out of `scopes`, and a role that exists only for one (`club`) has no row. No record's name. The same tally as `/api/person/role-counts` and the studio, publisher and character lists, counted as the viewer may see them (`app/services/domain/credit_counts.py`), behind the page's own key, because the admin reaches `/options` holding none of the entity view keys. Declared before `/{category}`. |
| `POST`   | `/`            | `manage.catalog` | Add a new option. Body: `SystemOptionCreate` (`{category, value, sort_order, remark, scopes: [...], usages: [...], aliases: [{source, value, media_types}, ...]}`). 400 (`This option already exists.`) if the category already holds the value, ignoring case and surrounding spaces (`uq_system_option_value_normalised`). A value in a common option category (`COMMON_OPTION_SCOPES`, [options.md](options.md#common-option-scopes)) takes its category's scope and the body's `scopes` are ignored. |
| `PUT`    | `/{option_id}` | `manage.catalog` | Update an existing option by UUID `system_id`. Body: `SystemOptionCreate`; replaces the option's scope, usage **and alias** rows wholesale — a body omitting a list deletes it. Alias rows are diffed rather than re-inserted: a row whose `(source, value ignoring case)` is still in the body keeps its id - and the provenance of every tag it gave - and takes the body's spelling and types (`sync_option_aliases`). A value in a common option category keeps the scope rows it has and the body's `scopes` are ignored; one moved into such a category from another takes the category's scope. 400 (`This exact option already exists.`) when another value of the category is the same, ignoring case and surrounding spaces; the option's own value may be respelled (`Action` → `ACTION`). |
| `DELETE` | `/{option_id}` | `manage.catalog` | Delete an option by UUID. Cascades its `system_option_scope`, `system_option_alias`, `media_tag` and `character_tag` rows. Not recorded in Data History.                  |

**Hidden values.** An option is a shared record
([authorization.md](authorization.md#shared-records)): both reads leave out a
value every `media_tag` row of which is on a label-hidden entry, and a value
scoped only to gated types the viewer cannot see. A value used nowhere and
scoped to no gated type stays. A `?scope=` naming a gated type the viewer
cannot see answers `[]`, and a visible value's `scopes` omit such types. `PUT`
and `DELETE` on a hidden value answer 404, and `PUT` keeps the scope rows the
editor cannot see.

**Response model:** `SystemOptionResponse` (`{system_id, category, value, sort_order, remark, scopes: [str, ...], usages: [str, ...], aliases: [{source, value, media_types: [str, ...]}, ...], family}`). An alias's `media_types` are the types it is limited to, `[]` for every type; a block has no option and is not among any option's aliases (`GET /api/aliases/blocked` lists them). `family` is read-only and derived, never stored: on a `Game Platform` console it names the console's family (`Nintendo` on `Switch`), and it is null on a family and on every other category - see [Game Platform: families and consoles](options.md#game-platform-families-and-consoles). A body sending it back is ignored.

**Validation.** `scopes` must be `MEDIA_TYPE_KEYS`, `usages` must be
`OPTION_USAGES`, each alias `source` must be `ALIAS_ROW_SOURCES`
(`app/utils/source_fields.py` — `all`, `igdb`, `mal`, `tmdb`) and each alias
`media_types` entry a `MEDIA_TYPE_KEYS` key (kept once each, in key order).
The category narrows both (`ALIAS_CATEGORY_SOURCES`, `alias_media_types`):
`Genre Main` and `Genre Sub` take `all`, `mal` and `tmdb` and any type but
`game`; `Label` takes all four sources and any ungated type; `Game Genre`,
`Game Theme`, `Game Mode` and `Game Platform` take `igdb` alone and no type
but `game` (none is the editor's choice). Anything else is a 422 naming the
category, what it takes and what was sent (`Genre Main aliases take the
sources all, mal, tmdb; not igdb.`). A
non-empty `aliases` list is rejected unless `category` is in
`ALIAS_CATEGORIES` (`Game Genre`, `Game Theme`, `Game Mode`, `Game Platform`,
`Genre Main`, `Genre Sub`, `Label` — the categories a source value resolves
into; `H Game Genre`, `H Game Theme` and every other category are refused) —
the category itself saves fine, only its alias rows are refused. An alias
covering a type its value is blocked on (every type, when it names none) is a
422 naming the value and the types: a value cannot be blocked and mapped on
one type ([systems/aliases.md](systems/aliases.md#block)). A non-empty
`usages` list is refused the same way unless `category` is in
`USAGE_CATEGORIES` (`Platform` alone). There is no
per-alias endpoint: a single row is removed by `PUT`ting the option without
it. All three drop duplicates,
aliases on the `(source, value)` pair: the writes insert those rows directly,
so a repeat would trip `uq_system_option_alias_normalised` and 500 the save.
Alias values are trimmed, and two of one source that differ only in case are
a 422 naming both (`Aliases 'RPG' and 'rpg' for igdb differ only in case`).
An unknown value in any of the three is a 422 naming what was expected.

---

## Alias Review — `/api/aliases`

`app/routers/aliases.py`: the Alias Review page (`/alias-review`), its nav
badge and the Blocked values section of the alias editor. Every route asks
**`manage.options`** (super and the admin). The rules are
[systems/aliases.md](systems/aliases.md); the work is
`app/services/domain/alias_review.py`.

| Method | Path | Auth | Description |
| ------ | ---- | ---- | ----------- |
| `GET` | `/pending` | `manage.options` | Every pending source value, one group per `(source, kind, value ignoring case)`: `[{source, kind, value, entry_count, last_seen_at, media_types, blocked_types, entries: [{media_id, media_type, display_name, nav_path}]}]`. `value` is the most common recorded spelling; `entries` and `media_types` are the entries and types the value is pending on; `blocked_types` the types it is blocked on. Ordered by source, kind, most entries first. Gated types never appear. |
| `GET` | `/pending/count` | `manage.options` | `{count}` - the number of pending groups, for the nav badge. |
| `GET` | `/blocked` | `manage.options` | Every block: `[{id, source, value, media_types}]`, by source then value. |
| `POST` | `/map` | `manage.options` | Body `{source, kind, value, option_ids: [uuid, ...], media_types: [...], preview}`. Aliases the value to each option, limited to `media_types` (`[]` = every type); adds the tagged entries' types to an option's scope where it names others; tags every recorded entry the alias reaches, beside what it holds. |
| `POST` | `/new-option` | `manage.options` | Body `{source, kind, value, category, option_value, media_types, preview}`. Creates `option_value` in `category`, scoped to the types of the recorded entries it will tag, then does what `/map` does. |
| `POST` | `/block` | `manage.options` | Body `{source, value, media_types, preview}`, at least one type. Removes every tag the value's aliases gave to entries of those types, takes the types off each mapped alias of the value (deleting one left covering nothing), and adds them to the value's block row. |
| `POST` | `/unblock` | `manage.options` | Body `{source, value, media_types}`. Takes the types off the value's block, deleting the row when none is left. Answers `{source, value, media_types}` - the types still blocked. |

**Preview.** `/map`, `/new-option` and `/block` with `"preview": true` write
nothing and answer what the action would do; without it they do it and answer
the same shape: `ReviewResult` (`{source, value, kind, media_types, options:
[{option_id, category, value}], new_option_scopes, scope_additions:
[{option_id, category, value, media_types}], alias_changes: [{alias_id,
category, option_value, from_types, to_types, deleted}], entries, tags_added,
tags_removed}`). `kind` is null on a block, which is per value, not per kind.

`source` is any of `ALIAS_ROW_SOURCES`, `all` included. A `/map` or
`/new-option` with `all` tags the media entries that recorded the value under
any source, except one whose own source has an alias row or a block of the
value covering its type; a `/block` or `/unblock` with `all` writes the
value's All block.

**Refusals** are 422 with the reason as `detail`: an unknown source, kind or
media type (gated types are not among them); a blank value; no option or a
missing one; an option category the kind may not land in (a `mode` only in
Game Mode, a `platform` only in Game Platform, a `genre` or `theme` in the
other alias categories); a source or media type the option's category does
not take, as the option form refuses it (`Game Genre aliases take the sources
igdb; not mal.`); a category that carries no aliases; a `/new-option`
value the category already holds, ignoring case; a `/map` or `/new-option`
covering a type the value is blocked on; a `/block` with no type; an
`/unblock` of a value that is not blocked.

---

## Person — `/api/person`

Tier 3 entity CRUD for people credited on media entries, plus the
reverse-credit read the public person page uses, club membership, and an
author's or illustrator's gallery of works (the `/work-images` routes, in
`app/routers/person_work_images.py`; "Images" in the Auth column is
`manage.images`, as under [Images](#images--apiimages)). One
vocabulary of person roles — director, producer, composer, author,
illustrator, club, seiyuu, cosplayer — each scoped to the media types it may
be credited on (cosplayer to none: it is only ever held unscoped); the reader-facing label (原作 / Author / Writer) is
derived from `(role, media_type)`, never stored.

| Method   | Path              | Auth   | Description                                                                          |
| -------- | ----------------- | ------ | --------------------------------------------------------------------------------------- |
| `GET`    | `/`                | `view.person` | List people, sorted by resolved `display_name`. `?role=` filters to those holding a `person_role`; `?scope=` narrows it to one hyphenated media-type key. Both filters are exact: a query without `scope` means "holds this role", in any media type or in none, and a query with one never matches a role held unscoped — which is what keeps an unscoped person out of every dropdown. |
| `GET`    | `/search-mal`      | `manage.catalog` | `?q=`, `limit`. Searches MAL people. Declared before `/{system_id}`, which is a string here and would otherwise take the literal path. Returns `ExternalSearchResult[]` (see [Add-tab picker searches](#add-tab-picker-searches)); 502 with a `detail` when the source fails. |
| `GET`    | `/search-imdb`     | `manage.catalog` | `?q=`, `limit`. The Add tab's IMDb picker: IMDb has no public API, so it searches TMDB's people (`search_tmdb_people`). Each row's `external_id` is a TMDB ref (`person/6384`), `detail` the person's `known_for_department`, `cover_url` their TMDB profile picture. Declared before `/{system_id}`. Returns `ExternalSearchResult[]`; 502 with a `detail` when TMDB fails. |
| `GET`    | `/tmdb-imdb-id`    | `manage.catalog` | `?ref=person/<id>` (required). The IMDb name id TMDB holds for the picked person: `{imdb_id, imdb_link}`, the link `https://www.imdb.com/name/<nm>/`. 422 on a ref that is not `person/<digits>`, 404 when TMDB holds no `nm` id, 502 when TMDB fails. Declared before `/{system_id}`. |
| `GET`    | `/role-counts`     | `view.person` | How many distinct people hold each `person_role`, zeros included. Declared before `/{system_id}` so the UUID route does not 422 on the literal path. Counts people, not `person_role` rows — a director scoped both ways is one person. Heads the person list; the `/options` admin page reads the same tally through `/api/options/entity-records`. |
| `GET`    | `/role-scopes`     | `view.person` | `{role: [legal media types]}` — `legal_scopes(role)`, the role's credited `media_types` then its `extra_scopes`, the same list that validates writes, so the admin form cannot offer a pair the API rejects. A role held with no scope is not in the list; on a write it is `{role, scope: null}`. A role credited on no media type (`cosplayer`) is listed with `[]`, for every session. Declared before `/{system_id}` for the same reason `role-counts` is. |
| `GET`    | `/{system_id}`     | `view.person` | Get one person by public_id or UUID. 404 if absent or hidden.                                     |
| `GET`    | `/{system_id}/entries` | `view.person` | The entries this person is credited on, grouped by `(media_type, role)`. Each group is `{media_type, role, roles, label, nav_path, entries}`. On a manga, the entries the person is both `author` and `illustrator` on form one group of their own - `role` `author+illustrator`, `roles` `["author", "illustrator"]`, label `原作&作畫` - placed where the 原作 group was; they are left out of the 原作 and 作畫 groups, and either is dropped when nothing else is left in it (`COMBINED_CREDIT_GROUPS`). Every other group's `roles` is `[role]`. 404 if the person is absent or hidden. |
| `POST`   | `/name-matches`    | Admin  | The Add page's check: body `{names}` (the form's name columns); answers the visible people the first name already belongs to, ignoring case, width and spaces - `[{system_id, public_id, name}]` - for the page to link to. Read-only. |
| `POST`   | `/`                | Admin  | Create a person. A first name already held by a person (EN, CN, JP, then the first `name_alt` piece; ignoring case, width and spaces) is a **422** `Not saved: a person named "<name>" already exists: <name> (#<public_id>).`, nothing written - a name typed into a media entry's credit field is the find-or-create path (`resolve_person`), not this. Body: `PersonCreate` (`PersonBase` fields + `studio_ids` - the studios the person belongs to, each a visible studio or a 422 - + `roles: [{role, scope}]`, where a `scope` of `null` holds the role in no media type - 422 for `club`; an empty-string scope is a 422 for every role; an unscoped pair sent beside a scoped one for the same role is dropped), carrying either the four labelled name columns or one unslotted `name` that the endpoint places through `name_slot_for` (with `book_type`), plus `rating` and `image_id`, saved in the same commit. A body with no name at all is 422, mirroring `ck_person_has_a_name`. `mal_id` and `imdb_id` are derived from their links; nothing is fetched - the Add page calls `POST /{system_id}/autofill` after the save (see below). |
| `PUT`    | `/{system_id}`     | Admin  | Fully update a person, replacing their `person_role` rows wholesale. Body: `PersonUpdate`; its `studio_ids`, when sent, replaces the person's affiliations the same way, keeping those with studios the writer cannot see, and when null or omitted leaves them alone. A non-null `photo_fallback_entry_id` must name an entry this person is credited on or voices a character in, and that the editor can see — 422 otherwise; a null keeps a stored choice the editor cannot see, as the role rows are kept. `mal_id` and `imdb_id` are derived from their links; nothing is fetched - the Modify tab's **Save & Replace** follows the save with `POST /{system_id}/autofill`. The body may carry `rating` and `image_id`, saved in the same commit. |
| `PATCH`  | `/{system_id}`     | Admin  | Partially update a person's own columns — the detail page's inline edits. Body: any subset of the `PersonBase` columns as a JSON object; only the keys sent change, and `roles` is not a column (edit it through `PUT`). The viewer's rating is not a column either; it is written through `PUT /api/me/ratings/person/{id}`. The `PUT` rules are checked before anything is written: `gender` is `男` or `女` (`""` is null), `display_name_field` is `en`/`cn`/`jp`/`alt`, at least one name survives the patch, and `photo_fallback_entry_id` follows the `PUT` rule — each a 422. `system_id`, `public_id`, `created_at` and `updated_at` are a 422; a key that is not a column is ignored. A `mal_link` or `imdb_link` in the body re-derives its id; `PATCH` never calls MAL or TMDB. Returns the full `PersonResponse`. |
| `POST`   | `/{system_id}/autofill` | Admin  | The detail page's **Autofill & update**, the Add page's after its save, and the second half of the Modify tab's **Save & Replace**: `mal_id` and `imdb_id` are derived from their links, then the empty columns are filled from MAL's people record and then from TMDB's person record, each when its id is present; a column that holds a value is never overwritten. **422**, with nothing fetched, only when the person has neither a MAL link nor an IMDb link, whatever role they hold. A failed fetch is not an error: the person comes back with 200 and what the other source wrote, and each failed source's reason (`"MAL: fetch failed (no such record)"`) is in `autofill_warnings`, empty when nothing failed. 404 if absent or hidden. Returns `PersonAutofillResponse` (`PersonResponse` plus `autofill_warnings: string[]`). |
| `DELETE` | `/{system_id}?credits=N` | Admin  | Delete a person. Cascades their `media_credit`, `character_casting_voice` and `person_role` rows. Logs to `deleted_record` as type `Person`. Their gallery of works is emptied too, each picture's image and file deleted unless something else uses it. Their photo goes too: its attachment, and the downloaded file unless anything else uses it; an uploaded photo stays in the library. The castings they voiced stay, un-voiced by them ([decision](notes/decisions/2026-10-01-casting-voices-child-table.md)). `credits` is **required**: it is the count the confirmation dialog showed — `media_credit` rows plus voice rows — and a mismatch is a **409**, so the deletion that happens is the one the admin agreed to. |
| `POST`   | `/{system_id}/merge` | Admin  | Merge `source_id` into this person: repoints every `media_credit` and every `character_casting_voice` row (a voice on a casting the survivor already voices is dropped), unions the `person_role` rows, moves every club membership onto the survivor, and appends the loser's gallery of works after the survivor's own (a picture the survivor already shows is dropped), then deletes the loser. Every column the survivor leaves blank is then filled from the loser's, and one it holds is never overwritten; the picture (photo or logo) comes with its focus, a downloaded one renamed onto the survivor's own key (`app/services/domain/merge_fill.py`). The loser's notes - its Remark and Resources rows and every account's personal rows - move onto the survivor, after the survivor's own rows in each section. Names are not unique, so filled names equal to another record's are no clash. Body: `MergeRequest` (`{source_id}`). 400 if merging into self. Returns `credits_moved`, credits and voices together. |
| `GET`    | `/{system_id}/clubs` | `view.person` | The clubs this person belongs to, as `List[MembershipRef]`, ordered by name. Hidden clubs are omitted; 404 if the person is absent or hidden. |
| `PUT`    | `/{system_id}/clubs` | Admin  | Replace the clubs this person belongs to. Body: `ClubsReplace` (`{club_ids: [uuid, ...]}`). Each must be a person the writer may see (422 `Unknown club(s)` otherwise), hold the `club` role (422) and not be this person (422). A new membership joins the end of that club's member list; memberships of clubs the writer cannot see are kept. Returns the new `List[MembershipRef]`. |
| `GET`    | `/{system_id}/members` | `view.person` | A club's members, as `List[MembershipRef]` in the club's order. Hidden members are omitted; `[]` for a person who is not a club; 404 if the club is absent or hidden. |
| `GET`    | `/{system_id}/work-images` | `view.person` | An author's or illustrator's gallery of works, in display order, as `List[WorkImageOut]` (`{system_id, image_id, storage_key, thumb_key, width, height, caption, position, content_rating}`; `system_id` is the attachment's id). A picture whose `content_rating` is above the viewer's access mode is left out. `[]` unless the viewer can see this person hold `author` or `illustrator` — a role scoped to a gated type the viewer cannot see does not count. 404 if the person is absent or hidden. |
| `POST`   | `/{system_id}/work-images` | Images | Upload one or more pictures (`multipart/form-data`, field `files`, repeated) and append them in the order sent. **422** when the person holds neither `author` nor `illustrator` in any scope, checked before anything is read. Every file goes through the library's upload path (`images.read_upload` / `save_upload`: the same cap, re-encode and dedup as `POST /api/images`) and all are validated before any is stored, so one bad file (413, 422) stores none. A picture the gallery already holds is not added twice. 201 with the whole gallery. |
| `PUT`    | `/{system_id}/work-images` | Images | Reorder. Body: `WorkImagesReorder` (`{attachment_ids: [uuid, ...]}`), which must name every picture in the gallery the editor can see exactly once (422 otherwise). A picture rated above the editor's mode is neither named nor moved: it keeps its slot. Returns the gallery in its new order. |
| `PATCH`  | `/{system_id}/work-images/{attachment_id}` | Images | Caption and/or rate one picture. Body: `WorkImagePatchIn`, `{caption?, content_rating?}`; only the keys sent change. `caption` is at most 500 characters, trimmed, blank or null clearing it; `content_rating` is `normal`, `borderline` or `unrestricted` (anything else, null included, is a 422). 404 for an attachment that is not one of this person's pictures, or is rated above the editor's mode. Returns the picture - once, even when the new rating takes it out of the editor's gallery. |
| `DELETE` | `/{system_id}/work-images/{attachment_id}` | Images | Remove one picture and close the gap in the positions. The `image` row and its file are deleted too, unless another attachment or a cast row still uses the same image. 204; 404 as for `PATCH`. |
| `PUT`    | `/{system_id}/members` | Admin  | Replace a club's members, in display order. Body: `MembersReplace` (`{member_ids: [uuid, ...]}`). 422 if this person does not hold the `club` role, if an id is not a visible person, or if it names the club itself. Members the writer cannot see keep their rows, after the visible ones. Returns the new list. |

**`MembershipRef`**: `{system_id, public_id, display_name, position}` - the
other person, and the member's `position` in the club's list. Membership is
not a connection: it never makes a hidden club or artist visible
([authorization.md](authorization.md#shared-records)).

**Response model:** `PersonResponse` — the four name columns,
`display_name_field`, the resolved `display_name`, `gender`, `my_rating` (the
viewer's own, null without a rating row),
`photo_file`, `photo_focus`, `photo_fallback_entry_id`, `mal_id`, `mal_link`, `anilist_link`, `imdb_id`, `imdb_link`, `twitter_link`, `ig_link`, `pixiv_link`, `system_id`, `roles` (every
`(role, scope)` the person holds, `scope` null for a role held in no media type, `affiliations` (`AffiliationRef[]`, the visible studios they belong to, by name), so the admin form can load the whole set in
one request) and five fields resolved **for the viewer** from the entries they
may see (`filter_visible_pairs`), none of them stored:

- `credit_count` — how many visible entries the person is credited on or
  voices a character in, one per entry.
- `display_photo_file` — the storage key to show: `photo_file`, else the
  chosen `photo_fallback_entry_id` entry's cover, else the newest visible
  credited or voiced entry with a cover, else `null`. A casting photo is never
  used — it is the character's picture. The order and its rules are in
  [systems/credits-and-tags.md](systems/credits-and-tags.md#photo-fallback).
- `display_photo_focus` — the focal point stored beside whichever source
  `display_photo_file` came from: `photo_focus` for the person's own photo,
  the entry's `cover_image_focus` for a cover. `null` when there is no picture
  or the source has no focus set.
- `media_types` — the hyphenated media types of those visible entries, sorted
  and distinct.
- `restricted` — `true` when one of `media_types` is a gated type (`h-comic`,
  `hentai`, `h-game`).

`gender` is `男`, `女` or null (`PERSON_GENDERS`, served as `person_gender`
by `/api/constants` — a seiyuu is a person, and the character-only values
are a 422 here), and `my_rating` one of `S`…`F` or null ([options.md](options.md)); a write outside
either is a 422 (the rating's through `PUT /api/me/ratings`). `photo_fallback_entry_id` is reported only while it names a
linked entry the viewer can see, and is null otherwise. The list resolves all
of this for every row in one pass, so its query count does not grow with the
number of people; `/api/search` answers its `person` bucket the same way.

**A hidden person is absent.** A person is a shared record
([authorization.md](authorization.md#shared-records)): one whose every credit
and voice is on a label-hidden entry, and whose every role naming a gated
type is one the viewer cannot see, or rated above the viewer's access mode or carrying a content label it lacks ([content rating](#content-rating)), is left out of the list, `role-counts` and
search, and answers 404 on `/{system_id}`, `/entries`, `PUT`, `DELETE` and
`merge`. A person with no credits, voices or gated roles stays visible. A
visible person's `roles` omit a role scoped to a gated type the viewer cannot
see, `role-scopes` omits such types, a `?scope=` naming one answers `[]`, and
`PUT` keeps the role rows the editor cannot see. A role scoped only to such
types (`club`) is absent from `role-scopes` and `role-counts` altogether.

### Content rating

`PersonResponse`, `StudioResponse` and `PublisherResponse` each carry
`content_rating`: `normal`, `borderline` or `unrestricted`
(`app/utils/content_rating.py`). A record rated above the viewer's active
access mode is hidden exactly as a record whose every connection is hidden is
- absent from lists, search and pickers, 404 on its own routes, its photo or
logo not served - and the entries it is credited on stay visible but do not
name it ([authorization.md](authorization.md#shared-records)).

`POST`, `PUT` and `PATCH` take `content_rating`; any other value is a 422.
`POST` without it creates a `normal` record, and a `POST` that finds an
existing record by name leaves that record's rating as it is, like the rest
of its metadata. `PUT` without the key (or with null) keeps the stored
rating. `PATCH` changes it only when sent, and refuses null.

**A person with a `mal_id` or an `imdb_id` is enriched on save, MAL first.**
Every person write derives `mal_id` from `mal_link` (pattern
`myanimelist\.net/people/(\d+)`) and `imdb_id` from `imdb_link` (pattern
`imdb\.com/name/nm(\d+)`, stored as `"nm…"`) through
`apply_extract_person_ids`, so pasting
`https://myanimelist.net/people/185/Kana_Hanazawa` or
`https://www.imdb.com/name/nm2017929/` is enough on its own. Whatever role the
person holds, `POST /{system_id}/autofill` then runs
`autofill_person_from_mal` when there is a `mal_id` — filling `photo_file`,
`mal_link`, `name_en`, `name_jp` and `name_alt` — and **after it**
`autofill_person_from_tmdb` when there is an `imdb_id` — filling `name_en`,
`photo_file` and `gender` (`男` / `女` only). Both write **only the columns
that are empty**, so TMDB fills only what MAL left blank. No save - `POST`,
`PUT` or `PATCH` - fetches anything: the Add page calls the autofill route
after its save, and Modify's **Save & Replace** after its. Names are not unique, so a filled name is written even when it makes
the person's names equal another person's; Find Duplicates lists the pair.
A failure of either source is swallowed - the create still succeeds - and the
autofill route reports it in `autofill_warnings`. The bulk
equivalents are `POST /api/data-control/fill/person-mal` and
`/fill/person-tmdb`; the field mappings are in
[external-sources/tenrai.md](external-sources/tenrai.md#mapping-for-person-mal--map_tenrai_to_person_data)
and [external-sources/tmdb-omdb.md](external-sources/tmdb-omdb.md#person-tmdb---map_tmdb_to_person_data).

### `GET /api/person/{system_id}/entries`

The reverse of `GET /api/credits/{media_type}/{entry_id}`, and the mirror of
the studio endpoint — except that one person may hold several roles, so groups
are keyed by the pair:

```json
{"groups": [
  {"media_type": "manga", "role": "author", "label": "原作",
   "nav_path": "/manga",
   "entries": [{"system_id": "...", "display_name": "...", "public_id": 3,
                "cover_image_file": "...", "cover_image_focus": "50% 20%",
                "release_date": "2013-04-06", "my_rating": "A",
                "mal_rating": 8.5}]}
]}
```

Each entry is a credit card, as on the studio endpoint below: the cover and
name, the primary `release_date`, the viewer's own `my_rating` and the
type's card columns (`mal_rating`, `metacritic_score`, …) that the person
page sorts by.

`label` is `credit_label(role, media_type)`, so the heading reads 原作 on a
manga and Writer on a comic without the page knowing the vocabulary. Entries
run through the same `filter_visible_pairs` call `credit_count` uses, so the
number on the card and the list on the page can never disagree; they are newest
first with an undated entry last. A hidden person answers **404**. A visible
person's credits on label-hidden entries are omitted whole — no group is left
behind naming the hidden work's type — while a credit withheld only because
the viewer lacks its `media_type.<key>` keeps its group, empty.

A **seiyuu** group comes from `character_casting_voice`, not `media_credit`,
and each of its rows is one **part voiced** rather than one entry: an entry
appears once per casting the person voices in it, so `casting_id` — not the
entry's `system_id` — tells two rows apart. Beside the entry keys above, a
seiyuu row carries the part: `character_id`, `character_name`,
`character_public_id`; `identity_id`, `identity_name`, `identity_public_id`
(null for the main identity); `credited_name`, what that entry calls the
character (null for none); `character_role`, the casting's role; and
`voice_remark`, this person's remark on that voice (`child`, `ep 13-`); and
`casting_remark`, the cast row's own remark about the character in that entry
(null for none). Its
`display_photo_file` / `display_photo_focus` resolve as the entry's cast table
does: the casting's own photo, else the identity's, else the character's.

---

## Studio — `/api/studio`

Tier 3 entity CRUD for anime production studios, plus the reverse-credit
read the public studio page uses. Mirrors `/api/person` without the
role/scope filter — studios have no `person_role` concept.

| Method   | Path                  | Auth   | Description                                                                       |
| -------- | --------------------- | ------ | ------------------------------------------------------------------------------------ |
| `GET`    | `/`                   | `view.studio` | List all studios, sorted by `display_name` case-insensitively.                   |
| `GET`    | `/{system_id}`        | `view.studio` | Get one studio by public_id or UUID. 404 if absent or hidden.                                 |
| `GET`    | `/{system_id}/entries`| `view.studio` | The entries this studio is credited on, grouped by media type. 404 if the studio is absent or hidden. |
| `GET`    | `/{system_id}/related`| `view.studio` | The related companies - studios and publishers - the viewer may see, by display name: `PeerRelationRef[]` — `kind` (`studio` or `publisher`), `system_id`, `public_id`, `display_name` and `remark`, the remark this studio's side gives the relation (null when none), and `related_to: [{"kind", "id"}]`, the other companies on this list it is related to - what the editor's ticks start from. 404 if the studio is absent or hidden. Takes a public_id or UUID. |
| `PUT`    | `/{system_id}/related`| Admin  | Replace this side's related companies - the detail page's Related box; Modify sends the list as `related` in the studio's own `PUT` instead. Body `PeerRelationsReplace`: `{"relations": [{"kind", "id", "remark"}]}`, `kind` `studio` or `publisher` and `studio` when omitted. A new relation also appears on the other company's page, with no remark there; one left out is removed from both sides; a blank remark is stored as null; a repeated item keeps its first remark. 422 for this studio itself, for a kind other than the two, and for a company that is absent or hidden from the writer - an id sent under the wrong kind names no such company; relations to companies the writer cannot see are kept. An item may carry `also_related_to: [{"kind", "id"}]`, other companies on the same list to relate it to as well: each pair gets both rows with no remark, a pair already related is left as it is. `not_related_to`, the same shape, removes both rows of a pair on the list that is related, remarks with them; a pair named in neither is left as it is. Naming a company not on the list, or the item itself, or one pair in both lists is a 422. Answers as `GET`. |
| `GET`    | `/{system_id}/people` | `view.studio` | The people affiliated with this studio (`person_affiliation`) that the viewer may see, by display name: `AffiliationRef[]` — `system_id`, `public_id`, `display_name`. Written from the person's side. 404 if the studio is absent or hidden. |
| `POST`   | `/name-matches`       | Admin  | The Add page's check, as person's. |
| `POST`   | `/`                   | Admin  | Create a studio. A first name already held by a studio (ignoring case, width and spaces) is a **422** naming it, as on person, nothing written; a name typed into a media entry's credit field is the find-or-create path (`resolve_studio`). Body: `StudioCreate` plus `rating` and `image_id` (the logo), saved in the same commit. `mal_id` is derived from `mal_link` and `igdb_id` from an `api.igdb.com` `igdb_link`; nothing is fetched - the Add page calls `POST /{system_id}/autofill` after the save (see below). |
| `PUT`    | `/{system_id}`        | Admin  | Fully update a studio. Every credit points at the row by id, so a rename here changes what every credited entry shows — there is no propagation step. Body: `StudioUpdate`. `mal_id` and `igdb_id` are derived from their links; a body that sends no `igdb_id` keeps the studio's while `igdb_link` is unchanged and clears it when the link changed to one that carries none. Nothing is fetched. The body may carry `rating` and `image_id`, saved in the same commit. It may also carry `related`, the whole related list as `PUT /{system_id}/related` takes its `relations` (the same items and rules), written in the same commit; left out, the relations stay as they are, and a refused save writes none. |
| `PATCH`  | `/{system_id}`        | Admin  | Partially update a studio's own columns — the detail page's inline edits. Body: any subset of the `StudioBase` columns as a JSON object. Only the keys sent change; the viewer's rating is written through `PUT /api/me/ratings/studio/{id}`. The `PUT` rules are checked before anything is written: `display_name_field` is `en`/`cn`/`jp`/`alt`, and at least one name survives the patch, and `founded_date` / `defunct_date` are dates on the calendar — each a 422. `system_id`, `public_id`, `created_at` and `updated_at` are a 422; a key that is not a column is ignored. Same checks as person's `PATCH` (`_entity_patch.prepare_patch`). A `mal_link` in the body re-derives `mal_id`, an `igdb_link` `igdb_id` (as `PUT`); `PATCH` fetches nothing. Returns the full `StudioResponse`. |
| `POST`   | `/{system_id}/autofill` | Admin  | The detail page's **Autofill & update**, and the Add page's after its save: the ids are derived from the links, then the empty columns are filled from MAL's producer record, then what is still empty from IGDB's company record (an IGDB page link has its id looked up by the slug first); a column that holds a value is never overwritten. **422**, with nothing fetched, when the studio has neither a MAL nor an IGDB link. A failed fetch is not an error: the studio comes back with 200, holding what the other source wrote, and each failure in `autofill_warnings`, empty when nothing failed. 404 if absent or hidden. Returns `StudioAutofillResponse` (`StudioResponse` plus `autofill_warnings: string[]`). |
| `DELETE` | `/{system_id}?credits=N` | Admin  | Delete a studio. `credits` is **required**: the credit count the confirmation showed (the `credit_count` the studio's response carries for the editor), and a mismatch is a **409**, as for a person. Cascades its `media_credit` rows; logs to `deleted_record` as type `Studio`. Merge, not delete, is the fix for a duplicate. **Also deletes the studio's downloaded logo file** unless anything else uses it (see the publisher section). |
| `POST`   | `/{system_id}/merge`  | Admin  | Merge `source_id` into this studio: repoints every `media_credit` (dropping one that would duplicate a credit the survivor already holds) and both sides of every relation (dropping one the survivor already holds, whose remark wins, or one to itself), then deletes the loser. Every column the survivor leaves blank is then filled from the loser's, and one it holds is never overwritten; the picture (photo or logo) comes with its focus, a downloaded one renamed onto the survivor's own key (`app/services/domain/merge_fill.py`). The loser's notes - its Remark and Resources rows and every account's personal rows - move onto the survivor, after the survivor's own rows in each section. Names are not unique, so filled names equal to another record's are no clash. Body: `MergeRequest`. 400 if merging into self. |

**Response model:** `StudioResponse` — `StudioBase` fields (the four names,
`display_name_field`, `logo_file`, `logo_focus`, `founded_date`,
`defunct_date`, `countries`, `website_url`, `mal_id`, `mal_link`, `anilist_link`,
`igdb_id`, `igdb_link`, `content_rating`) plus
`system_id`, the viewer's own `my_rating`, the resolved `display_name`, and these fields resolved **for the
viewer** from the entries they may see, none of them stored:

- `credit_count` — how many visible entries the studio is credited on, one
  per entry.
- `media_types` — the hyphenated media types of those visible entries, sorted
  and distinct.
- `restricted` — `true` when one of `media_types` is a gated type (`h-comic`,
  `hentai`, `h-game`).
- `display_logo_file` — the storage key to show: `logo_file`, else the
  `cover_image_file` of the newest visible entry the studio is credited on
  that has a cover ("newest" as for a person's picture: primary release date
  descending, undated last, equal dates in credit `position` order), else
  `null`. Read-only — a write edits `logo_file`, never this.
- `display_logo_focus` — the focal point stored beside whichever source won:
  `logo_focus` for the studio's own logo, the entry's `cover_image_focus` for
  a fallback cover; `null` with no picture.
- `has_relations` — `true` when the studio relates to at least one company
  - studio or publisher - the viewer may see
  (`COMPANY_RELATIONS.related_counts`, a query per kind for the whole list);
  the studio library's Relation filter reads it.

`credit_count`, `media_types`, `restricted` and the display logo come from one
`credits.credit_summaries` pass over the same visible
`(media_type, entry_id)` pairs, so a card can never name a type its count
leaves out, nor show the cover of an entry the viewer cannot see. The list resolves every row in one pass, so its query count does
not grow with the number of studios; a write answers for the writer.

`StudioBase` rejects a payload with no name at all and a `display_name_field`
outside `en` / `cn` / `jp` / `alt` with a 422, mirroring
`ck_studio_has_a_name` so the database's IntegrityError never surfaces as a
500.
`StudioCreate` and `StudioUpdate` refuse a `founded_date` or `defunct_date`
that is not `YYYY`, `YYYY-MM` or `YYYY-MM-DD` on the calendar (`2024-13`,
`2023-02-30`) with a 422; the response does not check, so a stored value off
the calendar still reads.

`countries` is a list of free-text country names, or `null` when none is
known. A write trims each name and drops blanks and repeats (case-insensitive,
the first spelling kept), keeping the order given; a list left empty is
stored and returned as `null`, never `[]` (`app/utils/countries.py`, which a
Sheets Pull applies too).

**A save fetches nothing; Autofill fills from MAL.** Every write derives
`mal_id` from `mal_link` (`apply_extract_mal_id_studio`), so pasting `https://myanimelist.net/anime/producer/56/A-1_Pictures` is enough on its own. `POST /{system_id}/autofill` - **Autofill & update**, which the Add page also calls after its save - then runs `autofill_studio_from_mal`, which fills `logo_file` (the
producer logo, downloaded to `static/covers/studio/`), `mal_link`, `founded_date`, `name_jp` and
`website_url` — every one of them **only when the column is empty**, so
nothing you typed is overwritten. `founded_date` takes MAL's date, a padded
`YYYY-01-01` as the year alone. Then, for a studio with an IGDB id or page
link, `autofill_company_from_igdb` fills what is still empty: the logo,
`igdb_link`, `founded_date`, `website_url` (the official site) and
`countries` (one name, only while the studio holds none). A failure is
reported in `autofill_warnings`, not raised. The bulk equivalent is
`POST /api/data-control/fill/studio`; the field mappings are in
[external-sources/tenrai.md](external-sources/tenrai.md#mapping-for-studio--map_tenrai_to_studio_data)
and [external-sources/igdb.md](external-sources/igdb.md#a-companys-own-record).

**`credit_count` counts only credits on entries the viewer may see.** A number
is a smaller leak than a title, but "worked on 3 things, you can see 2" is
still one, so it runs through `filter_visible_pairs` — the same call
`/entries` uses, which is what keeps the count on the card and the list on the
page from disagreeing.

### `credit_refs` and `studio_refs` on every media payload

Beside the legacy comma-joined credit strings (`director`, `author_plot`,
`writer`, …), which are the Sheets contract and carry no ids, every media
response carries `credit_refs`:

```json
"credit_refs": {"author": [{"system_id": "...", "display_name": "諫山創",
                            "label": "原作"}]}
```

keyed by credit role, in stored order, with the label that credit has on that
media type. Any media type whose credit roles include `studio` — anime,
anime-movie, game (its developer), h-game and hentai — also carries
`studio_refs`, the same idea for studios (a bare list — studio is a single
role), and any media type whose
credit roles include `publisher` — anime, anime-movie, manga, book, comic and
game — carries `publisher_refs`, a bare list for the
same reason but with `label` on each ref: one publisher role reads 台灣代理商,
台灣出版社, 出版商 or 發行商 depending on the type, where a studio is a studio
everywhere. Both are built inside
`attach_link_fields` from one batched fetch, so a list endpoint serves them in
the same fixed number of queries, whatever the number of rows. No field group gates them, nor the
strings beside them; the pages fall back to the plain string when
`studio_refs` is empty.

### `GET /api/studio/{system_id}/entries`

The reverse of `GET /api/credits/{media_type}/{entry_id}`.

```json
{
  "groups": [
    {
      "media_type": "anime",
      "label": "Anime",
      "nav_path": "/anime",
      "entries": [
        {
          "system_id": "…",
          "display_name": "Violet Evergarden",
          "public_id": 12,
          "cover_image_file": "…",
          "cover_image_focus": null,
          "release_date": "2018-01-11",
          "my_rating": "S",
          "airing_type": "TV",
          "release_season": "Winter",
          "release_date_jp": "2018-01-11",
          "release_date_tw": null,
          "mal_rating": 8.7
        }
      ]
    }
  ]
}
```

Each entry is a **credit card** (`credit_cards`,
`app/services/domain/credit_cards.py`): what the page's card and its sort
read, not the whole entry. Every entry carries `system_id`, `display_name`,
`public_id`, `cover_image_file`, `cover_image_focus`, `release_date` (the
type's primary release value, `primary_release_value`) and `my_rating` — the
viewer's own, from their list row, null for a viewer who has not rated it or
for nobody signed in; never another account's. Beside them, each of
`airing_type`, `release_type`, `release_season`, `release_date_jp`,
`release_date_tw`, `mal_rating` and `metacritic_score` that the entry's type
has as a column (`CARD_COLUMNS`); a type without one leaves the key out, and
so does a column the viewer's access mode withholds (`gated_columns`).

Groups follow `MEDIA_TABLES` order and a group with no visible entries is
omitted; entries are newest first, with an undated entry last. A studio is a
shared record ([authorization.md](authorization.md#shared-records)): one whose
every credit is on a label-hidden entry, or rated above the viewer's access mode ([content rating](#content-rating)), is absent from the list and search and
answers **404** here, on `/{system_id}`, `PUT`, `DELETE` and `merge`.

---

## Publisher — `/api/publisher`

Tier 3 entity CRUD for publishers and distributors — a games publisher, or a
Taiwanese licensor — plus the reverse-credit read the public publisher page
uses. `app/routers/publisher.py` mirrors `/api/studio` endpoint for endpoint,
`PATCH` included, with two differences noted below; its one source is IGDB.

| Method   | Path                  | Auth   | Description                                                                       |
| -------- | --------------------- | ------ | ------------------------------------------------------------------------------------ |
| `GET`    | `/?scope=`            | `view.publisher` | List publishers, sorted by `display_name` case-insensitively (in Python — the display name is a per-row choice among four nullable columns). `scope` is a hyphenated media-type key and narrows the list to publishers offered on that type; omitted, it returns **everything, including publishers holding no scope at all** — the admin list page must be able to see a publisher in order to give it one. There is no `/role-scopes` counterpart to person's: one role means `legal_scopes("publisher")` is a constant the frontend holds. |
| `GET`    | `/{system_id}`        | `view.publisher` | Get one publisher by public_id or UUID. 404 if absent or hidden.                              |
| `GET`    | `/{system_id}/entries`| `view.publisher` | The entries this publisher is credited on, grouped by media type, each a credit card - the shape and rules of [`GET /api/studio/{system_id}/entries`](#get-apistudiosystem_identries) (`company_credit_groups`). 404 if the publisher is absent or hidden. |
| `GET`    | `/{system_id}/related`| `view.publisher` | The related companies - studios and publishers - the viewer may see, as the studio route answers them (`PeerRelationRef[]`, each with its `kind`), with this publisher's side's remark. 404 if the publisher is absent or hidden. Takes a public_id or UUID. |
| `PUT`    | `/{system_id}/related`| Admin  | Replace this side's related companies, with the studio route's body and rules; an item's `kind` defaults to `publisher` here. Answers as `GET`. |
| `POST`   | `/name-matches`       | Admin  | The Add page's check, as person's. |
| `POST`   | `/`                   | Admin  | Create a publisher with its scopes. A first name already held by a publisher (ignoring case, width and spaces) is a **422** naming it, as on person, nothing written; a name typed into a media entry's credit field is the find-or-create path (`resolve_publisher`). Body: `PublisherCreate` plus `rating` and `image_id` (the logo), saved in the same commit. `igdb_id` is derived from an `api.igdb.com` `igdb_link`; nothing is fetched - the Add page calls `POST /{system_id}/autofill` after the save. |
| `PUT`    | `/{system_id}`        | Admin  | Fully update a publisher. Every credit points at the row by id, so a rename here changes what every credited entry shows — no propagation step. Body: `PublisherUpdate`. `igdb_id` follows `igdb_link` as on the studio's `PUT`. The body may carry `rating` and `image_id`, saved in the same commit. It may also carry `related`, the whole related list as `PUT /{system_id}/related` takes its `relations` (the same items and rules), written in the same commit; left out, the relations stay as they are, and a refused save writes none. |
| `PATCH`  | `/{system_id}`        | Admin  | Partially update a publisher's own columns — the detail page's inline edits. Body: any subset of the `PublisherBase` columns as a JSON object; `scopes` is not a column (edit it through `PUT`). Only the keys sent change; the viewer's rating is written through `PUT /api/me/ratings/publisher/{id}`. The `PUT` rules are checked before anything is written: `display_name_field` is `en`/`cn`/`jp`/`alt`, and at least one name survives the patch, and `founded_date` / `defunct_date` are dates on the calendar — each a 422. `system_id`, `public_id`, `created_at` and `updated_at` are a 422; a key that is not a column is ignored. Same checks as person's `PATCH` (`_entity_patch.prepare_patch`). An `igdb_link` in the body re-derives `igdb_id`; nothing is fetched. Returns the full `PublisherResponse`. |
| `POST`   | `/{system_id}/autofill` | Admin  | The detail page's **Autofill & update**, and the Add page's after its save: `igdb_id` is derived from `igdb_link` (an IGDB page link has it looked up by the slug), then the empty columns are filled from IGDB's company record - the logo, `igdb_link`, `founded_date`, `website_url` (the official site) and `country`; a column that holds a value is never overwritten. **422**, with nothing fetched, when the publisher has no IGDB link. A failed fetch is not an error: the publisher comes back with 200 and the reason in `autofill_warnings`. 404 if absent or hidden. Returns `PublisherAutofillResponse` (`PublisherResponse` plus `autofill_warnings: string[]`). See [external-sources/igdb.md](external-sources/igdb.md#a-companys-own-record). |
| `DELETE` | `/{system_id}?credits=N` | Admin  | Delete a publisher. `credits` is **required**: the credit count the confirmation showed (the `credit_count` the publisher's response carries for the editor), and a mismatch is a **409**, as for a person. Cascades its `media_credit` rows; logs to `deleted_record` as type `Publisher`. Merge, not delete, is the fix for a duplicate. **Also deletes the publisher's downloaded logo file** unless anything else uses it (see below). |
| `POST`   | `/{system_id}/merge`  | Admin  | Merge `source_id` into this publisher: repoints every `media_credit` (dropping one that would duplicate a credit the survivor already holds), then deletes the loser. Every column the survivor leaves blank is then filled from the loser's, and one it holds is never overwritten; the picture (photo or logo) comes with its focus, a downloaded one renamed onto the survivor's own key (`app/services/domain/merge_fill.py`). The loser's notes - its Remark and Resources rows and every account's personal rows - move onto the survivor, after the survivor's own rows in each section. Names are not unique, so filled names equal to another record's are no clash. Body: `MergeRequest`. 400 if merging into self. Returns `credits_moved`. |

**Response model:** `PublisherResponse` (`app/schemas/publisher.py`) —
`PublisherBase` fields (the four names, `display_name_field`,
`logo_file`, `logo_focus`, `founded_date`, `defunct_date`, `country`,
`website_url`, `igdb_id`, `igdb_link`, `scopes`, `content_rating`) plus `system_id`, the viewer's own `my_rating`, the resolved `display_name`, and
the viewer-resolved fields `StudioResponse` carries — `credit_count`,
`media_types`, `restricted`, `display_logo_file` and `display_logo_focus` (the
publisher's own logo, else the newest visible credited entry's cover) — from
the same `credit_summaries` pass — and `has_relations`, as the studio's: true
when it relates to at least one company the viewer may see.
`PublisherBase` rejects a payload with no name at all and a
`display_name_field` outside `en` / `cn` / `jp` / `alt` with a 422, mirroring
`ck_publisher_has_a_name`. `PublisherCreate` and `PublisherUpdate` refuse a
`founded_date` or `defunct_date` that is not `YYYY`, `YYYY-MM` or `YYYY-MM-DD`
on the calendar with a 422, as `StudioCreate` and `StudioUpdate` do; the
response does not check, so a stored value off the calendar still reads.

**`scopes` — which media types this publisher is offered on.** A bare
`list[str]` of hyphenated media-type keys, not the `{role, scope}` pairs
`PersonResponse.roles` carries: a publisher holds exactly one role, so there is
no second axis to name. A value outside `legal_scopes("publisher")` is a 422.
The write semantics differ per writer, deliberately:

- `POST` creates a new publisher with the scopes sent; a known name is
  refused (above), so it never touches an existing publisher's scopes.
- Crediting a publisher on a media entry is **additive** — the entry's type
  is added to the publisher's scopes and none is removed (`resolve_publisher`).
- `PUT` is a **full replace** — this is the one path an admin uses to take a
  scope away, so it must be able to.
- `merge` **unions** both sides' scopes onto the survivor: a merge must never
  narrow.

Zero scope rows means offered *nowhere*, not everywhere — the opposite of
`system_option_scope`. Writing a credit also auto-scopes, additively, through
`resolve_publisher(db, name, scope=media_type)`. See
[data-model.md](data-model.md#publisher_scope).

**No MAL enrichment, unlike `/api/studio`.** There are no `mal_id` / `mal_link`
fields on the schema at all, and neither `POST` nor `PUT` calls an autofill:
MAL has no record of a games publisher or a Taiwanese distributor, so there is
nothing to fetch from it; the bulk fill is IGDB's, `POST /api/data-control/fill/publisher`.

**`DELETE` removes the logo, as `DELETE /api/studio/{id}` does.** Both release
the record's images through `image_release.release_owner_images`: its image
attachments are deleted (an uploaded logo stays in the library, a downloaded
one goes), and its downloaded logo file `publisher/<id>.jpg` (or
`studio/<id>.jpg`) is deleted after the commit - unless another record's image
column, an attachment or a cast photo still names it, when the file is kept
(`image_usage.file_in_use`). Both write a Data History row.

**A hidden publisher is absent.** A publisher is a shared record
([authorization.md](authorization.md#shared-records)) whose connections are its
credits and its scopes naming gated types. One whose every connection is
hidden, or rated above the viewer's access mode ([content rating](#content-rating)), is left out of the list and search and answers 404 on `/{system_id}`,
`/entries`, `PUT`, `DELETE` and `merge`. A visible publisher's `scopes` omit a
gated type the viewer cannot see, a `?scope=` naming one answers `[]`, and
`PUT` keeps the scope rows the editor cannot see.

---

## Credits — `/api/credits`

Read and replace one media entry's `media_credit` / `media_tag` rows as a
single payload, matching how the Add/Modify forms already submit a whole
field's values at once.

| Method | Path                        | Auth   | Description                                                                    |
| ------ | --------------------------- | ------ | ---------------------------------------------------------------------------------- |
| `GET`  | `/usage`                    | Public | How many visible entries of each media type use each value: `{media_type: {studio: {id: n}, publisher: {id: n}, person: {role: {id: n}}, option: {id: n}}}`, ids being the `system_id`s the studio, publisher, person and options lists carry. A count is of **entries**, not rows (a studio credited twice on one entry counts once; a vocabulary value counts every `media_tag` field of the entry together); a person is counted per role. A value no visible entry of a type uses has no key under that type. An entry hidden from the viewer by a content label is not counted, and a type the viewer lacks `media_type.<type>` for is absent — the `credit_count` rule. A person, studio or publisher rated above the viewer's access mode ([content rating](#content-rating)) has no key at all. Two `GROUP BY` queries (`media_credit`, `media_tag`, each joined to `media`) plus the hidden-label lookup, whatever the number of values. Only the Add/Modify forms read it, to order their suggestions — see [Admin Pages](frontend/admin-pages.md#suggestion-order); every list endpoint keeps its own order. |
| `GET`  | `/{media_type}/{entry_id}`  | Public | Returns `{credits: {role: [names...]}, tags: {field: [values...]}}` — only roles/fields with rows are included; a bare entry returns two empty maps. A person, studio or publisher rated above the viewer's access mode ([content rating](#content-rating)) is left out; the entry still answers. 400 for an unknown `media_type`, 404 if the entry doesn't exist. |
| `PUT`  | `/{media_type}/{entry_id}`  | Admin  | Replaces the named roles/fields. Body: `{credits: {role: [names...]}, tags: {field: [values...]}}`. A role/field absent from the body is left untouched; one present with an empty list is cleared - except that a credit naming a person, studio or publisher rated above the editor's access mode is kept at its stored position, since `GET` never showed it. Resolves each name to a `person`/`studio`/`publisher`/`system_option` row, creating on miss (dispatched on the role's `target`, which is a three-value axis); a credited publisher is offered on the entry's media type. A name several people, studios or publishers answer to is a **422** naming the name and every record it matches (`AmbiguousNameError`), and nothing in the body is written. **422** for a role/field not valid on this `media_type`. `tags.label` also rewrites the entry's content labels to match its NSFW, 輕微色情 and 擦邊肉番 tags (`nsfw`, `ecchi`, `erotica`), applying the `nsfw` rule - so the stored tags may gain NSFW - and **422** when NSFW is dropped while 輕微色情 or 擦邊肉番 stays, before anything is written ([authorization.md](authorization.md), "A label and its Label tag"). `tags.exclusive_source` on `anime` and `anime-movie` is checked against the sources already stored - **422** naming the platform when it has no available `main` access row there, and nothing in the body is written ([P1](business-logic/P1-add-modify-delete.md#pressing-append-entry-media-entries)). 404 when the entry is hidden from the caller. |

`media_type` is one of the hyphenated `MEDIA_TABLES` keys (`anime`,
`anime-movie`, `movie`, `tv-show`, `cartoon`, `manga`, `book`, `comic`,
`game`, `h-comic`, `hentai`, `h-game`).
Valid roles/fields per media type come from `credit_roles_for()` /
`tag_fields_for()` in `app/utils/credit_roles.py`. The tag fields
`genre_main`, `genre_sub` and `label` are valid on the eight mainstream types
(`anime` through `comic`); `game` takes `label` alone, and the gated types
none of the three, so a `PUT` naming one there is a 422.

### Reading credits: the entry payload, not this endpoint

Every media entry response — list AND detail — carries its credits and tags as
comma-joined strings under their legacy sheet column names
(`anime.studio`, `anime.music` for the composer credit, `comic.era` for the
`comic_era` tag, and so on; `sheet_column_for()` owns that mapping and the
Sheets export uses the same one). They are attached by
`credits.attach_link_fields()` and defined by the mixins in
`app/schemas/link_fields.py`. `genre_main`, `genre_sub` and `label` are served
under those same keys on every type that carries them.

This is what the public detail, library, card and statistics pages read. They
render an entry from ONE response and must not issue a second request per row:
a library page lists hundreds of entries, so `link_values_for_entries()` reads
a whole batch in a fixed number of queries.

These keys are READ-ONLY. They sit on the `*Response` schemas only, never on
the `Create` / `Update` bases, so a write naming one is rejected rather than
silently stored; they are written under the `credits` and `tags` keys of a
media entry's Add or Modify body, or by `PUT /api/credits` with the same two
maps. The one exception is
`exclusive_source` on `anime` and `anime-movie`, which their write schemas
accept so that it lands in the same request as `sources` (above) - it is a
nested collection, written to `media_tag`, never to the entry.

**The entry-payload key and the `/api/credits` key are not always the same
string.** `sheet_column_for(media_type, key)` is what names an entry
response's attribute: the legacy sheet header from `LEGACY_SHEET_COLUMN` when
one exists for that `(media_type, key)` pair, otherwise the key itself. `GET
/api/credits/{media_type}/{entry_id}`, by contrast, always keys its `tags`
map by the canonical field key (`field_spec.key`), with no substitution. Most
of the time these coincide, but `original_source` is the field where they
diverge: `movie.original_source` on the entry payload (no legacy
pair for `movie`, so the key is used verbatim) versus `tv_show.source_official`
and `cartoon.source_official` (their sheet header) — while
`GET /api/credits/tv-show/{id}` and `GET /api/credits/cartoon/{id}` both
report it as `original_source`. A page must read the right key for the
endpoint it calls: `original_source` is `undefined` on a TV show's or a
cartoon's entry payload. See
[data-model.md](data-model.md#virtual-fields-on-media-entries) for the full
table.

The linkable `credit_refs`, `studio_refs` and `publisher_refs` beside these
strings are under [Studio](#credit_refs-and-studio_refs-on-every-media-payload).

There is deliberately no `cast_refs` alongside `credit_refs` on entry
payloads. Cast is fetched separately via `/api/casting/...` on the detail
page — `credit_refs` rides every list payload and carries its own
query-count guard test precisely because it does, but a cast list is long,
needed on exactly one page, and would make every library list pay for it.

---

## Character — `/api/character`

Tier 3 entity CRUD for fictional characters, mirroring `/api/person` almost
line for line, plus one deliberate departure — see the `POST` row.

| Method   | Path                   | Auth   | Description                                                                          |
| -------- | ---------------------- | ------ | ------------------------------------------------------------------------------------- |
| `GET`    | `/`                    | `view.character` | List characters, sorted by resolved `display_name`. `?name=` does a case-insensitive substring match against all four name columns, so the cast editor's character combobox can offer suggestions without downloading the whole table. `?franchise_id=` / `?series_id=` (UUIDs; both given means both hold) keep only the characters cast on an entry of that franchise or series which the viewer may see (`filter_visible_pairs`), and narrow each character's `identities` to the ones cast on those entries - the franchise and series hubs' Characters tab. `casting_count` keeps its unscoped meaning. |
| `GET`    | `/search-mal`      | `manage.catalog` | `?q=`, `limit`. Searches MAL characters. Returns `ExternalSearchResult[]` (see [Add-tab picker searches](#add-tab-picker-searches)); 502 with a `detail` when the source fails. |
| `GET`    | `/{system_id}`         | `view.character` | Get one character by `public_id` or UUID. 404 if absent or hidden. |
| `GET`    | `/{system_id}/entries` | `view.character` | The entries this character is cast on, grouped by media type only — a character holds no role, unlike a person. Each entry carries `seiyuu`: everyone who voiced the character there, in voice order, as `[{display_name, system_id, public_id, remark}]` — empty when nobody did. One entry appears **once per identity** the character is cast under in it, so each row also carries `casting_id`, `identity_id`, `identity_name` and `identity_public_id` (null for the main identity), `credited_name`, the name the casting gives the character in that entry (null for none), and `remark`, the casting's own remark (null for none); `casting_id`, not the entry's `system_id`, tells two appearances apart. 404 if the character is absent or hidden; a visible character's castings on label-hidden entries are omitted, group and all. |
| `POST`   | `/`                    | Admin  | Create a character. **Always a plain create**: no name is matched or refused — unlike `POST /api/person`, which refuses a known name, and a person typed into a credit field, which `resolve_person` safely resolves onto one row. Character names carry no unique constraint (see `docs/data-model.md`): the "Yuki" of one anime and the "Yuki" of another are different characters, and silently returning the first match on a POST would fuse two unrelated casts under one `system_id`. Disambiguation happens in the cast editor's combobox instead, which lists existing matches together with the entries they already appear in and requires an explicit "Create new character named X" choice before minting a row. Body: `CharacterCreate`. A body with no name at all is 422, mirroring `ck_character_has_a_name`. `mal_id` is derived from `mal_link`; nothing is fetched - the Add page calls `POST /{system_id}/autofill` after the save. `appearance` and `trait` are written once the row exists (see **Tags** below). A null `display_name_field` becomes `cn` when `name_cn` is filled ([R5](business-logic/R05-names-shown.md#which-name-a-person-studio-publisher-or-character-shows)). The body may carry `rating` and `image_id` (the photo), saved in the same commit. |
| `PUT`    | `/{system_id}`         | Admin  | Fully update a character. Body: `CharacterUpdate`. A non-null `photo_fallback_entry_id` must name an entry this character is cast on and the editor can see — 422 otherwise; a null keeps a stored choice the editor cannot see. `mal_id` is derived from `mal_link`; nothing is fetched - the Modify tab's **Save & Replace** follows the save with `POST /{system_id}/autofill`. `appearance` and `trait` each replace their list whole; one left out or `null` is unchanged. A null `display_name_field` becomes `cn` when `name_cn` is filled, as on `POST`. The body may carry `rating` and `image_id`, saved in the same commit. |
| `PATCH`  | `/{system_id}`         | Admin  | Partially update a character — the detail page's inline edits. Body: any subset of the `CharacterBase` columns as a JSON object; only the keys sent change; the viewer's rating is written through `PUT /api/me/ratings/character/{id}`. The `PUT` rules are checked before anything is written: `gender` and `role` are fixed choices, checked when the patch changes them (`""` is null), `display_name_field` is `en`/`cn`/`jp`/`alt`, at least one name survives the patch, and `photo_fallback_entry_id` follows the `PUT` rule — each a 422. `system_id`, `public_id`, `created_at` and `updated_at` are a 422; a key that is not a column is ignored — except `appearance` and `trait`, which replace their lists as on `PUT` (`null` is unchanged; anything but a list of strings is a 422). A `mal_link` in the body re-derives `mal_id`; `PATCH` never calls MAL. Returns the full `CharacterResponse`. |
| `POST`   | `/{system_id}/autofill` | Admin  | The detail page's **Autofill & update**, the Add page's after its save, and the second half of the Modify tab's **Save & Replace**: `mal_id` is derived from `mal_link`, the empty columns are filled from MAL's character record (a column that holds a value is never overwritten), and a null `display_name_field` becomes `cn` when `name_cn` is filled. **422**, with nothing fetched, when the character has no MAL link. A failed MAL fetch is not an error: the unchanged character comes back with 200 and the reason in `autofill_warnings`, empty when nothing failed. 404 if absent or hidden. Returns `CharacterAutofillResponse` (`CharacterResponse` plus `autofill_warnings: string[]`). |
| `DELETE` | `/{system_id}?castings=N` | Admin | Delete a character. Cascades its `character_casting` rows, and their voices with them, and its `character_tag` rows. `castings` is **required**: the count the confirmation dialog showed, and a mismatch is a **409** — the same guard shape as `DELETE /api/person?credits=N`. Its photo and its identities' go too: each attachment, and each downloaded file unless anything else uses it; an uploaded picture stays in the library. |
| `POST`   | `/{system_id}/merge`   | Admin  | Merge `source_id` into this character: repoints every casting, then deletes the loser. The loser's identities move to the survivor, after its own, with their cast rows. Castings are matched per identity: only where the survivor already holds a casting of the **same identity** on the same entry (a main row meeting a main row) is the loser's casting there dropped, its voices the survivor's casting lacks are appended to the survivor's, so no seiyuu is lost, and the survivor's casting fills its blank role, credited name, remark and photo from it. Every column the survivor leaves blank is then filled from the loser's, and one it holds is never overwritten; the picture (photo or logo) comes with its focus, a downloaded one renamed onto the survivor's own key (`app/services/domain/merge_fill.py`). The loser's notes - its Remark and Resources rows and every account's personal rows - move onto the survivor, after the survivor's own rows in each section. Each tag list ends as the union of both: the survivor's values in their order, then the loser's it lacked. This — not delete — is the fix for a duplicate, since deleting cascades the castings away. Body: `MergeRequest` (`{source_id}`). 400 if merging into self. |
| `POST`   | `/{system_id}/sync-from-cast` | `manage.catalog` | The character page's **Sync from cast**: one of this character's cast rows replaces the role and photo (with its focus) of the record it casts - the identity it names, else the character; an identity has no role - and its remark is **added** to that record's Remark list (a `remark` note row, written as the caller; `entity_remarks.add_remark`), never twice: a row with the same trimmed text already there is not added again. A value the row does not hold - no role, a blank remark, no photo of its own - leaves the record's alone. A photo that is a library image is attached as well as written to `photo_file`. Body: `{casting_id}`. Returns the `CharacterResponse`. 404 for a cast row that is not this character's or is on an entry the caller cannot see. |

**Response model:** `CharacterResponse` — the four name columns,
`display_name_field`, the resolved `display_name`, `gender`, `my_rating` (the
viewer's own),
`photo_file`, `photo_focus`, `photo_fallback_entry_id`, `role`, `first_mention`,
`first_appearance`, `first_encounter`, `mal_id`, `mal_link`, `anilist_link`, `system_id`, the tag
lists `appearance` and `trait` (`string[]`, in stored order, `[]` when none —
always present), `identities` (the character's other identities, below), and five
fields resolved **for the viewer** from the entries they may see
(`filter_visible_pairs`), none of them stored — the same reasoning as
`person.credit_count`:

- `casting_count` — how many visible entries the character is cast on.
- `display_photo_file` — the storage key to show: `photo_file`, else the
  chosen `photo_fallback_entry_id` entry's casting `photo_file`, else that
  entry's cover, else the newest visible casting `photo_file`, else the newest
  visible cast entry with a cover, else `null`
  ([systems/credits-and-tags.md](systems/credits-and-tags.md#photo-fallback)).
- `display_photo_focus` — the focal point stored beside whichever source
  `display_photo_file` came from: the character's `photo_focus`, the casting's
  `photo_focus`, or the entry's `cover_image_focus`. Never one source's focus
  on another source's picture.
- `media_types` — the hyphenated media types of those visible entries, sorted
  and distinct.
- `restricted` — `true` when one of `media_types` is a gated type.

`my_rating` and `photo_fallback_entry_id` follow the same rules as on
`PersonResponse`; `gender` is the wider character vocabulary, one of `男`,
`女`, `中性/無性`, `雙性混和`, `其他` or null (`GENDERS`, served as `gender`), and the list resolves every row in one pass. `role` is
what the character is overall — `Main`, `Core`, `Important Supporting`, `Supporting`, `Other` or null
(`CHARACTER_ROLES`, served as `character_role` by `/api/constants`); a write
outside it is a 422 and `""` is null. While it is null it is filled from the
character's castings: the highest-ranked casting `role` (`CHARACTER_ROLES`
order, Main first) is written on every cast `PUT` and by Calculate All. A set
role is never overwritten. Calculate All's cast sync also fills a casting's
empty role from it (see [systems/credits-and-tags.md](systems/credits-and-tags.md#a-cast-row-and-its-original)).

**Tags.** `appearance` and `trait` are lists of values from the
`system_option` categories `Character Appearance` and `Character Trait`
(`CHARACTER_TAG_FIELDS`), stored in `character_tag`. `POST`, `PUT` and `PATCH`
take either as `string[]`: values are trimmed, blanks dropped and duplicates
(by normalized name) folded onto the first; each resolves to an existing value
of its category by normalized name, and a value with none **creates** it —
the same `resolve_option` the entry tag fields use. The vocabularies are not
gated and not scoped, so every viewer sees the same values. The list reads
every character's tags in one query
([systems/credits-and-tags.md](systems/credits-and-tags.md#character-tags)).

**Firsts.** `first_mention`, `first_appearance` and `first_encounter` are free
text in whatever notation the work uses (`第1卷 第13章`, `1-13`, `S1 ep 8`),
null when unrecorded, and written by `POST`, `PUT` and `PATCH`.
`first_mention` is where the character is first talked about or named before
being seen; `first_appearance` where they are first shown at all, even a
glimpse with no real part; `first_encounter` where the main character first
actually faces them — meets, talks, fights — whether or not the name is known
by then. An identity carries its own three, never the character's.

**MAL.** `mal_link` is the character's `myanimelist.net/character/<id>` page;
`mal_id` is derived from it on every `POST`, `PUT` and `PATCH` that carries
one (`apply_extract_mal_id_character`), and is what the MAL cast import matches
a character on. It is indexed but not unique: a duplicate is fixed by `merge`.
No save fetches; `POST /{system_id}/autofill` fills a character with a
`mal_id` from Tenrai's
`GET /characters/{id}/full`, **fill-only**: a blank `name_en` (MAL's name in
western order), a blank `name_jp` (`name_kanji`, with its spaces removed), a blank `name_alt` (the
nicknames, comma-joined) and the photo when `cover_needs_download` says so.
There is no name-collision check, unlike a person: character names are not
unique. A Tenrai failure is reported in `autofill_warnings`, not raised.
The bulk equivalent is `POST /api/data-control/fill/character`; the field
mapping is in
[external-sources/tenrai.md](external-sources/tenrai.md#mapping-for-character--map_tenrai_to_character_data).

**`identities`** — `IdentityResponse[]` in `position` order, `[]` when the
character has none, always present; the character itself is the main identity
and is not repeated. Each carries the identity's own `system_id`, `character_id`,
`public_id` (what the identity page's URL carries), four names,
`display_name_field`, resolved `display_name`, `gender` (raw, null
when it inherits), `display_gender` (the identity's, else the character's),
its own `first_mention` / `first_appearance` / `first_encounter`
(null when unset — never the character's), `photo_file` / `photo_focus`, `display_photo_file` /
`display_photo_focus` (the identity's own photo with its focus, else the
character's displayed ones) and `position`. This is how the public reads
identities: the library builds its identity cards from the one list response.
`GET /api/character/?name=` matches characters only.

A character is a shared record
([authorization.md](authorization.md#shared-records)) whose connections are
its castings: one cast only on label-hidden entries is absent from the list
and answers 404 on `/{system_id}`, `/entries`, `PUT`, `DELETE` and `merge`.

---

## Character Identity — `/api/character-identity`

A character's other identities — an alter ego, a disguise, a civilian name. The
`character` row is the main identity; these rows are the rest
([data-model.md](data-model.md#character_identity)). Two reads are
**public** — one identity and the entries it is cast on, for the identity's
own page (`/identity/<public_id>/<slug>`), behind `view.character`; both take the identity's
`public_id` or its UUID, and answer 404 "Identity not found." when the
identity is absent or its character is hidden from the caller. Listing and
every write are admin-only (`require_manage_catalog`) and serve the admin tabs
and the cast editor's Identity box. Every identity also reaches the public
nested in its character, through `GET /api/character`. There is no `PATCH`.

| Method   | Path             | Auth             | Description |
| -------- | ---------------- | ---------------- | ----------- |
| `GET`    | `/`              | `manage.catalog` | List identities, ordered by their character's `display_name` then `position`. `?character_id=` keeps one character's; `?name=` is a case-insensitive substring match on any of the four name columns. Only identities of characters the caller can see. |
| `GET`    | `/{ref}`         | `view.character`           | One identity, by `public_id` or UUID. Returns `IdentityDetailResponse`. 404 "Identity not found." when absent, or when its character is hidden from the caller. |
| `GET`    | `/{ref}/entries` | `view.character`           | The entries this identity is cast on: the cast rows naming it, none of its character's main-identity rows. The same shape and visibility rule as `GET /api/character/{system_id}/entries` (`casting_entry_groups`, `app/services/domain/casting_entries.py`). 404 as above. |
| `POST`   | `/`              | `manage.catalog` | Create an identity under an existing character. Body: `IdentityCreate` — the identity's fields (names, `display_name_field`, `gender`, `first_mention`, `first_appearance`, `first_encounter`, `photo_file`, `photo_focus`) plus a **required** `character_id`. A plain create (no find-or-create); `position` is the character's highest plus one. 404 "Character not found." for an unknown or hidden `character_id`; 422 with no name, an unknown `display_name_field` or an unknown `gender`. A null `display_name_field` becomes `cn` when `name_cn` is filled, as on a character. |
| `PUT`    | `/{system_id}`   | `manage.catalog` | Replace the identity's fields. Body: `IdentityUpdate`; a null `position` keeps the current one, and a `character_id` in the body is ignored — an identity never changes character. 404 and 422 as above. A null `display_name_field` becomes `cn` when `name_cn` is filled, as on `POST`. |
| `DELETE` | `/{system_id}?castings=N` | `manage.catalog` | Delete an identity. Its cast rows are **folded into the main identity**, not deleted: where the character's main identity has no row in that entry the row's `identity_id` becomes null and it keeps its role, photo, credited name, remark and seiyuu; where it has one, the identity's row is absorbed into it (its blanks filled from the identity's, the seiyuu it lacked appended) and deleted. `castings` is **required**: the cast-row count the confirmation showed, and a mismatch is **409**. Its photo goes too: the attachment, and the downloaded file unless anything else uses it; an uploaded photo stays in the library. Returns `{status, castings_folded}`. |

**Response models:** `IdentityDetailResponse`, the public `GET /{ref}` —
`IdentityResponse` (above) plus `character_public_id` and
`character_display_name`, enough to name and link the character, and
`my_rating`, the **caller's own** rating of the identity (null for a guest);
its
`display_photo_file` falls back to the character's photo as resolved **for the
caller**. `IdentityAdminResponse`, the list and every write — `IdentityResponse`
plus `character_display_name`, `character_public_id`, `my_rating` (the
caller's own, as on the detail) and `casting_count`, the number of cast rows a
delete would fold: the count `DELETE` checks `?castings=` against. The rating
is written through `PUT /api/me/ratings/identity/{id}`, never through `POST`
or `PUT` here. The identities nested in a character carry no rating.

The check that an identity belongs to the character it is cast under lives in
the casting payload's validation (see [Casting](#casting--apicasting)).

---

## Casting — `/api/casting`

Read and wholesale-replace one media entry's cast (`character_casting` rows,
each with its `character_casting_voice` rows). Shaped after `/api/credits`,
but deliberately **not** folded into it: a credits payload is
`Dict[str, List[str]]`, bare names keyed by role, while a cast row names a
character, a list of seiyuu each with a remark, a role, a display position, a
photo and a remark — forcing that shape into `/api/credits` would break the
simpler contract for every other role, and it would pull character casting
into a role vocabulary (`credit_roles_for`) that only some media types have.
The castable types are `CASTING_MEDIA_TYPES`: anime, anime-movie, manga, book,
h-comic, hentai and game; voices are refused (422) on any but anime,
anime-movie, hentai and game (`VOICED_MEDIA_TYPES`). H-game is not cast.

| Method | Path                       | Auth   | Description                                                                    |
| ------ | -------------------------- | ------ | ------------------------------------------------------------------------------- |
| `GET`  | `/sources?franchise_id=&exclude=` | `manage.catalog` | What the cast editor can import a cast from: `{sources: [{media_type, entry_id, public_id, display_name, cast_count}]}`, every entry of `franchise_id`, of any castable type, that has at least one casting and that the caller can see (`filter_visible_pairs`), newest-created first. `exclude` leaves out the entry being edited. Keyed on the franchise rather than an entry because the Add form has a franchise before its entry exists. |
| `POST` | `/mal` | `manage.catalog` | Builds a cast from MyAnimeList, for the cast editor to append. **Writes nothing.** Body: `{media_type, mal_link, character_ids, main_only}`, where `mal_link` is the entry's own MAL page: `/anime/<id>` for anime, anime-movie and hentai (Tenrai `GET /anime/{id}/characters`), `/manga/<id>` for manga, book and h-comic (`GET /manga/{id}/characters`). A game is a **422**: it is a cast type with voices, but MAL has no game records. Returns `{cast, new_characters, new_people, warnings}`: `cast` rows have the shape of `GET /{media_type}/{entry_id}` rows (no casting photo, credited name or remark), in MAL's order. `character_ids` (optional, default `[]`) is every character the editor's form holds. `main_only` (optional, default `false`) keeps only the characters MAL calls Main. A character is matched by `character.mal_id` among the characters the caller can see, never by name across the database; failing that, by name (`normalize_name`, any name column, either name order) among the visible `character_ids` characters that have no `mal_id` - exactly one match is reused, two or more drop the row with a `warnings` entry. Any other character comes back as a row with `character_id: null` and `new_character: {key: "mal:<id>", name_en, mal_id, mal_link, photo_url}`, counted in `new_characters`. Only Japanese voice actors are taken: one matched by `person.mal_id`, then by name, who already holds the `seiyuu` role for `media_type` is that person; any other comes back as a voice with `person_id: null` and `new_person: {name, mal_id, mal_link}`, counted in `new_people`. A name that matches more than one person is a `warnings` entry and is skipped. A matched seiyuu rated above the caller's access mode is left out of `cast`. Manga, book and h-comic rows carry no voices. The marked characters and people are created by the cast's save, not here. 422 for an unknown `media_type` or a link of the wrong kind; 502 when Tenrai answers with no cast. Keyed on the link rather than an entry, like `/sources`, so Add can use it. See [systems/credits-and-tags.md](systems/credits-and-tags.md). |
| `GET`  | `/{media_type}/{entry_id}` | Public | The entry's cast, ordered by `position`. A voice by a person rated above the viewer's access mode ([content rating](#content-rating)) is left out; its row stays. 400 for an unknown `media_type`; missing **or hidden** entry → 404 (`entry_visible`), exactly as `/api/credits` behaves. |
| `POST` | `/originals` | `manage.catalog` | What each cast row would sync to, for the cast editor's **Sync from original** buttons. Body: `{media_type, entry_id?, rows: [{character_id, identity_id?}]}`; returns `{originals: [{character_id, identity_id, role, voices: [{person_id, person_public_id, person_name, remark}], fallback_photo_file, fallback_photo_focus}]}` in the rows' order. A row's original is the identity it names, else the character: `role` is the character's (an identity has none), and the fallback pair is the picture the synced row - its own photo cleared - falls back to (the identity's, else the character's), for the editor to show, never to save. There is no row-level `remark`: a remark travels from cast row to original only, never back. `voices` are the voice list used most often across the same character and identity's cast rows on **other** entries the caller can see (`filter_visible_pairs`), ties to the oldest row, less any seiyuu rated above the caller's access mode; `entry_id` is left out so the entry being edited never votes, and a non-voiced `media_type` gets `[]`. Read-only - the editor's `PUT` saves. 422 for a `media_type` outside the casting types. |
| `PUT`  | `/{media_type}/{entry_id}` | Admin  | Replaces the whole cast in the submitted order. A stored voice by a person rated above the editor's access mode is kept on the row for the same character and identity, at its stored voice position; a row the editor removes takes its voices with it. Body: `{cast: [{character_id, identity_id?, voices?: [{person_id, remark?}], role?, position?, photo_file?, photo_focus?, credited_name?, remark?}]}`. `voices` are the row's seiyuu in display order (default `[]`); a voice `remark` says which voice it is (`child`, `ep 13-`). `photo_focus` is the cast photo's focal point (`"X% Y%"`, optionally zoomed (`"X% Y% 1.5"`) or fitted (`"X% Y% fit"`), 422 otherwise, `""` stored as null). `position` defaults to list index when omitted. `role` is optional: null, `""` and whitespace all store no role. `credited_name` (the name the character goes by in this entry) is trimmed, and null, `""` and whitespace store none. Every character in the cast whose own `role` is null then takes the highest-ranked role its castings carry (see `character.role` above). Rejects (422), in Python, voices on a media type outside `anime`/`anime-movie`/`hentai`, the same `person_id` twice within one row's voices, an unknown `character_id` or `person_id`, an unknown `identity_id`, an `identity_id` that belongs to another character, the same `(character_id, identity_id)` twice in one payload, or a non-blank `role` outside `CHARACTER_ROLES` — before a row ever reaches `ck_casting_voice_scope` or `uq_casting_voice` in the database. Nothing is created before the save (P2): a row may name `new_character` (`{key?, name_en?, name_cn?, name_jp?, name_alt?, display_name_field?, gender?, remark?, mal_id?, mal_link?, photo_url?}` - rows sharing a `key` share the one character) instead of `character_id`, `new_identity` (its names, or `same_as_character: true`) instead of `identity_id`, and a voice may name `new_person` (`{name, mal_id?, mal_link?}`) instead of `person_id`. The save creates them first: a new character's `mal_id` is derived from its link and a MAL portrait is fetched after the response; a new seiyuu is the person already answering to the name, else a new one, and takes the `seiyuu` role for `media_type`. A media entry's Add and Modify carry the same `cast` in their own request. |

`identity_id` is null for the character's main identity. The main identity
and each of the character's other identities may each have one row in an entry,
so one character may appear several times in a cast, each row with its own
role, photo, credited name, remark and seiyuu.

A character may have several seiyuu in one entry, and one seiyuu may voice
several characters: that is one `person_id` in several rows' `voices`, which
is allowed.

Each cast row in the response carries `character_name` (resolved
`display_name`) and `identity_id` / `identity_name` / `identity_public_id`
(null for the main identity; the last is what the cast slip links the
identity's page by) alongside the raw ids, `voices` — `[{person_id,
person_public_id, person_name, remark}]` in voice order, empty on an unvoiced
row or type — and three photo pairs. `photo_file` / `photo_focus` are the
row's **own** values, null when it has none: that is what the cast editor loads
and sends back, so a save never freezes a resolved picture into the row.
`display_photo_file` / `display_photo_focus` are the resolved pair readers
show — the casting's own value if set, otherwise the row's identity's
`photo_file` when it names an identity with one, otherwise the character's
canonical `photo_file` — so every reader gets the same answer without
repeating the fallback. The focus is the focus of whichever photo won.
`credited_name` is the name the character goes by in this entry, null when
the entry gives it none; the cast slip shows it as the row's name, with
`identity_name` (else `character_name`) beneath it.
`fallback_photo_file` / `fallback_photo_focus` are what the row shows when it
has no photo of its own - the identity's, else the character's - whether or
not it has one: the cast editor draws it, dimmed, in an empty photo cell. Both
read-only pairs are dropped on the way back in.

---

## Announcements — `/api/announcements`

Dashboard "Announcement & Notes" board. Each note is one `system_configs` row keyed
`announcement:<title>`, with the note body as `config_value` — no dedicated table.

| Method   | Path | Auth   | Description                                                                                     |
| -------- | ---- | ------ | ----------------------------------------------------------------------------------------------- |
| `GET`    | `/`  | Public | List all announcements in creation order (`system_configs.id`).                                 |
| `POST`   | `/`  | `manage.announcements` | Add a note. Body: `AnnouncementCreate` (`{title, body}`). 409 if the title exists.               |
| `PUT`    | `/`  | `manage.announcements` | Update / rename. Body: `AnnouncementUpdate` (`{original_title, title, body}`). 404 / 409.        |
| `DELETE` | `/`  | `manage.announcements` | Delete by `?title=` query param. 404 if missing.                                                 |

**Response model:** `AnnouncementResponse` (`{title, body}`)

The writes ask `manage.announcements`, held by the `admin` and `super` roles,
rather than `manage.catalog`.

Titles travel in the body or query string, never the path — free-text titles may contain `/`.
Empty titles/bodies and titles over 120 chars are rejected with 400.

---

## Form Defaults — `/api/form-defaults`

Backs the admin **Form Defaults** page (`/defaults`). Per media type it stores the
initial value of each Add-form field and which fields auto-fill copies. Like
announcements, it reuses `system_configs` — one row per media type, keyed
`form_defaults:<media_type>`, with a JSON blob as `config_value`. No dedicated table.

`media_type` is one of the form tabs — the twelve media slugs (`anime`, `anime-movie`,
`movie`, `tv-show`, `cartoon`, `manga`, `book`, `comic`, `game`, `h-comic`, `h-game`, `hentai`), the grouping tiers
(`collection`, `franchise`, `series`) and the entities (`studio`, `publisher`, `person`,
`character`); anything else is 400. These are the keys of `FORM_TABS` in
`frontend/src/config/adminTabs.js`, whose three gated tabs are offered only to a session
that can see their type. The media slugs are each registered type's `owner_type` in
`app/registry.py`; only the seven group and entity keys are written out in the router.

| Method   | Path            | Auth  | Description                                                                     |
| -------- | --------------- | ----- | ------------------------------------------------------------------------------- |
| `GET`    | `/`             | Admin | All configured types, keyed by media type. Unconfigured types are omitted.       |
| `GET`    | `/{media_type}` | Admin | One type. Unconfigured returns **200 with an empty payload**, never 404.         |
| `PUT`    | `/{media_type}` | Admin | Full-replacement upsert. Body: `FormDefaultsPayload`.                            |
| `DELETE` | `/{media_type}` | Admin | Reset to built-in values (deletes the row). Idempotent — missing row still 200.  |

**Response model:** `FormDefaultsResponse` (`FormDefaultsPayload` + `media_type`)

**Payload shape:**

```json
{
  "version": 1,
  "defaults": { "watching_status": "Plan to Watch", "ep_total": "12" },
  "autofill": ["anime_name_en", "franchise_id", "studio"],
  "restricted_prefill": { "all": ["Gimy"] }
}
```

- `defaults` is **sparse** — only fields the admin overrode. An absent key means "use the
  frontend's built-in factory value", which is what makes per-field revert a key deletion.
- `autofill` is **null-or-complete**. `null`/omitted → use the built-in field set; `[]`
  genuinely means "copy nothing". The two are not interchangeable.
- `restricted_prefill` picks which of the type's restricted source names a new entry
  starts with, per variant: `all`, or on `h-comic` its regions `JP` and `KR`. `null`, or a
  variant absent from the map, means that variant's built-in prefill; `[]` prefills
  nothing. The names are fixed in `frontend/src/lib/restrictedSources.js`, not here.
- Values mirror **frontend form-state** types, not DB column types — numbers are stored as
  strings, checkboxes as booleans.
- **Repeater fields** (`sources` on every media type, `copies` on game) store their rows:
  a list of flat objects, exactly the form state `SourcesEditor` / `GameCopiesEditor`
  produce. A stored row is a template — the frontend strips any `system_id` off it on read
  so a defaulted row inserts rather than updating the row that id belongs to.

```json
{ "defaults": { "copies": [{ "storefront": "Steam", "ownership": "Owned" }] } }
```

**Validation.** Shape and size only: scalar values limited to string/number/bool/null;
a list value must be **uniform** — every item a string (multi-select) or every item a flat
object (repeater row) whose own values are scalars, no mixing and no nesting — and hold
≤50 items; ≤200 keys, keys matching `^[a-z0-9_]+$` and ≤64 chars, serialized JSON ≤32 KB.
`restricted_prefill` holds ≤10 variants, keys matching `^[A-Za-z0-9_]+$`, each a list of
≤50 strings of ≤100 characters. The router
deliberately does **not** mirror the ~280 form field names — that list lives in
`frontend/src/config/formFactories.js`, and duplicating it in Python would guarantee drift.
The frontend's `resolveDefaults()` drops stored keys it no longer recognizes on read.

Unlike announcements, reads are admin-only: there is no guest surface for form config.
A row whose JSON fails to parse is logged and treated as unconfigured, never a 500.

---

## Random Picker Defaults — `/api/random-picker-defaults`

The filters each Random Picker mode opens with, edited on the admin **Picker
Defaults** page (`/random-defaults`) and read by the picker (`/random`). One
`system_configs` row per mode, keyed `random_picker_defaults:<mode>`, JSON in
`config_value`; `app/routers/random_picker_defaults.py`.

`mode` is `franchise` (the mode that draws a franchise) or one of the twelve media slugs; anything else, `all` included, is 400 - there is no mode over every type. A gated
type's mode (`h-comic`, `h-game`, `hentai`) answers **404** on every verb to a
session that may not see the type, so the endpoint does not say it exists.

| Method   | Path      | Auth           | Description                                                           |
| -------- | --------- | -------------- | --------------------------------------------------------------------- |
| `GET`    | `/{mode}` | `view.random_picker` | One mode. Unconfigured returns **200 with `filters: {}`, `weighted: true`**, never 404. |
| `PUT`    | `/{mode}` | manage.catalog | Full-replacement upsert. Body: `RandomPickerDefaultsPayload`.          |
| `DELETE` | `/{mode}` | manage.catalog | Delete the row, so the mode opens with no filters, weighted. Idempotent. |

**Response model:** `RandomPickerDefaultsResponse` (`RandomPickerDefaultsPayload` + `mode`)

```json
{ "mode": "anime", "version": 1, "filters": { "airingType": ["TV", "OVA"], "airingStatus": ["Airing"] }, "weighted": true }
```

- `filters` is **sparse**: a filter absent from the map opens empty. Keys are the
  frontend's FilterDef keys (camelCase); a value is the chips switched on, or `true`
  for a toggle.
- `weighted` says whether the mode draws by the weights in
  `frontend/src/lib/pickerWeights.js` or evenly. It defaults to `true`, so a
  row that never saved it reads as weighted.
- Reads are open because the picker is: every viewer opens on the same defaults.
- **Validation** is shape and size only: ≤50 keys matching `^[A-Za-z0-9_]{1,64}$`,
  each value a boolean or a list of ≤100 strings of ≤100 characters, serialized
  JSON ≤32 KB. The key and chip vocabularies live in
  `frontend/src/lib/randomPicker.js`, whose `resolveDefaultFilters()` drops a key
  or fixed-option chip it no longer has on read.
- A row whose JSON fails to parse is logged and read as no filters, never a 500.

---

## Data Completeness — `/api/completeness`

`app/routers/completeness.py`. One media entry's data completeness tier and
its Does not exist marks; the field tables and the rules are
[R3](business-logic/R03-data-completeness.md).
Every route needs `manage.catalog` (401 otherwise). `{media_type}` is the
hyphenated owner type (`anime-movie`, `tv-show`, `h-comic`); any other is
**400**. A media entry that does not exist, or whose gated type the caller's
access mode cannot see, is **404** `Media entry not found.`

| Method | Path | Body | Returns |
|---|---|---|---|
| `GET` | `/{media_type}/{entry_id}` | — | The stored media entry's answer (below). |
| `POST` | `/{media_type}/{entry_id}/preview` | `{values: {key: value}, marks: [key]}` | The answer for the media entry as the edit form would save it: each key of `values` the type's table or its conditions read replaces the stored value, any other key is ignored, and a key left out keeps the stored value. `marks` is the form's whole set of marks. Saves nothing. A mark outside the table is **422**. |
| `PUT` | `/{media_type}/{entry_id}/marks` | `{fields: [key]}` | Replaces the media entry's marks with `fields` - a field left out is unmarked - and returns the new answer. A field already holding a value is dropped rather than marked - a date short of a day is not a value, so its mark stands; a field outside the type's table is **422** and nothing is written. An empty set stores `NULL`. |

The answer:

| Key | Value |
|---|---|
| `media_type` | The owner type. |
| `tier` | `Complete`, `Temporarily complete`, `Sufficient`, `Minimum` or `Incomplete`. |
| `tiers` | Every tier, top down. |
| `missing` | `{tier: [key]}`: per tier, the fields it still needs. `Temporarily complete` is present only on an on-going Manga, Book or Comic; `Incomplete` never is. |
| `marks` | The marked keys, sorted. |
| `fields` | The type's table in order: `{key, label, tiers, condition, applies, filled, lacks_day, marked}`. `condition` is the "Only when" text or `null`; `applies` whether this media entry meets it; `filled` whether the field holds a value, a mark aside - a date short of a day (`2020`, `2020-05`) is not one; `lacks_day` whether it is such a date. |
| `condition_fields` | The keys the conditions and Temporarily complete read (`airing_type`, `region`, `type`, `game_type`, `serialization_status`), which `preview` also takes in `values`. |

---

## Note Section Marks — `/api/note-section-marks`

`app/routers/note_section_marks.py`. A game's or h-game's note sections
marked Not needed, which the detail page leaves out for every viewer
([systems/notes.md](systems/notes.md#not-needed-sections)). The marks are read
from the entry's own response (`note_section_marks` on `GET /api/game/{id}`
and `/api/h-game/{id}`); these routes are how the Modify page writes them, and
nothing else does - an entry `PATCH` carrying `note_section_marks` ignores it.
Every route needs `manage.catalog` (401 / 403 otherwise). `{media_type}` is
`game` or `h-game`; any other is **400**. A media entry that does not exist,
or an h-game the caller's access mode cannot see, is **404** `Media entry not
found.`

| Method | Path | Body | Returns |
|---|---|---|---|
| `PUT` | `/{media_type}/{entry_id}` | `{sections: [key]}` | Replaces the game's marks with `sections` - a section left out is unmarked - whether or not a section holds rows. A key that is not one of the sections the type's detail page shows (`sections_for` less the `hidden` ones, `app/utils/note_sections.py`) is **422**, naming it. `{note_section_marks}`: the stored value, `{key: "not_needed"}`, or `null` for none. |
| `POST` | `/{media_type}/{entry_id}/mark-empty` | — | Marks every section that holds no rows - no catalogue row, no account's personal row, and for Quotes and Memes no quote or meme of the game - beside the marks already there. `{note_section_marks, marked}`, `marked` the sections it newly marked, in display order. |

---

## Data Control — `/api/data-control`

Every route needs `manage.pipelines` ([below](#every-route-on-apidata-control-and-apisystem-needs-one-thing)).

The per-type Fill / Replace routes are **generated** from `PIPELINES` (`app/services/pipelines/specs.py`) by `_register_fill_route` and `_register_replace_routes` in `app/routers/data_control.py`, so a new media type gets its routes by adding a spec, not a handler. Each spec yields `POST /fill/{key}` and `POST /replace/{key}/{entry_id}` always, and `POST /replace/{key}` (bulk) only when the spec has a `replace_select` — every type except comic.

**One pipeline lock.** A Fill or bulk Replace of one type, `/fill/all`, `/replace/all`, `/calculate/all` and `/calculate/review` share one PostgreSQL advisory lock (`claim_pipeline` in `app/services/pipelines/worker.py`), across every tab, account and process. Each is **409** before anything starts while another of them, a Pull or a Backup runs - `A Fill, Replace or Calculate is already running. …`, `A pull is running. Run this once it has finished.` or `A backup is running. Run this once it has finished.` - and a refused run writes nothing and logs no row. Two started at the same moment may both be refused. A single-entry Replace (`/replace/{key}/{entry_id}`, Autofill) takes no lock. A Backup and a Pull are refused by this lock too (below), except the Backup that ends Fill All / Replace All, which is part of that run.

**Calculate All after a Fill or Replace.** A Fill or bulk Replace of one type whose row is Success or Partial - a Replace with nothing linked included - ends with Calculate All, trigger `Auto`, on a worker of its own that inherits the run's lock and releases it when it ends. After the run's `success` (or `info`) event the stream sends `{status: "calculating"}`, then `{status: "calculated", message}` or `{status: "calculate_error", message}`. The worker never waits on the stream: a dropped connection (Force Stop, leaving the page) stops only the events.

### Clean — find and delete rows the sheet has forgotten

Pull only inserts and updates, so an entry deleted on one machine survives every
Pull on the other. Clean is the reviewed diff-and-delete that fixes that.
Full behaviour: [data-actions.md](data-actions.md) section 8.

| Method | Path | Description |
| ------ | ---- | ----------- |
| `GET` | `/clean/scan` | Every local row the sheet no longer mentions, grouped by tab, each with its blast radius, timestamps and `public_id`. Read-only; writes no log row. Returns `last_backup_at` so the caller can tell a genuine orphan from a row created since the last Backup. A media entry of a gated type the caller cannot see is left out, and so is an anomaly naming one; `/clean/apply` re-scans unfiltered. A media entry's `blast_radius.deleted` counts `credits`, `tags`, `sources`, `content_labels`, `notes`, `memes`, `needs_work`, `order_steps`, `plan_rows`, `list_rows`, `relations`, `game_copies`, `book_units`, `ratings`, `cast_rows`, `image_attachments` and `cover_file` (1 when its cover file leaves the disk); `blast_radius.detached` counts `quotes`. **503** if any in-scope tab is unreadable, or has no data rows while its local table holds rows — a partial read is indistinguishable from "everything is orphaned". An empty tab over an empty local table is skipped. |
| `POST` | `/clean/apply` | Body `{"items": [{"tab", "system_id"}, ...]}`. Re-runs the scan and deletes only the named ids that are **still** candidates; the rest come back in `skipped` with a reason. Returns `{deleted, per_tab, skipped}`. **503** as above, in which case nothing is deleted. **409**, deleting nothing, while a Pull or a Backup runs; a Fill, Replace or Calculate does not refuse it. |

Both inherit the router's single gate, `manage.pipelines`. Clean is the one
route on the router where the access mode matters: the
scan report names every orphan in the database, including entries a narrow mode
conceals, and apply deletes by `system_id`. Both are reachable from any mode —
see [authorization.md](authorization.md) for why that is accepted.

### Fill

| Method | Path                | Description                                                                  |
| ------ | ------------------- | ---------------------------------------------------------------------------- |
| `POST` | `/fill/anime`       | Fill missing metadata for all anime from Tenrai. Streams SSE progress.        |
| `POST` | `/fill/anime-movie` | Fill missing metadata for all anime movies from Tenrai. Streams SSE progress. |
| `POST` | `/fill/movie`       | Fill missing metadata for every movie with an IMDb id and an empty fillable column, from TMDB (only while a TMDB column is empty) and OMDb (only while the rating is empty); the rating is fill-only. Streams SSE progress. |
| `POST` | `/fill/tv-show`     | As `/fill/movie`, for TV shows; a Special routed by TMDB's Find. Streams SSE progress. |
| `POST` | `/fill/cartoon`     | As `/fill/movie`, for cartoons of every airing type; a Special routed by TMDB's Find. Streams SSE progress. |
| `POST` | `/fill/manga`       | Fill missing metadata for all manga from Tenrai. Streams SSE progress.        |
| `POST` | `/fill/book`        | Fill missing metadata for all books from Tenrai, or from Open Library for a book with no MAL link. Streams SSE progress. |
| `POST` | `/fill/comic`       | Fill missing volume label, release year, issue total, credits and cover for every comic with a `comicvine_id` and a blank column, from Comic Vine; stops when the hourly budget is spent and reports how many were left. Then options extraction. Not part of Fill All. Streams SSE progress. |
| `POST` | `/fill/game`        | Fill every game with an IGDB or Steam reference and something missing: the IGDB id from a public link's slug, IGDB (columns, credits, tags), Steam (prices, Metacritic score, progress), then the cover from IGDB, Steam's library capsule or Steam's header image, each only while it is empty. All fill-only. Streams SSE progress. |
| `POST` | `/fill/h-comic`     | Fill `serialization_status`, `release_date`, `end_date`, the cover and - on a finished (`完結`) KR entry - `ch_total` from Tenrai's manga record, for every h-comic with a MAL id that is missing one of them. All fill-only, 1 s between entries; then `run_sync_h_comic` (region clears over the whole table) and `run_sync_gated_labels`. Streams SSE progress. Part of Fill All. |
| `POST` | `/fill/h-game`      | Game's Fill on the h-game table, with DLsite first: DLsite (release date, studio, cover), the IGDB id from a public link's slug, IGDB (columns and the `studio` credit; no tag - the genre and theme are hand-entered), Steam (prices, achievements; the earned count only where empty), then `run_sync_game` and `run_sync_gated_labels`. Streams SSE progress. Part of Fill All. |
| `POST` | `/fill/hentai`      | Fill `airing_status`, `release_date`, `ep_total` and the cover (plus the Official site / Twitter reference rows) from Tenrai for every hentai with a MAL id that is missing one of the four, fill-only, 1 s between entries; then `run_sync_hentai` (system options) and `run_sync_gated_labels`. Streams SSE progress. Part of Fill All. |
| `POST` | `/fill/studio`      | Fill missing logo, MAL link, founding date, Japanese name and website for every studio that has a MAL id, from Tenrai's producers endpoint, then what is still missing - logo, IGDB link, founding date, website, countries - for every studio with an IGDB id or page link, from IGDB's company record. Fill-only; there is no `/replace/studio`. Streams SSE progress. |
| `POST` | `/fill/publisher`   | Fill missing logo, IGDB link, founding date, website and country for every publisher with an IGDB id or page link, from IGDB's company record. Fill-only; there is no `/replace/publisher`. Part of Fill All, right after studio. Streams SSE progress. |
| `POST` | `/fill/person-mal`  | Fill missing photo, MAL link, English, Japanese and alternate names for every person that has a MAL id, whatever their role, from Tenrai's people endpoint. Fill-only; there is no `/replace/person-mal`. Part of Fill All, before `person-tmdb`. Streams SSE progress. |
| `POST` | `/fill/person-tmdb` | Fill a missing English name, photo and gender (male or female only) for every person that has an IMDb id, from TMDB's person record found through `/find`. Fill-only, and run after `person-mal` in Fill All, so it fills only what MAL left blank; there is no `/replace/person-tmdb`. Streams SSE progress. |
| `POST` | `/fill/character`   | Fill missing photo, MAL link, English, Japanese and alternate names for every character that has a MAL id, from Tenrai's characters endpoint. Identities have no MAL link and are not filled. Fill-only; there is no `/replace/character`. Part of Fill All. Streams SSE progress. |
| `POST` | `/fill/all`         | Fill every type, then Calculate All (trigger `Auto`, its own run) and Backup, unless a type crashed; a failed Calculate fails the run and skips the Backup. Streams SSE progress. |

### Replace

| Method | Path                                    | Description                                                                          |
| ------ | --------------------------------------- | ------------------------------------------------------------------------------------ |
| `POST` | `/replace/anime`                        | Replace (overwrite) metadata for all anime that have a MAL ID. Streams SSE progress. |
| `POST` | `/replace/anime/{entry_id}`             | Replace metadata for a single anime entry by UUID. Returns JSON.                     |
| `POST` | `/replace/anime-movie`                  | Replace metadata for all anime movies that have a MAL ID. Streams SSE progress.      |
| `POST` | `/replace/anime-movie/{entry_id}` | Replace metadata for a single anime movie entry by UUID. Returns JSON.               |
| `POST` | `/replace/movie`                        | Replace for every movie with an `imdb_id` or `imdb_link`, the stalest `ratings_refreshed_at` first and never-refreshed ones before all: TMDB every time (its columns fill-only), OMDb every time within its daily quota (the IMDb rating overwritten when OMDb has one). Entries the spent quota left unrated are not failed; the final message counts them. Streams SSE progress. |
| `POST` | `/replace/movie/{entry_id}`             | The same for one movie - the Autofill button, the Add save, Save & Replace - except that each source is asked only while it has an empty column to fill; then the Movie Sync. Every type's single-entry Replace ends in its Sync, and a Sync that fails after the save keeps the fetched values and answers a warning naming it (`Sync: Movie failed: ...`), not an error. Returns JSON. |
| `POST` | `/replace/tv-show`                      | As `/replace/movie`, for every TV show with an IMDb id or link; a Special routed by TMDB's Find. Streams SSE progress. |
| `POST` | `/replace/tv-show/{entry_id}`         | As `/replace/movie/{entry_id}`, for one TV show, ending in the TV Show Sync. Returns JSON. |
| `POST` | `/replace/cartoon`                      | As `/replace/movie`, for every cartoon with an IMDb id or link, of any airing type; a Special (or any type other than TV and Movie) routed by TMDB's Find. Streams SSE progress. |
| `POST` | `/replace/cartoon/{entry_id}`         | As `/replace/movie/{entry_id}`, for one cartoon of any airing type. Returns JSON. |
| `POST` | `/replace/manga`                        | Replace metadata for all manga that have a MAL ID. Streams SSE progress.             |
| `POST` | `/replace/manga/{entry_id}`             | Replace metadata for a single manga entry by UUID. Returns JSON.                     |
| `POST` | `/replace/book`                         | Replace metadata for all books with a MAL id or link (from Tenrai and AniList) or, with no MAL link, an Open Library id or link (from Open Library, fill-only). Streams SSE progress. |
| `POST` | `/replace/book/{entry_id}`              | Replace metadata for a single book entry by UUID, routed as the bulk Replace. Returns JSON. |
| `POST` | `/replace/game`                         | Replace for every game with a `steam_appid`, `steam_link`, `igdb_id` or `igdb_link`: the IGDB id from a public link's slug, IGDB (fill-only), then Steam (overwrites the Metacritic score and the two progress columns; the list prices are fill-only). Stops cleanly when the Steam storefront budget is spent. Streams SSE progress. Part of Replace All. |
| `POST` | `/replace/game/{entry_id}`              | The same for one game — the detail page's Autofill button, the Add save, Save & Replace — then `run_sync_game`. When the Steam storefront window has no room for the game's four requests (one per region, plus the header-image fallback), Steam is skipped rather than waited for, and the answer is a warning (`Steam: storefront limit reached; try again later`). Returns JSON. |
| `POST` | `/replace/comic/{entry_id}`             | The detail page's Autofill button: one Comic Vine volume fetch for a comic with a `comicvine_id`, fill-only (`autofill_comic_from_comicvine`, as Fill Comic), then `run_sync_comic`. When the hourly Comic Vine budget is spent it sends nothing, rather than blocking for the hour, leaves the entry as saved and answers 200 with a warning. Returns JSON. |
| `POST` | `/replace/h-comic`                      | Replace for every h-comic with a `mal_id` or `mal_link`: the same Tenrai fields as Fill, still fill-only, so it completes what is blank and overwrites nothing. Streams SSE progress. Part of Replace All. |
| `POST` | `/replace/h-comic/{entry_id}`           | The same for one h-comic — the detail page's Autofill button — then the H-Comic Sync (`run_sync_h_comic`). Returns JSON. |
| `POST` | `/replace/h-game`                       | Game's Replace for every h-game with a `steam_appid`, `steam_link`, `igdb_id`, `igdb_link`, `dlsite_link_jp` or `dlsite_link_tw`: DLsite (fill-only), the IGDB slug lookup, IGDB (fill-only), then Steam, as for game. Streams SSE progress. Part of Replace All. |
| `POST` | `/replace/h-game/{entry_id}`            | The same for one h-game — the detail page's Autofill button, the Add save, Save & Replace — then the H-Game Sync (`run_sync_h_game`); Steam is skipped with a warning when the storefront window is spent, as for game. Returns JSON. |
| `POST` | `/replace/hentai`                       | Re-run Tenrai for every hentai that has a `mal_id` or `mal_link` - the same fill-only fields and reference rows, so it completes what is blank and overwrites nothing - then post-processing over every hentai and the Hentai Sync (`run_sync_hentai`). Streams SSE progress. |
| `POST` | `/replace/hentai/{entry_id}`            | The same for one hentai — the detail page's Autofill button: the Tenrai fetch, then the Hentai Sync (`run_sync_hentai`). Returns JSON. |
| `POST` | `/replace/all`                          | Replace every type, then Calculate All and Backup, as `/fill/all`. Streams SSE progress. |

**Single replace answers.** Every `/replace/<type>/{entry_id}` is the detail page's **Autofill & update**, and also what the Add page calls after a create and Modify's **Save & Replace** after a save. It answers **200** `{"status": "success", "message"}` when every source answered, or **200** `{"status": "warning", "message": "<name> saved, but: <reasons>", "warnings": [...]}` when a source failed or warned: the entry is saved with what the other sources wrote, and each reason reads like `"MAL: fetch failed (<detail>)"`, `"Comic Vine: hourly budget spent; try again later"` or `"OMDb: daily quota spent; ratings not refreshed"`. The errors are **404** for a missing entry and **500** when the replace itself raised; the router raises the code the status dict names in `status_code`, falling back to **400**.

**No bulk `/replace/comic`.** Comic Vine allows about 200 requests an hour, so a pass over every comic would not finish; Fill Comic is the bulk pass, and it stops when the budget is gone. There is no `execute_replace_comic` and no `/replace/comic` route — only the single-entry route above.

### Backup & Pull

| Method | Path               | Description                                                                                   |
| ------ | ------------------ | --------------------------------------------------------------------------------------------- |
| `POST` | `/backup`          | Backup entire DB to Google Sheets: every tab overwritten, every tab not on the list deleted, the `Backup Info` marker written first and last. Streams SSE progress (one event per tab, then `success`, `warning` - a tab skipped because its table is empty here and the sheet's tab is not - or `error`); **409** while another Backup, a Pull, or a Fill, Replace or Calculate runs. An empty `Media` table refuses the whole Backup (`error`, nothing written). The Backup finishes and logs even if the client disconnects. |
| `POST` | `/pull`            | Pull all tabs from Google Sheets in restore order, as upserts. Streams SSE progress (one `processing` event per tab, then Pull All's result dict as the last event - `status` `success`, or `warning` with `message` "Pull completed with warnings: …" - or `{status: "error", message}`, which is also the answer for a sheet whose last Backup started and did not complete); **409** while another Pull, a Backup, or a Fill, Replace or Calculate runs. A Pull that neither crashed nor left a tab unread - warnings included - is followed by Calculate All, trigger `Auto`, under the Pull's lock: one more `processing` event, `current_entry` `Calculate All`, then the result; a failed Calculate turns the result into a `warning` whose message ends `Calculate All failed: …`. A label or account tab skipped for want of `admin.authz` logs its own `Skipped` row under the run. The Pull finishes and logs even if the client disconnects. See [external-sources/google-sheets.md](external-sources/google-sheets.md). |
| `GET`  | `/pull/areas`      | The areas `/pull/areas/{area}` takes, in the order the admin page offers them: `[{key, label, tabs}]` - the twelve entry types, `groups`, `orders`, `options`, `system-configs`, `seasonal`. A gated type's area is listed only for a session that may see the type. |
| `POST` | `/pull/areas/{area}` | Pull one area: its parent tabs whole, its own tabs, and its child tabs filtered to the rows that cite the area's rows. Streams SSE like `/pull`, and the result lists the `tabs` it pulled. An unknown area - a gated type's, for a session that may not see it - is **400** (`Unknown pull area: …`) before the stream begins; **409** as `/pull`. |

### Calculate

| Method   | Path                                 | Description                                                                                 |
| -------- | ------------------------------------ | ------------------------------------------------------------------------------------------- |
| `POST`   | `/calculate/all`                     | Run Calculate All's four work steps, each one transaction: Ids Read from Links, Post-processing, Seed Sequel Relations, Sync (every type's Sync, then Sync Cast and Sync Display Names). A failed step keeps none of its changes and stops the run: **500** with `detail` `"<step>: <error>"`, as the run's log row reads; the steps before it stay. Returns `{status, message, owner_missing}`. The report-only checks are not part of it; each has its own route below. See [data-actions.md](data-actions.md). |
| `POST`   | `/calculate/review`                  | Calculate & Review: Calculate All's four work steps as `/calculate/all` runs them, then every Calculate & Fix run and check list-only - nothing removed, set or marked. Returns `{status, counts: {logic: {name: n}}}`, one entry per logic in the Control Center's order: `data_completeness` (one number per tier), `music_to_track`, `uncast_characters`, `orphan_seasonal_rows`, `covers` (`missing`, `not_linked`, `orphaned`), `alone_groups` (`franchise`, `series`, `collection`), `without_known_total` (`finished`, `not_finished`), `mal_names_not_matched` (`none_found`, `several_found`), `free_games_with_list_price`, `bought_copies_without_list_price`, `duplicates` (groups), `clean_orphans`, and each check (`without_franchise`, `franchises_without_type`, `empty_groups`, `progress_above_total`, `book_totals`, `values_not_on_list`, `companies_without_igdb_link`, `relation_pair_rules`, `order_steps_beyond_total`, `sequels_not_linked`); a one-number logic is `{count}`. Each count is the length of the list that logic's own route returns for the caller, gated rows left out as that route leaves them out. A logic whose count raised is `{error}`, the rest unaffected; `clean_orphans` is `{unreadable: message}` when the sheet cannot be read. One log row `Calculate` / `Calculate & Review`, its steps as operations under it and the counts in `details_json`; Partial when a logic could not be counted. A failed step is **500** `"<step>: <error>"` and counts nothing. **409** while another pipeline, a Pull or a Backup runs. `app/services/review_summary.py`. |
| `GET`    | `/check/review-counts`               | The same counts without the work steps: every logic's, or each one named by a repeated `logic` query parameter (**422** for an unknown one) - what the Review summary asks once a logic's pop-up closes. Read-only, logs nothing, takes no lock. |
| `GET`    | `/calculate/check-cover-image`       | Report on missing and orphaned cover images: `{status, total_checked, missing_count, missing: [{system_id, name, entry_type}], should_use_count, should_use: [{system_id, name}], orphaned_count, orphaned: [key]}`. `entry_type` is an anime's airing type, any other media entry's type (`anime_movie`, `tv_show`, `movie`, `h-comic`, …). Optional query param `entry_type` narrows `missing` to anime of that airing type. A media entry of a gated type the caller cannot see is left out of `missing`, `should_use` and `total_checked`; an orphaned file has no record and is always listed. Writes a `Check Cover Images` Data Control row. |
| `POST`   | `/calculate/set-cover-image-fields`  | Set the empty image field of every media entry, person, character, character identity, publisher and studio whose file already exists in storage. Returns `{status, updated_count}`; writes a `Set Cover Image Fields` Data Control row. |
| `POST`   | `/calculate/download-missing-covers` | Re-download missing cover images: each media entry's cover field cleared and its type's Fill run for it alone, so any other blank field is filled too, a Does not exist field is never written, and a used-up rate limit stops that type ([external-sources/cover-images.md](external-sources/cover-images.md#download-missing-covers)). Body: `{system_ids?: string[]}`. Skips, and counts, an entry with no source id; skips an entry whose cover attachment points at an uploaded `image` (`uploaded_by` set) rather than re-fetching over it — an uploaded file cannot be re-fetched by anything, so overwriting the reference would destroy it. Each media entry is saved as it is done; one that fails is rolled back, named, and the run goes on. Response: `{status, message, downloaded, total, skipped_uploads, skipped_no_source, skipped_rate_limit: [name], failed: [{system_id, name, entry_type}]}`, `message` being `Downloaded X of Y missing cover images.` plus the two skip counts, the media entries a rate limit left, and the failed media entries when non-zero. Writes a `Download Missing Covers` Data Control row, Partial when a rate limit left any. |
| `DELETE` | `/calculate/delete-orphaned-covers`  | Delete orphaned cover image files from storage, each asked once more whether anything names it. Returns `{status, deleted_count}`; writes a `Delete Orphaned Covers` Data Control row. |
| `GET`    | `/check/uncast-characters`           | Every character with no casting, sorted by display name: `{status, count, characters: [{system_id, public_id, name, identity_count, identities, has_photo}]}`, `identities` the names of the identities that go with it, by display name. Read-only, logs nothing. |
| `POST`   | `/calculate/remove-uncast-characters` | Body `{system_ids: uuid[]}` (required). Deletes each listed character that is **still** uncast, with its identities, image attachments and own downloaded portraits (each file kept while anything else uses it), and logs each to `deleted_record` as type `Character`; a character cast since the list was drawn is skipped. Returns `{status, message, removed_count, skipped_count}`; logged `Calculate` / `Remove Uncast Characters`. See [credits-and-tags.md](systems/credits-and-tags.md#mal-a-characters-link-and-a-cast-import). |
| `GET`    | `/check/orphan-seasonal-rows`        | Every seasonal row whose season no anime holds (any airing type; the anime's season year), with all four counts zero and no rating, newest season first: `{status, count, rows: [{user_id, username, seasonal}]}`. Read-only, logs nothing. |
| `POST`   | `/calculate/remove-orphan-seasonal-rows` | Body `{rows: [{user_id, seasonal}]}` (required). Deletes each listed row that **still** qualifies; one an anime now holds, or with a count or a rating, is skipped. Returns `{status, message, removed_count, skipped_count}`; logged `Calculate` / `Remove Seasonal Rows No Anime Holds` with `rows_deleted`. Not a Calculate All step. |
| `GET`    | `/check/free-games-with-list-price`  | Every game and h-game the **installation owner** holds a copy of with `acquisition = 'Free'`, whoever calls, whose list price (`price_original_us` / `_jp` / `_tw`) is not exactly 0 in all three regions — NULL counts as not 0. By name: `{status, count, owner_found, entries: [{system_id, public_id, media_type, name, price_original_us, price_original_jp, price_original_tw, storefronts}]}`, prices as decimal strings or `null`, `storefronts` the owner's Free copies' storefronts. With no installation owner `owner_found` is false and nothing is listed. H-games are left out for a caller whose mode cannot see the type. Read-only, logs nothing. Rules: [D2](business-logic/D2-will-create-reviewable-results.md#game-price-checks). |
| `POST`   | `/calculate/zero-free-games-list-price` | Body `{system_ids: uuid[]}` (required). Sets all three `price_original_*` to 0 on each listed game or h-game that **still** qualifies for the check above - an h-game only for a caller whose mode can see the type; one that no longer does is skipped, and with no installation owner every one is. Returns `{status, message, updated_count, skipped_count}`; logged `Calculate` / `Zero Free Games' List Price`. |
| `GET`    | `/check/bought-copies-without-list-price` | Every copy the **installation owner** holds with `acquisition = 'Bought'`, whoever calls, whose game or h-game has no list price in any region (all three `price_original_*` NULL or 0), one row per copy, by name: `{status, count, owner_found, copies: [{copy_id, system_id, public_id, media_type, name, storefront, copy_format, price_paid, price_currency}]}`, `price_paid` a decimal string or `null`. With no installation owner `owner_found` is false and nothing is listed; h-game copies are left out for a caller whose mode cannot see the type. Read-only, logs nothing. |
| `GET`    | `/check/not-needed-note-sections`    | Every game and h-game section marked Not needed that still holds rows, counted over every row as `mark-empty` counts ([D2](business-logic/D2-will-create-reviewable-results.md#not-needed-note-sections-with-rows)): `{status, count, rows: [{system_id, public_id, media_type, name, section, section_label, external, row_count}]}`, by name, then by the section's place on the page. H-Game rows are left out for a caller whose mode cannot see the type. Read-only; writes no log row. |
| `POST`   | `/calculate/clear-note-section-marks` | Body `{rows: [{system_id, section}]}` (required). Clears the Not needed mark on each named section that **still** qualifies - a game, or an h-game the caller's mode can see, the section still marked and still holding rows; any other is skipped. Returns `{status, message, cleared_count, skipped_count}`; writes a `Clear Not Needed Marks` Data Control row with the count. |
| `GET`    | `/check/without-franchise`           | Every media entry, of all twelve types, and every series whose `franchise_id` is NULL ([D2](business-logic/D2-will-create-reviewable-results.md#entries-and-series-without-a-franchise)). `{entry_count, series_count, entries: [{system_id, public_id, media_type, name}], series: [{system_id, public_id, name}]}`: media entries sorted by media type, then by name, `media_type` the hyphenated owner type and `name` the media entry's `media.display_name`; series sorted by name. A gated type's media entries, and a series carrying a label the caller's mode hides, are left out and not counted, so the answer never says such a record exists. Read-only, logs nothing. `find_without_franchise` in `app/services/domain/structure_checks.py`. |
| `GET`    | `/check/franchises-without-type`     | Every franchise whose `franchise_type` is NULL or nothing but spaces and commas, by name: `{count, franchises: [{system_id, public_id, name}]}`. A franchise carrying a label the caller's mode hides is left out. Read-only, logs nothing. `find_franchises_without_type`. |
| `GET`    | `/check/values-not-on-list`          | Every stored fixed-choice value its list does not offer: `{count, rows: [{record, name, link_type, link_id, field, value, list}]}` - `record` says what holds it (`Media entry`, `List row (<username>)`, `Game copy`, `Book unit`, `Franchise`, `Character`, `Identity`, `Order step`, `Order follow (<username>)`, `Plan (...)`, `Note (<section>)`, `Note mark (...)`), `link_type` / `link_id` the Modify page to open (null for a record with none). Tags are left out; a record of a media entry the caller cannot see, and a franchise its mode hides, is left out. Read-only, logs nothing. `find_values_not_on_list` in `app/services/domain/off_list_values.py`. |
| `GET`    | `/check/empty-groups`                | Every franchise and every series no media entry points at, by name: `{franchise_count, series_count, franchises: [{system_id, public_id, name}], series: [...]}`. Gated groups left out as above. Read-only, deletes nothing, logs nothing. `find_empty_groups`. |
| `GET`    | `/check/progress-above-total`        | Every list row, of every account, above the total it displays, by the rule an edit is refused by ([R7](business-logic/R07-counts-and-totals.md#what-the-server-checks-on-counts-and-totals)): `{count, rows: [{username, system_id, public_id, media_type, name, field, label, value, total, total_label, message}]}`, one row per value above its total, sorted by account, media type and name. A gated type the caller's mode cannot see is left out and not counted. Needs `manage.pipelines`. Read-only, logs nothing, changes nothing. `find_progress_above_total` in `app/services/domain/count_checks.py`. |
| `GET`    | `/check/book-totals`                 | Every book with more arc rows than its `arc_total`, or whose arc rows' `ch_count`s add up to more than its `ch_total` - each only when that total is set; fewer rows than the total is not listed - and every book holding unit rows of a kind its book type does not take (`BOOK_UNIT_KINDS_BY_TYPE`, through `unit_kinds_for_type`): `{count, books: [{system_id, public_id, name, arc_rows, arc_total, arcs_over, ch_sum, ch_total, chapters_over, book_type, wrong_kinds}]}`, by name, `wrong_kinds` the kinds held that the type does not take, sorted, empty when none ([D2](business-logic/D2-will-create-reviewable-results.md#book-totals-and-unit-rows)). Needs `manage.pipelines`. Read-only, logs nothing, changes nothing. `find_book_totals_over` in `app/services/domain/count_checks.py`. |
| `GET`    | `/check/order-steps-beyond-total`    | Every order step of an anime, TV show, cartoon or comic whose `ep_start` or `ep_end` passes its media entry's known total (`ep_total`, a comic's `issue_total`; an unknown total sets no limit): `{count, steps: [{step_id, order_public_id, order_name, system_id, public_id, media_type, name, ep_start, ep_end, total, unit}]}`, `unit` `episode` or `issue`, by order name and then the step's position. A step whose media entry the caller cannot see (`apply_media_visibility`) is left out. Needs `manage.pipelines`. Read-only, logs nothing, changes nothing; not a Calculate All step. `find_order_steps_beyond_total` in `app/services/domain/order_checks.py`. |
| `GET`    | `/check/without-known-total`         | Every media entry of a type with a progress counter none of whose totals is set - anime, TV show, cartoon and hentai `ep_total`; manga `vol_total`, `ch_total`; book `ch_total`, `vol_total_original`, `vol_total_tw`; comic `issue_total`; h-comic `page_total`, `ch_total` (`TOTALS`); one known total leaves it out: `{count, finished: [...], not_finished: [...]}`, each row `{system_id, public_id, media_type, name, release_status}`, by media type and then name. `finished` holds the release statuses Finished Airing, 完結 and 腰斬, `not_finished` any other, a blank one included. A media entry the caller cannot see (`apply_media_visibility`) is left out. Needs `manage.pipelines`. Read-only, logs nothing, changes nothing; not a Calculate All step. `find_entries_without_known_total` in `app/services/domain/unknown_totals.py`. |
| `GET`    | `/check/companies-without-igdb-link` | Every studio and publisher credited on a Game or H-Game that has an `igdb_id`, where the company has none: `{count, companies: [{kind, system_id, public_id, name, entries: [{system_id, public_id, media_type, name}]}]}`, `kind` `studio` or `publisher`, studios first, then by name. Needs `manage.pipelines`. Read-only, logs nothing, changes nothing; a media entry of a gated type the caller cannot see is left out. `find_companies_without_igdb_link` in `app/services/domain/company_checks.py`. |
| `GET`    | `/check/mal-names-not-matched`       | Every MAL name a fill held instead of creating ([D2](business-logic/D2-will-create-reviewable-results.md#mal-names-not-matched)): `{count, none_found: [row], several_found: [row]}`, row `{id, mal_name, mal_id, mal_link, role, role_label, target, media: {system_id, public_id, media_type, name}, candidates: [{system_id, public_id, name}]}`, `target` `studio` or `person`, by media entry then MAL name. Needs `manage.pipelines`. Read-only, logs nothing; a media entry of a gated type the caller cannot see is left out. `find_mal_names_not_matched` in `app/services/domain/mal_unmatched.py`. |
| `POST`   | `/mal-names-not-matched/{id}/link`   | Body `{target_id}`: links the held name to that studio or person (MAL id, link, spelling in Alt; a person the role), adds it to the media entry's role unless it is already credited there (beside the role's credits, which are never removed), and drops the row: `{status, entity: {system_id, public_id, name}, credited}`, `credited` false when it was already there. 404 for an unknown or unseeable row or target; 409 when the target carries a different MAL id or another row holds it. Logs nothing. |
| `POST`   | `/mal-names-not-matched/{id}/create` | Creates the studio or person as R11 names one, with MAL's id and link, adds it to the media entry's role beside the credits there, and drops the row; same response. 404 as above; 409 when a row already holds the MAL id. Logs nothing. |
| `GET`    | `/check/sequels-not-linked`          | In the franchises Seed Sequel Relations skips because a relation names one of their media entries, every neighbouring pair its rule finds with no relation of any kind between the two: `{count, rows: [{franchise: {system_id, public_id, name}, media_type, earlier, later}]}`, each media entry `{media_type, system_id, public_id, name}`. Needs `manage.pipelines`. Read-only, logs nothing, changes nothing; a pair naming a media entry the caller cannot see is left out. `find_sequels_not_linked` in `app/services/domain/relation_checks.py`. |
| `GET`    | `/check/relation-pair-rules`         | Every stored relation in a pair related more than once, and every DLC with a media entry that is not a Game or an H-Game: `{count, pairs: [{a, b, relations}], dlc: [relation]}`, a relation `{system_id, relation_type, label, from, to}`; `count` is the distinct relations listed. Needs `manage.pipelines`. Read-only, logs nothing, changes nothing; a row naming a media entry the caller cannot see is left out. `find_relations_breaking_pair_rules` in `app/services/domain/relation_checks.py`. |
| `GET`    | `/check/completeness?media_type=&tier=&page=` | Every media entry, of all twelve types or of `media_type` alone, by its data completeness tier. Needs `manage.pipelines`. `{media_type, page_size, counts: {tier: n}, sections: [{tier, page, entries: [{system_id, public_id, media_type, name, tier, needs: [{tier, fields: [{key, label, lacks_day}]}], marks}]}]}`: `counts` holds every tier; `sections` is one tier's page when `tier` is given, otherwise every tier's in the order Complete, Sufficient, Temporarily complete, Minimum, Incomplete. `page` (default 1) is 50 rows of each section, sorted by media type then name. `needs` names each tier ranked above the media entry's own - Temporarily complete ranks above Sufficient and applies only to on-going Manga, Book and Comic - with the fields it still needs for it, `lacks_day` on a date short of a day; a Complete row's is empty. An unknown `tier` or `media_type` is **422**. A gated type is left out, and not counted, for a caller whose access mode cannot see it (`unseeable_gated_types`). Read-only, logs nothing. `find_entries_by_tier` in `app/services/domain/completeness.py`. |
| `GET`    | `/check/completeness/{media_type}/{entry_id}` | One row of that list, recomputed - what the Control Center asks for after a mark. Needs `manage.pipelines`. An unknown type is **422**; a missing media entry, or one of a gated type the caller cannot see, is **404**. Read-only, logs nothing. `entry_tier_row`. |
| `GET`    | `/check/duplicates`                  | Every duplicate group, one key per check: `franchise`, `series`, `collection`, `character`, the twelve media types (`anime`, `anime_movie`, `movie`, `tv_show`, `cartoon`, `manga`, `book`, `comic`, `game`, `h_comic`, `h_game`, `hentai`), `system_options`, `entities`. Each group is a list of rows carrying `system_id` and the columns its key was built from (an `entities` group is one `{kind, key, ids, names}`). A gated type the caller's access mode cannot see is left out: its key is absent. Read-only, logs nothing. `find_all_duplicates` in `app/services/domain/duplicates.py`; the rules are [R2](business-logic/R02-duplicates-and-uniqueness.md#what-counts-as-a-duplicate). |
| `GET`    | `/check/alone-groups`                | Single-Entry Groups: every franchise holding exactly one media entry when that media entry is a Movie or an Anime Movie, every series holding exactly one media entry (any of the twelve types), and every collection holding exactly one franchise, less those whose lone member was marked reviewed, by sort name: `{franchise: [...], series: [...], collection: [...]}`. A franchise or series row is `{system_id, public_id, display_name, entry: {system_id, media_type, public_id, display_name}}`; a collection row carries `franchise: {system_id, public_id, display_name}` instead of `entry`. A group the caller cannot see is left out, and so is one whose lone media entry is of a gated type the caller cannot see, or whose lone franchise its mode hides. Read-only, logs nothing. `find_alone_groups` in `app/services/domain/alone_groups.py`; the rules are [D2](business-logic/D2-will-create-reviewable-results.md#single-entry-groups). |
| `POST`   | `/check/alone-groups/{kind}/{system_id}/reviewed` | `kind` is `franchise`, `series` or `collection` (422 otherwise). Records the group's current lone member - the media entry in `alone_reviewed_media_id`, a collection's franchise in `alone_reviewed_franchise_id` - so the group is listed again once that member is replaced. Returns `{system_id, reviewed_id}`; 404 for an unknown group, 409 when it no longer holds exactly one member ("This series no longer holds exactly one media entry.", "This collection no longer holds exactly one franchise."). |
| `GET`    | `/check/music`                       | Every anime whose music is waiting: a song list or a song on Need, Pending or No Full Version. One row per anime with `system_id`, `public_id`, `anime_name_cn`, `anime_name_en`, `display_name`, the flagged `lists` (`[{kind, status}]`) and the flagged `songs` (`[{section, title, status, locator}]`). **Per caller**: the songs and lists are catalogue rows, but each status is the caller's own note mark, so only the caller's own statuses list an anime, and a caller without the `music_status` feature is listed nothing. |

**SSE response format** (streaming endpoints): `text/event-stream` — each event is a JSON string with `{status, current_entry, processed, total}`.

### Every route on `/api/data-control` and `/api/system` needs ONE thing

`require_manage_pipelines`. The caller's access mode is not consulted — 401
only when the role lacks the permission.

`manage.pipelines` is unscoped on the object axis: no pipeline filters by
label, field group or media type, so a pipeline reads the whole database and
writes the same complete sheet whatever mode the caller sits in, so a gate on
the mode would refuse requests without changing a byte of output.

The mode is consulted for what a REPORT names, never for whether a route
runs: the three structure checks (`/check/without-franchise`,
`/check/franchises-without-type`, `/check/empty-groups`), Values Not on Their
List (`/check/values-not-on-list`), the two count checks
(`/check/progress-above-total`, `/check/book-totals`), Order Steps Beyond
Their Total, Media Entries Without a Known Total, Single-Entry Groups, Find
Duplicates and the two game price checks, leave out a gated record the
caller's mode cannot see, so a list read by a narrowed session does not name
records it hides everywhere else. Every derivation still runs over the whole database.

The gate is at **router** level on both routers, not per handler, because most of
`data_control.py`'s routes are registered in a loop over `PIPELINES` rather
than declared — a per-handler gate would miss them silently.

---

## System — `/api/system`

Every route needs `manage.pipelines`, as on [Data Control](#every-route-on-apidata-control-and-apisystem-needs-one-thing).

### Configuration

| Method | Path                     | Description                                                                       |
| ------ | ------------------------ | --------------------------------------------------------------------------------- |
| `GET`  | `/config/current_season` | Get the current season setting from `system_configs`. Returns `{current_season}`. |
| `POST` | `/config/current_season` | Set the current season. Body: `CurrentSeasonUpdate`, `{current_season: "FAL 2026"}` - a season code (`WIN`, `SPR`, `SUM`, `FAL`), one space and a 4-digit year; anything else is a 422 and nothing is stored. Not written to the Data Control Log. |

The other `system_configs` key with an endpoint of its own, `fx_rates`, is
served from `/api/fx-rates` rather than here, because its read has to reach
members who are not admins. See that section.

### Data Control Logs

| Method   | Path             | Description                                                                 |
| -------- | ---------------- | --------------------------------------------------------------------------- |
| `GET`    | `/logs`          | One page of runs, newest first (`limit`, default 50, max 500; `offset`); the `X-Total-Count` header counts every run. A row with a `parent_id` (an operation a batch run ran) is left out; each run carries `child_count`, how many operations it ran. |
| `GET`    | `/logs/{log_id}` | One entry with `children`, the operations it ran, oldest first (`[]` for a single operation). `404` for an unknown id. |
| `DELETE` | `/logs`          | Delete every run except the 10 most recent, and their operations with them; operations do not count toward the ten. Returns `{deleted: int}`, the runs deleted. |
| `DELETE` | `/logs/{log_id}` | Delete a single log entry by integer ID, and its operations with it. |

Fill All, Replace All, Pull All, an area Pull, Calculate All and Calculate & Review each log one
row per operation as it finishes (`Fill Anime`, ..., the closing `Backup`;
`Pull Anime`, ...; `Post-processing`, ..., `Check Cover Images`), then their own
row once the outcome is known, and point the operations' `parent_id` at it.
A run that fails or is aborted keeps the operations it finished.

Each row carries `type` (`Manual`, or `Auto` for the nightly Backup, the Backup ending Fill All / Replace All and the Calculate All after a Fill, Replace or Pull), `status` (`Success`, `Partial`, `Failed`, `Aborted`, or `Skipped` for a Pull tab left out for want of `admin.authz`, its reason in `error_message`),
`rows_failed` (entries that failed; their names are under `failed` in
`details_json`, each one's reasons under `reasons`, and any source warnings
under `warnings`) and `started_at` (when it began, `null` on rows that never
recorded it), beside `timestamp`, when it ended.

### Recent adds and edits

| Method | Path       | Description |
| ------ | ---------- | ----------- |
| `GET`  | `/history` | The newest adds and edits across every media type, group (collection, franchise, series) and entity (studio, publisher, person, character), newest first (`limit`, default 50, max 500). Each is `{change, type, route, public_id, name_cn, name_en, timestamp}`: `change` `Added` at the record's `created_at`, or `Edited` at its `updated_at` when that is more than a second later; `route` is the detail page's URL segment (`tv-show`, `person`, …). Not filtered by the caller's mode, so the admin account sees it too. |

### Deleted Records

| Method   | Path                   | Description                                                                           |
| -------- | ---------------------- | ------------------------------------------------------------------------------------- |
| `GET`    | `/deleted`             | Get the 50 most recent `DeletedRecord` entries.                                       |
| `DELETE` | `/deleted`             | Delete all deleted record entries except the 5 most recent. Returns `{deleted: int}`. |
| `DELETE` | `/deleted/{record_id}` | Delete a single deleted record entry by integer ID.                                   |

---

## Order — Sections

The grouping tier above an order's items. All five require admin, and all
refuse a built-in (generated) list, the same way the item endpoints do.

| Method | Path | Body | Notes |
| --- | --- | --- | --- |
| POST | `/api/order/lists/{system_id}/sections` | `OrderSectionCreate` | Appends unless `position` is given. `position` is measured against the **items**, since it only anchors the part while it is empty. |
| PUT | `/api/order/sections/{section_id}` | `OrderSectionUpdate` | Full update. |
| PATCH | `/api/order/sections/{section_id}` | free dict | Partial: name, position, remark. |
| DELETE | `/api/order/sections/{section_id}` | — | Steps are **not** deleted; `section_id` is SET NULL and they become ungrouped. |

`GET /api/order/lists/{system_id}` also returns `sections`. `items` stays
a **flat list in reading order** — ordered by `position` alone. Each item names
its `section_id`, and a client wraps each run of *adjacent* steps sharing one
into a part box by walking the flat list once. A part's steps are always
adjacent, so one part is always one box.

An item may only name a section of its own list; `POST`/`PUT`/`PATCH` on an
item, and `reorder`, reject a foreign `section_id` with 400.

`POST /lists/{id}/items` with a `section_id` and no `position` appends to the
end of **that part**, not the end of the list — appending to the tail would
split every part the new step then sat behind.

---

## My List — `/api/me`

The caller's own `user_media_list` row, for one entry. Gated at **router
level** on `self.list`, so a route added here later is closed by default; an
anonymous visitor and a viewer without the permission both get **401**.

The payload keys are the media type's own — `watching_status` for an anime,
`reading_status` for a manga, `playing_status` for a game — read from
`LIST_FIELDS` in `app/services/domain/user_list.py`, the single place that says
which keys a type owns.

| Method | Path | Notes |
|---|---|---|
| GET | `/api/me/list/{media_id}` | The caller's row. Never creates one: an entry they have never touched reads back the type's default status and `null` for the rest, the same values `attach_list_fields` puts on an untouched entry. 404 on an unknown `media_id`. |
| PUT | `/api/me/list/{media_id}` | Upsert. A key this media type does not own is **422**, not silently dropped - `is_pinged` on a gated type among them. 404 on an unknown `media_id`. Each fixed-choice value it carries - the status, `my_rating`, anime's `my_watch_day`, an h-type's `usefulness` - is checked against its list when it differs from the caller's stored value (**422** naming the field, the value and the list), and `completed_at` must be a date (`YYYY-MM-DD`) or an ISO date-time (`YYYY-MM-DDTHH:MM[:SS]`) - a unix number or any other form is **422** - before the row is created; its time of day is kept, and a date alone keeps the stored time on the stored day, else 00:00 ([R12](business-logic/R12-personal-tracking.md#completed-date-and-paused-at)). Runs the type's `progress_hook_list` after the payload, as the entry endpoints do: an h-comic's counter its region does not use is cleared; a book's arc cursor is derived. The `time_fin` rules apply here as on the entry endpoints: stripped, a blank stored as `null`, and cleared when `ep_fin` goes up or down or the status becomes Completed ([R12](business-logic/R12-personal-tracking.md#completed-date-and-paused-at)). A status moving into Completed stamps `completed_at` - the tracker dates a finish, which the catalogue entry endpoints do not ([R12](business-logic/R12-personal-tracking.md#completed-date-and-paused-at)) - and a write that carries the progress counter up to its total finishes the caller's row as a catalogue `PATCH` does ([R12](business-logic/R12-personal-tracking.md#reaching-the-total-completes-the-row)); the work's airing or serialization status is finished too, as Mark completed sets it, only when the caller holds `manage.catalog`. A negative count is **422** ("Episodes watched cannot be below 0."), and so is a write that leaves the row above the total it displays - a book's by its progress display, so switching the display is refused too ("Volumes read (15) is above the TW volume total (12)."); a row already above its total still takes a write that sends neither the value nor what picks its total ([R7](business-logic/R07-counts-and-totals.md#what-the-server-checks-on-counts-and-totals)). On an anime it recounts the caller's seasonal counts in the same commit ([R6](business-logic/R06-dates-and-seasons.md#seasonal-rows)). Ends in Completion agreement over every list row of the media entry ([D1](business-logic/D1-logic-that-does-work.md#completion-agreement)); a status the save sent wins over the caller's row's count. |
| PUT | `/api/me/plan-flags/{media_id}` | The caller's plan flags on one entry, by the type's own keys (`watch_next`, `to_rewatch`, `read_next`, `to_reread`, `play_next`, `to_replay`, as `PLAN_FLAG_FIELDS` gives each type). Body `{key: bool}`; a key left out is untouched, a key the type lacks is **422**. Returns every flag the type has as the caller now holds it. 404 on an unknown or hidden entry. |

Neither route takes a user id, so there is no shape of request that writes
somebody else's list. Catalogue writes are unaffected and stay behind
`Depends(require_manage_catalog)` on the per-type entry endpoints.

---

## My Copies — `/api/me`

The caller's own copies of one game or h-game (`app/routers/me_copies.py`).
Gated at **router level** on `self.list`, as My List is: an anonymous
visitor, a viewer without the permission and the admin all get **401**.
`media_id` is the game's or h-game's `system_id`; a media entry of any other
type, an unknown id and a media entry the caller cannot see are the same
**404** `"Entry not found"`.

| Method | Path | Notes |
|---|---|---|
| GET | `/api/me/copies/{media_id}` | `{media_id, copies: [GameCopyIO]}` - the caller's copies, in `position` order. Another account's copies are never in it. |
| PUT | `/api/me/copies/{media_id}` | Replaces the caller's copies. Body `{copies: [GameCopyIO]}`; the key is required and nothing else is accepted (**422**). The `copies` contract of the entry routes ([Game](#game--apigame)): a row with a `system_id` of one of the caller's copies updates it, a row without one - or with the id of a copy that is not the caller's - is inserted, a copy the list omits is deleted, and `[]` deletes every one. Several copies on one storefront and format are kept. A storefront, ownership, format, acquisition or currency off its list is **422** when the row is new or the value changed, and an `acquired_date` that is not `YYYY`, `YYYY-MM` or `YYYY-MM-DD` is **422**; a refused list writes nothing. Answers as `GET` does. |

Only the caller's copies are read, matched or deleted, and no route takes a
user id. `write_game_copies` (`app/services/domain/game_copies.py`) is the
one reconciliation behind this route and the entry routes' `copies`.

---

## My Ratings — `/api/me`

The caller's own rating of a collection, franchise, series, character,
person, studio or publisher, the expectation of a collection, franchise or
series, and the rating of and remark on a book unit
(`app/routers/me_ratings.py`). Gated at **router level** on `self.list`, as
My List is: a logged-out visitor, a viewer without the permission and the
`admin` account (which holds no `self.*` key) all get **401**.

| Method | Path | Notes |
|---|---|---|
| PUT | `/api/me/ratings/{owner_type}/{owner_id}` | `owner_type` is `collection`, `franchise`, `series`, `character`, `identity`, `person`, `studio` or `publisher`; `owner_id` a `system_id` or `public_id`, as the owner's GET accepts. Body `{my_rating?, expectation?}`, **partial**: only the keys sent change, and `null` or `""` clears one. Returns `{owner_type, owner_id, my_rating, expectation}`. **422** for a rating outside `MY_RATINGS`, an expectation outside `FRANCHISE_EXPECTATIONS`, an expectation on a character, identity, person, studio or publisher, or any other key. **404** for an unknown owner type, and for an owner that does not exist or that the caller's GET would not answer (a hidden collection, franchise or series - each answers as its page does, `collection_visible` included; an entity without its kind's view key - `view.character`, `view.person`, `view.studio` or `view.publisher` - or hidden by its shared-record visibility; an identity answers to `view.character` and is hidden exactly when its character is), in the owner's own not-found words. |
| PUT | `/api/me/book-units/{unit_id}` | Body `{my_rating?, remark?}`, partial as above. Returns `{unit_id, my_rating, remark}`. **422** for a rating outside `MY_RATINGS` or any other key; **404** "Book unit not found." for a unit that does not exist or whose book the caller may not see. |

Each route writes one row, the caller's, and takes no user id. A row left
holding neither value is deleted, so "never rated" and "cleared" are one
state.

---

## My Favourites — `/api/me`

The caller's own favourite quotes and memes (`app/routers/me_favorites.py`,
table `user_favorite`). Gated at **router level** on two features:
`favourites`, and `quotes_memes`, the switch every quote and meme read is
behind. A logged-out visitor, an account without either switch and the
`admin` account all get **401**.

| Method | Path | Notes |
|---|---|---|
| PUT | `/api/me/favorites/{kind}/{id}` | `kind` is `quote` or `meme`; `id` its `system_id`. Body `{"is_favorite": bool}` - the key is required, any other key is **422**. Idempotent: favouring a favourite, or clearing what is not one, changes nothing. Returns `{kind, item_id, is_favorite}`. **404** for an unknown kind, and for a quote or meme that does not exist or that the caller's GET would not answer (an entry or owner hidden from the caller), in the item's own not-found words. |

The route writes one row, the caller's, and takes no user id. Clearing a
favourite deletes the row.

---

## My Highlight Group Order — `/api/me`

The caller's own order of the highlight groups on an h-comic or an h-game
(`app/routers/me_highlights.py`, table `user_highlight_group_order`). Gated at
**router level** on `self.personal_notes`, the permission the highlight rows
are written under: a logged-out visitor, a viewer without it and the `admin`
account all get **401**.

| Method | Path | Notes |
|---|---|---|
| PUT | `/api/me/highlight-group-order/{media_id}` | `media_id` is the entry's `system_id`. Body `{"group_order": [names] \| null}` - the key is required. The list is read and written whole, trimmed, with blanks and repeats dropped; `null`, `[]` or a list of blanks clears the order and deletes the row. Returns `{media_id, group_order}`. **422** for a value that is not a list of strings, a missing key or any other key, and for a JP h-comic (it has no highlights section). **404** "Entry not found." for an entry that does not exist, is not an h-comic or h-game, or that the caller's GET would not answer. |

The order is read back as `highlight_group_order` on the h-comic and h-game
list, detail and search responses - the viewer's own, `null` for anyone else.
When an h-comic's region becomes JP, every account's order on it is deleted.

---

## Account — `/api/account`

The caller's own settings. Any signed-in account, acting only on itself — a
separate router from `/api/users`, which is admin-only and acts on other
people. No path takes a user id, so there is no shape of request that points
it at another account.

| Method | Path | Auth | Notes |
|---|---|---|---|
| GET | `/api/account/settings` | session | `{username, role_name}`. **401** for an anonymous caller. |
| PUT | `/api/account/password` | `self.password` | `OwnPasswordChange` — `{current_password, new_password}`. **200** `{"message": "Password changed."}`. **400** `Your current password is not right.` (not 401, which the SPA reads as a lost session). **422** for an empty new password or one past 72 UTF-8 bytes. **401** without `self.password` - a guest, and the admin, whose role has it locked off and which sets its own on `/users`. Does not end the account's other sessions. |

There is no public profile and no community aggregate: everything per user —
the list, personal notes, marks — is private to its account, the admin's
included.

---

## Requests — `/api/requests`

Requests and reports: what a member files about the site or its data, and the
inbox that handles them. Two gates and no others, both **401** when refused:
`self.requests` (`require_file_requests`) files a request and reads and edits
your own; `manage.requests` (`require_handle_requests`) is the inbox. Filing is
a `self.*` permission, so the **administrative** account handles requests and
files none. Rules: [systems/requests.md](systems/requests.md).

| Method | Path | Auth | Body / notes |
|---|---|---|---|
| GET | `/api/requests/mine` | `self.requests` | The caller's own, newest first. `?status=` `open`, `done` or `declined`; omitted, every status. Another account's requests never appear. |
| POST | `/api/requests` | `self.requests` | `UserRequestCreate` — `kind` (one of `request_kind`), `description` (required, non-empty), and optionally `remark`, `page_path`, and `target_type` + `target_id` (both or neither). **201** with the request. **404** "`<type>` not found." when the target does not exist or is hidden from the caller (checked before the limit; its name is never copied). **409** when the caller already holds as many **open** requests as their `open_request_limit`; **422** on an unknown `kind`, an unknown `target_type`, or half a target. |
| PATCH | `/api/requests/{id}` | `self.requests` | `UserRequestUpdate` — `description` and/or `remark` (null clears the remark); any other key is **422**. Only the author's own: another account's request is **404**. **409** once the request is done or declined. |
| GET | `/api/requests` | `manage.requests` | The inbox, every account's requests, newest first. `?status=` `open` (the default), `done`, `declined` or `all`; anything else **422**. |
| GET | `/api/requests/summary` | `manage.requests` | `{open: n}` — the number of open requests. |
| PUT | `/api/requests/{id}/status` | `manage.requests` | `UserRequestStatusUpdate` — `status` (`open`, `done` or `declined`) and an optional `response`. Closing records `handled_by` and `handled_at`; `open` clears both and makes the request editable by its author again. **404** on an unknown id. |
| DELETE | `/api/requests/{id}` | `manage.requests` | **204**. A hard delete; the log line is the only record left. **404** on an unknown id. |

**`UserRequestResponse`** (every route but `/summary` and `DELETE`):
`id`, `kind`, `status`, `description`, `remark`, `page_path`, `target`,
`author_username`, `response`, `handled_by_username`, `handled_at`,
`created_at`, `updated_at`, `can_edit`.

- `target` is null when the request names none, otherwise `{type, type_label,
  id, label, nav_path, missing}`. `type` is a key of `REQUEST_TARGET_TABLES`
  (`app/utils/media_resolver.py`): the twelve media types, `series`,
  `franchise`, `collection`, `studio`, `publisher`, `person`, `character`,
  `identity`. `label` is the target's current name, or the name copied when the
  request was filed once the target is gone (`missing: true`, `nav_path`
  null). `nav_path` is the SPA detail path (`/anime/<uuid>`, `/series/<uuid>`).
- `author_username` and `handled_by_username` are null once that account is
  deleted — the SPA shows "deleted account".
- `response` is the handler's remark, returned to the author on `/mine` too.
- `can_edit` is true when the request is the caller's own and still open.

---

## Needs Work — `/api/needs-work`

待補充 Needs Work: an entry of any of the twelve media types, a collection, a
franchise or a series marked as not complete yet - a sequel not added, names
missing, an official name not released - with an optional note
(`app/routers/needs_work.py`, table [`needs_work`](data-model.md#needs_work)).
One gate on the **router**: `manage.requests` (`require_handle_requests`), the
inbox's key, which only `super` and the `admin` hold; everyone else gets
**401** on every route.

| Method | Path | Auth | Body / notes |
|---|---|---|---|
| GET | `/api/needs-work` | `manage.requests` | Every mark the session may see as `[NeedsWorkGroup]` - a mark on a media entry or group hidden from the viewer (a type the role lacks, a label the mode lacks) is left out, so the admin account, which has no mode, is listed no media entry - one group per note: the noted groups by note (case-insensitive), then the group whose `note` is null. Inside a group, by owner type in `OWNER_TABLES` order, then by name. `[]` when nothing is marked. |
| GET | `/api/needs-work/{owner_type}/{owner_id}` | `manage.requests` | `NeedsWorkMark` for one owner: `flagged: false` and nulls when it is not marked. **404** for an unknown `owner_type` or an owner that does not exist. |
| PUT | `/api/needs-work/{owner_type}/{owner_id}` | `manage.requests` | Body `{note?}` (`NeedsWorkWrite`): marks the owner, or changes the note of its mark - one mark per owner, so it is idempotent. The note is trimmed, and a blank one is stored as null. Returns the `NeedsWorkMark`. **404** as GET; **422** for any other key. |
| DELETE | `/api/needs-work/{owner_type}/{owner_id}` | `manage.requests` | **204**. Clears the mark; clearing an owner that is not marked changes nothing. **404** as GET. |

`owner_type` is an `OWNER_TABLES` key (`app/utils/media_resolver.py`): the
twelve hyphenated media types, `collection`, `franchise` or `series`.
`owner_id` is the owner's `system_id` - a UUID, as on every write. A media id
filed under the wrong type (an anime's id as `manga`) is **404**.

**`NeedsWorkMark`**: `owner_type`, `owner_id`, `flagged`, `note`,
`created_at`, `updated_at`.

**`NeedsWorkGroup`**: `note` (null for the unnoted group) and `items`, each a
**`NeedsWorkItem`**: `owner_type`, `owner_id`, `type_label` ("Anime",
"Franchise", ...), `is_tier`, `display_name`, `nav_path` - the SPA page,
`/<owner_type>/<uuid>`, a series included - `note`, `created_at`,
`updated_at`.

**No object check on one owner.** The three one-owner routes ask that the
owner exists, not that the caller may see it; only the list leaves hidden
owners out. See
[authorization.md](authorization.md#accepted-residuals).

---

## Authorization

Every read route resolves a **viewer** (`app/services/rbac/resolver.py`).
An anonymous caller is the `guest` role, which is a real row with real grants —
not a special case. Resolution never raises: a missing, malformed, expired or
badly-signed cookie, a deleted user, or a missing role all fall back to guest.

Permissions are resolved **per request from the database**, not carried in the
JWT, so revoking one takes effect on the holder's next request rather than
whenever their cookie expires. A process-local cache keyed by `role_id` keeps
that to roughly zero queries; every write below calls `rbac.cache.bump()`.

A viewer who may not see something gets **404**, not 403, using each router's
own existing not-found message — a hidden entry is indistinguishable from one
that was never there. Admin gates answer **401**.

### `GET /api/auth/me` (extended)

Never raises. Returns:

```json
{ "is_admin": false, "username": null, "user_id": null, "role": "guest",
  "permissions": ["media_type.anime", "field_group.sources_restricted", ...],
  "visible_gated_types": [],
  "features": [],
  "mode": { "id": "…uuid…", "key": "safe", "expires_at": null } }
```

**`is_admin`** means the viewer holds `manage.catalog` — "may edit the
catalogue" — so it is true for `super` and **false for the admin account**,
which holds no `manage.catalog`. Nothing in the response says "holds
everything": no role does, and `permissions` is the whole of what the role
holds.

**`user_id`** is the account's own id, `null` for a guest. The SPA compares
it with a row's `author_id` where a control belongs to the row's author alone:
switching the kind of a 優點, 缺點 or 優缺點 row the account wrote.

**`mode.expires_at`** is when a switched-to mode ends and the session returns
to the account's default mode (ISO 8601, UTC), or `null` when there is no
such moment: the session is already in the default, or in a mode no wider than
it, which lasts as long as the login. `AuthContext` reloads the page just after
it.

**`visible_gated_types`** is the sorted list of gated media types this session
may see (`gated_types.visible_gated_types`): `["h-comic", "h-game", "hentai"]`
in `unrestricted`, which shows every label, and `[]` in every other mode,
none of which shows a gated type's label. Only the seeable types are named,
so a session that cannot see a gated type is not told it exists. The SPA reads
it to decide whether to offer a gated type's navigation at all.

**`features`** names the per-account feature switches this account holds, in
a fixed order (`quotes_memes`, `favourites`, `music_status`, `mod_status`),
from `features.held_features` — the same function the routes they gate ask,
so the SPA's `hasFeature(name)` cannot disagree with them. A guest gets `[]`.
A switch counts only on a `user` or `super` account, whatever the column
holds, so the admin account gets `[]`
([authorization.md](authorization.md#per-account-feature-switches)).

This is where the SPA learns what to draw. Hiding in the UI is cosmetic — the
server has already withheld what the viewer may not see.

**`permissions` merges two axes, and only here.** The `admin.*`, `manage.*`,
`media_type.*` and `self.*` entries are the ROLE's capability set. The
`field_group.*` entries come from the active ACCESS MODE minus its denials —
they are not role permissions. The merged shape is deliberate: the SPA has
hundreds of `has("field_group.<key>")` calls, and one flat list is what lets
them all keep working across the two axes. The server never merges the two
anywhere else.

**Content labels are NOT published.** They scope whole entries server-side,
the browser never needs them, and listing them would tell a narrowed session
exactly what it is being kept from.

`mode` is the active access mode. `modes` lists every mode this account may
switch to - each one ranked at or below its ceiling, narrowest first - each
with `{id, key, label, is_active, requires_password}`. A shared account is
offered its modes the same way.

`requires_password` is the subset test computed **server-side**: narrowing is
free, adding even one content label or field group asks for the password
again. It is computed here rather than in the browser because two
implementations of one rule drift, and the one in the SPA would be the one
nobody tested - the switch endpoint enforces the rule with the *same*
function that fills this field. A guest, and an account with no mode — the
admin account always — get `[]`, and `mode`'s `id` and `key` are null for the
latter.

Both sides are **effective** sets, after per-account denials: an account at
ceiling `borderline` denied `nsfw` reaches no more in `borderline` than in
`normal`, so switching between them is free even though the mode is
nominally wider.

### `POST /api/auth/access-mode`

Change the active access mode without logging out.

```json
{ "mode_id": "...uuid...", "password": "...only when widening..." }
```

| Answer | When |
|---|---|
| **200** + the `access_mode` cookie set or cleared | narrowing, or widening with the right password |
| **401** `{detail, requires_password: true}` | widening with no password, so the SPA prompts rather than guessing |
| **401** | widening with the wrong password |
| **404** | a mode above this account's ceiling, *and* a mode that does not exist - identical answers, because which modes exist is not the caller's business. Deliberately **not** flagged `requires_password`: it is not a password problem, and saying so would invite a prompt that cannot help |
| **401** | a guest: no account, nothing to switch between |

**A switched-to mode is temporary.** Switching to any mode other than the
account's default sets the `access_mode` cookie: a browser-session cookie (no
`max_age`, so closing the browser drops it) holding a signed token. A mode
**wider** than the default - one showing anything the default hides, the same
test that asks for the password - expires `ACCESS_MODE_OVERRIDE_MINUTES` (60)
after the switch; any other lasts as long as the login. Neither outlives the
login. Switching to the default clears it. Either way out, the session is back
in the default mode.

**The login cookie is not reissued.** A switch cannot extend the session:
minting a fresh month-long login on each switch would make toggling between two
modes an unlimited session-extension oracle, and the lifetime is flat with no
refresh flow - revocation can end a session early, never extend one.

### `/api/access-modes` — admin (`admin.authz`)

The object axis. A role answers *what may this account do*; an access mode
answers *which objects can it reach in this session*. The four modes, their
order and what each shows are fixed in code (`app/services/rbac/seed_modes.py`,
`app/services/rbac/labels.py`), so this router reads them and edits only a
mode's name, description and display order. There is no route that creates,
deletes or regrants a mode.

| Method | Path | Notes |
|---|---|---|
| GET | `/api/access-modes/` | Every mode as `AccessModeResponse` (`system_id`, `key`, `label`, `description`, `sort_order`, `is_system`, `label_keys`, `field_group_keys`, `user_count`, `rank`), ordered by `sort_order`. `label_keys` and `field_group_keys` are **derived** from the mode's key — the same derivation a session in the mode resolves with — and read-only: `unrestricted` lists every label row, the others the labels whose lowest mode is at or below them. `rank` is the mode's place in `MODE_ORDER`, `safe` 0 to `unrestricted` 3; null for a mode outside it, which no ceiling reaches. `user_count` is the number of accounts whose ceiling reaches the mode. |
| GET | `/api/access-modes/{id}` | One mode, the same shape. 404 if it does not exist. |
| PATCH | `/api/access-modes/{id}` | `label`, `description`, `sort_order`. Not `key` — the key is what the derivation, the ceiling and the anonymous policy read — and nothing about the anonymous policy: a logged-out visitor always resolves the `safe` mode, by key, and no endpoint can move it. `is_system` is never settable. |

`PATCH` calls `cache.bump()`.

### `PUT /api/users/{id}/access-modes` — admin (`admin.authz`)

Replaces an account's whole object axis - ceiling, login default and denials -
in one payload. `ceiling` and `default` are mode keys.

```json
{ "ceiling": "borderline", "default": "normal",
  "denied_label_keys": [], "denied_field_group_keys": [] }
```

A shared account's ceiling and default are set here like any account's.
**409** on the admin account (`The admin account has no mode.`): its ceiling and
default are NULL, also re-asserted on every boot, because it reads no
catalogue. **422** for
an unknown key, for exactly one of `ceiling` / `default` null, and
for a default ranked above the ceiling. **A denial naming something the
ceiling does not show is 422**, naming the strays, and asked of the ceiling's
derived sets: the ceiling is an upper bound, so such a denial subtracts nothing
in any mode the account can use and storing it would be a no-op that reads
like a setting. A denial applies in every mode the account uses. **Both null
is allowed**: an account with no mode resolves the empty object set, which is
fail-closed and a legitimate way to park somebody. Nothing is written unless
the whole payload is accepted.

`ManagedUserResponse` carries `mode_ceiling`, `mode_default`,
`denied_label_keys` and `denied_field_group_keys`, so the admin page reads one
source and this endpoint returns the same shape.

**A new account starts at ceiling `normal`, default `normal`**
(`POST /api/users/`, from the columns' default).

### `/api/roles` — admin

| Method | Path | Notes |
|---|---|---|
| GET | `/api/roles/` | Roles with their grants and user counts. |
| GET | `/api/roles/catalog` | Every grantable permission, grouped by family — **five of them** (`admin`, `manage`, `media_type`, `self`, `view`) with human labels. The role editor is built from this, so its checkboxes cannot drift from what the write path accepts. `field_group` and `label` are deliberately absent: they are the access-mode axis, and a role cannot express "minus this label" because permission resolution is a union. |
| GET | `/api/roles/{id}` | |
| PATCH | `/api/roles/{id}` | Label, description, sort order. `name` is not editable — code reads every role by name. |
| PUT | `/api/roles/{id}/permissions` | **Replaces the whole set**, the same contract as `PUT /api/credits/...`. 422 on an unknown permission; 409 on a payload that disagrees with the role's locks (below). |

**There are exactly five roles** — `admin`, `super`, `user`, `guest`,
`shared` — and no route creates or deletes one: `POST /api/roles/` and
`DELETE /api/roles/{id}` do not exist. `RoleResponse` carries `name`,
`label`, `description`, `sort_order`, `system_id`, `permissions`,
`user_count`, `locked_on` and `locked_off`.

**409**: a `PUT /permissions` payload that holds a locked-off grant or drops
a locked-on one — anything beyond a read on `guest`, for one, since anonymous
requests resolve to it. The `admin` role's row is locked in every cell — its
seven grants on, everything else off — so any change to it is 409, and only
its own set saves. The table is
[authorization.md](authorization.md#locked-grants).

### `/api/users` — admin

Accounts are created here, or registered through an invite link issued here (`POST /api/auth/register`) and then approved or declined here.

A **new** username passes `validate_new_username` - 3 to 32 of lowercase
letters, digits, `-` and `_`, and never `admin` or `guest` inside it - and a
**new** password passes `validate_new_password` - not empty, at most 72 UTF-8
bytes. A refusal is **422** whose `detail` is the sentence to show. Names
already stored are not re-checked. Uniqueness ignores case.

| Method | Path | Body / notes |
|---|---|---|
| GET | `/api/users/` | Optional `status` (`pending` / `active` / `disabled`) narrows the list - `?status=pending` is the pending registrations. Every account (or every one with that status) as `ManagedUserResponse` (`id`, `username`, `role_id`, `role_name`, `status`, `mode_ceiling`, `mode_default`, `denied_label_keys`, `denied_field_group_keys`, `open_request_limit`, `feature_quotes_memes`, `feature_favourites`, `feature_music_status`, `feature_mod_status`). `open_request_limit` is how many open requests the account may hold, null for no limit. The four `feature_*` booleans are the account's feature switches as stored. Passwords never leave the server. |
| POST | `/api/users/` | `ManagedUserCreate` (`username`, `password`, `role_id`). 201, `status` `active`. The role must be `user` or `super`: any other role is **422** (`An account's role is either user or super.`). The account's `open_request_limit` is its role's default — 15 for `user`, none for `super` (10 for `shared`, which only the seed's shared accounts hold). 409 on a username taken ignoring case, 422 on an unknown role or a username or password the checks refuse. |
| PATCH | `/api/users/{id}` | `ManagedUserUpdate` — any of `username`, `password`, `role_id`, `status` (`active` / `disabled`; anything else 422), `open_request_limit` (an integer ≥ 0, or null for no limit; negative is 422), `feature_quotes_memes`, `feature_favourites`, `feature_music_status`, `feature_mod_status` (booleans; one left out is untouched). Switching a feature **on** for an account whose role, after this save, is not `user` or `super` — the admin account, a shared account — is **409** `Only a user or super account can have a feature switched on.`; switching one off is always allowed, and a role change between `user` and `super` keeps the switches. Setting a password **ends the account's sessions**, and so does disabling it; enabling does not revive them. A rename keeps them: a login token names the account by id, the caller's own included. A `role_id` change must move the account to `user` or `super` (anything else **422**), and is **409** on an `admin` or `shared` account — the admin's own included — with `The admin account's role is fixed.` / `A shared account's role is fixed.`; it resets the limit to the new role's default unless the same body sets `open_request_limit`. Setting a shared account's password is allowed — it is how the admin hands one out. A non-null limit on a `super` account — or on an account this save moves to `super` — is **422**: super's limit is fixed at none. 409 if the new username is taken, if you disable yourself (`You cannot disable yourself.`), or if the account is `pending` (approved or declined, not edited). |
| POST | `/api/users/{id}/reset-link` | No body. **200** `{link, expires_at}` - a one-time password reset link, valid 24 hours, returned **once** (only a hash is stored). Issuing one deletes the account's unspent reset links. **409** for an account that is not `active` or whose role is `shared`; 404 for an unknown id. |
| POST | `/api/users/invites` | No body. **200** `{link, expires_at}` - a one-time invite link (`/register?code=...`), valid 24 hours, returned **once**. Open invites do not void one another. |
| POST | `/api/users/{id}/approve` | `RegistrationApproval` - `role_id` (optional; `user` or `super`, default `user`), `ceiling_mode` and `default_mode` (default `normal` / `normal`). Makes a `pending` account `active` with the role's request limit; returns `ManagedUserResponse`. **422** for any other role, for `unrestricted` as either mode, or a pair the ceiling rules refuse; **409** for an account that is not `pending`. |
| POST | `/api/users/{id}/reject` | No body. **204**: deletes a `pending` account; its invite stays spent. **409** for an account that is not `pending`. |
| DELETE | `/api/users/{id}` | **204**. Deletes the account with its list rows, ratings, plans, seasonal ratings, followed orders, game copies and choices, personal notes and marks, and favourites; its requests, uploaded images, and the catalogue notes, quotes and memes it wrote stay with no author (`author_id` null). Its sessions end at once. 409 if you are deleting yourself, the admin account (`The admin account cannot be deleted.`), or a shared account (`A shared account cannot be deleted. Disable it instead.`). |

Create, a `PATCH` that changes something, `PUT …/access-modes`, delete, approve and reject each write one Data Control Log row after they commit: `Account` / `Create Account`, `Edit Account`, `Delete Account`, `Approve Registration`, `Decline Registration`, Manual, Success, with `{account, by}` and, on an edit, `changed` - the settings it changed, never a value - in `details_json` ([data-actions.md](data-actions.md)). A refused request writes none.

### `/api/content-labels`

**Labels are defined in code** (`app/services/rbac/labels.py`), with the
lowest mode that shows each, so there is no route that creates, renames or
deletes one. What this router serves is the read-only label reference and the
assignment of labels to entries and to the three grouping tiers —
collections, franchises and series. No other record carries labels: a
person, studio or publisher has a [content rating](#content-rating) instead. The reference is readable with
`admin.authz` **or** `manage.catalog` — the admin reads it to see what a mode
restriction does, `super` because `super` is the one attaching labels, and the
Add/Modify picker draws from it. Assignment is `manage.catalog`: putting a
label on something is a catalogue edit, submitted by the Add and Modify forms
along with the rest of the record.

| Method | Path | Gate | Body / notes |
|---|---|---|---|
| GET | `/api/content-labels/` | either | The label reference: every label row as `ContentLabelResponse`, in the code's order (`CONTENT_LABELS`) — `system_id`, `key`, `label`, `description`, `sort_order`, the last three read from the code by key (the row holds only `system_id` and `key`); `lowest_mode`, the lowest mode that shows it; `modes`, the keys of every mode that shows it, narrowest first; `also_carries`, `["nsfw"]` for a label that brings `nsfw` (`brings_nsfw` in `app/services/rbac/labels.py`: today every label but `nsfw`) and `[]` otherwise; `entry_count`, `collection_count`, `franchise_count` and `series_count`, how many entries, collections, franchises and series carry it directly (a group's label is not counted again on what it cascades to). `modes` and `also_carries` are generated from the code, not stored. A row the code does not name comes last, its `label` its key, `description` null, `lowest_mode: null` and `modes: ["unrestricted"]`. 401 for a session holding neither gate. |
| GET | `/api/content-labels/entry/{media_type}/{entry_id}` | `manage.catalog` | The label keys this entry carries. |
| PUT | `/api/content-labels/entry/{media_type}/{entry_id}` | `manage.catalog` | `{"label_keys": [...]}` — replaces the set. 400 on an unknown media type, 404 on a missing **or hidden** entry, 422 on an unknown label, 422 on a gated entry whose new set lacks its required label - `h-comic` on an h-comic, `h-game` on an h-game - and 422, naming the label and the type, on a set naming a gated label the type may not carry: an entry carries only its own type's gated label, and an ungated entry none (both checked before anything is deleted). |
| GET | `/api/content-labels/collection/{collection_id}` | `manage.catalog` | The label keys this collection carries — its own, sorted. 404 "Collection not found." on a missing or hidden collection. |
| PUT | `/api/content-labels/collection/{collection_id}` | `manage.catalog` | Same body and same answers as the entry PUT, less the media type and the gated-type rule. A collection's labels hide the collection, **every franchise in it, their series and every entry under them**. |
| GET | `/api/content-labels/franchise/{franchise_id}` | `manage.catalog` | The label keys this franchise carries. |
| PUT | `/api/content-labels/franchise/{franchise_id}` | `manage.catalog` | Same body and same answers, one tier up. A franchise's labels hide the franchise, **its series and every entry in it** — not its collection. 422 on a franchise whose type includes a gated type (`H-Comic`, `Hentai`, `H-Game`) when the new set lacks that type's label. |
| GET | `/api/content-labels/series/{series_id}` | `manage.catalog` | The label keys this series carries. 404 "Series not found." on a missing or hidden series. |
| PUT | `/api/content-labels/series/{series_id}` | `manage.catalog` | Same body and same answers as the collection PUT. A series' labels hide the series **and every entry in it** — not its franchise or its sibling series. |

Every assignment surface binds to the read: a thing the caller's active mode
cannot see answers 404, so a narrowed editor cannot clear the label that is
hiding it.

**A label that brings `nsfw` is stored with `nsfw`.** Each label says in the
code whether it brings it (`brings_nsfw`); every label but `nsfw`
does. A PUT of an entry's or a group's labels adds `nsfw` beside such a
label, and answers **422** when it would drop `nsfw` while one stays;
dropping every label at once is allowed. `also_carries` on the reference states the same rule per
label.

### What gating touches

Read routes that consult the viewer: the twelve media list/detail routes
(`_factory.py`), `/api/search`, `media_resolver.resolve_entries`,
quote (list/grouped/by-id), meme (list/grouped/by-id), `media_relation`
(`/for-entry`, the scope listing, and `/graph`), `order` (`/lists/{id}`,
`/candidates`), `plan_next`, `credits`, `notes`, and the `credit_count` on
person and studio. Field groups the mode lacks are stripped from a copy of the
row before serialisation. Group and entity ratings, tier expectations and
book unit ratings and remarks are the viewer's own, attached per request
(`docs/authorization.md`).

The gaps accepted rather than closed, and why covers are not among them, are
[authorization.md](authorization.md#accepted-residuals).
