import { describe, expect, it } from "vitest";

import { rangeProblem, supportsEpisodeRange } from "./OrderGuide";

describe("supportsEpisodeRange", () => {
  it("allows a range for the episodic types", () => {
    expect(supportsEpisodeRange("anime")).toBe(true);
    expect(supportsEpisodeRange("tv-show")).toBe(true);
    expect(supportsEpisodeRange("cartoon")).toBe(true);
  });

  // A comic run is stepped through by issue, not covered whole the way manga
  // and books are, so it keeps the from/to pair.
  it("allows a range for comic", () => {
    expect(supportsEpisodeRange("comic")).toBe(true);
  });

  it("refuses a range for types that are watched or read as a whole", () => {
    expect(supportsEpisodeRange("movie")).toBe(false);
    expect(supportsEpisodeRange("anime-movie")).toBe(false);
    expect(supportsEpisodeRange("manga")).toBe(false);
    expect(supportsEpisodeRange("book")).toBe(false);
    // A game is one whole entry: no partial progress to step through.
    expect(supportsEpisodeRange("game")).toBe(false);
  });

  // An item's media_type is nullable, and an unrecognised value should not
  // silently strip a control the admin may still need.
  it("allows a range for an unknown or missing media type", () => {
    expect(supportsEpisodeRange(null)).toBe(true);
    expect(supportsEpisodeRange(undefined)).toBe(true);
    expect(supportsEpisodeRange("audio-drama")).toBe(true);
  });
});

describe("rangeProblem", () => {
  it("passes a blank range and one inside the total", () => {
    expect(rangeProblem("anime", "", "", 12)).toBeNull();
    expect(rangeProblem("anime", 1, 12, 12)).toBeNull();
  });

  it("refuses an end before the start", () => {
    expect(rangeProblem("anime", 5, 3, 12)).toBe(
      "A step's range cannot end before it starts."
    );
  });

  it("refuses a start or end past the known total, in the type's unit", () => {
    expect(rangeProblem("anime", 1, 13, 12)).toBe(
      "A step's range cannot go past the media entry's last episode (12)."
    );
    expect(rangeProblem("anime", 13, "", 12)).not.toBeNull();
    expect(rangeProblem("comic", 1, 7, 6)).toBe(
      "A step's range cannot go past the media entry's last issue (6)."
    );
  });

  it("sets no limit when the total is unknown", () => {
    expect(rangeProblem("anime", 1, 500, null)).toBeNull();
  });

  it("refuses any range on a whole-only type", () => {
    expect(rangeProblem("manga", 1, "", null)).toBe(
      "A step of this media type covers the whole media entry and takes no range."
    );
  });
});
