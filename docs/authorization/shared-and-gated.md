# Shared records and gated types

Last verified: 2026-12-13

## Shared records

People (in every role), characters, studios, publishers and vocabulary values
(`system_option`) are **shared records**: entries point at them, and none of
them carries content labels. They are hidden by what they are connected to,
in
`app/services/rbac/shared_visibility.py`:

> **A shared record is hidden when it has at least one connection and every
> connection it has is hidden.** A record with no connections at all stays
> visible.

A person, a studio and a publisher also carry a **content rating** of their
own (`content_rating`: `normal`, `borderline` or `unrestricted`,
`app/utils/content_rating.py`), and the full rule for them is:

> **A person, studio or publisher is hidden when its content rating is above
> the viewer's active access mode, or when the connection rule hides it.**

The rating does **not** cascade: the entries a record is credited on stay
visible, and simply do not name it. One value,
`shared_visibility.own_hiding(db, viewer)` (`OwnHiding` in
`app/services/rbac/own_hiding.py`), carries the rating to the readers and
writers that name people, studios and publishers on another record's page;
`_hidden_condition` applies it with the connection rule to lists, search,
pickers and covers.

| Rating | Shown as | Lowest mode that shows it |
|---|---|---|
| `normal` (default) | Normal | `safe` — every mode |
| `borderline` | Borderline (15+) | `borderline` |
| `unrestricted` | Unrestricted (18+) | `unrestricted` |

The rating only ever hides: a `normal` record whose every connection is hidden
stays hidden. No role is exempt — an owner in `normal` mode does not see a
`borderline` studio, as no role is exempt from a content label. A viewer with
no resolved mode (`GUEST_FALLBACK`, an unknown key) is treated as `safe`;
`viewer=None` hides nothing. `shared_visibility.hidden_ratings(viewer)` is the
arithmetic, read off `viewer.mode_key` alone, so the cover route's cached
viewer answers it as a fresh one does. A character and a vocabulary value
carry no rating.

Because a person credited on a visible entry is no longer visible by
construction, **every reader that names a person, studio or publisher on
another record's page leaves out the rated-hidden ones** (and a person
hidden by a label), while the page
itself stays visible: an entry's credit names and `credit_refs` /
`studio_refs` / `publisher_refs` (`credits.attach_link_fields`),
`GET /api/credits/{type}/{id}`, `GET /api/casting/{type}/{id}`'s voices, a
character's and an identity's `/entries` seiyuu, the cast editor's originals
and MAL cast import, and `GET /api/credits/usage`. Lists, search, pickers,
affiliations, clubs, related companies, role counts and covers read through
`apply_shared_visibility` / `shared_record_visible` and need nothing extra.
**The writers that replace those lists wholesale keep the hidden rows**, as
the scope writers below do: `PUT /api/credits/{type}/{id}` keeps a credit
naming a rated-hidden entity at its stored position, and
`PUT /api/casting/{type}/{id}` keeps a rated-hidden voice on the casting for
the same character and identity (a casting the editor removes takes its
voices with it).

A person's **gallery pictures** carry the same rating, default `normal`. One
rated above the viewer's mode is left out of `GET .../work-images`, is a 404
to that picture's PATCH and DELETE, and keeps its slot through a reorder by
an editor who was not shown it. The rationale is
[the decision](../notes/decisions/2026-11-26-content-rating-gates-shared-records.md).

| Record | Connections (`CONNECTIONS`) |
|---|---|
| person | `media_credit` rows, `character_casting_voice` rows (a seiyuu is credited through the castings they voice), `person_role` scopes |
| character | `character_casting` rows. Its identities (`character_identity`) are not records of their own: an identity is visible exactly when its character is, so the public `GET /api/character-identity/{ref}` and its `/entries` answer 404 exactly when the character's own routes do. Its `/entries` filters the identity's cast rows by the same rule as the character's |
| studio | `media_credit` rows |
| publisher | `media_credit` rows, `publisher_scope` scopes |
| vocabulary value | `media_tag` rows, `media_source` rows (a main or reference source naming the value), `system_option_scope` scopes |

A connection is one of three kinds:

- **An appearance** — a row placing the record on an entry. Hidden when the
  entry is **label-hidden**, by its own label or a group's above it. A media-type
  permission gap does **not** hide an appearance: a viewer lacking
  `media_type.game` still sees a person credited only on games.
