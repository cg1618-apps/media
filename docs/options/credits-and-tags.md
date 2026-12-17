# Credit roles and tag fields (`app/utils/credit_roles.py`)

Last verified: 2026-12-16

`CREDIT_ROLES` is the vocabulary of `media_credit.role`, and it is also the
vocabulary of `person_role.role` - one list, not two.

| Key | Label | Target | Media types |
|---|---|---|---|
| `studio` | Studio | studio | anime, anime-movie, game, h-game, hentai |
| `publisher` | Publisher | publisher | anime, anime-movie, manga, book, comic, game |
| `director` | Director | person | anime, anime-movie, movie, game, hentai |
| `producer` | Producer | person | anime |
| `composer` | Music / Composer | person | anime, game |
| `author` | Author | person | manga, book, comic, h-comic, hentai |
| `illustrator` | Illustrator | person | manga, book, comic, h-comic |
| `club` | Club | person | h-comic |
| `seiyuu` | Seiyuu 聲優 | person | anime, anime-movie, hentai, game |
| `cosplayer` | Cosplayer | person | none |

`PERSON_ROLES` (derived, served as `/api/constants` `person_role`): `director`,
`producer`, `composer`, `author`, `illustrator`, `club`, `seiyuu`,
`cosplayer` -
`CREDIT_ROLES` filtered to `target == "person"`, which excludes both company
keys. `club` is the circle an h-comic comes out of: a person row, so artists
can belong to it through `person_membership`; its only scope is the gated
h-comic type. `cosplayer` is credited on no media type: it is held only
unscoped (`person_role.scope` NULL), offered in no entry form or sheet column,
and hidden from nobody.

