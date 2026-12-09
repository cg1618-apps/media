// Frontend: the content of the Business Logic page, as data.
//
// One topic per slip: post-processing, Sync, Calculate All, Calculate &
// Review, and each Data Control action. A topic is its steps, in the order
// the code runs them, one short line each - no rules, no detail; those are
// in docs/data-actions.md and the pipeline code. Adding a topic is adding an
// object here; BusinessLogic.jsx knows nothing about any of them.
//
// Where each order comes from, so a change there changes this in the same
// commit:
//   Post-processing     app/services/domain/post_processing.py
//   Sync                calculation.sync_type
//   Calculate All       calculation.calculate_work_steps / run_sync
//   Calculate & Review  review_summary.run_calculate_and_review
//   Autofill & Update   pipelines/runner.run_replace_single
//   Entity Autofill     routers/{studio,publisher,person,character}.py's
//                       /autofill, domain/autofill.py
//   Fill, Replace       runner.run_fill / run_replace, then_calculate
//   Fill All / Replace  runner.run_all
//   Pull                pipelines/pull.start_pull / _run_pull
//   Backup              pipelines/backup._write_backup
//   Clean Orphans       pipelines/clean.scan_orphans / apply_clean
//   Calculate & Fix     Admin.jsx's Calculate & Fix block
//
// Step: a string, or { title, on, steps }
//   title  the step
//   on     which types or records it runs on, shown small beside it
//   steps  nested steps, numbered under it (2.1, 2.2, ...)

const EVERY_TYPE = "every type";

const POST_PROCESSING = {
  key: "post-processing",
  title: "Post-processing",
  steps: [
    { title: "Count cleanup", on: "every type but Anime Movie and Movie" },
    { title: "Bahamut link marked available", on: "Anime, Anime Movie" },
    { title: "Season from Japanese release month", on: "Anime (TV)" },
    { title: "Season part from name", on: "Anime, TV Show, Cartoon" },
    { title: "\"Season 1\" when it is the franchise's only one", on: "Anime, TV Show, Cartoon" },
    { title: "SteamDB link from the Steam appid", on: "Game, H-Game" },
    { title: "Anime Movie ONA dates", on: "Anime Movie" },
    { title: "Status default", on: "every list row of the media entry" },
    { title: "Completion agreement", on: "every list row of the media entry" },
  ],
};

const SYNC = {
  key: "sync",
  title: "Sync",
  steps: [
    { title: "Seasonal rows", on: "Anime" },
    { title: "Tag scopes", on: `${EVERY_TYPE}; once, after the last, when several types sync` },
    { title: "Book totals and reader's position", on: "Book" },
    { title: "H-Comic region columns", on: "H-Comic" },
    { title: "Size groups", on: "Anime, Movie, TV Show, Cartoon, Comic" },
    { title: "Built-in orders", on: EVERY_TYPE },
    { title: "Labels", on: EVERY_TYPE },
  ],
};

const CALCULATE_ALL = {
  key: "calculate-all",
  title: "Calculate All",
  steps: [
    { title: "Ids read from links", on: "every media entry, person, studio, publisher, character" },
    {
      title: "Post-processing",
      on: "every media entry",
      steps: [{ title: "Previous-episode counts", on: "every anime franchise" }],
    },
    { title: "Seed sequel relations", on: "Anime, TV and Cartoon franchises with no relations" },
    {
      title: "Sync",
      steps: [
        { title: "Every type's Sync", on: "Tag scopes once, after the last" },
        "Sync Cast",
        "CN display names",
      ],
    },
  ],
};

const CALCULATE_AND_REVIEW = {
  key: "calculate-review",
  title: "Calculate & Review",
  steps: [
    "Calculate All's four steps",
    "Every Calculate & Fix run and check counted, list only",
    "Review summary pop-up: a count per run and check",
    "A count above 0 opens its run's or check's pop-up",
  ],
};

const AUTOFILL = {
  key: "autofill",
  title: "Autofill & Update",
  steps: [
    "Ids read from links",
    "Fetch from the type's sources, in order",
    {
      title: "Post-processing",
      steps: [{ title: "Previous-episode counts", on: "Anime" }],
    },
    "Save",
    "The type's Sync",
    "Result shown; not logged",
  ],
};

const ENTITY_AUTOFILL = {
  key: "entity-autofill",
  title: "Autofill & Update (entity)",
  steps: [
    {
      title: "Ids read from links",
      on: "Studio: MAL, IGDB; Publisher: IGDB; Person: MAL, IMDb; Character: MAL",
    },
    "No source link: 422, nothing fetched",
    {
      title: "Fetch, blank fields only",
      steps: [
        { title: "MAL", on: "Studio, Person, Character" },
        { title: "IGDB id looked up from the page link's slug", on: "Studio, Publisher" },
        { title: "IGDB", on: "Studio, Publisher" },
        { title: "TMDB, by the IMDb id", on: "Person" },
      ],
    },
    { title: "Display name prefers a filled CN name", on: "Character" },
    "Save",
    "Result shown; not logged",
  ],
};

