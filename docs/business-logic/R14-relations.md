# R14. Relations

## Relation kinds between entries

| Relation kind | Shown on the other entry as | Family | Same both ways | Carries through other entries (chains) |
| --- | --- | --- | --- | --- |
| Sequel | Prequel | Timeline | No | No |
| Alternative | Alternative | Equivalence | Yes | Yes (strongest) |
| Corresponding | Corresponding | Equivalence | Yes | Yes |
| Renew | Original | Equivalence | No | No |
| Director's Cut | Original | Equivalence | No | No |
| Extended | Original | Equivalence | No | No |
| Remake | Original | Equivalence | No | No |
| Remaster | Original | Equivalence | No | No |
| Side Story | Parent Story | Branch | No | No |
| Spin-off | Main Story | Branch | No | No |
| Setting | Main Story | Branch | No | No |
| DLC | Base Game | Branch | No | No |
| Related | Related | Branch | Yes | No |
| Adaptation | Source | Derivation | No | No |

## How a relation is stored, and what is refused

- Prequel added → stored as Sequel with the two entries swapped
- Same-both-ways kind: stored once, whichever entry it was added from
- Refused: an entry to itself; same pair + same kind already stored (from either side); unknown kind; an entry that is missing or hidden from the editor (one message for both: "Referenced entry does not exist.")
- Allowed: one pair under several kinds; A Sequel of B and B Sequel of A; any types at either end
- Editable afterwards: kind, direction (Swap), remark; pointing it at another entry not possible (delete and re-add)

## Relations implied by a chain of links

- Alternative and Corresponding carry through any number of linked entries: A–B + B–C → A–C
- Chain mixing the two → Corresponding (the weaker kind); Alternative only when every link is Alternative
- Several chains to one entry → the shortest; shown "via" the entry just before it on that chain
- Related kind never chains

## Sequels created automatically by Calculate

1. Only Anime-typed franchises in which no entry, of any type, has any relation yet
2. In each: TV / ONA anime with a season part ("Season 2", "Part 1" …) and no special-episode number, grouped by series (entries with no series = one group)
3. Order each group by season, then part (a missing number counts as 1); two entries with the same season and part → whole group skipped
4. One Sequel per neighbouring pair: the later entry recorded as the Sequel of the earlier

- Once a franchise holds any relation, Calculate never adds sequels to it again; later seasons are linked by hand

## Related companies, franchises and series (related records)

- Untyped two-way links: companies (studios and publishers, any mix), franchises, series; never across the three
- Two rows per pair, each side its own remark; adding from one side creates the other side with no remark; removing from either side removes both
- Remark trimmed; blank → none
- A save of one record's related list sends the whole list: existing rows to records the editor cannot see are kept; removing deletes only rows the editor can see, with their mirrors
- Refused: a record to itself; a missing or hidden record (same message); an "Also related to" pair both ticked and unticked; a tick naming one record twice or a record not on the list
- Tick on → the two records related (both rows, no remark); a pair already related left as it is; tick off on an already-related pair → both rows and their remarks removed

## Found while checking

1. **Contradictory relations allowed**: one pair under several kinds; A Sequel of B and B Sequel of A — rec: one relation per pair; refuse the reverse of a directional kind
2. **Relation kinds not checked against entry types**: DLC between two anime, Remaster of a book — rec: DLC only between Game / H-Game; other kinds free
