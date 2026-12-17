# Add page: entity and system tabs

Last verified: 2026-12-16

**Person tab (Entity).** `PersonAddTab.jsx`. Two `ExternalSearchBox`es sit
over the form (see "External search box" above): **MAL**, which links
`mal_link` and fills a blank Japanese name, then **IMDb**, which searches
TMDB's people (`/api/person/search-imdb`; IMDb has no public search) and
resolves the pick through `makeTmdbPick` with `idField: null` - only
`imdb_link` is written, the server reading the `nm` id from it - plus a blank
English name. The Modify editor has neither: external search is an Add-tab
tool. No
`PersonSubTabBar` here — the
bar filters a list, and Add has no list; the role × scope matrix inside the
form already says which types a new person holds. `PersonFields` holds the four name fields (`EntityNameFields`, the layout every entity form - studio, publisher, person, character, identity, Add and Modify - shares: Chinese beside English, then Japanese beside Alternative; `STUDIO_NAME_FIELDS` keeps its en, cn, jp, alt order, the display-name fallback) with a
"Display name" select, the **role × scope matrix**, then gender
(`GenderField` from `components/forms/EntityProfileFields.jsx` with
`kind="person"`, followed by **Affiliation** - the studios the person
belongs to, a seiyuu's agency as much as a director's studio, picked by id
from every studio in `StudioAffiliationField` and sent with the person as
`studio_ids`: **男** and **女** as `QuickPicks` chips beside a closed
select of "—", 男 and 女 — `PERSON_GENDERS`, a person's whole vocabulary — one
click picks, clicking the pressed chip clears, and the select follows either
way; unset saves as null), and a **Content rating** select
(`ContentRatingField`, the same file: Normal, Borderline (15+), Unrestricted
(18+) over `CONTENT_RATINGS`, starting on Normal - the `defaultPerson()`
value - and sent as `content_rating`). A person carries no content labels:
the form has no label picker, and a person is not in `LABELLABLE_TABS`, so
the marks section above the tab draws none either. Then the photo. Its links sit in a
**Links** section of their own after the profile, two to a row: a **MAL Link** (`mal_link`; the server reads the MAL id from
its `myanimelist.net/people/<id>` path, so there is no id field), an
**AniList Link** (`anilist_link`, placeholder `https://anilist.co/staff/...`;
stored as typed, a blank one as null, nothing derived or filled from it), the
IMDb link, then **Twitter Link**, **Instagram Link** and **pixiv Link**
(`twitter_link`, `ig_link`, `pixiv_link`, `PERSON_SOCIAL_LINKS`; stored as
typed, a blank one as null). Ticking a type holds it
with **no media type selected** - `{role, scope: null}`, listed under the type
and offered in no dropdown; ticking a media type replaces that with scoped
rows, and unticking the last one goes back to it. The legal types per role come
from `GET /api/person/role-scopes`, so the form cannot offer a pair the API
rejects, and a type that endpoint leaves out is **not drawn**: `club`, for a
session that cannot see h-comic, whose checkbox would otherwise have nothing
to select. The club is also the one exception to ticking unscoped: a type with
a `gatedType` in `PERSON_SUB_TABS` selects that scope when ticked, and its last
scope cannot be unticked, because the API refuses an unscoped club. A type
with no legal scope at all (`cosplayer`, credited on no media type) draws no
scope pills: ticking it is the whole choice. Submit is blocked until at least one name is filled, matching
`ck_person_has_a_name`. `POST /api/person/` refuses a name a person already
holds, as studio's does (**Studio, Publisher and Person tabs: a known name is
refused**, above), and carries the rating and the photo in the same request.
The save fetches nothing. Once it answers, the page runs the person's
Autofill (`POST /api/person/{id}/autofill`, `autofillAfterAdd` in
`lib/enrich.js`) on the record it answered with, when that record has a MAL
or IMDb id; a record with neither is
not fetched. The toast (`showEntityAddToast`) is green "Person appended
successfully.", yellow "Person appended, but: <reasons>" when a source failed,
and yellow "Saved, but autofill failed: <message> - run Autofill later." when
the call did - the media entry wording.
`PersonFields` is exported so the Modify tab renders the same inputs.

