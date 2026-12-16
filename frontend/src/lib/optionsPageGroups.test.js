import { describe, it, expect } from "vitest";

import {
  ENTITIES_TITLE,
  TIER1_GROUPS,
  TIER1_HIDDEN_KEYS,
  TIER2_GROUPS,
  UNGROUPED_TITLE,
  groupTier1Keys,
  groupOptionTiers,
  groupTier2Categories,
} from "./optionsPageGroups";

// The shape /api/constants actually serves, so a key added there without a
// group still lands somewhere visible.
const SERVED = [
  "airing_status",
  "anime_airing_type",
  "anime_movie_release_type",
  "cartoon_airing_type",
  "character_role",
  "comic_type",
  "completion_level",
  "day_of_week",
  "franchise_expectation",
  "film_release_status",
  "franchise_type",
  "game_acquisition",
  "game_copy_format",
  "game_ownership",
  "game_release_status",
  "game_storefront",
  "game_type",
  "is_main",
  "manga_region",
  "manga_serialization_status",
  "media_type",
  "movie_type",
  "music_status",
  "music_type_status",
  "my_rating",
  "common_option_categories",
  "book_region",
  "book_serialization_status",
  "h_comic_serialization_status",
  "book_type",
  "option_categories",
  "playing_status",
  "person_role",
  "reading_status",
  "tag_categories",
  "tv_region",
  "tv_show_airing_type",
  "order_importance",
  "watching_status",
];

describe("groupTier1Keys", () => {
  it("reads every 'what kind of work is this' list as one Entry Type group", () => {
    const entry = groupTier1Keys(SERVED).find((s) => s.title === "Entry Type");
    expect(entry.keys).toEqual([
      "anime_airing_type",
      "cartoon_airing_type",
      "tv_show_airing_type",
      "movie_type",
      "anime_movie_release_type",
      "book_type",
      "comic_type",
      "game_type",
    ]);
  });

  it("files the game lists other media types share by what they answer", () => {
    const sections = groupTier1Keys(SERVED);
    const at = (title) => sections.find((s) => s.title === title).keys;
    expect(at("Publication Status")).toContain("game_release_status");
    expect(at("Publication Status")).toContain("film_release_status");
    expect(at("My Progress")).toContain("playing_status");
    expect(at("Game")).toEqual([
      "completion_level",
      "game_storefront",
      "game_ownership",
      "game_copy_format",
      "game_acquisition",
    ]);
  });

  it("heads the game lists rather than dropping them into Other", () => {
    const other = groupTier1Keys(SERVED).find((s) => s.title === UNGROUPED_TITLE);
    expect(other.keys.filter((k) => k.startsWith("game_"))).toEqual([]);
  });

  it("keeps the groups in their declared order, Other last", () => {
    const titles = groupTier1Keys(SERVED).map((s) => s.title);
    expect(titles).toEqual([...TIER1_GROUPS.map((g) => g.title), UNGROUPED_TITLE]);
  });

  it("orders the groups Franchise first and Production Status last before Other", () => {
    expect(groupTier1Keys(SERVED).map((s) => s.title)).toEqual([
      "Franchise",
      "Media Type",
      "Entry Type",
      ENTITIES_TITLE,
      "Region",
      "Publication Status",
      "My Progress",
      "Game",
      "Production Status",
      UNGROUPED_TITLE,
    ]);
  });

  it("holds the media type and person role lists under Media Type", () => {
    const media = groupTier1Keys(SERVED).find((s) => s.title === "Media Type");
    expect(media.keys).toEqual(["media_type", "person_role"]);
  });

  it("places Entities as a section with no keys of its own", () => {
    const entities = groupTier1Keys(SERVED).find((s) => s.title === ENTITIES_TITLE);
    expect(entities).toEqual({ title: ENTITIES_TITLE, entities: true });
  });

  it("leaves the category lists out of the page", () => {
    const flat = groupTier1Keys(SERVED).flatMap((s) => s.keys ?? []);
    for (const key of TIER1_HIDDEN_KEYS) expect(flat).not.toContain(key);
    expect(TIER1_HIDDEN_KEYS).toEqual([
      "option_categories",
      "tag_categories",
      "common_option_categories",
    ]);
  });

  it("leaves the ungrouped keys under Other, alphabetically", () => {
    const other = groupTier1Keys(SERVED).find((s) => s.title === UNGROUPED_TITLE);
    expect(other.keys).toEqual([
      "character_role",
      "day_of_week",
      "is_main",
      "my_rating",
      "order_importance",
    ]);
  });

  it("shows every served key but the category lists exactly once", () => {
    const flat = groupTier1Keys(SERVED).flatMap((s) => s.keys ?? []);
    const shown = SERVED.filter((k) => !TIER1_HIDDEN_KEYS.includes(k));
    expect([...flat].sort()).toEqual([...shown].sort());
  });

  it("never invents a key the endpoint did not serve", () => {
    const sections = groupTier1Keys(["anime_airing_type", "my_rating"]);
    expect(sections.flatMap((s) => s.keys ?? [])).toEqual([
      "anime_airing_type",
      "my_rating",
    ]);
  });

  it("demotes a group left with a single member instead of heading it", () => {
    const sections = groupTier1Keys(["tv_region", "my_rating"]);
    expect(sections).toEqual([
      { title: ENTITIES_TITLE, entities: true },
      { title: UNGROUPED_TITLE, keys: ["my_rating", "tv_region"] },
    ]);
  });

  it("claims each key for one group only", () => {
    const seen = new Set();
    for (const group of TIER1_GROUPS) {
      for (const key of group.keys ?? []) {
        expect(seen.has(key)).toBe(false);
        seen.add(key);
      }
    }
  });

  it("returns only Entities when the endpoint served nothing", () => {
    expect(groupTier1Keys([])).toEqual([{ title: ENTITIES_TITLE, entities: true }]);
  });
});