**`target` is a three-value axis**: `"person"`, `"studio"` or `"publisher"`,
the last pointing at the `publisher` table (see
[data-model/companies.md](../data-model/companies.md#publisher)) rather than at a `system_option`
vocabulary. Every reader dispatches on all three explicitly - a two-way branch
whose `else` means "person" mints a `Person` row for a publisher credit.

**A game's developer *is* its studio.** `studio` covers `game` rather
than a separate `developer` role: one company that made the work is the same fact
the anime role records, and a separate key would split one studio's anime and
game credits across two vocabularies. `director` and `composer` cover `game`
the same way. `publisher` covers all six types that credit one (anime,
anime-movie, manga, book, comic, game) for the same reason - see below.

**There is no `publisher_tw` or `comic_publisher` vocabulary.** A publisher is
an entity with a page, not a tag: every such value is a `publisher` credit on
`media_credit`. The comic vocabularies (`comic_imprint`,
`comic_continuity`, `comic_era`, `comic_event`) stay tag fields, because an
imprint is arguably a sub-entity of a publisher and the flat `publisher` table
cannot express that.

**One role, six reader-facing words.** `credit_label("publisher", media_type)`
returns 台灣代理商 on anime and anime-movie, 台灣出版社 on manga and book,
出版商 on comic (a comic's publisher is Marvel - the work's *original*
publisher, not a TW licensor) and 發行商 on game. All six types have an
override, so the role's own `"Publisher"` label is never rendered; it survives
only for admin tooling holding no media type. "Publisher / Distributor" names
the concept in code and never reaches a reader.

**Publishers are scoped, and studios are not.** `publisher_scope`
(see [data-model/companies.md](../data-model/companies.md#publisher_scope)) is `person_role`'s idea
without the `role` column: zero rows means offered *nowhere*, and
`resolve_publisher(db, name, scope=)` adds scope rows additively on write. It
exists because a distributor list that offers 木棉花 on a game is wrong in a
way a studio list is not. `system_option_scope`'s opposite rule (zero rows =
everywhere) is what makes the two tables read differently.

`seiyuu` is the one row whose credits are **not** stored in `media_credit`:
`CreditRole` carries a `credited_via` field, `"media_credit"` for every
other role and `"character_casting"` for `seiyuu`, and `credit_roles_for(media_type)`
filters to `credited_via == "media_credit"` so `/api/credits` and the sheet
link-column builder never go looking for seiyuu rows there. A seiyuu still
gets a `person_role` row (so they appear in dropdowns and under the person library's 聲優 type
before their first casting exists), but their actual work is
read through `/api/casting`, keyed off `character_casting` and its
`character_casting_voice` rows - see
[systems/credits-and-tags.md](../systems/credits-and-tags.md).

The reader-facing word is **derived, not stored**:
`credit_label(role, media_type)` reads 原作 / Author / Writer for `author` on
manga / book / comic and 作畫 / Illustrator / Artist / 繪師 for `illustrator`
on manga / book / comic / h-comic. One vocabulary, several words.

**Person scope is not option scope.** A person is offered in the union of
their `person_role` rows' media-type scopes; there is no "offered everywhere"
state, and a role held with a NULL scope is offered in no dropdown at all. A `system_option` with **zero**
`system_option_scope` rows, by contrast, IS offered everywhere. The asymmetry
is deliberate, not an oversight to tidy up: person credits are auto-scoped on
write, so an "everywhere" state would let the first credit silently narrow the
person, the way giving an unscoped "Disney+" a `tv-show` row because one TV
show used it would hide it from the Cartoon dropdown. An option value gains
scope rows from its uses only once it already carries one (below), so its
"everywhere" state is safe. `legal_scopes(role)` says
which media types a role may be scoped to - the types credited with it, then
its `extra_scopes`; `GET /api/person/role-scopes` serves the map to the admin
form. An extra scope files a person under a type whose entries carry no such
credit field: `director` adds `tv-show` and `cartoon`, and `producer` and
`composer` add `anime-movie`, `movie`, `tv-show` and `cartoon`. It gives no
entry form a field and no sheet tab a column; it only decides which dropdowns
would offer the person once such a field exists.

`TAG_FIELDS` is the vocabulary of `media_tag.field`; each field reads one
Tier 2 category:

| Key | Label | Tier 2 category | Media types |
|---|---|---|---|
| `genre_main` | Genre Main | `Genre Main` | anime, anime-movie, movie, tv-show, cartoon, manga, book, comic |
| `genre_sub` | Genre Sub | `Genre Sub` | anime, anime-movie, movie, tv-show, cartoon, manga, book, comic |
| `label` | Label | `Label` | anime, anime-movie, movie, tv-show, cartoon, manga, book, comic, game |
| `original_source` | Original Source (labelled Exclusive Source on movie) | `Platform` | tv-show, cartoon, movie, h-comic |
| `exclusive_source` | Exclusive Source | `Platform` | anime, anime-movie |
| `serialization_platform` | Serialization Platform | `Serialization Platform` | manga, book |
| `comic_imprint` | Imprint | `Comic Imprint` | comic |
| `comic_continuity` | Continuity | `Comic Continuity` | comic |
| `comic_era` | Era | `Comic Era` | comic |
| `comic_event` | Events | `Comic Event` | comic |
| `game_genre` | Genre | `Game Genre` | game |
| `game_theme` | Theme | `Game Theme` | game |
| `game_mode` | Mode | `Game Mode` | game |
| `combat_mode` | Combat Mode | `Combat Mode` | game |
| `exclusive_platform` | Exclusive Source | `Exclusive Platform` | game |
| `game_platform` | Platform | `Game Platform` | game |
| `h_game_genre` | Genre | `H Game Genre` | h-game |
| `h_game_theme` | Theme | `H Game Theme` | h-game |
| `h_genre_plot` | Genre Plot | `H Genre Plot` | h-comic, h-game, hentai |
| `h_genre_appearance` | Genre Appearance | `H Genre Appearance` | h-comic, h-game, hentai |
| `h_genre_relation` | Genre Relation | `H Genre Relation` | h-comic, h-game, hentai |

Three `Label` values are the tags of content labels - NSFW (`nsfw`),
輕微色情 (`ecchi`) and 擦邊肉番 (`erotica`) - and are kept in step with the
label on each entry, so editing one changes who can see the entry. They are
scoped to all nine `label` types. See
[systems/credits-and-tags.md](../systems/credits-and-tags.md).

The three H genre fields are shared by the gated types - one vocabulary per
axis, not one per type - and serve gated types alone, so their **category
itself is a connection**: every value in `H Genre Plot`, `H Genre Appearance`
or `H Genre Relation` is hidden from a session that can see none of those
types, whatever scope rows it has - an unscoped, unused value
included ([authorization/shared-and-gated.md](../authorization/shared-and-gated.md#shared-records)). They have no
`LEGACY_SHEET_COLUMN` header; h-comic and hentai credits and tags all surface under
their own keys.

**Gated and ungated vocabularies are separate.** No tag field's category
serves a gated type and an ungated one at once, with the one deliberate
exception of `Platform` (below), so a gated entry never shares a genre or
theme value, its usage count or its picker with an ungated one. h-game's genre and theme are therefore their own
fields, `h_game_genre` and `h_game_theme`, reading the gated categories
`H Game Genre` and `H Game Theme`, while `game_genre` and `game_theme` read
`Game Genre` and `Game Theme` and serve game alone. The two H Game categories
serve h-game alone, so they too are a connection of every value in them: a
value is hidden from a session that cannot see h-game whatever its scopes or
uses, and both categories are left out of `/api/constants` for such a session
(`gated_tag_categories` and `hidden_option_categories` in
`app/services/rbac/gated_types.py`, both derived from `TAG_FIELDS`, so
nothing else declares the two as gated). They carry **no aliases**: a gated
type's vocabulary is hand-entered, so IGDB fills neither field on an h-game
and no source value ever creates or tags one of their values (the alias axis
under [Tier 2](system-options.md#tier-2-system-options); neither is in `ALIAS_CATEGORIES`).
DLsite, the h-game's other source, writes no genre either. A fresh database starts both empty - nothing seeds
them, as nothing seeds the three H Genre categories. Their sheet header and
API attribute are their keys, `h_game_genre` and `h_game_theme`; Pull also
reads an older H-Game tab's `game_genre` and `game_theme` columns into them
(`OLDER_SHEET_HEADERS`), so such a sheet restores its genres into the H
categories
([google-sheets.md](../external-sources/google-sheets.md)).

`Platform` is the exception that keeps the ordinary rule. It serves h-comic's
`original_source` beside ungated types' fields and access rows, so its
category is not a connection: a value is hidden only through its uses and its
gated scopes.

The five game fields mirror IGDB's own four fields plus one that is not an
IGDB field: genre, theme, mode and platform carry `system_option_alias` rows
against source `igdb`, while combat mode (PvE / PvP) is hand-entered and
alias-free. All five serve game alone. None of the five has a `LEGACY_SHEET_COLUMN` entry - **`LEGACY_SHEET_COLUMN`
has no `game` rows at all**, so every game credit and tag surfaces under its
own key, in the API and in the sheet alike.

`CHARACTER_TAG_FIELDS` is the vocabulary of `character_tag.field`: a
character's two tag lists, each reading one Tier 2 category.

| Key | Label | Tier 2 category |
|---|---|---|
| `appearance` | Appearance | `Character Appearance` |
| `trait` | Trait | `Character Trait` |

They are deliberately not `TagField`s. `TAG_FIELDS` is keyed by entry media
types, and `gated_tag_categories`, `extract_system_options` and the entry
tabs' sheet columns all walk it; a character belongs to no media type, so
each of these is one vocabulary for every character - never gated, never
scoped. The key is also the character's API attribute and its Character-tab
sheet header. See [systems/credits-and-tags/characters.md](../systems/credits-and-tags/characters.md#character-tags).

`original_source` and `exclusive_source` both read `Platform`, the
vocabulary that also serves `media_source` access rows, and
`serialization_platform` is a shared `TagField` over `manga` and `book`. See
[data-model/books-and-comics.md](../data-model/books-and-comics.md#manga) and
[data-model/credits-tags-sources.md](../data-model/credits-tags-sources.md#media_source). The response attribute for
`original_source` is not always its own key: on `tv-show` and `cartoon` it is
the sheet header `source_official` (`LEGACY_SHEET_COLUMN`), while `movie`
surfaces it as `original_source` — see the response-attribute note in
[data-model/virtual-fields.md](../data-model/virtual-fields.md#virtual-fields-on-media-entries).

`TAG_CATEGORIES` (served as `/api/constants` `tag_categories`): `Genre Main`,
`Genre Sub`, `Label`, `Game Genre`, `Game Theme`, `H Game Genre`,
`H Game Theme`, `H Genre Plot`, `H Genre Appearance`, `H Genre Relation`,
`Character Appearance`, `Character Trait` and `H-Comic Highlight Label` — the subset of the categories below that the admin Add /
Modify / Delete pages offer under their **Tags** sub-tab instead of
**Options**. The split is navigation only: every sub-tab is the same form
over the same `system_option` rows, and nothing in the data or the API marks
a category as a tag. The list is written out, not derived — what puts a
category here is that its values read as tags *on* the work or the character
they are attached to, while `Platform` and the Comic vocabularies name an
outside party and `Game Mode`, `Combat Mode`, `Game Platform` and `Exclusive
Platform` say how or where a game is played. A new category is therefore not
automatically a tag. The two H Game and the three H Genre categories are
withheld from `tag_categories` as from `option_categories` for a session that
can see none of the types they serve - h-game alone for the H Game two. The
Tags sub-tab's picker reads its categories under five headings - **Tags**,
**Game**, **H Game**, **H Genre** and **Character** - the `TIER2_GROUPS` they
belong to.

`COMMON_OPTION_CATEGORIES` (`app/utils/credit_roles.py`, served as
`/api/constants` `common_option_categories`): the **common options**, which
the same three admin pages offer under a third sub-tab, **Common Options**,
rather than under Options. A common option is a suggestion-only vocabulary:
its values are added on the Add page and edited on the Modify page, and
nothing creates one from what was typed into the field it suggests for - the
field stores its text as typed whether or not the list holds it. That is what
separates it from a tag category, whose typed values are created on save. It
is every category the note registry suggests from (`NOTE_OPTION_CATEGORIES`,
below) plus `Guide Source`, `Needs Work Note` and `Country`, and the sub-tab's picker groups them:

| Group | Categories |
|---|---|
| Note Suggestion | `Easter Egg Group` - what 彩蛋 Easter Eggs' Group suggests (its `kind_category`); `Weapon & Gear Type`, `Item Type`, `Collectible Type`, `Character Group`, `Enemy Tier`, `Side Quest Type`, `Geography Group` - what a game guide note field's `option_category` names (`NOTE_SUGGESTION_CATEGORIES` in `app/utils/note_sections.py`) |
| Music | `Song Type`, `Song Source` - named by a music section's `kind_category` and `link_text_category` |
| Guides and Notes | `Guide Source` - the names a game's and an h-game's Guides and Notes rows suggest |
| Needs Work | `Needs Work Note` - the 待補充 note's common values |
| Studio & Publisher | `Country` - the common countries of a studio and of a publisher |

The grouping is presentation (`TIER2_GROUPS` in
`frontend/src/lib/optionsPageGroups.js`, the same groups the /options page
reads); the set is the server's. Derived from the registry, so a section
that names a new category is a common option with no second edit. See
[systems/notes/values.md](../systems/notes/values.md#suggestion-categories).
