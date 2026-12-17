# Control Center: the checks and runs

Last verified: 2026-12-16

What each run or check lists, skips and changes, its toasts and what is logged:
[D2](../../business-logic/D2-will-create-reviewable-results.md). The requests:
[api/checks.md](../../api/checks.md) and
[api/calculate.md](../../api/calculate.md). This page is what each pop-up
shows.

A gated type's rows are left out for a session that cannot see the type, by the
server, and several lists filter with `visibleByType` again, so a hidden row is
never ticked or posted. A franchise or series carrying a label the session's
mode hides is left out by the server. After an action that writes, the server's
`message` is the toast and the log reloads.

## The runs

### Remove Uncast Characters

Every character with no casting. Every row starts ticked and links to the
character's page in a new tab, with its identity count and a picture icon when
it has a portrait; unticking a row keeps that character.

**Remove Selected** asks to confirm - "Remove N uncast characters?", naming
every identity that goes with the ticked ones. With nothing uncast, the pop-up
just says so.

### Seasonal Rows No Anime Holds

`OrphanSeasonalRowsModal`, over
`GET /api/data-control/check/orphan-seasonal-rows`: every person's seasonal row
whose season no anime holds, with all four counts zero and no rating, as the
season and the username. Every row starts ticked; unticking one keeps it.
**Remove Selected** posts the ticked rows. With none, the pop-up says so. Not a
Calculate All step.

### Check & Download Covers

`CoverImageModal`, over
`GET /api/data-control/calculate/check-cover-image`:

- the count of media entries checked;
- the missing covers - each ticked or not, badged with the type the check sends
  (an anime's airing type, else the media entry's type) - with **Download
  Selected** and **Download All**;
- the stored images no row records, with **Set All Cover Image Fields**;
- the orphaned files, with **Delete All Orphaned Files**, which asks to confirm
  with the count first.

What each does is in
[external-sources/cover-images.md](../../external-sources/cover-images.md).

### Single-Entry Groups

`AloneGroupsModal`, over `GET /api/data-control/check/alone-groups`: three tabs,
Franchise, Series and Collection, each with its count. A franchise or series row
is the group (linked), its one media entry's type and that media entry (linked);
a collection row is the collection, "Franchise" and its one franchise. Franchise
lists only a franchise whose lone media entry is a Movie or Anime Movie.

**Reviewed – keep** POSTs `/check/alone-groups/{kind}/{system_id}/reviewed` and
drops the row; the group comes back by itself once its lone member is replaced.
A 409 (the group changed since the list loaded) is shown above the table.

### Media Entries Without a Known Total

`WithoutKnownTotalModal`, over
`GET /api/data-control/check/without-known-total`: two sections, Finished and
Not finished, each with its count, each row the media entry's name linking to
its Modify page in a new tab, its type label and its release status (`—` when
blank). With none, "Every media entry with a progress counter has a known
total."

### MAL Names Not Matched

`pages/admin/MalNamesNotMatched.jsx`, over
`GET /api/data-control/check/mal-names-not-matched`: two sections, None found
and Several found, each with its count. A row is MAL's name (linking to its MAL
page) with its MAL id, the media entry (linking to its Modify page) with its
type and role.

- **Create** posts `/{id}/create`.
- **Link**, beside each candidate the fetch found, or beside each studio or
  person a name search below the row finds, posts `/{id}/link` with that target.

Either way the row goes and a toast says the studio or person is credited on the
media entry (or was already); a refusal (409) is a yellow toast with the
server's reason. With none left, "Every name MAL gave was matched."

### Game Price Checks

`GamePriceChecksModal` holds two lists, over the installation owner's copies,
whoever pressed it. With no installation owner it says only "No installation
owner, so there are no copies to check."

- **Free Games With a List Price**: every game and h-game the owner holds a Free
  copy of whose list price is not 0 in all three regions. Each row starts
  ticked, links to the media entry in a new tab and shows the Free copies'
  storefronts and the US / JP / TW list price (`—` for a blank region). **Set
  Selected to 0**, in the footer while this list has rows, posts the ticked ones
  and closes the pop-up.
- **Bought Copies Without a List Price**: one row per bought copy whose game has
  no list price in any region, linked to the media entry, with its storefront,
  format and price paid. Every copy the game spend block on `/statistics` counts
  under Should spend as having no list price is on it, so filling those list
  prices in is what clears that note; it also lists h-game copies and bought
  copies with no price paid, which that block does not count.

### Not-Needed Note Sections With Rows

`pages/admin/NotNeededNoteSections.jsx`: each game and h-game section marked Not
needed that still holds rows, the media entry linked to its Modify page in a new
tab, with its type, the section's label and its row count.

**Clear mark** on a row sends that one section; the server re-checks it, and the
row goes either way, the toast yellow when it skipped. With none left, "Every
note section marked not needed is empty."

### Find Duplicates

