# R3. Data completeness

## Tiers

1. Complete
2. Sufficient
3. Temporarily complete
4. Minimum
5. Incomplete

- Temporarily complete: Manga, Book and Comic only, while the Serialization Status is on-going (the 連載中 family, 停更, 可能更多, 未出); the other types have no such tier (it would equal Complete), so their tables leave the column out
- Temporarily complete and Sufficient are not steps of one another: each needs fields the other doesn't; an entry meeting both shows Temporarily complete; a finished series goes from Sufficient to Complete
- The tier is always computed, never set by hand
- A media entry's date short of a day (year only, or year and month) counts as not filled, for every tier and the Data Completeness list, on every media entry date field; studio and publisher founded / defunct, book unit and game copy acquired dates unchanged; a partial date may take the Does not exist mark ("No day": no fuller date exists) and then counts as filled; the input stays, a complete date clears the mark

## Fields each tier needs

- ✓ = the field must be filled (or marked Does not exist) for the entry to reach that tier
- A field shown only on some entries (JP / KR region, DLC, a book type): needed only where shown
- A field no tier needs is not listed; personal data, notes, Restricted Sources left out

## Does not exist mark

- Marks a blank field that has no value and never will (e.g. no MAL page); counts as filled for every tier
- Set by hand only; typing a value or clicking the mark clears it; Fill and Replace never count a marked field as empty and never write into it (D4)
- Edit form: a mark button beside each field in the type's table; fields not in the table get none. A marked field shows its mark, greyed, in place of the input (e.g. "MAL Link — does not exist"). The form shows the tier the entry would reach on Save.
- If the buttons make the form too busy once built: hidden by default behind a toggle that shows them all, or another layout; decided after implementation
- Control Center: Data Completeness shows every media entry by its tier, each row with its missing fields and the same mark buttons, to mark without opening each edit page (D2)
- Storage: one field-marks value per entry holding only the marked fields (e.g. `{"mal_link": "does_not_exist"}`); Backup and Pull carry it as one extra column in each type's tab
- No "Not out yet" mark: Temporarily complete's own column already leaves out what is not out yet (End Date, chapter / volume / issue totals)

## Fields for Anime

| Field | Complete | Sufficient | Minimum |
| --- | --- | --- | --- |
| Name CN | ✓ | ✓ | ✓ |
| Name EN | ✓ | ✓ |  |
| Name JP | ✓ | ✓ |  |
| Franchise | ✓ | ✓ | ✓ |
| Main / Spinoff | ✓ | ✓ | ✓ |
| Remake | ✓ | ✓ | ✓ |
| Season / Part (not for airing type Movie) | ✓ | ✓ | ✓ |
| Airing Type | ✓ | ✓ | ✓ |
| Airing Status | ✓ | ✓ | ✓ |
| Runtime | ✓ |  |  |
| MAL Rating | ✓ | ✓ |  |
| MAL Rank | ✓ | ✓ |  |
| AniList Rating | ✓ |  |  |
| AniList Rank | ✓ |  |  |
| AniList Popularity Rank | ✓ |  |  |
| Release Season | ✓ | ✓ | ✓ |
| Release Date JP | ✓ | ✓ | ✓ |
| Release Date TW | ✓ |  |  |
| EP Total | ✓ | ✓ | ✓ |
| EP Previous (computed) | ✓ |  |  |
| Studio | ✓ | ✓ | ✓ |
| Distributor TW | ✓ | ✓ |  |
| Director | ✓ | ✓ |  |
| Producer | ✓ |  |  |
| Music / Composer | ✓ |  |  |
| Genre Main | ✓ | ✓ |  |
| Genre Sub | ✓ | ✓ |  |
| Cast | ✓ |  |  |
| Cover Image | ✓ | ✓ |  |
| Main Sources | ✓ | ✓ |  |
| Reference Sources | ✓ |  |  |
| MAL Link | ✓ | ✓ | ✓ |

## Fields for Anime Movie

