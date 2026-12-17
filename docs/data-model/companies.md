# Data model: studios and publishers

Last verified: 2026-12-16

## `company_relation`

One side of a relation between two companies - a studio or a publisher at
either end, in any mix. Model: `CompanyRelation` (`app/models/staff.py`).

| Column | Type | Null | Default | Description |
|---|---|:-:|---|---|
| `system_id` | UUID | no | uuid4 | PK |
| `studio_id` | UUID | yes | | FK `studio.system_id` ON DELETE CASCADE, indexed - the owning side when it is a studio |
| `publisher_id` | UUID | yes | | FK `publisher.system_id` ON DELETE CASCADE, indexed - the owning side when it is a publisher |
| `related_studio_id` | UUID | yes | | FK `studio.system_id` ON DELETE CASCADE, indexed - the company listed, when a studio |
| `related_publisher_id` | UUID | yes | | FK `publisher.system_id` ON DELETE CASCADE, indexed - the company listed, when a publisher |
| `remark` | Text | yes | | What the owning company's page says beside the other; null when that side gives none |
| `created_at` / `updated_at` | DateTime | yes | now | |

Constraints: `ck_company_relation_one_owner` and
`ck_company_relation_one_related` - exactly one column of each end is set;
`ck_company_relation_studio_not_self` and
`ck_company_relation_publisher_not_self` - no company relates to itself; and
`uq_company_relation` UNIQUE over all four id columns **NULLS NOT DISTINCT**,
since two of the four are NULL on every row.

A relation is mutual and is always the **pair** of rows (A, B) and (B, A), so
each side keeps its own remark. `COMPANY_RELATIONS` in
`app/services/domain/peer_relation.py` is the only writer and keeps the pair
whole: adding a relation from one side creates the other side's row with no
remark, and removing it from either side removes both. Related records are
pairs, never groups: A related to B and to C says nothing about B and C. The
editor can relate a newly added record to the others on the list in the same
save, but each of those is written as its own pair
([decision](../notes/decisions/2026-11-23-related-records-stay-pairs.md)). A
relation is not a connection in the shared-record sense: it never makes a hidden studio or
publisher visible ([authorization.md](../authorization.md)). A studio or
publisher merge moves both sides onto the survivor, dropping a row the
survivor already holds (its own remark wins) or one that would relate it to
itself.

## `studio`

