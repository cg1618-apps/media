// One season, its anime grouped into sections by watching status.
//
// The thing worth pinning is the section split: an anime waiting for its
// season to air and one simply queued up are different intentions, so they
// get separate sections here as they do on the Next Season tab of /seasonal.
//
// Without a list (no self.list) the page is the catalogue's season instead:
// one grid, no status split, and no read of the viewer's own seasonal row.
import { render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { PageTitleProvider } from "../../contexts/PageTitleContext";
import SeasonalDetail from "./SeasonalDetail";

const auth = vi.hoisted(() => ({ held: new Set(["self.list"]) }));
vi.mock("../../contexts/AuthContext", () => ({
  useAuth: () => ({ isAdmin: false, has: (p) => auth.held.has(p) }),
}));
vi.mock("../../components/cards/MediaCard", () => ({
  default: ({ data }) => <div data-testid="media-card">{data.display_name}</div>,
}));
vi.mock("../../hooks/useToast", () => ({
  useToast: () => ({ showToast: vi.fn() }),
}));
vi.mock("../../components/tracker/DashboardCard", () => ({
  default: ({ anime }) => <div>{anime.display_name}</div>,
}));
vi.mock("../../components/info/RatingDistributionBlock", () => ({
  default: () => null,
}));

const SEASONAL = {
  seasonal_id: "SPR 2026",
  my_rating: null,
  entry_completed: 1,
  entry_watching: 0,
  entry_planned: 2,
  entry_dropped: 0,
};

function anime(id, name, status) {
  return {
    system_id: id,
    display_name: name,
    watching_status: status,
    franchise_id: null,
    my_rating: null,
  };
}

const ANIME = [
  anime("a1", "葬送的芙莉蓮", "Completed"),
  anime("a2", "藥師少女的獨語", "Watch When Airs"),
  anime("a3", "膽大黨", "Plan to Watch"),
];

function respond(url) {
  if (url.startsWith("/api/seasonal/")) return SEASONAL;
  if (url.startsWith("/api/anime/")) return ANIME;
  return [];
}

function renderAt(seasonalId = "SPR 2026") {
  return render(
    <QueryClientProvider client={new QueryClient()}>
      <MemoryRouter initialEntries={[`/seasonal/${encodeURIComponent(seasonalId)}`]}>
        <PageTitleProvider>
          <Routes>
            <Route path="/seasonal/:seasonal_id" element={<SeasonalDetail />} />
          </Routes>
        </PageTitleProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe("SeasonalDetail", () => {
  beforeEach(() => {
    auth.held = new Set(["self.list"]);
    vi.stubGlobal(
      "fetch",
      vi.fn(async (url) => ({ ok: true, status: 200, json: async () => respond(url) })),
    );
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("splits planned anime into Watch When Airs and Plan to Watch", async () => {
    renderAt();
    const headings = (
      await screen.findAllByRole("heading", { level: 2 })
    ).map((h) => h.textContent);
    expect(headings).toEqual(["Completed", "Watch When Airs", "Plan to Watch"]);
  });

  it("puts each anime under its own status's section", async () => {
    renderAt();
    const whenAirs = await screen.findByRole("heading", { level: 2, name: "Watch When Airs" });
    const planned = screen.getByRole("heading", { level: 2, name: "Plan to Watch" });
    expect(whenAirs.closest("section")).toHaveTextContent("藥師少女的獨語");
    expect(whenAirs.closest("section")).not.toHaveTextContent("膽大黨");
    expect(planned.closest("section")).toHaveTextContent("膽大黨");
    expect(planned.closest("section")).not.toHaveTextContent("藥師少女的獨語");
  });

  it("names the season in the browser tab as its heading does", async () => {
    renderAt();
    await waitFor(() => expect(document.title).toBe("SPR 2026"));
  });

  it("reads the viewer's own seasonal row with a list", async () => {
    renderAt();
    await screen.findAllByRole("heading", { level: 2 });
    const urls = fetch.mock.calls.map(([url]) => url);
    expect(urls).toContain(`/api/seasonal/${encodeURIComponent("SPR 2026")}`);
  });

  describe("without a list", () => {
    beforeEach(() => {
      auth.held = new Set();
    });

    it("shows every anime of the season in one grid, with no status split", async () => {
      renderAt();
      const cards = await screen.findAllByTestId("media-card");
      expect(cards.map((c) => c.textContent).sort()).toEqual(
        ["葬送的芙莉蓮", "藥師少女的獨語", "膽大黨"].sort(),
      );
      // The same anime carry the statuses the list version splits on (the
      // mirror above), so the absence is the page's and not the data's.
      expect(screen.queryByRole("heading", { level: 2, name: "Completed" })).toBeNull();
      expect(screen.queryByRole("heading", { level: 2, name: "Plan to Watch" })).toBeNull();
    });

    it("never reads the viewer's own seasonal row", async () => {
      renderAt();
      await screen.findAllByTestId("media-card");
      const urls = fetch.mock.calls.map(([url]) => url);
      expect(urls.some((u) => u.startsWith("/api/seasonal/"))).toBe(false);
      expect(urls.some((u) => u.startsWith("/api/franchise/"))).toBe(false);
    });
  });
});