const AFTER_STEPS = {
  title: "The type's after-steps",
  steps: [
    { title: "Previous-episode counts", on: "Anime" },
    { title: "The type's Sync", on: "every media type" },
  ],
};

const CALCULATE_AFTER = {
  title: "Calculate All, in the background",
  on: "a one-type run that ended Success or Partial",
};

const FILL = {
  key: "fill",
  title: "Fill",
  steps: [
    { title: "Cached Steam library dropped", on: "Game, H-Game" },
    "Ids read from links, every media or entity entry of the type",
    "Settled genre source values cleared",
    "Media or entity entries picked by the type's rule",
    { title: "AniList scores pre-loaded", on: "Anime, Anime Movie, Manga, Book" },
    "Each picked: fetch, save",
    "Post-processing, every media entry of the type",
    AFTER_STEPS,
    "Log row",
    CALCULATE_AFTER,
  ],
};

const REPLACE = {
  key: "replace",
  title: "Replace",
  steps: [
    { title: "Cached Steam library dropped", on: "Game, H-Game" },
    "Media entries picked: every one with the type's source id or link",
    { title: "AniList scores pre-loaded", on: "Anime, Anime Movie, Manga, Book" },
    "Each picked: ids read from links, fetch, post-processing, save",
    "Post-processing, every media entry of the type",
    AFTER_STEPS,
    "Log row",
    CALCULATE_AFTER,
  ],
};

const FILL_ALL = {
  key: "fill-all",
  title: "Fill All / Replace All",
  steps: [
    {
      title: "Each type's Fill or Replace, its Calculate All left out",
      on: "Anime, Anime Movie, Movie, TV Show, Cartoon, Manga, Book, Game, H-Comic, Hentai, H-Game; Fill All then Studio, Publisher, Person (MAL), Person (TMDB), Character",
    },
    "A type crashed: run Failed, no Calculate All, no Backup",
    "Calculate All",
    "Backup",
    "Log row, each type's and the Backup's row under it",
  ],
};

const PULL = {
  key: "pull",
  title: "Pull",
  steps: [
    "Refused while a Pull, Backup, Fill, Replace or Calculate runs",
    "Refused when the last Backup started and did not complete",
    {
      title: "Each tab, in restore order",
      on: "Pull All: every tab; an area: its parent tabs, its own, then its child tabs' rows citing them",
    },
    "Franchises still typed ACG retyped",
    "Stashed remarks turned into Remark notes",
    "Log row",
    { title: "Calculate All", on: "unless a tab crashed or went unread" },
  ],
};

const BACKUP = {
  key: "backup",
  title: "Backup",
  steps: [
    "Refused while a Backup, Pull, Fill, Replace or Calculate runs",
    "Refused when the Media table is empty",
    "Backup Info: started at",
    {
      title: "Each tab overwritten, in Pull's order",
      on: "an empty table over a tab holding rows: skipped",
    },
    "Tabs not on the list deleted",
    "Backup Info: completed at",
    "Log row",
  ],
};

const CLEAN_ORPHANS = {
  key: "clean-orphans",
  title: "Clean Orphans",
  steps: [
    { title: "Sheet read", on: "Collection, Franchise, Series, Media and the 12 entry tabs" },
    "Local rows no sheet row names listed, with what deleting each removes",
    "Delete selected, confirmed; refused while a Pull or Backup runs",
    "Sheet read again; a row no longer orphaned skipped",
    "Media entries, then series, franchises, collections deleted",
    "Each recorded under deleted records; cover files deleted",
    "Log row",
  ],
};

const CALCULATE_FIX = {
  key: "calculate-fix",
  title: "Calculate & Fix runs and checks",
  steps: [
    { title: "Calculate", steps: ["Data Completeness", "Music To Track"] },
    {
      title: "Runs",
      on: "a pop-up listing, then acting on the ticked rows",
      steps: [
        "Remove Uncast Characters",
        "Seasonal Rows No Anime Holds",
        "Check & Download Covers",
        "Single-Entry Groups",
        "Media Entries Without a Known Total",
        "MAL Names Not Matched",
        "Game Price Checks",
        "Find Duplicates",
        "Clean Orphans",
      ],
    },
    {
      title: "Checks",
      on: "a pop-up listing, nothing changed",
      steps: [
        "Media Entries and Series Without a Franchise",
        "Franchises Without a Type",
        "Empty Franchises and Series",
        "Progress Above Total",
        "Book Totals and Unit Rows",
        "Values Not on Their List",
        "Companies on Games Without an IGDB Link",
        "Relations Breaking the Pair Rules",
        "Order Steps Beyond Their Total",
        "Sequels Not Linked",
      ],
    },
  ],
};

export const BUSINESS_LOGIC_TOPICS = [
  POST_PROCESSING,
  SYNC,
  CALCULATE_ALL,
  CALCULATE_AND_REVIEW,
  AUTOFILL,
  ENTITY_AUTOFILL,
  FILL,
  REPLACE,
  FILL_ALL,
  PULL,
  BACKUP,
  CLEAN_ORPHANS,
  CALCULATE_FIX,
];
