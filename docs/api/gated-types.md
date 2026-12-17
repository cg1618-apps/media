# API: gated types

Last verified: 2026-12-16

Three types every entry of which carries one content label: `h-comic`,
`hentai`, `h-game`. A session whose mode lacks the label (every mode but
`unrestricted`) gets **404** on the detail route and never finds an entry in
the list or in search
([authorization/shared-and-gated.md](../authorization/shared-and-gated.md#gated-types)).

Each has the routes in
[API: what every media entry route shares](media-entry-routes.md). On top of
them, on all three:

- **Extra routes** (`/search-…`, `/mal-prefill`, `/igdb-names`) need `manage.catalog` **and a mode that shows the type**; any other session gets **404**, as for a route that does not exist. Otherwise they answer as [Add-tab picker searches](search.md#add-tab-picker-searches), [MAL prefill](search.md#mal-prefill) and [IGDB names](search.md#igdb-names) say.
- **The label is kept on.** Every write attaches the type's label if missing (`app/services/domain/gated_labels.py`).
- **Franchise.** An entry auto-resolves only into a franchise of the `restricted` family (`H-Comic`, `Hentai`, `H-Game`), so one named after an existing franchise of any of the three joins it, and otherwise auto-creates one of its own type, labelled. A `franchise_id` naming a franchise of another family is **422** on `POST`, `PUT` and `PATCH` — and so, the other way round, is a mainstream entry's `franchise_id` naming a restricted one ([entry-types.md](../entry-types.md)).
- **Fixed choices** are checked on change, `PATCH` included ([options.md](../options.md#fixed-choice-fields-refused-on-change)): a blank string reads as `null`, and a change to anything else unknown is 422.

## H-Comic — `/api/h-comic`

Adult comics. The single-entry Replace fills from Tenrai (keyed on `mal_id`),
fill-only ([external-sources/tenrai.md](../external-sources/tenrai.md)).

- **List params:** `franchise_id`, `series_id`, `reading_status`, `serialization_status`, `region`, `search_query` (matched against all five name columns).
- **`/complete`:** `reading_status = "Completed"`; `serialization_status` becomes `完結` unless it is `腰斬`; the region's counter reaches its total (`page_fin = page_total` on JP, `ch_fin = ch_total` on KR).

| Method | Path | What it does |
|---|---|---|
| `GET` | `/search-mal` | Searches MAL manga in the Hentai genre (`genres=12`), excluding light novels and novels. |
| `GET` | `/mal-prefill/{mal_id}` | The Add form's fields from one MAL manga record. |

**`region` is required** on `POST` (`HComicCreate`; `JP` / `KR`). On `PUT`
(`HComicUpdate`) it may be omitted, but not sent as `null` (422).

**Payload fields** (`HComicBase`): `franchise_id`, `series_id`,
`h_comic_name_en` / `_cn` / `_alt` / `_jp` / `_kr`, `region`, `originality`,
`animation_status`, `series_number`, `serialization_status`, `page_total`,
`ch_total`, `ch_behind`, `release_date`, `end_date`, `mal_id`, `mal_link`,
the personal `reading_status` (default `Might Read`),
`my_rating`, `page_fin`, `ch_fin`, `usefulness`, `completed_at`, the plan flags
`read_next` / `to_reread`, `cover_image_file`, `cover_image_focus`, and `sources`.
`region`, `originality`, `animation_status` and `usefulness` are fixed
choices; `region` may not be blank.

**Region.** Every write clears the columns the region does not use, whatever
the payload says (`app/services/domain/h_comic.py`):

- on KR: `originality`, `animation_status`, `series_number`, `page_total` and the reader's `page_fin`
- on JP: `ch_total`, `ch_behind` and the reader's `ch_fin`, and every account's highlight group order on the entry is deleted

**Derived `animation_status`.** While a JP entry has `adaptation` relations
from hentai entries, the served `animation_status` is derived - `Animated` if
any of those hentai is `Airing` or `Finished Airing`, otherwise `Announced` -
and `animation_status_source` is `"derived"`; otherwise it is the stored value
and the source is `"manual"` (`null` on KR). An entry with no region, or a
region off the list (older data, Pull), is never derived: it serves the
stored value as `"manual"`. On `POST` / `PUT` / `PATCH` while derived, sending the derived or the stored value changes nothing, and any other
value is **422**. See
[entry-types/per-type.md](../entry-types/per-type.md#h-comic-animation-status-attach_animation_status-appservicesdomainh_comicpy).

**`highlight_group_order`** is a response field only: the VIEWER'S own order
of the KR highlight groups (see
[systems/notes/highlights-and-guides.md](../systems/notes/highlights-and-guides.md#h-comic-highlights-h_comic_highlights)),
a list of female character names, or `null` for nobody signed in, for no
order, and always on a JP entry. It is written by
[`PUT /api/me/highlight-group-order/{media_id}`](personal.md#my-highlight-group-order--apime);
an entry write that sends it has the key ignored.

**Response model:** `HComicResponse` — the columns, the personal fields,
`display_name` (the display order: CN → EN → Alt → JP → KR), `public_id`, `content_labels`,
`sources`, `credit_refs`, `animation_status_source`, and the link fields
`illustrator`, `author`, `club`, `original_source`, `h_genre_plot`,
`h_genre_appearance`, `h_genre_relation`.

---

## Hentai — `/api/hentai`

Adult anime, one entry per episode.

- **List params:** `franchise_id`, `series_id`, `watching_status`, `airing_status`, `source_material`, `search_query` (matched against all five name columns).
- **Bodies:** `HentaiCreate`, `HentaiUpdate`.
- **`/complete`:** `watching_status = "Completed"`; `airing_status` becomes `Finished Airing` (the TV rule).

| Method | Path | What it does |
|---|---|---|
| `GET` | `/search-mal` | Searches MAL anime rated Rx (`rating=rx`). |
| `GET` | `/mal-prefill/{mal_id}` | The Add form's fields from one MAL anime record. |

**Payload fields** (`HentaiBase`): `franchise_id`, `series_id`,
`hentai_name_en` / `_cn` / `_roman` / `_jp` / `_alt`, `source_material`,
`originality`, `series_number`, `airing_status`, `release_date`, `mal_id`,
`mal_link`, the personal `watching_status` (default `Might Watch`),
`my_rating`, `usefulness`, `completed_at`, the plan flags `watch_next` /
`to_rewatch`, `cover_image_file`, `cover_image_focus`, and `sources`. `source_material`
(`HENTAI_SOURCE_MATERIALS`), `originality` (`H_COMIC_ORIGINALITY`),
`airing_status` (`AiringStatus`) and `usefulness` (`H_COMIC_USEFULNESS`) are
fixed choices.

**Response model:** `HentaiResponse` — the columns, the personal fields,
`display_name` (the display order: CN → EN → Roman → Alt → JP), `public_id`, `content_labels`,
`sources`, `credit_refs`, `studio_refs`, and the link fields `studio`,
`director`, `author`, `h_genre_plot`, `h_genre_appearance`, `h_genre_relation`.

---

## H-Game — `/api/h-game`

Adult games.

- **List params:** `franchise_id`, `series_id`, `playing_status`, `release_status`, `game_type`, `playstyle`, `language_availability`, `ownership` (the acting user's copies, as for game), `search_query` (all five name columns).
- **Bodies:** `HGameCreate`, `HGameUpdate`.
- **`/complete`:** `playing_status = "Completed"`; nothing on the catalogue side, as for game.
- **`DELETE`** takes the entry's `game_copy` rows with its `media` row.

| Method | Path | What it does |
|---|---|---|
| `GET` | `/search-igdb` | Game's IGDB search, under this route. |
| `GET` | `/igdb-names/{igdb_id}` | The CN and JP names IGDB holds for the picked game, as game's. |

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
their vocabularies ([options.md](../options.md)). `dialogue_audio`, `sound_effect`, `h_presentation`, `art_style`,
`h_art_style` and `platform` are lists over theirs,
de-duplicated and stored in vocabulary order, a stored value off the list
after the listed ones - `[]` is kept, and differs from `null`. Each is a fixed
choice, and a list field sent as anything but a list is **422**.

**`highlight_group_order`** is a response field only, the viewer's own order
of the highlight groups, as on h-comic; every h-game takes one.

**`note_section_marks`** is a response field only, and `not_needed_sections`
writes it, as on game.

**Response model:** `HGameResponse` — the columns, the personal fields,
`display_name` (the display order: CN → EN → Roman → Alt → JP), `public_id`, `base_game`
(`GameRef`), `copies` (the acting user's own) and the derived `ownership`,
`content_labels`, `sources`, `credit_refs`, `studio_refs` and the link fields
`studio`, `h_game_genre`, `h_game_theme`, `h_genre_plot`, `h_genre_appearance`,
`h_genre_relation`. `h_game_genre` and `h_game_theme` are h-game's own gated
vocabularies (`H Game Genre`, `H Game Theme`), written through the credits
endpoint under the same keys and never filled by a pipeline.
