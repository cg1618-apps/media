# Write binding and note scope

Last verified: 2026-12-13

### Write binding

**A write answers exactly what a read would.** Nine routers — the per-type
entry routes, `casting`, `credits`, `quote`, `meme`, `note`, `media_relation`,
`order`, `images` — resolve a client-supplied entry id through
`entry_visible` before writing, and a hidden or nonexistent entry gets the
same answer a `GET` of it would: the per-type routes and `casting`/`credits`
their existing 404, `media_relation`/`order` their existing
`400 "Referenced entry does not exist."`, `note` its existing
`404 "Owner not found."`, `images` its existing `404 "Entry not found."`.
`entry_visible` (`enforcement.py`) is the single place this is decided;
nothing else re-implements the check. No route gained a new status code or a
new message — a 403 would itself confirm the entry exists, which is the
property being protected.

`images.py`'s `POST /api/images/{image_id}/attach` is gated by
`require_manage_catalog` first — that answers *may this account write the
catalogue at all* — and only then, when `owner_type` names a media type,
calls `entry_visible` to answer *may it reach this particular entry*. A
holder of `manage.catalog` who lacks an entry's restriction label would
otherwise be able to attach a cover to (and so overwrite the cover of) an
entry it cannot even read; the same trap `casting.py`'s `_resolve_entry`
documents. An entity owner (`staff`, `character`, `publisher`, `studio`) is a
shared record and is asked through `shared_record_visible`, with the same 404;
a `character-identity` owner is visible exactly when its character is
(`identity_visible`).
`quote`/`meme` carry no content label, so attach skips the check for them —
there is nothing for it to test.

`_factory.py::_get_or_404`'s `viewer` parameter **has no default, and must not
be given one**. `entry_visible` returns `True` for a `None` viewer, so a
default silently closes the check on every call site that omits it,
including the four per-type write routes across all twelve media types.
Required means a write route that forgets it is a `TypeError` rather than a
silent grant.

That is nine routers, not *every* route in the app.
`POST /api/data-control/replace/{key}/{entry_id}` is deliberately outside it —
see the residuals below — so do not read the list of nine as proof of
completeness.

Three routers — `quote`, `note`, `meme` — take a `(type, id)` pair from the
client but write against the id alone. **The type in the payload is not
evidence of anything**: gating on it checks the wrong `media_type.<key>`
permission while the label half, keyed on `media_id`, still bites, which is a
silent bypass of the type axis alone. All three share
`enforcement.require_visible_media(db, viewer, entry_id, detail)`, which
resolves the type from the media row and raises the caller's own 404. The
helper exists because the shortest form has to be the safe one.

`content_labels.py`'s eight assignment routes (a GET and a PUT per entry,
collection, franchise and series) bind the same way, through `_resolve_entry`
/ `_resolve_group`: assignment is `manage.catalog`, which
says nothing about which objects a session reaches, so a narrowed editor who
knew the id could otherwise clear the very label hiding the thing from them.
Both answer 404 in the words the router already uses for missing. A replace
that would drop a gated type's label from one of its entries or from a
franchise of its franchise type (`h-comic` / `H-Comic`, `h-game` / `H-Game`, `hentai` / `Hentai`)
is a **422**, checked before anything is deleted - see
[Gated types](shared-and-gated.md#gated-types).

A media entry's, collection's, franchise's or series' Add and Modify carry
the label set too, as `content_labels`, and write it by the same rules
(`app/services/domain/content_label_writes.py`, shared with these routes),
last in the save's one commit: a label can hide the record from the editor's
own mode, so nothing in the save may come after it, and a refusal leaves the
whole save unwritten. The SPA writes labels only that way.

**Accepted residuals, deliberately not closed here:**

- `franchise.py` stores `cover_entry_id` unvalidated. The consequence of a
  mismatched or hidden id is a cover image, not a data leak.
- `POST /api/data-control/replace/{key}/{entry_id}` (`data_control.py`, every
  media type) takes a client-supplied entry id, is gated by
  `require_manage_pipelines` alone and never asks `entry_visible`:
  `services/pipelines/runner.py` answers 404 "<label> entry not found" for a
  missing entry and 200 "Successfully updated <display_name>." for a hidden
  one — a write, an existence oracle and a title leak. It is left alone on
  purpose: gating it while `Replace All` in the same router stays ungated
  would enforce the object axis incoherently inside one subsystem, and what
  the object axis means for a pipeline is the parked policy question (a
  `manage.pipelines` holder already rewrites every catalogue row through
  Pull All; without `admin.authz` it skips the account and label tabs).
- `note.py`'s owner guard waves through an `owner_id` naming neither a
  `media` row nor a hidden collection, franchise or series, because a visible
  group is a legitimate owner. A *nonexistent* id therefore reaches the
  insert and fails on a foreign key, surfacing as a 500, while a hidden id
  answers 404 — so on that one path hidden and missing are still
  distinguishable, by the status code rather than by the body.

### Accepted residuals

- An account's own seasonal counters (`/api/seasonal/`, `/{seasonal_id}`)
  include hidden entries. Those routes are behind `self.list`, so this leaks a
  count to accounts that keep a library, never to the public. The catalogue
  counts (`/api/seasonal/catalogue`, and `/api/statistics/catalogue` behind
  `view.statistics`) are narrowed to what the viewer may see.
- A hand-built order's summary on `GET /api/order/lists` - `media_types` and
  `item_count` - counts its hidden items (`_summarize` takes no viewer). A
  built-in order's summary is counted over the media entries the viewer may
  see (`_summarize_generated`).
- `/static/library/...` files are served without checks. The mount is
  unauthenticated, so anyone holding the URL gets the bytes — but a
  `/static/library/<checksum>.jpg` path is **not constructible**: the key is a
  content hash, so nothing a viewer already knows about an entry yields one.
  An uploaded image is therefore not "secure", only unguessable. Quote images
  under `/static/quotes/` are the same bargain with legacy filenames. A cover
  copied into the library from an entry (`POST /api/images/from-entry`) joins
  this bargain too: the copy is a library image, so it no longer carries the
  source entry's content-label gate (see
  [the decision](../notes/decisions/2026-11-20-entry-covers-are-copied-into-the-library.md)).
  A person's gallery picture is a library image as well: its content rating
  keeps it out of every listing, but its bytes are behind the same mount.
