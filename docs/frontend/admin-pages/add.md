# /add (`Add.jsx`)

Last verified: 2026-12-16

Behaviour: [P1](../../business-logic/P1-add-modify-delete.md#add-page), [P1](../../business-logic/P1-add-modify-delete.md#add-and-modify-pages).

A two-level tab bar (`config/adminTabs.js`): **Entries** (anime, anime movie,
movie, TV show, cartoon, manga, book, comic, game, and the gated h-comic,
h-game and hentai, each for a session that can see it), **Structure** (collection,
franchise, series, quote, meme), **Entity** (studio, publisher, person,
character) and **System** (system option, alias). Each
tab is a form component in `pages/add-tabs/`; the page owns the state objects,
submit handlers and the shared modals.

**Every image has a focal point.** Each entry, person, character, studio and
publisher form's `ImagePicker` carries the image's focus beside its key
(`cover_image_focus`, `photo_focus`, `logo_focus`), so **Adjust position &
zoom** opens `FocusPicker` and the chosen point, zoom or fit is saved with
the rest of the form, on Add as on `/modify`. Picking, uploading or removing an image clears
it to null in the form, matching the server, which resets the focus whenever
an owner's picture changes. A cast row's photo has its own `photo_focus` the
same way.

**Restricted sources start prefilled.** A new entry's Sources block starts
with one restricted row for every name its type prefills, and the restricted
name field suggests all of that type's names as you type (`SuggestInput`,
over `lib/restrictedSources.js`). The names are fixed in code; which of them are
prefilled is picked per type on `/defaults`, and the table below is the
built-in pick. The names are suggestions, not a vocabulary: choosing one only
fills that row's text, which can still be edited for this entry, and any
other name is accepted.

| Type | Prefilled (built-in) | Offered as well |
| --- | --- | --- |
| anime, anime movie | `Gimy`, `Anime1` | - |
| movie, TV show, cartoon | `Gimy` | - |
| manga | `漫畫櫃 (電腦版)`, `漫畫櫃 (手機版)`, `漫畫人` | `包子漫畫` |
| book | - | `bili嗶哩輕小說`, `無限輕小說`, `無限小說`, `輕小說文庫`, `真白萌`, `和圖書`, `小說狂人`, `全本小說` |
| comic | `BatCave` | `GlobalComix`, `Read Comics Online` |
| game, h-game | - | - |
| h-comic | `禁漫天堂`, and six more on KR (below) | - |
| hentai | `Hanime1` | - |

Modify starts from the entry's stored rows and adds nothing, but the editor's
**Prefill suggested** button adds whichever prefilled names are missing. The
restricted rows a new entry starts with are always the pick's: a `sources`
default set on `/defaults` supplies the main, reference and other rows, and
none of its own restricted rows.

The **System** group holds the vocabulary tables themselves rather than
anything a visitor browses.

The **Entity** group holds things that are credited *on* media entries rather
than being media entries: studios, publishers, people, characters and
identities. Studio, publisher, person and character are in `FORM_TABS`: an
entity is not a media entry, but each has an Add form whose starting values
are configurable on `/defaults`. Options, alias, quote, meme and identity are
excluded — those five have no factory in `config/formFactories.js`.

