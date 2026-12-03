# Media entries and groups merge the way people do

A duplicate media entry, collection, franchise or series is fixed by a merge,
not a delete, for the reason a duplicate person is: the delete cascades away
everything that hangs off the record. The survivor rules are the people's
(`merge_fill.py`) - blanks filled, names included, a filled field never
overwritten, notes appended, per-account rows moved only where the account has
none on the survivor - so an editor who knows one merge knows them all.

## Why one module beside `merge_fill.py`

`app/services/domain/record_merge.py` holds both the media entry merge and the
group merge, and reuses `merge_fill.py` (column fill, cover rename,
`absorb_casting`), `merge_user_ratings`, the peer-relation `merge_relations`
and the note mover rather than repeating them. The entity merges stay in their
routers; they predate this and each has rows of its own (identities, roles,
memberships).

Rejected: a generic merge that walks every foreign key to the loser and
repoints it. The shape reads uniform and is not. Cast rows and plan-next rows
reach a media entry with no foreign key the walk would find; relations must be
re-normalised (a symmetric kind re-sorts its ends) and dropped when they would
point a record at itself; a cast row that collides is absorbed, not dropped;
and every unique constraint wants its own "survivor kept" key. Each table is
named explicitly so that a new one is a decision, not an accident.

## Names may repeat

People, characters, studios and publishers refuse a merge whose filled names
would equal a third record's. Media entries and groups do not: two films, two
series or two franchises legitimately share a name, so the check would refuse
merges that are correct.

## A franchise's types are combined

Every other field is filled only when the survivor's is blank. A franchise's
type list is the exception: the survivor now holds the loser's media entries
too, so its types are both lists combined, the survivor's first. The
same-family rule means the combined list never mixes families, and a list
holding anything that is not a franchise type is refused rather than stored.

## Series names stay unique within a franchise

Group names may repeat, except that two series of one franchise never share a
name. A franchise merge that would bring two such series together is refused,
naming each pair, rather than merging them silently: which of the two
survives is the editor's choice, made with a series merge first. A series
merge simply leaves unfilled a name another series of the franchise holds,
since the rest of the merge is still right.

## Rows that are one set per record

A Needs Work mark, a book's units and a game's choice graph only make sense as
one set. Merging two sets would give a book two volume 1s or a game two
starting blocks, so the loser's set moves whole when the survivor has none and
is dropped when it has one - the survivor-kept rule applied to the set rather
than the row.

## Rows the merge table does not name

R11's merge table lists what moves from a group: children, labels, related
records, images. A group also owns memes, orders, a Needs Work mark, plan-next
rows and order follows, all `ON DELETE CASCADE`, so leaving them out would
delete them with the loser. They move by the media entry row's rules for the
same kinds of row (memes and orders all move; Needs Work only into a survivor
without one; plan-next rows and follows per account). Groups have no images of
their own: a group's cover is one of its media entries. A media entry's
highlight orders, order skips, source values and DLC links follow the same
reasoning.
