// Frontend: the Control Center's media entries short of a tier. A gated type
// the session cannot see stays out; marking a field drops it from the row.
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import ShortOfTierList, { markRow } from "./ShortOfTierList";

let auth = { visibleGatedTypes: [] };
vi.mock("../../contexts/AuthContext", () => ({ useAuth: () => auth }));

const fetchJson = vi.fn();
vi.mock("../../api/client", () => ({
  fetchJson: (...args) => fetchJson(...args),
  jsonBody: (body) => ({ body: JSON.stringify(body) }),
}));

const entries = [
  {
    system_id: "a1",
    media_type: "anime",
    name: "An Anime",
    tier: "Sufficient",
    missing: [
      { key: "mal_link", label: "MAL Link" },
      { key: "cast", label: "Cast" },
      { key: "release_date_jp", label: "Release Date JP", lacks_day: true },
    ],
    marks: [],
  },
  {
    system_id: "h1",
    media_type: "h-comic",
    name: "A Gated One",
    tier: "Minimum",
    missing: [{ key: "dlsite_link_jp", label: "DLsite Link (JP)" }],
    marks: [],
  },
];

function show() {
  return render(
    <MemoryRouter>
      <ShortOfTierList />
    </MemoryRouter>,
  );
}

beforeEach(() => {
  fetchJson.mockReset();
  fetchJson.mockImplementation((url) =>
    url.includes("short-of-tier")
      ? Promise.resolve({ tier: "Complete", count: 2, entries })
      : Promise.resolve({ marks: ["mal_link"] }),
  );
});

describe("ShortOfTierList", () => {
  it("hides a gated type from a session that cannot see it", async () => {
    auth = { visibleGatedTypes: [] };
    show();
    expect(await screen.findByText("An Anime")).toBeTruthy();
    expect(screen.queryByText("A Gated One")).toBeNull();
  });

  it("shows it to a session that can", async () => {
    auth = { visibleGatedTypes: ["h-comic"] };
    show();
    expect(await screen.findByText("A Gated One")).toBeTruthy();
  });

  it("says which date lacks a day", async () => {
    auth = { visibleGatedTypes: [] };
    show();
    expect(await screen.findByText("Release Date JP (no day)")).toBeTruthy();
    expect(screen.getByText("MAL Link")).toBeTruthy();
  });

  it("marks a field and drops it from the row", async () => {
    auth = { visibleGatedTypes: [] };
    show();
    await screen.findByText("An Anime");
    fireEvent.click(
      screen.getByRole("button", { name: "Mark MAL Link of An Anime as does not exist" }),
    );
    await waitFor(() => expect(screen.queryByText("MAL Link")).toBeNull());
    const [url, options] = fetchJson.mock.calls.at(-1);
    expect(url).toContain("/completeness/anime/a1/marks");
    expect(JSON.parse(options.body)).toEqual({ fields: ["mal_link"] });
    expect(screen.getByText("Cast")).toBeTruthy();
  });
});

describe("markRow", () => {
  it("drops a media entry left needing nothing", () => {
    expect(markRow([entries[1]], "h1", "dlsite_link_jp", ["dlsite_link_jp"])).toEqual([]);
  });
});
