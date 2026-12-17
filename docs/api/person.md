# Person — `/api/person`

Last verified: 2026-12-16

Tier 3 entity CRUD for people credited on media entries, plus the
reverse-credit read the public person page uses, club membership, and an
author's or illustrator's gallery of works (the `/work-images` routes, in
`app/routers/person_work_images.py`; "Images" in the Auth column is
`manage.images`, as under [Images](images.md#images--apiimages)). One
vocabulary of person roles — director, producer, composer, author,
illustrator, club, seiyuu, cosplayer — each scoped to the media types it may
be credited on (cosplayer to none: it is only ever held unscoped); the reader-facing label (原作 / Author / Writer) is
derived from `(role, media_type)`, never stored.

| Method   | Path              | Auth   | Description                                                                          |
| -------- | ----------------- | ------ | --------------------------------------------------------------------------------------- |
| `GET`    | `/`                | `view.person` | List people, sorted by resolved `display_name`. `?role=` filters to those holding a `person_role`; `?scope=` narrows it to one hyphenated media-type key. Both filters are exact: a query without `scope` means "holds this role", in any media type or in none, and a query with one never matches a role held unscoped — which is what keeps an unscoped person out of every dropdown. |
| `GET`    | `/search-mal`      | `manage.catalog` | `?q=`, `limit`. Searches MAL people. Declared before `/{system_id}`, which is a string here and would otherwise take the literal path. Returns `ExternalSearchResult[]` (see [Add-tab picker searches](search.md#add-tab-picker-searches)); 502 with a `detail` when the source fails. |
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
| `DELETE` | `/{system_id}?credits=N` | Admin  | Delete a person. Cascades their `media_credit`, `character_casting_voice` and `person_role` rows. Logs to `deleted_record` as type `Person`. Their gallery of works is emptied too, each picture's image and file deleted unless something else uses it. Their photo goes too: its attachment, and the downloaded file unless anything else uses it; an uploaded photo stays in the library. The castings they voiced stay, un-voiced by them ([decision](../notes/decisions/2026-10-01-casting-voices-child-table.md)). `credits` is **required**: it is the count the confirmation dialog showed — `media_credit` rows plus voice rows — and a mismatch is a **409**, so the deletion that happens is the one the admin agreed to. |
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
([authorization/shared-and-gated.md](../authorization/shared-and-gated.md#shared-records)).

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
  [systems/credits-and-tags/images-and-remarks.md](../systems/credits-and-tags/images-and-remarks.md#photo-fallback).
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
are a 422 here), and `my_rating` one of `S`…`F` or null ([options.md](../options.md)); a write outside
either is a 422 (the rating's through `PUT /api/me/ratings`). `photo_fallback_entry_id` is reported only while it names a
linked entry the viewer can see, and is null otherwise. The list resolves all
of this for every row in one pass, so its query count does not grow with the
number of people; `/api/search` answers its `person` bucket the same way.

**A hidden person is absent.** A person is a shared record
([authorization/shared-and-gated.md](../authorization/shared-and-gated.md#shared-records)): one whose every credit
and voice is on a label-hidden entry, and whose every role naming a gated
type is one the viewer cannot see, or rated above the viewer's access mode or carrying a content label it lacks ([content rating](#content-rating)), is left out of the list, `role-counts` and
search, and answers 404 on `/{system_id}`, `/entries`, `PUT`, `DELETE` and
`merge`. A person with no credits, voices or gated roles stays visible. A
visible person's `roles` omit a role scoped to a gated type the viewer cannot
see, `role-scopes` omits such types, a `?scope=` naming one answers `[]`, and
`PUT` keeps the role rows the editor cannot see. A role scoped only to such
types (`club`) is absent from `role-scopes` and `role-counts` altogether.

## Content rating

`PersonResponse`, `StudioResponse` and `PublisherResponse` each carry
`content_rating`: `normal`, `borderline` or `unrestricted`
(`app/utils/content_rating.py`). A record rated above the viewer's active
access mode is hidden exactly as a record whose every connection is hidden is
- absent from lists, search and pickers, 404 on its own routes, its photo or
logo not served - and the entries it is credited on stay visible but do not
name it ([authorization/shared-and-gated.md](../authorization/shared-and-gated.md#shared-records)).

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
[external-sources/tenrai.md](../external-sources/tenrai.md#mapping-for-person-mal--map_tenrai_to_person_data)
and [external-sources/tmdb-omdb.md](../external-sources/tmdb-omdb.md#person-tmdb---map_tmdb_to_person_data).

## `GET /api/person/{system_id}/entries`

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
