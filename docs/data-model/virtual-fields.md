# Virtual fields on media entries

Last verified: 2026-12-16

These appear in API responses but are not columns on the entry tables. An
entry's, a group's or an entity's 備註 remarks are not among them: they are `note` rows,
read and written through the notes API like any other section.

| Field | Where it comes from | Tables |
|---|---|---|
| `display_name` | `NameFallbackMixin` property, first non-empty name in language order. | all entries and tiers |
| `ownership` | Derived from a game's `game_copy` rows by `derive_game_ownership`; never stored. Computed on every `GameResponse` and `HGameResponse` from the copies the response carries, which are the viewer's own; the list filter `?ownership=` is an EXISTS over `game_copy` and does not read it. | games, h_game |
| `copies` | The game's `game_copy` rows, in `position` order, through the ORM relationship; written back through the `copies` payload key (`nested_collections`). | games, h_game |
| `names_dict` | `{en, cn, roman, jp, alt}` for hierarchy resolution (the entity tables' own keys on an entity). | anime, anime_movies, games, h_game; also series, person, studio, publisher, character, character_identity |
| `cum_ep_fin`, `cum_ep_total` | Pydantic `computed_field` on `AnimeResponse`: `ep_previous + ep_fin` and `ep_previous + ep_total` (None if `ep_total` unknown). | anime |
| `watch_next` / `read_next` / `play_next` | Boolean over `plan_next` (`kind = next`, `scope = entry`). The row's existence is the flag. | all entries |
| `to_rewatch` / `to_reread` / `to_replay` | Boolean over `plan_next` (`kind = rewatch`, `scope = entry`). Every type has it: every type has an entry-level rewatch scope. Mapping: `PLAN_FLAG_FIELDS` in `app/utils/plan_next_kinds.py`. Note that a virtual flag also has to be **declared on the response schema** - the router factory sets it, but pydantic drops an undeclared field silently, which is why `GameBase` names `play_next` / `to_replay` outright. | all entries |
| Credit / tag link fields (`studio`, `director`, `producer`, `music`, `genre_main`, `genre_sub`, `label`, `distributor_tw`, `source_official` **or** `original_source`, `author_plot`, ...) | Attached at read time by `services.domain.credits.attach_link_fields` from `media_credit` / `media_tag`; the attribute names are the sheet headers in `LEGACY_SHEET_COLUMN` (`app/utils/credit_roles.py`). | per media type - see `TAG_FIELDS` / `CREDIT_ROLES` |
| `studio_refs` | Attached by the same `attach_link_fields` pass, from the same studio credit rows as the `studio` string beside it - `{system_id, display_name}` per studio, so a page can link where the comma-joined string cannot. Attached for every media type whose `credit_roles_for()` includes `studio`, derived rather than hand-listed, as `publisher_refs` is. Ungated, like every credit field. | anime, anime_movies, games, h_game, hentai |
| `publisher_refs` | Attached by the same `attach_link_fields` pass from the entry's `publisher` credit rows - `{system_id, display_name, label}` per publisher, the `studio_refs` idea for the third entity target plus `credit_refs`'s label, because one publisher role reads a different word per media type (`label` carries `credit_label("publisher", media_type)` - 台灣代理商, 台灣出版社, 出版商 or 發行商). Attached only for media types whose `credit_roles_for()` includes `publisher`, derived rather than hand-listed. Ungated, like every credit field. | anime, anime_movies, manga, book, comic, games |
| `sources` | List of `SourceRef` (`app/schemas/sources.py`), attached at read time from `media_source` by `services.domain.sources.attach_sources`. Bucket-filtered per viewer before the response is built: every viewer gets `main` and `other`, and `restricted` needs the `sources_restricted` field group - see [authorization.md](../authorization.md). | all entries |
| `User.role` | `column_property` over `role.name` via `users.role_id` (read-only). | users |

**A tag field's response attribute is not always its field key - and the rule
is asymmetric per media type.** `sheet_column_for(media_type, key)` decides
the attribute name: the sheet header from `LEGACY_SHEET_COLUMN` when
one exists for that `(media_type, key)` pair, otherwise the key itself. The
same logical field can therefore surface under two different names depending
on which media entry it is read from - `movie.original_source` (no pair, so
the key is used verbatim) versus `tv_show.source_official` and
`cartoon.source_official` (the sheet header, and therefore the API attribute,
is `source_official` on those two types). Meanwhile
`GET /api/credits/{media_type}/{entry_id}` returns tags keyed by the
**canonical** field key (`field_spec.key`) for every media type, with no such
substitution. A frontend page reading a tag off the entry payload and a page
reading the same tag off `/api/credits` must therefore use two different
keys for TV Show and Cartoon's original source: `original_source` is
`undefined` on those two types' entry payload - see
[api/credits-and-casting.md](../api/credits-and-casting.md#reading-credits-the-entry-payload-not-this-endpoint).

---
