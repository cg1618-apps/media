# Business logic review — working copy

The full text of the business-logic review, one file per section. The review
itself happens in the Claude Doc "Media business logic"
(https://claude.ai/artifact/FPFtGCCWfQCuZLGa9Wof27), which is the concise
version; these files keep everything, including what the doc trims.

## Kept apart from the rest of `docs/`

- **Owned by the review session only.** Implementation sessions do not edit
  these files, and the review session does not edit any other doc. A behaviour
  change landing in code goes into the ordinary pages (`catalogue.md`,
  `data-actions.md`, …) in its own pull request, as usual; it does not touch
  this folder.
- **Not the present tense.** These files hold rules as decided in the review,
  which may be ahead of the code. Read the ordinary pages for what the code
  does today.
- **Lives on its own branch**, `docs/business-logic-review`, in its own
  worktree. No pull request until the review ends.
- **When the review ends**, the content is merged into the ordinary pages (see
  `changes-to-make.md`, Docs), and this folder is deleted in the same change.

Base: `dev` at 61b70201 (2026-12-01), plus the decisions recorded since.

## Files

- `R01` … `R18`: rules — true whichever path saves (Add, Modify, Pull,
  Fill / Replace, Calculate)
- `P0` … `P4`: pages — what a screen shows or does
- `access.md`: sign-in, roles, modes, who sees what
- `changes-to-make.md`: code and docs work decided in the review, not yet handed over; its Docs list is the end-of-review merge plan
- `changes-implementing-now.md`: the batch the implementation session is building; when that batch's release PR is open the section is cleared and the next batch moves in from `changes-to-make.md`

Test for rule vs page: still true if the page or button did not exist (data
arriving by Pull, Fill, Calculate) → rule; else page.
