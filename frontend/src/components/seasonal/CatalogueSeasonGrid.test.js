import { describe, expect, it } from "vitest";
import { sortByExternalScore } from "./CatalogueSeasonGrid";

describe("sortByExternalScore", () => {
  // 乙 sorts before 甲, so the shown names alone would put Beta first.
  it("breaks a score tie by the sort name, not the shown name", () => {
    const anime = [
      { anime_name_cn: "乙", anime_name_en: "Beta", display_name: "乙", mal_rating: 8 },
      { anime_name_cn: "甲", anime_name_en: "Alpha", display_name: "甲", mal_rating: 8 },
    ];
    expect(sortByExternalScore(anime).map((a) => a.anime_name_en)).toEqual(["Alpha", "Beta"]);
  });
});
