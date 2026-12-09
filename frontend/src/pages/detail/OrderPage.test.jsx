// Frontend: tests for the full order page's way into the editor.
//
// "Edit this order" opens /orders on this order (?order=<system_id>),
// scoped to its owner (?owner=<tier>:<system_id>), not on the page's start.
// The scope above the title is the guide's type filter on a cross-type order,
// and a static pill on a single-type one.
import { fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import OrderPage from "./OrderPage";

let isAdmin = true;

vi.mock("../../contexts/AuthContext", () => ({
  useAuth: () => ({ isAdmin, has: () => false }),
}));

vi.mock("../../components/tracker/FollowOrderButton", () => ({
  default: () => null,
  followOf: (follows, listId) =>
    (follows || []).find((f) => f.list.system_id === listId),
}));

// The viewer's follows. A test that follows the order puts one here.
let follows = [];
vi.mock("../../api/mutations/useOrderFollows", () => ({
  useOrderFollows: () => ({ data: follows }),
  useToggleSkip: () => ({ mutate: skipMutate, isPending: false }),
}));
const skipMutate = vi.fn();

vi.mock("../../hooks/useToast", () => ({
  useToast: () => ({ showToast: vi.fn() }),
}));

vi.mock("../../hooks/useCanonicalPath", () => ({
  useCanonicalPath: () => {},
}));

const ORDER = {
  system_id: "L1",
  public_id: 7,
  list_name: "Main order",
  franchise_id: "FR001",
  media_types: [],
  items: [],
};

// The order the detail fetch answers with; a test swaps in one with steps.
let order = ORDER;

function jsonRes(body) {
  return Promise.resolve({ ok: true, json: () => Promise.resolve(body) });
}

beforeEach(() => {
  isAdmin = true;
  order = ORDER;
  follows = [];
  skipMutate.mockReset();
  vi.stubGlobal(
    "fetch",
    vi.fn((url) => {
      const u = String(url);
      if (u.startsWith("/api/order/lists?")) return jsonRes([ORDER]);
      if (u.startsWith("/api/franchise/")) {
        return jsonRes({ system_id: "FR001", franchise_name_en: "Elden Ring" });
      }
      return jsonRes(order);
    }),
  );
});

function renderPage() {
  render(
    <MemoryRouter initialEntries={["/order/7"]}>
      <Routes>
        <Route path="/order/:publicId/:slug?" element={<OrderPage />} />
      </Routes>
    </MemoryRouter>,
  );
}

describe("OrderPage edit link", () => {
  it("opens this order in the editor, scoped to its owner", async () => {
    renderPage();
    const link = await screen.findByRole("link", { name: "Edit this order" });
    expect(
      Object.fromEntries(new URL(link.getAttribute("href"), "http://x").searchParams),
    ).toEqual({ owner: "franchise:FR001", order: "L1" });
  });

  it("sits at the left of the admin strip, with no Admin caption", async () => {
    renderPage();
    const link = await screen.findByRole("link", { name: "Edit this order" });
    const group = screen.getByRole("group", { name: "Edit actions" });
    expect(group).toContainElement(link);
    expect(group.parentElement.textContent).not.toMatch(/admin/i);
  });

  it("draws no link for a guest", async () => {
    isAdmin = false;
    renderPage();
    await screen.findByText("Main order");
    expect(screen.queryByRole("link", { name: "Edit this order" })).toBeNull();
  });
});

const step = (id, name, media_type, section_id = null) => ({
  system_id: id,
  entry_id: `E-${id}`,
  display_name: name,
  media_type,
  section_id,
  importance: "Normal",
});

// Two movies and two TV shows, interleaved, the first two inside a part: a
// filter that renumbered, or dropped the part box, would show on either type.
const CROSS = {
  ...ORDER,
  media_types: ["movie", "tv-show"],
  item_count: 4,
  sections: [{ system_id: "S1", position: 1, section_name: "Part 1" }],
  items: [
    step("i1", "Film A", "movie", "S1"),
    step("i2", "Show B", "tv-show", "S1"),
    step("i3", "Film C", "movie"),
    step("i4", "Show D", "tv-show"),
  ],
};

/** The number drawn on the step named `name`. */
const stepNumber = (name) =>
  within(screen.getByText(name).closest("li")).getByText(/^\d+$/).textContent;

describe("OrderPage type filter", () => {
  it("narrows a cross-type order to the picked type, keeping step numbers", async () => {
    order = CROSS;
    renderPage();
    await screen.findByText("Film A");

    const filter = screen.getByRole("group", { name: "Filter steps by type" });
    expect(within(filter).getByText("Cross-type")).toBeTruthy();
    expect(
      within(filter).getAllByRole("button").map((b) => b.textContent),
    ).toEqual(["All", "Movie", "TV Show"]);
    expect(
      within(filter).getByRole("button", { name: "All" }).getAttribute("aria-pressed"),
    ).toBe("true");

    fireEvent.click(within(filter).getByRole("button", { name: "TV Show" }));

    expect(screen.queryByText("Film A")).toBeNull();
    expect(screen.queryByText("Film C")).toBeNull();
    expect(stepNumber("Show B")).toBe("2");
    expect(stepNumber("Show D")).toBe("4");
    // The part keeps its box, holding only what the filter left in it.
    expect(screen.getByText("Part 1")).toBeTruthy();
    expect(screen.getByText("1 step")).toBeTruthy();

    fireEvent.click(within(filter).getByRole("button", { name: "All" }));

    expect(["Film A", "Show B", "Film C", "Show D"].map(stepNumber)).toEqual([
      "1",
      "2",
      "3",
      "4",
    ]);
  });

  it("returns to every step when the picked type is clicked again", async () => {
    order = CROSS;
    renderPage();
    await screen.findByText("Film A");

    const movie = screen.getByRole("button", { name: "Movie" });
    fireEvent.click(movie);
    expect(screen.queryByText("Show B")).toBeNull();
    expect(stepNumber("Film C")).toBe("3");

    fireEvent.click(movie);
    expect(screen.getByText("Show B")).toBeTruthy();
    expect(movie.getAttribute("aria-pressed")).toBe("false");
  });

  it("draws a single-type order's type as a pill with nothing to press", async () => {
    order = {
      ...ORDER,
      media_types: ["anime"],
      items: [step("i1", "Show A", "anime"), step("i2", "Show B", "anime")],
    };
    renderPage();
    await screen.findByText("Show A");

    const scope = screen.getByTestId("order-type-scope");
    expect(within(scope).getByText("Single-type")).toBeTruthy();
    expect(within(scope).getByText("Anime")).toBeTruthy();
    expect(within(scope).queryAllByRole("button")).toEqual([]);
    expect(screen.queryByRole("group", { name: "Filter steps by type" })).toBeNull();
  });

  it("offers the filter on a cross-type order only (mirror of the above)", async () => {
    order = CROSS;
    renderPage();
    await screen.findByText("Film A");

    const scope = screen.getByTestId("order-type-scope");
    expect(within(scope).getAllByRole("button")).toHaveLength(3);
    expect(within(scope).queryByText("Single-type")).toBeNull();
  });
});

describe("OrderPage skip toggles", () => {
  const FOLLOW = {
    list: { system_id: "L1", public_id: 7 },
    importance: "Normal",
    skipped: ["i3"],
  };

  it("gives a follower a skip toggle on every step, pressed where skipped", async () => {
    order = CROSS;
    follows = [FOLLOW];
    renderPage();
    await screen.findByText("Film A");

    const toggles = screen.getAllByRole("button", { name: /^Skip/ });
    expect(toggles.map((b) => b.textContent)).toEqual([
      "Skip",
      "Skip",
      "Skipped",
      "Skip",
    ]);
    expect(
      within(screen.getByText("Film C").closest("li")).getByRole("button", {
        name: "Skipped",
      }),
    ).toHaveAttribute("aria-pressed", "true");
  });

  it("marks the step it sits beside", async () => {
    order = CROSS;
    follows = [FOLLOW];
    renderPage();
    await screen.findByText("Film A");

    const row = screen.getByText("Show B").closest("li");
    fireEvent.click(within(row).getByRole("button", { name: "Skip" }));
    expect(skipMutate).toHaveBeenCalledWith(
      { listId: "L1", stepId: "i2", skipped: false },
      expect.anything(),
    );
  });

  it("draws no toggle for a viewer who does not follow the order", async () => {
    order = CROSS;
    follows = [{ ...FOLLOW, list: { system_id: "OTHER", public_id: 9 } }];
    renderPage();
    await screen.findByText("Film A");
    expect(screen.queryByRole("button", { name: /^Skip/ })).toBeNull();
  });
});

describe("OrderPage hide skipped", () => {
  const FOLLOW = {
    list: { system_id: "L1", public_id: 7 },
    importance: "Normal",
    skipped: ["i2"],
  };

  it("hides the follower's skipped steps, keeping every step's number", async () => {
    order = CROSS;
    follows = [FOLLOW];
    renderPage();
    await screen.findByText("Film A");

    const toggle = screen.getByRole("button", { name: "Hide skipped (1)" });
    expect(toggle).toHaveAttribute("aria-pressed", "false");
    fireEvent.click(toggle);

    expect(toggle).toHaveAttribute("aria-pressed", "true");
    expect(screen.queryByText("Show B")).toBeNull();
    expect(["Film A", "Film C", "Show D"].map(stepNumber)).toEqual(["1", "3", "4"]);

    fireEvent.click(toggle);
    expect(screen.getByText("Show B")).toBeTruthy();
  });

  it("is not offered to a viewer who does not follow the order", async () => {
    order = CROSS;
    follows = [];
    renderPage();
    await screen.findByText("Film A");
    expect(screen.queryByRole("button", { name: /Hide skipped/ })).toBeNull();
  });
});

describe("OrderPage clear all", () => {
  const FOLLOW = {
    list: { system_id: "L1", public_id: 7 },
    importance: "Normal",
    skipped: ["i2"],
  };
  const WITH_OPTIONAL = {
    ...CROSS,
    items: CROSS.items.map((s) =>
      s.system_id === "i3" ? { ...s, importance: "Optional" } : s,
    ),
  };

  it("is drawn only while a filter is on", async () => {
    order = WITH_OPTIONAL;
    follows = [FOLLOW];
    renderPage();
    await screen.findByText("Film A");
    expect(screen.queryByRole("button", { name: "Clear all" })).toBeNull();

    fireEvent.click(screen.getByRole("button", { name: "Hide optional (1)" }));
    expect(screen.getByRole("button", { name: "Clear all" })).toBeTruthy();
  });

  it("resets the type, importance and skipped filters at once", async () => {
    order = WITH_OPTIONAL;
    follows = [FOLLOW];
    renderPage();
    await screen.findByText("Film A");

    fireEvent.click(screen.getByRole("button", { name: "Movie" }));
    fireEvent.click(screen.getByRole("button", { name: "Hide optional (1)" }));
    fireEvent.click(screen.getByRole("button", { name: "Hide skipped (1)" }));
    expect(screen.queryByText("Film C")).toBeNull();

    fireEvent.click(screen.getByRole("button", { name: "Clear all" }));

    expect(["Film A", "Show B", "Film C", "Show D"].map(stepNumber)).toEqual([
      "1",
      "2",
      "3",
      "4",
    ]);
    const types = screen.getByRole("group", { name: "Filter steps by type" });
    expect(within(types).getByRole("button", { name: "All" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    expect(screen.getByRole("button", { name: "Hide optional (1)" })).toHaveAttribute(
      "aria-pressed",
      "false",
    );
    expect(screen.getByRole("button", { name: "Hide skipped (1)" })).toHaveAttribute(
      "aria-pressed",
      "false",
    );
    expect(screen.queryByRole("button", { name: "Clear all" })).toBeNull();
  });
});

// The breadcrumb and Other orders follow the order's owner, whichever of the
// three it is.
describe("OrderPage owner", () => {
  const owners = {
    franchise: { franchise_id: "FR001", body: { system_id: "FR001", public_id: 3, franchise_name_en: "Elden Ring" }, name: "Elden Ring", label: "Franchise" },
    series: { series_id: "SE001", body: { system_id: "SE001", public_id: 4, series_name_en: "Shadow Saga" }, name: "Shadow Saga", label: "Series" },
    collection: { collection_id: "CO001", body: { system_id: "CO001", public_id: 5, collection_name_en: "Souls Umbrella" }, name: "Souls Umbrella", label: "Collection" },
  };

  function stubOwner(tier) {
    const { body } = owners[tier];
    const ids = Object.fromEntries(
      ["franchise_id", "series_id", "collection_id"].map((k) => [k, owners[tier][k] ?? null]),
    );
    order = { ...ORDER, ...ids };
    const sibling = { ...order, system_id: "L2", public_id: 8, list_name: "Release order" };
    vi.stubGlobal(
      "fetch",
      vi.fn((url) => {
        const u = String(url);
        if (u.startsWith("/api/order/lists?")) return jsonRes([order, sibling]);
        if (u.startsWith(`/api/${tier}/`)) return jsonRes(body);
        if (u.startsWith("/api/order/lists/")) return jsonRes(order);
        return Promise.resolve({ ok: false, status: 404, json: () => Promise.resolve({}) });
      }),
    );
  }

  it.each(["franchise", "series", "collection"])(
    "names a %s owner in the breadcrumb and over its other orders",
    async (tier) => {
      stubOwner(tier);
      renderPage();
      const crumb = await screen.findByRole("navigation", { name: "Breadcrumb" });
      expect(await within(crumb).findByRole("link", { name: owners[tier].name })).toBeInTheDocument();
      expect(within(crumb).getByText(owners[tier].label)).toBeInTheDocument();
      expect(await screen.findByText(`Other orders for ${owners[tier].name}`)).toBeInTheDocument();
      const listCall = fetch.mock.calls
        .map(([u]) => String(u))
        .find((u) => u.startsWith("/api/order/lists?"));
      const id = owners[tier][`${tier}_id`];
      expect(new URL(listCall, "http://x").searchParams.get(`${tier}_id`)).toBe(id);
    },
  );
});