| Field | Complete | Sufficient | Minimum |
| --- | --- | --- | --- |
| Name CN | ✓ | ✓ | ✓ |
| Name EN | ✓ | ✓ |  |
| Name JP | ✓ | ✓ |  |
| Franchise | ✓ | ✓ | ✓ |
| Release Status | ✓ | ✓ | ✓ |
| Release Type | ✓ | ✓ | ✓ |
| Runtime | ✓ | ✓ |  |
| MAL Rating | ✓ | ✓ |  |
| MAL Rank | ✓ | ✓ |  |
| AniList Rating | ✓ |  |  |
| AniList Rank | ✓ |  |  |
| AniList Popularity Rank | ✓ |  |  |
| Release Date JP | ✓ | ✓ | ✓ |
| Release Date TW | ✓ |  |  |
| Studio | ✓ | ✓ | ✓ |
| Distributor TW | ✓ | ✓ |  |
| Director | ✓ | ✓ |  |
| Genre Main | ✓ | ✓ |  |
| Genre Sub | ✓ | ✓ |  |
| Cast | ✓ |  |  |
| Cover Image | ✓ | ✓ |  |
| Main Sources | ✓ | ✓ |  |
| Reference Sources | ✓ |  |  |
| MAL Link | ✓ | ✓ | ✓ |

## Fields for Movie

| Field | Complete | Sufficient | Minimum |
| --- | --- | --- | --- |
| Name CN | ✓ | ✓ | ✓ |
| Name EN | ✓ | ✓ |  |
| Franchise | ✓ | ✓ | ✓ |
| Main / Spinoff | ✓ | ✓ | ✓ |
| Movie Type | ✓ | ✓ | ✓ |
| Release Status | ✓ | ✓ | ✓ |
| Runtime | ✓ | ✓ |  |
| IMDb Rating | ✓ | ✓ |  |
| Release Date TW | ✓ | ✓ | ✓ |
| Release Date USA | ✓ |  |  |
| Director | ✓ | ✓ | ✓ |
| Genre Main | ✓ | ✓ |  |
| Genre Sub | ✓ | ✓ |  |
| Cover Image | ✓ | ✓ |  |
| Exclusive Source | ✓ |  |  |
| Main Sources | ✓ | ✓ |  |
| Reference Sources | ✓ |  |  |
| IMDb Link | ✓ | ✓ | ✓ |

## Fields for TV Show

| Field | Complete | Sufficient | Minimum |
| --- | --- | --- | --- |
| Name CN | ✓ | ✓ | ✓ |
| Name EN | ✓ | ✓ |  |
| Franchise | ✓ | ✓ | ✓ |
| Main / Spinoff | ✓ | ✓ | ✓ |
| Season | ✓ | ✓ | ✓ |
| Region | ✓ | ✓ | ✓ |
| Airing Type | ✓ | ✓ | ✓ |
| Airing Status | ✓ | ✓ | ✓ |
| Runtime | ✓ |  |  |
| IMDb Rating | ✓ | ✓ |  |
| IMDb Show Rating | ✓ | ✓ |  |
| Release Date | ✓ | ✓ | ✓ |
| Total Episodes | ✓ | ✓ | ✓ |
| Genre Main | ✓ | ✓ |  |
| Genre Sub | ✓ | ✓ |  |
| Cover Image | ✓ | ✓ |  |
| Original Source | ✓ |  |  |
| Main Sources | ✓ | ✓ |  |
| Reference Sources | ✓ |  |  |
| IMDb Link | ✓ | ✓ | ✓ |

## Fields for Cartoon

| Field | Complete | Sufficient | Minimum |
| --- | --- | --- | --- |
| Name CN | ✓ | ✓ | ✓ |
| Name EN | ✓ | ✓ |  |
| Franchise | ✓ | ✓ | ✓ |
| Main / Spinoff | ✓ | ✓ | ✓ |
| Season (not for airing type Movie) | ✓ | ✓ | ✓ |
| Airing Type | ✓ | ✓ | ✓ |
| Airing Status | ✓ | ✓ | ✓ |
| Runtime | ✓ |  |  |
| IMDb Rating | ✓ | ✓ |  |
| IMDb Show Rating | ✓ | ✓ |  |
| Release Date | ✓ | ✓ | ✓ |
| Total Episodes | ✓ | ✓ | ✓ |
| Genre Main | ✓ | ✓ |  |
| Genre Sub | ✓ | ✓ |  |
| Cover Image | ✓ | ✓ |  |
| Original Source | ✓ |  |  |
| Main Sources | ✓ | ✓ |  |
| Reference Sources | ✓ |  |  |
| IMDb Link | ✓ | ✓ | ✓ |

