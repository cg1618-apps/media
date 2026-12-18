# Add page: entity tabs

Last verified: 2026-12-16

Each tab's fields component is exported from its Add file, so the
[Modify tab](modify-entity-tabs.md) renders the same inputs. The save itself -
a known name refused, the rating and the picture in the same request, the
Autofill that follows - is in
[Add page: saving](add-saving.md#studio-publisher-and-person-tabs-a-known-name-is-refused).

## What the entity forms share

- **Names** (`EntityNameFields`): four fields, Chinese beside English, then
  Japanese beside Alternative, with a **Display name** select naming which one
  to show. Submit is blocked until at least one name is filled, matching the
  table's own check (`ck_person_has_a_name`, `ck_studio_has_a_name`,
  `ck_publisher_has_a_name`). `STUDIO_NAME_FIELDS` (`lib/naming.js`) keeps its
  en, cn, jp, alt order because that is the display-name fallback.
- **Gender** (`GenderField`): **男** and **女** as chips beside a closed select.
  One click picks, clicking the pressed chip clears, and the select follows
  either way; unset saves as null. A person's whole vocabulary is 男 and 女
  (`PERSON_GENDERS`); a character has the five `GENDERS`.
- **Content rating** (`ContentRatingField`, on person, studio and publisher):
  Normal, Borderline (15+), Unrestricted (18+) over `CONTENT_RATINGS`, starting
  on Normal and sent as `content_rating`. None of the three carries content
  labels: they are not in `LABELLABLE_TABS`, so the marks section above the tab
  draws none either.