**Identity tab (Entity).** `IdentityAddTab.jsx`, self-contained: it saves through its own button, and `Add.jsx`'s page-wide submit is hidden on it. An identity is always created under an existing character, so the tab opens with a required **Character** picker (a `ComboBox` over `GET /api/character/?name=`; the character is fixed once the identity is saved), then `IdentityFields`: the four names, one three-column row of **Display Name**, **Gender** (an empty choice means the same as the character) and, for a list keeper, **My Rating** (`MyRatingFields kind="identity"`, `PUT /api/me/ratings/identity/<id>` once the identity exists - see "The viewer's own rating"), **Photo** and the identity's own **First Appearances** (`CharacterFirstsFields`: First Mention, First Appearance, First Encounter, free text, a blank one sent as null). Picking a character prefills the four names and **Display Name** from it, as a starting point (`prefillFromCharacter`): a field is filled only while it is empty or still holds what the previous pick filled in, so nothing typed is overwritten and picking another character re-fills the untouched ones; clearing the character leaves the fields as they are, and gender, photo and the firsts are never prefilled. At least one name is required. The photo is attached after the create, by its own request, and Enter in a text input submits. `IdentityFields` is exported for the Modify tab. It has no `/defaults` tab (`identity` is outside `FORM_TABS`). Saves `POST /api/character-identity/`.

