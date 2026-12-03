// Frontend: reading an edit form the way the completeness tables key it, and
// reading the server's answer back.
import { describe, expect, it } from "vitest";

import {
  completenessKeys,
  completenessValues,
  missingLabels,
  nextTier,
} from "./completeness";

const answer = {
  tier: "Minimum",
  tiers: ["Complete", "Sufficient", "Minimum", "Incomplete"],
  missing: { Complete: ["mal_link", "cast"], Sufficient: ["cast"], Minimum: [] },
  fields: [
    { key: "mal_link", label: "MAL Link" },
    { key: "cast", label: "Cast" },
  ],
  condition_fields: ["airing_type"],
};

describe("completenessValues", () => {
  it("reads columns as they are and leaves out keys the form does not hold", () => {
    expect(
      completenessValues({ mal_link: "x", airing_type: "TV" }, [
        "mal_link",
        "airing_type",
        "studio",
      ]),
    ).toEqual({ mal_link: "x", airing_type: "TV" });
  });

  it("splits the sources into Main and Reference, dropping unnamed rows", () => {
    const form = {
      sources: [
        { bucket: "main", kind: "access", name: "Netflix" },
        { bucket: "main", kind: "reference", name: "Wikipedia" },
        { bucket: "main", kind: "access", name: " " },
      ],
    };
    const values = completenessValues(form, ["main_sources", "reference_sources"]);
    expect(values.main_sources.map((r) => r.name)).toEqual(["Netflix"]);
    expect(values.reference_sources.map((r) => r.name)).toEqual(["Wikipedia"]);
  });

  it("joins Season and Part into season_part, and counts a typed franchise", () => {
    expect(
      completenessValues(
        { season_num: "S2", part_num: "", franchise_text: "New one" },
        ["season_part", "franchise_id"],
      ),
    ).toEqual({ season_part: "S2", franchise_id: "New one" });
  });

  it("never sends content labels, which the form does not edit", () => {
    expect(completenessValues({ content_labels: ["x"] }, ["content_labels"])).toEqual({});
  });
});

describe("reading the answer", () => {
  it("names every key the preview reads", () => {
    expect(completenessKeys(answer)).toEqual(["mal_link", "cast", "airing_type"]);
    expect(completenessKeys(null)).toEqual([]);
  });

  it("gives the next tier up and the labels it still needs", () => {
    expect(nextTier(answer)).toBe("Sufficient");
    expect(missingLabels(answer, "Sufficient")).toEqual(["Cast"]);
  });

  it("says a date short of a day lacks its day", () => {
    const dated = {
      ...answer,
      missing: { ...answer.missing, Sufficient: ["release_date_jp", "cast"] },
      fields: [
        ...answer.fields,
        { key: "release_date_jp", label: "Release Date JP", lacks_day: true },
      ],
    };
    // The mirror: Cast, blank, is named as it is.
    expect(missingLabels(dated, "Sufficient")).toEqual(["Release Date JP (no day)", "Cast"]);
  });

  it("has no next tier once Complete", () => {
    expect(nextTier({ ...answer, tier: "Complete" })).toBeNull();
  });
});
