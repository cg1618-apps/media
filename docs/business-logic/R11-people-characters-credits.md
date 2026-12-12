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
| Game | Yes | 發行商 | Director, Composer |
| H-Comic | — | — | Author, 繪師, Club |
| H-Game | Yes | — | — |
| Hentai | Yes | — | Director, Author |

- Cosplayer: a person type no entry type credits; a person is filed as one with no media type, and a media type given for it → refused (422)

- Typed name matched against every name of existing people / companies (each Alt piece too), ignoring full / half width, case, spaces; several matches → refused as ambiguous (422; Anime and Game studio and 發行商 too); none → new record created
- Crediting a person adds that role, for that media type, to the person's roles, on the credit save and by Sync Cast (D1); never removes one; the role held for a type replaces the same role held for no type
- Credits naming a person or company the editor cannot see → kept in place on save
- Credit fill from MAL (Anime, Anime Movie studio; Manga, Book author, illustrator): writes a role only while the media entry has no credit in it; otherwise only links MAL ids to the studios / people already credited
    - Studio / person found by MAL id, then by name (every name, each Alt piece; a person's name in both orders); found by name → MAL id and link stored
    - Found by MAL id, MAL's spelling none of its names → spelling added to its Alt name
    - None found, or several by name → nothing created, the credit not written; held for MAL names not matched (D2)
- Credit fill from IGDB (Game, H-Game): studio ← developers, 發行商 ← publishers; writes a role only while the media entry has no credit in it; otherwise only adds IGDB ids to the companies already credited
    - Company found by IGDB id, then by name (typed-name matching); found by name → its IGDB id stored; none → created, name in EN, IGDB id stored; several → skipped and reported
- Studio and publisher carry an IGDB link and id

## Names given to a person, studio or publisher created from a credit

- Person created from a credit → name stored in: EN if Latin; if CJK → CN for anime director, producer, composer; CN for book authors when the book type is not 輕小說 (輕小說 → JP); JP for everyone else; never Alt; people already stored keep the language they were given
- Studio or publisher created from a credit → name stored in EN

## Adding a studio, publisher, person, character or identity

| Record | What the server does on Add |
| --- | --- |
| Studio, publisher, person | First name already known (ignoring case, width and spacing) → refused (422), naming the existing record (D5) |
| Character | Always new; tags created |
| Identity | Created under it; blank names take the character's |

- A name typed into a media entry's credit field → found by name or created (in EN; a person by the rules above): studio; publisher, offered on that media type (added, never removed); person, given that role (metadata untouched)

## Fetching from the source (person, studio, publisher, character)

- Autofill & update: person from MAL, then TMDB; studio from MAL, then IGDB (logo, countries, founded date, website); publisher from IGDB (logo, country, founded date, website); IGDB's country code turned into the country name, no alias; character from MAL; record with no source link → refused; fills blank fields only
- Saving fetches nothing; Add runs Autofill after the save; Modify: Save fetches nothing, Save & Replace runs Autofill (all four); a failed fetch reported, as on media entries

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
- After every cast save: a character whose own role is empty takes the highest role it has across all its cast rows (Main ranks highest); a role cleared by hand is refilled, as every character ends with a role

## Sync Cast (Calculate All): what it fills

- Fills empty fields only; nothing holding a value overwritten
    1. Character role ← highest role across its cast rows
    2. Character or identity with an empty Remark list → its best cast row's remark; empty photo → its best cast row's photo (best = highest role, then oldest); a list already holding a remark takes no more: a later cast remark reaches the character only by Sync from cast on its page, so a remark can stay on one cast row only
    3. Cast row with no role → character's role
    4. Cast row of a type with seiyuu, none given → the seiyuu list used most often for that character + identity on other rows
    5. Cast row's own remark and photo: never filled

## Merging two duplicate records

- Can merge: entry (same type), collection, franchise, series, character, person, studio, publisher; both records visible to the editor; never a record into itself
- Survivor (record kept): its blank fields filled from the loser (record removed), names included; a filled field never overwritten
- Filled names equal to a third record's names → no clash, the merge goes ahead; Find Duplicates lists the pair
- Picture: loser's taken when the survivor has none; library images move unless the survivor already has one in that slot
- Notes: every Remark, Resources and personal note moves, appended after the survivor's
- Ratings, per account
    - Account rated only the loser → moves to the survivor
    - Account rated both → survivor's row kept whole; the loser's row dropped, even a field the survivor's leaves empty; the merge dialog says so
- Same credit, voice or relation on both → survivor's kept, the loser's remark dropped
- One-per-media-entry sets (book units, game choice graph, Needs Work): both have one → survivor's kept, loser's dropped; the merge dialog says so
- Loser's files and attachments: removed unless something else still uses them (R4)
- Franchise merge: one of the loser's series named like one of the survivor's → refused (422), the clashing pairs listed; merge those series first
- Series merge: a loser's name that would equal another series' in the franchise is not filled (series names, R2)

| Record | Also moved from the loser |
| --- | --- |
| Character | Identities (after the survivor's); cast rows (both cast on the same entry with the same identity → one row: blanks filled, seiyuu added); tags (union) |
| Person | Credits (both credited on the same entry in the same role → survivor's kept); voices (both voicing the same cast row → survivor's kept); roles; club memberships, as club and as member; affiliations; works gallery |
| Studio | Credits; related companies; affiliations |
| Publisher | Credits; media types it is offered on (union); related companies |
| Media entry (same type) | Credits, tags, cast, sources, source values, labels, relations, images, quotes, memes, game copies, DLC links, order and plan-next places, highlight orders, order skips |
| Collection, franchise, series | Its children (franchises, series, media entries), labels, related records, images, memes, orders, Needs Work, plan-next rows, order follows (a moved order drops its default or most-recommended flag when the survivor already has one); franchise types: union of both, within the 12 types; a franchise only into one of the same family (R1); a series only within one franchise |
