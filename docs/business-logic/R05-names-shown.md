# R5. Names shown

## Names required

- Group, media, entity entry — group: collection, franchise, series; media: the 12 types; entity: character, identity, person, studio, publisher — at least one name required on every path — Add, Modify, Pull (row reported and skipped), any direct save, a one-field save (PATCH) included; a save that would leave every name blank is refused (group entries: decided, today accepted)

## Which name a media entry shows

- Display order — detail page title, stored search name: CN, EN, Roman, Alt, JP, KR (decided)
- Sort order — library and every title sort: EN, Roman, CN, Alt, JP, KR (decided)
- Comic: sort order for display too (decided)
- First filled name is used; names a type lacks are skipped (Movie, TV Show, Cartoon, Comic: no Roman or JP; H-Comic: no Roman)
- Stored search name: one per media entry, so one search covers all 12 types
- Latin before CJK whatever the browser language
- Today each place tries its own order:

| Type | Detail page title | Stored search name | Library sorted by |
| --- | --- | --- | --- |
| Anime, Anime Movie, Manga, Book, Game | CN, EN, Alt, Roman, JP | CN, EN, Roman, JP, Alt | EN, Roman, CN, Alt, JP |
| Movie, TV Show, Cartoon | CN, EN, Alt | CN, EN, Alt | EN, CN, Alt |
| Comic | EN, CN, Alt | CN, EN, Alt | EN, CN, Alt |
| H-Comic | CN, EN, Alt, JP, KR | CN, EN, Alt, JP, KR | EN, CN, Alt, JP, KR |
| H-Game, Hentai | CN, EN, Alt, Roman, JP | CN, EN, Roman, JP, Alt | EN, Roman, CN, Alt, JP |

## Which name a collection, franchise or series shows

- Collection, franchise, series pages, series on cards and in pickers, library franchise column: display order; series sorted by sort order (decided)
- Today: pages CN, EN, Alt, Roman, JP; series on cards and in pickers CN, EN, Alt; series sorted by EN, CN, Alt; library franchise column CN, EN, Roman
- No name → "Unknown Series" (series on cards and in pickers) / "Unknown" (library franchise column)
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

Corrected from the inventory: the statistics franchise-name order was not found on dev (the library franchise column is the outlier).