- **My Rating** for a list keeper: see
  [The viewer's own rating](add-saving.md#the-viewers-own-rating).
- **Links** are stored as typed, a blank one as null. The server reads the ids
  from the MAL, IMDb and IGDB links
  ([D1](../../business-logic/D1-logic-that-does-work.md#ids-read-from-links)),
  so the person and character forms have no id field. Nothing is derived or
  filled from an **AniList Link**.

## Person tab

`PersonAddTab.jsx`. Two external search boxes sit over the form, **MAL** then
**IMDb**; [what a pick writes](add-autofill.md#what-a-pick-writes). The Modify
editor has neither: external search is an Add-tab tool. There is no
`PersonSubTabBar` here: the bar filters a list, and Add has no list; the role ×
scope matrix inside the form already says which types a new person holds.

`PersonFields` holds, in order:

1. the names and Display name;
2. the **role × scope matrix** (below);
3. Gender;
4. Content rating;
5. **Affiliation** (`StudioAffiliationField`): the studios the person belongs
   to, a seiyuu's agency as much as a director's studio, picked by id from every
   studio and sent with the person as `studio_ids`;
6. the photo;
7. **Links**, two to a row: **MAL Link** (`mal_link`,
   `myanimelist.net/people/<id>`), **AniList Link** (`anilist_link`,
   placeholder `https://anilist.co/staff/...`), **IMDb Link** (`imdb_link`,
   placeholder `https://www.imdb.com/name/...`), then **Twitter Link**,
   **Instagram Link** and **pixiv Link** (`twitter_link`, `ig_link`,
   `pixiv_link`, `PERSON_SOCIAL_LINKS`).

**The role × scope matrix.** Ticking a type holds it with **no media type
selected** - `{role, scope: null}`, listed under the type and offered in no
dropdown. Ticking a media type replaces that with scoped rows, and unticking
the last one goes back to it.

- The legal types per role come from `GET /api/person/role-scopes`, so the form
  cannot offer a pair the API rejects.
- A type that endpoint leaves out is **not drawn**: `club`, for a session that
  cannot see h-comic, whose checkbox would otherwise have nothing to select.
- The club is also the one exception to ticking unscoped: a type with a
  `gatedType` in `PERSON_SUB_TABS` selects that scope when ticked, and its last
  scope cannot be unticked, because the API refuses an unscoped club.
- A type with no legal scope at all (`cosplayer`, credited on no media type)
  draws no scope pills: ticking it is the whole choice.

## Identity tab

`IdentityAddTab.jsx` is self-contained: it saves through its own button
(`POST /api/character-identity/`), and `Add.jsx`'s page-wide submit is hidden
on it. It has no `/defaults` tab (`identity` is outside `FORM_TABS`).

An identity is always created under an existing character, so the tab opens
with a required **Character** picker (a `ComboBox` over
`GET /api/character/?name=`; the character is fixed once the identity is
saved). Then `IdentityFields`:

- the four names, at least one required;
- **Display Name**, **Gender** (an empty choice means the same as the
  character) and, for a list keeper, **My Rating**, in one row;
- **Photo**, attached after the create, by its own request;
- the identity's own **First Appearances** (as on a character, below).

Picking a character prefills the four names and **Display Name** from it, as a
starting point (`prefillFromCharacter`): a field is filled only while it is
empty or still holds what the previous pick filled in, so nothing typed is
overwritten and picking another character re-fills the untouched ones. Clearing
the character leaves the fields as they are. Gender, photo and the firsts are
never prefilled. Enter in a text input submits.

## Character tab

`CharacterAddTab.jsx`, with the MAL external search box over the form.
`CharacterFields` is the person form without the role × scope matrix:

- the names and Display name;
- **Role** as chips, one per `CHARACTER_ROLES` value - Main, Core, Important
  Supporting, Supporting, Other - with no select beside them since all fit at
  any width; clicking the pressed chip clears it. The Role is the character's
  own. Left blank, it is filled from the highest-ranked role the character's
  castings give it on the next cast save or Calculate All; once set it is never
  overwritten;
- Gender. It starts unset; only a character created by a media entry's cast
  save starts with one (女 on an h-comic or a hentai,
  `NEW_CAST_CHARACTER_GENDER`);
- **Appearance** and **Trait**: `MultiSelect`s suggesting from the `Character
  Appearance` and `Character Trait` option categories, one vocabulary each for
  every character, no scope. `lib/characterForm.js` turns the form strings into
  the arrays the `POST` sends, `[]` for an empty list. A typed value the
  vocabulary lacks is created by the character write itself, and offered after
  the save;
- **Links & Photos**: a **MAL Link** (`mal_link`,
  `myanimelist.net/character/<id>`) and an **AniList Link** (`anilist_link`,
  placeholder `https://anilist.co/character/...`) side by side, the photo and,
  on Modify, the photo fallback. The Autofill after the save fills the blank
  names and the photo from MAL - see
  [api/characters.md](../../api/characters.md#character--apicharacter);
- **First Appearances** (`CharacterFirstsFields`): **First Mention**, **First
  Appearance** and **First Encounter**, free text in the work's own notation
  (placeholder `第1卷 第13章, 1-13, S1 ep 8`), a blank one sent as null.

## Cast sections on the media tabs

Every cast section on Add and on Modify but the game's passes the form's own
`mal_link` to `CastEditor`, so **Import from MAL** and **Import main cast from
MAL** appear once the entry has a MAL link (anime, anime movie, manga, book,
h-comic, hentai; see `CastEditor` in
[components/cast.md](../components/cast.md)). A character's other identities
are rows of their own, added with **+ Identity** on its main row.

On both pages the submit first checks the active tab's cast
(`castIdentityProblem`): an identity row with no identity picked stops the save
with a warning toast, before the entry itself is written. Modify loads an
entry's cast in the detail page's order - role rank, then position
(`orderLoadedCast`) - and reloads it in that order after a save; it does not
re-sort while the admin is editing.

## Studio tab

`StudioAddTab.jsx`, `StudioFields`:

- the names and Display name;
- **Logo**, with My Rating beside it;
- **Countries** (`CountryInput`): any number, suggesting the `Country` common
  options as it is typed into; a country not in the list is kept as typed and
  never added to it;
- founded and defunct dates (`ReleaseDateInput`, so partial precision is
  allowed), website, MAL id and link;
- **AniList Link** (`anilist_link`, placeholder
  `https://anilist.co/studio/...`);
- **IGDB Link** (`igdb_link`, placeholder
  `https://www.igdb.com/companies/...`; the server derives `igdb_id` from an
  API link, and Autofill looks it up by a page link's slug);
- Content rating.

## Publisher tab

`PublisherAddTab.jsx`, `PublisherFields`: the publisher twin of the studio tab.
It differs in three ways:

- **Country** is one, free text: a `SuggestInput` suggesting the same `Country`
  common options, with no chip picks; what is typed is stored, and never added
  to the list.
- **MAL ID and MAL Link are deliberately absent**: the `publisher` table
  carries no MAL columns, because MAL has no record of a games publisher or a
  Taiwanese distributor.
- **Offered On** (`components/forms/PublisherScopePills.jsx`): one row of
  media-type pills — Anime, Anime Movie, Manga, Book, Comic, Game — writing the
  `scopes` list, which decides where this publisher is offered in the entry
  forms' pickers. A publisher with no pill lit is offered **nowhere**, which is
  the deliberate rule, not an oversight. Studios carry no scope, so the studio
  tab has no counterpart.

## Quote and meme tabs

`QuoteForm` / `MemeForm` with `QuoteEntryPicker` / `MemeOwnerPicker`, and an
`ImagePicker` for the image itself — see
[systems/quotes-memes.md](../../systems/quotes-memes.md#admin-ui).
