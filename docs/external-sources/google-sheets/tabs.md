# The tab list

Last verified: 2026-12-30

| # | Tab name | Model | `media_type` key |
|---|---|---|---|
| 1 | `Users` | `User` |  |
| 2 | `System Options` | `SystemOption` |  |
| 3 | `System Option Scope` | `SystemOptionScope` |  |
| 4 | `System Option Usage` | `SystemOptionUsage` |  |
| 5 | `System Option Alias` | `SystemOptionAlias` |  |
| 6 | `Content Label` | `ContentLabel` |  |
| 7 | `Person` | `Person` |  |
| 8 | `Person Role` | `PersonRole` |  |
| 9 | `Person Membership` | `PersonMembership` |  |
| 10 | `Studio` | `Studio` |  |
| 11 | `Publisher` | `Publisher` |  |
| 12 | `Company Relation` | `CompanyRelation` |  |
| 13 | `Person Affiliation` | `PersonAffiliation` |  |
| 14 | `Publisher Scope` | `PublisherScope` |  |
| 15 | `Character` | `Character` |  |
| 16 | `Character Identity` | `CharacterIdentity` |  |
| 17 | `System Configs` | `SystemConfigs` |  |
| 18 | `Collection` | `Collection` |  |
| 19 | `Franchise` | `Franchise` |  |
| 20 | `Franchise Relation` | `FranchiseRelation` |  |
| 21 | `Series` | `Series` |  |
| 22 | `Series Relation` | `SeriesRelation` |  |
| 23 | `User Rating` | `UserRating` |  |
| 24 | `Media` | `Media` |  |
| 25 | `Anime` | `Anime` | `anime` |
| 26 | `Anime Movie` | `AnimeMovies` | `anime-movie` |
| 27 | `Movies` | `Movies` | `movie` |
| 28 | `TV Shows` | `TVShows` | `tv-show` |
| 29 | `Cartoons` | `Cartoon` | `cartoon` |
| 30 | `Manga` | `Manga` | `manga` |
| 31 | `Book` | `Book` | `book` |
| 32 | `Book Unit` | `BookUnit` |  |
| 33 | `User Book Unit Rating` | `UserBookUnitRating` |  |
| 34 | `Comic` | `Comic` | `comic` |
| 35 | `Game` | `Game` | `game` |
| 36 | `Game Copy` | `GameCopy` |  |
| 37 | `Game Choice Group` | `GameChoiceGroup` |  |
| 38 | `Game Choice Node` | `GameChoiceNode` |  |
| 39 | `Game Choice Edge` | `GameChoiceEdge` |  |
| 40 | `Game Choice Mark` | `GameChoiceMark` |  |
| 41 | `Game Note Section` | `GameNoteSection` |  |
| 42 | `H-Comic` | `HComic` | `h-comic` |
| 43 | `Hentai` | `Hentai` | `hentai` |
| 44 | `H-Game` | `HGame` | `h-game` |
| 45 | `User Media List` | `UserMediaList` |  |
| 46 | `User Highlight Group Order` | `UserHighlightGroupOrder` |  |
| 47 | `Order List` | `OrderList` |  |
| 48 | `Order Section` | `OrderSection` |  |
| 49 | `Order Item` | `OrderItem` |  |
| 50 | `Order Follow` | `OrderFollow` |  |
| 51 | `Order Follow Skip` | `OrderFollowSkip` |  |
| 52 | `Media Relation` | `MediaRelation` |  |
| 53 | `Plan Next` | `PlanNext` |  |
| 54 | `Quote` | `Quote` |  |
| 55 | `Character Casting` | `CharacterCasting` |  |
| 56 | `Character Casting Voice` | `CharacterCastingVoice` |  |
| 57 | `Meme` | `Meme` |  |
| 58 | `User Favorite` | `UserFavorite` |  |
| 59 | `Note` | `Note` |  |
| 60 | `Note Mark` | `NoteMark` |  |
| 61 | `Needs Work` | `NeedsWork` |  |
| 62 | `Resources` | `ResourceNode` |  |
| 63 | `Media Source` | `MediaSource` |  |
| 64 | `Source Value` | `SourceValue` | `media_id` is an entry id; `id` is minted per database |
| 65 | `Media Content Label` | `MediaContentLabel` |  |
| 66 | `Franchise Content Label` | `FranchiseContentLabel` |  |
| 67 | `Collection Content Label` | `CollectionContentLabel` |  |
| 68 | `Series Content Label` | `SeriesContentLabel` |  |
| 69 | `Seasonal` | `Seasonal` |  |

