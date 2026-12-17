# Data model: books and comics

Last verified: 2026-12-16

## `manga`

Manga, manhwa, manhua. Model: `Manga`. CHECKs: `ck_manga_release_date_iso`,
`ck_manga_end_date_iso`, `ck_manga_next_vol_release_date_jp_iso`,
`ck_manga_next_vol_release_date_tw_iso`. Manga has no unit table.

| Column | Type | Null | Default | Description |
|---|---|:-:|---|---|
| `manga_name_en` / `_cn` / `_roman` / `_jp` / `_alt` | String | yes | | |
| `region` | String | yes | | MANGA_REGIONS |
| `is_main` | String | yes | | |
| `serialization_status` | String | yes | | BOOK_SERIALIZATION_STATUSES, shared with book (comic keeps MANGA_SERIALIZATION_STATUSES, h-comic has H_COMIC_SERIALIZATION_STATUSES) |
| `vol_total` | Float | yes | | |
| `ch_total` | Float | yes | | |
| `mal_rating` | Float | yes | | |
| `mal_rank` | String | yes | | |
| `anilist_rating` | Integer | yes | | From AniList (queried as `MANGA`), keyed on `mal_id` - see [external-sources/anilist.md](../external-sources/anilist.md) |
| `anilist_rank` | Integer | yes | | AniList all-time rated rank |
| `anilist_popularity_rank` | Integer | yes | | AniList all-time popularity rank |
| `release_date` / `end_date` | String | yes | | |
| `next_vol_release_date_jp` / `next_vol_release_date_tw` | String | yes | | When the next volume comes out in Japan and in Taiwan, in the partial-ISO release format. Entered by hand; Future Releases lists the manga while either is still ahead, and the detail page shows both whatever the date |
| `anime_studio` | String | yes | | Studio of the anime adaptation (plain text) |
| `mal_id` | Integer | yes | | Derived from `mal_link` (`MAL_MANGA_ID_PATTERN`) |
| `mal_link` | String | yes | | |

Virtual: `read_next`, `to_reread`, `display_name`,
`author_plot` / `author_draw` / `publisher_tw` / `serialization_platform` /
`genre_main` / `genre_sub` / `label` link fields. `serialization_platform` is
a `TagField` shared with `book` (`app/utils/credit_roles.py`), not a column.
`publisher_tw` is the response/sheet attribute name only: the value behind it
is a `publisher` **credit**, not a tag.

## `book`

Books: light novels, novels, web novels, short-story collections, guides and
setting books - see BOOK_TYPES. Model: `Book`. CHECKs:
`ck_book_media_type`, `ck_book_release_date_jp_iso`,
`ck_book_release_date_tw_iso`, `ck_book_end_date_iso`. Progress counts are
**Float** so half-volumes can be recorded. Per-volume, arc, story and chapter
names live in `book_unit` rows, one per unit.

