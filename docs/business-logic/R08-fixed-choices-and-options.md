# R8. Fixed choices and options

## Anime remake flag

- Yes / no: Remake when set, Not remake when not; never empty, Not remake by default
- Never worded "Original": an original anime means one with no adaptation source
- Library filter: Not remake, Remake

## Fixed-choice fields checked against their list

- A value not on its list refused by every edit form and the server, on every fixed-choice field; only a field the save changes is checked: Add checks every field, Modify a field whose value differs from the stored one
- A value already stored and left as it is (Pull, older data) does not block the save; Modify marks the field "not on its list"
- Fields:
    - Anime Movie: release type (Cinema, ONA, Other)
    - Book units: kind (volume, arc, story, chapter); chapter count on arc rows only; a kind the book type does not allow refused by the server (R12)
    - Game: main flag (Main, Remake, Remaster)
    - Character, identity: gender (男, 女, 中性/無性, 雙性混和, 其他); role (Main, Core, Important Supporting, Supporting, Other)
    - Person: gender 男 / 女; role and its scope
    - Content rating (people, studios, publishers, pictures): normal, borderline, unrestricted
    - Ratings on collections, franchises, series, characters, identities, people, studios, publishers, book units: S, A+, A, B, C, D, E, F; expectation: Highest, High, Medium, Low
    - Media relation kind; order step importance; plan-next platform group; note owner, section, kind, status, shape; request kind and status; account status; code purpose
    - H-Comic: region JP / KR (required), originality, animation status, usefulness
    - H-Game: main flag, playstyle, language, dialogue audio, sound effect, H presentation, art style, H art style, platform, usefulness
    - Hentai: source material, originality, airing status, usefulness
    - Watching / reading / playing status; my rating on entries; airing type; airing status; film and game release status; game type; game completion flags; H-Game all endings / all CG; TV Show, Manga, Book regions; book type; comic type; serialization status; game copy storefront, ownership, format, acquisition, currency; franchise type tokens (R1); main / side story (本傳 / 外傳); movie type; completion level; achievements; broadcast and watch days; music statuses; plan-next kind and scope
- Lists are per type: each type uses the list its own form offers (Watch When Airs on a movie is off its list)
- Tracker saves (list save PUT /api/me/list; catalogue PATCH): each field it carries checked as on Modify (fixed choices, dates, counts), every type; a field it does not carry not re-checked

## Values arriving by Pull

- Content rating: unknown value → unrestricted, the row named in Pull's details; the database refuses anything outside normal / borderline / unrestricted
- Other fields: Pull stores each value as it arrives, on its list or not; old (legacy) values still translated; a value dropped only where the database refuses it (not a number in a number column, …); never refuses a row
- A value not on its list is listed by the check "Values not on their list"

## Check: values not on their list

- Lists every fixed-choice value not on its list, on every field above, checked on Add / Modify or not: media entry or record, field, value, the list it belongs to
- Per row: every list above is fixed in code → fix the media entry's data
- Tags left out: Sync widens their option's types (below)
- Read-only, changes nothing; its own Control Center button and Calculate & Review (D2)

## Adding options and aliases

- Option: one request per value; same value in the category refused; common option gets its category's fixed scopes
- Alias: "Save Aliases" replaces the option's whole alias list

## Moving a tag value to another category

- The value and every media entry tagged with it move; within a group only: Genre Main / Genre Sub / Label, Game Genre / Game Theme / Label, H Game Genre / H Game Theme, H Genre Plot / Appearance / Relation
- Target already has the value: the two merge
- A Label value on games and mainstream types: only the target's side moves; the rest keep it in Label
- NSFW, 輕微色情, 擦邊肉番: never move (they decide who can see the media entry)

## Tag scopes (Calculate's Sync)

- A tag value used on an entry, already limited to some types but not to this entry's type → this type added; only adds; a value limited to no type left as it is
- The media entry keeps its value and the option follows, as a new value from an external source (a genre Tenrai Fill brings) creates its option
