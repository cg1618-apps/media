# R5. Names shown

## Names required

- Media entry, all 12 types: at least one name required on every path — Add, Modify, Pull (row reported and skipped), any direct save
- Character, identity, person, studio, publisher: at least one name required on every save, a one-field save (PATCH) included; no page sends a name that way today (the detail page's one-field save carries only the rating and remark), so that check guards direct calls only
- Collection, franchise, series: at least one name required on every path — Add, Modify, Pull (row reported and skipped), any direct save (decided; today the server accepts one with no name)

## Which name a media entry shows

| Type | Detail page title | Stored search name | Library sorted by |
| --- | --- | --- | --- |
| Anime, Anime Movie, Manga, Book, Game | CN, EN, Alt, Roman, JP | CN, EN, Roman, JP, Alt | EN, Roman, CN, Alt, JP |
| Movie, TV Show, Cartoon | CN, EN, Alt | CN, EN, Alt | EN, CN, Alt |
| Comic | EN, CN, Alt | CN, EN, Alt | EN, CN, Alt |
| H-Comic | CN, EN, Alt, JP, KR | CN, EN, Alt, JP, KR | EN, CN, Alt, JP, KR |
| H-Game, Hentai | CN, EN, Alt, Roman, JP | CN, EN, Roman, JP, Alt | EN, Roman, CN, Alt, JP |

- Each cell = names in the order tried; the first filled one is used
- Movie, TV Show, Cartoon have no Roman or JP name
- Stored search name: one per entry, so one search covers all 12 types
- Title sorts: English name first; Latin before CJK whatever the browser language

## Which name a collection, franchise or series shows

- Collection, franchise, series pages: CN, EN, Alt, Roman, JP
- Series on cards and in pickers: CN, EN, Alt, else "Unknown Series"; series sorted by EN, CN, Alt
- Library franchise column: CN, EN, Roman, else "Unknown"
- Order with no name → "Untitled Order"; order section → "Untitled Section"

## Which name a person, studio, publisher or character shows

- Character, identity, person, studio, publisher: the name chosen as display name (EN / CN / JP / Alt) is shown when that name is filled
- Display left on Default → first filled of EN, CN, JP, Alt; a seiyuu (voice actor): CN, JP, EN, Alt
- Character or identity on Default with a CN name → display set to CN on every save; Calculate's Sync (P3) does it for every row
- Display set to EN / JP / Alt by hand → never changed; any value other than EN / CN / JP / Alt refused; blank = Default
- Alt name: comma-separated list; each piece matched on its own; shown whole

## Which name a cast row shows

- Cast row shows: name = credited name, else identity's, else character's

## Found while checking

1. **Name order differs by where the name is shown**: detail page, search name, library sort, series on cards and pickers, library franchise column each try names in a different order; Alt 3rd on the page, last in search; series on cards and pickers skip Roman and JP — rec: one order per type (the detail page's), shared by server and browser, sort included
2. **Comic shows EN first on the detail page only**: its search name leads with CN — rec: one order for Comic everywhere

Corrected from the inventory: the statistics franchise-name order was not found on dev (the library franchise column is the outlier).
