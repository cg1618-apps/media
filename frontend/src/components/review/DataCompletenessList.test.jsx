// Frontend: the Control Center's Data Completeness list - every media entry
// in its tier's section. A gated type the session cannot see stays out;
// marking a field refetches that one row and moves it to its new tier.
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import DataCompletenessList, { moveRow } from "./DataCompletenessList";

let auth = { visibleGatedTypes: [] };
vi.mock("../../contexts/AuthContext", () => ({ useAuth: () => auth }));

const fetchJson = vi.fn();
vi.mock("../../api/client", () => ({
  fetchJson: (...args) => fetchJson(...args),
  jsonBody: (body) => ({ body: JSON.stringify(body) }),
}));

const TIERS = ["Complete", "Sufficient", "Temporarily complete", "Minimum", "Incomplete"];

const anime = {
  system_id: "a1",
  media_type: "anime",
  name: "An Anime",
  tier: "Incomplete",
  needs: [
    { tier: "Complete", fields: [{ key: "mal_link", label: "MAL Link", lacks_day: false }] },
    {
      tier: "Minimum",
      fields: [
        { key: "mal_link", label: "MAL Link", lacks_day: false },
        { key: "release_date_jp", label: "Release Date JP", lacks_day: true },
      ],
    },
  ],
  marks: [],
};
const gated = {
  system_id: "h1",
  media_type: "h-comic",
  name: "A Gated One",
  tier: "Incomplete",
  needs: [{ tier: "Minimum", fields: [{ key: "dlsite_link_jp", label: "DLsite Link", lacks_day: false }] }],
  marks: [],
};
const done = {
  system_id: "c1",
  media_type: "movie",
  name: "A Complete Movie",
  tier: "Complete",
  needs: [],
  marks: [],
};
const lifted = {
  ...anime,
  tier: "Minimum",
  needs: [{ tier: "Complete", fields: [{ key: "cast", label: "Cast", lacks_day: false }] }],
  marks: ["mal_link"],
};

function listed({ counts = {}, sections } = {}) {
  return {
    page_size: 50,
    counts: { Complete: 1, Sufficient: 0, "Temporarily complete": 0, Minimum: 0, Incomplete: 2, ...counts },
    sections: sections ?? TIERS.map((tier) => ({
      tier,
      page: 1,
      entries: tier === "Complete" ? [done] : tier === "Incomplete" ? [anime, gated] : [],
    })),
  };
}

function show() {
  return render(
    <MemoryRouter>
      <DataCompletenessList />
    </MemoryRouter>,
  );
}

function section(tier) {
  return screen.getByRole("region", { name: tier });
}

beforeEach(() => {
  auth = { visibleGatedTypes: [] };
  fetchJson.mockReset();
  fetchJson.mockImplementation((url) => {
    if (url.endsWith("/marks")) return Promise.resolve({ marks: ["mal_link"] });
    if (url.includes("/check/completeness/")) return Promise.resolve(lifted);
    return Promise.resolve(listed());
  });
});

describe("DataCompletenessList", () => {
  it("shows a section per tier with its count, Complete collapsed", async () => {
    show();
    expect(await screen.findByText("An Anime")).toBeTruthy();
    for (const tier of TIERS) expect(section(tier)).toBeTruthy();
    const complete = screen.getByRole("button", { name: /Complete\s*1/ });
    expect(complete.getAttribute("aria-expanded")).toBe("false");
    expect(screen.queryByText("A Complete Movie")).toBeNull();
    fireEvent.click(complete);
    expect(screen.getByText("A Complete Movie")).toBeTruthy();
  });

  it("hides a gated type from a session that cannot see it", async () => {
    show();
    expect(await screen.findByText("An Anime")).toBeTruthy();
    expect(screen.queryByText("A Gated One")).toBeNull();
  });

  it("shows it to a session that can", async () => {
    auth = { visibleGatedTypes: ["h-comic"] };
    show();
    expect(await screen.findByText("A Gated One")).toBeTruthy();
  });

  it("names each tier above a row's own with what it needs", async () => {
    show();
    await screen.findByText("An Anime");
    const row = within(section("Incomplete")).getByRole("listitem", { name: "An Anime" });
    expect(within(row).getByText("Minimum")).toBeTruthy();
    expect(within(row).getByText("Release Date JP (no day)")).toBeTruthy();
  });

  it("marks a field and moves the row to the tier it now shows", async () => {
    show();
    await screen.findByText("An Anime");
    fireEvent.click(
      within(section("Incomplete")).getAllByRole("button", {
        name: "Mark MAL Link of An Anime as does not exist",
      })[0],
    );
    await waitFor(() =>
      expect(within(section("Minimum")).getByText("An Anime")).toBeTruthy(),
    );
    expect(within(section("Incomplete")).queryByText("An Anime")).toBeNull();
    const put = fetchJson.mock.calls.find(([url]) => url.endsWith("/marks"));
    expect(put[0]).toContain("/completeness/anime/a1/marks");
    expect(JSON.parse(put[1].body)).toEqual({ fields: ["mal_link"] });
    expect(fetchJson.mock.calls.at(-1)[0]).toBe("/api/data-control/check/completeness/anime/a1");
    expect(screen.getByRole("button", { name: /Minimum\s*1/ })).toBeTruthy();
    expect(screen.getByRole("button", { name: /Incomplete\s*1/ })).toBeTruthy();
  });

  it("filters by media type on the server", async () => {
    show();
    await screen.findByText("An Anime");
    fireEvent.change(screen.getByLabelText("Media type"), { target: { value: "manga" } });
    await waitFor(() =>
      expect(fetchJson.mock.calls.at(-1)[0]).toBe(
        "/api/data-control/check/completeness?media_type=manga",
      ),
    );
  });

  it("pages a section past its first fifty", async () => {
    fetchJson.mockImplementation((url) =>
      Promise.resolve(
        url.includes("page=2")
          ? listed({ counts: { Incomplete: 60 }, sections: [{ tier: "Incomplete", page: 2, entries: [] }] })
          : listed({ counts: { Incomplete: 60 } }),
      ),
    );
    show();
    await screen.findByText("An Anime");
    fireEvent.click(within(section("Incomplete")).getByRole("button", { name: "Next" }));
    await waitFor(() =>
      expect(fetchJson.mock.calls.at(-1)[0]).toBe(
        "/api/data-control/check/completeness?tier=Incomplete&page=2",
      ),
    );
    await waitFor(() => expect(screen.queryByText("An Anime")).toBeNull());
    expect(within(section("Incomplete")).getByText("Page 2 of 2")).toBeTruthy();
  });
});

describe("moveRow", () => {
  it("moves a row between sections and counts", () => {
    const state = {
      counts: { Minimum: 0, Incomplete: 1 },
      sections: {
        Minimum: { page: 1, entries: [] },
        Incomplete: { page: 1, entries: [anime] },
      },
    };
    const next = moveRow(state, "Incomplete", lifted);
    expect(next.counts).toEqual({ Minimum: 1, Incomplete: 0 });
    expect(next.sections.Incomplete.entries).toEqual([]);
    expect(next.sections.Minimum.entries).toEqual([lifted]);
  });

  it("replaces a row in place when its tier holds", () => {
    const state = {
      counts: { Incomplete: 1 },
      sections: { Incomplete: { page: 1, entries: [anime] } },
    };
    const same = { ...anime, marks: ["cast"] };
    const next = moveRow(state, "Incomplete", same);
    expect(next.counts).toEqual({ Incomplete: 1 });
    expect(next.sections.Incomplete.entries).toEqual([same]);
  });
});