One anime production studio, and a public entity with a page of its own.
Publishers and distributors are **not** here - they have their own
[`publisher`](#publisher) table. There is no "Publisher / Distributor TW" or
"Comic Publisher" `system_option` vocabulary: every such value is a
`media_credit` row pointing at a `publisher`.

`studio` deliberately has **no** scope table of its own, unlike
[`publisher`](#publisher_scope). A studio list that offers every studio on
every type it applies to is not wrong in the way a distributor list offering
木棉花 on a game would be.

| Column | Type | Null | Default | Description |
|---|---|:-:|---|---|
| `system_id` | UUID | no | uuid4 | PK |
| `public_id` | Integer | no | `studio_public_id_seq` | The short id in the detail-page URL - see **Public id** under [Conventions](../data-model.md#conventions-shared-by-every-table) |
| `name_en` | String | yes | | Indexed |
| `name_cn` / `name_jp` / `name_alt` | String | yes | | |
| `display_name_field` | String | yes | | `en` / `cn` / `jp` / `alt`, or NULL for the fallback chain |
| `logo_file` | String | yes | | Storage key under `static/covers/`, `studio/<system_id>.jpg`. Filled from MAL's producer logo when `mal_id` is set — see [external-sources/tenrai.md](../external-sources/tenrai.md#mapping-for-studio--map_tenrai_to_studio_data) - and, still blank, from IGDB's company logo when there is an IGDB source ([external-sources/igdb.md](../external-sources/igdb.md#a-companys-own-record)). When NULL, readers show a visible credited entry's cover instead (`display_logo_file`, resolved at read time - [systems/credits-and-tags/images-and-remarks.md](../systems/credits-and-tags/images-and-remarks.md#logo-fallback)) |
| `logo_focus` | String | yes | | `logo_file`'s focal point and zoom, `"X% Y%"`, optionally zoomed (`"X% Y% 1.5"`) or fitted (`"X% Y% fit"`); NULL centres it. Reset to NULL when the logo changes — see [image focal points](images.md#image-focal-points) |
| `founded_date` / `defunct_date` | String | yes | | Truncated ISO-8601, the format owned by `app/utils/release_date.py`. MAL's founding date fills `founded_date`, a year MAL pads to January 1st as the year alone (`YYYY`) |
| `countries` | JSONB | yes | | Every country the studio is from, a list of free-text names in the order given; NULL when none is known, never `[]`. Each name trimmed, blanks and repeats dropped (`app/utils/countries.py`). Suggested from the `Country` common options, never added to them. The Studio sheet tab carries it as a JSON list; a backup from before a studio could name several carries one value under the old `country` header, which Pull reads as a one-name list |
| `website_url` | String | yes | | |
| `mal_id` | Integer | yes | | MAL producer id. Derived from `mal_link` by `extract_mal_id_producer` on write and on Fill, or typed directly. Setting it is what makes a studio fillable |
| `mal_link` | String | yes | | |
| `anilist_link` | String | yes | | `anilist.co/studio/<id>/<slug>`, entered by hand beside `mal_link`. Stored as typed: no id is derived from it, no Fill or autofill reads it, and nothing calls AniList for it |
| `igdb_id` | Integer | yes | | IGDB company id, the key IGDB's game fill finds the company by. Derived from an `api.igdb.com/v4/companies/<id>` `igdb_link` on write, looked up by the slug of a `www.igdb.com/companies/<slug>` link on Autofill and Fill, given by a game's IGDB fill to a company it found by name, or set when that fill creates the company. **No unique constraint**: the code never copies an id onto a second row - see [external-sources/igdb.md](../external-sources/igdb.md#companies). A write that keeps `igdb_link` keeps the id; one that changes it clears an id the new link does not carry |
| `igdb_link` | String | yes | | The company's IGDB page |
| `type_slots` | JSONB | yes | | Which favourite-entity 3×3 grid slot this studio holds, as `{gridKey: 1..9}`. Two grids are keyed here: Anime Studio and Game Studio. Written only by the Fav 3x3 editor's PATCH; no form or PUT carries it |
| `content_rating` | String | no | `'normal'` | `normal`, `borderline` or `unrestricted` (CHECK `ck_studio_content_rating`, `app/utils/content_rating.py`). Hides the studio from an access mode below the rating, on top of the connection rule - see [authorization/shared-and-gated.md](../authorization/shared-and-gated.md#shared-records). Restored by Pull, a blank cell as `normal` and an unknown one as `unrestricted`, which Pull names in its details |
| `created_at` / `updated_at` | DateTime | yes | now | |

All four name columns are nullable and **at least one** must be set: a studio
is known by whichever names it is known by, and requiring a specific one would
force a made-up value. Which one is shown is data, not a hard-coded chain -
see [R05](../business-logic/R05-names-shown.md#which-name-a-person-studio-publisher-or-character-shows).

Constraints (the names are not unique: Find Duplicates and Merge handle two
studios sharing them):

- `ck_studio_has_a_name` CHECK `num_nonnulls(name_en, name_cn, name_jp,
  name_alt) >= 1`. Mirrored in `StudioBase` (`app/schemas/staff.py`) so a
  nameless studio is a 422 from the API rather than a 500 surfacing the
  database's IntegrityError.
- `ck_studio_founded_date` / `ck_studio_defunct_date` CHECK the value matches
  `^\d{4}(-\d{2}(-\d{2})?)?$` when it is not NULL.

## `publisher`

One publisher or distributor - a games publisher, or a Taiwanese licensor -
and a public entity with a page of its own. Model: `Publisher`
(`app/models/staff.py`).

The `publisher` credit role covers **six** media types: anime, anime-movie,
manga, book, comic and game. There is no parallel `system_option`
vocabulary - every publisher value is a `media_credit` row pointing here.

Deliberately a separate table rather than a `publisher` role pointing at
`studio`. The overlap is real - Bandai Namco and Kadokawa both develop and
publish, and will exist as two unlinked rows - but the bulk of
publisher/distributor values are distributors (木棉花, 曼迪) that never
developed anything, and putting them on `/library/studio` would make that page
mean something vaguer than it does.

| Column | Type | Null | Default | Description |
|---|---|:-:|---|---|
| `system_id` | UUID | no | uuid4 | PK |
| `public_id` | Integer | no | `publisher_public_id_seq` | The short id in the detail-page URL - see **Public id** under [Conventions](../data-model.md#conventions-shared-by-every-table) |
| `name_en` | String | yes | | Indexed |
| `name_cn` / `name_jp` / `name_alt` | String | yes | | |
| `display_name_field` | String | yes | | `en` / `cn` / `jp` / `alt`, or NULL for the fallback chain |
| `logo_file` | String | yes | | Storage key under `static/covers/`, `publisher/<system_id>.jpg`. Filled from IGDB's company logo when there is an IGDB source ([external-sources/igdb.md](../external-sources/igdb.md#a-companys-own-record)). When NULL, readers show a visible credited entry's cover instead (`display_logo_file` - [systems/credits-and-tags/images-and-remarks.md](../systems/credits-and-tags/images-and-remarks.md#logo-fallback)) |
| `logo_focus` | String | yes | | `logo_file`'s focal point and zoom, `"X% Y%"`, optionally zoomed (`"X% Y% 1.5"`) or fitted (`"X% Y% fit"`); NULL centres it. Reset to NULL when the logo changes — see [image focal points](images.md#image-focal-points) |
| `founded_date` / `defunct_date` | String | yes | | Truncated ISO-8601, the format owned by `app/utils/release_date.py` |
| `country` | String | yes | | One free-text country, suggested from the `Country` common options, never added to them |
| `website_url` | String | yes | | |
| `igdb_id` | Integer | yes | | IGDB company id, the key IGDB's game fill finds the company by. Derived from an `api.igdb.com/v4/companies/<id>` `igdb_link` on write, looked up by the slug of a `www.igdb.com/companies/<slug>` link on Autofill and Fill, given by a game's IGDB fill to a company it found by name, or set when that fill creates the company. **No unique constraint**: the code never copies an id onto a second row - see [external-sources/igdb.md](../external-sources/igdb.md#companies). A write that keeps `igdb_link` keeps the id; one that changes it clears an id the new link does not carry |
| `igdb_link` | String | yes | | The company's IGDB page |
| `content_rating` | String | no | `'normal'` | `normal`, `borderline` or `unrestricted` (CHECK `ck_publisher_content_rating`, `app/utils/content_rating.py`). Hides the publisher from an access mode below the rating, on top of the connection rule - see [authorization/shared-and-gated.md](../authorization/shared-and-gated.md#shared-records). Restored by Pull, a blank cell as `normal` and an unknown one as `unrestricted`, which Pull names in its details |
| `created_at` / `updated_at` | DateTime | yes | now | |

**No `mal_id` / `mal_link` columns**, unlike `studio`. MAL knows nothing about
a games publisher or a Taiwanese distributor; IGDB is a publisher's one
source (`POST /api/publisher/{id}/autofill`, Fill Publisher).
`tests/api/test_publisher_model.py` asserts the absence.

`display_name` and `names_dict` behave exactly as on `studio`:
`display_name_field` names the winner and the EN → CN → JP → Alt chain is only
the fallback.

Relationship: `scopes` -> [`publisher_scope`](#publisher_scope) (cascade
`all, delete-orphan`, `passive_deletes=True`), the one place the shape departs
from `studio`.

Constraints (the names are not unique: Find Duplicates and Merge handle two
publishers sharing them):

- `ck_publisher_has_a_name` CHECK `num_nonnulls(name_en, name_cn, name_jp,
  name_alt) >= 1`. Mirrored in `PublisherBase` (`app/schemas/publisher.py`) so
  a nameless publisher is a 422, not a 500.
- `ck_publisher_founded_date` / `ck_publisher_defunct_date` CHECK the value
  matches `^\d{4}(-\d{2}(-\d{2})?)?$` when it is not NULL.

## `publisher_scope`

Which media types a publisher is offered on. Model: `PublisherScope`
(`app/models/staff.py`).

Explicit rather than derived from credits, for the reason
[`person_role`](people.md#person_role) already gives: a distributor added today must
appear in the anime picker *before* its first credit exists. Without it every
publisher would be offered on all six types - a games publisher
suggested as an anime distributor, and 木棉花 suggested on a game.

| Column | Type | Null | Default | Description |
|---|---|:-:|---|---|
| `id` | Integer | no | autoincrement | PK |
| `publisher_id` | UUID | no | | FK `publisher.system_id` ON DELETE CASCADE, indexed |
| `scope` | String | **no** | | A hyphenated media-type key, one of `legal_scopes("publisher")` |

Constraint: `uq_publisher_scope` UNIQUE (`publisher_id`, `scope`) - plain, not
NULLS NOT DISTINCT: `scope` is NOT NULL, so no nullable column is left in the
key for Postgres to treat as distinct from itself. `uq_person_role` needs the
opposite treatment, because its scope column is nullable.

**No `role` column**, and that is the one deliberate difference from
`person_role`. A person holds several roles, so that table keys on
`(person_id, role, scope)`; a publisher holds exactly one role, `publisher`,
so a column whose value is that constant on every row would encode nothing.

The two rules `person_role` argues for are inherited unchanged:

- **No "offered everywhere" state.** Zero rows means offered *nowhere*, the
  opposite of `system_option_scope`.
- **Auto-scoping on write is additive.** `resolve_publisher(db, name, *,
  scope=)` adds the media type's row if absent and never removes another, so
  crediting a publisher on a manga can only widen where it is offered. Under
  an "everywhere" rule the first scope row would silently *narrow* the
  publisher.

`POST /api/publisher` inserts additively for the same reason; `PUT` is a full
replace (the one path an admin uses to take a scope away) and merge unions
both sides' rows. `GET /api/publisher/?scope=<media-type>` is the read filter.
