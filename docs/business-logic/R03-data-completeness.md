# R3. Data completeness

## Tiers (names may change)

1. Fully completed
2. Enough completed
3. Complete what we currently could
4. Minimum completed
5. Not completed

## Fields each tier needs

- Per type: to be drafted

## Found while checking

1. **A blank field cannot say why it is blank**: "not filled yet", "not out yet" and "does not exist" (e.g. no MAL page, never will be) all look the same, so a finished entry is flagged and tier 3 cannot be told from tier 4 — rec: a per-field mark on the entry, not a tier field set by hand:
    - **Does not exist**: counts as filled for every tier; set by hand only
    - **Not out yet**: counts as filled for tier 3 only; set by hand, or by Fill when every source returns nothing; Fill keeps retrying it
    - Filling the field clears its mark; the tier itself is always computed, never stored by hand
2. **Three existing notions overlap**: Fill's "missing values" test (what Fill fetches), Needs Work marks (by hand, R17), request kind "incomplete data" (R17) — rec: Fill targets records below tier 1; Needs Work and the request kind stay manual, shown beside the tier
3. **Tier names** — suggested: Complete, Sufficient, Best available, Minimum, Incomplete
