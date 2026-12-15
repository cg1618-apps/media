// Frontend: the Control Center's Calculate & Fix box.
//
// Pins the three groups: Calculate All and the catalogue-wide reviews, the
// runs, the checks - and no Sync Cast or CN Display Names button, both being
// Calculate All steps only. Remove Uncast Characters: the list opens all
// ticked, and the remove call names only what is still ticked. Game Price
// Checks opens both list-price lists in one pop-up: Free Games With a List
// Price opens all ticked and zeroes only what is still ticked, Bought Copies
// Without a List Price only lists, and both leave out an h-game row for a
// session that may not see the type. The page frame: its title, the one top
// link (Data History), Exchange Rates below the announcements, and the Data
// Control Log, whose Details popup lists each operation a run ran.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render as rtlRender, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import Admin from "./Admin";

// The Announcement & Notes card reads the ["announcements"] query, so every
// render needs a client; a fresh one per render keeps tests independent.
function render(ui) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return rtlRender(<QueryClientProvider client={client}>{ui}</QueryClientProvider>);
}

const showToast = vi.fn();
vi.mock("../../hooks/useToast", () => ({ useToast: () => ({ showToast }) }));
// The pending-registrations panel has its own test and needs a query client.
vi.mock("./PendingRegistrations", () => ({ default: () => null }));
// Every permission by default; a test narrows `held` to drop one.
const session = vi.hoisted(() => ({ held: null }));
vi.mock("../../contexts/AuthContext", () => ({
  useAuth: () => ({
    has: (p) => (session.held ? session.held.includes(p) : true),
    visibleGatedTypes: [],
  }),
}));

const UNCAST_SCAN = "/api/data-control/check/uncast-characters";
const UNCAST_REMOVE = "/api/data-control/calculate/remove-uncast-characters";
const FREE_SCAN = "/api/data-control/check/free-games-with-list-price";
const FREE_ZERO = "/api/data-control/calculate/zero-free-games-list-price";
const BOUGHT_SCAN = "/api/data-control/check/bought-copies-without-list-price";
const LOGS = "/api/system/logs";
const PULL_AREAS = "/api/data-control/pull/areas";
const AREAS = [
  { key: "anime", label: "Anime", tabs: ["Media", "Anime"] },
  { key: "groups", label: "Groups", tabs: ["Collection", "Franchise", "Series"] },
];

// A Fill All run with two operations, and a single Sync Cast. The run's
// operations are only in its own read, so the popup has to fetch them.
const LOG_ROWS = [
  {
    id: 7, parent_id: null, action_main: "Fill", action_specific: "Fill All",
    type: "Manual", status: "Failed", rows_added: 0, rows_updated: 3,
    rows_deleted: 0, error_message: "IGDB down", details_json: null,
    timestamp: "2026-11-26T10:00:00", child_count: 2,
  },
  {
    id: 9, parent_id: null, action_main: "Calculate", action_specific: "Sync Cast",
    type: "Manual", status: "Success", rows_added: 0, rows_updated: 0,
    rows_deleted: 0, error_message: null, details_json: null,
    timestamp: "2026-11-26T11:00:00", child_count: 0,
  },
];
// Every run the server counts, beyond the page it sent.
const LOG_TOTAL = 23;
const RUN_DETAIL = {
  ...LOG_ROWS[0],
  children: [
    {
      id: 5, parent_id: 7, action_main: "Fill", action_specific: "Fill Anime",
      type: "Manual", status: "Success", rows_added: 0, rows_updated: 3,
      rows_deleted: 0, error_message: null, details_json: null,
      timestamp: "2026-11-26T09:40:00", child_count: 0,
    },
    {
      id: 6, parent_id: 7, action_main: "Fill", action_specific: "Fill Game",
      type: "Manual", status: "Failed", rows_added: 0, rows_updated: 0,
      rows_deleted: 0, error_message: "IGDB down", details_json: null,
      timestamp: "2026-11-26T09:55:00", child_count: 0,
    },
  ],
};

// The h-game rows are load-bearing: the mocked session sees no gated type, so
// without one in each payload the hiding would be asserted over nothing.
const FREE_ROWS = [
  {
    system_id: "g1", public_id: 11, media_type: "game", name: "Honkai: Star Rail",
    price_original_us: null, price_original_jp: null, price_original_tw: null,
    storefronts: ["Other"],
  },
  {
    system_id: "g2", public_id: 12, media_type: "game", name: "Teamfight Tactics",
    price_original_us: "9.99", price_original_jp: null, price_original_tw: null,
    storefronts: ["Other"],
  },
  {
    system_id: "h1", public_id: 13, media_type: "h-game", name: "Hidden Free H",
    price_original_us: null, price_original_jp: null, price_original_tw: null,
    storefronts: ["Steam"],
  },
];
const BOUGHT_ROWS = [
  {
    copy_id: "c1", system_id: "g3", public_id: 21, media_type: "game",
    name: "Mario Kart 8", storefront: "Nintendo eShop", copy_format: "Digital",
    price_paid: "59.99", price_currency: "USD",
  },
  {
    copy_id: "c2", system_id: "h2", public_id: 22, media_type: "h-game",
    name: "Hidden Bought H", storefront: "Other", copy_format: "Digital",
    price_paid: null, price_currency: null,
  },
];

let fetchMock;
// Every confirm the page asks is answered yes unless a test says otherwise.
let confirmMock;

beforeEach(() => {
  showToast.mockReset();
  confirmMock = vi.fn(() => true);
  vi.stubGlobal("confirm", confirmMock);
  fetchMock = vi.fn(async (url) => {
    if (url === UNCAST_SCAN) {
      return {
        ok: true,
        json: async () => ({
          status: "success",
          count: 2,
          characters: [
            { system_id: "a", public_id: 1, name: "Asuna", identity_count: 0, has_photo: true },
            {
              system_id: "b", public_id: 2, name: "Kirito", identity_count: 2,
              identities: ["Black Swordsman", "Kirigaya Kazuto"], has_photo: false,
            },
          ],
        }),
      };
    }
    if (url === UNCAST_REMOVE) {
      return {
        ok: true,
        json: async () => ({ status: "success", message: "Removed 1 uncast character." }),
      };
    }
    if (url === FREE_SCAN) {
      return {
        ok: true,
        json: async () => ({ status: "success", count: 3, entries: FREE_ROWS }),
      };
    }
    if (url === FREE_ZERO) {
      return {
        ok: true,
        json: async () => ({
          status: "success",
          message: "Set the list price to 0 on 1 free game.",
        }),
      };
    }
    if (url === BOUGHT_SCAN) {
      return {
        ok: true,
        json: async () => ({ status: "success", count: 2, copies: BOUGHT_ROWS }),
      };
    }
    if (url.startsWith(`${LOGS}?`)) {
      return {
        ok: true,
        headers: { get: (name) => (name === "X-Total-Count" ? String(LOG_TOTAL) : null) },
        json: async () => LOG_ROWS,
      };
    }
    if (url === PULL_AREAS) {
      return { ok: true, json: async () => AREAS };
    }
    if (url === `${LOGS}/7`) {
      return { ok: true, json: async () => RUN_DETAIL };
    }
    if (url === `${LOGS}/9`) {
      return { ok: true, json: async () => ({ ...LOG_ROWS[1], children: [] }) };
    }
    // Everything else the page loads on mount: season, announcements, rates.
    return { ok: true, json: async () => [] };
  });
  vi.stubGlobal("fetch", fetchMock);
});