| Column | Type | Null | Default | Description |
|---|---|:-:|---|---|
| `book_name_en` / `_cn` / `_roman` / `_jp` / `_alt` | String | yes | | |
| `region` | String | yes | | BOOK_REGIONS (歐美 / 日本 / 中國 / 韓國 / 台灣) |
| `type` | String | yes | | BOOK_TYPES (小說 / 輕小說 / 網路小說 / 短篇集 / 指南/設定集 / 其他); also selects which `book_unit.unit_kind`s the editor offers - see `entry-types.md` - and which books Statistics' Novel section counts |
| `version` | String | yes | | Edition (free text) |
| `is_main` | String | yes | | |
| `anime_studio` | String | yes | | The studio that animated the book's adaptation, as `manga.anime_studio`: a plain column, not a credit |
| `serialization_status` | String | yes | | BOOK_SERIALIZATION_STATUSES (未出 / 連載中 / 連載中 (不穩定) / 連載中 (有生之年) / 停更 / 可能更多 / 完結 / 腰斬), shared with manga |
| `vol_total_original` | Float | yes | | Volumes in the original run (JP/KR). Not derived - `book_unit` volume rows are optional enrichment and never feed this column ([R07](../business-logic/R07-counts-and-totals.md#book-arc-and-chapter-totals)) |
| `vol_total_tw` | Float | yes | | Volumes published in Taiwan. Same rule: never derived from `book_unit` rows |
| `arc_total` | Float | yes | | Arcs in the work. Typed or filled from an external source, never derived from the `book_unit` arc rows (a book's unit information is often incomplete); null on every volume-only type (see below) |
| `ch_total` | Float | yes | | Chapters in the work. Same rule: never the sum of the arc rows' `ch_count`; null on every volume-only type |
| `mal_rating` | Float | yes | | |
| `mal_rank` | String | yes | | |
| `anilist_rating` | Integer | yes | | From AniList (queried as `MANGA`), keyed on `mal_id` - see [external-sources/anilist.md](../external-sources/anilist.md) |
| `anilist_rank` | Integer | yes | | AniList all-time rated rank |
| `anilist_popularity_rank` | Integer | yes | | AniList all-time popularity rank |
| `release_date_jp` | String | yes | | The original's first publication; MAL and Open Library fill it |
| `release_date_tw` | String | yes | | The Taiwanese edition's first publication; when blank, Open Library's fill copies the JP date into it |
| `end_date` | String | yes | | |
| `mal_id` | Integer | yes | | |
| `mal_link` | String | yes | | |
| `openlibrary_id` | String | yes | | Open Library work id (`"OL5738148W"`). **String**, unlike `comicvine_id`'s `Integer` - the trailing letter distinguishes a work (`OL…W`) from an edition (`OL…M`) or an author (`OL…A`), which a bare integer would discard |
| `openlibrary_link` | String | yes | | The pasted Open Library work URL; `openlibrary_id` is derived from it |

Virtual: `read_next`, `to_reread`, `display_name`,
`author` / `illustrator` / `publisher_tw` / `serialization_platform` /
`genre_main` / `genre_sub` / `label` link fields (`publisher_tw` is the header a `publisher` credit is written under -
see manga above), `units`
(`List[BookUnitResponse]`, populated via `selectinload`).

## `book_unit`

One volume, arc, story or chapter belonging to exactly one `book`. Model:
`BookUnit`. One row holds both languages' names, so the CN and EN names of a
volume cannot drift out of alignment the way two parallel lists matched by
position could. CHECKs: `ck_book_unit_kind` (`unit_kind` in
`volume, arc, story, chapter`), `ck_book_unit_ch_count_arc_only`
(`ch_count` is non-NULL only when `unit_kind = 'arc'`),
`ck_book_unit_release_date_jp_iso`, `ck_book_unit_release_date_tw_iso`. Index
`ix_book_unit_book_kind_position` on `(book_id, unit_kind, position)`.

| Column | Type | Null | Default | Description |
|---|---|:-:|---|---|
| `system_id` | UUID | no | uuid4 | PK |
| `book_id` | UUID | no | | FK `book.system_id` ON DELETE CASCADE |
| `unit_kind` | String | no | | `volume`, `arc`, `story` or `chapter` - see BOOK_UNIT_KINDS_BY_TYPE in options.md |
| `position` | Float | no | | Order within the book. **Not unique** - the editor renumbers every row after a drag, and a unique constraint could fire mid-save while two rows briefly share a value |
| `unit_key` | String | yes | | Explicit label (e.g. a volume subtitle's short code). When blank, the display key falls back to `"{prefix} {position}"` (`unit_display_key` / `unitDisplayKey`) |
| `name_cn` / `name_en` | String | yes | | |
| `ch_count` | Float | yes | | Chapters in this arc. Meaningful only on `unit_kind = 'arc'` rows (guarded by the CHECK); the sole source of `book.ch_total` and each reader's `user_media_list.ch_fin` |
| `release_date_jp` / `release_date_tw` | String | yes | | The unit's own publication, the original's and the Taiwanese edition's, in the partial-ISO release format. Allowed on every kind and entered by hand. There is no per-unit release status: Future Releases lists a unit while either date is still ahead |
| `cover_image_file` | String | yes | | The unit's cover: the image library's mirror column for owner type `book-unit` (`MIRROR_COLUMNS`), written on attach and clear and never by the `units` write. Always an uploaded `library/...` key - nothing downloads a unit cover |
| `created_at` / `updated_at` | DateTime | yes | now | |

Written through `POST`/`PUT`/`PATCH /api/book` via the `units` payload key
(popped out before the row is touched, see `MediaTypeSpec.nested_collections`);
reconciled by `write_book_units` (rows with a `system_id` are updated, rows
without are inserted, rows the payload omits are deleted; a unit's two
release dates are written from the payload, its cover is not). Every
create/update/patch write runs `derive_book_catalog`, which clears a
volume-only type's chapter and arc totals and otherwise leaves every total as
typed, and `derive_book_list`, which recomputes a reader's `ch_fin` and
normalises their `arc_fin`/`ch_fin_in_arc`. Rules:
[R07](../business-logic/R07-counts-and-totals.md#book-arc-and-chapter-totals),
[R12](../business-logic/R12-personal-tracking.md#book-progress-through-arcs-and-chapters).

Both read `type` first. On a **volume-only type** - one
whose only allowed `unit_kind` is `volume`, i.e. `輕小說` and `小說`
(`BOOK_VOLUME_ONLY_TYPES` in `app/utils/constants.py`) - it derives nothing
and instead blanks all five chapter and arc columns: `arc_total` and
`ch_total` to null, `arc_fin`, `ch_fin` and `ch_fin_in_arc` to `0`. The volume
columns are untouched. This holds on every write path, so a chapter value
cannot re-enter from a sheet Pull or a Fill.

A unit's `my_rating` and `remark` are NOT columns here: they are one
reader's grade of and note on one volume or arc and live in
[`user_book_unit_rating`](personal-data.md#user_book_unit_rating). They are served
as `my_rating` and `remark` on each unit of a book's response, filled with
the viewer's own; the `units` write does not carry them.

## `comic`

Western comic runs, Marvel-focused; one row is one numbered run. Model:
`Comic`. CHECKs: `ck_comic_release_date_iso`, `ck_comic_end_date_iso`.
`display_name` leads with **EN** (Western comics are known by their English
titles).

| Column | Type | Null | Default | Description |
|---|---|:-:|---|---|
| `comic_name_en` / `_cn` / `_alt` | String | yes | | |
| `volume_label` | String | yes | | Run designator: "Vol. 5", "(2018)", "Legacy". Free text - Marvel run labels are not consistently numbered. |
| `comic_type` | String | yes | | COMIC_TYPES (Ongoing / Limited / One-Shot / Annual) |
| `release_date` / `end_date` | String | yes | | |
| `issue_total` | Float | yes | | Also the entry's own size-bucket measure |
| `serialization_status` | String | yes | | Same idiom as manga/book; no dedicated tuple in `constants.py` |
| `read_order` | Float | yes | | |
| `comicvine_id` | Integer | yes | | Derived from `comicvine_link` by Fill, or written beside it by the Add tab's Comic Vine picker; what Fill fetches on and what duplicate detection treats as conclusive |
| `comicvine_link` | String | yes | | |

Virtual: `read_next`, `to_reread`, `display_name`,
`writer` / `artist` / `publisher` / `imprint` / `continuity` / `era` /
`events` / `genre_main` / `genre_sub` / `label` link fields. `publisher` is a
credit, not a tag.