- **A scope naming a gated type.** A media type named in
  `REQUIRED_LABEL_FOR_TYPE` (`app/services/rbac/gated_types.py`) is a *gated
  type*: every entry of it carries that label. A viewer can see a gated type
  when its required label is not in the viewer's hidden set
  (`can_see_gated_type`). A scope row naming a gated type is a connection,
  hidden when the viewer cannot see that type. **For a person or a publisher,
  a scope naming an ordinary type is not a connection at all** — every credit
  writes a matching role row, so counting ordinary scopes would keep visible
  every person whose only credits are hidden. **For a vocabulary value it is
  one, and always visible** (`Scope(..., ordinary=True)`): an option scoped
  to anime was offered on anime by an admin, so 動畫瘋, Crunchyroll or
  Official site — scoped to anime and to hentai or h-comic — stay in the
  anime Main and Reference Sources pickers of a session that cannot see the
  gated type, used or not. An option scoped to gated types alone is still
  hidden by its scope. The gated types are `h-comic`, `h-game` and `hentai`, so
  a person role, a publisher scope or an option scope naming one is a hidden
  connection for a session that cannot see that type: a club created before
  its first credit (its `club` role is scoped to h-comic alone) and an unused
  H Genre value are hidden by their scope. A studio, director or author
  credited on a hentai is the ordinary case: hidden when every credit is on a
  hidden entry, visible through any other credit the viewer can see - a
  mainstream anime for a studio or director, the adapted h-comic for an
  author, with the hentai credit omitted.
- **A category serving gated types only.** A vocabulary value's own
  `category` is a connection when every tag field drawing on that category
  serves gated types alone (`gated_tag_categories`,
  `DeclaredScope("category")` in `shared_visibility.py`). The code declares
  it, so no row is needed: every value of `H Genre Plot`, `H Genre
  Appearance` and `H Genre Relation` - shared by h-comic, h-game and hentai -
  is hidden from a session that can see none of them, even with no scope row
  and no use. A session that sees one of them keeps the categories. The same
  holds of `H Game Genre` and `H Game Theme`, h-game's genre and theme, which
  serve h-game alone: every value is hidden from a session that cannot see
  h-game. A category shared with an ungated type (Platform, through h-comic's
  `original_source`) is not a connection, and its values follow the two rules
  above: a value used only by a gated entry is hidden through that
  appearance, an unused one stays visible. `Game Genre` and `Game Theme`
  serve game alone, so no gated entry is ever tagged with one of their
  values.

**Club membership is not a connection.** `person_membership` never makes a
hidden club or artist visible. A visible club's `/members` omits the members
the viewer cannot see, a visible artist's `/clubs` omits the hidden clubs, and
either route 404s when the person asked about is hidden. The two replace
writers keep the rows naming a person the writer cannot see, as the scope
writers below do.

**A peer relation is not a connection either.** `company_relation` never
makes a hidden studio or publisher visible, `franchise_relation` never
makes a hidden franchise visible, and `series_relation` never makes a hidden
series visible; each end reads through its own kind's rule (the
shared-record rule for a studio or a publisher, the label rule for a
franchise or a series). Nor is a person's affiliation (`person_affiliation`): each page
omits the studios or people its viewer may not see, and the person writer
keeps the rows naming a studio it cannot see. A visible record's
`/related` omits the related records the viewer cannot see, and 404s when the
record asked about is hidden; the list's `has_relations` counts only visible
related records, so a library's Relation filter cannot reveal one; and the
editor's candidates are the kind's list, filtered the same way. The replace
writer keeps the rows naming a record the writer cannot see, and refuses one
it names (422). One class, `PeerRelations` in
`app/services/domain/peer_relation.py`, holds these rules for both.

So crediting somebody on a visible entry reveals them and removing that credit
hides them again; nothing is stored. The rule is one SQL condition
(`_hidden_condition`: `content_rating IN hidden ratings` for a rated model,
OR `EXISTS connection AND NOT EXISTS visible connection`, built on
`hidden_label_ids` and `_hidden_by_label`), applied three ways:

