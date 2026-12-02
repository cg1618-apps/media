// /aliases: every value of an aliased category, with or without a conversion,
// and no scopes column.
import { render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import Aliases from "./Aliases";

const OPTIONS = [
  {
    system_id: "1",
    category: "Game Platform",
    value: "Mobile",
    family: null,
    scopes: ["game"],
    aliases: [],
  },
  {
    system_id: "2",
    category: "Game Platform",
    value: "Android",
    family: "Mobile",
    scopes: ["game"],
    aliases: [{ source: "igdb", value: "Android" }],
  },
  {
    system_id: "3",
    category: "Game Platform",
    value: "PS4",
    family: "PlayStation",
    scopes: ["game"],
    aliases: [{ source: "igdb", value: "PlayStation 4" }],
  },
];

const BLOCKED = [{ id: 9, source: "mal", value: "Award Winning", media_types: ["anime", "manga"] }];

beforeEach(() => {
  vi.stubGlobal(
    "fetch",
    vi.fn((url) =>
      Promise.resolve({
        ok: true,
        json: () => Promise.resolve(String(url).includes("/api/aliases/blocked") ? BLOCKED : OPTIONS),
      }),
    ),
  );
});
afterEach(() => vi.unstubAllGlobals());

function renderPage() {
  render(
    <MemoryRouter>
      <Aliases />
    </MemoryRouter>,
  );
}

// The table row whose first cell reads `text`.
const rowOf = (text) =>
  [...document.querySelectorAll("tbody tr")].find(
    (tr) => tr.querySelector("td")?.textContent === text,
  );

describe("Aliases", () => {
  it("lists a value with no conversion as a row of its own", async () => {
    renderPage();
    await waitFor(() => expect(screen.getByText("PlayStation 4")).toBeInTheDocument());
    const unconverted = screen.getByText("No conversion — set by hand").closest("tr");
    expect(unconverted).toHaveTextContent("Mobile");
  });

  it("shows a console stored with its main platform, without repeating the API's name", async () => {
    renderPage();
    await waitFor(() => expect(screen.getByText("PlayStation 4")).toBeInTheDocument());
    expect(rowOf("PlayStation 4")).toHaveTextContent("PlayStation, PS4");
    const android = rowOf("Android").querySelectorAll("td");
    expect(android[1]).toHaveTextContent(/^Mobile$/);
  });

  it("explains the two stored values before the Game Platform table", async () => {
    renderPage();
    await waitFor(() =>
      expect(screen.getByText(/A console is stored together with its main platform/)).toBeInTheDocument(),
    );
  });

  it("draws no scopes column", async () => {
    renderPage();
    await waitFor(() => expect(screen.getByText("PlayStation 4")).toBeInTheDocument());
    expect(screen.queryByText("Scopes")).toBeNull();
    expect(screen.queryByText("game")).toBeNull();
  });
});

describe("Aliases: types and blocks", () => {
  it("names the types a conversion covers", async () => {
    renderPage();
    await waitFor(() => expect(rowOf("PlayStation 4")).toBeTruthy());
    const cells = rowOf("PlayStation 4").querySelectorAll("td");
    expect(cells[cells.length - 1].textContent).toBe("every type");
  });

  it("lists every blocked value with the types it is blocked on", async () => {
    renderPage();
    await waitFor(() => expect(screen.getByText("Award Winning")).toBeInTheDocument());
    const row = screen.getByText("Award Winning").closest("tr");
    expect(row.textContent).toContain("anime, manga");
  });
});