// The categories OPTION_CATEGORIES actually yields today, in the order
// /api/options serves them (by category name).
const CATEGORIES = [
  "Character Appearance",
  "Character Group",
  "Character Trait",
  "Collectible Type",
  "Combat Mode",
  "Comic Continuity",
  "Comic Era",
  "Comic Event",
  "Comic Imprint",
  "Country",
  "Exclusive Platform",
  "Game Genre",
  "Game Mode",
  "Game Platform",
  "Game Theme",
  "Genre Main",
  "Genre Sub",
  "Geography Group",
  "Guide Source",
  "H Game Genre",
  "H Game Theme",
  "H Genre Appearance",
  "H Genre Plot",
  "H Genre Relation",
  "H-Comic Highlight Label",
  "Item Type",
  "Label",
  "Needs Work Note",
  "Platform",
  "Reference Source",
  "Serialization Platform",
  "Song Source",
  "Song Type",
];

describe("groupTier2Categories", () => {
  it("keeps the groups in their declared order, Other last", () => {
    const titles = groupTier2Categories([
      ...CATEGORIES,
      "Board Game Mechanic",
    ]).map((s) => s.title);
    expect(titles).toEqual([
      ...TIER2_GROUPS.map((g) => g.title),
      UNGROUPED_TITLE,
    ]);
  });

  it("claims every category the server declares, so none falls into Other", () => {
    const titles = groupTier2Categories(CATEGORIES).map((s) => s.title);
    expect(titles).not.toContain(UNGROUPED_TITLE);
  });

  it("reads h-game's two gated vocabularies together, apart from game's", () => {
    const groups = groupTier2Categories(CATEGORIES);
    const hGame = groups.find((s) => s.title === "H Game");
    expect(hGame.categories).toEqual(["H Game Genre", "H Game Theme"]);
    const game = groups.find((s) => s.title === "Game");
    expect(game.categories).not.toContain("H Game Genre");
    expect(game.categories).toContain("Game Genre");
  });

  it("reads the three gated H Genre vocabularies together", () => {
    const hGenre = groupTier2Categories(CATEGORIES).find(
      (s) => s.title === "H Genre",
    );
    expect(hGenre.categories).toEqual([
      "H Genre Plot",
      "H Genre Appearance",
      "H Genre Relation",
    ]);
  });

  it("reads the three anime tag vocabularies together", () => {
    const tags = groupTier2Categories(CATEGORIES).find(
      (s) => s.title === "Tags",
    );
    expect(tags.categories).toEqual([
      "Genre Main",
      "Genre Sub",
      "Label",
    ]);
  });

  it("reads a character's two tag vocabularies together", () => {
    const character = groupTier2Categories(CATEGORIES).find(
      (s) => s.title === "Character",
    );
    expect(character.categories).toEqual([
      "Character Appearance",
      "Character Trait",
    ]);
  });

  it("reads the source and platform vocabularies together", () => {
    const sources = groupTier2Categories(CATEGORIES).find(
      (s) => s.title === "Source & Platform",
    );
    expect(sources.categories).toEqual([
      "Platform",
      "Serialization Platform",
      "Exclusive Platform",
      "Reference Source",
    ]);
  });

  it("reads Guide Source among the common options, in a group of its own", () => {
    const guides = groupTier2Categories(CATEGORIES).find(
      (s) => s.title === "Guides and Notes",
    );
    expect(guides.categories).toEqual(["Guide Source"]);
  });

  // "Publisher / Distributor TW" (Source & Platform) and "Comic Publisher"
  // (Comic) were grouped here until 2026-09-07. Neither is a vocabulary any
  // more - a publisher is an entity, edited on the Publisher tab - so both
  // would now fall through to Other, which is exactly where an unknown
  // category belongs.
  it("parks the retired publisher vocabularies under Other", () => {
    const sections = groupTier2Categories([
      ...CATEGORIES,
      "Comic Publisher",
      "Publisher / Distributor TW",
    ]);
    const other = sections.find((s) => s.title === UNGROUPED_TITLE);
    expect(other.categories).toContain("Comic Publisher");
    expect(other.categories).toContain("Publisher / Distributor TW");
  });

  it("shows every served category exactly once", () => {
    const flat = groupTier2Categories(CATEGORIES).flatMap((s) => s.categories);
    expect([...flat].sort()).toEqual([...CATEGORIES].sort());
  });

  it("drops a category the database has no rows for", () => {
    const sections = groupTier2Categories(["Genre Main", "Genre Sub"]);
    expect(sections).toEqual([
      { title: "Tags", categories: ["Genre Main", "Genre Sub"] },
    ]);
  });

  it("parks a category no group claims under Other", () => {
    const other = groupTier2Categories([
      ...CATEGORIES,
      "Board Game Mechanic",
    ]).find((s) => s.title === UNGROUPED_TITLE);
    expect(other.categories).toEqual(["Board Game Mechanic"]);
  });

  it("demotes a group left with a single member instead of heading it", () => {
    const sections = groupTier2Categories(["Comic Era", "Board Game Mechanic"]);
    expect(sections).toEqual([
      {
        title: UNGROUPED_TITLE,
        categories: ["Board Game Mechanic", "Comic Era"],
      },
    ]);
  });

  it("heads the common options' five groups, the one-category ones too", () => {
    const sections = groupTier2Categories(CATEGORIES);
    const byTitle = Object.fromEntries(sections.map((s) => [s.title, s.categories]));
    expect(byTitle["Note Suggestion"]).toEqual([
      "Character Group",
      "Collectible Type",
      "Item Type",
      "Geography Group",
    ]);
    expect(byTitle["Music"]).toEqual(["Song Type", "Song Source"]);
    // Declared with one member, so the single member is the group rather
    // than what the data shrank it to.
    expect(byTitle["Needs Work"]).toEqual(["Needs Work Note"]);
    expect(byTitle["Studio & Publisher"]).toEqual(["Country"]);
    expect(sections.map((s) => s.title).slice(-5)).toEqual([
      "Note Suggestion",
      "Music",
      "Guides and Notes",
      "Needs Work",
      "Studio & Publisher",
    ]);
  });

  it("claims each category for one group only", () => {
    const seen = new Set();
    for (const group of TIER2_GROUPS) {
      for (const category of group.categories) {
        expect(seen.has(category)).toBe(false);
        seen.add(category);
      }
    }
  });

  it("returns nothing when the database served nothing", () => {
    expect(groupTier2Categories([])).toEqual([]);
  });
});

describe("groupOptionTiers", () => {
  const STORED = [
    "Genre Main",
    "Genre Sub",
    "Game Genre",
    "Platform",
    "Reference Source",
    "Game Mode",
    "Song Type",
    "Needs Work Note",
    "Country",
  ];

  it("splits the categories as the Add / Modify sub-tabs do", () => {
    const tiers = groupOptionTiers(STORED);
    // Membership, not order: the order within a tier is groupTier2Categories'.
    const flat = (sections) => sections.flatMap((s) => s.categories).sort();
    expect(flat(tiers.tags)).toEqual(["Game Genre", "Genre Main", "Genre Sub"]);
    expect(flat(tiers.common)).toEqual(["Country", "Needs Work Note", "Song Type"]);
    expect(flat(tiers.options)).toEqual(["Game Mode", "Platform", "Reference Source"]);
  });

  it("places every category in exactly one tier", () => {
    const tiers = groupOptionTiers(STORED);
    const all = Object.values(tiers).flatMap((t) => t.flatMap((s) => s.categories));
    expect([...all].sort()).toEqual([...STORED].sort());
  });
});
