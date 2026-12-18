# Publisher — `/api/publisher`

Last verified: 2026-12-16

Tier 3 entity CRUD for publishers and distributors — a games publisher, or a
Taiwanese licensor — plus the reverse-credit read the public publisher page
uses (`app/routers/publisher.py`). Its one source is IGDB.

It answers as [studio](studio.md) does, route for route, except for `scopes`,
the single `country`, and having no MAL link and no `/people`. What both share
with the other entities is in
[API: what entity and group routes share](entity-and-group-routes.md).

| Method   | Path                  | Auth   | Description |
| -------- | --------------------- | ------ | ----------- |
| `GET`    | `/?scope=`            | `view.publisher` | List publishers, sorted by `display_name` case-insensitively; `scope` narrows it to one media type ([below](#scopes)). |
| `GET`    | `/{system_id}`        | `view.publisher` | One publisher, by public_id or UUID. 404 if absent or hidden. |
| `GET`    | `/{system_id}/entries`| `view.publisher` | The entries this publisher is credited on, grouped by media type, each a credit card — the shape and rules of [`GET /api/studio/{system_id}/entries`](studio.md#get-apistudiosystem_identries). 404 if absent or hidden. |
| `GET`    | `/{system_id}/related`| `view.publisher` | [The related companies](entity-and-group-routes.md#related-records) — studios and publishers. |
| `PUT`    | `/{system_id}/related`| Admin  | [Replace them](entity-and-group-routes.md#related-records). An item's `kind` defaults to `publisher`. |
| `POST`   | `/name-matches`       | Admin  | [The Add page's name check](entity-and-group-routes.md#adding-an-entity). |
| `POST`   | `/`                   | Admin  | Create a publisher with its scopes. Body: `PublisherCreate` plus `rating` and `image_id` (the logo). |
| `PUT`    | `/{system_id}`        | Admin  | Full update. Body: `PublisherUpdate`, plus `rating`, `image_id` and [`related`](entity-and-group-routes.md#related-records). |
| `PATCH`  | `/{system_id}`        | Admin  | [Partial update](entity-and-group-routes.md#editing-an-entity-inline) of the `PublisherBase` columns. `scopes` is not a column: edit it through `PUT`. |
| `POST`   | `/{system_id}/autofill` | Admin  | [Autofill](entity-and-group-routes.md#autofill) from [IGDB's company record](../external-sources/igdb.md#a-companys-own-record); an IGDB page link has its id looked up by the slug. 422 when the publisher has no IGDB link. |
| `DELETE` | `/{system_id}?credits=N` | Admin  | [Delete](entity-and-group-routes.md#deleting-an-entity). `credits` is the `credit_count` the publisher's response carries for the editor. |
| `POST`   | `/{system_id}/merge`  | Admin  | [Merge](entity-and-group-routes.md#merge) `source_id` into this publisher: credits and relations as a studio's, and the scopes of both. |

**`PublisherResponse`** (`app/schemas/publisher.py`) — `PublisherBase` fields
(the four names, `display_name_field`, `logo_file`, `logo_focus`,
`founded_date`, `defunct_date`, `country`, `website_url`, `igdb_id`,
`igdb_link`, `scopes`, `content_rating`) plus `system_id`, the viewer's own
`my_rating`, the resolved `display_name`, and the viewer-resolved fields
[`StudioResponse` carries](studio.md#the-studio-response): `credit_count`,
`media_types`, `restricted`, `display_logo_file`, `display_logo_focus` and
`has_relations`.

`founded_date`, `defunct_date` and `igdb_id` follow
[the studio's rules](studio.md#what-a-studio-write-checks), and a rename
reaches every credited entry as a studio's does.

**No MAL enrichment.** There are no `mal_id` / `mal_link` fields on the schema
at all: MAL has no record of a games publisher or a Taiwanese distributor, so
there is nothing to fetch from it.

## Scopes

Which media types this publisher is offered on: a bare `list[str]` of
hyphenated media-type keys, not the `{role, scope}` pairs
`PersonResponse.roles` carries, because a publisher holds exactly one role. A
value outside `legal_scopes("publisher")` is a 422.

- **`GET /?scope=`** returns the publishers offered on that type. Omitted, it returns **everything, including publishers holding no scope at all** — the admin list page must be able to see a publisher in order to give it one. There is no `/role-scopes` counterpart to person's: one role means `legal_scopes("publisher")` is a constant the frontend holds.
- **Zero scope rows means offered *nowhere*, not everywhere** — the opposite of `system_option_scope`. See [data-model/companies.md](../data-model/companies.md#publisher_scope).

The write semantics differ per writer, deliberately:

- `POST` creates a new publisher with the scopes sent; a known name is refused, so it never touches an existing publisher's scopes.
- Crediting a publisher on a media entry is **additive** — the entry's type is added and none is removed (`resolve_publisher`).
- `PUT` is a **full replace** — this is the one path an admin uses to take a scope away, so it must be able to. It keeps the scope rows the editor cannot see.
- `merge` **unions** both sides' scopes onto the survivor: a merge must never narrow.

**A hidden publisher.** A publisher is a
[shared record](../authorization/shared-and-gated.md#shared-records) whose
connections are its credits and its scopes naming gated types. One whose every
connection is hidden, or which is rated above the viewer's access mode
([content rating](person.md#content-rating)),
[is absent](entity-and-group-routes.md#a-hidden-record). A visible publisher's
`scopes` omit a gated type the viewer cannot see, and a `?scope=` naming one
answers `[]`.
