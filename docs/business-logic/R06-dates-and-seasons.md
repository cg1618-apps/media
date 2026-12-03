# R6. Dates and seasons

## How release dates are stored, checked and sorted

- Stored as YYYY, YYYY-MM or YYYY-MM-DD; only as precise as known; shown as stored, no day made up
- Add / Modify refuse a date not on the calendar ("2024-13", "2023-02-30")
- Applies to every type's release and end dates, Manga next-volume dates, book unit dates, game copy acquired date
- Dates from external sources: full dates kept; "JUL 2001" → 2001-07; "2020.0" → 2020; blank → empty
- Sorting: missing month or day counts as the 1st; entries with no date last
- A media entry's date short of a day counts as not filled in every completeness check: tiers and the Data Completeness list (R3), Fill and the TMDB gates (P3); the "No day" mark counts it as filled (R3); studio and publisher founded / defunct, book unit and game copy acquired dates unchanged; Manga next-volume dates are in no completeness check (decided)
- Studio, publisher founded / defunct dates: only the YYYY / YYYY-MM / YYYY-MM-DD shape checked, by the database; a date not on the calendar accepted

## Which date represents an entry

| Type | Date that represents the entry |
| --- | --- |
| Anime, Anime Movie, Book | JP release date, else TW |
| Movie | TW release date, else USA |
| TV Show, Cartoon, Manga, Comic, Game | Its one release date |
| H-Comic, H-Game, Hentai | Its one release date |

- Anime Movie released as ONA: JP and TW dates kept equal on every save
    1. Only TW changed → copied to JP
    2. Else JP set or changed → copied to TW
    3. Else TW copied to JP
- Anime Movie released in cinemas: JP and TW dates independent

## When an entry counts as not released

| Type | Not released when |
| --- | --- |
| Anime, TV Show, Cartoon | Not Yet Aired |
| Anime Movie, Movie | Not Released |
| Manga, Book | 未出 |
| Comic | never by status |
| Game | Unreleased (Early Access counts as released) |
| H-Comic | never by status |
| Hentai | Not Yet Aired |
| H-Game | Unreleased (Early Access counts as released) |

- No status set: unreleased when the main release date is after today (Taipei); a partial date counts from the first day of its period; undated counts as released
- Read this way by orders (next step, Coming up)

## How an entry's season is filled in

- Anime season set from the JP release date's month: Jan–Mar WIN, Apr–Jun SPR, Jul–Sep SUM, Oct–Dec FAL
    - Only when no season is set yet, the JP date has a month, and the airing type is TV
    - Year-only date: season left as it is
- Other airing types (Movie, ONA, OVA, Special, …): season set by hand only, never by the system (decided)
- Season fill run by Calculate All; its logic detailed later (open)

## How an entry's season / part is filled in and sorted

- Season / part field filled from the title, only while empty: "Season N", "Part N", "Cour N" taken out, title-cased
    - Title read from: Anime → EN name, else Roman; TV Show, Cartoon → EN name only
- Decided: season / part from the names, run by Calculate All; TV and ONA anime, TV Show and Cartoon of type TV
    - Names read EN, then Roman, then CN; the first that matches is used
    - EN, Roman: "Season N", "Nst / Nnd / Nrd / Nth Season" ("2nd Season"; not "Second Season") → Season N; "Part N", "Cour N" → Part N
    - CN: 第N季 → Season N; 上半 → Part 1; 下半 → Part 2; 第N部分 → Part N; N as digits or Chinese numerals (一 → 1); no Chinese numeral conversion exists yet
    - Stored as "Season N", "Part N" or "Season N Part M"
- "Season 1" filled in for an entry that is its franchise's only season, only while the season / part field is empty: Anime (franchise's only TV anime), TV Show (franchise's only TV show), Cartoon (franchise's only TV cartoon). This feature is usually used for creating entry of a new franchise, meaning it should be the first season.
- Sorting inside a series by season / part: missing number counts as 1 ("Part 2" = Season 1 Part 2; empty = Season 1 Part 1); Cour ignored

## Seasonal rows

- Seasonal rows (Anime: each person's counts per season), Calculate's Sync (P3)
    1. Create every person's row for every "SEASON YEAR" any anime holds (season + JP year, any airing type)
    2. Recount each row from that person's own list, always overwritten; TV, ONA, Movie, Special anime only (not OVA; decided: every airing type)

    - Completed statuses → completed; Plan to Watch, Watch When Airs, Watch When Released → planned; Active / Passive Watching, Paused → watching; Temp Dropped, Dropped → dropped; Might, Won't → not counted
- Seasonal Rating: the row comes only from «Sync: Anime» (anime saves, Fill, Replace, Calculate)
- Seasonal counts: recalculated per person and season by Calculate [CC]

## Current season value

- Current season: admin-set, else the calendar's [FB]
- Pressing Set saves "\<CODE\> \<YEAR\>" (e.g. "WIN 2027")
- Decided: Control Center shows the current season with Next (sets the following season; FAL → WIN of the next year) and Set manually (pop-up with the season and year form) (P3)
- Server checks only that a value was sent; any string stored
- Read by everyone; the Plan page's future releases (P4) leaves out anime of earlier seasons

## Found while checking

1. **Studio, publisher founded / defunct not checked on save**: bad shape fails as a database error; "2024-13" stored — decided: same date check as release dates
2. **Two "not released" rules**: Future releases reads status only (no date fallback), orders read status then date — decided: Future releases gains the date fallback; details in P4
3. **Seasonal counters stale after a list change**: only Calculate, anime Fill, Replace, Autofill recount — decided: recount on the person's list change
4. **Seasonal rows from uncounted anime**: an OVA-only season gets rows that never count anything; rows of seasons no anime holds stay — decided: count every airing type (OVA included), so seasons and counts agree; a check removes a row whose season no anime holds, with zero counts and no rating; its own button for now (P3)
5. **Seasonal Rating refused until a sync**: the season row exists only after «Sync: Anime»; a new account or season cannot rate meanwhile — decided: create the row on first rating
6. **Current season: any string stored**, not logged — decided: refuse anything but WIN / SPR / SUM / FAL + a 4-digit year; log it

Corrected from the inventory: publisher dates are unchecked as well as studio; the season part comes from the Roman name only when the EN name is blank, not when EN has no match
