# A game's developer and publisher are typed, and created when new

A game's developer (a `studio` row) and publisher (a `publisher` row) are
credited the way an anime's studio is: the Game form takes a typed name, the
save matches it against every name of every company, and a name matching
none creates the company. The IGDB fill creates the companies it names too,
keyed by their IGDB id. A name several companies answer to is refused with a
422 that names the clash, on every type and route that resolves a typed name.

## Why

Picking only an existing company made every new game a two-tab job - add the
studio and publisher on their own tabs, then come back - and the IGDB fill
left a new game's credits empty until someone did that by hand. The defect
pick-only guarded against was a bare row minted from a spelling that differs
slightly from a company already on file. Two things now cover it instead:

- **IGDB keys a company by its IGDB id, not its spelling.** A company IGDB
  names is found by `igdb_id` first, then by name; a name match is given the
  id, so the next fill finds it by id however IGDB spells it. A company IGDB
  creates carries its id and link, so the studio and publisher fills can
  complete its logo, country, founding date and website from IGDB.
- **The check "Companies on games without an IGDB link"** lists the companies
  credited on an IGDB-linked game that have no IGDB id - the ones a later
  fill could duplicate under IGDB's spelling - so they can be linked or
  merged.

Find Duplicates and Merge remain the repair for a duplicate that is made
anyway.

## Rejected

- **Pick-only, as before.** The cost above, on the one type whose source
  names its companies reliably.
- **A confirm step ("create X?").** It adds a click to the common case and
  does not stop a misspelling the editor confirms.
- **Guessing between two companies that answer to one name.** A wrong guess
  attaches credits to the wrong company with no signal; a 422 naming both
  points the editor at the merge.
- **A unique constraint on `igdb_id`.** Two rows can already share an id
  after a Pull or a hand edit, and a constraint would make the migration and
  that Pull fail outright. The code guards instead, as it does for `mal_id`:
  an id is never copied onto a second row, and two rows holding one id are
  skipped and reported rather than credited.
- **IGDB rewriting a role that has credits.** A credit typed by hand is
  deliberate; IGDB writes a role only while it is empty and otherwise only
  gives its ids to the companies already credited.
- **Country names through the alias layer.** IGDB's country is an ISO
  numeric code, one fixed meaning per code, so a table in code
  (`app/utils/countries.py`) turns it into the stored name. An alias row
  per country would be review work with nothing to decide.
