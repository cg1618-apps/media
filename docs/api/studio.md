# Studio — `/api/studio`

Last verified: 2026-12-16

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
[external-sources/tenrai.md](../external-sources/tenrai.md#mapping-for-studio--map_tenrai_to_studio_data)
and [external-sources/igdb.md](../external-sources/igdb.md#a-companys-own-record).

**`credit_count` counts only credits on entries the viewer may see.** A number
is a smaller leak than a title, but "worked on 3 things, you can see 2" is
still one, so it runs through `filter_visible_pairs` — the same call
`/entries` uses, which is what keeps the count on the card and the list on the
page from disagreeing.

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
everywhere. Both are built inside
`attach_link_fields` from one batched fetch, so a list endpoint serves them in
the same fixed number of queries, whatever the number of rows. No field group gates them, nor the
strings beside them; the pages fall back to the plain string when
`studio_refs` is empty.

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
omitted; entries are newest first, with an undated entry last. A studio is a
shared record ([authorization/shared-and-gated.md](../authorization/shared-and-gated.md#shared-records)): one whose
every credit is on a label-hidden entry, or rated above the viewer's access mode ([content rating](person.md#content-rating)), is absent from the list and search and
answers **404** here, on `/{system_id}`, `PUT`, `DELETE` and `merge`.

---
