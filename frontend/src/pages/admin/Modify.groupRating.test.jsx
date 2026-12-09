// Frontend: Modify edits the viewer's own rating and expectation of a
// collection, franchise or series.
//
// Both are kept per account, and travel in the group's one save: PUT
// /api/<tier>/{id} carries them under `rating` ({my_rating?, expectation?},
// only what changed from the row as loaded), and only for a viewer who keeps
// a list (self.list) - who is also the only one the fields are drawn for.
// Nothing is sent to /api/me/ratings.
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import Modify from "./Modify";
import * as notesApi from "../notes/api";

vi.mock("../notes/api");

const showToast = vi.fn();
vi.mock("../../hooks/useToast", () => ({
  useToast: () => ({ showToast }),
}));

// Whether the viewer keeps a list (self.list). Everything else is held, so
// the page is the admin's either way and only the rating gate moves.
const viewer = { keepsList: true };
vi.mock("../../contexts/AuthContext", () => ({
  useAuth: () => ({
    has: (permission) => permission !== "self.list" || viewer.keepsList,
    visibleGatedTypes: [],
    user: { username: "admin" },
    modes: [],
  }),
}));

const ok = (body) =>
  Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve(body) });
const failed = () =>
  Promise.resolve({
    ok: false,
    status: 500,
    statusText: "Server Error",
    json: () => Promise.resolve({ detail: "boom" }),
  });

const TIERS = {
  collection: {
    listPath: "/api/collection",
    entry: {
      system_id: "c1",
      collection_name_en: "Marvel",
      my_rating: "B",
      collection_expectation: "Medium",
    },
    noun: "Collection",
  },
  franchise: {
    listPath: "/api/franchise",
    entry: {
      system_id: "c1",
      franchise_name_en: "Avengers",
      franchise_type: "Anime",
      my_rating: "B",
      franchise_expectation: "High",
    },
    noun: "Franchise",
  },
  series: {
    listPath: "/api/series",
    // A series save refuses one with no franchise, so it has one.
    entry: {
      system_id: "c1",
      series_name_en: "Saga",
      franchise_id: "f1",
      my_rating: "B",
      series_expectation: "Medium",
    },
    noun: "Series",
  },
};

const savePath = (tier) => `${TIERS[tier].listPath}/c1`;

function mockFetch(tier, { saveFails = false } = {}) {
  const { listPath, entry } = TIERS[tier];
  return vi.fn((url, options = {}) => {
    const u = String(url);
    const method = options.method || "GET";
    if (method === "PUT" && u === savePath(tier)) {
      if (saveFails) return failed();
      // The save answers the row with the stored rating.
      const { rating = {}, ...columns } = JSON.parse(options.body);
      return ok({
        ...entry,
        ...columns,
        ...("my_rating" in rating ? { my_rating: rating.my_rating } : {}),
        ...("expectation" in rating ? { [`${tier}_expectation`]: rating.expectation } : {}),
      });
    }
    if (method === "GET" && u.startsWith(`${listPath}/?`)) return ok([entry]);
    if (method === "GET" && u.startsWith("/api/franchise/?"))
      return ok([{ system_id: "f1", franchise_name_en: "Parent" }]);
    return ok([]);
  });
}

function mount(tier) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[`/modify?type=${tier}&id=c1`]}>
        <Modify />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

const callsTo = (fetchMock, method, path) =>
  fetchMock.mock.calls.filter(
    ([url, opts]) => String(url) === path && (opts?.method || "GET") === method,
  );
const savedBody = (fetchMock, tier) =>
  JSON.parse(callsTo(fetchMock, "PUT", savePath(tier))[0][1].body);
const ratingRequests = (fetchMock) =>
  fetchMock.mock.calls.filter(([url]) => String(url).startsWith("/api/me/ratings"));

