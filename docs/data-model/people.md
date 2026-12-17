# Data model: people

Last verified: 2026-12-16

## `person`

One human credited on a media entry (Tier 3 entity - see
[options.md](../options.md#tier-3-people-studios-and-publishers)). Model: `Person` (`app/models/staff.py`).

| Column | Type | Null | Default | Description |
|---|---|:-:|---|---|
| `system_id` | UUID | no | uuid4 | PK |
| `public_id` | Integer | no | `person_public_id_seq` | The short id in the detail-page URL - see **Public id** under [Conventions](../data-model.md#conventions-shared-by-every-table) |
| `name_en` | String | yes | | Indexed |
| `name_cn` | String | yes | | |
| `name_jp` | String | yes | | |
| `name_alt` | String | yes | | The slot for names that are none of the other three: a comma-separated list, each fragment a name of its own when a name is matched. Never chosen automatically. |
| `display_name_field` | String | yes | | `en` / `cn` / `jp` / `alt`, or NULL for the fallback chain |
| `gender` | String | yes | | PERSON_GENDERS (`男` / `女`), or NULL for not set — narrower than a character's GENDERS. On the base table, not a seiyuu extension: a fact about the person, not the role. Filled from TMDB only when TMDB says male or female — see [external-sources/tmdb-omdb.md](../external-sources/tmdb-omdb.md#person-tmdb---map_tmdb_to_person_data) |
| `photo_file` | String | yes | | Storage key under `static/covers/`, `staff/<system_id>.jpg`. Filled from MAL's people photo for any person with a `mal_id`, then from TMDB's profile photo for one with an `imdb_id` while it is still empty — see [external-sources/tenrai.md](../external-sources/tenrai.md#mapping-for-person-mal--map_tenrai_to_person_data) |
| `photo_focus` | String | yes | | `photo_file`'s focal point and zoom, `"X% Y%"`, optionally zoomed (`"X% Y% 1.5"`) or fitted (`"X% Y% fit"`); NULL centres it. Reset to NULL when the photo changes — see [image focal points](images.md#image-focal-points) |
| `photo_fallback_entry_id` | UUID | yes | | A `media.system_id` whose cover stands in when `photo_file` is NULL; must be an entry the person is credited on or voices a character in. No FK, like `franchise.cover_entry_id`: a stale id falls through to the automatic choice ([systems/credits-and-tags/images-and-remarks.md](../systems/credits-and-tags/images-and-remarks.md#photo-fallback)). |
| `mal_id` | Integer | yes | | MAL people id. Derived from `mal_link` by `extract_mal_id_person` on every write and on the Person (MAL) Fill, or typed directly. Any person holding one is filled from MAL, whatever their role |
| `mal_link` | String | yes | | `myanimelist.net/people/<id>/<slug>` |
| `anilist_link` | String | yes | | `anilist.co/staff/<id>/<slug>`, entered by hand beside `mal_link`. Stored as typed: no id is derived from it, no Fill or autofill reads it, and nothing calls AniList for it |
| `imdb_id` | String | yes | | IMDb name id, `nm<digits>`. Derived from `imdb_link` by `extract_imdb_id_person` on every write and on the Person (TMDB) Fill. Any person holding one is filled from TMDB's person record (through `/find`), after MAL |
| `imdb_link` | String | yes | | `imdb.com/name/nm<digits>/` |
| `twitter_link` | String | yes | | The person's own Twitter (X) page. Stored as typed; no id is derived from it and no Fill reads it |
| `ig_link` | String | yes | | Their Instagram page, as `twitter_link` |
| `pixiv_link` | String | yes | | Their pixiv page, as `twitter_link` |
| `type_slots` | JSONB | yes | | Which favourite-entity 3×3 grid slot this person holds, as `{gridKey: 1..9}`. Eight grids are keyed here: Anime Director, Non-Anime Director, Composer, Manga Author, Book Author, Illustrator, Female Seiyuu, Male Seiyuu. Written only by the Fav 3x3 editor's PATCH; no form or PUT carries it |
| `content_rating` | String | no | `'normal'` | `normal`, `borderline` or `unrestricted` (CHECK `ck_person_content_rating`, `app/utils/content_rating.py`). Hides the person from an access mode below the rating, on top of the connection rule - see [authorization/shared-and-gated.md](../authorization/shared-and-gated.md#shared-records). Restored by Pull, a blank cell as `normal` and an unknown one as `unrestricted`, which Pull names in its details. A person carries no content labels |
| `created_at` / `updated_at` | DateTime | yes | now | |

Constraint: `ck_person_has_a_name` requires at least one name. The names are
**not unique**: two people may share all four, as two studios or two
publishers may. Find Duplicates lists such a pair
([R02](../business-logic/R02-duplicates-and-uniqueness.md#what-counts-as-a-duplicate)) and Merge joins it.
Relationship: `roles` (cascade delete-orphan).

A person's 備註 remarks are not a column: they are `note` rows of the
`remark` section owned by the person (`note.person_id`), beside each
account's personal notes. The same holds for `studio`, `publisher`,
`character` and `character_identity` - see [`note`](notes-quotes-resources.md#note).

Same name shape as `studio`, and for the same reason: a person is known by
whichever names they are known by, and requiring a specific one would force a
made-up value. `display_name` picks `display_name_field`'s column, falling back
en -> cn -> jp -> alt - or cn -> jp -> en -> alt for a person holding the
`seiyuu` role ([R05](../business-logic/R05-names-shown.md#which-name-a-person-studio-publisher-or-character-shows)). Which column an automatically created name lands in is
`name_slot_for`'s decision (`app/utils/name_normalize.py`), shared by
every path that creates one, so a name cannot land in one column today and
another tomorrow.

## `person_role`

Which dropdowns a person appears in. Explicit rather than derived from
credits, so a director can be offered before their first credit exists.

| Column | Type | Null | Default | Description |
|---|---|:-:|---|---|
| `id` | Integer | no | autoincrement | PK |
| `person_id` | UUID | no | | FK `person.system_id` ON DELETE CASCADE, indexed |
| `role` | String | no | | One of PERSON_ROLES, indexed |
| `scope` | String | yes | | A hyphenated media-type key, one of `legal_scopes(role)`; NULL for a role held in no media type |

Constraint: `uq_person_role` UNIQUE (`person_id`, `role`, `scope`) **NULLS NOT
DISTINCT** - `scope` is nullable, and without it two `(person, role, NULL)`
rows would commit cleanly.

A person's dropdown visibility is the **union** of their rows, and there is
deliberately no "offered everywhere" state - unlike `system_option_scope`,
where zero rows means everywhere. Person credits are auto-scoped on write, so
under an "everywhere" rule the first scope row would silently narrow the
person; with no such state to collapse, auto-scoping is purely additive.

A NULL scope is the opposite of everywhere: the person **holds the role** -
listed under it by `GET /api/person/?role=`, counted by `role-counts`, shown on
its admin sub-tab and in the library - and **no dropdown offers them**, because
every dropdown asks with a `?scope=`. Per role a person holds either one
unscoped row or only scoped ones: a role that gains a scope, from the form or
from a credit, loses its unscoped row (`app/services/domain/person_roles.py`).
`club` is the one role that cannot be unscoped (`CreditRole.scope_required`):
its only scope is the gated `h-comic`, and an unscoped row names no type to
hide behind. `cosplayer` is the opposite: it is credited on no media type, so
an unscoped row is the only way to hold it and any scope is refused.

## `person_membership`

One artist belonging to one club. A club is a person holding the `club` role,
so both ends are `person` rows. Model: `PersonMembership`
(`app/models/staff.py`).

| Column | Type | Null | Default | Description |
|---|---|:-:|---|---|
| `system_id` | UUID | no | uuid4 | PK |
| `member_id` | UUID | no | | FK `person.system_id` ON DELETE CASCADE, indexed - the artist |
| `club_id` | UUID | no | | FK `person.system_id` ON DELETE CASCADE, indexed - the club |
| `position` | Integer | no | `0` (server default) | The member's place in the club's member list. A person's list of clubs is ordered by the clubs' display names instead |
| `created_at` | DateTime | yes | now | |

Constraints: `uq_person_membership` UNIQUE (`member_id`, `club_id`) and
`ck_person_membership_not_self` (`member_id <> club_id`). That the club end
holds the `club` role is checked by the API
(`app/services/domain/membership.py`), not the database. Membership is not a
connection in the shared-record sense: it never makes a hidden club or artist
visible ([authorization.md](../authorization.md)). A person merge moves both ends
onto the survivor.

## `person_affiliation`

One person belonging to one studio - a director on a studio's staff, a
seiyuu with an agency. Model: `PersonAffiliation` (`app/models/staff.py`).

| Column | Type | Null | Default | Description |
|---|---|:-:|---|---|
| `system_id` | UUID | no | uuid4 | PK |
| `person_id` | UUID | no | | FK `person.system_id` ON DELETE CASCADE, indexed |
| `studio_id` | UUID | no | | FK `studio.system_id` ON DELETE CASCADE, indexed |
| `created_at` | DateTime | yes | now | |

Constraint: `uq_person_affiliation` UNIQUE (`person_id`, `studio_id`). One
row per pair: belonging has a direction, so unlike `company_relation` there
is no second side. The person form writes the whole set with the person
(`app/services/domain/affiliation.py`), keeping the rows naming a studio the
writer cannot see; the studio's page reads the same rows the other way. Not a
connection: it never makes a hidden studio or person visible. A person merge
or a studio merge moves the loser's rows onto the survivor.