`DuplicatesModal`, titled "Duplicate Check Results", over
`GET /api/data-control/check/duplicates`: clusters per tab (the key is
[R2](../../business-logic/R02-duplicates-and-uniqueness.md#what-counts-as-a-duplicate))
— franchise, series, collection, character, every media type, system options
(`[id] option_value` per member) and people & companies (`kind` and each
member's name).

Above each cluster, the key columns its members share; a blank franchise or
series shows as `—`, since media entries and series with no franchise are
compared with each other. A gated type the session cannot see has no tab. Read
only; a cluster is resolved on `/modify`, `/delete` or
[a merge](delete.md#merge-on-the-media-entry-and-group-tabs).

### Clean Orphans

`pages/admin/CleanOrphans.jsx` scans (`GET /api/data-control/clean/scan`, never
cached) each time it opens. There is no page or route of its own. An aborted
scan shows the server's message and lists nothing.

**The report**: the last successful Backup's time, any anomalies, then one
section per tab with candidates, each row with its name, type, `public_id` and
every count its deletion takes ("2 relations, 3 order steps, 1 cover file") and
what it unlinks ("detaches 2 quotes (they survive)"); a tier row shows how many
children survive it.

**Ticking**: nothing starts ticked. "Select all older than the last Backup"
skips rows created after it, each marked "Created after the last Backup -
probably yours, not garbage."; with no Backup ever it selects nothing.

**Delete N selected** asks to confirm with the count, then posts the ticked rows
to `/clean/apply`, lists each row the re-scan spared by name and tab with the
server's reason, and scans again, starting with nothing ticked. A delete refused
while a Pull or a Backup runs (409) is a yellow toast with the server's message:
nothing is deleted and the list stays as it was.

With no candidates, "Nothing to clean. Every local row is still named in the
sheet."

## The checks

Nothing in them writes, none writes a log row of its own, and each says so when
it finds nothing. None is a Calculate All step; Calculate & Review counts every
one. Routes are `GET /api/data-control/check/<route>`.

| Check | Route | Pop-up | With nothing to list |
| --- | --- | --- | --- |
| Media Entries and Series Without a Franchise | `without-franchise` | `WithoutFranchiseModal` | "Every media entry and series belongs to a franchise." |
| Franchises Without a Type | `franchises-without-type` | `FranchisesWithoutTypeModal` | "Every franchise has a type." |
| Empty Franchises and Series | `empty-groups` | `EmptyGroupsModal` | "Every franchise and series holds a media entry." |
| Progress Above Total | `progress-above-total` | `ProgressAboveTotalModal` | "No list row is above its total." |
| Book Totals and Unit Rows | `book-totals` | `BookTotalsModal` | "No book has more arc rows or chapters than its totals, or unit rows its type does not take." |
| Values Not on Their List | `values-not-on-list` | `ValuesNotOnListModal` | "Every value is on its list." |
| Companies on Games Without an IGDB Link | `companies-without-igdb-link` | `CompaniesWithoutIgdbModal` | "Every studio and publisher on an IGDB-linked game has an IGDB link." |
| Relations Breaking the Pair Rules | `relation-pair-rules` | `RelationPairRulesModal` | "Every pair holds one relation, and every DLC joins two games." |
| Order Steps Beyond Their Total | `order-steps-beyond-total` | `OrderStepsBeyondTotalModal` | "Every order step's range is within its media entry's total." |
| Sequels Not Linked | `sequels-not-linked` | `SequelsNotLinkedModal` | "Every neighbouring season pair is related." |

### The three structure checks

Their rows (`StructureRows`) link to the record's Modify page in a new tab. None
of the three is part of Find Duplicates, which compares media entries with no
franchise with each other but does not list them.

- **Media Entries and Series Without a Franchise**: a count line ("2 media
  entries without a franchise") and one row per media entry of any of the twelve
  types, its type label beside it, then a count line and one row per series.
  Saving one there requires a franchise, picked or typed, which is the fix.
- **Franchises Without a Type**: one row per untyped franchise.
- **Empty Franchises and Series**: franchises, then series, holding no media
  entry.

### Progress, totals and lists

- **Progress Above Total**: a count line ("2 list rows above their total") and
  one row per value above its total, linked to the media entry's detail page,
  with the account, the type and "Episodes watched 15 / 12".
- **Book Totals and Unit Rows**: one row per book whose unit rows do not fit its
  totals or its type, linked to its detail page, with "3 arc rows / arc total
  2", "30 chapters in arcs / chapter total 25" and/or "arc rows on a 輕小說" (the
  kinds held that the book type does not take).
- **Values Not on Their List**: a count line ("2 values not on their list") and
  one row per stored fixed-choice value its list does not offer - the media
  entry or record's name, linked to its Modify page when it has one, what holds
  it ("Media entry", "List row (owner)", "Game copy", ...), the field, the value
  and the list. Changing the value to one on its list there fixes it; leaving it
  as it is saves too
  ([options.md](../../options.md#fixed-choice-fields-refused-on-change)).
- **Order Steps Beyond Their Total**: a count line ("2 order steps") and one row
  per step, "order name · media entry name" linking to the order in a new tab,
  where the step's range is edited, above "episode 3–14 / total 12" (the unit,
  the range, `—` for an open end, and the media entry's total).

### Companies and relations

- **Companies on Games Without an IGDB Link**: a count line ("2 companies
  without an IGDB link") and one row per studio or publisher credited on an
  IGDB-linked Game or H-Game with no IGDB id of its own, marked Studio or
  Publisher, linked to its detail page, with the media entries it is credited on
  linked beneath.
- **Relations Breaking the Pair Rules**: "N pairs related more than once", each
  pair's relations as sentences ("A is the Sequel of B", both media entries
  linked), and "N DLCs with a media entry that is not a game", one sentence
  each.
- **Sequels Not Linked**: a count line ("2 neighbouring season pairs with no
  relation") and one row per pair - the franchise, linked to its page, with the
  media type, then the earlier and the later media entry, each linked to its
  detail page.

The two relation checks link and delete nothing - the fix is made on
`/relations`.