afterEach(() => {
  vi.unstubAllGlobals();
  session.held = null;
});

describe("Control Center announcements", () => {
  // The editor asks manage.announcements, not the page's manage.pipelines.
  // The refusal holds manage.pipelines (the page is drawn: Calculate All is
  // there), so the missing editor is its own gate's doing; the admin's set,
  // which holds both, is the mirror.
  it("draws no announcement editor without manage.announcements", async () => {
    session.held = ["manage.pipelines"];
    render(
      <MemoryRouter>
        <Admin />
      </MemoryRouter>,
    );
    expect(screen.getByRole("button", { name: /Calculate All/ })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Add announcement" })).toBeNull();
    await waitFor(() => expect(fetchMock).toHaveBeenCalled());
  });

  it("draws it for the admin, who holds manage.announcements", async () => {
    session.held = ["admin.authz", "manage.pipelines", "manage.announcements"];
    render(
      <MemoryRouter>
        <Admin />
      </MemoryRouter>,
    );
    expect(
      await screen.findByRole("button", { name: "Add announcement" }),
    ).toBeInTheDocument();
  });
});

describe("Control Center Calculate & Fix groups", () => {
  it("draws Calculate All and the reviews, the runs, then the checks", async () => {
    renderPage();
    const group = (name) => within(screen.getByRole("region", { name }));
    const names = (name) =>
      group(name)
        .getAllByRole("button")
        .map((b) => b.textContent.trim());

    expect(names("Calculate")).toEqual([
      "Calculate All", "Calculate & Review", "Data Completeness", "Music To Track",
    ]);
    expect(names("Runs")).toEqual([
      "Remove Uncast Characters",
      "Seasonal Rows No Anime Holds",
      "Check & Download Covers",
      "Single-Entry Groups",
      "Media Entries Without a Known Total",
      "MAL Names Not Matched",
      "Game Price Checks",
      "Not-Needed Note Sections With Rows",
      "Find Duplicates",
      "Clean Orphans",
    ]);
    expect(names("Checks")).toContain("Order Steps Beyond Their Total");
    for (const gone of [/Sync Cast/, /CN Display Names/, /With Remarks/]) {
      expect(screen.queryByRole("button", { name: gone })).toBeNull();
    }
    await waitFor(() => expect(fetchMock).toHaveBeenCalled());
  });
});

describe("Control Center Remove Uncast Characters", () => {
  it("removes only the characters left ticked", async () => {
    render(
      <MemoryRouter>
        <Admin />
      </MemoryRouter>,
    );

    fireEvent.click(screen.getByRole("button", { name: /Remove Uncast Characters/ }));
    const keep = await screen.findByRole("checkbox", { name: "Kirito" });
    expect(screen.getByRole("checkbox", { name: "Asuna" })).toBeChecked();
    expect(screen.getByText("+2 identities")).toBeInTheDocument();

    fireEvent.click(keep);
    fireEvent.click(screen.getByRole("button", { name: "Remove Selected (1)" }));

    await waitFor(() =>
      expect(showToast).toHaveBeenCalledWith("success", "Removed 1 uncast character."),
    );
    expect(confirmMock).toHaveBeenCalledWith("Remove 1 uncast character?");
    const call = fetchMock.mock.calls.find(([url]) => url === UNCAST_REMOVE);
    expect(call[1]).toMatchObject({ method: "POST", credentials: "include" });
    expect(JSON.parse(call[1].body)).toEqual({ system_ids: ["a"] });
  });
});

describe("Control Center Remove Uncast Characters' confirmation", () => {
  it("names the identities that go with the ticked characters", async () => {
    renderPage();

    fireEvent.click(screen.getByRole("button", { name: /Remove Uncast Characters/ }));
    await screen.findByRole("checkbox", { name: "Kirito" });
    confirmMock.mockReturnValue(false);
    fireEvent.click(screen.getByRole("button", { name: "Remove Selected (2)" }));

    expect(confirmMock).toHaveBeenCalledWith(
      "Remove 2 uncast characters? Their identities are deleted with them: " +
        "Black Swordsman, Kirigaya Kazuto.",
    );
    // Refused: nothing removed.
    expect(fetchMock.mock.calls.some(([url]) => url === UNCAST_REMOVE)).toBe(false);
  });
});

describe("Control Center Free Games With a List Price", () => {
  it("zeroes only the visible games left ticked", async () => {
    render(
      <MemoryRouter>
        <Admin />
      </MemoryRouter>,
    );

    fireEvent.click(screen.getByRole("button", { name: /Game Price Checks/ }));
    const keep = await screen.findByRole("checkbox", { name: "Teamfight Tactics" });
    expect(screen.getByRole("checkbox", { name: "Honkai: Star Rail" })).toBeChecked();
    expect(screen.queryByText("Hidden Free H")).not.toBeInTheDocument();

    fireEvent.click(keep);
    fireEvent.click(screen.getByRole("button", { name: "Set Selected to 0 (1)" }));

    await waitFor(() =>
      expect(showToast).toHaveBeenCalledWith(
        "success",
        "Set the list price to 0 on 1 free game.",
      ),
    );
    const call = fetchMock.mock.calls.find(([url]) => url === FREE_ZERO);
    expect(call[1]).toMatchObject({ method: "POST", credentials: "include" });
    expect(JSON.parse(call[1].body)).toEqual({ system_ids: ["g1"] });
  });
});

describe("Control Center Bought Copies Without a List Price", () => {
  it("lists the visible copies, each linked to its game", async () => {
    render(
      <MemoryRouter>
        <Admin />
      </MemoryRouter>,
    );

    fireEvent.click(screen.getByRole("button", { name: /Game Price Checks/ }));
    const link = await screen.findByRole("link", { name: "Mario Kart 8" });
    expect(link).toHaveAttribute("href", "/game/21/mario-kart-8");
    expect(screen.getByText(/Nintendo eShop/)).toBeInTheDocument();
    expect(screen.getByText(/USD 59\.99/)).toBeInTheDocument();
    expect(screen.queryByText("Hidden Bought H")).not.toBeInTheDocument();
  });

  it("says so when there is no installation owner", async () => {
    answering(FREE_SCAN, { status: "success", count: 0, entries: [], owner_found: false });
    renderPage();

    fireEvent.click(screen.getByRole("button", { name: /Game Price Checks/ }));

    expect(
      await screen.findByText("No installation owner, so there are no copies to check."),
    ).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Selected/ })).toBeNull();
  });
});

function answering(route, body) {
  const base = fetchMock.getMockImplementation();
  fetchMock.mockImplementation(async (url) =>
    url === route ? { ok: true, json: async () => body } : base(url),
  );
}

