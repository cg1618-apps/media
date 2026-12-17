# Images, defaults, orders, relations and reference pages

Last verified: 2026-12-16

## /images (`Images.jsx`)

Behaviour: [P2](../../business-logic/P2-editors.md#image-library-images).

The image library: every file ever uploaded, from this machine or another,
behind `manage.images` — the route, the Entry tab's Images row and every
`/api/images` call. The admin holds it without `manage.catalog`, so Images is
the one Entry row it sees; attaching an image to an entry still asks the
entry's visibility, which the admin, reading no catalogue, never has. A drop zone accepts multiple files at once
(`POST /api/images` per file); a grid below shows each image's thumbnail,
size, dimensions and what it is attached to.

Three filters, each answering one question: **Unused** (no attachment and
no cast row using it as a photo),
**Not on this machine** (the row exists but the file does not — the normal
state of an uploaded image after a machine switch, since uploads never travel
through Backup or Pull), and **Duplicates** (same checksum; always empty in
practice — checksum is unique — and kept to prove dedup rather than to find
anything to fix).

**Deletion is unused-only by design.** The API accepts
`DELETE /api/images/{id}?force=true` against an attached image, but no button
here sends it — removing an image that is still in use is a decision made at
the place that uses it (detach there first), not a blanket "delete anyway"
from the library. Each tile's **Detach** button removes one attachment
(`DELETE /api/images/{id}/attach/{attachment_id}`); an uploaded image stays in
the library, a downloaded one goes with its last attachment (see
[api/images.md](../../api/images.md#images--apiimages)). A cast photo shows as **Cast photo
×N**; it has no attachment to detach, and is changed in the entry's cast
editor instead. **Delete** is disabled until every attachment and cast photo
is gone.

## /defaults (`FormDefaults.jsx`)

One tab per `FORM_TABS` entry (`DefaultsTab.jsx`) — every media type, the
three grouping tiers, and the four Entity tabs (studio, publisher, person,
character). Fields come from
`config/formFields/fieldMeta.js` (label, control, option source, `coerce`
rule); values are stored per type via `/api/form-defaults/<type>` and applied
by `useFormDefaults` when an Add form is created. The page reads the config
through the form-defaults query (`useFormDefaults()`) beside the suggestion
lists, and opens once both are in; a config that cannot be read opens it on the
built-ins with an error toast. Each tab keeps its unsaved draft while another is
open, a dot marks every tab with one, and leaving the page with any asks first.
**Save** (`PUT`) writes the type's config into the query cache, and "Reset"
(`DELETE`) deletes the stored defaults for that type and drops it from the
cache, so Add and Modify open on the change without a stale read. No image field takes a default - `cover_image_file`,
`logo_file` and `photo_file`, and their focal points `cover_image_focus`,
`logo_focus` and `photo_focus`, are all `control: "none"`,
`defaultable: false`, since an image is set through `ImagePicker` and a
default would stamp one picture (or one crop) on every new record - and `useFormDefaults` skips a stored value for
any field marked `defaultable: false`, so such a value never applies from
where the page cannot clear it. It likewise skips a stored value for a `control: "select"` field
whose options do not include it - a gender saved as `Female`, outside
`GENDERS` - because the select shows such a value as blank while the form
would still post it and be refused with a 422.

**The auto-fill column.** Each auto-fillable field has a tick in the third
column, under one heading at the top of the tab, **Fill when choosing an
existing entry**: a ticked field is one a pick in the Add tab's
"Auto-fill from existing entry" box may fill. The pick is fill-only
(`fillOnlyAutofillPatch` in `lib/autofill.js`, the same rule as a MAL pick's
`blankOnlyPatch`): a ticked field takes the picked entry's value only while
the form's field is blank, an empty list, or still at the type's starting
default, and a value the picked entry lacks clears nothing. A franchise,
series or collection picker fills its id and its name together, and only
when both are blank. The toast says whether anything was filled ("no blank
field to fill" when nothing was). The ticks carry no text of
their own; each has the accessible name "Fill <field> when choosing an
existing entry", which is all that names it below `md`, where the grid
collapses and the heading is hidden. A field that cannot be auto-filled shows
a dash in the column. Each group header offers **Select all** while any of
its fields is unticked, and drops it once all are; there is no group-wide
untick - a field is unticked by its own box.

**Restricted Prefill** sits under the Sources field on every type that has
one: which restricted source names a new entry is prefilled with
(`restricted_prefill` in the stored config). h-comic has one per region, JP
and KR; every other type has one. game and h-game have no built-in names, so
theirs starts empty and offers nothing while typing, but any name typed is
prefilled like the others. Each is edited as a list of
names, with every name the type (or region) has suggested as you type and a
**Prefill suggested** button that adds the missing ones. Unpicked, it shows
the built-in prefill; a pick applies to new entries, to the Prefill button
on Add and Modify, and to h-comic's region change, and the undo button returns
it to the built-in. The Sources field on this page leaves the restricted group
out, since those rows are the pick's.

`h-comic`, `h-game` and `hentai` are present here for a session that can see
them, and their auto-fill ticks drive each Add form's copy-an-existing-entry
box. `h-game`'s four multi-choice lists offer no default, since their unset
state is `null`, "not recorded"; auto-fill copies them as they are, `null`
included (`buildAutofillPatch` keeps any field whose blank form value is
`null`). `hentai`'s `mal_id` and `anidb_id` are hidden (the single-entry Replace
the Add page runs after a create derives each from its link), and `mal_link`
and `anidb_link` are auto-filled by default - copying a link copies its id,
which that Replace derives again.
`h-comic`'s `mal_id` is hidden the same way and its `mal_link` is auto-filled by
default. Switching a link off here stops it being copied.

`game` is present here like any other media type, and its auto-fill ticks
drive the Game Add form's copy-an-existing-entry box (`BUILTIN_AUTOFILL.game`
until a set is saved for it).

**Repeater defaults (sources, game copies).** `sources` on every media tab and
`copies` on the Game tab are lists of rows, not single values, so
`DefaultValueControl` renders the Add form's own editors — `SourcesEditor` and
`GameCopiesEditor` — inline, laid out across the full row rather than squeezed
into the value column. What the admin builds here is what a new entry starts
with: a game can default to one "Steam / Owned" copy instead of no copies at
all. The Game tab hides the main-access block exactly as its Add form does
(`showAccess: false`), since a game is owned rather than streamed. Rows are
templates, so `useFormDefaults` strips any `system_id` off them on read — a
default row must insert, never update someone else's row. Modify is unaffected:
it reads `sources` and `copies` off the saved entry and takes only scalar
fallbacks from the defaults.

**My Rating** takes a default on every tab whose Add form draws one - each
media type, the three grouping tiers and the four Entity tabs - so a new
record can start rated. On a tier or an entity it is the viewer's own rating,
saved by the record's own create request (`MyRatingFields`), and
it is never auto-filled: another record's rating is not the new one's.

**Types & Scopes (person).** The person tab's `roles` field is the person
form's own `PersonRoleMatrix`, fed the same `GET /api/person/role-scopes`, and
laid out across the full row like a repeater. A configured set is the roles a
new person starts holding: the Add form keeps them in its person form
(`personForm.roles`) and posts them as `roles`.

The Entity tabs (studio, publisher, person, character) are defaults-only: their Add forms
have no "auto-fill from an existing record" search, so every one of their
fields is `autofillable: false` and `DefaultsTab` drops the auto-fill column
for them entirely.

## /random-defaults (`PickerDefaults.jsx`)

Behaviour: [P4](../../business-logic/P4-reading-pages.md#random-picker-and-picker-defaults).

What each Random Picker mode opens with. A mode strip (`components/picker/ModeStrip.jsx`,
the picker's own, as buttons) offers Franchise, then every type the session may see, in the picker's order, and opens on Franchise;
each mode loads through `usePickerData`, the same hook the picker uses, so the
panel shows exactly the picker's filters - including the chips of a dynamic
filter, derived from the current lists - opened on what is saved. The footer
counts the chips on and how many entries match them now, marks unsaved
changes, and offers a **Weighted** checkbox (whether the mode draws
weighted, on unless saved off), **Save** (`PUT /api/random-picker-defaults/<mode>`
with only the chips that are on, and `weighted`) and **Reset to none**
(`DELETE`, after a confirm, which leaves the mode unfiltered and weighted). The Franchise mode has no Weighted checkbox: it always draws evenly. Saving writes the new defaults into the picker's query cache, so
the picker opens on them at once. One mode is edited at a time: leaving a
mode with unsaved changes asks first, and discards them on yes.

## /orders (`Orders.jsx`)

Behaviour: [P2](../../business-logic/P2-editors.md#building-an-order-by-hand-orders).

Lists every order list (`GET /api/order/lists`, with the
`auto=exclude|only` filter for generated Release Orders), opens
`OrderEditor` for items, sections and reordering, and can duplicate or
delete lists. Built-in orders are kept in line by the Sync and by every
save, so the page has no button for them. The scoped owner and the open order are `?owner=` and `?order=`
in the URL, which is how a hub's or the full page's "Edit" opens one order.
Details in [systems/orders.md](../../systems/orders.md).

## /relations (`Relations.jsx`)

Behaviour: [P2](../../business-logic/P2-editors.md#editing-relations-on-the-canvas-relations).

Picks a lens (franchise or collection) and renders `RelationGraph`
(`GET /api/media-relation/graph`), with drag-to-connect, the edge inspector,
undo and scope reset. The picked lens is `?owner=<tier>:<system_id>` in the
URL - the key `/orders` uses - so a reload or a hub's "Edit relations"
link opens on that scope. Details in [systems/relations.md](../../systems/relations.md).

## /external-apis (`ExternalApis.jsx`)

Read-only, and the third of the inventory pages: `/options` says what the
vocabulary offers, `/aliases` says what an API's English becomes, and this one
says which **columns** an external API writes at all — and whether it fills
each or replaces it. Served by `GET /api/constants/external-apis` from
`app/services/integrations/catalog.py`; the prose version, with the mapping
rules the catalog omits, is [external-sources/README.md](../../external-sources/README.md).

The page has no subtitle; under the title, links to System Options, Alias
Conversion, Alias Review and the Control Center. Then two lists up front:

- **When a source is asked** — the catalog's `when_asked` rows: a save
  fetches nothing, on every media type and entity;
  Autofill & update is the single Replace the Add page and Save & Replace
  also call; Fill takes entries with something missing; Replace takes every
  linked entry; Download missing covers runs Fill on each media entry whose
  cover file is gone.
- **Overwritten by Replace** — every field whose rule is `overwrite`, with
  the sources that write it, computed from the catalog rather than written
  into the page.

The page is not laid out as a Fill column beside a Replace column:
`apply_single_replace_*` calls the same `autofill_*` function Fill calls, so
nearly every value would print twice. It states one rule per field; the
`overwrite` rule says that Replace rewrites the field and Fill writes it only
when empty.

One section per media type, in `PIPELINES` order, each holding the id it is
keyed on, the requests it costs per entry, chips for the pipelines it actually
has, a note on when its sources run, and one table per source. A type with
several sources says how they combine: Anime / Anime Movie / Manga / Game /
H-Game are `merged` (every source the entry has an id for is asked), Movie /
TV Show / Cartoon are `as-needed` (TMDB asked only while a column it fills is
empty or its genres were never recorded, and OMDb only while an IMDb rating
is, except under the bulk Replace, which asks both), Book is `either-or` (a
`mal_link` routes to Tenrai and AniList, otherwise Open Library). Below the
sections, a service table with the env var and rate limit behind each API and
what a missing key does, and a legend for the seven rules.

Colour carries one thing only: `overwrite` takes the brand chip, everything
else is muted — design rule 1, and the whole point of the page in one glance.
The media-type key reuses `config/scopeColors.js`; Studio has no hue because
it is not a media entry.

The four pipeline chips (`in Fill All`, `bulk Replace`, `fill only`, `stops on
quota`) are derived server-side from `PIPELINES`, never declared in the
catalog, so flipping `in_replace_all` on a spec lights the page up without
anyone remembering this file.

## /business-logic (`BusinessLogic.jsx`)

Read-only, listed under the Note tab, but gated on `manage.pipelines` rather
than the `manage.options` its neighbours ask: it explains the Control
Center's actions, so it takes their gate - the super role and the admin both
hold it. Both surfaces ask it: the row carries `requires: "manage.pipelines"` in
`config/navigation.js`, and the route sits in `App.jsx`'s
`<ProtectedRoute permission="manage.pipelines">` block beside `/system`.

The content is data. `businessLogicTopics.js` exports `BUSINESS_LOGIC_TOPICS`,
one topic per slip, each a list of steps; a step is a short line, or
`{ title, on, steps }` - `on` the types or records it runs on, shown small
beside it, `steps` nested steps numbered under it (2.1, 2.2, ...).
`BusinessLogic.jsx` only numbers and lays them out, with no lede above the
page or a topic. A new topic is a new entry in that array.

The topics, in order, each its steps in the order the code runs them and
nothing more: **Post-processing** (its nine parts, each with the types it
runs on), **Sync** (its seven parts, each with the types it runs on),
**Calculate All** (its four steps, the Sync's three parts under the last),
**Calculate & Review**, **Autofill & Update**, **Autofill & Update
(entity)**, **Fill**, **Replace**, **Fill
All / Replace All**, **Pull**, **Backup**, **Clean Orphans**, and
**Calculate & Fix runs and checks** (the block's three groups and their
buttons). The rules behind each step are in
[data-actions.md](../../data-actions.md). The file's header names the code
each topic's order comes from, and the page changes in the same commit as
that code. `BusinessLogic.test.jsx` pins the post-processing, Sync and
Calculate All orders.
