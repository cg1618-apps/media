# A date short of a day is not filled

A media entry's date holding only a year (`2020`) or a year and month
(`2020-05`) counts as not filled, for the completeness tier and for Fill's
selection alike. The owner decided it: a date is complete only to the day.
The behaviour is in [R03](../../business-logic/R03-data-completeness.md)
and [D4](../../business-logic/D4-autofill-fill-and-replace.md). This file keeps the reasoning behind the shape it took.

## One test, keyed by field name

`release_date.is_unfilled(field, value)` is the only test, and the tier
(`completeness.py`) and Fill's checks (`checking.py`) both call it. A date
field is recognised by its name (`MEDIA_DATE_FIELDS`, built from
`DATE_COLUMNS`), because every media table that has a `release_date`,
`release_date_jp`, `release_date_tw`, `release_date_usa` or `end_date` holds
a truncated ISO date in it. The studio's founded and defunct dates are left
out: a studio is not a media entry, and its Fill was not part of the
decision.

Rejected: a precision column, or a flag beside each date. The string already
says its precision by its length, which is why the format was chosen
([2026-08-28](2026-08-28-release-dates-as-truncated-iso-strings.md)).

## A fuller date replaces a shorter one only when they agree

Counting a partial date as missing makes Fill select the media entry, so
Fill must be able to write a fuller date, or it would select the same media
entry for nothing on every run. `release_date.fuller` lets a source's date
replace a stored one only when it is more precise and agrees on every part
already stored. Rejected:

- **Overwrite whenever the source is fuller.** A month typed by hand is
  often the Taiwanese release or a correction of the source; a disagreeing
  source must not erase it.
- **Never touch a stored date.** Then a partial date could only ever be
  completed by hand, and every such media entry would be selected by every
  Fill with no way to progress.

The copy of a JP date into a TW date (anime's TW from MAL, Open Library's TW
from JP) follows the same rule, since those rules already treat the JP date
as the TW field's source.

## Year-only sources do not select on a partial date

Comic Vine and Open Library give a year and never a day. Counting a year as
missing in their checks would fetch every year-only comic and book on every
run, and Comic Vine's hourly budget would be spent on requests that can never
change anything - the trap `COMIC_FIELDS_TO_FILL` already avoids for the
fields Comic Vine does not model. Their checks therefore count only a blank
date as missing. The tier still counts the year as not filled.

## A mark may stand on a partial date

The Does not exist mark is kept on a date short of a day, and then means
that no fuller date exists. Rejected: clearing the mark whenever the field
holds anything. A media entry whose day is genuinely unknowable would then
stay below Complete forever, unless the year were deleted to make room for a
mark - throwing away what is known. The marked date keeps its input on the
edit form, so the year or month stays visible and editable; a complete date
clears the mark as any value does.
