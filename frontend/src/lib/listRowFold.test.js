import { describe, expect, it, vi } from "vitest";

import { finishedBySave, foldListRow, refreshAfterListSave } from "./listRowFold";

describe("foldListRow", () => {
  it("recomputes anime's cumulative count from the saved episodes", () => {
    const entry = { ep_previous: 12, ep_fin: 3, cum_ep_fin: 15 };
    expect(foldListRow(entry, { ep_fin: 4 }).cum_ep_fin).toBe(16);
  });

  it("counts a blank previous count as 0", () => {
    expect(foldListRow({ ep_previous: null, cum_ep_fin: 2 }, { ep_fin: 5 }).cum_ep_fin).toBe(5);
  });

  it("adds no cumulative count to a type that has none", () => {
    expect(foldListRow({ ch_fin: 1 }, { ch_fin: 2 })).toEqual({ ch_fin: 2 });
  });
});

describe("finishedBySave", () => {
  const before = { watching_status: "Watching" };
  const after = { watching_status: "Completed" };

  it("is true when the answer is newly Completed", () => {
    expect(finishedBySave(before, after, { ep_fin: 12 }, "watching_status")).toBe(true);
  });

  it("is false when the save sent the status itself", () => {
    expect(
      finishedBySave(before, after, { watching_status: "Completed" }, "watching_status"),
    ).toBe(false);
  });

  it("is false when the row was already Completed", () => {
    expect(finishedBySave(after, after, { ep_fin: 12 }, "watching_status")).toBe(false);
  });
});

describe("refreshAfterListSave", () => {
  it("marks the media entries stale, and the lists only on a finish", () => {
    const queryClient = { invalidateQueries: vi.fn() };
    refreshAfterListSave(queryClient, "anime", false);
    expect(queryClient.invalidateQueries.mock.calls).toEqual([
      [{ queryKey: ["media-item", "anime"], refetchType: "none" }],
    ]);
    queryClient.invalidateQueries.mockClear();
    refreshAfterListSave(queryClient, "anime", true);
    expect(queryClient.invalidateQueries.mock.calls).toEqual([
      [{ queryKey: ["media-item", "anime"], refetchType: "none" }],
      [{ queryKey: ["media-list", "anime"] }],
    ]);
  });
});
