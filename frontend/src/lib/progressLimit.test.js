import { describe, expect, it } from "vitest";
import {
  aboveTotalMessage,
  belowZeroMessage,
  countRefusal,
  formCountProblem,
  negativeCountProblem,
  progressOverrunProblem,
} from "./progressLimit";

describe("the messages", () => {
  it("words below 0 and above a total as the server does", () => {
    expect(belowZeroMessage("ep_total")).toBe("Episode total cannot be below 0.");
    expect(aboveTotalMessage("ep_fin", 13, 12)).toBe(
      "Episodes watched (13) is above the episode total (12).",
    );
    expect(aboveTotalMessage("vol_fin", 12.5, 12, "the TW volume total")).toBe(
      "Volumes read (12.5) is above the TW volume total (12).",
    );
  });
});

describe("countRefusal", () => {
  it("refuses below 0 and above the total", () => {
    expect(countRefusal("ep_fin", -1, 12)).toBe("Episodes watched cannot be below 0.");
    expect(countRefusal("ep_fin", 13, 12)).toBe(
      "Episodes watched (13) is above the episode total (12).",
    );
  });

  it("allows the total itself, and anything when the total is blank", () => {
    expect(countRefusal("ep_fin", 12, 12)).toBeNull();
    expect(countRefusal("ep_fin", 500, null)).toBeNull();
    expect(countRefusal("ep_fin", 500, "?")).toBeNull();
  });
});

describe("negativeCountProblem", () => {
  it("names the first negative count, and ignores fields that are not counts", () => {
    expect(negativeCountProblem({ ep_total: "-2", my_rating: -1 })).toBe(
      "Episode total cannot be below 0.",
    );
    expect(negativeCountProblem({ ep_total: "12", my_rating: -1 })).toBeNull();
  });
});

describe("progressOverrunProblem", () => {
  it("checks a one-counter type and its mirror", () => {
    expect(progressOverrunProblem("anime", { ep_fin: "13", ep_total: "12" })).toBe(
      "Episodes watched (13) is above the episode total (12).",
    );
    expect(progressOverrunProblem("anime", { ep_fin: "12", ep_total: "12" })).toBeNull();
    expect(progressOverrunProblem("comic", { issue_fin: 5, issue_total: 4 })).toMatch(
      /^Issues read \(5\)/,
    );
  });

  it("checks both of manga's counters", () => {
    expect(
      progressOverrunProblem("manga", { vol_fin: 3, vol_total: 5, ch_fin: 40, ch_total: 30 }),
    ).toBe("Chapters read (40) is above the chapter total (30).");
  });

  it("checks a book against the total its display shows", () => {
    const book = { type: "輕小說", vol_total_original: 20, vol_total_tw: 12, vol_fin: 15 };
    expect(progressOverrunProblem("book", { ...book, progress_display: "vol_tw" })).toBe(
      "Volumes read (15) is above the TW volume total (12).",
    );
    expect(progressOverrunProblem("book", { ...book, progress_display: "" })).toBeNull();
  });

  it("checks a web novel's arcs against its arc rows", () => {
    const units = [{ unit_kind: "arc" }, { unit_kind: "arc" }];
    expect(
      progressOverrunProblem("book", { type: "網路小說", units, arc_fin: 3, progress_display: "arc" }),
    ).toBe("Arcs read (3) is above the number of arc rows (2).");
  });

  it("checks an h-comic by its region", () => {
    const form = { page_fin: 30, page_total: 20, ch_fin: 3, ch_total: 10 };
    expect(progressOverrunProblem("h-comic", { ...form, region: "JP" })).toMatch(/^Pages read/);
    expect(progressOverrunProblem("h-comic", { ...form, region: "KR" })).toBeNull();
  });

  it("never refuses a type with no counter", () => {
    expect(progressOverrunProblem("movie", { ep_fin: 9, ep_total: 1 })).toBeNull();
  });
});

describe("formCountProblem", () => {
  it("refuses a negative unit chapter count", () => {
    expect(
      formCountProblem("book", { type: "網路小說", units: [{ unit_kind: "arc", ch_count: -3 }] }),
    ).toBe("Chapter count cannot be below 0.");
  });

  it("allows a clean form", () => {
    expect(formCountProblem("anime", { ep_fin: "", ep_total: "12" })).toBeNull();
  });
});