describe("Control Center Not-Needed Note Sections With Rows", () => {
  const SCAN = "/api/data-control/check/not-needed-note-sections";
  const CLEAR = "/api/data-control/calculate/clear-note-section-marks";
  // The h-game row is load-bearing: the session sees no gated type, so
  // without it the page's own filter would be asserted over nothing.
  const ROWS = [
    {
      system_id: "g1", public_id: 41, media_type: "game", name: "Elden Ring",
      section: "lore", section_label: "設定 Lore", row_count: 2,
    },
    {
      system_id: "g1", public_id: 41, media_type: "game", name: "Elden Ring",
      section: "timeline", section_label: "時間線 Timeline", row_count: 1,
    },
    {
      system_id: "h1", public_id: 42, media_type: "h-game", name: "Hidden H",
      section: "remark", section_label: "備註 Remark", row_count: 1,
    },
  ];

  it("lists each visible marked section and clears one mark", async () => {
    answering(SCAN, { status: "success", count: 3, rows: ROWS });
    answering(CLEAR, {
      status: "success", message: "Cleared 1 Not needed mark.", cleared_count: 1,
      skipped_count: 0,
    });
    renderPage();

    fireEvent.click(
      screen.getByRole("button", { name: /Not-Needed Note Sections With Rows/ }),
    );
    expect(await screen.findByText(/設定 Lore · 2 rows/)).toBeInTheDocument();
    expect(screen.getByText(/時間線 Timeline · 1 row$/)).toBeInTheDocument();
    expect(screen.queryByText("Hidden H")).not.toBeInTheDocument();

    fireEvent.click(
      screen.getByRole("button", { name: "Clear mark: Elden Ring, 設定 Lore" }),
    );
    await waitFor(() =>
      expect(showToast).toHaveBeenCalledWith("success", "Cleared 1 Not needed mark."),
    );
    const call = fetchMock.mock.calls.find(([url]) => url === CLEAR);
    expect(call[1]).toMatchObject({ method: "POST", credentials: "include" });
    expect(JSON.parse(call[1].body)).toEqual({
      rows: [{ system_id: "g1", section: "lore" }],
    });
    expect(screen.queryByText(/設定 Lore/)).not.toBeInTheDocument();
    expect(screen.getByText(/時間線 Timeline/)).toBeInTheDocument();
  });

  it("says so when every marked section is empty", async () => {
    answering(SCAN, { status: "success", count: 0, rows: [] });
    renderPage();
    fireEvent.click(
      screen.getByRole("button", { name: /Not-Needed Note Sections With Rows/ }),
    );
    expect(
      await screen.findByText("Every note section marked not needed is empty."),
    ).toBeInTheDocument();
  });
});

describe("Control Center Media Entries and Series Without a Franchise", () => {
  // The server already leaves out a gated type the session cannot see; the
  // h-comic row is load-bearing for the page's own filter behind it.
  const ORPHANS = [
    { system_id: "a1", public_id: 31, media_type: "anime", name: "Orphan Anime" },
    { system_id: "t1", public_id: 32, media_type: "tv-show", name: "Orphan Show" },
    { system_id: "h1", public_id: 33, media_type: "h-comic", name: "Hidden Orphan H" },
  ];
  const SERIES = [{ system_id: "s1", public_id: 7, name: "Loose Series" }];
  const ROUTE = "/api/data-control/check/without-franchise";
  const BUTTON = /Media Entries and Series Without a Franchise/;

  it("lists each visible media entry and series, linked to its Modify page", async () => {
    answering(ROUTE, { entries: ORPHANS, series: SERIES, entry_count: 3, series_count: 1 });
    renderPage();

    fireEvent.click(screen.getByRole("button", { name: BUTTON }));

    const anime = await screen.findByRole("link", { name: "Orphan Anime" });
    expect(anime).toHaveAttribute("href", "/modify?id=a1&type=anime");
    expect(screen.getByRole("link", { name: "Orphan Show" })).toHaveAttribute(
      "href",
      "/modify?id=t1&type=tv-show",
    );
    expect(screen.getByRole("link", { name: "Loose Series" })).toHaveAttribute(
      "href",
      "/modify?id=s1&type=series",
    );
    expect(screen.getByText("2 media entries without a franchise")).toBeInTheDocument();
    expect(screen.getByText("1 series without a franchise")).toBeInTheDocument();
    expect(screen.queryByText("Hidden Orphan H")).not.toBeInTheDocument();
    // Read only: nothing in the modal writes.
    expect(screen.queryByRole("button", { name: /Selected/ })).not.toBeInTheDocument();
  });

  it("says so when every media entry and series has a franchise", async () => {
    answering(ROUTE, { entries: [], series: [], entry_count: 0, series_count: 0 });
    renderPage();

    fireEvent.click(screen.getByRole("button", { name: BUTTON }));

    expect(
      await screen.findByText("Every media entry and series belongs to a franchise."),
    ).toBeInTheDocument();
  });
});

describe("Control Center Franchises Without a Type", () => {
  const ROUTE = "/api/data-control/check/franchises-without-type";

  it("lists each franchise, linked to its Modify page", async () => {
    answering(ROUTE, {
      count: 1,
      franchises: [{ system_id: "f1", public_id: 4, name: "Untyped Saga" }],
    });
    renderPage();

    fireEvent.click(screen.getByRole("button", { name: /Franchises Without a Type/ }));

    expect(await screen.findByRole("link", { name: "Untyped Saga" })).toHaveAttribute(
      "href",
      "/modify?id=f1&type=franchise",
    );
    expect(screen.getByText("1 franchise without a type")).toBeInTheDocument();
  });

  it("says so when every franchise has a type", async () => {
    answering(ROUTE, { count: 0, franchises: [] });
    renderPage();

    fireEvent.click(screen.getByRole("button", { name: /Franchises Without a Type/ }));

    expect(await screen.findByText("Every franchise has a type.")).toBeInTheDocument();
  });
});

describe("Control Center Empty Franchises and Series", () => {
  const ROUTE = "/api/data-control/check/empty-groups";

  it("lists each empty franchise and series, linked to its Modify page", async () => {
    answering(ROUTE, {
      franchise_count: 2,
      series_count: 1,
      franchises: [
        { system_id: "f1", public_id: 4, name: "Hollow Saga" },
        { system_id: "f2", public_id: 5, name: "Bare Saga" },
      ],
      series: [{ system_id: "s1", public_id: 7, name: "Hollow Series" }],
    });
    renderPage();

    fireEvent.click(screen.getByRole("button", { name: /Empty Franchises and Series/ }));

    expect(await screen.findByRole("link", { name: "Hollow Saga" })).toHaveAttribute(
      "href",
      "/modify?id=f1&type=franchise",
    );
    expect(screen.getByRole("link", { name: "Hollow Series" })).toHaveAttribute(
      "href",
      "/modify?id=s1&type=series",
    );
    expect(screen.getByText("2 franchises with no media entry")).toBeInTheDocument();
    expect(screen.getByText("1 series with no media entry")).toBeInTheDocument();
  });

  it("says so when every franchise and series holds a media entry", async () => {
    answering(ROUTE, { franchise_count: 0, series_count: 0, franchises: [], series: [] });
    renderPage();

    fireEvent.click(screen.getByRole("button", { name: /Empty Franchises and Series/ }));

    expect(
      await screen.findByText("Every franchise and series holds a media entry."),
    ).toBeInTheDocument();
  });
});

describe("Control Center Values Not on Their List", () => {
  const ROUTE = "/api/data-control/check/values-not-on-list";

  it("lists each value with its field and list, linked to its Modify page", async () => {
    answering(ROUTE, {
      count: 2,
      rows: [
        {
          record: "Media entry",
          name: "Odd Anime",
          link_type: "anime",
          link_id: "a1",
          field: "Airing status",
          value: "Airng",
          list: ["Not Yet Aired", "Airing", "Finished Airing", "Canceled"],
        },
        {
          record: "Order follow (owner)",
          name: "Chronological",
          link_type: null,
          link_id: null,
          field: "Importance",
          value: "Critical",
          list: ["Essential", "Recommended", "Normal", "Optional"],
        },
      ],
    });
    renderPage();

    fireEvent.click(screen.getByRole("button", { name: /Values Not on Their List/ }));

    expect(await screen.findByRole("link", { name: "Odd Anime" })).toHaveAttribute(
      "href",
      "/modify?id=a1&type=anime",
    );
    expect(screen.getByText("Airng")).toBeInTheDocument();
    expect(screen.getByText("Chronological")).toBeInTheDocument();
    expect(screen.getByText("2 values not on their list")).toBeInTheDocument();
  });

  it("says so when every value is on its list", async () => {
    answering(ROUTE, { count: 0, rows: [] });
    renderPage();

    fireEvent.click(screen.getByRole("button", { name: /Values Not on Their List/ }));

    expect(await screen.findByText("Every value is on its list.")).toBeInTheDocument();
  });
});

