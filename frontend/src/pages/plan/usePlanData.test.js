import { describe, expect, it } from "vitest";
import { getCoverForSlot } from "../../utils/statsUtils";
import { groupEntriesByFranchise } from "./usePlanData";

describe("groupEntriesByFranchise", () => {
  it("holds media entries of every type, so a franchise of games has a cover", () => {
    const byFranchise = groupEntriesByFranchise({
      game: [{ system_id: "g1", franchise_id: "f1", cover_image_file: "game/g1.jpg" }],
      hentai: [{ system_id: "h1", franchise_id: "f2", cover_image_file: "hentai/h1.jpg" }],
    });
    const cover = getCoverForSlot({ system_id: "f1" }, byFranchise);
    expect(cover.url).toContain("game/g1.jpg");
    expect(byFranchise.f2[0]._type).toBe("hentai");
  });

  it("lists a franchise's media entries in type order", () => {
    const byFranchise = groupEntriesByFranchise({
      comic: [{ system_id: "c1", franchise_id: "f1" }],
      "anime-movie": [{ system_id: "m1", franchise_id: "f1" }],
      anime: [{ system_id: "a1", franchise_id: "f1" }],
    });
    expect(byFranchise.f1.map((e) => e._type)).toEqual(["anime", "anime_movie", "comic"]);
  });
});