`Media` sits immediately before the twelve entry tabs: every entry table has a
composite FK `(system_id, media_type)` up to `media`, and each restored entry
row adopts the `media` row the Media tab has already restored, with its
`public_id`, cover and parent links, rather than minting a new one. Each of the twelve entry tabs drops its constant `media_type`
column and appends a derived, read-only `display_name` for the human reader;
Pull drops any header that is not a column of the model (`drop_non_columns`).

## Entry tabs: columns and older headers

**`Movies`** and **`Anime Movie`** carry `release_status`, in the film
vocabulary (`Not Released` / `Released` / `Canceled`), and `Anime Movie` also
`release_type`. A tab written before a film's `airing_status` became
`release_status` carries `airing_status` and no `release_status`:
`parse_movie_from_sheet` and `parse_anime_movie_from_sheet` read it into
`release_status`, mapping `Not Yet Aired` and `Rumored` to `Not Released` and
`Airing` and `Finished Airing` to `Released`, and Pull puts the derived key
back after its header filter, only when the sheet carries no `release_status`.
`RENAMED_HEADERS` in `pull.py` lists `airing_status` for both tabs, so
`unexpected_headers` does not report it. Such a tab has no `release_type`
column either, so a row it inserts is `Cinema` and a row it updates keeps the
type it had. On the airing types (`Anime`, `TV Shows`, `Cartoons`, `Hentai`)
a `Rumored` cell reads as `Not Yet Aired`, and on `User Media List` a movie's
or an anime movie's `Watch When Airs` reads as `Watch When Released`. Backup
writes the current headers from A1 and clears the columns past them, so the
next Backup leaves no old header on the sheet.

**`Book Unit`** carries each unit's `release_date_jp`, `release_date_tw` and
`cover_image_file`, and **`Manga`** its next volume's
`next_vol_release_date_jp` and `next_vol_release_date_tw`. The four dates are
written as text cells, as every release date is (`DATE_COLUMNS` in
`app/utils/release_date.py`), and read back through `release_date.normalize`.
A tab backed up before these columns existed has no such header: its parser
reads each missing cell as `null`, so the tab still restores, with those
values empty.

**A tab backed up before a column was renamed still restores.** `RENAMED_COLUMNS`
in `pull.py` names the old header and the columns its parser reads it into:

| Tab | Old header | Read into |
|---|---|---|
| Anime | `release_date` | both `release_date_jp` and `release_date_tw` |
| Anime | `original_or_remake` | the boolean `is_remake` (`Remake` is `true`, anything else `false`) |
| Cartoons | `length_ep_min` | `runtime_min` |
| Book | `novel_name_*` | `book_name_*` |
| Book | `release_date` | `release_date_jp` only: it was always the original's date, so `release_date_tw` starts empty |
| Book Unit | `novel_id` | `book_id` |

Pull keeps those values past its header filter only when the sheet carries none
of the new headers, so a current sheet is read exactly as written. Every old
header is in `RENAMED_HEADERS`, and the Book tab's dropped `read_order` is in
`RETIRED_HEADERS`, so `unexpected_headers` reports none of them.

**Headers and cells from before the Book type still restore.** Backup
writes only the current names and deletes every tab it does not write, so
Pull reads each tab under its current title and no other. A sheet's headers
and cells are still as old as its last Backup, so Pull maps two kinds of
older name onto the current ones before anything parses a row
(`app/services/pipelines/legacy_names.py`):

- **Headers**, through `RENAMED_COLUMNS` above.
- **Cell values** (`legacy_cell_values`). A row already in the current spelling
  comes back unchanged.

| Where | Old → current |
|---|---|
| the type, scope and owner columns of Media, User Media List, User Highlight Group Order, Plan Next, Character Casting, Character Casting Voice, Media Relation (both ends), Person Role, Publisher Scope, System Option Scope, Note and Meme | `novel` → `book` |
| Media and Book, cover path | `novel/` → `book/` |
| Book, `type` | `Light Novel` → `輕小說`, `Novel` → `小說`, `Web` → `網路小說`, `Other` → `其他` |
| Book, `region` (`BOOK_REGION_RENAMES`) | `Western` → `歐美`, `JP` → `日本`, `CN` → `中國`, `KR` → `韓國`, `TW` → `台灣` |
| Franchise, type token | `Novel` → `Book` (token-wise, never listed twice); a `type_covers` choice under `Novel` moves to `Book` unless one is already filed there |
| System Configs | `form_defaults:novel` and `random_picker_defaults:novel` → `...:book`, with the field names (`novel_name_*`, `release_date`) and `type` values inside renamed |
| Media Source, and the guide rows in `form_defaults:game` and `form_defaults:h-game` | a `main` guide row → an `other` one named by its `option_value` |

