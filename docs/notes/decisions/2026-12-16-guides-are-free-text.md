# Guides and Notes names are free text

A game's and an h-game's guide rows are a typed name and an optional link, in
`other` (Guides and Notes) or `restricted` (Restricted Guides and Notes).
`Guide Source` is a common option that suggests names for both.

A guide is as often one page or one person's notes as it is a site, so a
vocabulary made the owner add a value before a row could be saved, and left an
empty dropdown that could not be saved at all. A suggestion list keeps the
quick pick for the sites used again and again, and asks for nothing else.

Rejected: keeping the vocabulary-backed `main` group beside the free-text
ones. Three groups then held the same kind of row, and which one a guide went
in said nothing about the guide.

Rejected: folding a `main` guide row into `other` when one is written. The
bucket says whether a name cites a vocabulary value, and a caller that gets it
wrong should hear so (422) rather than have the row quietly refiled. Only Pull
converts, because a sheet backed up earlier holds rows that were right when
they were written (`legacy_names.py`).
