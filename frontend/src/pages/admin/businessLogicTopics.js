// Frontend: the content of the Business Logic page, as data.
//
// Each topic is one slip on the page; each step is one numbered row in it, and
// a step may hold `substeps` (numbered 4.1, 4.2, ...) and `groups` (titled
// lists). Adding a topic is adding an object here - BusinessLogic.jsx knows
// nothing about any of them.
//
// Every sentence describes the code as it is. Calculate All is
// run_calculate_all in app/services/calculation.py, and the order below is
// the order it calls things in; docs/data-actions.md ("Calculate All") is the
// prose twin. Change one and the other in the same commit.
//
// Step shape:
//   title     what the step is, for an admin
//   fn        the function behind it, shown small
//   summary   one paragraph: what it changes and why
//   points    bullet list of the rules
//   groups    [{ title, points }] for a step with several halves
//   substeps  nested steps, same shape

const CAST_SYNC = {
  title: "Sync cast and characters",
  fn: "run_sync_cast",
  summary:
    "Keeps cast rows and the characters they cast in step. A cast row's original is the record it casts: the character's identity when the row names one, otherwise the character itself. Role, photo and seiyuu work both ways; a remark goes one way only, from a cast row up to its original, and is never copied down. It only fills empty fields — nothing that already holds a value is overwritten, and one run settles everything, so a second run changes nothing. The Sync Cast button on the Control Center runs this step on its own.",
  groups: [
    {
      title: "First: cast rows fill the character or identity",
      points: [
        "An empty character role takes the highest-ranked role among that character's cast rows (Main, then Core, Important Supporting, Supporting, Other).",
        "An empty remark on a character or an identity takes the remark of its highest-ranked cast row that has one — by role order first, then the oldest row.",
        "An empty photo on a character or an identity is filled the same way, from its highest-ranked cast row that has a photo of its own.",
        "Only the rows casting that very record count: rows naming an identity fill the identity, rows naming no identity fill the character.",
      ],
    },
    {
      title: "Then: the original fills its cast rows",
      points: [
        "An empty cast role takes the character's role. An identity has no role of its own, so the character's stands in.",
        "A cast row's remark is never filled: a remark goes from the cast row up to the original, never back down.",
        "A cast row on a voiced type (anime, anime movie, hentai) with no seiyuu takes the original seiyuu, chosen as below.",
        "A cast row's photo is never filled: an empty one already shows the original's photo.",
      ],
    },
    {
      title: "How the original seiyuu are chosen",
      points: [
        "The seiyuu are not stored on the character. They are read from the same character-and-identity's other voiced cast rows.",
        "The seiyuu list used most often wins. Two lists used equally often go to the one whose oldest row is older.",
        "The winning list is copied, with each seiyuu's remark, from the oldest row that uses it.",
        "A row with no seiyuu does not vote, so an empty row never chooses for itself, and the choice is made before any row is filled, so the order rows are visited in cannot change it.",
      ],
    },
  ],
};

