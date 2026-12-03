# The alias review's data migration sets scopes, and creates only what the review creates

Revision `a1l2iasetup3` applies the owner's alias review. Three of its
choices are decisions rather than mechanics.

**It rewrites every listed option's scope to the review's, existing options
included.** The review's Scope column is the owner's statement of where each
option is offered, so it is the final word: an option the review scopes wider
gains types, one it scopes narrower loses them, and one it marks "All" loses
every scope row. Rejected: only scoping the options it creates and widening an
existing scoped option to the types it tags, as the review page's Map does.
That would leave every existing option's scope as it happened to be, which is
what the review set out to correct. Because the rewrite is the final word, the
revision does not also widen scopes from the tags it adds: every alias is
limited to its option's Used on types, and every Used on lies inside the
review's Scope, so no tag can land outside it. A test holds that invariant
over the revision's own tables.

**It creates an option only where the review says to.** The (new) options,
plus 太空, 家庭, 超級英雄, 黑色幽默, 有創意 and LGBTQ, which the review names
as existing but some databases do not hold; the owner chose to create those
six from the dry run. Any other listed option a database lacks is skipped and logged, with
its aliases and scope. Rejected: creating every missing option. An option the
review treats as existing and a database lacks is more likely a spelling or
category drift than a value to invent, and the dry run is where the owner sees
it.

**It is SQL, not the review page's service code.** A revision that imports the
app's ORM models breaks when a later revision changes them and the chain is
built from zero, so the revision carries its own statements, and the tests run
its own `apply_alias_setup` rather than a copy.

It is irreversible because what it adds cannot be told from what a database
already held; a rollback restores the dump the deploy takes.