| Helper | Use |
|---|---|
| `apply_shared_visibility(query, model, db, viewer)` | list, search and option routes — a filter, so pages do not shrink after `LIMIT` and a list costs no per-row query |
| `shared_record_visible(db, viewer, model, id)` / `require_visible_shared(...)` | detail routes, `/entries`, writes, `/api/covers` and image attach — callers 404 with their own not-found message |
| `hidden_scopes(db, viewer)` / `without_hidden_scopes(...)` | the gated types a viewer cannot see, left out of a visible record's `roles` / `scopes` and of `role-scopes`; a `?scope=` naming one answers `[]` |
| `hidden_ratings(viewer)` | the content ratings above the viewer's mode, for the readers that name people, studios and publishers on another record's page, the writers that keep those rows, and the gallery |

The connection tables are **aliased** inside the condition. The person list
already joins `person_role` to filter by role, and an unaliased `EXISTS` over
the same table would correlate to the caller's row instead of scanning its
own.

**A visible record omits its hidden connections.** Counts and entry lists go
through `filter_visible_pairs`, as before; a person's and a character's
`/entries` additionally drop label-hidden rows *whole*, so no empty group is
left naming the hidden work's media type. A scope the viewer cannot see is
left out of the record's `roles` / `scopes`, and the full-replace writers
(`PUT /api/person`, `PUT /api/publisher`, `PUT /api/options`) **keep** those
rows, because a form that never showed them cannot mean to delete them.

Hidden means what it means for an entry: absent from list, search, filter and
combobox endpoints; **404** on the detail route, its sub-routes and its
writes; its photo or logo not served by `/api/covers`. The `viewer=None`
convention holds here too.

## Gated types