beforeEach(() => {
  showToast.mockReset();
  viewer.keepsList = true;
  vi.mocked(notesApi.fetchSections).mockResolvedValue([]);
  vi.mocked(notesApi.fetchNotes).mockResolvedValue([]);
  vi.stubGlobal("scrollTo", vi.fn());
});

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("Modify franchise — rating and expectation are the viewer's own", () => {
  it("draws both, loaded from the row, for a viewer who keeps a list", async () => {
    vi.stubGlobal("fetch", mockFetch("franchise"));
    mount("franchise");

    expect(await screen.findByLabelText("My Rating")).toHaveValue("B");
    expect(screen.getByLabelText("Expectation")).toHaveValue("High");
  });

  it("draws neither for a viewer without a list", async () => {
    viewer.keepsList = false;
    vi.stubGlobal("fetch", mockFetch("franchise"));
    mount("franchise");

    // The form is up (its name field holds the row) before the absence is read.
    expect(await screen.findByDisplayValue("Avengers")).toBeInTheDocument();
    expect(screen.queryByLabelText("My Rating")).not.toBeInTheDocument();
    expect(screen.queryByLabelText("Expectation")).not.toBeInTheDocument();
  });

  it("sends a changed rating and expectation under `rating` in the one PUT", async () => {
    const fetchMock = mockFetch("franchise");
    vi.stubGlobal("fetch", fetchMock);
    const user = userEvent.setup();
    mount("franchise");

    await user.selectOptions(await screen.findByLabelText("My Rating"), "S");
    await user.selectOptions(screen.getByLabelText("Expectation"), "Highest");
    await user.click(screen.getByRole("button", { name: /save changes/i }));

    await waitFor(() =>
      expect(callsTo(fetchMock, "PUT", savePath("franchise"))).toHaveLength(1),
    );
    const body = savedBody(fetchMock, "franchise");
    expect(body.rating).toEqual({ my_rating: "S", expectation: "Highest" });
    // The rating is the editor's own, never a column of the franchise.
    expect(body).not.toHaveProperty("my_rating");
    expect(body).not.toHaveProperty("franchise_expectation");
    expect(body).not.toHaveProperty("expectation");
    expect(callsTo(fetchMock, "PATCH", savePath("franchise"))).toHaveLength(0);
    expect(ratingRequests(fetchMock)).toHaveLength(0);
  });

  it("sends only the key that changed", async () => {
    const fetchMock = mockFetch("franchise");
    vi.stubGlobal("fetch", fetchMock);
    const user = userEvent.setup();
    mount("franchise");

    await user.selectOptions(await screen.findByLabelText("Expectation"), "");
    await user.click(screen.getByRole("button", { name: /save changes/i }));

    await waitFor(() =>
      expect(callsTo(fetchMock, "PUT", savePath("franchise"))).toHaveLength(1),
    );
    expect(savedBody(fetchMock, "franchise").rating).toEqual({ expectation: null });
  });

  it("sends no rating when neither changed, and says the franchise updated", async () => {
    const fetchMock = mockFetch("franchise");
    vi.stubGlobal("fetch", fetchMock);
    const user = userEvent.setup();
    mount("franchise");

    await screen.findByLabelText("My Rating");
    await user.click(screen.getByRole("button", { name: /save changes/i }));

    await waitFor(() =>
      expect(callsTo(fetchMock, "PUT", savePath("franchise"))).toHaveLength(1),
    );
    await waitFor(() =>
      expect(showToast).toHaveBeenCalledWith("success", "Franchise updated successfully."),
    );
    expect(savedBody(fetchMock, "franchise")).not.toHaveProperty("rating");
    expect(ratingRequests(fetchMock)).toHaveLength(0);
  });

  it("sends no rating for a viewer without a list", async () => {
    viewer.keepsList = false;
    const fetchMock = mockFetch("franchise");
    vi.stubGlobal("fetch", fetchMock);
    const user = userEvent.setup();
    mount("franchise");

    await screen.findByDisplayValue("Avengers");
    await user.click(screen.getByRole("button", { name: /save changes/i }));

    await waitFor(() =>
      expect(callsTo(fetchMock, "PUT", savePath("franchise"))).toHaveLength(1),
    );
    expect(savedBody(fetchMock, "franchise")).not.toHaveProperty("rating");
  });

  it("a refused save says why, and nothing claims it saved", async () => {
    const fetchMock = mockFetch("franchise", { saveFails: true });
    vi.stubGlobal("fetch", fetchMock);
    const user = userEvent.setup();
    mount("franchise");

    await user.selectOptions(await screen.findByLabelText("My Rating"), "S");
    await user.click(screen.getByRole("button", { name: /save changes/i }));

    await waitFor(() => expect(showToast).toHaveBeenCalledWith("error", "boom"));
    expect(showToast).not.toHaveBeenCalledWith("success", expect.anything());
    expect(ratingRequests(fetchMock)).toHaveLength(0);
  });
});

describe.each(["collection", "series"])("Modify %s — the viewer's own rating", (tier) => {
  it("draws both, loaded from the row, and sends what changed in the one PUT", async () => {
    const fetchMock = mockFetch(tier);
    vi.stubGlobal("fetch", fetchMock);
    const user = userEvent.setup();
    mount(tier);

    const rating = await screen.findByLabelText("My Rating");
    expect(rating).toHaveValue("B");
    expect(screen.getByLabelText("Expectation")).toHaveValue("Medium");

    await user.selectOptions(rating, "A+");
    await user.selectOptions(screen.getByLabelText("Expectation"), "Highest");
    await user.click(screen.getByRole("button", { name: /save changes/i }));

    await waitFor(() => expect(callsTo(fetchMock, "PUT", savePath(tier))).toHaveLength(1));
    expect(savedBody(fetchMock, tier).rating).toEqual({ my_rating: "A+", expectation: "Highest" });
    expect(ratingRequests(fetchMock)).toHaveLength(0);
    // The saved rating survives the form reloading from the saved row (a
    // series save does reload it).
    await waitFor(() =>
      expect(showToast).toHaveBeenCalledWith(
        "success",
        `${TIERS[tier].noun} updated successfully.`,
      ),
    );
    expect(screen.getByLabelText("My Rating")).toHaveValue("A+");
    expect(screen.getByLabelText("Expectation")).toHaveValue("Highest");
  });

  it("draws no rating for a viewer without a list", async () => {
    viewer.keepsList = false;
    vi.stubGlobal("fetch", mockFetch(tier));
    mount(tier);

    expect(
      await screen.findByDisplayValue(TIERS[tier].entry[`${tier}_name_en`]),
    ).toBeInTheDocument();
    expect(screen.queryByLabelText("My Rating")).not.toBeInTheDocument();
    expect(screen.queryByLabelText("Expectation")).not.toBeInTheDocument();
  });
});
