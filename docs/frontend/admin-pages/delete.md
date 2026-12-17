# /delete (`Delete.jsx`)

Last verified: 2026-12-16

Behaviour: [P1](../../business-logic/P1-add-modify-delete.md#delete-page), [R4](../../business-logic/R04-deleting.md).

**Identity tab.** `IdentityDeleteTab.jsx` bypasses the per-type search/confirm pattern: it picks an identity with `IdentityPicker`, shows it in a `RecordSummaryCard` (names, character, gender, cast-row count and the entries it is cast in), then confirms with the number of cast rows that will move to the character's main identity (`casting_count`). That count travels as `DELETE /api/character-identity/{id}?castings=N`; a 409 means it moved, and the tab shows the server's message. Deleting never deletes cast history - the rows fold into the main identity ([api/characters.md](../../api/characters.md#character-identity--apicharacter-identity)).

Loads the five entity lists (options, studios, publishers, people,
characters) and the three group lists (collection, franchise, series) on
mount, and the entry lists per tab, the same way `/add` does. Every group
and entry list carries `limit=2000`, since the API default of 500 would
silently truncate the search and the checks below; the entity lists are not
paged. Each tab is a search box over its list; picking
a row shows its card, and the card's Delete button opens a confirmation modal
with the consequences:

| Deleting | What is offered |
|---|---|
| Collection | Never cascades; member franchises become uncollected. |
| Franchise | **Cascade** (checkbox): one request deleting every series and every media entry of *every* type listed under it, or, unchecked, leaving them with `franchise_id = NULL`; the unchecked dialog counts what is left behind from the members it lists. Behaviour: [P1](../../business-logic/P1-add-modify-delete.md#collection-franchise-series), [R4](../../business-logic/R04-deleting.md#deleting-a-collection-franchise-or-series). |
| Series | **Cascade** over every media entry listed under it, of every type, in one request, all or nothing; unchecked, they keep their franchise and lose the series. **Orphan franchise** offer when it is its franchise's only series and the franchise holds no media entry outside a series; a failure of that follow-up delete is reported. |
| Any media entry, every type | **Last Media Entry in Series** offer when it is the last media entry of any type in its series; **Last Media Entry in Franchise** offer when it is the last media entry of any type in the franchise and the franchise has no series left (the one ticked for deletion aside). A follow-up delete that fails is reported in an error toast naming it, after the media entry's own delete. |

**The picked record is summarised in full** (`components/info/RecordSummaryCard.jsx`,
captioned "To delete"), on every tab, so a duplicate can be told from the
record it duplicates before anything is confirmed:

| Picked | The card shows |
|---|---|
| Media entry | Cover, every name, media type with its type columns (airing type, game type, region, …), primary release date, status columns, franchise and series, plus the comic's publisher and issues and the game's hours played. The game and h-game cards keep their copy-row warning. |
| Collection, franchise, series | Every name, the franchise type, a series' franchise, then what it holds (below). |
| Person | Photo, every name, gender, each role with its media types, affiliated studios, filled links (IMDb, MyAnimeList, AniList, …), credit count, and the entries credited. |
| Character | Photo, every name, gender, role, media types, identities, first appearance, MAL/AniList links, casting count, and the entries cast in. |
| Studio | Logo, every name, countries, founded – defunct, media types, filled links, credit count, and the entries credited. |
| Publisher | Logo, every name, country, founded – defunct, scopes, website, credit count, and the entries credited. |

An entity's entries come from its own `/entries` endpoint: a count of distinct
entries, the newest five by name with their type, year and - for a person -
credit label, each linking to its page, then "+N more".

**Collection, franchise and series show what they hold.** Selecting one reads
its members from the server (`hooks/useGroupMembers.js`), not from the page's
entry lists, which on these tabs are never loaded: a collection's franchises
(`/api/franchise/?collection_id=`), a franchise's series
(`/api/series/?franchise_id=`) and its entries of all twelve media types, a
series' entries of eleven - each type's list endpoint filtered by
`franchise_id` or `series_id`. Anime movies are not asked for a series, since
`anime_movies` has no `series_id` and the endpoint would ignore the filter
and answer with every anime movie. The card and the modal both show a count
per type, then every member by name, grouped by type and linking to its
page. The search dropdown shows names only; the counts are on the card.

**What is shown is what a cascade deletes.** Cascade Delete is one request,
`DELETE /api/franchise/{id}?cascade=true` or `/api/series/{id}?cascade=true`:
the server deletes every media entry of the group the editor can see, each as
a media entry's own delete does, then a franchise's series, then the group,
in one commit - any failure deletes nothing, and the server's message is the
error toast. A ticked orphan franchise follows a series' delete as a request
of its own; its failure is reported. Confirm
Delete stays disabled while the members are loading or if they failed to load.
The modal also says that the group's memes, notes and orders are
deleted with it: each is `ON DELETE CASCADE` on the collection, franchise or
series that owns it.

The **Game tab**'s panel adds one line of its own: when the selected game has
copy rows it warns how many will be deleted with it. Its DLC and expansion rows
are not cascaded — they survive with `base_game_id` set to `NULL`.

The **H-Game tab** (gated like its Add tab) warns about copy rows as the
Game tab does; its DLC rows likewise survive with `base_game_id` set to
`NULL`.

**Every Delete button only opens this modal** — franchise and series
included; nothing is deleted until **Confirm Delete** is pressed, and Cancel
deletes nothing. The studio, publisher, person and character panels, and the
quote and meme tabs, confirm inline instead (Delete, then Confirm Delete).

A media entry's orphan offers are computed across all twelve media types
(`entriesIn`), so **opening an entry's confirmation waits for every media
list to be in** — lazily loaded ones included. A list that was never fetched
reads as empty, which would offer to delete a franchise that still holds
entries. The modal says "Checking what else this would delete…" while that
completes. Deletion order is the media entry, then the series, then the
franchise the admin ticked. Every delete goes through the type's `DELETE` endpoint, which also
removes plan rows, credit links, relations, cast rows, image attachments and the cover file (kept while anything else uses it) and writes a `deleted_record`.

**The quote and meme tabs list nothing until asked.** They render
`QuoteManageTab` and `MemeManageTab` with `mode="delete"`, which query
`/api/quote/` or `/api/meme/` only once there is a search or a picked entry
(owner, for memes), and debounce the search by 250 ms
(`hooks/useDebouncedValue.js`). Until then the tab says "Search or pick an
entry to find quotes." (or an owner, for memes). Modify renders the same
components with `mode="modify"`, which list on mount and filter on every
keystroke.

**Entity pickers are filtered the way the Modify tab's are.** Person and
Character carry the same type tabs — All first, which lists records holding
no type — and Person, Studio, Publisher and Character carry the same scope
chips (`lib/entityScopes.js`), narrowing what the search dropdown offers.
The entity merge-target pickers are not filtered: a duplicate's survivor can be of
any type. Both pickers draw each candidate with its picture and one line of
its other names, its type (a person's roles, a character's role) and its
count, not the name alone. Once a merge target is picked, its card sits beside
the record being merged away - two columns from `md` up, stacked below it -
captioned "Merged away" and "Survives", above the Confirm Merge row.

**Person tab (Entity).** A `PersonSubTabBar` filters the picker to the people
holding one type, or to everyone on All, then the selected person's whole record is edited through
`PersonFields` — every type they hold, not just the sub-tab's one, because
`PUT` replaces the role set wholesale. The picker searches all four name
columns, not just the displayed one. The panel mirrors the studio one below:
credit count, a warning that credits and seiyuu voices are `ON DELETE CASCADE`
while the characters voiced stay in each cast (the delete also removes the
person's photo and gallery, each file kept while anything else uses it),
**Merge Into Another Person** offered before Delete, and the confirmed credit
count sent as `?credits=N` so a count that moved while the dialog was open
comes back as a 409 rather than a silent over-deletion.

**Studio tab (Entity).** A picker over `/api/studio/` showing each studio's
picture, names and credit count, then a warning that says exactly what
deleting costs: `media_credit.studio_id` is `ON DELETE CASCADE`, so deleting
destroys this studio's *n* credits on every entry linked to it, and its relations to other studios (both sides). The panel
therefore offers **Merge Into Another Studio** beside Delete — merge
(`POST /api/studio/{keep}/merge` with the selected studio as `source_id`)
repoints the credits onto the survivor first, fills the survivor's blank
fields from the duplicate, and is the correct fix for a duplicate. Every
Merge Into Another confirmation says so, and a refused merge shows the
server's message. Delete itself is two-step (confirm, then execute), sends
the credit count the panel showed as `?credits=N` - as the person tab does,
a count that moved comes back as a 409 and its message is shown - writes a
`deleted_record`, and removes the studio's downloaded logo file unless
anything else uses it.

**Publisher tab (Entity).** The same shape as the studio tab above: a picker
over `/api/publisher/` showing picture, names and credit count; a warning
that `media_credit.publisher_id` is `ON DELETE CASCADE`, so deleting destroys
this publisher's *n* credits; **Merge Into Another Publisher**
(`POST /api/publisher/{keep}/merge` with the selected publisher as
`source_id`) offered beside Delete as the correct fix for a duplicate; and a
two-step delete sending the credit count as `?credits=N`, writing a `deleted_record` and removing the publisher's
downloaded logo file unless anything else uses it — see
[api/publisher.md](../../api/publisher.md#publisher--apipublisher).
