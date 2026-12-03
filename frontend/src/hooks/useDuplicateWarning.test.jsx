// The duplicate warning an Add or Modify save asks: the form's names go to the
// type's name-matches route; no match saves straight on, a match asks
// Proceed Anyway or Cancel.
import { act, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { formNames, useDuplicateWarning } from "./useDuplicateWarning";

const MATCH = {
  system_id: "m-1",
  public_id: 7,
  name: "Breaking Bad",
  franchise: "Breaking Bad Universe",
  season: "S2",
};

function mockFetch(answer, ok = true) {
  global.fetch = vi.fn(() =>
    Promise.resolve({
      ok,
      status: ok ? 200 : 500,
      statusText: ok ? "OK" : "Server Error",
      json: () => Promise.resolve(answer),
    }),
  );
}

function mountHook() {
  let hook;
  function Harness() {
    hook = useDuplicateWarning();
    return hook.duplicateModal;
  }
  render(<Harness />);
  const run = (...args) => {
    let result;
    act(() => {
      result = hook.confirmNotDuplicate(...args);
    });
    return result;
  };
  return { run };
}

afterEach(() => vi.restoreAllMocks());

describe("formNames", () => {
  it("takes the type's name columns and nothing else", () => {
    expect(
      formNames("tv-show", { tv_name_en: "Breaking Bad", tv_name_alt: "BB", season_part: "S1" }),
    ).toEqual({ tv_name_cn: null, tv_name_en: "Breaking Bad", tv_name_alt: "BB" });
  });
});

describe("useDuplicateWarning", () => {
  it("posts the form's names and the media entry being modified to the type's route", async () => {
    mockFetch([]);
    const { run } = mountHook();
    await expect(run("tv-show", { tv_name_en: "Breaking Bad" }, "self-id")).resolves.toBe(true);

    const [url, options] = fetch.mock.calls[0];
    expect(url).toBe("/api/tv-shows/name-matches");
    expect(options.method).toBe("POST");
    expect(JSON.parse(options.body)).toEqual({
      names: { tv_name_cn: null, tv_name_en: "Breaking Bad", tv_name_alt: null },
      exclude_id: "self-id",
    });
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("lists the matches with franchise and season, and Proceed Anyway answers true", async () => {
    mockFetch([MATCH]);
    const user = userEvent.setup();
    const { run } = mountHook();
    const answer = run("tv-show", { tv_name_en: "breaking bad" });

    await screen.findByRole("dialog");
    expect(screen.getByText("Breaking Bad")).toBeTruthy();
    expect(screen.getByText("Breaking Bad Universe")).toBeTruthy();
    expect(screen.getByText("S2")).toBeTruthy();
    await user.click(screen.getByRole("button", { name: "Proceed Anyway" }));

    await expect(answer).resolves.toBe(true);
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  });

  it("Cancel answers false", async () => {
    mockFetch([MATCH]);
    const user = userEvent.setup();
    const { run } = mountHook();
    const answer = run("anime", { anime_name_en: "Breaking Bad" });

    await screen.findByRole("dialog");
    await user.click(screen.getByRole("button", { name: "Cancel" }));
    await expect(answer).resolves.toBe(false);
  });

  it("a failed check lets the save go on", async () => {
    mockFetch({ detail: "boom" }, false);
    const { run } = mountHook();
    await expect(run("anime", { anime_name_en: "X" })).resolves.toBe(true);
    expect(screen.queryByRole("dialog")).toBeNull();
  });
});
