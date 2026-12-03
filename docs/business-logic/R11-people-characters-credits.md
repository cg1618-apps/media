# R11. People, characters, credits

## Credits each entry type takes, and how credited names are matched

| Type | Studio credit | Publisher credit, labelled | People credit roles |
| --- | --- | --- | --- |
| Anime | Yes | 台灣代理商 | Director, Producer, Composer |
| Anime Movie | Yes | 台灣代理商 | Director |
| Movie | — | — | Director |
| TV Show, Cartoon | — | — | — |
| Manga | — | 台灣出版社 | 原作, 作畫 |
| Book | — | 台灣出版社 | Author, Illustrator |
| Comic | — | 出版商 | Writer, Artist |
| Game | Yes, picked from the list only | 發行商, picked from the list only | Director, Composer |
| H-Comic | — | — | Author, 繪師, Club |
| H-Game | Yes | — | — |
| Hentai | Yes | — | Director, Author |

- Typed name matched against every name of existing people / companies (each Alt piece too), ignoring full / half width, case, spaces; several matches → refused as ambiguous; none → new record created
- Picked from the list only: name must match an existing company; none created; no match → whole save refused before anything is written
- Crediting a person adds that role, for that media type, to the person's roles; never removes one; the role held for a type replaces the same role held for no type
- Credits naming a person or company the editor cannot see → kept in place on save
- Credit fill from MAL: writes a role only while the entry has no credit in it; otherwise only links MAL ids to the people already credited

## Names given to a person, studio or publisher created from a credit

- Person created from a credit → name stored in: EN if Latin; if CJK → CN for anime director, producer, composer; JP or CN for book authors (JP when the book type is unknown, 輕小說 or 網路小說); JP for everyone else; never Alt
- Studio or publisher created from a credit → name stored in EN

## Adding a studio, publisher, person, character or identity

| Record | What the server does on Add |
| --- | --- |
| Studio | Find-or-create on the first name (normalised); only a new one filled from MAL |
| Publisher | Find-or-create; media types added, never removed; no MAL |
| Person | Find-or-create; existing: roles and affiliations added, metadata untouched; new: filled from MAL, then TMDB |
| Character | Always new; tags created; filled from MAL with a MAL link |
| Identity | Created under it; blank names take the character's |

## Fetching from the source (person, studio, character)

- Autofill & update: person from MAL, then TMDB; studio, character from MAL; record with no source link → refused; fills blank fields only
- Saving a person, studio or character also fetches from its source: on create, and on Modify while a field the source fills is blank

## Clubs and affiliations

- Club = a person holding the club role; only a club takes members; nobody joins their own club
- Membership or affiliation: saves keep rows naming a record the editor cannot see
- Affiliation to a studio that does not exist or is hidden → refused

## Entry cast: which types have one, saving

| Type | Can have a cast | Cast rows name a seiyuu (voice actor) |
| --- | --- | --- |
| Anime | Yes | Yes |
| Anime Movie | Yes | Yes |
| Movie, TV Show, Cartoon | No | No |
| Manga, Book | Yes | No |
| Comic | No | No |
| Game | Yes | Yes |
| H-Comic | Yes | No |
| H-Game | No | No |
| Hentai | Yes | Yes |

- Saving the cast replaces the whole cast, in the order sent
- Cast save refused when: a seiyuu given on a type without seiyuu; one person twice on one row; role not in the role list; same character + identity twice in the cast; a character, identity or person that does not exist; an identity of another character
- Blank role or credited name → saved as none
- Seiyuu the editor cannot see → kept on the row, in their place, on save
- After every cast save: a character whose own role is empty takes the highest role it has across all its cast rows (Main ranks highest)

## Sync Cast (Control Center): what it fills

- Fills empty fields only; nothing holding a value overwritten
    1. Character role ← highest role across its cast rows
    2. Character or identity with an empty Remark list → its best cast row's remark; empty photo → its best cast row's photo (best = highest role, then oldest)
    3. Cast row with no role → character's role
    4. Cast row of a type with seiyuu, none given → the seiyuu list used most often for that character + identity on other rows
    5. Cast row's own remark and photo: never filled

## Merging two duplicate records

- Can merge: entry (same type), collection, franchise, series, character, person, studio, publisher; both records visible to the editor; never a record into itself
- Survivor (record kept): its blank fields filled from the loser (record removed), names included; a filled field never overwritten
- Filled names would equal a third record's names → merge refused, nothing changed (people, characters, studios, publishers only; media entry and group names may repeat)
- Picture: loser's taken when the survivor has none; library images move unless the survivor already has one in that slot
- Notes: every Remark, Resources and personal note moves, appended after the survivor's
- Ratings, per account
    - Account rated only the loser → moves to the survivor
    - Account rated both → survivor's row kept whole; the loser's row dropped, even a field the survivor's leaves empty; the merge dialog says so (decided)
- Same credit, voice or relation on both → survivor's kept, the loser's remark dropped (decided)
- One-per-media-entry sets (book units, game choice graph, Needs Work): both have one → survivor's kept, loser's dropped; the merge dialog says so (decided)
- Loser's files and attachments: removed unless something else still uses them (R4)
- Franchise merge: one of the loser's series named like one of the survivor's → refused (422), the clashing pairs listed; merge those series first (decided)
- Series merge: a loser's name that would equal another series' in the franchise is not filled (decided; series names, R2)

| Record | Also moved from the loser |
| --- | --- |
| Character | Identities (after the survivor's); cast rows (both cast on the same entry with the same identity → one row: blanks filled, seiyuu added); tags (union) |
| Person | Credits (both credited on the same entry in the same role → survivor's kept); voices (both voicing the same cast row → survivor's kept); roles; club memberships, as club and as member; affiliations; content labels (union); works gallery |
| Studio | Credits; related companies; affiliations |
| Publisher | Credits; media types it is offered on (union); related companies |
| Media entry (same type) | Credits, tags, cast, sources, source values, labels, relations, images, quotes, memes, game copies, DLC links, order and plan-next places, highlight orders, order skips (decided) |
| Collection, franchise, series | Its children (franchises, series, media entries), labels, related records, images, memes, orders, Needs Work, plan-next rows, order follows (a moved order drops its default or most-recommended flag when the survivor already has one); franchise types: union of both, within the 12 types; a franchise only into one of the same family (R1); a series only within one franchise (decided) |

## Found while checking

1. **H-Game studio created from a typed name**: Game's companies are picked only; H-Game's studio is find-or-create — rec: picked only on H-Game too
2. **Saving a character, person or studio still fetches MAL / TMDB**: character, person, studio create and Modify fetch while a field is blank; failures swallowed, page says completed — rec: saves fetch nothing, failures reported, as entries (decided in A: saves fetch nothing)
3. **Sync Cast copies a cast remark to the character only when its Remark list is empty**: a later cast remark never reaches the character — rec: keep; Sync from cast covers it
4. **Clearing a character's role does not stick** while a cast row names one: next cast save or Calculate refills it — rec: keep fill-only; note it beside the role field

Corrected from the inventory: merge fills names too (refused only when it clashes with a third record); notes always move, appended; ratings move per account; Game only is picked-only for companies (H-Game is find-or-create); Sync Cast fills an empty Remark list, not a remark field; the studio links on entry data (studio_refs) … already match the code.