- The image library manager (`GET /api/images`, `manage.images`) lists every
  image and every attachment, a gallery picture of any rating included, as
  it lists covers of entries the editor's mode hides.

  **Covers are not in that bargain, because their keys are
  constructible.** `<owner_type>/<system_id>.jpg` is derivable by anyone who
  learns an entry id from any source, and the cover is exactly the thing a
  content label hides — so `static/covers/` is not mounted at all. Only
  `static/library/` and `static/quotes/` are (`app/main.py`), and covers are
  served by `routers/covers.py`, which asks the same gates the API does before
  opening the file.
- Franchise/series hubs may render empty rather than 404 when all children are hidden.
- **The inbox names every request's target whatever the handler's mode.**
  Filing refuses a target the filer cannot see, but the inbox serves every
  request's target name and link to its handler unfiltered, so a `super`
  sitting in a narrow mode sees the name of a hidden entry somebody reported
  from a wider one. The handler already holds the inbox, and the link still
  404s for a session that may not see it.
- **A Needs Work mark is set or cleared on an owner that exists, visible or
  not**, and the one-owner read answers it. The page itself lists only the
  marks the session may see (`filter_visible_pairs`), so the admin account,
  which resolves no mode, is listed no mark on a media entry.
- A `content_label` row the code does not name reaches **`unrestricted` and
  no other mode**, so it hides its entries from every narrower session. Only a
  hand edit could leave one: the migration refuses to keep a cited one and
  Pull skips one. Fail-closed everywhere it can be: "hidden from
  everyone, the owner included" is not a safe default, because a hidden entry
  404s and therefore looks deleted rather than restricted.

## Note scope

Every entry in `NOTE_SECTIONS` (`app/utils/note_sections.py`) declares a
`scope`, with no default: **`catalog`** (56 sections) holds one shared set of
rows, **`personal`** (16) holds one set per user, and the two `SHAPE_EXTERNAL`
sections - `quotes` and `memes` - declare `None`, because they store no `note`
row and are universal by design. The distinction lives in the registry rather
than in the schema, so reclassifying a section stays a registry edit plus a
data reassignment, never an `ALTER TABLE`. `/api/notes/sections` serves it.

| Scope | Write | Read |
|---|---|---|
| `catalog` | `manage.catalog` | everyone, unfiltered |
| `personal` | any signed-in account holding `self.personal_notes`, own rows only | `WHERE author_id = viewer`, and nothing else: there is no way to read another account's personal notes, the admin included, and a logged-out viewer gets none. An `author` query parameter is ignored |

