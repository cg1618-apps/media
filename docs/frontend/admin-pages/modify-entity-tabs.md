# Modify page: entity tabs

Last verified: 2026-12-16

- **Studio tab (Entity).** `StudioModifyTab.jsx` bypasses the search / open /
  save machinery above, which is shaped around media entries and the grouping
  tiers: it owns its own `useQuery` over `/api/studio/`, its own picker and
  its own `PUT /api/studio/{id}` (the rating inside it), rendering
  `StudioFields` from the Add tab. It ends in **Save** and **Save & Replace**
  (`SaveAndReplaceButtons`), as the person tab does: Save fetches nothing;
  Save & Replace, the form's submit, then runs the studio's Autofill
  (`POST /api/studio/{id}/autofill`, blank columns only) and the form takes
  what it wrote.
  The picker **lists every studio up front** in a grid of display names, the
  way the System Option tab lists a category's values — an admin does not have
  to already know a name to reach the record. The search box filters that grid
  in place over **all four** name fields, not just the one
  `display_name_field` points at, so a studio configured to display its
  English name is still findable by its Japanese one. Above the search sit
  **scope chips** (`ScopeChips`) over the media types the studios are
  credited on — a studio stores no scope, so its `media_types` stand in — and
  they narrow the grid the way the person tab's do. The editor shows the
  stored record as it is: a studio with no `countries` opens empty and saves
  `null`, so removing every country is how they are unset. No value is
  seeded on load, because a seed cannot be told apart from a stored value
  and would be written back on the next save of any field. Under the form
  sits the detail page's **Related companies** box (`RelatedRecords
  type="studio"` with `onChange`), a part of the save: no buttons of its
  own, its changes held on the page and sent whole as `related` in the
  studio's one `PUT`; leaving without saving drops them.
- **Publisher tab (Entity).** `PublisherModifyTab.jsx`, self-contained the
  same way over `/api/publisher/` (query key `["publishers-admin"]`): its own
  picker listing every publisher up front, the same all-four-names filter,
  scope chips over the publishers' **stored** `scopes` (what each is offered
  on, not where it happens to be credited), and
  its own `PUT /api/publisher/{id}` rendering `PublisherFields` from the Add
  tab, `PublisherScopePills` included — and this is the **only** path that
  narrows a publisher's scopes, since `PUT` replaces the set wholesale while
  the other writer, crediting a publisher on a media entry, is additive. It
  ends in **Save** and **Save & Replace** as the studio tab does, Save &
  Replace running `POST /api/publisher/{id}/autofill`. Two `activeTab !== "publisher"` guards on the page suppress the generic
  entry search bar and save footer, as the studio and person tabs do. Like
  the studio tab it seeds no default country, and it carries the same
  **Related companies** box, saved by the form's Save in the same way.
- **Person tab (Entity).** `PersonModifyTab.jsx`, self-contained the same way
  over `/api/person/`. A `PersonSubTabBar` picks the role — the analogue of
  the option tab's category. It opens on **All**, first in the bar, which
  sends no `?role=` and so lists every person, including one holding no type
  at all; nothing requires a person to hold one, and no type tab would ever
  list them. All offers no scope chips. Every person holding the picked role is listed in the
  same grid of display names, filtered in place by the same all-four-names
  search. Above that search sits a row of **scope chips** — the role's legal
  media types, from `/api/person/role-scopes` — which narrow the grid to the
  people holding the role in one of the ticked scopes; the match is OR, so a
  director scoped to `anime` alone still shows under {anime, anime-movie}.
  None ticked means any scope, switching sub-tab clears them, and a role with
  a single legal scope (producer, composer) gets no chip row. The filtering is
  client-side over the `roles` each listed person already carries, not the
  endpoint's single-valued `?scope=`. The form then edits the person's whole
  record, every type they hold and not just the sub-tab's one, because `PUT` replaces the role set
  wholesale. Below the photo sits **Photo fallback** (`PhotoFallbackField`):
  "— Auto (latest with cover) —" or one of the person's entries from
  `GET /api/person/{id}/entries`, listed once each as `name (year) [type]`;
  the pick is `photo_fallback_entry_id` on the `PUT`, and the public pages
  show that entry's cover when the person has no photo. Below that, while the
  form's roles hold `author` or `illustrator`, sits **Works**
  (`WorkImagesEditor`): the person's gallery of works, which saves as it is
  edited rather than with the form, as the photo does - each picture has its
  caption and its own **Content rating** select, PATCHed on change - see
  [frontend/components/entity-forms.md](../components/entity-forms.md).
  The form ends in **Save** and **Save & Replace** (`SaveAndReplaceButtons`):
  **Save** is the one `PUT`, the rating inside it, and fetches nothing -
  green "Person updated."; **Save & Replace**, the form's submit, then calls
  `POST /api/person/{id}/autofill` (MAL, then TMDB, blank columns only;
  `runEntityAutofill` in `lib/enrich.js`) and loads what it answers - green
  "Person updated and autofilled.", or yellow "Person saved, but: <reasons>"
  when a source failed (`autofill_warnings`) and "Saved, but autofill
  failed: <message> - run Autofill later." when the call did (a person with no MAL or IMDb link is
  a 422).
- **Identity tab (Entity).** `IdentityModifyTab.jsx`, self-contained over `GET /api/character-identity/` (query key `["identities-admin"]`): `IdentityPicker`, a search box over every name of the identity and its character plus a grid of every identity showing "identity of <character>", then the `IdentityFields` form with the owning character shown read-only. At the very top of the editor, **Other identities of the character** (`IdentityRibbon`, drawn like the media editors' "Other entries in this franchise") lists the character's other identities from the same admin list, each a chip that opens that identity's editor; an identity with no sibling has none. Save is `PUT /api/character-identity/{id}`, then the viewer's changed rating through `useFormRatingSaver` (the listed row carries the stored one). A deep link `type=identity` hands the id to it as `initialId`.
- **Character tab (Entity).** `CharacterModifyTab.jsx`, self-contained the
  same way over `/api/character/` (query key `["characters-admin"]`) and
  picked the way people are: a `SubTabBar` of **All** then one tab per
  `CHARACTER_ROLES` value (Main, Core, Important Supporting, Supporting, Other — a character holds
  at most one), scope chips over the media types the shown characters are
  cast in, and a grid of every match up front filtered by the all-four-names
  search. All lists characters with no type too. Above the editor card,
  **Identities of this character** (`IdentityRibbon`, from the loaded
  character's `identities`) names each of its identities in position order,
  as plain chips rather than links - leaving would drop the form's unsaved
  edits - and is not drawn for a character with none. The pick
  loads `CharacterFields` with the same **Photo fallback** select over
  `GET /api/character/{id}/entries`; for a character the chosen entry lends
  its casting photo first and its cover only when the casting has none, and
  the hint says so. The form loads `appearance` and `trait` from the
  response's arrays (`characterTagsToForm`) and its pickers suggest from the
  `sources` bag `Modify.jsx` already holds. Save is `PUT /api/character/{id}`,
  carrying both lists (an emptied one as `[]`, which clears it); it then calls
  `refreshSources` so a value the save created is offered at once. The
  buttons are the person tab's: **Save** fetches nothing, **Save & Replace**
  then calls `POST /api/character/{id}/autofill` (MAL, blank columns only)
  and toasts as the person tab does, with "Character".
  Below the form, **Sync from cast** lists the character's cast rows from the
  same `/entries` query (query key `["character-entries", id]`), each as
  entry, year, "as <identity>" when the row names one, and type. Picking one
  and pressing **Sync** `POST`s `{casting_id}` to
  `/api/character/{id}/sync-from-cast`: the row's role and photo replace
  the character's — or, on an identity's row, that identity's photo — its
  remark is added to that record's Remark list (never twice), and what the
  row leaves blank is kept. The hint reads "Replace the role and photo with
  this cast row's, and add its remark to the Remark list (an identity's row
  updates that identity). What the row leaves blank is kept." The form then reloads
  from the returned character and `["characters-admin"]` is invalidated;
  outcomes are toasts. The sync writes straight to the server and reloads the
  form, so while the form differs from what was last loaded or saved the
  select and button are disabled and the hint asks to save first.