describe("Control Center Progress Above Total", () => {
  const ROUTE = "/api/data-control/check/progress-above-total";

  it("lists each row above its total, with its account and counts", async () => {
    answering(ROUTE, {
      count: 1,
      rows: [
        {
          username: "reader",
          system_id: "a1",
          public_id: 3,
          media_type: "anime",
          name: "Overrun",
          field: "ep_fin",
          label: "Episodes watched",
          value: 15,
          total: 12,
          total_label: "the episode total",
          message: "Episodes watched (15) is above the episode total (12).",
        },
      ],
    });
    renderPage();

    fireEvent.click(screen.getByRole("button", { name: /Progress Above Total/ }));

    expect(await screen.findByRole("link", { name: "Overrun" })).toBeInTheDocument();
    expect(screen.getByText("1 list row above its total")).toBeInTheDocument();
    expect(screen.getByText("reader")).toBeInTheDocument();
    expect(screen.getByText("Episodes watched 15 / 12")).toBeInTheDocument();
  });

  it("says so when no row is above its total", async () => {
    answering(ROUTE, { count: 0, rows: [] });
    renderPage();

    fireEvent.click(screen.getByRole("button", { name: /Progress Above Total/ }));

    expect(await screen.findByText("No list row is above its total.")).toBeInTheDocument();
  });
});

describe("Control Center Book Totals and Unit Rows", () => {
  const ROUTE = "/api/data-control/check/book-totals";

  it("lists each book whose arc rows pass its totals", async () => {
    answering(ROUTE, {
      count: 1,
      books: [
        {
          system_id: "b1",
          public_id: 8,
          name: "Long Novel",
          arc_rows: 3,
          arc_total: 2,
          arcs_over: true,
          ch_sum: 30,
          ch_total: 40,
          chapters_over: false,
        },
      ],
    });
    renderPage();

    fireEvent.click(screen.getByRole("button", { name: /Book Totals and Unit Rows/ }));

    expect(await screen.findByRole("link", { name: "Long Novel" })).toBeInTheDocument();
    expect(screen.getByText("3 arc rows / arc total 2")).toBeInTheDocument();
    expect(screen.queryByText(/chapters in arcs/)).toBeNull();
  });

  it("names unit rows of a kind the book type does not take", async () => {
    answering(ROUTE, {
      count: 1,
      books: [
        {
          system_id: "b2",
          public_id: 9,
          name: "Light Novel",
          arc_rows: 1,
          arc_total: null,
          arcs_over: false,
          ch_sum: 10,
          ch_total: null,
          chapters_over: false,
          book_type: "輕小說",
          wrong_kinds: ["arc"],
        },
      ],
    });
    renderPage();

    fireEvent.click(screen.getByRole("button", { name: /Book Totals and Unit Rows/ }));

    expect(await screen.findByText("arc rows on a 輕小說")).toBeInTheDocument();
  });

  it("says so when every book's rows fit its totals", async () => {
    answering(ROUTE, { count: 0, books: [] });
    renderPage();

    fireEvent.click(screen.getByRole("button", { name: /Book Totals and Unit Rows/ }));

    expect(
      await screen.findByText(
        "No book has more arc rows or chapters than its totals, or unit rows its type does not take.",
      ),
    ).toBeInTheDocument();
  });
});

describe("Control Center Sequels Not Linked", () => {
  const ROUTE = "/api/data-control/check/sequels-not-linked";

  it("lists each neighbouring pair with its franchise", async () => {
    answering(ROUTE, {
      count: 1,
      rows: [
        {
          franchise: { system_id: "f1", public_id: 4, name: "Long Show" },
          media_type: "tv-show",
          earlier: { media_type: "tv-show", system_id: "t2", public_id: 12, name: "Season Two" },
          later: { media_type: "tv-show", system_id: "t3", public_id: 13, name: "Season Three" },
        },
      ],
    });
    renderPage();

    fireEvent.click(screen.getByRole("button", { name: /Sequels Not Linked/ }));

    expect(await screen.findByRole("link", { name: "Season Two" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Season Three" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Long Show" })).toBeInTheDocument();
    expect(screen.getByText("1 neighbouring season pair with no relation")).toBeInTheDocument();
  });

  it("says so when every pair is related", async () => {
    answering(ROUTE, { count: 0, rows: [] });
    renderPage();

    fireEvent.click(screen.getByRole("button", { name: /Sequels Not Linked/ }));

    expect(
      await screen.findByText("Every neighbouring season pair is related."),
    ).toBeInTheDocument();
  });
});