## Fields for Manga

| Field | Complete | Temporarily complete | Sufficient | Minimum |
| --- | --- | --- | --- | --- |
| Name CN | ✓ | ✓ | ✓ | ✓ |
| Name EN | ✓ | ✓ | ✓ |  |
| Name JP (only for region 日漫) | ✓ | ✓ | ✓ |  |
| Franchise | ✓ | ✓ | ✓ | ✓ |
| Serialization Status | ✓ | ✓ | ✓ | ✓ |
| Region | ✓ | ✓ | ✓ | ✓ |
| Main / Spinoff | ✓ | ✓ | ✓ | ✓ |
| MAL Rating | ✓ | ✓ | ✓ |  |
| MAL Rank | ✓ | ✓ | ✓ |  |
| AniList Rating | ✓ | ✓ |  |  |
| AniList Rank | ✓ | ✓ |  |  |
| AniList Popularity Rank | ✓ | ✓ |  |  |
| Release Date | ✓ | ✓ | ✓ | ✓ |
| End Date | ✓ |  |  |  |
| Ch Total | ✓ |  | ✓ | ✓ |
| Vol Total | ✓ |  | ✓ |  |
| Author (Plot) | ✓ | ✓ | ✓ |  |
| Author (Art) | ✓ | ✓ | ✓ |  |
| Publisher TW | ✓ | ✓ | ✓ |  |
| Genre Main | ✓ | ✓ | ✓ |  |
| Genre Sub | ✓ | ✓ | ✓ |  |
| Serialization Platform | ✓ | ✓ |  |  |
| Cast | ✓ | ✓ |  |  |
| Cover Image | ✓ | ✓ | ✓ |  |
| Main Sources | ✓ | ✓ | ✓ |  |
| Reference Sources | ✓ | ✓ |  |  |
| MAL Link | ✓ | ✓ | ✓ | ✓ |

## Fields for Book

