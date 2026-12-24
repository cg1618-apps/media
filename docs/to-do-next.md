# To do next

Last verified: 2026-12-24

**Decided work that is not built yet, in the order it is to be built.** An
item here has been settled with the owner — what to build is known — but
nobody has started it. Unmade decisions and known defects are
[open-items.md](open-items.md) instead.

Like that page, there is **no status column, no claiming and no
lifecycle**. Work starts by cutting a branch, and an item is closed by
deleting it in the same change that builds it; the commit and the pull
request are the record. If the order changes, the list is reordered.

Each item is a short statement and the detail it needs. Where a design
document exists — under `superpowers/specs/` while it is being built — the
item points at it instead, and the present-tense pages take over once it
ships.

## Move a value between genre, theme and label

**The next task.** An editor can move an option value from one tag category
to another, and every media entry tagged with it moves too. Example: `中古奇幻`
goes from Genre Sub to Genre Main, and each entry that had it in Genre Sub
has it in Genre Main instead.

A value moves within its group, in any direction:

| Group | Categories |
| --- | --- |
| Mainstream | Genre Main, Genre Sub, Label |
| Game | Game Genre, Game Theme, Label |

**The two groups never mix**: Genre Main and Genre Sub cannot move to Game
Genre or Game Theme, nor the reverse.

What the code does today that the feature has to handle:

- Changing `category` through `PUT /api/options/{option_id}` does not move the
  entries: `media_tag.field` keeps the old field.
- That `PUT` answers 400 when the target category already holds the value
  (`校園`, `百合` and `超能力` are in both Genre Main and Genre Sub).
- The categories take different alias sources and media types
  (`ALIAS_CATEGORY_SOURCES`, `alias_media_types`).

To settle with the owner before building:

- what a move does when the target category already holds the value;
- Label is in both groups: what happens to a Label value used on games and on
  mainstream types, and to one moved into Label from the other group;
- whether the gated categories get the same.

## Page and entry-type walkthrough

The owner is going through every page and every entry type, one batch of
changes at a time. **Non-gated types first.** Most changes to a non-gated
type also fit its gated counterpart — Hentai ↔ Anime, H-Comic ↔ Manga,
H-Game ↔ Game — so whenever a change would also make sense on a gated type,
**ask the owner whether to apply it there too** before building it; do not
carry it over silently, and do not leave it out silently.

Standing rule from the walkthrough: **every filter set has a "Clear all"**
that resets every filter in it at once.
