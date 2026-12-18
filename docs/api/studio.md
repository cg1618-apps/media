# Studio — `/api/studio`

Last verified: 2026-12-16

Tier 3 entity CRUD for anime production studios, plus the reverse-credit
read the public studio page uses. Studios have no roles or scopes.

What studio shares with person, publisher and character — the refused known
name, `PATCH`, autofill, the delete count, merge, related companies — is in
[API: what entity and group routes share](entity-and-group-routes.md).

| Method   | Path                  | Auth   | Description |
| -------- | --------------------- | ------ | ----------- |
| `GET`    | `/`                   | `view.studio` | List all studios, sorted by `display_name` case-insensitively. |
| `GET`    | `/{system_id}`        | `view.studio` | One studio, by public_id or UUID. 404 if absent or hidden. |
| `GET`    | `/{system_id}/entries`| `view.studio` | [The entries this studio is credited on](#get-apistudiosystem_identries), grouped by media type. 404 if absent or hidden. |
| `GET`    | `/{system_id}/related`| `view.studio` | [The related companies](entity-and-group-routes.md#related-records) — studios and publishers. |
| `PUT`    | `/{system_id}/related`| Admin  | [Replace them](entity-and-group-routes.md#related-records). An item's `kind` defaults to `studio`. |
| `GET`    | `/{system_id}/people` | `view.studio` | The people affiliated with this studio (`person_affiliation`) that the viewer may see, by display name: `AffiliationRef[]` — `system_id`, `public_id`, `display_name`. Written from the person's side. 404 if absent or hidden. |
| `POST`   | `/name-matches`       | Admin  | [The Add page's name check](entity-and-group-routes.md#adding-an-entity). |
| `POST`   | `/`                   | Admin  | Create a studio. Body: `StudioCreate` plus `rating` and `image_id` (the logo). |
| `PUT`    | `/{system_id}`        | Admin  | Full update. Body: `StudioUpdate`, plus `rating`, `image_id` and [`related`](entity-and-group-routes.md#related-records). |
| `PATCH`  | `/{system_id}`        | Admin  | [Partial update](entity-and-group-routes.md#editing-an-entity-inline) of the `StudioBase` columns. |
| `POST`   | `/{system_id}/autofill` | Admin  | [Autofill](entity-and-group-routes.md#autofill) from MAL, then IGDB. 422 when the studio has neither a MAL nor an IGDB link. |
| `DELETE` | `/{system_id}?credits=N` | Admin  | [Delete](entity-and-group-routes.md#deleting-an-entity). `credits` is the `credit_count` the studio's response carries for the editor. |
| `POST`   | `/{system_id}/merge`  | Admin  | [Merge](entity-and-group-routes.md#merge) `source_id` into this studio. |

**A rename reaches every credited entry**, with no propagation step: every
credit points at the row by id.

**A merge** repoints every `media_credit` (dropping one that would duplicate a
credit the survivor already holds) and both sides of every relation (dropping
one the survivor already holds, whose remark wins, or one to itself).

## What a studio write checks

- **Dates.** `founded_date` and `defunct_date` are `YYYY`, `YYYY-MM` or `YYYY-MM-DD` on the calendar; `2024-13` and `2023-02-30` are a 422 on `POST`, `PUT` and `PATCH`. The response does not check, so a stored value off the calendar still reads.
- **`countries`** is a list of free-text country names, or `null` when none is known. A write trims each name and drops blanks and repeats (case-insensitive, the first spelling kept), keeping the order given. An empty list is stored and returned as `null`, never `[]` (`app/utils/countries.py`, which a Sheets Pull applies too).
- **Ids from links.** `mal_id` is derived from `mal_link`, so pasting `https://myanimelist.net/anime/producer/56/A-1_Pictures` is enough on its own; `igdb_id` from an `api.igdb.com` `igdb_link`. A `PUT` body that sends no `igdb_id` keeps the studio's while `igdb_link` is unchanged, and clears it when the link changed to one that carries none.

**Autofill, on a studio.** `founded_date` takes MAL's date, a padded
`YYYY-01-01` as the year alone. An IGDB page link has its id looked up by the
slug first; `website_url` is the official site, and `countries` takes one
name, only while the studio holds none. The field mappings are in
[external-sources/tenrai.md](../external-sources/tenrai.md#mapping-for-studio--map_tenrai_to_studio_data)
and [external-sources/igdb.md](../external-sources/igdb.md#a-companys-own-record).

## The studio response

`StudioResponse` — `StudioBase` fields (the four names, `display_name_field`,
`logo_file`, `logo_focus`, `founded_date`, `defunct_date`, `countries`,
`website_url`, `mal_id`, `mal_link`, `anilist_link`, `igdb_id`, `igdb_link`,
`content_rating`) plus `system_id`, the viewer's own `my_rating`, the resolved
`display_name`, and these fields resolved **for the viewer** from the entries
they may see, none of them stored:

- `credit_count` — how many visible entries the studio is credited on, one per entry. Hidden ones are not counted: "worked on 3 things, you can see 2" is still a leak.
- `media_types` — the hyphenated media types of those visible entries, sorted and distinct.
- `restricted` — `true` when one of `media_types` is a gated type (`h-comic`, `hentai`, `h-game`).
- `display_logo_file` — the storage key to show: `logo_file`, else the cover of the newest visible entry the studio is credited on that has one ("newest" as for a person's picture: primary release date descending, undated last, equal dates in credit `position` order), else `null`. Read-only — a write edits `logo_file`, never this.
- `display_logo_focus` — the focal point stored beside whichever source won: `logo_focus` for the studio's own logo, the entry's `cover_image_focus` for a fallback cover; `null` with no picture.
- `has_relations` — [whether it has a visible related company](entity-and-group-routes.md#related-records).

They come from one pass over the same visible entries (and `/entries` reads
them too), so a card can never name a type its count leaves out, show the
cover of an entry the viewer cannot see, or disagree with the list on the
page. The list's query count does not grow with the number of studios; a write
answers for the writer.

## `credit_refs` and `studio_refs` on every media payload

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
everywhere. A list endpoint serves them in a fixed number of queries, whatever
the number of rows. No field group gates them, nor the strings beside them;
the pages fall back to the plain string when `studio_refs` is empty.

## `GET /api/studio/{system_id}/entries`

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
omitted; entries are newest first, with an undated entry last.

**A hidden studio.** A studio is a
[shared record](../authorization/shared-and-gated.md#shared-records): one
whose every credit is on a label-hidden entry, or which is rated above the
viewer's access mode ([content rating](person.md#content-rating)),
[is absent](entity-and-group-routes.md#a-hidden-record).