**Mixed sections.** Thirteen catalogue sections (`NoteSection.mixed`) also
hold personal rows, `note.personal`, beside the catalogue's. Which kind a
write makes is fixed by `manage.catalog`, never by the payload, and nobody
writes both in one section - except in 優點, 缺點 and 優缺點
(`kind_choice`), where a `manage.catalog` holder writes both and picks each
row's kind, personal by default; there a non-editor asking for a public row
is **401**, and switching a row's kind (`PATCH /api/notes/{id}/kind`) is the
editor's, on rows it wrote (**422** otherwise). See
[systems/notes/values.md](../systems/notes/values.md#picking-the-kind):

| Account | Writes in a mixed section | Reads |
|---|---|---|
| `user`, or any account without `manage.catalog` holding `self.personal_notes` | personal rows only | the catalogue rows and its own personal rows |
| `super`, or anyone holding `manage.catalog` | catalogue rows only | the catalogue rows, and any personal rows of its own from before it held `manage.catalog` |
| `admin` | nothing (**401**) - it holds neither `manage.catalog` nor `self.personal_notes` | the catalogue rows of an owner it may see, which with no `media_type.*` grant is none |
| a logged-out visitor | nothing (**401**) | the catalogue rows |

A personal row is edited, deleted, reordered, marked and nested under by its
author alone, and is **404** to anyone else - a member, a catalogue editor,
the `admin` account: `_authorize_edit` exempts no role. A
catalogue row is edited under `manage.catalog` (**401** otherwise). A reorder
renumbers one kind: the catalogue rows for a `manage.catalog` holder, the
caller's own personal rows for anyone else. No write changes a row's kind,
except the kind switch in a `kind_choice` section.

**Two answers, and there is no 403 in this router.** `401` means *you may not
do this kind of thing* — a capability failure, matching what
`require_permission` returns and the one error shape the SPA knows. `404`
means *this object is not yours to see*, in the same words a genuinely absent
row gets, because a 403 confirms a row exists exactly as surely as a 200 does.

| Situation | Answer |
|---|---|
| no `self.personal_notes` (a guest included) | **401** |
| no `manage.catalog`, creating a catalogue note | **401** |
| no `manage.catalog`, editing a catalogue note | **401** — the caller may not edit catalogue notes at all, which is not a fact about this note |
| somebody else's personal note, edited or deleted — whatever the caller's role, the admin's included | **404**, worded identically to a missing one |
| somebody else's personal row in a mixed section - edit, delete, mark, or as a parent (**422 "Parent note not found."**) | **404**, the `admin` account included |
| a catalogue row nesting under a personal row | **422** |

A `DELETE` asks what a write does: the edit rule above, then the section's
write capability (`self.personal_notes` for a personal section,
`manage.catalog` for a catalogue one). A row in a section the registry no
longer knows stays deletable by a `manage.catalog` holder. The admin holds
neither key, so it creates, edits and deletes no note row of either scope.

`tests/api/test_note_status_codes.py` asserts the absence of 403 directly, so
a "clearer" 403 fails the suite rather than quietly reintroducing an oracle.

**Personal values on catalogue rows.** Some catalogue sections' rows carry
values that are each viewer's own - collected and the amount collected,
beaten, completion, my value, and the music and mod statuses
([systems/notes/values.md](../systems/notes/values.md#personal-values-on-catalogue-rows-note-marks)).
They live in `note_mark`, one row per account per note, and are never on the
shared row: a catalogue write (`manage.catalog`) drops them, and only the
viewer's own are ever read back onto a row - another account's never, the
admin's view included, and a logged-out visitor reads each value's default.
They are written by `PUT /api/notes/{note_id}/mark` and cleared by
`POST /api/notes/ng-reset`, both behind `self.personal_notes` and the note
owner's own read check - on entry, group and entity pages alike, and before
any check of the values:

| Situation | Answer |
|---|---|
| no `self.personal_notes` - a guest, or the `admin` account, which holds no `self.*` key | **401** |
| a value granted by a feature the caller does not hold | **401**, naming the feature |
| a note that does not exist, or whose owner the caller may not see | **404 "Note not found."** (the NG reset: **404 "Owner not found."**) |
| a key that is not personal on the row's section, or a value outside its vocabulary | **422** |

**Granted features.** The music statuses (`music_status`) and the mod status
(`mod_status`) are behind a per-account feature: an account without it does
not see them at all - not on the rows, not in `/api/notes/sections`, not in
the Control Center's Music To Track pop-up, which lists only the caller's own
statuses.
Every check goes through `has_feature(db, viewer, name)` in
`app/services/rbac/features.py`, over `FEATURE_NAMES` (`quotes_memes`,
`favourites`, `music_status`, `mod_status`); an unknown name raises
`ValueError`. It answers from the account's switch, as
[Per-account feature switches](permissions.md#per-account-feature-switches) describes: only
a `user` or `super` account with the switch on holds one, and the admin
holds neither status.

**Quotes and memes are untouched by scope.** They carry an `author_id` for
provenance and every viewer holding the `quotes_memes` feature reads the same
rows.

**The six highlight sections are personal** - `highlights`,
`highlight_episodes`, `highlight_passages`, `highlight_moments`,
`h_comic_highlights`, `h_game_highlights` - and so is 下周目目標
(`ng_goals`). Nothing withholds a section from the listing:
`/api/notes/sections` names every section of the owner type with its `scope`,
and the page decides from the scope who may write it. An h-comic's and
h-game's highlight group order is per account too, in
`user_highlight_group_order`, written under `self.personal_notes`.

**A remark is the catalogue's.** `remark` is a shared list - any number of
rows per owner - written under `manage.catalog` and read by everyone who can
see the owner, a logged-out visitor included. A member's own notes on an
entry, a group or an entity go in 個人筆記 `personal_notes`, which is
personal; there is no per-account remark route. An entity - studio,
publisher, person, character, identity - owns these two sections and 資源
Resources (`resources`), and no other, and is seen as its own page is: its view permission (an identity's is
`view.character`) and `shared_record_visible`; anything else is **404 "Owner
not found."**
