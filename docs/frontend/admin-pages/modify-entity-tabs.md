# Modify page: entity tabs

Last verified: 2026-12-16

The tabs' form fields are the Add page's
([entity tabs](add-entity-tabs.md)); only what Modify adds is here.

## What the entity tabs share

The studio, publisher, person, character and identity tabs do not use the
search, open and save of [/modify](modify.md), which are shaped around media
entries and the grouping tiers. Each has its own list, its own picker and its
own `PUT`.

- **The picker lists every record up front**, in a grid of display names: an
  admin does not have to already know a name to reach the record. The search
  box filters that grid in place over **all four** name fields, not just the one
  `display_name_field` points at, so a studio configured to display its English
  name is still findable by its Japanese one.
- **Scope chips** (`ScopeChips`) above the search narrow the grid to the records
  in one of the ticked media types. The match is OR: a director scoped to
  `anime` alone still shows under {anime, anime-movie}. None ticked means any
  scope. The identity tab has none.
- **The rating** is inside the record's `PUT`, except an identity's
  ([The viewer's own rating](modify.md#the-viewers-own-rating)).
- **Structured Notes** follow the form
  ([An entity's notes](modify.md#structured-notes)).

**Save and Save & Replace** (`SaveAndReplaceButtons`; studio, publisher, person
and character). **Save** is the one `PUT` and fetches nothing - green "Person
updated.". **Save & Replace**, the form's submit, then calls
`POST /api/<kind>/{id}/autofill` (blank columns only;
[sources per kind](../../api/entity-and-group-routes.md#autofill)) and the form
takes what it wrote. Its toasts, with the kind's name:

- green "Person updated and autofilled.";
- yellow "Person saved, but: <reasons>" when a source failed;
- yellow "Saved, but autofill failed: <message> - run Autofill later." when the
  call did (a record with no source link is a 422).

## Studio tab

`StudioModifyTab.jsx`, over `/api/studio/`. A studio stores no scope, so its
scope chips are the media types it is credited on (`media_types`).

The editor shows the stored record as it is: a studio with no `countries` opens
empty and saves `null`, so removing every country is how they are unset. No
value is seeded on load, because a seed cannot be told apart from a stored
value and would be written back on the next save of any field.

Under the form sits the detail page's **Related companies** box
(`RelatedRecords`), a part of the save: no buttons of its own, its changes held
on the page and sent whole as `related` in the studio's one `PUT`; leaving
without saving drops them.

## Publisher tab

`PublisherModifyTab.jsx`, over `/api/publisher/`. As the studio tab, the
country and the **Related companies** box included, with two differences:

- The scope chips read the publishers' **stored** `scopes` - what each is
  offered on, not where it happens to be credited.
- This is the **only** path that narrows a publisher's scopes (the **Offered
  On** pills), since `PUT` replaces the set wholesale while the other writer,
  crediting a publisher on a media entry, is additive.

## Person tab

`PersonModifyTab.jsx`, over `/api/person/`.

**The picker.** A `PersonSubTabBar` picks the role — the analogue of the option
tab's category. It opens on **All**, first in the bar, which lists every person,
including one holding no type at all; nothing requires a person to hold one, and
no type tab would ever list them. The scope chips are the picked role's legal
media types, from `/api/person/role-scopes`: All offers none, and neither does
a role with a single legal scope (producer, composer). Switching sub-tab clears
them.

**The form** edits the person's whole record, every type they hold and not just
the sub-tab's one, because `PUT` replaces the role set wholesale. Beside Add's
fields it has:

- **Photo fallback** (`PhotoFallbackField`), below the photo: "— Auto (latest
  with cover) —" or one of the person's entries from
  `GET /api/person/{id}/entries`, listed once each as `name (year) [type]`. The
  pick is `photo_fallback_entry_id` on the `PUT`, and the public pages show
  that entry's cover when the person has no photo.
- **Works** (`WorkImagesEditor`), below that, while the form's roles hold
  `author` or `illustrator`: the person's gallery of works, which saves as it is
  edited rather than with the form, as the photo does - each picture has its
  caption and its own **Content rating** select. See
  [components/entity-forms.md](../components/entity-forms.md).

## Identity tab

`IdentityModifyTab.jsx`, over `GET /api/character-identity/`.

- `IdentityPicker`: a search box over every name of the identity and its
  character, plus a grid of every identity showing "identity of <character>".
- The `IdentityFields` form, with the owning character shown read-only.
- At the very top of the editor, **Other identities of the character**
  (`IdentityRibbon`, drawn like the media editors' "Other entries in this
  franchise") lists the character's other identities, each a chip that opens
  that identity's editor; an identity with no sibling has none.

Save is `PUT /api/character-identity/{id}`, then the viewer's changed rating. A
deep link `type=identity` opens that identity.

## Character tab

`CharacterModifyTab.jsx`, over `/api/character/`.

**The picker.** A `SubTabBar` of **All**, then one tab per `CHARACTER_ROLES`
value (Main, Core, Important Supporting, Supporting, Other — a character holds
at most one), with scope chips over the media types the shown characters are
cast in. All lists characters with no type too.

**The editor.** Above its card, **Identities of this character**
(`IdentityRibbon`) names each of the character's identities in position order,
as plain chips rather than links - leaving would drop the form's unsaved edits -
and is not drawn for a character with none.

The form adds the same **Photo fallback** select over
`GET /api/character/{id}/entries`; for a character the chosen entry lends its
casting photo first and its cover only when the casting has none, and the hint
says so. `PUT /api/character/{id}` carries both the Appearance and the Trait
list (an emptied one as `[]`, which clears it), and a value the save created is
offered at once.

**Sync from cast**, below the form, lists the character's cast rows, each as
entry, year, "as <identity>" when the row names one, and type. Picking one and
pressing **Sync** makes that row's role and photo replace the record's and adds
its remark ([the rules](../../api/characters.md#sync-from-cast)). The hint
reads "Replace the role and photo with this cast row's, and add its remark to
the Remark list (an identity's row updates that identity). What the row leaves
blank is kept."

The sync writes straight to the server and reloads the form, so while the form
differs from what was last loaded or saved the select and button are disabled
and the hint asks to save first.
