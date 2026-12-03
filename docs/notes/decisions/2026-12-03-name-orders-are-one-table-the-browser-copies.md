# The name orders are one server table that the browser copies

A media entry, collection, franchise and series show one name and sort by
one: the first filled in the display order (CN, EN, Romaji, Alt, JP, KR; a
Comic in the sort order) or the sort order (EN, Romaji, CN, Alt, JP, KR). The
rules are [business-rules.md](../../business-rules.md#which-name-is-shown-and-which-sorted-by).

The two orders are defined once, in `app/utils/name_order.py`, and the
browser holds a literal copy in `frontend/src/config/nameOrder.js`, which
`tests/unit/test_name_order.py` reads and compares. Every server reader goes
through `first_name`, and every browser reader through `getDisplayName` and
`getSortName`.

Why:

- **The chains had drifted because each place wrote its own.** Before this,
  each detail page, library config, model, response schema and the stored
  search name spelled out its own `cn || en || ...` chain, and they
  disagreed by type and by page - Alt before Romaji in one place, after it in
  another. A list of language keys read by one function per side leaves
  nothing per page to drift.
- **A copy checked by a test is how this repository already shares
  constants.** `MAIN_PLATFORMS` in `gamePlatforms.js` and the person roles in
  `fieldOptions.js` are kept in step the same way. The orders change only by
  decision, so a test that fails on the next push is enough.

Rejected:

- **Serving the orders from the API.** Every page that names a record would
  wait on one more request, or every response would carry a computed name -
  and the browser names form drafts and rows it built itself, which no
  response carries.
- **A computed `display_name` and `sort_name` on every response instead of
  the browser computing them.** The group responses carry no name of their
  own today, the browser already holds every name column, and the forms
  still need the rule for a draft that has not been saved.
