# R8. Fixed choices and options

## Fixed-choice fields checked against their list

- Value must be on its list — checked on Add / Modify
    - Anime: original / remake (Original, Remake)
    - Anime Movie: release type (Cinema, ONA)
    - Book units: kind (volume, arc, story, chapter); chapter count on arc rows only
    - Game: main flag (Main, Remake, Remaster)
    - Character, identity: gender (男, 女, 中性/無性, 雙性混和, 其他); role (Main, Core, Important Supporting, Supporting, Other)
    - Person: gender 男 / 女; role and its scope
    - Content rating (people, studios, publishers, pictures): normal, borderline, unrestricted
    - Ratings on collections, franchises, series, characters, identities, people, studios, publishers, book units: S, A+, A, B, C, D, E, F; expectation: Highest, High, Medium, Low
    - Media relation kind; related-record kind; order step importance; plan-next platform group; note owner, section, kind, status, shape; request kind and status; account status; code purpose
    - H-Comic: region JP / KR (required), originality, animation status, usefulness
    - H-Game: main flag, playstyle, language, dialogue audio, sound effect, H presentation, art style, H art style, platform, usefulness
    - Hentai: source material, originality, airing status, usefulness
- Vocabulary values checked only on the types whose schema lists them
- Tracker save: these checks run on the gated types only

## Fixed-choice fields never checked

- Any text stored: watching / reading / playing status; my rating on entries; airing type; airing status (except Hentai); film and game release status; game type; game completion flags; H-Game all endings / all CG; TV Show, Manga, Book regions; book type; comic type; serialization status; book unit kind against the book type (checked in the editor only); game copy storefront, ownership, format, acquisition, currency; franchise type tokens (R1)

## Values arriving by Pull

- Pull stores each value as it arrives, on its list or not; old (legacy) values still translated; a value dropped only where the database refuses it (not a number in a number column, …); never refuses a row
- A value not on its list is listed by the check "Values not on their list"

## Check: values not on their list

- Lists every fixed-choice value not on its list, on every field above, checked on Add / Modify or not: media entry or record, field, value, the list it belongs to
- Per row: add the value to the options, or fix the media entry's data
- Tags left out: Sync widens their option's types (below)
- Read-only, changes nothing; its own Control Center button; a Calculate All step (P3)

## Adding options and aliases

- Option: one request per value; same value in the category refused; common option gets its category's fixed scopes
- Alias: "Save Aliases" replaces the option's whole alias list

## Tag scopes (Calculate's Sync)

- A tag value used on an entry, already limited to some types but not to this entry's type → this type added; only adds; a value limited to no type left as it is
- The media entry keeps its value and the option follows, as a new value from an external source (a genre Tenrai Fill brings) creates its option

## Found while checking

1. **Fixed-choice fields that accept any text**: statuses, my rating on entries, airing type, release statuses, game type, regions, book and comic type, game copy fields store any text — rec: every save checks each fixed-choice field against its list
2. **Tracker save skips the Add / Modify checks on ungated types**: original / remake, release type, main flag, release-date calendar check not run; "2024-13" stored (the database checks shape only) — rec: tracker save runs the same checks as Modify
3. **Book unit kind checked against the book type in the editor only** — rec: server refuses a kind the book type does not allow

Corrected from the inventory: vocabulary and date checks run on Add / Modify, not on every write (the tracker save skips them on ungated types); alias case or space variants refused (#577)