A **gated type** is a media type every entry of which carries one content
label. `REQUIRED_LABEL_FOR_TYPE` (`app/services/rbac/gated_types.py`) names
them, derived from the labels in `app/services/rbac/labels.py` that set
`gated_type`; today it is `{"h-comic": "h-comic", "h-game": "h-game", "hentai": "hentai"}`. A session can see a gated type
when its mode shows the required label, which means `unrestricted`: each of
the three labels has `unrestricted` as its lowest mode (see
[Access modes](access-modes.md#access-modes--which-objects-those-operations-reach)).
The role axis agrees: the type's `media_type.*` permission is locked on for
`user` and `super` and locked off for `guest` and `shared`
([Locked grants](roles.md#locked-grants)), so a guest or shared session never sees a
gated type whatever its mode, and a member sees one only in a mode showing
its label.

Nothing about a gated type's label is left to an admin, because a missing
label means a public entry. The mechanics are shared by every gated type
(`app/services/domain/gated_labels.py`):

- **Defined in `labels.py`**, and its row created by its type's migration
  (`h1c2o3m4i5c6` for h-comic, `h2g3a4m5e6t7` for h-game, `h2e3n4t5a6i7` for
  hentai) and by `ensure_labels` on every start, which finds the row by key
  and so adopts one made by hand rather than duplicating it. No route deletes
  a label.
- **A gated label belongs to its gated type only.** A media entry carries its
  own type's gated label and no other — a hentai carries `hentai`, never
  `h-game` — and an entry of one of the nine ungated types carries none. A
  collection, franchise or series may carry any number. The entry label PUT
  refuses any other with **422** naming the label and the type, before
  anything is deleted (`refuse_misplaced_gated_labels`); one already stored
  (older data, a Pull) is removed by `remove_misplaced_gated_labels`, the
  first step of the invariant pass below after `ensure_labels`, and the
  `nsfw` that came with it stays.
- **Stamped on every entry of the type on every write path**: the registry's
  `progress_hook` on create, update and the tracker PATCH; and
  `enforce_gated_label_invariants` after Pull restores the type's own tab
  (H-Comic, H-Game, Hentai), Franchise or any label tab, and in the Labels
  part, last in every type's Sync (`enforce_gated_label_invariants(db,
  [type])`).
- **Stamped on every franchise whose type list names the type's franchise
  type** (`H-Comic` -> `h-comic`, `H-Game` -> `h-game`, `Hentai` -> `hentai`;
  a franchise holding `H-Comic` and `Hentai` carries both): when the resolver
  auto-creates one, when a franchise is created, updated or patched with that
  type, and by the same invariant pass.
- **Never removable**: a label replace on a gated entry, or on a franchise
  whose types require it, whose new set lacks the required label is refused
  with 422 before anything is deleted (`refuse_label_removal_on_entry` /
  `refuse_label_removal_on_franchise`).
- **Kept in its own franchises, both ways.** A mainstream entry under a gated
  family's franchise would be hidden by that franchise's label, and a gated
  entry under a mainstream franchise would put a gated work in a public group.
  `FRANCHISE_FAMILY_FOR_TYPE` sorts franchise types into families - `H-Comic`,
  `Hentai` and `H-Game` are the one `restricted` family - and every write path
  keeps an entry in its own ([entry-types.md](../entry-types.md#franchise-families-franchise_family_for_type-apputilsconstantspy)).
  A franchise's labels follow its type list, not the entries it holds: an
  h-game in a franchise typed `H-Comic` alone leaves that franchise carrying
  `h-comic` only, and the h-game is hidden by its own `h-game` label.

The label handling lives in `app/services/domain/gated_labels.py` and is driven by
`REQUIRED_LABEL_FOR_TYPE` and `FRANCHISE_TYPE_FOR` alone: a further gated
type adds a label with `gated_type` set in `labels.py` and its
`FRANCHISE_TYPE_FOR` entry, and every bullet above applies to it.

With the label on every entry, the ordinary gates hide the type everywhere
`enforcement.py` reaches, and the shared-record rule above hides everything
connected only to it. `/api/auth/me`'s `visible_gated_types` tells the SPA
whether to offer the type at all: `AuthContext` exposes it, and one helper,
`canSeeGatedType` (`frontend/src/lib/gatedTypes.js`), is what both SPA
permission surfaces ask - `<ProtectedRoute gatedType="h-comic">`,
`gatedType="h-game"` and `gatedType="hentai"` around each type's library and
detail routes, and the nav row's `gatedType` in `navigation.js` - along with
every picker, tab, list and favourite grid that names the type
([frontend/components.md](../frontend/components.md#gated-media-types)). A
`super` account in a narrower mode is not shown the type either: the gate is
the mode's label, not a capability.

### What a narrow session is not told

A session that cannot see a gated type is not told the type exists. Each
surface below narrows by what the code already declares (`gated_types.py`), so
a second gated type needs no edit to them:

| Surface | Left out |
|---|---|
| `GET /api/constants` | a vocabulary serving only hidden gated types (`TYPE_ONLY_VOCABULARIES`: `h_comic_region` and `h_comic_animation_status` with h-comic, the `h_game_*` keys with h-game, `hentai_source_material` with hentai, `h_comic_originality` only when h-comic and hentai are both hidden, `h_comic_usefulness` only when h-comic, h-game and hentai all are), its key from `media_type`, a franchise type stamped only for it from `franchise_type` (`H-Comic`, `H-Game`, `Hentai`), a person role scoped only to hidden types from `person_role` (`club`), a category serving only hidden types from `option_categories` / `tag_categories` (the H Genre categories, when every type they serve is hidden; `H Game Genre` and `H Game Theme` with h-game) |
| `GET /api/person/role-scopes`, `/role-counts` | the gated type from every role's scopes, and a role scoped only to it (`club`) entirely |
| `GET /api/notes/sections?owner_type=h-comic` (or `h-game`, `hentai`) | the whole answer: 400, as for an unknown owner type. No other owner type lists `h_comic_highlights` / `h_game_highlights` |
| `GET /api/auth/me` | the type from `visible_gated_types` |
| `GET /api/constants/external-apis` | the type's row in `media`, the type from every service's `feeds`, and a service feeding only hidden types (DLsite with h-game) entirely |
| `GET /api/search` | the type's bucket key from `results` - absent, not empty |
| `GET /api/hentai/search-mal`, `/api/hentai/mal-prefill/{mal_id}`, `/api/h-comic/search-mal`, `/api/h-comic/mal-prefill/{mal_id}`, `/api/h-game/search-igdb`, `/api/h-game/igdb-names/{igdb_id}` | the whole answer: 404, as for a route that does not exist, after `manage.catalog` (`require_manage_catalog_on` in `app/routers/_gated_type.py`, through `can_see_gated_type`). These Add-tab routes name no entry, so the entry gate has nothing to hide; they ask of the type |

The mirror is `unrestricted`, which is told everything. The SPA adds nothing
to this list - it draws what the server tells it - but it does leave the
type's nav row, routes, tabs and pickers out rather than render them empty.
