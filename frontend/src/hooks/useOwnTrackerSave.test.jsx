// A detail page's own tracker save keeps anime's cumulative episode count in
// step with episodes finished: at once (the optimistic fold) and after the
// answer.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, renderHook } from "@testing-library/react";
import { useState } from "react";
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

  // Two quick + clicks: the second PUT waits for the first, and the first's
  // answer (ep_fin 5) must not pull the count back under the second click (6).
  function trackerPage(initial) {
    const client = new QueryClient();
    const wrapper = ({ children }) => (
      <QueryClientProvider client={client}>{children}</QueryClientProvider>
    );
    const seen = [];
    const view = renderHook(
      () => {
        const [entry, setEntry] = useState(initial);
        seen.push(entry);
        const save = useOwnTrackerSave("anime", {
          entry,
          setEntry,
          setMediaItem: vi.fn(),
          fetchMediaItem: vi.fn(),
        });
        return { entry, save };
      },
      { wrapper },
    );
    return { ...view, seen };
  }

  function stubPuts(answers) {
    const pending = [];
    vi.stubGlobal(
      "fetch",
      vi.fn((url, init) => {
        if (init?.method === "PUT") {
          return new Promise((resolve) => {
            pending.push(() =>
              resolve({ ok: true, status: 200, json: () => Promise.resolve(answers.shift()) }),
            );
          });
        }
        return Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve(answers.shift()) });
      }),
    );
    return pending;
  }

  const puts = () => fetch.mock.calls.filter(([, init]) => init?.method === "PUT");

  it("sends quick steps one at a time and keeps the last step's count", async () => {
    const pending = stubPuts([
      { watching_status: "Active Watching", ep_fin: 5 },
      { watching_status: "Active Watching", ep_fin: 6 },
    ]);
    const entry = { system_id: "a2", ep_previous: 0, ep_fin: 4, ep_total: 12, watching_status: "Active Watching" };
    const { result, seen } = trackerPage(entry);

    let one;
    let two;
    act(() => {
      one = result.current.save.saveOwn({ ep_fin: result.current.entry.ep_fin + 1 });
    });
    act(() => {
      two = result.current.save.saveOwn({ ep_fin: result.current.entry.ep_fin + 1 });
    });
    expect(result.current.entry.ep_fin).toBe(6);
    await act(async () => {});
    expect(puts()).toHaveLength(1);

    const afterSecondClick = seen.length;
    await act(async () => {
      pending[0]();
      await one;
    });
    expect(puts()).toHaveLength(2);
    expect(puts().map(([, init]) => JSON.parse(init.body).ep_fin)).toEqual([5, 6]);

    await act(async () => {
      pending[1]();
      await two;
    });
    expect(result.current.entry.ep_fin).toBe(6);
    expect(seen.slice(afterSecondClick).map((e) => e.ep_fin)).not.toContain(5);
  });

  it("still applies a single step's answer, such as the row the server finished", async () => {
    const pending = stubPuts([
      { watching_status: "Completed", ep_fin: 12 },
      { system_id: "a3", ep_previous: 0, ep_fin: 12, ep_total: 12, watching_status: "Completed" },
    ]);
    const entry = { system_id: "a3", ep_previous: 0, ep_fin: 11, ep_total: 12, watching_status: "Active Watching" };
    const { result } = trackerPage(entry);

    let one;
    act(() => {
      one = result.current.save.saveOwn({ ep_fin: 12 });
    });
    expect(result.current.entry.watching_status).toBe("Active Watching");
    await act(async () => {});
    await act(async () => {
      pending[0]();
      await one;
    });
    expect(result.current.entry.watching_status).toBe("Completed");
    expect(result.current.entry.ep_fin).toBe(12);
  });
});
