import { describe, expect, it } from "vitest";

import {
  entitySaveBody,
  entrySaveBody,
  franchiseMissing,
  groupSaveBody,
  saveToast,
} from "./entrySave";

describe("entrySaveBody", () => {
  it("carries the columns, credits, tags, cover, mark and labels in one body", () => {
    const body = entrySaveBody(
      "anime",
      { anime_name_en: "A", franchise_id: "f1" },
      { pending_image_id: "img-1", genre_main: "Action" },
      {
        cast: [],
        contentLabels: ["nsfw"],
        needsWork: { flagged: true, note: "  check  " },
      },
    );
    expect(body.anime_name_en).toBe("A");
    expect(body.franchise_id).toBe("f1");
    expect(body.credits).toBeDefined();
    expect(body.tags).toBeDefined();
    expect(body.cast).toEqual([]);
    expect(body.cover_image_id).toBe("img-1");
    expect(body.needs_work).toEqual({ flagged: true, note: "check" });
    expect(body.content_labels).toEqual(["nsfw"]);
  });

  it("leaves out what the save does not touch", () => {
    const body = entrySaveBody("movie", { movie_name_en: "M" }, {}, {});
    expect(body).not.toHaveProperty("cast");
    expect(body).not.toHaveProperty("cover_image_id");
    expect(body).not.toHaveProperty("needs_work");
    expect(body).not.toHaveProperty("content_labels");
  });

  it("sends a cleared mark as unflagged", () => {
    const body = entrySaveBody("movie", {}, {}, {
      needsWork: { flagged: false, note: "old" },
    });
    expect(body.needs_work).toEqual({ flagged: false });
  });
});

describe("groupSaveBody", () => {
  it("carries the rating, mark and labels", () => {
    const body = groupSaveBody(
      "collection",
      { collection_name_en: "C" },
      {
        rating: { my_rating: "S" },
        needsWork: { flagged: true, note: "" },
        contentLabels: [],
      },
    );
    expect(body).toEqual({
      collection_name_en: "C",
      rating: { my_rating: "S" },
      needs_work: { flagged: true, note: null },
      content_labels: [],
    });
  });

  it("leaves an empty rating out", () => {
    expect(groupSaveBody("series", { a: 1 }, { rating: {} })).toEqual({ a: 1 });
  });
});

describe("entitySaveBody", () => {
  it("carries the rating and the picked image", () => {
    expect(
      entitySaveBody({ name_en: "S" }, { rating: { my_rating: "A" }, imageId: "i" }),
    ).toEqual({ name_en: "S", rating: { my_rating: "A" }, image_id: "i" });
  });

  it("sends the columns alone when nothing else was chosen", () => {
    expect(entitySaveBody({ name_en: "S" })).toEqual({ name_en: "S" });
  });
});

describe("franchiseMissing", () => {
  it("is true only when no franchise is picked or typed", () => {
    expect(franchiseMissing({ franchise_id: null, franchise_text: "  " })).toBe(true);
    expect(franchiseMissing({ franchise_id: "f" })).toBe(false);
    expect(franchiseMissing({ franchise_text: "New One" })).toBe(false);
  });
});

describe("saveToast", () => {
  it("words every type's toast the same way", () => {
    expect(saveToast("anime", "added")).toBe("Anime added successfully.");
    expect(saveToast("tv-show", "updated")).toBe("TV Show updated successfully.");
    expect(saveToast("h-comic", "enriched")).toBe(
      "H-Comic updated and enriched successfully.",
    );
  });
});
