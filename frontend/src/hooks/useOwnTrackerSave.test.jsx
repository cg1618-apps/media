// A detail page's own tracker save keeps anime's cumulative episode count in
// step with episodes finished: at once (the optimistic fold) and after the
// answer.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, renderHook } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { useOwnTrackerSave } from "./useOwnTrackerSave";

vi.mock("../contexts/AuthContext", () => ({
  useAuth: () => ({ isAdmin: false, has: () => true }),
}));
vi.mock("./useToast", () => ({ useToast: () => ({ showToast: vi.fn() }) }));

afterEach(() => vi.unstubAllGlobals());

describe("useOwnTrackerSave", () => {
  it("recomputes the cumulative count as soon as episodes finished change", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(() =>
        Promise.resolve({
          ok: true,
          status: 200,
          json: () => Promise.resolve({ watching_status: "Watching", ep_fin: 5 }),
        }),
      ),
    );
    const entry = { system_id: "a1", ep_previous: 12, ep_fin: 4, cum_ep_fin: 16, watching_status: "Watching" };
    const states = [];
    const setEntry = vi.fn((next) => states.push(typeof next === "function" ? next(entry) : next));
    const client = new QueryClient();
    const wrapper = ({ children }) => (
      <QueryClientProvider client={client}>{children}</QueryClientProvider>
    );
    const { result } = renderHook(
      () =>
        useOwnTrackerSave("anime", {
          entry,
          setEntry,
          setMediaItem: vi.fn(),
          fetchMediaItem: vi.fn(),
        }),
      { wrapper },
    );
    await act(async () => {
      await result.current.saveOwn({ ep_fin: 5 });
    });
    expect(states.map((s) => s.cum_ep_fin)).toEqual([17, 17]);
  });
});
