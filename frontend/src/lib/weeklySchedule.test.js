// The weekly schedules: airing anime, plus the current season's unaired ones.
import { describe, expect, it } from "vitest";

import { selectBroadcastSchedule, selectWatchSchedule } from "./weeklySchedule";

const SEASON = { code: "WIN", year: 2027 };
const TODAY = new Date(2027, 0, 1);

// In both schedules as it stands, so each case below changes one thing.
const upcoming = {
  system_id: "a1",
  airing_status: "Not Yet Aired",
  release_season: "WIN",
  release_date_jp: "2027-01-08",
  broadcast_day: "Friday",
  my_watch_day: "Saturday",
  watching_status: "Watch When Airs",
};
const airing = {
  ...upcoming,
  airing_status: "Airing",
  release_season: "SUM",
  release_date_jp: "2026-07-03",
  watching_status: "Dropped",
};

const inBroadcast = (changes, base = upcoming) =>
  selectBroadcastSchedule([{ ...base, ...changes }], SEASON, TODAY).length === 1;
const inWatch = (changes, base = upcoming) =>
  selectWatchSchedule([{ ...base, ...changes }], SEASON, TODAY).length === 1;

describe.each([
  ["broadcast", inBroadcast, "broadcast_day"],
  ["watch", inWatch, "my_watch_day"],
])("the %s schedule", (_name, holds, dayField) => {
  it("holds an airing anime of any season and watching status", () => {
    expect(holds({}, airing)).toBe(true);
  });

  it("holds a not-yet-aired anime of the current season", () => {
    expect(holds({})).toBe(true);
    // A December premiere belongs to the next year's WIN.
    expect(holds({ release_date_jp: "2026-12-30" })).toBe(true);
  });

  it("leaves out a not-yet-aired anime of another season", () => {
    expect(holds({ release_season: "SPR", release_date_jp: "2027-04-02" })).toBe(false);
  });

  it("leaves out a finished or canceled anime of the current season", () => {
    expect(holds({ airing_status: "Finished Airing" })).toBe(false);
    expect(holds({ airing_status: "Canceled" })).toBe(false);
  });

  it("leaves out an anime without its day, aired or not", () => {
    expect(holds({ [dayField]: null })).toBe(false);
    expect(holds({ [dayField]: null }, airing)).toBe(false);
  });
});

describe("watching status on a not-yet-aired anime", () => {
  it("puts only Watch When Airs and Plan to Watch in the watch schedule", () => {
    expect(inWatch({ watching_status: "Plan to Watch" })).toBe(true);
    expect(inWatch({ watching_status: "Might Watch" })).toBe(false);
    expect(inWatch({ watching_status: null })).toBe(false);
  });

  it("does not matter to the broadcast schedule", () => {
    expect(inBroadcast({ watching_status: null })).toBe(true);
  });
});
