# Data completeness is computed on the server, apart from Fill, and the marks sit on each type's table

A media entry's data completeness tier and its Does not exist marks are
described in [business-rules.md](../../business-rules.md#5a-data-completeness-appservicesdomaincompletenesspy).
This file holds why the tier is computed and where the marks are stored.

## Why the tier is computed, never stored

- **A stored tier goes stale on every write.** Fields that decide it live in
  half a dozen places - the type's columns, `media`, `media_credit`,
  `media_tag`, `media_source`, `character_casting`, `book_unit`,
  `media_content_label` - and are written by the edit form, Fill, Replace,
  Pull, the cast editor and the sources editor. Keeping a stored tier right
  would mean recomputing it from every one of those writers, and the one that
  forgets is invisible.
- **Computing it is cheap enough.** One media entry is a handful of queries;
  the Control Center list batches one set of queries per type. Neither is on a
  hot path.

## Why the field tables are only on the server

- **One copy cannot disagree with itself.** The Modify form needs the tier on
  Save before it saves, which would be easiest with the tables in the bundle.
  Two copies of twelve tables, each with its conditions, would drift - the
  "Suspect any shape that reads as uniform" failure the platform's `CLAUDE.md`
  describes - so the form posts what it holds to
  `POST /api/completeness/<type>/<id>/preview` and shows the answer. The
  browser knows only how to read a key out of the form (`lib/completeness.js`).
- **Rejected: shipping the tables through `/api/constants`.** It keeps one
  source but still puts the evaluation, the conditions and the credit and
  source lookups in two languages.

## Why the marks sit on each type's own table

- **They travel with the columns they mark.** Backup writes each type's tab
  from its model's columns and Pull reads it back through the type's parser,
  so a `field_marks` column on the type's table is one more cell of the row
  it describes, with no tab and no link of its own.
- **Rejected: a column on `media`.** One column instead of twelve, but the
  `Media` tab would carry marks naming fields that are on another tab, and a
  partial Pull of one type's tab would restore its values without its marks.
- **Rejected: a row per mark in a table of its own.** It would add a tab, a
  restore-order dependency and a join, for a value that is never queried by
  field - only read whole with its media entry.

## Why Fill does not pick by the tier

- **Fill's question is a different one.** Fill asks what a source can still
  give a media entry; the tier asks what the media entry holds. The Complete
  tables include fields no source writes - Name CN, Distributor TW,
  Season / Part, Franchise, Producer, Main Sources - so selecting by the tier
  would queue nearly every linked media entry on every run, fetching nothing
  new, until each such field was filled or marked by hand.
- **So the two stay separate.** Fill keeps its own per-type missing-value
  checks (`has_missing_values_<type>`, `fill_eligible`), reads neither the
  tier nor the marks, and meets the tier only where it writes: a field it
  fills loses its mark.
- **Rejected: the Complete fields a type's sources can write, with marks
  counting as filled.** It would tie Fill's selection to a table kept for a
  different purpose, so a change to what Complete means would silently change
  what Fill fetches.

## Why a value clears a mark

A field holding a value and a mark at once has no single meaning: either the
value is wrong or the mark is. The writers that fill fields - the edit form's
PUT and PATCH, Fill, the bulk and single Replace - drop the mark of every field
they leave filled, so the pair never forms. Pull is the exception: it restores
the sheet verbatim, as it does every other column.
