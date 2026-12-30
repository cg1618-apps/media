# Notes: the section registry

Last verified: 2026-12-30

## Section registry

`NOTE_SECTIONS` in `app/utils/note_sections.py`, in display order, is the registry; the sections one game defines for itself are not in it ([custom-sections.md](custom-sections.md)). Every section's key, label, shape, owners, card, kinds and statuses: [options/note-sections.md](../../options/note-sections.md). The structured sections' fields: [The 攻略 Guides field specs](highlights-and-guides.md#the-攻略-guides-field-specs).

The owner tuples derive from `media_resolver`, so a new media type joins them automatically:

| Tuple | Owners |
| --- | --- |
| `ALL_OWNERS` | all fifteen: the twelve media types and the three tiers |
| `ENTRY_OWNERS` | the twelve media types |
| `ENTITY_OWNERS` | studio, publisher, person, character, identity - on `remark`, `personal_notes` and `resources`, and no other section |
| `H_OWNERS` | the three gated types; what they keep is [The gated types' notes](highlights-and-guides.md#the-gated-types-notes) |
| `GAME_OWNERS` | game, h-game |

A section written for games names `GAME_OWNERS` rather than `("game",)`, so a future game section reaches h-game by default, and its per-owner overrides (介紹 in its own card, 解析 inside 評論) are built over it with `_for_game_owners`. The sections marked "game" alone are the ones an h-game leaves out.

### Locators and required content

A section not listed takes no locator. The two H highlight sections put theirs on a field instead (`chapter`, `route_scene`).

| Section | Placeholder | Required |
| --- | --- | --- |
| `episode_comments` | "Episode, e.g. ep 1" (manga: "Chapter, e.g. ch 1"; game: "Chapter / Part, e.g. Ch 3") | **yes** |
| `highlights` | "Episode(s), e.g. ep 6" | **yes** |
| `highlight_episodes` | "Episode(s), e.g. ep 3" (manga: "Chapter(s), e.g. ch 6") | **yes** |
| `highlight_moments` | "Chapter / Boss, e.g. Ch 3" | **yes** |
| `op_ed_changes`, `extended_episodes` | "Episode(s), e.g. ep 3" | **yes** |
| `cinematography`, `foreshadowing`, `symmetry`, `speculation`, `op`, `ed`, `insert_songs`, `ost` | "Episode(s), e.g. ep 3" | no |
| `easter_eggs` | "Episode(s), e.g. ep 3" (anime-movie, movie: "Scene, e.g. 1:02:30"; manga, book: "Chapter(s), e.g. ch 6"; comic: "Issue(s), e.g. #3"; game: "Chapter / Part, e.g. Ch 3") | no |
| `questions` | "Source, e.g. ep 3" | no |

Content is required on `episode_comments` and `questions` for every owner they have, and on `adaptation` for anime, anime-movie and book.

No section is a singleton. `music_status` holds one row per `kind` (`one_per_kind`).

### Registry helpers

`section_by_key`, `sections_for(owner_type)`, `label_for`, `kinds_for`, `locator_for`, `group_by_key`, `sections_by_scope`, plus the two derived key sets `PERSONAL_SECTIONS` and `CATALOG_SECTIONS`.

## Scope

Every section declares a **`scope`**, and the field has **no default** — a section that forgets it fails a test rather than inheriting one, because the wrong inheritance publishes one person's private notes or buries a shared one. Two values plus a null:

| Scope | Sections | Meaning |
| --- | --- | --- |
| `catalog` | 60 — `remark` among them, and the seventeen [mixed sections](values.md#mixed-sections) | One shared set of rows, read by everyone unfiltered |
| `personal` | 16 — `personal_notes`, `personal_reviews`, `episode_comments`, the six highlight sections `highlights`, `highlight_episodes`, `highlight_passages`, `highlight_moments`, `h_comic_highlights`, `h_game_highlights`, 下周目目標 `ng_goals`, `questions`, the four 待辦 buckets `todo_now`, `todo_next`, `todo_later`, `todo_maybe`, and `saves` | One set per user; a viewer sees their own rows and nobody else's |
| `None` | `quotes`, `memes` | The two `external` sections, backed by their own tables. Quotes and memes are **universal** — shared, unfiltered, no per-user copies — so scope does not apply |

The distinction lives in the registry rather than in the schema, so reclassifying a section is a registry edit plus a data reassignment, never an `ALTER TABLE`. `/api/notes/sections` serves `scope` on every entry (`NoteSectionOut.scope`), and the notes page decides from it who may write each section.

Who may write, and whose rows a read returns, follow from it: the router (`_authorize_write`, `_authorize_edit`) reads `section.scope` rather than carrying its own list. The full rules are in [authorization/writes-and-notes.md](../../authorization/writes-and-notes.md#note-scope). In short, a catalogue section is written under `manage.catalog` and read by everyone; a personal one is written under `self.personal_notes`, and read and edited by each row's author alone, the admin included.

A catalogue row may still carry [personal values](values.md#personal-values-on-catalogue-rows-note-marks), and seventeen catalogue sections also hold each account's own personal rows beside the catalogue's ([Mixed sections](values.md#mixed-sections)).