| Field | Complete | Temporarily complete | Sufficient | Minimum |
| --- | --- | --- | --- | --- |
| Name CN | ✓ | ✓ | ✓ | ✓ |
| Name EN | ✓ | ✓ | ✓ |  |
| Name JP (only for region 日本) | ✓ | ✓ | ✓ |  |
| Franchise | ✓ | ✓ | ✓ | ✓ |
| Region | ✓ | ✓ | ✓ | ✓ |
| Type | ✓ | ✓ | ✓ | ✓ |
| Main / Spinoff | ✓ | ✓ | ✓ | ✓ |
| Serialization Status | ✓ | ✓ | ✓ | ✓ |
| Release Date JP | ✓ | ✓ | ✓ | ✓ |
| Release Date TW | ✓ | ✓ |  |  |
| End Date | ✓ |  |  |  |
| Ch Total (where the type has it) | ✓ |  |  |  |
| Arc Total (where the type has it) | ✓ |  |  |  |
| Total Volumes JP / KR (where the type has it) | ✓ |  | ✓ | ✓ |
| Vol Total TW (where the type has it) | ✓ |  |  |  |
| Author | ✓ | ✓ | ✓ |  |
| Illustrator | ✓ | ✓ | ✓ |  |
| Publisher TW | ✓ | ✓ | ✓ |  |
| Genre Main | ✓ | ✓ | ✓ |  |
| Genre Sub | ✓ | ✓ | ✓ |  |
| Serialization Platform | ✓ | ✓ |  |  |
| Cast | ✓ | ✓ |  |  |
| Units (volumes, arcs) | ✓ | ✓ |  |  |
| Cover Image | ✓ | ✓ | ✓ |  |
| Main Sources | ✓ | ✓ | ✓ |  |
| Reference Sources | ✓ | ✓ |  |  |
| MAL Link (for type that is 輕小說) | ✓ | ✓ | ✓ | ✓ |
| Open Library Link (for type that isn't 輕小說 or 網路小說) | ✓ | ✓ |  |  |

## Fields for Comic

| Field | Complete | Temporarily complete | Sufficient | Minimum |
| --- | --- | --- | --- | --- |
| Name CN | ✓ | ✓ | ✓ | ✓ |
| Name EN | ✓ | ✓ | ✓ |  |
| Franchise | ✓ | ✓ | ✓ | ✓ |
| Comic Type | ✓ | ✓ | ✓ | ✓ |
| Volume Label | ✓ | ✓ |  |  |
| Serialization Status | ✓ | ✓ | ✓ | ✓ |
| Read Order | ✓ | ✓ |  |  |
| Release Date | ✓ | ✓ | ✓ | ✓ |
| End Date | ✓ |  |  |  |
| Total Issues | ✓ |  | ✓ | ✓ |
| Writer | ✓ | ✓ | ✓ | ✓ |
| Artist | ✓ | ✓ | ✓ |  |
| Publisher | ✓ | ✓ | ✓ |  |
| Imprint | ✓ | ✓ |  |  |
| Continuity | ✓ | ✓ |  |  |
| Era | ✓ | ✓ |  |  |
| Genre Main | ✓ | ✓ |  |  |
| Genre Sub | ✓ | ✓ |  |  |
| Cover Image | ✓ | ✓ | ✓ |  |
| Main Sources | ✓ | ✓ | ✓ |  |
| Reference Sources | ✓ | ✓ |  |  |
| Comic Vine Link | ✓ | ✓ | ✓ | ✓ |

## Fields for Game

| Field | Complete | Sufficient | Minimum |
| --- | --- | --- | --- |
| Name CN | ✓ | ✓ | ✓ |
| Name EN | ✓ | ✓ |  |
| Franchise | ✓ | ✓ | ✓ |
| Main / Remake | ✓ | ✓ | ✓ |
| Game Type | ✓ | ✓ | ✓ |
| Base Game (for DLC, expansion, bundle) | ✓ | ✓ | ✓ |
| Release Status | ✓ | ✓ | ✓ |
| Metacritic | ✓ | ✓ |  |
| Metacritic User | ✓ | ✓ |  |
| HLTB Main | ✓ |  |  |
| HLTB Main + Extra | ✓ |  |  |
| HLTB Completionist | ✓ |  |  |
| MSRP US | ✓ |  |  |
| MSRP JP | ✓ |  |  |
| MSRP TW | ✓ |  |  |
| Release Date | ✓ | ✓ | ✓ |
| Achievements Total | ✓ |  |  |
| Developer | ✓ | ✓ |  |
| Publisher | ✓ |  |  |
| Director | ✓ |  |  |
| Composer | ✓ |  |  |
| Platform | ✓ | ✓ |  |
| Mode | ✓ | ✓ |  |
| Combat Mode | ✓ | ✓ |  |
| Genre | ✓ | ✓ |  |
| Theme | ✓ | ✓ |  |
| Cover Image | ✓ | ✓ |  |
| Reference Sources | ✓ |  |  |
| IGDB ID | ✓ | ✓ | ✓ |
| IGDB Link | ✓ | ✓ | ✓ |
| Steam Link | ✓ |  |  |

## Fields for H-Comic

| Field | Complete | Sufficient | Minimum |
| --- | --- | --- | --- |
| Name CN | ✓ | ✓ | ✓ |
| Name EN | ✓ |  |  |
| Name JP (JP) | ✓ | ✓ |  |
| Name KR (KR) | ✓ | ✓ |  |
| Franchise | ✓ | ✓ | ✓ |
| Region | ✓ | ✓ | ✓ |
| Serialization Status | ✓ | ✓ | ✓ |
| Originality (JP) | ✓ | ✓ |  |
| Animation Status (JP) | ✓ |  |  |
| Release Date | ✓ | ✓ |  |
| End Date | ✓ |  |  |
| Page Total (JP) | ✓ | ✓ |  |
| Chapter Total (KR) | ✓ | ✓ |  |
| Club | ✓ |  |  |
| 繪師 | ✓ |  |  |
| Author (KR) | ✓ |  |  |
| Genre Plot | ✓ | ✓ |  |
| Genre Appearance | ✓ | ✓ |  |
| Genre Relation | ✓ | ✓ |  |
| Official Source (KR) | ✓ | ✓ | ✓ |
| Content Labels (locked on) | ✓ | ✓ | ✓ |
| Cast | ✓ |  |  |
| Cover Image | ✓ | ✓ |  |
| Main Sources | ✓ | ✓ |  |
| Reference Sources | ✓ |  |  |

## Fields for H-Game

| Field | Complete | Sufficient | Minimum |
| --- | --- | --- | --- |
| Name CN | ✓ | ✓ | ✓ |
| Name EN | ✓ | ✓ |  |
| Name JP | ✓ | ✓ |  |
| Franchise | ✓ | ✓ | ✓ |
| Main / Remake | ✓ | ✓ | ✓ |
| Game Type | ✓ | ✓ | ✓ |
| Base Game (DLC, expansion, bundle) | ✓ | ✓ | ✓ |
| Release Status | ✓ | ✓ | ✓ |
| Play Style | ✓ |  |  |
| Series Number | ✓ | ✓ |  |
| Language | ✓ | ✓ |  |
| Platform | ✓ | ✓ |  |
| HLTB Main | ✓ |  |  |
| HLTB Main + Extra | ✓ |  |  |
| HLTB Completionist | ✓ |  |  |
| Art Style | ✓ | ✓ |  |
| H 演出 Art Style | ✓ | ✓ |  |
| H 演出形式 | ✓ | ✓ |  |
| Dialogue Audio | ✓ |  |  |
| Sound Effect | ✓ |  |  |
| MSRP US | ✓ |  |  |
| MSRP JP | ✓ |  |  |
| MSRP TW | ✓ |  |  |
| Release Date | ✓ | ✓ |  |
| Achievements Total | ✓ |  |  |
| Developer | ✓ | ✓ |  |
| Genre | ✓ | ✓ |  |
| Theme | ✓ | ✓ |  |
| Genre Plot | ✓ | ✓ |  |
| Genre Appearance | ✓ | ✓ |  |
| Genre Relation | ✓ | ✓ |  |
| Content Labels (locked on) | ✓ | ✓ | ✓ |
| Cover Image | ✓ | ✓ |  |
| Reference Sources | ✓ |  |  |
| Steam Link | ✓ |  |  |
| DLsite Link JP | ✓ | ✓ | ✓ |
| DLsite Link TW | ✓ |  |  |

## Fields for Hentai

| Field | Complete | Sufficient | Minimum |
| --- | --- | --- | --- |
| Name CN | ✓ | ✓ | ✓ |
| Name EN | ✓ | ✓ |  |
| Name JP | ✓ | ✓ |  |
| Franchise | ✓ | ✓ | ✓ |
| Airing Status | ✓ | ✓ | ✓ |
| Source Material | ✓ | ✓ |  |
| Originality | ✓ | ✓ |  |
| Series Number | ✓ | ✓ | ✓ |
| Release Date | ✓ | ✓ | ✓ |
| Total Episodes | ✓ | ✓ | ✓ |
| Studio | ✓ | ✓ |  |
| Director | ✓ | ✓ |  |
| Author | ✓ |  |  |
| Genre Plot | ✓ | ✓ |  |
| Genre Appearance | ✓ | ✓ |  |
| Genre Relation | ✓ | ✓ |  |
| Content Labels (locked on) | ✓ | ✓ | ✓ |
| Cast | ✓ |  |  |
| Cover Image | ✓ | ✓ |  |
| Main Sources | ✓ | ✓ |  |
| Reference Sources | ✓ |  |  |
| MAL Link | ✓ | ✓ | ✓ |
