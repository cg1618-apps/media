// /options lists every choice list in four tiers: the closed enums and the
// entity records (Internal Keys), then system_option split as the Add / Modify
// sub-tabs split it - System Options, Tags, Common Options.
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import SystemOptions from "./SystemOptions";

const option = (category, value, extra = {}) => ({
  system_id: `${category}:${value}`,
  category,
  value,
  sort_order: 0,
  scopes: [],
  usages: [],
  aliases: [],
  ...extra,
});

// Platform's sort_order values repeat and skip, as the stored ones do: the #
// column must not echo them.
const PLATFORMS = Array.from({ length: 13 }, (_, i) =>
  option("Platform", `Platform ${String(i + 1).padStart(2, "0")}`, { sort_order: i < 5 ? 0 : i * 3 }),
);

const OPTIONS = [option("Genre Main", "奇幻"), ...PLATFORMS, option("Country", "Japan")];

const COUNTS = {
  person_roles: { director: 4, author: 2 },
  studios: 7,
  publishers: 3,
  characters: 9,
};

beforeEach(() => {
  vi.stubGlobal(
    "fetch",
    vi.fn((url) => {
      const body = String(url).startsWith("/api/options/record-counts")
        ? COUNTS
        : String(url).startsWith("/api/options/")
          ? OPTIONS
          : null;
      return Promise.resolve({ ok: body !== null, json: () => Promise.resolve(body) });
    }),
  );
});
afterEach(() => vi.unstubAllGlobals());

function renderPage() {
  render(
    <MemoryRouter>
      <SystemOptions />
    </MemoryRouter>,
  );
}

const tier = (id) => document.getElementById(id);

// The entities table's row whose Record cell reads `name`.
const entityRow = (name) =>
  [...tier("tier-1").querySelectorAll("tbody tr")].find(
    (tr) => tr.querySelector("td")?.textContent === name,
  );

describe("SystemOptions", () => {
  it("heads the four tiers in order", async () => {
    renderPage();
    const headings = screen.getAllByRole("heading", { level: 2 }).map((h) => h.textContent);
    expect(headings).toEqual(["Internal Keys", "System Options", "Tags", "Common Options"]);
  });

  it("puts each category in the tier its Add / Modify sub-tab names", async () => {
    renderPage();
    await waitFor(() => expect(screen.getByText("奇幻")).toBeInTheDocument());
    expect(within(tier("tier-2")).getByText("Platform 01")).toBeInTheDocument();
    expect(within(tier("tier-3")).getByText("奇幻")).toBeInTheDocument();
    expect(within(tier("tier-4")).getByText("Japan")).toBeInTheDocument();
    expect(within(tier("tier-2")).queryByText("奇幻")).toBeNull();
  });

  it("lists the entity records under Internal Keys, with their counts", async () => {
    renderPage();
    const records = (name) => entityRow(name).querySelectorAll("td")[4];
    await waitFor(() => expect(records("Publisher")).toHaveTextContent(/^3$/));
    expect(records("Studio")).toHaveTextContent(/^7$/);
    expect(records("Character")).toHaveTextContent(/^9$/);
    expect(records("Director")).toHaveTextContent(/^4$/);
  });

  it("leaves out a person role the server does not count", async () => {
    renderPage();
    // Until the counts arrive the served person_role list decides, and it may
    // name club; wait for the counts, or this passes or fails on timing.
    await waitFor(() =>
      expect(entityRow("Director")?.querySelectorAll("td")[4]).toHaveTextContent(/^4$/),
    );
    expect(entityRow("Club")).toBeUndefined();
  });

  it("carries none of the old page descriptions", () => {
    renderPage();
    expect(screen.queryByText(/Every choice list in the app/)).toBeNull();
    expect(screen.queryByText(/Values only humans read/)).toBeNull();
    expect(screen.queryByText(/Counts are of distinct records/)).toBeNull();
  });

  it("numbers each category's values by position, not by sort_order", async () => {
    renderPage();
    await waitFor(() => expect(screen.getByText("Platform 01")).toBeInTheDocument());
    const table = document.getElementById("opt-platform");
    const numbers = [...table.querySelectorAll("tbody tr")].map(
      (tr) => tr.querySelector("td").textContent,
    );
    expect(numbers).toEqual(["1", "2", "3", "4", "5", "6", "7", "8", "9", "10"]);
  });

  it("shows ten values of a long category and the rest in a Show all popup", async () => {
    renderPage();
    await waitFor(() => expect(screen.getByText("Platform 01")).toBeInTheDocument());
    const table = document.getElementById("opt-platform");
    expect(within(table).queryByText("Platform 11")).toBeNull();
    fireEvent.click(within(table).getByRole("button", { name: "Show all (13)" }));
    const dialog = screen.getByRole("dialog", { name: "Platform" });
    const rows = [...dialog.querySelectorAll("tbody tr")];
    expect(rows).toHaveLength(13);
    expect(rows[12].querySelector("td").textContent).toBe("13");
    expect(within(dialog).getByText("Platform 13")).toBeInTheDocument();
    fireEvent.click(within(dialog).getByRole("button", { name: "Close" }));
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("offers no Show all on a short category", async () => {
    renderPage();
    await waitFor(() => expect(screen.getByText("Japan")).toBeInTheDocument());
    const table = document.getElementById("opt-country");
    expect(within(table).queryByRole("button", { name: /Show all/ })).toBeNull();
  });
});