const CALCULATE_ALL = {
  key: "calculate-all",
  title: "Calculate All",
  intro: [
    "Calculate All re-runs every derivation over the whole database. It is the net under everything that writes rows without going through a form — a Pull from the sheet, a restore, a hand edit — and it is safe to run at any time. Most steps only fill what is empty; the few that rewrite or clear a value say so below.",
    "It runs from the Control Center. The steps run in this order, and each is saved whole when it finishes: a step that fails keeps none of its changes and stops the run, and the steps before it keep theirs. The checks that only report have buttons of their own on the Control Center and are not part of Calculate All.",
  ],
  steps: [
    {
      title: "Ids read from links",
      fn: "run_read_ids_from_links",
      summary:
        "Every media entry, person, studio, publisher and character has its source ids read from its links — a MAL id from a MAL link, an IMDb id from an IMDb link, a Steam app id from a Steam link — as a save does.",
    },
    {
      title: "Post-processing",
      fn: "run_post_processing · run_derive_ep_previous",
      summary:
        "Every media entry of every type goes through its type's post-processing, the same parts a save runs; then every anime franchise has its empty previous-episode counts filled.",
      points: [
        "Count cleanup, every type: each stored total is made a whole number, never below zero; a value that is not a number is cleared. An anime's special-episode number is written in its shortest form.",
        "Anime and anime movie: an entry with a Bahamut link is marked as available on Bahamut, unless someone has already said whether it is.",
        "Anime: a TV anime with no season but a release date precise to the month takes its season from the month.",
        "Anime, TV show, cartoon: an entry with no season part takes one from its title (\"Season 2\", \"Part 2\"). If the title has none and it is the only one of its kind in its franchise, it becomes \"Season 1\".",
        "Anime movie: an ONA's two release dates are made equal.",
        "Game and H-Game: a Steam app id gives the SteamDB link.",
        "Every type, on each list row of the media entry: an empty status becomes the type's default; then Completion agreement — a Completed row below a known total has its counter set to the total, a row at or above it becomes Completed with no completed date, and a catalogue editor's completed row finishes the work's release status. A Completed row has its Paused at cleared.",
        "Previous episodes: TV and ONA anime with a season part and no special marker, grouped by series and ordered by season then part, each get the earlier seasons' episode totals added up. The chain stops at the first gap, a tied group is skipped, and only empty values are filled.",
      ],
    },
    {
      title: "Seed sequel relations",
      fn: "run_seed_sequel_relations",
      summary:
        "Writes the obvious sequel chains into franchises typed Anime, TV or Cartoon that have no relations yet. Relations are curated by hand; this is a one-time starting point, not a derivation.",
      points: [
        "A franchise is skipped if any relation touches any of its media entries, of any type, at either end — someone has started curating it.",
        "TV or ONA anime with a season part and no special, and TV Shows and Cartoons of airing type TV with a season part, grouped by media type and series and ordered by season. Each neighbouring pair becomes one sequel relation.",
        "A group where two media entries share the same season is skipped whole rather than guessed at.",
        "The counts in Calculate All's closing message — relations created, franchises seeded, groups skipped — come from this step.",
      ],
    },
    {
      title: "Synchronise",
      fn: "run_sync",
      summary:
        "Every media type's own Sync, then the cast sync and the CN display names. The tag scopes every Sync refreshes are added once, after the last type's.",
      substeps: [
        {
          title: "Anime: seasonal rows and counts",
          fn: "run_sync_anime",
          summary:
            "Every user gets a Seasonal row for every season the anime catalogue mentions; then every seasonal row's planned, watching, completed and dropped counts are recounted from that user's own list. These counts are always rewritten.",
        },
        {
          title: "Tag scopes",
          fn: "sync_tag_scopes",
          summary:
            "Every option value a media entry uses that is already scoped is made available for that entry's media type. This only ever adds, and an option with no scopes, which is offered everywhere, stays unscoped.",
        },
        {
          title: "Book: the reader's arc position",
          fn: "run_sync_book",
          summary:
            "Clears a volume-only book's arc and chapter totals, and recomputes the owner's own arc and chapter progress on their list row from the arc rows. A list row is never created for a book nobody has touched.",
        },
        {
          title: "H-Comic: the region rule",
          fn: "run_sync_h_comic",
          summary:
            "Clears what an h-comic's region does not use, on every entry and every reader's list row.",
          points: [
            "KR: originality, animation status, series number and page total are cleared, and the reader's pages read.",
            "JP: chapter total, chapters behind and the highlight group order are cleared, and the reader's chapters read.",
          ],
        },
        {
          title: "Size groups",
          fn: "derive_size_groups",
          summary:
            "Anime, Movie, TV Show, Cartoon and Comic: each franchise's and series' derived size group is rewritten. A size group an admin set by hand always wins.",
        },
        {
          title: "Built-in orders",
          fn: "sync_built_in_orders",
          summary:
            "Each franchise, series and collection gets the built-in release orders it qualifies for, and loses the ones it no longer does; a collection marked \"no built-in orders\" holds none.",
        },
        {
          title: "Labels",
          fn: "enforce_gated_label_invariants",
          summary:
            "Last in every type's Sync. A gated label on a media entry of the wrong type is removed (nsfw stays); every entry of a gated type, and every franchise of its franchise type, gets its label; nsfw is added where a gated label needs it, on media entries, collections, franchises and series.",
        },
        CAST_SYNC,
        {
          title: "Character display names: CN first",
          fn: "run_sync_character_display_names",
          summary:
            "Every character and identity whose display name is still the default (English first) is switched to its CN name, when it has one. A display name an admin chose is never touched.",
        },
      ],
    },
  ],
};

export const BUSINESS_LOGIC_TOPICS = [CALCULATE_ALL];
