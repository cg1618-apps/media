import { describe, expect, it } from "vitest";

import {
  categoriesForKind,
  defaultCategory,
  pendingSections,
  previewLines,
  reviewSourcesFor,
} from "./aliasReview";

describe("categoriesForKind", () => {
  it("lands a mode and a platform only in their own category", () => {
    expect(categoriesForKind("mode")).toEqual(["Game Mode"]);
    expect(categoriesForKind("platform")).toEqual(["Game Platform"]);
  });

  it("lands a genre or a theme anywhere but those two", () => {
    expect(categoriesForKind("genre")).toEqual([
      "Game Genre",
      "Game Theme",
      "Genre Main",
      "Genre Sub",
      "Label",
    ]);
    expect(categoriesForKind("theme")).toEqual(categoriesForKind("genre"));
  });

  it("offers only the categories that take the value's source", () => {
    expect(categoriesForKind("genre", "mal")).toEqual(["Genre Main", "Genre Sub", "Label"]);
    expect(categoriesForKind("genre", "igdb")).toEqual(["Game Genre", "Game Theme", "Label"]);
    expect(categoriesForKind("mode", "igdb")).toEqual(["Game Mode"]);
  });
});

describe("reviewSourcesFor", () => {
  it("offers All first, then the value's own source, where the category takes them", () => {
    expect(reviewSourcesFor("Genre Main", "mal")).toEqual(["all", "mal"]);
    expect(reviewSourcesFor("Label", "igdb")).toEqual(["all", "igdb"]);
    expect(reviewSourcesFor("Game Genre", "igdb")).toEqual(["igdb"]);
  });
});

describe("pendingSections", () => {
  it("groups the pending values by source and kind, in the API's order", () => {
    const sections = pendingSections([
      { source: "mal", kind: "genre", value: "Isekai" },
      { source: "mal", kind: "genre", value: "Gore" },
      { source: "mal", kind: "theme", value: "Space" },
      { source: "tmdb", kind: "genre", value: "Drama" },
    ]);
    expect(sections.map((s) => [s.label, s.values.length])).toEqual([
      ["MAL genre", 2],
      ["MAL theme", 1],
      ["TMDB genre", 1],
    ]);
  });
});

describe("previewLines", () => {
  it("reads a map's scope additions and tags", () => {
    expect(
      previewLines({
        kind: "genre",
        options: [{ category: "Genre Main", value: "奇幻" }],
        scope_additions: [{ category: "Genre Main", value: "奇幻", media_types: ["manga"] }],
        tags_added: 2,
        tags_removed: 0,
        entries: 2,
        alias_changes: [],
      }),
    ).toEqual(["Genre Main 奇幻 is also offered on manga.", "2 tags are added to 2 entries."]);
  });

  it("reads a block's cleanup and the aliases it narrows", () => {
    expect(
      previewLines({
        tags_added: 0,
        tags_removed: 1,
        entries: 1,
        alias_changes: [
          { category: "Genre Main", option_value: "奇幻", to_types: ["manga"], deleted: false },
        ],
      }),
    ).toEqual([
      "1 tag an alias gave is removed from 1 entry.",
      "The alias to Genre Main 奇幻 covers manga.",
    ]);
  });
});

describe("defaultCategory", () => {
  it("starts a game's values in the game vocabularies and the rest in Genre Main", () => {
    expect(defaultCategory("genre", ["game"])).toBe("Game Genre");
    expect(defaultCategory("theme", ["game"])).toBe("Game Theme");
    expect(defaultCategory("mode", ["game"])).toBe("Game Mode");
    expect(defaultCategory("genre", ["anime", "manga"])).toBe("Genre Main");
    expect(defaultCategory("theme", ["anime"])).toBe("Genre Main");
  });
});
