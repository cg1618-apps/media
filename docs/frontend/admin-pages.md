# Admin Pages

Last verified: 2026-12-16

What each page shows and does is in
[../business-logic/](../business-logic/README.md) (P1, P2, P3, `access.md`). Public pages are in [pages.md](pages.md); the shared data layer,
theming and component catalog are in [components.md](components.md); the
server side of every action is in [api.md](../api.md) and
[data-actions.md](../data-actions.md).

All admin routes are lazy chunks (loaded on first navigation). Each sits
inside a `<ProtectedRoute>` naming its own key, and its nav row asks the
same one. The admin account holds no `manage.catalog`, so of these it
reaches the pipeline pages, the inbox, Needs Work, `/images`, the Note pages, the
label reference and the RBAC pages — never the catalogue editors.

| Route | File | Purpose | Key |
|---|---|---|---|
| `/system` | `pages/admin/Admin.jsx` | Control Center: pipelines, announcements, review modals | `manage.pipelines` |
| `/data-history` | `pages/admin/DataHistory.jsx` | Recent adds and edits, and deleted-record audit | `manage.pipelines` |
| `/request-inbox` | `pages/admin/RequestInbox.jsx` | Every account's requests and reports: mark done or declined, reopen, delete | `manage.requests` |
| `/needs-work` | `pages/admin/NeedsWork.jsx` | 待補充 Needs Work: every entry and group marked as not complete yet, a section per common note and one Other section for the rest; change a note, clear a mark | `manage.requests` |
| `/add` | `pages/admin/Add.jsx` + `pages/add-tabs/*` | Create entries, groups, options, quotes, memes | `manage.catalog` |
| `/images` | `pages/admin/Images.jsx` | Image library: upload, filter, detach, delete | `manage.images` |
| `/modify` | `pages/admin/Modify.jsx` + `pages/modify-tabs/*` | Edit an existing row (deep link `?id=`) | `manage.catalog` |
| `/delete` | `pages/admin/Delete.jsx` | Delete with cascade / orphan handling | `manage.catalog` |
| `/defaults` | `pages/admin/FormDefaults.jsx` + `pages/defaults-tabs/DefaultsTab.jsx` | Per-type form defaults | `manage.catalog` |
| `/random-defaults` | `pages/admin/PickerDefaults.jsx` | Per-mode Random Picker default filters | `manage.catalog` |
| `/orders` | `pages/admin/Orders.jsx` | Order lists editor | `manage.catalog` |
| `/relations` | `pages/admin/Relations.jsx` | Relations canvas | `manage.catalog` |
| `/options` | `pages/admin/SystemOptions.jsx` | Read-only view of the fixed lists, options, tags and common options | `manage.options` |
| `/aliases` | `pages/admin/Aliases.jsx` | Read-only view of the external-source names, inverted by source, with the types each covers and the blocked values | `manage.options` |
| `/alias-review` | `pages/admin/AliasReview.jsx` | Alias Review: the source values no alias resolves yet, by source and kind, each with Map, New option and Block, previewed before they are confirmed | `manage.options` |
| `/external-apis` | `pages/admin/ExternalApis.jsx` | Read-only view of which field each external API writes, and whether it fills or replaces it | `manage.options` |
| `/business-logic` | `pages/admin/BusinessLogic.jsx` + `pages/admin/businessLogicTopics.js` | Read-only list of the pipelines' steps, in order: post-processing, Sync, Calculate All, Calculate & Review and each Data Control action | `manage.pipelines` |
| `/roles`, `/users`, `/access-modes` | `pages/admin/{Roles,Users,AccessModes}.jsx` | RBAC administration | `admin.authz` |
| `/content-labels` | `pages/admin/ContentLabels.jsx` | The read-only label reference | `admin.authz` **or** `manage.catalog` |

---

## Pages

| Page | Holds |
|---|---|
| [Control Center](admin-pages/control-center.md) | `/system`: pipelines, backup, calculate |
| [Control Center: the checks and runs](admin-pages/control-center-runs.md) | what each button under Calculate & Fix does |
| [Data history, request inbox and needs work](admin-pages/inboxes.md) | `/data-history`, `/request-inbox`, `/needs-work` |
| [Add page](admin-pages/add.md) | `/add`: tabs, entry form layout, suggestion order |
| [Add page: autofill and external search](admin-pages/add-autofill.md) | the two search boxes and what a pick writes |
| [Add page: saving](admin-pages/add-saving.md) | new groups and characters, duplicate warnings, submit, the group and tier tabs |
| [Add page: media tabs](admin-pages/add-media-tabs.md) | what the game, H-Comic, H-Game and Hentai tabs add |
| [Add page: entity tabs](admin-pages/add-entity-tabs.md) | person, identity, character, studio, publisher, quote, meme |
| [Add page: system option and alias tabs](admin-pages/add-system-tabs.md) | options, scopes, usages, aliases, blocked values |
| [Modify page](admin-pages/modify.md) | `/modify`: finding, opening and saving a media entry or group |
| [Modify page: entity tabs](admin-pages/modify-entity-tabs.md) | studio, publisher, person, identity, character |
| [Delete page](admin-pages/delete.md) | `/delete` |
| [Images, defaults, orders, relations and reference pages](admin-pages/tools.md) | `/images`, `/defaults`, `/random-defaults`, `/orders`, `/relations`, `/external-apis`, `/business-logic` |
| [Options and aliases](admin-pages/vocabulary.md) | `/options`, `/aliases`, `/alias-review` |
| [Roles, users, access modes and content labels](admin-pages/accounts.md) | `/roles`, `/users`, `/access-modes`, `/content-labels` |
