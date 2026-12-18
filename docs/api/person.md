# Person — `/api/person`

Last verified: 2026-12-16

Tier 3 entity CRUD for people credited on media entries, plus their credits,
club membership, and an author's or illustrator's gallery of works.

What person shares with studio, publisher and character — the refused known
name, `PATCH`, autofill, the delete count, merge — is in
[API: what entity and group routes share](entity-and-group-routes.md).

One vocabulary of person roles — director, producer, composer, author,
illustrator, club, seiyuu, cosplayer — each scoped to the media types it may
be credited on (cosplayer to none: it is only ever held unscoped). The
reader-facing label (原作 / Author / Writer) is derived from
`(role, media_type)`, never stored.

| Method   | Path              | Auth   | Description |
| -------- | ----------------- | ------ | ----------- |
| `GET`    | `/`                | `view.person` | List people, sorted by resolved `display_name`; `?role=`, `?scope=` ([below](#roles-and-scopes)). |
| `GET`    | `/search-mal`      | `manage.catalog` | `?q=`, `limit`. Searches MAL people ([picker searches](search.md#add-tab-picker-searches)). |
| `GET`    | `/search-imdb`     | `manage.catalog` | `?q=`, `limit`. The Add tab's IMDb picker ([below](#the-imdb-picker)). |
| `GET`    | `/tmdb-imdb-id`    | `manage.catalog` | `?ref=person/<id>` (required). The IMDb name id TMDB holds for the picked person ([below](#the-imdb-picker)). |
| `GET`    | `/role-counts`     | `view.person` | How many distinct people hold each `person_role`, zeros included ([below](#roles-and-scopes)). |
| `GET`    | `/role-scopes`     | `view.person` | `{role: [legal media types]}` ([below](#roles-and-scopes)). |
| `GET`    | `/{system_id}`     | `view.person` | One person, by public_id or UUID. 404 if absent or hidden. |
| `GET`    | `/{system_id}/entries` | `view.person` | [The entries this person is credited on](#get-apipersonsystem_identries). 404 if absent or hidden. |
| `POST`   | `/name-matches`    | Admin  | [The Add page's name check](entity-and-group-routes.md#adding-an-entity). |
| `POST`   | `/`                | Admin  | Create a person. Body: `PersonCreate` ([below](#writing-a-person)). |
| `PUT`    | `/{system_id}`     | Admin  | Full update. Body: `PersonUpdate` ([below](#writing-a-person)). |
| `PATCH`  | `/{system_id}`     | Admin  | [Partial update](entity-and-group-routes.md#editing-an-entity-inline) of the `PersonBase` columns. `roles` is not a column: edit it through `PUT`. |
| `POST`   | `/{system_id}/autofill` | Admin  | [Autofill](entity-and-group-routes.md#autofill) from MAL, then TMDB, whatever role the person holds. 422 only when they have neither a MAL link nor an IMDb link. |
| `DELETE` | `/{system_id}?credits=N` | Admin  | [Delete](entity-and-group-routes.md#deleting-an-entity) a person ([below](#deleting-and-merging)). |
| `POST`   | `/{system_id}/merge` | Admin  | [Merge](entity-and-group-routes.md#merge) `source_id` into this person ([below](#deleting-and-merging)). |
| `GET`    | `/{system_id}/clubs` | `view.person` | The clubs this person belongs to, as `List[MembershipRef]`, ordered by name. Hidden clubs are omitted; 404 if the person is absent or hidden. |
| `PUT`    | `/{system_id}/clubs` | Admin  | Replace the clubs this person belongs to ([below](#clubs-and-members)). |
| `GET`    | `/{system_id}/members` | `view.person` | A club's members, as `List[MembershipRef]` in the club's order. Hidden members are omitted; `[]` for a person who is not a club; 404 if the club is absent or hidden. |
| `PUT`    | `/{system_id}/members` | Admin  | Replace a club's members, in display order ([below](#clubs-and-members)). |
| `GET`, `POST`, `PUT` | `/{system_id}/work-images` | see [below](#gallery-of-works) | An author's or illustrator's gallery of works. |
| `PATCH`, `DELETE` | `/{system_id}/work-images/{attachment_id}` | see [below](#gallery-of-works) | One picture of the gallery. |

The literal paths (`/search-mal`, `/search-imdb`, `/tmdb-imdb-id`,
`/role-counts`, `/role-scopes`) are declared before `/{system_id}`, which
would otherwise take them.

## Roles and scopes

- **`?role=` and `?scope=`.** `role` filters the list to those holding a `person_role`; `scope` narrows it to one hyphenated media-type key. Both are exact: a query without `scope` means "holds this role", in any media type or in none, and a query with one never matches a role held unscoped — which is what keeps an unscoped person out of every dropdown.
- **`/role-counts`** counts people, not `person_role` rows: a director scoped both ways is one person. It heads the person list; the `/options` admin page reads the same tally through `/api/options/entity-records`.
- **`/role-scopes`** is `legal_scopes(role)`, the role's credited `media_types` then its `extra_scopes` — the same list that validates writes, so the admin form cannot offer a pair the API rejects. A role held with no scope is not in the list. A role credited on no media type (`cosplayer`) is listed with `[]`, for every session.

## The IMDb picker

- **`/search-imdb`** searches TMDB's people (`search_tmdb_people`), because IMDb has no public API. Returns `ExternalSearchResult[]`: `external_id` is a TMDB ref (`person/6384`), `detail` the person's `known_for_department`, `cover_url` their TMDB profile picture. 502 with a `detail` when TMDB fails.
- **`/tmdb-imdb-id`** answers `{imdb_id, imdb_link}`, the link `https://www.imdb.com/name/<nm>/`. 422 on a ref that is not `person/<digits>`, 404 when TMDB holds no `nm` id, 502 when TMDB fails.

## Writing a person

Body: the `PersonBase` fields, `roles`, `studio_ids`, and `rating` /
`image_id`.

- **Names.** The four labelled name columns, or on `POST` one unslotted `name` that the endpoint places through `name_slot_for` (with `book_type`).
- **`roles`** is `[{role, scope}]`; `PUT` replaces the rows wholesale. A `scope` of `null` holds the role in no media type (422 for `club`); an empty-string scope is a 422 for every role. An unscoped pair sent beside a scoped one for the same role is dropped. `PUT` keeps the role rows the editor cannot see.
- **`studio_ids`** are the studios the person belongs to, each a visible studio or a 422. On `PUT` the list replaces the person's affiliations, keeping those with studios the writer cannot see; null or omitted leaves them alone.
- **`photo_fallback_entry_id`**, on `PUT` and `PATCH`: a non-null value must name an entry this person is credited on or voices a character in, and that the editor can see — 422 otherwise. A null keeps a stored choice the editor cannot see.
- **`gender`** is `男`, `女` or null (`""` is null). These are `PERSON_GENDERS`, served as `person_gender` by `/api/constants`: a seiyuu is a person, so the character-only values are a 422 here.
- **Ids from links.** `mal_id` comes from `mal_link` (pattern `myanimelist\.net/people/(\d+)`) and `imdb_id` from `imdb_link` (pattern `imdb\.com/name/nm(\d+)`, stored as `"nm…"`), so pasting `https://myanimelist.net/people/185/Kana_Hanazawa` or `https://www.imdb.com/name/nm2017929/` is enough on its own. The autofill mappings are in [external-sources/tenrai.md](../external-sources/tenrai.md#mapping-for-person-mal--map_tenrai_to_person_data) and [external-sources/tmdb-omdb.md](../external-sources/tmdb-omdb.md#person-tmdb---map_tmdb_to_person_data).

## Deleting and merging

- **`credits`** on `DELETE` is the person's `media_credit` rows plus their voice rows.
- **A delete** cascades their `media_credit`, `character_casting_voice` and `person_role` rows. The castings they voiced stay, un-voiced by them ([decision](../notes/decisions/2026-10-01-casting-voices-child-table.md)). Their gallery is emptied too, each picture's image and file deleted unless something else uses it.
- **A merge** repoints every `media_credit` and every `character_casting_voice` row (a voice on a casting the survivor already voices is dropped), unions the `person_role` rows, moves every club membership onto the survivor, and appends the loser's gallery after the survivor's own (a picture the survivor already shows is dropped). `credits_moved` counts credits and voices together.

## Clubs and members

**`MembershipRef`**: `{system_id, public_id, display_name, position}` — the
other person, and the member's `position` in the club's list. Membership is
not a connection: it never makes a hidden club or artist visible
([authorization/shared-and-gated.md](../authorization/shared-and-gated.md#shared-records)).

- **`PUT /{system_id}/clubs`**, body `ClubsReplace` (`{club_ids: [uuid, ...]}`). Each must be a person the writer may see (422 `Unknown club(s)` otherwise), hold the `club` role (422) and not be this person (422). A new membership joins the end of that club's member list; memberships of clubs the writer cannot see are kept. Returns the new `List[MembershipRef]`.
- **`PUT /{system_id}/members`**, body `MembersReplace` (`{member_ids: [uuid, ...]}`). 422 if this person does not hold the `club` role, if an id is not a visible person, or if it names the club itself. Members the writer cannot see keep their rows, after the visible ones. Returns the new list.

## Gallery of works

`app/routers/person_work_images.py`. Every write needs `manage.images`, as
under [Images](images.md#images--apiimages).

| Method | Path | Auth | Description |
|---|---|---|---|
| `GET` | `/{system_id}/work-images` | `view.person` | The gallery, in display order, as `List[WorkImageOut]`. |
| `POST` | `/{system_id}/work-images` | Images | Upload pictures (`multipart/form-data`, field `files`, repeated) and append them in the order sent. 201 with the whole gallery. |
| `PUT` | `/{system_id}/work-images` | Images | Reorder. Body: `WorkImagesReorder` (`{attachment_ids: [uuid, ...]}`). Returns the gallery in its new order. |
| `PATCH` | `/{system_id}/work-images/{attachment_id}` | Images | Caption and/or rate one picture. Body: `WorkImagePatchIn`, `{caption?, content_rating?}`; only the keys sent change. |
| `DELETE` | `/{system_id}/work-images/{attachment_id}` | Images | Remove one picture and close the gap in the positions. 204. |

- **`WorkImageOut`**: `{system_id, image_id, storage_key, thumb_key, width, height, caption, position, content_rating}`; `system_id` is the attachment's id.
- **Reading.** A picture whose `content_rating` is above the viewer's access mode is left out. `[]` unless the viewer can see this person hold `author` or `illustrator` — a role scoped to a gated type the viewer cannot see does not count. 404 if the person is absent or hidden.
- **Uploading** is **422** when the person holds neither `author` nor `illustrator` in any scope, checked before anything is read. Every file goes through the library's upload path (the same cap, re-encode and dedup as `POST /api/images`), and all are validated before any is stored, so one bad file (413, 422) stores none. A picture the gallery already holds is not added twice.
- **Reordering** must name every picture in the gallery the editor can see exactly once (422 otherwise). A picture rated above the editor's mode is neither named nor moved: it keeps its slot.
- **`PATCH`.** `caption` is at most 500 characters, trimmed, blank or null clearing it; `content_rating` is `normal`, `borderline` or `unrestricted` (anything else, null included, is a 422). Returns the picture — once, even when the new rating takes it out of the editor's gallery.
- **`PATCH` and `DELETE`** are 404 for an attachment that is not one of this person's pictures, or is rated above the editor's mode.
- **`DELETE`** takes the `image` row and its file too, unless another attachment or a cast row still uses the same image.

## The response

`PersonResponse`:

- the four name columns, `display_name_field`, the resolved `display_name`, `gender`, `system_id`
- `my_rating`, the viewer's own, null without a rating row; one of `S`…`F` ([options.md](../options.md))
- `photo_file`, `photo_focus`, `photo_fallback_entry_id` (reported only while it names a linked entry the viewer can see, and null otherwise)
- `mal_id`, `mal_link`, `anilist_link`, `imdb_id`, `imdb_link`, `twitter_link`, `ig_link`, `pixiv_link`
- `roles`, every `(role, scope)` the person holds, `scope` null for a role held in no media type, so the admin form can load the whole set in one request
- `affiliations` (`AffiliationRef[]`), the visible studios they belong to, by name
- `content_rating` ([below](#content-rating))

and five fields resolved **for the viewer** from the entries they may see
(`filter_visible_pairs`), none of them stored:

- `credit_count` — how many visible entries the person is credited on or voices a character in, one per entry.
- `display_photo_file` — the storage key to show: their own photo, else a visible entry's cover, else `null`. The order and its rules are in [systems/credits-and-tags/images-and-remarks.md](../systems/credits-and-tags/images-and-remarks.md#photo-fallback).
- `display_photo_focus` — the focal point stored beside whichever source `display_photo_file` came from. `null` when there is no picture or the source has no focus set.
- `media_types` — the hyphenated media types of those visible entries, sorted and distinct.
- `restricted` — `true` when one of `media_types` is a gated type (`h-comic`, `hentai`, `h-game`).

The list resolves all of this for every row in one pass, so its query count
does not grow with the number of people; `/api/search` answers its `person`
bucket the same way.

## Who sees a person

A person is a
[shared record](../authorization/shared-and-gated.md#shared-records), hidden
when every credit and voice is on a label-hidden entry and every role naming
a gated type is one the viewer cannot see, or when rated above the viewer's
access mode ([content rating](#content-rating)). One with no credits, voices
or gated roles stays visible. A hidden person
[is absent](entity-and-group-routes.md#a-hidden-record), from `role-counts`
too.

A visible person's `roles` omit a role scoped to a gated type the viewer
cannot see, `role-scopes` omits such types, and a `?scope=` naming one
answers `[]`. A role scoped only to such types (`club`) is absent from
`role-scopes` and `role-counts` altogether.

## Content rating

`PersonResponse`, `StudioResponse` and `PublisherResponse` each carry
`content_rating`: `normal`, `borderline` or `unrestricted`
(`app/utils/content_rating.py`). A record rated above the viewer's active
access mode is hidden exactly as a record whose every connection is hidden is
- absent from lists, search and pickers, 404 on its own routes, its photo or
logo not served - and the entries it is credited on stay visible but do not
name it ([authorization/shared-and-gated.md](../authorization/shared-and-gated.md#shared-records)).

`POST`, `PUT` and `PATCH` take `content_rating`; any other value is a 422.
`POST` without it creates a `normal` record, and a name typed into a credit
field that finds an existing record leaves that record's rating as it is, like
the rest of its metadata. `PUT` without the key (or with null) keeps the stored
rating. `PATCH` changes it only when sent, and refuses null.

## `GET /api/person/{system_id}/entries`

The reverse of `GET /api/credits/{media_type}/{entry_id}`, and the mirror of
the [studio endpoint](studio.md#get-apistudiosystem_identries) — except that
one person may hold several roles, so groups are keyed by the pair
`(media_type, role)`:

```json
{"groups": [
  {"media_type": "manga", "role": "author", "roles": ["author"], "label": "原作",
   "nav_path": "/manga",
   "entries": [{"system_id": "...", "display_name": "...", "public_id": 3,
                "cover_image_file": "...", "cover_image_focus": "50% 20%",
                "release_date": "2013-04-06", "my_rating": "A",
                "mal_rating": 8.5}]}
]}
```

Each entry is a credit card, as on the studio endpoint.

**原作&作畫.** On a manga, the entries the person is both `author` and
`illustrator` on form one group of their own — `role` `author+illustrator`,
`roles` `["author", "illustrator"]`, label `原作&作畫` — placed where the 原作
group was. They are left out of the 原作 and 作畫 groups, and either is
dropped when nothing else is left in it (`COMBINED_CREDIT_GROUPS`). Every
other group's `roles` is `[role]`.

`label` is `credit_label(role, media_type)`, so the heading reads 原作 on a
manga and Writer on a comic without the page knowing the vocabulary. Entries
are filtered as `credit_count` is, so the number on the card and the list on
the page can never disagree; they are newest first with an undated entry last.

A visible person's credits on label-hidden entries are omitted whole — no group is left
behind naming the hidden work's type — while a credit withheld only because
the viewer lacks its `media_type.<key>` keeps its group, empty.

A **seiyuu** group comes from `character_casting_voice`, not `media_credit`,
and each of its rows is one **part voiced** rather than one entry: an entry
appears once per casting the person voices in it, so `casting_id` — not the
entry's `system_id` — tells two rows apart. Beside the entry keys above, a
seiyuu row carries:

- `character_id`, `character_name`, `character_public_id`
- `identity_id`, `identity_name`, `identity_public_id` — null for the main identity
- `credited_name` — what that entry calls the character, null for none
- `character_role` — the casting's role
- `voice_remark` — this person's remark on that voice (`child`, `ep 13-`)
- `casting_remark` — the cast row's own remark about the character in that entry, null for none
- `display_photo_file` / `display_photo_focus` — resolved as the entry's [cast table](credits-and-casting.md#casting--apicasting) does
