# /delete (`Delete.jsx`)

Last verified: 2026-12-16

Rules: [P1](../../business-logic/P1-add-modify-delete.md#delete-page); what a
delete takes with it:
[R4](../../business-logic/R04-deleting.md).

Each tab is a search box over its list; picking a row shows its card, and the
card's Delete button opens a confirmation modal with the consequences. Nothing
is deleted until **Confirm Delete** is pressed, and Cancel deletes nothing. The
studio, publisher, person and character panels, and the quote and meme tabs,
confirm inline instead (Delete, then Confirm Delete).

The five entity lists (options, studios, publishers, people, characters) and
the three group lists load on mount, and the entry lists per tab, the same way
[/add](add.md#data-loading) does. Every group and entry list carries
`limit=2000`, since the API default of 500 would silently truncate the search
and the checks below; the entity lists are not paged.

## What each delete offers

| Deleting | What is offered |
|---|---|
| Collection | Never cascades; member franchises become uncollected. |
| Franchise | **Cascade** (checkbox). |
| Series | **Cascade** (checkbox); **Orphan franchise** when it is its franchise's only series and the franchise holds no media entry outside a series. |
| Any media entry, every type | **Last Media Entry in Series** when it is the last media entry of any type in its series; **Last Media Entry in Franchise** when it is the last of any type in the franchise and the franchise has no series left (the one ticked for deletion aside). |

**Cascade** is one request, `DELETE /api/franchise/{id}?cascade=true` or
`/api/series/{id}?cascade=true`, and what the dialog shows is what it deletes:

- Ticked, the server deletes every media entry of the group the editor can see,
  of every type, each as a media entry's own delete does, then a franchise's
  series, then the group, in one commit - any failure deletes nothing, and the
  server's message is the error toast.
- Unticked on a franchise, its series and entries are left with
  `franchise_id = NULL`, and the dialog counts what is left behind. Unticked on
  a series, its entries keep their franchise and lose the series.

**The follow-up offers** (a series, a franchise) run after the record's own
delete, the media entry first, then the series, then the franchise, each as a
request of its own; one that fails is reported in an error toast naming it.

A media entry's offers are worked out across all twelve media types, so
**opening an entry's confirmation waits for every media list to be in**. A list
that was never fetched reads as empty, which would offer to delete a franchise
that still holds entries. The modal says "Checking what else this would
delete…" meanwhile.

**Game and h-game** cards add one line: how many copy rows will be deleted with
it. Its DLC and expansion rows are not cascaded — they survive with
`base_game_id` set to `NULL`.

## The picked record's card

**The picked record is summarised in full**
(`components/info/RecordSummaryCard.jsx`, captioned "To delete"), on every tab,
so a duplicate can be told from the record it duplicates before anything is
confirmed:

| Picked | The card shows |
|---|---|
| Media entry | Cover, every name, media type with its type columns (airing type, game type, region, …), primary release date, status columns, franchise and series, plus the comic's publisher and issues and the game's hours played. |
| Collection, franchise, series | Every name, the franchise type, a series' franchise, then what it holds (below). |
| Person | Photo, every name, gender, each role with its media types, affiliated studios, filled links (IMDb, MyAnimeList, AniList, …), credit count, and the entries credited. |
| Character | Photo, every name, gender, role, media types, identities, first appearance, MAL/AniList links, casting count, and the entries cast in. |
| Studio | Logo, every name, countries, founded – defunct, media types, filled links, credit count, and the entries credited. |
| Publisher | Logo, every name, country, founded – defunct, scopes, website, credit count, and the entries credited. |

An entity's entries come from its own `/entries` endpoint: a count of distinct
entries, the newest five by name with their type, year and - for a person -
credit label, each linking to its page, then "+N more".

**Collection, franchise and series show what they hold**, read from the server
(`hooks/useGroupMembers.js`), not from the page's entry lists, which on these
tabs are never loaded: a collection's franchises, a franchise's series and its
entries of all twelve media types, a series' entries of eleven. Anime movies are
not asked for a series, since `anime_movies` has no `series_id` and the endpoint
would ignore the filter and answer with every anime movie.

The card and the modal both show a count per type, then every member by name,
grouped by type and linking to its page; the search dropdown shows names only.
Confirm Delete stays disabled while the members are loading or if they failed to
load. The modal also says that the group's memes, notes and orders are deleted
with it.

## Merge, on the media entry and group tabs

Under a selected media entry, collection, franchise or series, **Merge Into
Another <type>** (`components/forms/RecordMerge.jsx`) opens a picker over the
same list, offering only what the server accepts: never the record itself, a
franchise only franchises of its own family, a series only series of its own
franchise.

The picked target's card follows, captioned "Survives", above a Confirm Merge
row that names both records and says that an account's row on both keeps the
survivor's, that a one-per-record set both hold (a Needs Work mark; a book's
units; a game's or h-game's choice graph) keeps the survivor's, and on a
franchise that its types join the survivor's. What a merge moves is
[R11](../../business-logic/R11-people-characters-credits.md#merging-two-duplicate-records).

Confirm sends `POST <type>/{target}/merge` with the selected record as
`source_id`. A refused merge shows the server's message in the dialog, under the
Confirm Merge row, and as a toast; a merge that succeeds clears the selection
and reloads the lists.

## Person, Studio, Publisher and Character tabs

**The picker** searches all four name columns, not just the displayed one, and
is filtered the way [the Modify tabs' are](modify-entity-tabs.md): Person and
Character carry the same type tabs — All first, which lists records holding no
type — and all four the same scope chips (`lib/entityScopes.js`). It draws each
candidate with its picture and one line of its other names, its type (a
person's roles, a character's role) and its count, not the name alone.

**The warning** says exactly what deleting costs: the record's *n* credits on
every entry linked to it go with it
([api](../../api/entity-and-group-routes.md#deleting-an-entity)). On a person it
says that seiyuu voices go too, while the characters voiced stay in each cast,
and that the photo and the gallery are removed, each file kept while anything
else uses it. A studio's delete also removes its relations to other studios
(both sides).

**Merge Into Another …** is offered beside Delete, as the correct fix for a
duplicate: it repoints the credits onto the survivor first and fills the
survivor's blank fields from the duplicate, and the confirmation says so.

- The merge-target picker is not filtered: a duplicate's survivor can be of any
  type.
- Once a target is picked, its card sits beside the record being merged away,
  captioned "Merged away" and "Survives", above the Confirm Merge row.
- A refused merge shows the server's message.

**Delete** is two-step and sends the count the panel showed (`?credits=N`, a
character's `?castings=N`), so a count that moved while the dialog was open
comes back as a 409, its message shown, rather than a silent over-deletion.

## Identity tab

`IdentityDeleteTab.jsx` picks an identity with `IdentityPicker`, shows it in a
`RecordSummaryCard` (names, character, gender, cast-row count and the entries it
is cast in), then confirms with the number of cast rows that will move to the
character's main identity (`casting_count`).

That count travels as `DELETE /api/character-identity/{id}?castings=N`; a 409
means it moved, and the tab shows the server's message. Deleting never deletes
cast history - the rows fold into the main identity
([api/characters.md](../../api/characters.md#character-identity--apicharacter-identity)).

## Quote and meme tabs

**They list nothing until asked.** They render `QuoteManageTab` and
`MemeManageTab` with `mode="delete"`, which query `/api/quote/` or `/api/meme/`
only once there is a search or a picked entry (owner, for memes). Until then the
tab says "Search or pick an entry to find quotes." (or an owner, for memes).
Modify renders the same components with `mode="modify"`, which list on mount and
filter on every keystroke.

## Alias tab

Not the component Add and Modify share. A category filter over
`ALIAS_CATEGORIES`, then one card per alias **row** (an option with three
aliases yields three cards, since the row is what gets deleted), each opening
the page's usual confirmation modal.

Confirming `PUT`s the option without that alias (`optionWithoutAlias` in
`AliasPicker.jsx`): the row goes, the option and its scopes and usages stay.
Deleting a conversion never deletes the value it points at — only the external
name, after which a fetch meeting that name records it as pending review. The
match is on the `(source, value)` **pair**, not the external value alone, so a
second API knowing a value by the same string keeps its own row.