describe("Control Center Relations Breaking the Pair Rules", () => {
  const ROUTE = "/api/data-control/check/relation-pair-rules";
  const A = { media_type: "anime", system_id: "a1", public_id: 1, name: "Show A" };
  const B = { media_type: "anime", system_id: "a2", public_id: 2, name: "Show B" };
  const G = { media_type: "game", system_id: "g1", public_id: 3, name: "Base Game" };

  it("lists pairs related more than once and DLC off games", async () => {
    answering(ROUTE, {
      count: 3,
      pairs: [
        {
          a: A,
          b: B,
          relations: [
            { system_id: "r1", relation_type: "alternative", label: "Alternative", from: A, to: B },
            { system_id: "r2", relation_type: "sequel", label: "Sequel", from: B, to: A },
          ],
        },
      ],
      dlc: [{ system_id: "r3", relation_type: "dlc", label: "DLC", from: A, to: G }],
    });
    renderPage();

    fireEvent.click(
      screen.getByRole("button", { name: /Relations Breaking the Pair Rules/ }),
    );

    expect(await screen.findByText("1 pair related more than once")).toBeInTheDocument();
    expect(screen.getByText("1 DLC with a media entry that is not a game")).toBeInTheDocument();
    expect(screen.getByText("is the Alternative of")).toBeInTheDocument();
    expect(screen.getByText("is the DLC of")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Base Game" })).toBeInTheDocument();
  });

  it("says so when nothing breaks the rules", async () => {
    answering(ROUTE, { count: 0, pairs: [], dlc: [] });
    renderPage();

    fireEvent.click(
      screen.getByRole("button", { name: /Relations Breaking the Pair Rules/ }),
    );

    expect(
      await screen.findByText(
        "Every pair holds one relation, and every DLC joins two games.",
      ),
    ).toBeInTheDocument();
  });
});

function renderPage() {
  return render(
    <MemoryRouter>
      <Admin />
    </MemoryRouter>,
  );
}

describe("Control Center page frame", () => {
  it("is titled Control Center, with no subtitle", async () => {
    renderPage();
    expect(screen.getByRole("heading", { level: 1, name: "Control Center" })).toBeInTheDocument();
    expect(screen.queryByText(/System Administration/)).not.toBeInTheDocument();
    expect(screen.queryByText(/Master control center/)).not.toBeInTheDocument();
    await waitFor(() => expect(fetchMock).toHaveBeenCalled());
  });

  it("shows the current season with no Active Season Config label", async () => {
    renderPage();
    expect(screen.getByText("Current Season")).toBeInTheDocument();
    expect(screen.queryByText("Active Season Config")).not.toBeInTheDocument();
    await waitFor(() => expect(fetchMock).toHaveBeenCalled());
  });

  it("links on top to Data History only", async () => {
    // Review Queue is gone and Clean Orphans is a Calculate & Fix run; the
    // Entry and Note pages have nav groups of their own, and Needs Work and
    // Inbox stay in the nav.
    renderPage();
    const links = screen.getAllByRole("link").map((a) => a.getAttribute("href"));
    expect(links).toContain("/data-history");
    for (const gone of [
      "/review-queue", "/clean-orphans", "/options", "/aliases", "/add", "/modify", "/delete", "/needs-work", "/request-inbox",
    ]) {
      expect(links).not.toContain(gone);
    }
    await waitFor(() => expect(fetchMock).toHaveBeenCalled());
  });

  it("draws Exchange Rates below Announcement & Notes", async () => {
    renderPage();
    const announcements = await screen.findByText("Announcement & Notes");
    const rates = screen.getByText("Exchange Rates");
    expect(
      announcements.compareDocumentPosition(rates) & Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
  });
});

describe("Control Center Data Control Log", () => {
  it("lists runs without the rows-changed metrics", async () => {
    renderPage();
    expect(
      await screen.findByRole("button", { name: "Details for Fill All" }),
    ).toBeInTheDocument();
    expect(screen.queryByText("Metrics")).not.toBeInTheDocument();
    expect(screen.queryByText("+0")).not.toBeInTheDocument();
  });

  it("opens a run's operations, each with its trigger, time and status", async () => {
    renderPage();
    fireEvent.click(await screen.findByRole("button", { name: "Details for Fill All" }));

    const dialog = await screen.findByRole("dialog", { name: "Fill All" });
    expect(await within(dialog).findByText("Fill Anime")).toBeInTheDocument();
    expect(within(dialog).getByText("Fill Game")).toBeInTheDocument();
    const rows = within(dialog).getAllByRole("row").slice(1);
    expect(rows).toHaveLength(2);
    expect(within(rows[0]).getByText("Manual")).toBeInTheDocument();
    expect(within(rows[0]).getByText("Success")).toBeInTheDocument();
    expect(within(rows[0]).getByText(/Nov 26/)).toBeInTheDocument();
    expect(within(rows[1]).getByText("Failed")).toBeInTheDocument();
    expect(within(rows[1]).getByText("IGDB down")).toBeInTheDocument();

    fireEvent.click(within(dialog).getByRole("button", { name: "Close" }));
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });

  it("pages from the server, ten runs a page, and counts every run", async () => {
    renderPage();
    await screen.findByRole("button", { name: "Details for Fill All" });

    expect(screen.getByText(String(LOG_TOTAL))).toBeInTheDocument();
    expect(screen.getByText("Page 1 of 3")).toBeInTheDocument();
    const logUrls = () =>
      fetchMock.mock.calls.map(([url]) => url).filter((url) => url.startsWith(`${LOGS}?`));
    expect(logUrls()).toContain(`${LOGS}?limit=10&offset=0`);

    fireEvent.click(screen.getByText("Page 1 of 3").nextElementSibling);

    await waitFor(() => expect(logUrls()).toContain(`${LOGS}?limit=10&offset=10`));
    expect(await screen.findByText("Page 2 of 3")).toBeInTheDocument();
  });

  it("shows a single operation as its own one row", async () => {
    renderPage();
    fireEvent.click(await screen.findByRole("button", { name: "Details for Sync Cast" }));

    const dialog = await screen.findByRole("dialog", { name: "Sync Cast" });
    await waitFor(() => expect(within(dialog).getAllByRole("row")).toHaveLength(2));
    expect(within(dialog).getByText("Success")).toBeInTheDocument();
  });
});

describe("Control Center Pull", () => {
  // The dropdown is the server's list of areas, not a list of tabs: the
  // server leaves out a gated type's area for a session that may not see it.
  it("offers the server's areas and pulls the one chosen", async () => {
    renderPage();
    const groups = await screen.findByRole("option", { name: "Groups" });
    const select = groups.closest("select");
    expect(within(select).getAllByRole("option").map((o) => o.value)).toEqual([
      "anime",
      "groups",
    ]);

    fireEvent.change(select, { target: { value: "groups" } });
    fireEvent.click(select.parentElement.querySelector("button"));

    await waitFor(() =>
      expect(fetchMock.mock.calls.map(([url]) => url)).toContain(
        "/api/data-control/pull/areas/groups",
      ),
    );
    // The stubbed answer carries no event stream; let the run settle.
    await waitFor(() => expect(showToast).toHaveBeenCalled());
  });
});

describe("Control Center current season", () => {
  const SEASON = "/api/system/config/current_season";

  function seasonPosts() {
    return fetchMock.mock.calls
      .filter(([url, init]) => url === SEASON && init?.method === "POST")
      .map(([, init]) => JSON.parse(init.body));
  }

  it("Next sets the season after the stored one, FAL into WIN of the next year", async () => {
    answering(SEASON, { current_season: "FAL 2026" });
    renderPage();
    expect(await screen.findByText("FAL 2026")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Next (WIN 2027)" }));
    await waitFor(() => expect(seasonPosts()).toEqual([{ current_season: "WIN 2027" }]));
    expect(await screen.findByText("WIN 2027")).toBeInTheDocument();
  });

  it("Next with nothing stored sets the season after today's", async () => {
    answering(SEASON, { current_season: "Not Set" });
    renderPage();
    expect(await screen.findByText("Not Set")).toBeInTheDocument();
    const now = new Date();
    const index = Math.floor(now.getMonth() / 3) + 1;
    const expected = `${["WIN", "SPR", "SUM", "FAL"][index % 4]} ${now.getFullYear() + (index === 4 ? 1 : 0)}`;
    fireEvent.click(screen.getByRole("button", { name: `Next (${expected})` }));
    await waitFor(() => expect(seasonPosts()).toEqual([{ current_season: expected }]));
  });

  it("Set manually saves the season and year picked in the pop-up", async () => {
    answering(SEASON, { current_season: "SUM 2026" });
    renderPage();
    expect(await screen.findByText("SUM 2026")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Set manually" }));
    fireEvent.change(screen.getByRole("combobox", { name: "Season" }), {
      target: { value: "SPR" },
    });
    fireEvent.change(screen.getByRole("spinbutton", { name: "Year" }), {
      target: { value: "2030" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Set" }));
    await waitFor(() => expect(seasonPosts()).toEqual([{ current_season: "SPR 2030" }]));
    await waitFor(() =>
      expect(screen.queryByRole("heading", { name: "Set Current Season" })).not.toBeInTheDocument(),
    );
  });
});

describe("Control Center Seasonal Rows No Anime Holds", () => {
  const SCAN = "/api/data-control/check/orphan-seasonal-rows";
  const REMOVE = "/api/data-control/calculate/remove-orphan-seasonal-rows";

  it("removes only the rows left ticked", async () => {
    answering(SCAN, {
      status: "success",
      count: 2,
      rows: [
        { user_id: "u1", username: "kana", seasonal: "SPR 2020" },
        { user_id: "u2", username: "mio", seasonal: "SPR 2020" },
      ],
    });
    const base = fetchMock.getMockImplementation();
    fetchMock.mockImplementation(async (url, init) =>
      url === REMOVE
        ? { ok: true, json: async () => ({ status: "success", message: "Removed 1 seasonal row." }) }
        : base(url, init),
    );
    renderPage();

    fireEvent.click(screen.getByRole("button", { name: /Seasonal Rows No Anime Holds/ }));
    const keep = await screen.findByRole("checkbox", { name: "SPR 2020 mio" });
    expect(screen.getByRole("checkbox", { name: "SPR 2020 kana" })).toBeChecked();
    fireEvent.click(keep);
    fireEvent.click(screen.getByRole("button", { name: "Remove Selected (1)" }));

    await waitFor(() =>
      expect(showToast).toHaveBeenCalledWith("success", "Removed 1 seasonal row."),
    );
    const call = fetchMock.mock.calls.find(([url]) => url === REMOVE);
    expect(call[1]).toMatchObject({ method: "POST", credentials: "include" });
    expect(JSON.parse(call[1].body)).toEqual({
      rows: [{ user_id: "u1", seasonal: "SPR 2020" }],
    });
  });
});

// A server-sent event stream, as postEventStream reads it: `first` at once,
// then `rest` once `gate` resolves.
function eventStream(first, rest = [], gate = Promise.resolve()) {
  const encode = (e) => new TextEncoder().encode(`data: ${JSON.stringify(e)}

`);
  const now = first.map(encode);
  const later = rest.map(encode);
  return {
    ok: true,
    body: {
      getReader: () => ({
        read: async () => {
          if (now.length) return { done: false, value: now.shift() };
          await gate;
          if (later.length) return { done: false, value: later.shift() };
          return { done: true };
        },
      }),
    },
  };
}

function refused(detail) {
  return { ok: false, status: 409, statusText: "Conflict", json: async () => ({ detail }) };
}

const FILL_ANIME = "/api/data-control/fill/anime";
const CALCULATE_ALL = "/api/data-control/calculate/all";
const BUSY = "A pull is running. Run this once it has finished.";

describe("Control Center pipeline lock", () => {
  function answer(target, response) {
    const fallback = fetchMock.getMockImplementation();
    fetchMock.mockImplementation(async (url, init) =>
      url === target ? response() : fallback(url, init),
    );
  }

  function fillAnime() {
    const fill = screen.getByRole("heading", { name: /^Fill$/ }).parentElement;
    fireEvent.click(within(fill).getByRole("combobox").nextElementSibling);
  }

  it("a refused Fill is a yellow toast, not an error", async () => {
    answer(FILL_ANIME, () => refused(BUSY));
    renderPage();
    await screen.findByRole("button", { name: "Details for Fill All" });

    fillAnime();

    await waitFor(() => expect(showToast).toHaveBeenCalledWith("warning", BUSY));
    expect(showToast).not.toHaveBeenCalledWith("error", expect.anything());
  });

  it("a refused Calculate All is a yellow toast, not an error", async () => {
    answer(CALCULATE_ALL, () => refused(BUSY));
    renderPage();

    fireEvent.click(await screen.findByRole("button", { name: /Calculate All/ }));

    await waitFor(() => expect(showToast).toHaveBeenCalledWith("warning", BUSY));
    expect(showToast).not.toHaveBeenCalledWith("error", expect.anything());
  });

  it("says Calculating... after a Fill until Calculate All ends, then reloads the log", async () => {
    let finish;
    const ended = new Promise((resolve) => (finish = resolve));
    answer(FILL_ANIME, () =>
      eventStream(
        [
          { status: "success", message: "Fill Anime complete.", processed: 2, total: 2, failed: 0 },
          { status: "calculating", message: "Calculating..." },
        ],
        [{ status: "calculated", message: "Full calculation complete." }],
        ended,
      ),
    );
    // The stream waits on `ended` and on nothing else - no timer, no poll -
    // and `ended` is let go however the test ends, so a failure cannot leave
    // a reader waiting.
    try {
      renderPage();
      await screen.findByRole("button", { name: "Details for Fill All" });

      fillAnime();

      expect(await screen.findByText("Fill Anime complete. (2/2) Calculating...")).toBeInTheDocument();
      const logLoads = () =>
        fetchMock.mock.calls.filter(([url]) => url.startsWith(`${LOGS}?`)).length;
      const before = logLoads();

      finish();

      expect(await screen.findByText("Fill Anime complete. (2/2)")).toBeInTheDocument();
      await waitFor(() => expect(logLoads()).toBeGreaterThan(before));
    } finally {
      finish();
    }
  });
});

describe("Control Center Single-Entry Groups", () => {
  const ROUTE = "/api/data-control/check/alone-groups";

  it("opens a pop-up whose collection tab names the lone franchise", async () => {
    answering(ROUTE, {
      franchise: [],
      series: [],
      collection: [
        {
          system_id: "c1",
          public_id: 4,
          display_name: "Umbrella",
          franchise: { system_id: "f1", public_id: 7, display_name: "Lone Member" },
        },
      ],
    });
    renderPage();

    fireEvent.click(screen.getByRole("button", { name: /Single-Entry Groups/ }));
    fireEvent.click(await screen.findByRole("tab", { name: /Collection/ }));

    expect(screen.getByRole("link", { name: "Lone Member" })).toHaveAttribute(
      "href",
      "/franchise/7/lone-member",
    );
    expect(screen.getByRole("button", { name: "Reviewed – keep" })).toBeInTheDocument();
  });
});

describe("Control Center Order Steps Beyond Their Total", () => {
  it("lists each step with its range and total, linked to its order", async () => {
    answering("/api/data-control/check/order-steps-beyond-total", {
      count: 1,
      steps: [
        {
          step_id: "s1", order_public_id: 3, order_name: "Watch Order",
          system_id: "a1", public_id: 5, media_type: "anime", name: "Short",
          ep_start: 1, ep_end: 13, total: 12, unit: "episode",
        },
      ],
    });
    renderPage();

    fireEvent.click(screen.getByRole("button", { name: /Order Steps Beyond Their Total/ }));

    expect(await screen.findByRole("link", { name: "Watch Order · Short" })).toHaveAttribute(
      "href",
      "/order/3/watch-order",
    );
    expect(screen.getByText(/episode 1–13 \/ total 12/)).toBeInTheDocument();
  });
});

describe("Control Center Media Entries Without a Known Total", () => {
  it("groups the media entries Finished and Not finished", async () => {
    answering("/api/data-control/check/without-known-total", {
      count: 2,
      finished: [
        { system_id: "m1", public_id: 1, media_type: "manga", name: "Ended", release_status: "完結" },
      ],
      not_finished: [
        { system_id: "a1", public_id: 2, media_type: "anime", name: "Airing", release_status: null },
      ],
    });
    renderPage();

    fireEvent.click(screen.getByRole("button", { name: /Media Entries Without a Known Total/ }));

    expect(await screen.findByText("Finished (1)")).toBeInTheDocument();
    expect(screen.getByText("Not finished (1)")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Ended" })).toHaveAttribute(
      "href",
      "/modify?id=m1&type=manga",
    );
  });
});

describe("Control Center Clean Orphans", () => {
  it("opens as a pop-up from the runs group", async () => {
    renderPage();

    fireEvent.click(screen.getByRole("button", { name: /Clean Orphans/ }));

    expect(await screen.findByRole("heading", { name: "Clean Orphans" })).toBeInTheDocument();
  });
});

// Answers each URL named in `routes` (exact match, or a function of the URL),
// everything else as beforeEach does.
function answerWith(routes) {
  const fallback = fetchMock.getMockImplementation();
  fetchMock.mockImplementation(async (url, init) => {
    for (const [match, response] of routes) {
      if (typeof match === "function" ? match(url) : url === match) return response(url, init);
    }
    return fallback(url, init);
  });
}

function json(body, status = 200) {
  return {
    ok: status < 400,
    status,
    statusText: status < 400 ? "OK" : "Error",
    json: async () => body,
  };
}

const REVIEW = "/api/data-control/calculate/review";
const REVIEW_COUNTS = "/api/data-control/check/review-counts";

// Every logic counted, as the server sends them; uncast characters 2, the
// rest 0 or near it.
function reviewCounts(overrides = {}) {
  const zero = { count: 0 };
  return {
    data_completeness: {
      Complete: 4, Sufficient: 0, "Temporarily complete": 0, Minimum: 1, Incomplete: 2,
    },
    music_to_track: zero,
    uncast_characters: { count: 2 },
    orphan_seasonal_rows: zero,
    covers: { missing: 0, not_linked: 0, orphaned: 0 },
    alone_groups: { franchise: 0, series: 0, collection: 0 },
    without_known_total: { finished: 0, not_finished: 0 },
    mal_names_not_matched: { none_found: 0, several_found: 0 },
    free_games_with_list_price: zero,
    bought_copies_without_list_price: zero,
    duplicates: zero,
    clean_orphans: zero,
    without_franchise: zero,
    franchises_without_type: zero,
    empty_groups: zero,
    progress_above_total: zero,
    book_totals: zero,
    values_not_on_list: zero,
    companies_without_igdb_link: zero,
    relation_pair_rules: zero,
    order_steps_beyond_total: zero,
    sequels_not_linked: zero,
    ...overrides,
  };
}

describe("Control Center Calculate & Review", () => {
  it("opens the Review summary with a count per logic, 0 greyed", async () => {
    answerWith([[REVIEW, () => json({ status: "success", counts: reviewCounts() })]]);
    renderPage();

    fireEvent.click(screen.getByRole("button", { name: /Calculate & Review/ }));

    expect(await screen.findByRole("heading", { name: "Review summary" })).toBeInTheDocument();
    const call = fetchMock.mock.calls.find(([url]) => url === REVIEW);
    expect(call[1]).toMatchObject({ method: "POST" });
    expect(
      screen.getByRole("button", { name: "Remove Uncast Characters: 2 characters" }),
    ).toBeEnabled();
    expect(screen.getByRole("button", { name: "Data Completeness: 4 Complete" })).toBeEnabled();
    expect(screen.getByRole("button", { name: "Data Completeness: 2 Incomplete" })).toBeEnabled();
    expect(screen.getByRole("button", { name: "Find Duplicates: 0 duplicate groups" })).toBeDisabled();
    expect(
      screen.getByRole("button", { name: "Sequels Not Linked: 0 rows" }),
    ).toBeDisabled();
  });

  it("opens a logic's pop-up from its count, then returns and counts it again", async () => {
    answerWith([
      [REVIEW, () => json({ status: "success", counts: reviewCounts() })],
      [
        (url) => url.startsWith(REVIEW_COUNTS),
        () => json({ uncast_characters: { count: 1 } }),
      ],
    ]);
    renderPage();
    fireEvent.click(screen.getByRole("button", { name: /Calculate & Review/ }));

    fireEvent.click(
      await screen.findByRole("button", { name: "Remove Uncast Characters: 2 characters" }),
    );

    expect(await screen.findByRole("heading", { name: "Uncast Characters" })).toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "Review summary" })).toBeNull();

    fireEvent.click(screen.getAllByRole("button", { name: "Close" })[0]);

    expect(
      await screen.findByRole("button", { name: "Remove Uncast Characters: 1 characters" }),
    ).toBeInTheDocument();
    expect(fetchMock.mock.calls.map(([url]) => url)).toContain(
      `${REVIEW_COUNTS}?logic=uncast_characters`,
    );
  });

  it("says Sheet unreadable for Clean Orphans and counts the rest", async () => {
    answerWith([
      [
        REVIEW,
        () =>
          json({
            status: "success",
            counts: reviewCounts({ clean_orphans: { unreadable: "Could not read 'Media'" } }),
          }),
      ],
    ]);
    renderPage();

    fireEvent.click(screen.getByRole("button", { name: /Calculate & Review/ }));

    expect(await screen.findByText("Sheet unreadable")).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "Remove Uncast Characters: 2 characters" }),
    ).toBeEnabled();
  });

  it("a refused Calculate & Review is a yellow toast", async () => {
    answerWith([[REVIEW, () => json({ detail: BUSY }, 409)]]);
    renderPage();

    fireEvent.click(screen.getByRole("button", { name: /Calculate & Review/ }));

    await waitFor(() => expect(showToast).toHaveBeenCalledWith("warning", BUSY));
    expect(screen.queryByRole("heading", { name: "Review summary" })).toBeNull();
  });
});

describe("Control Center Calculate All failure", () => {
  it("names the failing step and its error, as the log", async () => {
    answerWith([
      [CALCULATE_ALL, () => json({ detail: "Seed Sequel Relations: cast table locked" }, 500)],
    ]);
    renderPage();

    fireEvent.click(screen.getByRole("button", { name: /^Calculate All$/ }));

    await waitFor(() =>
      expect(showToast).toHaveBeenCalledWith(
        "error",
        "Calculate All failed: Seed Sequel Relations: cast table locked",
      ),
    );
  });
});

describe("Control Center Check & Download Covers", () => {
  const COVER_CHECK = "/api/data-control/calculate/check-cover-image";
  const COVER_RESULT = {
    status: "success",
    total_checked: 3,
    missing_count: 2,
    missing: [
      { system_id: "m1", name: "Frieren", entry_type: "TV" },
      { system_id: "m2", name: "Dune", entry_type: "movie" },
    ],
    should_use: [],
    should_use_count: 0,
    orphaned: ["anime/x.jpg", "movie/y.jpg", "staff/z.jpg"],
    orphaned_count: 3,
  };

  it("badges each missing cover with the type the check sends", async () => {
    answerWith([[COVER_CHECK, () => json(COVER_RESULT)]]);
    renderPage();

    fireEvent.click(screen.getByRole("button", { name: /Check & Download Covers/ }));

    const row = (await screen.findByText("Frieren")).closest("label");
    expect(within(row).getByText("TV")).toBeInTheDocument();
    expect(within(screen.getByText("Dune").closest("label")).getByText("movie")).toBeInTheDocument();
    expect(screen.queryByText("?")).toBeNull();
  });

  it("asks to confirm with the count before deleting orphaned files", async () => {
    answerWith([[COVER_CHECK, () => json(COVER_RESULT)]]);
    renderPage();
    fireEvent.click(screen.getByRole("button", { name: /Check & Download Covers/ }));
    confirmMock.mockReturnValue(false);

    fireEvent.click(await screen.findByRole("button", { name: "Delete All Orphaned Files" }));

    expect(confirmMock).toHaveBeenCalledWith(expect.stringMatching(/^Delete 3 orphaned files\?/));
    expect(
      fetchMock.mock.calls.some(([url]) => url.includes("delete-orphaned-covers")),
    ).toBe(false);
  });
});

describe("Control Center log row delete", () => {
  it("asks to confirm, as Clear Old does", async () => {
    renderPage();
    await screen.findByRole("button", { name: "Details for Fill All" });
    confirmMock.mockReturnValue(false);

    fireEvent.click(screen.getAllByTitle("Delete this log entry")[0]);

    expect(confirmMock).toHaveBeenCalledTimes(1);
    expect(
      fetchMock.mock.calls.some(([, init]) => init?.method === "DELETE"),
    ).toBe(false);

    confirmMock.mockReturnValue(true);
    fireEvent.click(screen.getAllByTitle("Delete this log entry")[0]);
    await waitFor(() =>
      expect(fetchMock.mock.calls.some(([, init]) => init?.method === "DELETE")).toBe(true),
    );
  });
});

describe("Control Center Fill and Replace messages", () => {
  const FILL_ALL = "/api/data-control/fill/all";
  const REPLACE_ANIME = "/api/data-control/replace/anime";

  const logLoads = () =>
    fetchMock.mock.calls.filter(([url]) => url.startsWith(`${LOGS}?`)).length;

  function startIn(box, which) {
    const heading = screen.getByRole("heading", { name: new RegExp(`^${box}$`) });
    const panel = heading.parentElement;
    if (which === "all") fireEvent.click(within(panel).getByRole("button", { name: `${box} All` }));
    else fireEvent.click(within(panel).getByRole("combobox").nextElementSibling);
  }

  it("Fill All toasts once at the end, none per type", async () => {
    answerWith([
      [
        FILL_ALL,
        () =>
          eventStream([
            { status: "success", message: "Fill Anime complete", processed: 2, total: 2, failed: 0 },
            { status: "success", message: "Fill Movie complete", processed: 1, total: 1, failed: 0 },
            { status: "processing", current_entry: "Calculating...", processed: 1, total: 1 },
            { status: "success", message: "Fill All and Backup completed.", processed: 1, total: 1 },
          ]),
      ],
    ]);
    renderPage();
    await screen.findByRole("button", { name: "Details for Fill All" });

    startIn("Fill", "all");

    await waitFor(() =>
      expect(showToast).toHaveBeenCalledWith("success", "Fill All and Backup completed."),
    );
    expect(showToast).toHaveBeenCalledTimes(1);
  });

  it("Fill All whose closing Backup fails is one red toast with its error", async () => {
    answerWith([
      [
        FILL_ALL,
        () =>
          eventStream([
            { status: "success", message: "Fill Anime complete", processed: 2, total: 2, failed: 0 },
            { status: "error", message: "Backup failed: quota exceeded" },
          ]),
      ],
    ]);
    renderPage();
    await screen.findByRole("button", { name: "Details for Fill All" });
    const before = logLoads();

    startIn("Fill", "all");

    await waitFor(() =>
      expect(showToast).toHaveBeenCalledWith("error", "Error: Backup failed: quota exceeded"),
    );
    expect(showToast).toHaveBeenCalledTimes(1);
    expect(logLoads()).toBeGreaterThan(before);
  });

  it("a one-type crash is a red status line, a red toast and a log reload", async () => {
    answerWith([[FILL_ANIME, () => eventStream([{ status: "error", message: "Tenrai down" }])]]);
    renderPage();
    await screen.findByRole("button", { name: "Details for Fill All" });
    const before = logLoads();

    startIn("Fill", "one");

    expect(await screen.findByText("Error: Tenrai down")).toBeInTheDocument();
    expect(showToast).toHaveBeenCalledWith("error", "Error: Tenrai down");
    await waitFor(() => expect(logLoads()).toBeGreaterThan(before));
  });

  it("a Replace with nothing to replace ends as a finished run", async () => {
    answerWith([
      [
        REPLACE_ANIME,
        () =>
          eventStream([
            { status: "processing", current_entry: "No anime entries found to replace", processed: 0, total: 0 },
            { status: "success", message: "Replace Anime complete", processed: 0, total: 0, failed: 0 },
          ]),
      ],
    ]);
    renderPage();
    await screen.findByRole("button", { name: "Details for Fill All" });
    const before = logLoads();

    startIn("Replace", "one");

    expect(await screen.findByText("Replace Anime complete (0/0)")).toBeInTheDocument();
    expect(showToast).toHaveBeenCalledWith("success", "Pipeline streaming completed.");
    await waitFor(() => expect(logLoads()).toBeGreaterThan(before));
  });
});

describe("Control Center MAL Names Not Matched", () => {
  const ROUTE = "/api/data-control/check/mal-names-not-matched";
  const ROW = {
    id: "r1",
    mal_name: "Studio Bind",
    mal_id: 1993,
    mal_link: "https://myanimelist.net/anime/producer/1993",
    role: "studio",
    role_label: "Studio",
    target: "studio",
    media: { system_id: "e1", public_id: 5, media_type: "anime", name: "Mushoku Tensei" },
    candidates: [],
  };
  const SEVERAL = {
    ...ROW,
    id: "r2",
    mal_name: "Kim Lee",
    role: "author",
    role_label: "Author",
    target: "person",
    media: { system_id: "e2", public_id: 6, media_type: "manga", name: "Solo Leveling" },
    candidates: [
      { system_id: "p1", public_id: 1, name: "Kim Lee (writer)" },
      { system_id: "p2", public_id: 2, name: "Kim Lee (artist)" },
    ],
  };

  it("lists None found and Several found, and settles a row with Create", async () => {
    answerWith([
      [ROUTE, () => json({ count: 2, none_found: [ROW], several_found: [SEVERAL] })],
      [
        "/api/data-control/mal-names-not-matched/r1/create",
        () =>
          json({ status: "success", entity: { system_id: "s9", name: "Studio Bind" }, credited: true }),
      ],
    ]);
    renderPage();

    fireEvent.click(screen.getByRole("button", { name: /MAL Names Not Matched/ }));

    expect(await screen.findByText("None found (1)")).toBeInTheDocument();
    expect(screen.getByText("Several found (1)")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Mushoku Tensei" })).toHaveAttribute(
      "href",
      "/modify?id=e1&type=anime",
    );

    fireEvent.click(screen.getByRole("button", { name: "Create Studio Bind" }));

    await waitFor(() => expect(screen.queryByText("None found (1)")).toBeNull());
    expect(showToast).toHaveBeenCalledWith("success", "Studio Bind credited on Mushoku Tensei.");
  });

  it("links a row to one of the candidates the fetch found", async () => {
    answerWith([
      [ROUTE, () => json({ count: 1, none_found: [], several_found: [SEVERAL] })],
      [
        "/api/data-control/mal-names-not-matched/r2/link",
        () =>
          json({ status: "success", entity: { system_id: "p2", name: "Kim Lee (artist)" }, credited: true }),
      ],
    ]);
    renderPage();
    fireEvent.click(screen.getByRole("button", { name: /MAL Names Not Matched/ }));

    fireEvent.click(await screen.findByRole("button", { name: "Link to Kim Lee (artist)" }));

    await waitFor(() =>
      expect(fetchMock.mock.calls.some(([url]) => url.endsWith("/r2/link"))).toBe(true),
    );
    const [, init] = fetchMock.mock.calls.find(([url]) => url.endsWith("/r2/link"));
    expect(JSON.parse(init.body)).toEqual({ target_id: "p2" });
    expect(await screen.findByText("Every name MAL gave was matched.")).toBeInTheDocument();
  });
});
