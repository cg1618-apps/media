# Personal data

Last verified: 2026-12-16

`user_media_list` is **one wide, null-heavy table** rather than twelve per-type
ones. Twelve
tables would mean twelve models, twelve migrations, twelve joins in every list
query, and a `media_type` switch at every call site - to buy column-level
tidiness on a table nobody queries by column. One table means one join, one
service (`app/services/domain/user_list.py`), and `LIST_FIELDS` as the single
place that says which keys a type actually owns. The cost is real: a game row
carries `ch_fin_in_arc` as NULL forever. It is cheaper than the alternative.

`user_book_unit_rating` exists because a book *unit* is not a media entry.
`user_media_list` is keyed by `media_id`, so a per-unit rating has nowhere to
sit on it; a two-column join table is the smallest thing that is correct.

`user_rating` holds the same kind of opinion for the rows that are not media
entries either: the grouping tiers and the five entities (person, studio,
publisher, character, character identity). `user_highlight_group_order` holds
one account's order of an h-comic's or h-game's highlight groups. `user_favorite`
holds which quotes and memes an account favours.

## `user_media_list`

One person's relationship with one media entry: what they think of it, how far they
got, and when they finished. Model: `UserMediaList`
(`app/models/user_media_list.py`).

Keyed by `(user_id, media_id)` - `uq_user_media`. `media_id` points at the
[`media` supertable](../data-model.md#the-media-supertable), not at a detail table, so one row
shape serves all twelve types and a deleted entry takes its list rows with it.

Every progress count here is a Float, as is every progress total on the
entries (`ep_total`, `ep_previous`, `issue_total`, `page_total`, `vol_total`,
`ch_total`): a viewer can be 2.5 episodes or 17.5 chapters in. The one whole
number among them is `vol_fin_page`, a page. Rules:
[R07](../business-logic/R07-counts-and-totals.md#fractional-counts).

| Column | Type | Null | Default | Description |
|---|---|:-:|---|---|
| `system_id` | UUID | no | uuid4 | PK |
| `user_id` | UUID | **no** | | FK `users.id` ON DELETE CASCADE. Deleting a user removes their whole list and nothing else. |
| `media_id` | UUID | **no** | | FK `media.system_id` ON DELETE CASCADE |
| `status` | String | **no** | per type | The one status column for all twelve types. Translated to and from `watching_status` / `reading_status` / `playing_status` by `STATUS_FIELD`; the default comes from `DEFAULT_STATUS`. |
| `my_rating` | String | yes | | MY_RATINGS - a letter grade, never a number |
| `completed_at` | DateTime | yes | | The latest finish, with its time of day. Stamped by `apply_list_completion_timestamp` on a tracker write (Mark completed, `PUT /api/me/list`, a finish by count); restored as stored by Pull All. A write sending it takes `YYYY-MM-DD` or `YYYY-MM-DDTHH:MM[:SS]` only. When it is set: [R12](../business-logic/R12-personal-tracking.md#completed-date-and-paused-at) |
| `my_watch_day` | String | yes | | WEEKDAYS. Anime only. |
| `ep_fin` | Float | yes | | anime, tv_shows, cartoons, hentai |
| `time_fin` | String | yes | | **Paused at**: where playback stopped - `1:10:00` into a movie, `14:35` into the episode after `ep_fin`. The six watching types (anime, anime_movies, movies, tv_shows, cartoons, hentai). Free text, never parsed; stored stripped, a blank as NULL (`clean_time_fin`). Which episode it belongs to is `ep_fin`'s job, not this column's. When it is cleared: [R12](../business-logic/R12-personal-tracking.md#completed-date-and-paused-at) |
| `vol_fin` | Float | yes | | manga, book |
| `vol_fin_page` | Integer | yes | | manga |
| `ch_fin` | Float | yes | | manga, book, h_comic (KR; cleared on JP) |
| `arc_fin` | Float | yes | | book |
| `ch_fin_in_arc` | Float | yes | | book - the two-stage cursor's second stage |
| `progress_display` | String | yes | | book |
| `issue_fin` | Float | yes | | comic |
| `page_fin` | Float | yes | | h_comic (JP; cleared on KR) |
| `usefulness` | String | yes | | h_comic, h_game, hentai. H_COMIC_USEFULNESS, a fixed choice checked on change; personal for the reason `my_rating` is |
| `is_pinged` | Boolean | **no** | false | **Pinged**: the entry is drawn in the dashboard's Pinged division, whatever its status. The nine ordinary types; the gated three do not own the key. An entry with no row reads `false`, and a `null` written through `PUT /api/me/list` stores `false`. |
| `created_at` / `updated_at` | DateTime | yes | now | |

**Which keys a type owns** is `LIST_FIELDS`, not this table's shape. A write
naming a key the type does not own is left in the catalogue half deliberately,
so it hits the model and raises the usual unknown-column error instead of
being silently swallowed into a list row where it means nothing.

**Reading zero and never opening it are the same thing.** `vol_fin`,
`vol_fin_page`, `ch_fin`, `arc_fin`, `ch_fin_in_arc`, `issue_fin` and
`page_fin` are nullable, and an entry with no list row - or a row holding
NULL - reads them back as `0` (`LIST_FIELD_DEFAULTS`) rather than None. NULL
is a value these columns do hold: the Add and Modify forms send a blank
finished count as `null` ("not recorded") on every type, and the manga, book,
comic and h-comic schemas accept it (`Optional[...] = 0`) on `POST`, `PUT`
and `PATCH`. `ep_fin` is deliberately excluded from the read-back-as-`0`
rule: None is a value it reads back as on anime, TV shows, cartoons and
hentai. Its schemas declare it `Optional[float] = 0`, and a blank one is sent
as `null` too.

## `user_highlight_group_order`

One account's order of the highlight groups on one h-comic or h-game - the
groups `h_comic_highlights` / `h_game_highlights` draw, one per female
character name. Model: `UserHighlightGroupOrder`
(`app/models/user_highlight_group_order.py`). Keyed by `(user_id, media_id)` -
`uq_user_highlight_group_order`.

| Column | Type | Null | Default | Description |
|---|---|:-:|---|---|
| `system_id` | UUID | no | uuid4 | PK |
| `user_id` | UUID | **no** | | FK `users.id` ON DELETE CASCADE, indexed |
| `media_id` | UUID | **no** | | FK `media.system_id` ON DELETE CASCADE, indexed - the h-comic's or h-game's `system_id`, which is its `media` row's |
| `group_order` | JSONB | **no** | | A list of distinct, non-blank female character names, read and written whole. Names absent from it render after it, in first-appearance order |
| `created_at` / `updated_at` | DateTime | yes | now | |

An empty or cleared order is **not stored**: `write_group_order`
(`app/services/domain/highlight_group_order.py`, used by
`PUT /api/me/highlight-group-order/{media_id}` and the old-sheet carry in
`legacy_personal.py`) deletes the row. `attach_group_orders` puts the
viewer's order back on each h-comic and h-game as `highlight_group_order`, a
plain class attribute defaulted to `None` (`app/models/__init__.py`), one
query per page. When an h-comic's region becomes JP every account's row for
it is deleted (`drop_jp_group_orders`, in the registry's `progress_hook`, which every
write runs, and in `enforce_h_comic_invariants`).

## `user_book_unit_rating`

One reader's grade of, and remark on, one book unit. Model: `UserBookUnitRating`
(`app/models/user_book_unit_rating.py`). Keyed by `(user_id, unit_id)` -
`uq_user_book_unit`.

| Column | Type | Null | Default | Description |
|---|---|:-:|---|---|
| `system_id` | UUID | no | uuid4 | PK |
| `user_id` | UUID | **no** | | FK `users.id` ON DELETE CASCADE |
| `unit_id` | UUID | **no** | | FK `book_unit.system_id` ON DELETE CASCADE |
| `my_rating` | String | yes | | MY_RATINGS |
| `remark` | Text | yes | | The reader's own note on the unit |
| `created_at` / `updated_at` | DateTime | yes | now | |

A row holding neither a rating nor a remark is **not stored**:
`write_unit_rating` (`app/services/domain/book_unit_writer.py`, used by
`PUT /api/me/book-units/{unit_id}` and the old-sheet carry in
`legacy_personal.py`) deletes an
existing one rather than keeping it holding None, so "never graded" and
"graded, then cleared" do not become two different states.
`attach_unit_ratings` puts both values back on each unit for the reader, one
query per page.

## `user_rating`

One account's rating of one collection, franchise, series, character,
character identity, person, studio or publisher, and for a tier its expectation. Model:
`UserRating` (`app/models/user_rating.py`).

| Column | Type | Null | Default | Description |
|---|---|:-:|---|---|
| `system_id` | UUID | no | uuid4 | PK |
| `user_id` | UUID | **no** | | FK `users.id` ON DELETE CASCADE, indexed |
| `collection_id` / `franchise_id` / `series_id` / `character_id` / `person_id` / `studio_id` / `publisher_id` / `identity_id` | UUID | yes | | The owner: one FK per owning table (`identity_id` to `character_identity`), each to its `system_id` ON DELETE CASCADE and indexed. Exactly one is set |
| `my_rating` | String | yes | | MY_RATINGS |
| `expectation` | String | yes | | FRANCHISE_EXPECTATIONS; tiers only |
| `created_at` / `updated_at` | DateTime | yes | now | |

Constraints: `ck_user_rating_one_owner` (`num_nonnulls` of the eight owner
columns `= 1`); `ck_user_rating_expectation_on_tier` (an `expectation` only
when the owner is a collection, franchise or series);
`uq_user_rating_owner` UNIQUE (`user_id`, the eight owner columns) **NULLS
NOT DISTINCT**, since seven of the eight are NULL on every row.

A row holding neither value is **not stored**: `write_rating`
(`app/services/domain/user_rating.py`) deletes it, as
`user_book_unit_rating` does. `attach_ratings` puts the viewer's values back
on each row as `my_rating` and the tier's `collection_expectation` /
`franchise_expectation` / `series_expectation`, one query per page; they are
plain class attributes defaulted to `None` (`app/models/__init__.py`), not
columns, so they cannot be filtered or sorted on in SQL. A merge of two
characters, people, studios, publishers, collections, franchises or series
moves the loser's rows to the survivor for every account that has none there
(`merge_user_ratings`); the survivor's own rating wins.

## `user_favorite`

One account's favourite quote or meme. Model: `UserFavorite`
(`app/models/user_favorite.py`).

| Column | Type | Null | Default | Description |
|---|---|:-:|---|---|
| `system_id` | UUID | no | uuid4 | PK |
| `user_id` | UUID | **no** | | FK `users.id` ON DELETE CASCADE, indexed |
| `quote_id` | UUID | yes | | FK `quote.system_id` ON DELETE CASCADE, indexed |
| `meme_id` | UUID | yes | | FK `meme.system_id` ON DELETE CASCADE, indexed |
| `created_at` / `updated_at` | DateTime | yes | now | |

Constraints: `ck_user_favorite_one_item` (`num_nonnulls(quote_id, meme_id)
= 1`); `uq_user_favorite_quote` UNIQUE (`user_id`, `quote_id`) and
`uq_user_favorite_meme` UNIQUE (`user_id`, `meme_id`) - the NULL in the
other column keeps a quote row and a meme row from colliding.

A row exists only while the item is a favourite: `write_favorite`
(`app/services/domain/user_favorite.py`) deletes it on clearing.
`attach_favorites` puts the viewer's answer back on each quote and meme as
`is_favorite`, one query per page, and only for an account holding the
`favourites` feature; it is a plain class attribute defaulted to `False`
(`app/models/__init__.py`), not a column. The `is_favorite` list filter is
a subquery on this table for the viewer. Deleting the quote, the meme or the
account deletes the row.
