# Documentation index

Last verified: 2026-12-13

A long topic is an index page plus a folder of the same name: `api.md` lists its
pages and `api/` holds them. Open the index, then the one page you need.

Each file carries a `Last verified` line; if the code and a doc disagree, the
code is right and the doc needs the fix.

## Start here

| Read this | When you want to |
|---|---|
| [setup-local.md](setup-local.md) | get the app running on a new machine (Windows or Linux) |
| [switching-environments.md](switching-environments.md) | hand work over between the **company** and **personal** machines — what to push, when to Backup/Pull the data, which database is at which revision, where the recovery dumps are |
| [to-do-next.md](to-do-next.md) | see the work that is decided but not built, in the order it is to be built. No status and no claiming; an item is deleted in the change that builds it |
| [open-items.md](open-items.md) | see what is known-broken or undecided and nobody is working on. Everything in it is open by definition; an item is closed by deleting it in the same change that fixes it |
| [architecture.md](architecture.md) | know how a request flows and where code lives |
| [entry-types.md](entry-types.md) | understand what a collection / franchise / series / media entry is and what each media type supports |

## Reference

| File | Scope |
|---|---|
| [business-logic/](business-logic/README.md) | what the system does: rules (R01–R18), data control (D1–D7), pages (P1–P4), access. The pages below say how it is built and point here |
| [data-model.md](data-model.md) | every table, every column, links between tables, computed fields |
| [migrations.md](migrations.md) | adding an Alembic revision, checking there is one head, fixing a fork |
| [options.md](options.md) | every vocabulary: code enums (Tier 1), system options (Tier 2), people/studios (Tier 3), fixed constants |
| [api.md](api.md) | every endpoint by router — method, path, auth, params, body, response |
| [data-actions.md](data-actions.md) | Fill, Replace, Calculate All, Clean — end to end; Backup and Pull are [external-sources/google-sheets.md](external-sources/google-sheets.md) |
| [external-sources/](external-sources/README.md) | Every outside source, one page each: when it is asked, what it writes, how a failure is reported |

## Systems

| File | Scope |
|---|---|
| [systems/orders.md](systems/orders.md) | lists, sections, items, release orders, the editor and the guide |
| [systems/relations.md](systems/relations.md) | relation kinds, write/read rules, the relations canvas |
| [systems/game-choices.md](systems/game-choices.md) | a game's choice graph: items (blocks, choices and conditions), connections, groups, personal done marks and notes, the save link, the Choices card and popup |
| [systems/plan-next.md](systems/plan-next.md) | watch-next / read-next / rewatch, size buckets, the Plan page |
| [systems/notes.md](systems/notes.md) | the note registry, sections, validation, the Notes card, remark-as-note |
| [systems/quotes-memes.md](systems/quotes-memes.md) | quotes and memes, pickers, pages |
| [systems/resources.md](systems/resources.md) | the site-wide Resources page: groups and items, reorder and move, the Resources tab |
| [systems/credits-and-tags.md](systems/credits-and-tags.md) | people, studios, credits, tags (Tier 3 entities) |
| [systems/aliases.md](systems/aliases.md) | source values and aliases: what MAL, TMDB and IGDB return per entry, resolution per media type, pending, the Alias Review page and its map / new option / block, per-type blocking and its cleanup, Fill vs Replace tagging, tag provenance, Backup / Pull |
| [systems/requests.md](systems/requests.md) | requests and reports: filing, the open-request limit, editing your own, the inbox |

## Access

| File | Scope |
|---|---|
| [account.md](account.md) | for the people who use the site: kinds of account, getting one, signing in, switching access mode, recovering an account, Settings, requests, and the admin's account pages, as they are experienced. Rules in [business-logic/access.md](business-logic/access.md) |
| [catalogue.md](catalogue.md) | for the people who use the site: what is the shared catalogue and what is your own data, down to each Notes section. No technical detail |
| [viewers.md](viewers.md) | for the people who use the site: what each viewer — admin, super, user, guest, shared — sees on screen: the header, the pages each gets, and how a page differs between them. Rules in [business-logic/access.md](business-logic/access.md) |
| [authentication.md](authentication.md) | login, JWT cookie, admin seeding, the frontend auth context |
| [authorization.md](authorization.md) | RBAC: roles, permissions, content labels, visibility enforcement, field gating, what a guest sees. Ends with a **Known drift** section naming the three half-finished pieces the authorization redesign has to settle |

## Frontend

| File | Scope |
|---|---|
| [frontend/pages.md](frontend/pages.md) | every public route: what it loads and shows |
| [frontend/admin-pages.md](frontend/admin-pages.md) | every admin route incl. Add / Modify / Delete behaviour |
| [frontend/design-system.md](frontend/design-system.md) | the "archive" visual language: tokens, rules, primitives, page anatomy |
| [frontend/components.md](frontend/components.md) | data layer, theming (light/dark tokens), config catalog, shared components, lib utilities |

## Ops and process

| File | Scope |
|---|---|
| [deployment-selfhost.md](deployment-selfhost.md) | **production, as it runs**: an HP ProDesk 600 G4 mini at home serving `media.cg1618.com` through a Cloudflare Tunnel — the machine, this app's container beside the platform's shared stack, how it recovers unattended, networking, storage, cost and off-box backups |
| [setup-selfhost.md](setup-selfhost.md) | how that box is built, from an unopened used mini PC to a machine serving over HTTPS — every screen and every answer |
| [deploy/README.md](../deploy/README.md) | deploying and rolling back |
| [deploy/recovery.md](../deploy/recovery.md) | disaster recovery |
| [deployment-gcp.md](deployment-gcp.md) | **History.** The GCP deployment that existed and was removed; reviving it means building it again |
| [logging.md](logging.md) | what this app writes to its log stream: the JSON line and its fields, the request id, how to read production, and the `%s`-not-f-string rule. Implements the platform's shared contract |
| [testing.md](testing.md) | test layout, fixtures, how to run, what CI runs, known gaps |
| [dependencies.md](dependencies.md) | every Python and npm package and why it is there |

## History

`notes/` holds material that explains the past rather than the present:
[decisions/](notes/decisions/README.md) (design rationales that still bind, one file per decision), [migrations-history.md](notes/migrations-history.md)
(what each notable Alembic revision did) and [comicvine-link-conflicts.md](notes/comicvine-link-conflicts.md)
(a one-off data reconciliation).

## Conventions

- No page over 3,000 words. A topic that outgrows it is split into a folder beside its index page.
- One topic per file; a vocabulary or table lives in exactly one place and is linked from elsewhere.
- Keys and values are quoted verbatim from code (`"Might Watch"`, `anime-movie`, `SPR 2025`).
- When you change behaviour, update the doc in the same change and bump its `Last verified` line.
