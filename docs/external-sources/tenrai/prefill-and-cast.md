# MAL prefill, credits and cast

Last verified: 2026-12-12

The client, its outcomes and every column mapping are [Tenrai](../tenrai.md).

## MAL prefill

A MAL pick on the anime, anime movie, manga, book, hentai or h-comic tab then asks
`GET /api/<type>/mal-prefill/{mal_id}` for the rest of the record
(`app/services/domain/mal_prefill.py`; the field list per type is in
[api/search.md](../../api/search.md#mal-prefill)), and the SPA fills only the fields the admin has not
filled - blank, or still at the form's starting value.
The record comes from `lookup_mal_anime` (`GET /anime/{id}/full`, anime,
anime movie and hentai) or `lookup_mal_manga` (`GET /manga/{id}/full`, manga,
book and h-comic):
the picker searches' rules rather than the Fill fetchers' — one attempt with
`SEARCH_TIMEOUT`, through the shared `TenraiRateLimiter`, `None` for a 404
(the route's 404) and `ExternalSearchError` for anything else (its 502). Not
cached.

Its values are the type's mapper output filtered to exactly what that type's
autofill writes — anime movie's `airing_type` and `ep_total`, which its
autofill never writes, are left out, and the manga and book totals only come
when the status maps to `完結`, and an h-comic's `ch_total` never comes,
since its autofill fills it on KR alone and the Add form has no region yet —
plus `map_tenrai_titles` and, on the four ungated types, the credits below.
An anime movie's carry `length_min` and `release_type` (`Cinema`, `ONA` or
`Other`), which the form takes only over its untouched `Cinema`
default. The cover and the Official/Twitter links are not in it.

## Mapping for titles and credits — `map_tenrai_titles`, `map_tenrai_credits`

Read by the MAL prefill and, for the credits, by the four MAL autofills that
credit (not hentai or h-comic).

| Tenrai field | Becomes | Rule |
|---|---|---|
| `title_english` | `<type>_name_en` (prefill only) | stripped; blank is `None`. The romaji `title` is the picker's, written by the pick itself. |
| `title_japanese` | `<type>_name_jp` (prefill only) | stripped; blank is `None`. |
| `title_synonyms[]` | `<type>_name_alt` (prefill only) | each stripped; a blank, a repeat, or one equal to `title`, `title_english` or `title_japanese` is dropped; the rest comma-joined; none left is `None`. |
| `studios[]` (anime) | `studio` credits on anime and anime movie | `map_tenrai_studios`: `{mal_id, name, url}` each; a nameless one is dropped. |
| `authors[]` (manga) | `author` / `illustrator` credits on manga and book | `map_tenrai_authors`: `role` `Story` → `author`, `Art` → `illustrator`, `Story & Art` → both; any other role, or no name, is dropped. `name` is `_western_order` (`"Oda, Eiichiro"` → `"Eiichiro Oda"`), `name_mal` keeps MAL's order. |

How a MAL studio or author is matched to a row, and when it is credited, is in
[R11](../../business-logic/R11-people-characters-credits.md#credits-each-entry-type-takes-and-how-credited-names-are-matched).

## Mapping for a cast — `map_tenrai_cast`

The MAL cast import (`POST /api/casting/mal`, `app/services/domain/mal_cast.py`) refuses a game with a 422 - a game is a voiced type, but MAL has no game records - and otherwise reads `/anime|manga/{mal_id}/characters`, a list of `{character, role, voice_actors}` items, and turns each into one row. An item with no character id is dropped, and with `main_only` so is every row whose role is not `Main` - before matching, so nothing is created for it.

| Tenrai field | Becomes | Rule |
|---|---|---|
| `character.mal_id` | the character match key | matched against `character.mal_id` among characters the caller can see; failing that, by name among the request's `character_ids` that have no `mal_id`, which then take it; an unmatched one is created with `name_en`, `mal_id` and `mal_link` |
| `character.url` | `character.mal_link` of a created character, or of a name-matched one whose `mal_link` is blank | as-is |
| `character.name` | `character.name_en` of a created character (`name_en` in the row); the row's `name_mal` keeps it as MAL wrote it | `_western_order`; both orders are compared when matching a held character by name |
| `character.images.jpg.image_url` | `character.photo_file` of a created character | `_mal_photo`; downloaded after the response (see [credits-and-tags.md](../../systems/credits-and-tags.md)) |
| `role` | the casting's `role` | `Main` kept; everything else, MAL's `Supporting` included, becomes `Other` (`_mal_cast_role`). Which side characters are Core, Important Supporting or Supporting is set by hand |
| `voice_actors[]` where `language` is `Japanese` | the casting's voices | each `person.mal_id` matched against `person.mal_id`, then `person.name` (western order) through `resolve_person`; other languages are dropped. A manga, book or h-comic row carries no voices. |

The cast itself is not written by the import: it returns rows for the editor, which the ordinary cast `PUT` saves.

MAL imports characters only. A MAL character is one character, not one per identity, so an identity is never matched, created or filled from MAL: every imported row has `identity_id = NULL`, and a character already cast under its main identity is skipped as already held.