**Character tab (Entity).** `CharacterAddTab.jsx`. Its only search box is the
MAL `ExternalSearchBox`, over the form. `CharacterFields` is the
person form without the role × scope matrix: the four name fields, the
"Display name" select, a **Role** as `QuickPicks` chips — one per
`CHARACTER_ROLES` value, Main, Core, Important Supporting, Supporting, Other, with no select beside
them since all four fit at any width; clicking the pressed chip clears it to
none — the same Gender field, over a character's five `GENDERS` rather than a person's two, **Appearance** and **Trait**
(`MultiSelect`s suggesting from the `Character Appearance` and `Character
Trait` option categories — one vocabulary each, for every character, no
scope; `lib/characterForm.js` turns the comma-joined form strings into the
arrays the `POST` sends, `[]` for an empty list, and a typed value the
vocabulary lacks is created by the character write itself; the sources are
refetched after the save), then a
**Links & Photos** section: a **MAL Link** (`mal_link`, the character's `myanimelist.net/character/<id>`
page; the server reads the MAL id from it on save, and the Autofill the page
runs after the save, as on the person tab, fills the blank names and the
photo from MAL — see [api/characters.md](../../api/characters.md#character--apicharacter)),
an **AniList Link** (`anilist_link`, placeholder
`https://anilist.co/character/...`; stored as typed, a blank one as null,
nothing filled from it) side by side, the photo and, on Modify, the photo fallback; then a **First Appearances** section
(`CharacterFirstsFields`): **First Mention**, **First Appearance** and
**First Encounter**, free text in the work's own notation (placeholder
`第1卷 第13章, 1-13, S1 ep 8`), a blank one sent as null. The Role is the character's own. Left blank, it
is filled from the highest-ranked role the character's castings give it on
the next cast save or Calculate All; once set it is never overwritten. It starts
with gender unset; only a character created by a media entry's cast save starts
with one (女 on an h-comic or a hentai — `NEW_CAST_CHARACTER_GENDER`, see
`CastEditor` in [components.md](../components.md)). `CharacterFields` is exported
so the Modify tab renders the same inputs.

Every cast section — anime, anime movie, manga, book, h-comic and hentai, on
Add and on Modify — passes the form's own `mal_link` to `CastEditor`, so
**Import from MAL** and **Import main cast from MAL** appear once the entry has
a MAL link (see `CastEditor` in
[components.md](../components.md)). A character's other identities are rows of
their own, added with **+ Identity** on its main row. On both pages the
submit first checks the active tab's cast (`castIdentityProblem`): an identity
row with no identity picked stops the save with a warning toast, before the
entry itself is written. Modify loads an entry's cast in the detail page's
order — role rank, then position (`orderLoadedCast`) — and reloads it in that
order after a save, once the cast has been refetched; it does not re-sort
while the admin is editing.

**Options tab.** Three sub-tabs (`OPTION_SUB_TABS` in `OptionSubTabBar`,
shared with Modify and Delete): **Options**, **Tags** and **Common
Options**, all creating system options (category + value + scopes). They
are the same form posting to the same endpoint; only the categories the
Category picker offers differ (`categoriesForSubTab` in
`lib/optionCategoryGroups.js`: Tags takes `TAG_CATEGORIES`, Common Options
takes `COMMON_OPTION_CATEGORIES`, Options takes what neither claims; see
[options.md](../../options.md)). All three pages show the same three, and
there is no Add-only variant. People and studios are **not** here — each has
its own Entity tab.

On Modify and Delete, a chosen category's values are listed grouped by the
media type each is scoped to (`forms/OptionValueGroups.jsx` over
`lib/optionScopeGroups.js`), so a shared vocabulary such as Label reads as
Anime's values and Game's values rather than one list. A type's group holds
only the values scoped to that type alone, in `MEDIA_TYPES` order. A value
scoped to two or more types is listed once, under **Shared**, in a sub-group
headed by its exact set of types (`Anime · Manga · Book`) — Genre Main serves
eight types, and a copy of 奇幻 under each would bury every type's own values.
Values with no scope — offered everywhere — come last under **All types**. A
category whose values all fall in one type's group renders as a plain grid
with no heading; the Shared group always keeps its headings, since they are
the only place a value's types are shown.

Below the scope and usage pickers sits `forms/AliasPicker.jsx`, repeating
`source` + external-value rows, each with a row of media type chips
(`AliasTypePicker`) for the types the alias is limited to - none chosen reads
*every type*. It takes the option's `category`, and offers that category's
sources and types alone (`ALIAS_CATEGORY_SOURCES` and `aliasTypesFor`,
mirroring `app/utils/source_fields.py` and `alias_media_types`): All, MAL and
TMDB with every ungated type but game on Genre Main and Genre Sub; All, IGDB,
MAL and TMDB with the nine ungated types on Label; IGDB alone, and no chips,
on the four game categories. A new row starts at the category's first
source, All or IGDB. The sources read `All`, `IGDB`, `MAL`, `TMDB`
(`SOURCE_LABELS`). A stored source the category does not take still shows on
its row, so the row reads as it is; the server refuses saving it. Its hint says the opposite
of the scope and usage pickers' on purpose: no scopes means *offered
everywhere* and no usages means *every usage*, but no aliases means *nothing
maps to this*. `cleanAliases` sends a row's types as `media_types` only when it
is limited.

The usage picker (`forms/UsagePicker.jsx`) appears **only for `Platform`**
(`USAGE_CATEGORIES`, mirroring `app/utils/source_fields.py`), hidden for the
same reason; its hint spells out the two choices — `watch` is Main Sources
only, `origin` is Official Source only, none is both. Both pages send an empty
`usages` list for any other category, so a usage picked before switching the
category away from Platform is dropped rather than refused.

The alias picker appears **only for the categories in `ALIAS_CATEGORIES`** — Game
Genre, Game Theme, Game Mode, Game Platform, Genre Main, Genre Sub and Label
(`forms/AliasPicker.jsx`, mirroring `app/utils/source_fields.py`; see
[options.md](../../options.md) for why the list is code). `H Game Genre` and `H Game Theme` are not among them: a gated
vocabulary is hand-entered and carries no aliases. Hidden rather than disabled: unlike the multi-value case below,
nothing the admin does to this form would make it apply. It **is** disabled,
and explained, while more than one option value is being added — the form
creates N values at once and an alias belongs to one value, not to the
category.

**Alias tab (System).** `forms/AliasTab.jsx`, shared verbatim with Modify.
A `system_option_alias` row has no endpoint of its own, so the tab picks the
option that owns it (category select, then value select) and `PUT`s that whole
option. The category select offers only `ALIAS_CATEGORIES`, and only those of
them that have values, in that constant's order rather than alphabetically. The body carries the option's `scopes`, `usages`, `sort_order` and
`remark` back unchanged — the `PUT` replaces those lists wholesale too, so an
aliases-only body would silently unscope the value. Choosing a different value
re-seeds the picker rather than carrying the previous option's rows over. The
page-level **Append Entry** button is hidden on this tab; the tab saves through
its own. A save mapping a value on a type it is blocked on is refused with
the server's message, which the toast shows.

Below the form, **Blocked values** (`forms/BlockedAliases.jsx`) folds open on
demand and only then reads `GET /api/aliases/blocked`. Each block reads its
source, its value and one chip per type it is blocked on; a chip unblocks that
type (`POST /api/aliases/unblock`). **Block a value** takes a source, the
source's spelling and at least one type; **Block…** asks for a preview
(`POST /api/aliases/block` with `preview: true`) and a confirm dialog lists
what the cleanup does - the tags an alias gave that are removed, and each
alias of the value that is narrowed or deleted - before the block is sent.
Every block or unblock asks the nav badge to read its count again.

**Alias tab (Delete).** Not the shared component — the Delete page keeps its
own list/confirm shape. A category filter over `ALIAS_CATEGORIES`, then one
card per alias **row** (an option with three aliases yields three cards, since
the row is what gets deleted), each opening the page's usual confirmation
modal. Confirming calls `optionWithoutAlias(option, source, value)` from
`AliasPicker.jsx` and `PUT`s the result: the row goes, the option and its
scopes and usages stay. Deleting a conversion never deletes the value it points
at — only the external name, after which a fetch meeting that name records it
as pending review. The match is on the `(source, value)` **pair**, not
the external value alone, so a second API knowing a value by the same string
keeps its own row.

Category is a closed picker (`forms/OptionCategorySelect.jsx`), the same
component and the same grouping the Modify and Delete pages browse with. It is
deliberately not a text box with a `datalist`: that lets a category be coined
by typing, and a typo then makes a category of its own that no other page
lists. `POST /api/system-option` accepts any category string; the restriction
is the form's. The picker
arranges its categories with `groupTier2Categories` (`lib/optionsPageGroups.js`,
see [/options](vocabulary.md#options-systemoptionsjsx)) into `<optgroup>`s, with unclaimed
categories under **Other**; a list that yields a single section renders flat
rather than under one heading over every option. The Tags sub-tab's picker
reads as five groups: **Tags** (`Genre Main`, `Genre Sub`, `Label`), **Game**
(`Game Genre`, `Game Theme`, game's alone), **H Game** (`H Game Genre`,
`H Game Theme`, h-game's gated genre and theme, offered only to a session
that can see h-game), **H Genre** (the three gated H Genre categories,
offered only to a session that can see a type they serve) and **Character**
(`Character Appearance`, `Character Trait`). The Common Options sub-tab's picker
reads as five groups: **Note Suggestion** (the seven game guide
categories), **Music** (`Song Type`, `Song Source`), **Guides and Notes**
(`Guide Source`), **Needs Work**
(`Needs Work Note`) and **Studio & Publisher** (`Country`). The sub-tab's
form has no **Scopes** picker on Add, and the Modify editor has none for a
common option: a common option's scope is its category's
(`COMMON_OPTION_SCOPES`, see [options.md](../../options.md)), which the API
applies on create and leaves untouched on update.

**Studio tab (Entity).** `StudioAddTab.jsx`. Four name fields (English,
Chinese, Japanese, Alternative) with a "Display name" select naming which one
to show, plus logo key, countries (`CountryInput`: any number, a `MultiSelect`
suggesting the `Country` common options as it is typed into; a country not
in the list is kept as typed and never added to it), founded/defunct dates
(`ReleaseDateInput`, so partial precision is allowed), website, MAL
id/link, **AniList Link** (`anilist_link`, placeholder
`https://anilist.co/studio/...`; stored as typed, a blank one as null,
nothing filled from it) and **IGDB Link** (`igdb_link`, placeholder
`https://www.igdb.com/companies/...`; the server derives `igdb_id` from an
API link, and Autofill looks it up by a page link's slug), a **Content rating** select (`ContentRatingField`,
as on the person tab, sent as `content_rating`), with **My Rating** for a list
keeper (see "The viewer's own rating" above). Submit is blocked client-side until at least one name is filled,
matching `ck_studio_has_a_name` and the schema's 422. `POST /api/studio/`
carries the rating and the logo picked before the studio existed in the same
request, and refuses a name a studio already holds with a 422 naming it,
writing nothing - the page then links to that studio (**Studio, Publisher and
Person tabs: a known name is refused**, above). The save fetches nothing; the page then runs the studio's Autofill on the
record it answered with, as on the person tab, when that record has a MAL id
or an IGDB id or link.
`StudioFields` is exported from this file so the Modify tab renders the exact
same inputs.

**Publisher tab (Entity).** `PublisherAddTab.jsx`, the publisher twin of the
studio tab and split the same way (`PublisherFields` exported beside the page
wrapper, so `PublisherModifyTab` renders the identical inputs). Same four name
fields with the "Display name" select — it is the third consumer of the shared
`STUDIO_NAME_FIELDS` list in `lib/naming.js`, after studio and person — plus
logo key, country (one, free text: a `SuggestInput` suggesting the
`Country` common options the studio Countries field reads, with no chip
picks; what is typed is stored, and never added to the list),
founded/defunct `ReleaseDateInput`s, website, the **Content rating**
select the studio tab has, and the studio tab's **IGDB Link**. **MAL ID and
MAL Link are deliberately absent**: the `publisher` table carries no MAL
columns, because MAL has no record of a games publisher or a Taiwanese
distributor. Submit is blocked until at least one name is filled,
matching `ck_publisher_has_a_name`. Below the name fields sits
`PublisherScopePills` (`components/forms/PublisherScopePills.jsx`): one row of
media-type pills — Anime, Anime Movie, Manga, Book, Comic, Game — writing the
`scopes` list the request body carries, which decides where this publisher is
offered in the entry forms' pickers. A publisher with no pill lit is offered
**nowhere**, which is the deliberate rule, not an oversight; the studio tab has
no counterpart, because studios carry no scope. `POST /api/publisher/`
refuses a known name and carries the rating and logo exactly as studio's
does. The save fetches nothing; the page
then runs the publisher's Autofill on the record it answered with, when that
record has an IGDB id or link, with the studio tab's toast.

**Quote / Meme tabs.** `QuoteForm` / `MemeForm` with `QuoteEntryPicker` /
`MemeOwnerPicker`, and an `ImagePicker` for the image itself (see
[components.md](../components.md) for the shared picker) — see
[systems/quotes-memes.md](../../systems/quotes-memes.md).