A TV Shows tab with no `airing_type` header leaves an existing show's value
as it is and gives a new one the column default, `TV`.

## Users

**`Users`** carries `id`, `username`, `is_installation_owner`, `status`, `open_request_limit`, `mode_ceiling`, `mode_default`, the four feature switches (`feature_quotes_memes`, `feature_favourites`, `feature_music_status`, `feature_mod_status`) and `role`.
An older sheet whose Users tab still has a `list_is_public` header Pulls
cleanly: `RETIRED_HEADERS` in `pull.py` names it, so `unexpected_headers` does
not report it among the run's `unresolved_refs` the way it reports a stale
header, and the value is not read.

Three columns are dropped:

- **`session_version`**, because it is this machine's revocation counter:
  carried across, it would sign people out on the other machine for nothing, or
  roll a counter back and revive a token revoked here.
- **`role_id`**, because `role.system_id` is minted per database by
  `ensure_rbac_seed`, so the role **name** travels instead and Pull resolves it
  locally. A role name this database does not know skips the row and lands in
  `unresolved_refs`, because `users.role_id` is NOT NULL with
  `ondelete="RESTRICT"` and one bad row must not cost every other account.
- **`hashed_password`**, because it is credential material for other people's
  accounts and a Backup writes the sheet outside this database's trust
  boundary. Pull stamps `UNUSABLE_PASSWORD_HASH` on an account it creates and
  **never** touches an existing account's hash.

The identity is `username` (UNIQUE), not `id`: the lifespan mints the `admin`
account on every machine, so the same person holds a different uuid here and
there.

The tab carries **`status`** for `active` and `disabled`, so a Pull does not
re-activate an account disabled on the other machine. Any other value, and a
sheet with no `status` column, sets nothing: an existing account keeps its own
status and a new one starts `active`, the column default. `pending` does not
travel - a registration is approved on the machine it arrived on - and Backup
writes no row at all for a pending account.

The tab also carries **`is_installation_owner`**, so the two machines agree
about whose collection this is. A restored `true` clears the flag from
whatever other local account held it first: `ix_one_installation_owner` is
unique across the whole table, and without the clearing step the tab would
raise at its commit and roll back **every** account. The row's own account
(by username) is not cleared, so a sheet naming the local owner leaves it the
owner. **An admin-role row is restored without the flag** - no admin account
is the owner - and the tab adds `Users: '<name>' is an admin account and
cannot be the installation owner; restored without the flag` to
`unresolved_refs`; the clearing step does not run for it, so the local holder
keeps its flag.

`parse_user_from_sheet` is an
explicit projection, so a column added to the User model does not travel until
it is named there. `open_request_limit` is named there; a blank cell is NULL
(no limit), and a sheet with no header for it leaves the local value alone.
The four feature switches are named there too: a blank cell is false, a
sheet with no header for one leaves the local value alone, and an account the
Pull creates gets false. A switch restored onto an account that is not `user`
or `super` is stored but opens nothing, because the feature gate asks the role
as well as the column ([authorization/permissions.md](../../authorization/permissions.md#per-account-feature-switches)).

## Not on the sheet

**Requests are not on the sheet.** `user_request` has no tab, so Backup and
Pull never touch it: the inbox lives on the box and in its own dumps, and a
Pull would otherwise overwrite it with a development machine's.

**OMDb's request counter is not on the sheet.** `external_api_usage` has no
tab, so Backup and Pull never touch it: it counts this database's own OMDb
requests per Taipei day, and a Pull would otherwise hand one machine another's
count ([tmdb-omdb.md](../tmdb-omdb.md#omdbs-daily-quota)). The `ratings_refreshed_at`
column on the Movies, TV Shows and Cartoons tabs does travel, so the bulk
Replace's oldest-first order survives a machine switch.

**The image library is not on the sheet, and neither is a person's gallery of
works.** `image` and `image_attachment` have no tab. An owner's single picture
still travels as a key - `photo_file`, `cover_image_file` and the rest are
columns on their own tabs - but the file behind it does not, so on the other
machine it is a reference with no bytes until the image is uploaded or
downloaded there. A gallery has no column on `person` at all, so nothing of it
travels: it lives on the machine that took the uploads (the box, in
production) and in its database dump and the nightly `static/library/` sync ([deployment-selfhost/backups-and-deploys.md](../../deployment-selfhost/backups-and-deploys.md#backups)).
