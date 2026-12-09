// Frontend: the data completeness tier on Modify. Opening a media entry shows
// its tier and a Does not exist button on a blank field of the table; marking
// one and pressing Save writes the marks after the media entry has saved.
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import Modify from "./Modify";
import * as notesApi from "../notes/api";

vi.mock("../notes/api");

const showToast = vi.fn();
vi.mock("../../hooks/useToast", () => ({
  useToast: () => ({ showToast }),
}));
vi.mock("../../contexts/AuthContext", () => ({
  useAuth: () => ({
    has: () => true,
    visibleGatedTypes: [],
    user: { username: "admin" },
  }),
}));

const ok = (body) =>
  Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve(body) });

// A media entry save needs a franchise (R1).
const entry = { system_id: "movie-1", movie_name_en: "A Movie", franchise_id: "f1" };

function answer(marks = []) {
  return {
    tier: "Minimum",
    tiers: ["Complete", "Sufficient", "Minimum", "Incomplete"],
    missing: { Complete: ["imdb_link"], Sufficient: ["imdb_link"], Minimum: [] },
    marks,
    condition_fields: [],
    fields: [
      {
        key: "imdb_link",
        label: "IMDb Link",
        tiers: ["Complete", "Sufficient"],
        condition: null,
        applies: true,
        filled: false,
        marked: marks.includes("imdb_link"),
      },
    ],
  };
}

function mockFetch() {
  return vi.fn((url, options = {}) => {
    const u = String(url);
    const method = options.method || "GET";
    if (method === "GET" && u.startsWith("/api/movies/?")) return ok([entry]);
    if (method === "PUT" && u === "/api/movies/movie-1") return ok(entry);
    if (u === "/api/completeness/movie/movie-1") return ok(answer());
    if (u === "/api/completeness/movie/movie-1/preview") {
      const { marks } = JSON.parse(options.body);
      return ok(answer(marks));
    }
    if (u === "/api/completeness/movie/movie-1/marks") {
      const { fields } = JSON.parse(options.body);
      return ok(answer(fields));
    }
    return ok([]);
  });
}

beforeEach(() => {
  showToast.mockReset();
  vi.mocked(notesApi.fetchSections).mockResolvedValue([]);
  vi.mocked(notesApi.fetchNotes).mockResolvedValue([]);
});

describe("Modify data completeness", () => {
  it("shows the tier, and saves a mark after the media entry", async () => {
    const fetchMock = mockFetch();
    vi.stubGlobal("fetch", fetchMock);
    const user = userEvent.setup();
    render(
      <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
        <MemoryRouter initialEntries={["/modify?type=movie&id=movie-1"]}>
          <Modify />
        </MemoryRouter>
      </QueryClientProvider>,
    );
    await screen.findByRole("button", { name: /save changes|save & replace/i });
    const tier = await screen.findByTestId("completeness-tier");
    expect(tier.textContent).toContain("Minimum");
    expect(tier.textContent).toContain("Sufficient needs");
    expect(tier.textContent).toContain("IMDb Link");

    await user.click(
      await screen.findByRole("button", { name: "Mark IMDb Link as does not exist" }),
    );
    expect(await screen.findByText("IMDb Link — does not exist")).toBeTruthy();

    await user.click(screen.getByRole("button", { name: /save changes|save & replace/i }));
    await waitFor(() =>
      expect(
        fetchMock.mock.calls.some(
          ([u, o]) => String(u).endsWith("/marks") && o?.method === "PUT",
        ),
      ).toBe(true),
    );
    const calls = fetchMock.mock.calls.map(([u, o]) => `${o?.method || "GET"} ${u}`);
    const saved = calls.indexOf("PUT /api/movies/movie-1");
    const marked = calls.indexOf("PUT /api/completeness/movie/movie-1/marks");
    expect(saved).toBeGreaterThan(-1);
    expect(marked).toBeGreaterThan(saved);
    const [, options] = fetchMock.mock.calls[marked];
    expect(JSON.parse(options.body)).toEqual({ fields: ["imdb_link"] });
    vi.unstubAllGlobals();
  });
});
