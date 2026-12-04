// Frontend: unit tests for the anime-season calendar helpers.
import { describe, it, expect } from "vitest";
import { followingSeason, formatSeasonValue, nextSeason, parseSeason } from "./season";

describe("nextSeason", () => {
  it("returns the season after the one the date falls in", () => {
    expect(nextSeason(new Date(2026, 0, 15))).toEqual({ code: "SPR", year: 2026 });
    expect(nextSeason(new Date(2026, 3, 1))).toEqual({ code: "SUM", year: 2026 });
    expect(nextSeason(new Date(2026, 8, 25))).toEqual({ code: "FAL", year: 2026 });
  });

  it("rolls Fall over into Winter of the following year", () => {
    expect(nextSeason(new Date(2026, 9, 1))).toEqual({ code: "WIN", year: 2027 });
    expect(nextSeason(new Date(2026, 11, 31))).toEqual({ code: "WIN", year: 2027 });
  });

  it("treats the last day of a quarter as still in that season", () => {
    expect(nextSeason(new Date(2026, 2, 31))).toEqual({ code: "SPR", year: 2026 });
    expect(nextSeason(new Date(2026, 5, 30))).toEqual({ code: "SUM", year: 2026 });
  });
});

describe("parseSeason", () => {
  it("reads a stored CODE YYYY", () => {
    expect(parseSeason("FAL 2026")).toEqual({ code: "FAL", year: 2026 });
  });

  it("is null for nothing stored or a value it cannot read", () => {
    expect(parseSeason(null)).toBeNull();
    expect(parseSeason("Not Set")).toBeNull();
    expect(parseSeason("AUT 2026")).toBeNull();
    expect(parseSeason("FAL 26")).toBeNull();
  });
});

describe("followingSeason", () => {
  it("is the season after the stored one", () => {
    expect(followingSeason("SPR 2026")).toEqual({ code: "SUM", year: 2026 });
  });

  it("rolls FAL over into WIN of the next year", () => {
    expect(followingSeason("FAL 2026")).toEqual({ code: "WIN", year: 2027 });
  });

  it("is the season after today's when nothing readable is stored", () => {
    const today = new Date(2026, 11, 4);
    expect(followingSeason(null, today)).toEqual({ code: "WIN", year: 2027 });
    expect(followingSeason("Not Set", new Date(2026, 4, 1))).toEqual({ code: "SUM", year: 2026 });
  });
});

describe("formatSeasonValue", () => {
  it("writes the stored form", () => {
    expect(formatSeasonValue({ code: "WIN", year: 2027 })).toBe("WIN 2027");
  });
});