**Paused at** (`time_fin`) is a free-text input in the My Tracker section of
the six watching types' forms - beside the episode pair on anime, TV show,
cartoon and hentai, under status and rating on movie and anime movie. It
posts as typed, a blank as `null`; the server strips it and clears it when
`ep_fin` goes up or down or the entry becomes Completed, and the Modify form's echo
of the stored value does not count as a new one
([R12](../../business-logic/R12-personal-tracking.md#completed-date-and-paused-at)).
It takes no default and auto-fill never copies it (`defaultable: false`,
`autofillable: false` in `fieldMeta.js`): it is one viewer's place in one
work.

**Genres & Labels.** Anime, anime movie, movie, TV show, cartoon, manga,
book and comic each carry a **Genres & Labels** section — Genre Main, Genre
Sub and Label — drawn by `forms/GenreLabelFields.jsx` after Information
(`GENRE_LABEL_TYPES` in `lib/genreLabelFields.js`). Each picker offers only its
category's values scoped to that type or to no type, so a genre added on a
manga is not offered on a movie; game keeps its own Genre, Theme and Label,
the Label scoped to `game`. The
three are tags on the credits endpoint (`CREDITS_FIELD_MAP` in
`lib/payloads.js`), so Modify prefills them from `GET /api/credits` and the
save writes them with the other tags, in the media entry's one request. A
typed value that does not exist yet is created by that save, scoped to the
type (`add_new_tag_values` in `app/services/domain/record_save.py`). A typed
value that exists but is scoped to other types only — 奇幻 typed on a movie
while it is a manga genre — is widened instead: the save adds the type to its
scopes. Widening is additive and never touches an unscoped value, which is already
offered everywhere and would be narrowed by gaining a scope. Auto-fill from an existing entry copies Genre Main and
Genre Sub, as anime's does, and not the label.

Below the three pickers, **Replace genres & labels from…** (`forms/TagReplace.jsx`)
lists the other media entries of the form's series, then of the rest of its
franchise, of the same type; picking one overwrites all three fields with that
media entry's tags as they are stored now - read afresh at the pick, so a media
entry saved a moment ago on this page gives its saved tags - clearing any it
has empty, and nothing is saved until the form is. Beside it, **Compare with…**
offers the same media entries and replaces nothing: once one is picked, each
field shows that media entry's tags and this form's current, unsaved ones as
read-only chips in three runs, **Shared**, **Only here** and **Only there**
(`forms/TagCompare.jsx`). The comparison follows the form as it is edited, and
is dropped when the franchise, the series or the media entry being edited
changes, when the compared media entry is no longer offered, or on the picker's
blank option. Game offers both for its Genre and Label, and h-game, h-comic and
hentai for their genres, as **Replace genres from…** and **Compare genres
with**; a game's theme is in neither.

**Data loaded on mount.** Collections, franchises and series (read by every
tab's pickers and by `buildAutofillPatch`), the form defaults and the
suggestion sources — all started together, in one wave.

## Every entry needs a name

Behaviour: [R5](../../business-logic/R05-names-shown.md#names-required),
[P1](../../business-logic/P1-add-modify-delete.md#franchise-required-and-which-franchises-the-picker-lists-media-entries).

Add and Modify check both before anything is sent, before any franchise or
series is quick-created. `entryHasName` (`lib/naming.js`) checks every column
`NAMING_CONFIGS` lists for the type, a value of only spaces counting as
blank, and `entryNameRefusal` builds the refusal in the server's wording.
`franchiseMissing` (`lib/entrySave.js`) is the franchise check. The server
repeats both and answers 422 with the same words.

On either page, a 422 that comes back anyway is shown as the server's
message as text (`errorMessage`, `api/client.js`), not the raw JSON detail.

## Entry form layout

Each of the twelve media types has **one form body**, shared by its Add and
Modify tabs. `pages/add-tabs/<Type>AddTab.jsx` exports `<Type>FormBody` (every
field below the franchise pickers) and `<Type>LineageFields` (the franchise and
series pickers: `FamilyLineageFields` with the type's franchise filter); its
default export is the Add wrapper, and `pages/modify-tabs/<Type>ModifyTab.jsx`
imports both. So the two pages show the same fields, in the same order, with
the same labels, and a field added to one appears on the other.

**The franchise and series pickers rank what is typed**: an exact name match
first, then names starting with it, then names containing it (ComboBox
`rankMatches`). Within each rank the franchise or series with more entries
comes first, because `useEntryLists` holds those two lists sorted by the
server's `entry_count`, highest first (`busiestFirst`; ties keep A-Z). The
same order reaches every franchise and series picker on Add, Modify and
Delete.

**The marks section** opens both pages: one card (`FormMarksSection`,
styled like the editor card) drawn by `Add.jsx` and `Modify.jsx` rather than
by the bodies. It holds, in order, each piece only on the tabs that have it:

- **the flags** (`EntryFlags`, the twelve media types) — one checkbox each,
  labelled **Pin to dashboard** (`is_pinged`), **Plan Next** (`watch_next`,
  `read_next`, `play_next`) and **Redo** (`to_rewatch`, `to_reread`,
  `to_replay`). Which a type has is `ENTRY_FLAGS` in `config/entryFlags.js`:
  cartoon has no Redo, and the gated types have no pin. They are fields of
  the tab's form and save with it;
- **待補充** (`NEEDS_WORK_OWNER_TYPES`: the twelve media types and the three
  tiers) — see "待補充 Needs Work" under each page below;
- **the data completeness tier** (Modify only, the twelve media types) —
  see "Data completeness" under /modify below;
- **the content labels** (`LABELLABLE_TABS`; on Modify, once the open record
  has an id).

So a collection, franchise or series tab shows 待補充 and the labels only,
and a tab with none of the three (options, the entity tabs) draws no
section.

The pages differ otherwise only in their wrappers and in `ownerId`:

- **Add wrapper** — a card holding the auto-fill box (`EntryAutofillSearch`)
  and the type's external search box(es), then the **Titles & Naming** header,
  the lineage fields and the body. The marks section sits above this card.
- **Modify wrapper** — the **Titles & Naming** header, the lineage fields, the
  body with `ownerId` (the open entry's `system_id`), then **Structured
  Notes**. Above the card, drawn by `Modify.jsx`: the marks section under the
  Back bar, then the franchise ribbon.
- **`ownerId`** is the only thing a body does differently between the pages:
  it goes to `ImagePicker` (and decides whether an upload is held as
  `pending_image_id` until the entry exists), to `CastEditor`'s `entryId`, and
  to `useTagSources` / `GenreLabelFields` as `entryId`, so a media entry is
  never offered as its own source. Game and h-game also pass the entry to leave out
  of their Base Game picker. There is no mode flag.

What stays in the pages, never in a body: Add's name requirement and the
duplicate warning; the type a new franchise
is created as; enrichment; content labels; the starting state (`freshForm`
plus `/defaults` on Add, `<type>ToForm` on Modify); and h-comic's Add-only
region updater, which re-suggests restricted sources.

**One save body per type, too.** Add's `submit<Type>` and Modify's
`save<Type>` build the entry body through the same function in
`lib/payloads.js` (`<type>FieldsPayload`, or `buildAnimePayload` /
`buildAnimeMoviePayload`), then add the franchise and series ids they
resolved, so a field added to a form is added to one payload, not two. A
blank finished count — episodes watched, manga's volumes, pages and chapters
read, book's volumes, arcs and chapters read, comic's issues read, h-comic's
pages or chapters read — is sent as `null` ("not recorded") from both pages,
on every type.

**Sections**, in the detail page's order, with the same title and icon on
every type; a type leaves out what it lacks:

1. **Titles & Naming** (`fa-tag`) — h-comic's serialization status and
   region first; franchise | series
   (anime movie: franchise only); names, CN always top-left: `cn | en`, then
   `roman | jp` where the type has them (h-comic: its region's JP or KR name),
   then `alt` full width. The romanised name is labelled **Romaji** everywhere.
2. **Scores** (`fa-star`) — MAL and AniList, IMDb, or Metacritic. A TV show or
   cartoon has two IMDb fields: **IMDb Rating** (hint "this season's avg ep
   score") and **IMDb Show Rating** (hint "all seasons"). MAL and AniList
   (`MalAnilistScores`) are two rows: MAL Rating | MAL Rank, then AniList
   Rating | AniList Rank | AniList Popularity Rank.
3. **My Tracker** (`fa-chart-bar`) — status | my rating (| usefulness on the
   gated types), each progress count beside its total (`ep_fin | ep_total`,
   `ch_fin | ch_total`, …), Paused at and the type's extras. The flags are
   not here: they are in the marks section.
4. **Information** (`fa-info-circle`) — classification, status, release dates,
   lone totals and lengths.
5. **Genres & Labels** (`fa-tags`; **Genres** on the gated types, which carry
   no Label), with the **Replace … from…** picker below; h-game adds
   **Presentation** (`fa-layer-group`).
6. **Production** (`fa-pen-nib`) — the studio, publisher and people credits.
7. **Cast** (`fa-users`).
8. Type extras — **Prices** and **Copies** (game, h-game), **Read Order**
   (comic), **Units** (book). The game form is the one exception to 7 before
   8: its **Cast** comes after **Copies**, by the owner's choice.
9. **Links & Sources** (`fa-external-link-alt`) — each external id beside its
   link, the official or exclusive source, then the Sources editor.
10. **Cover** (`fa-image`).
11. **Structured Notes** — Modify only.

`SectionHeader` carries its title as `data-form-section`, and
`pages/add-tabs/FormLayout.test.jsx` renders every type's Add and Modify tab
and asserts the section order and that both pages label the same fields in
the same order.

## Suggestion order

The tags fields of the Add and Modify forms (one `MultiSelect` each) order
their suggestions by **appearances**: how many entries of the form's media
type use the value, most first, ties alphabetical. The counts are
`GET /api/credits/usage`, fetched once with the suggestion sources
(`fetchAllSources`) and refetched only when those are; typing never asks the
server anything. The tab gets the bag with its media type attached
(`withMediaType(sources, activeTab)`), and `lib/suggestionOrder.js` picks the
counts.

| Field | Values from | Ordered by |
| --- | --- | --- |
| Studio (anime, anime-movie, game, h-game, hentai), manga's Anime Studio | `/api/studio/`, every studio | studio credits on entries of the type — anime for manga's Anime Studio, since it names the adaptation's studio |
| Distributor / Publisher | `/api/publisher/?scope=<type>` (only publishers whose scope names the type) | publisher credits on the type |
| Director, Producer, Music / Composer, and every other person field | `/api/person/?role=&scope=<type>` | credits **in that role** on the type |
| Genre Main, Genre Sub, Label, Game Genre, H Game Genre, the three H genres | `/api/options/`, by category | `media_tag` rows on the type, any field |
| Every other vocabulary (platforms, imprints, themes …) | `/api/options/`, by category | unchanged: the vocabulary's own `sort_order`, which an admin curates |

**A studio field scopes its empty box.** Before anything is typed it offers
only the studios credited on a visible entry of the form's type
(`getIdleSourceValues`): a studio that has only made hentai is not offered on
an anime with an empty box. Typed text searches **every** studio, so that one
is a few letters away. Publishers and people need no such rule — their lists
are already narrowed server-side by `publisher_scope` and `person_role`, so an
out-of-scope one is not offered even when typed.

**Typed text** ranks the matches exact, then prefix, then contains (on
`MultiSelect`'s punctuation-blind match), keeping the
appearances order inside each tier — so on an anime, "st" offers the studios
starting with it, most-credited first, then those merely containing it, and an
uncredited studio last within its tier.

When the counts cannot be read, every list keeps the order its endpoint gave
it and a studio field offers every studio. `/defaults` reads the same bag
without a media type attached, so only its fields whose descriptor names a
type (people, publishers, scoped vocabularies) are ordered this way, and its
studio fields are not narrowed. The library, search and header search pages
never read the counts.

**The twelve media lists are fetched per tab**, by `hooks/useEntryLists.js`: the
visible tab's list goes out first, and another tab's list is fetched the first
time that tab is opened and never again. Which lists a tab reads is
`config/adminEntryLists.js`. Every list, the three eager ones included, still
carries `limit=2000` — the API
default of 500 would silently truncate the auto-fill search.

**The page paints once the sources are in**, not once every list is. While a
tab's own list is still arriving its auto-fill box is disabled and says so,
because an enabled box searching an empty list would report "no matches" for
entries that do exist.

**Form defaults.** A fresh form comes from `freshForm(type)`
(`config/formFactories.js`) merged with the admin's saved defaults
(`hooks/useFormDefaults.js`, `GET /api/form-defaults/`). The config is the
form-defaults query, the one `/defaults` and Modify read too: the page loads it
with `loadFormDefaults` inside the same `Promise.all` as `fetchAllSources()`,
and seeds every form from it before the spinner lifts, so no form paints with
built-in values first. A config still fresh in the cache - `/defaults` opened a
moment ago, or saved - is used without a request. One that cannot be read (an
error status, or a body that is not JSON) means the built-ins.

**Notes for the entry just added (every media tab).** Notes hang off an
entry's `system_id`, so the form cannot hold them before the entry exists.
Once a media submit succeeds, the page keeps the created row beside the
"Added" banner and renders `add-tabs/AddedEntryNotes.jsx` under it: the same
`NotesTemplate` the Modify tabs embed, pointed at the new entry, so every
section that type has is listed and each saves on its own. For h-comic and h-game the created row feeds
`owner_where`, and the viewer's own 亮點 Highlights group order, which a
holder of `self.personal_notes` saves by a header drag through
`PUT /api/me/highlight-group-order/{system_id}`. Each section's write
controls follow its scope, as on the detail pages: an admin adding an entry
writes the catalogue sections and reads the personal ones. The panel shows only on the tab the entry was added from, is
replaced by the next media add, and goes when the banner is dismissed or a
non-media row (collection, person, …) is added.
