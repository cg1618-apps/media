// Frontend: the viewer's own rating of a grouping tier on the Add page.
//
// A rating and an expectation of a tier are the viewer's own, kept per
// account under self.list. The Collection, Franchise and Series tabs draw My
// Rating and Expectation fields only for a viewer who keeps a list, and what
// was chosen rides in the create's one POST as `rating` ({my_rating,
// expectation}) - left out when nothing was chosen or the viewer keeps no
// list. Nothing is sent to /api/me/ratings. The franchise an entry's save
// quick-creates carries no expectation either.
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { beforeEach, describe, expect, it, vi } from "vitest";

import Add from "./Add";
import * as notesApi from "../notes/api";

vi.mock("../notes/api");

const showToast = vi.fn();
vi.mock("../../hooks/useToast", () => ({
  useToast: () => ({ showToast }),
}));

// Whether the viewer keeps a list (self.list); everything else is held.
const viewer = { keepsList: true };
vi.mock("../../contexts/AuthContext", () => ({
  useAuth: () => ({
    has: (permission) => permission !== "self.list" || viewer.keepsList,
    visibleGatedTypes: [],
    user: { username: "admin" },
    modes: [],
  }),
}));

const FRANCHISE = { system_id: "f1", franchise_name_en: "Test Franchise" };

function json(body, ok = true) {
  return Promise.resolve({
    ok,
    status: ok ? 200 : 500,
    statusText: ok ? "OK" : "boom",
    json: () => Promise.resolve(body),
  });
}

function mockFetch({ createOk = true } = {}) {
  return vi.fn((url, options = {}) => {
    const u = String(url);
    const method = options.method || "GET";
    if (u.startsWith("/api/me/ratings/") && method === "PUT") {
      const [, , , ownerType, ownerId] = u.split("/");
      const body = JSON.parse(options.body);
      return json(
        {
          owner_type: ownerType,
          owner_id: ownerId,
          my_rating: body.my_rating ?? null,
          expectation: body.expectation ?? null,
        },
      );
    }
    if (u === "/api/collection/" && method === "POST")
      return json({ system_id: "c-new", collection_name_en: "Marvel" });
    if (u === "/api/franchise/" && method === "POST")
      return createOk
        ? json({ system_id: "f-new", franchise_name_en: "New Franchise" })
        : json({ detail: "Not saved: no." }, false);
    if (u === "/api/series/" && method === "POST")
      return json({ system_id: "s-new", series_name_en: "Saga" });
    if (u === "/api/anime/" && method === "POST")
      return json({ system_id: "a-new", anime_name_en: "Test Anime" });
    if (u === "/api/person/" && method === "POST")
      return json({ system_id: "p-new", display_name: "Kana Hanazawa" });
    if (u === "/api/studio/" && method === "POST")
      return json({ system_id: "st-new", display_name: "Sunrise" });
    if (u === "/api/publisher/" && method === "POST")
      return json({ system_id: "pb-new", display_name: "Muse" });
    if (u.startsWith("/api/franchise/") && method === "GET") return json([FRANCHISE]);
    return json([]);
  });
}

function mount() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <Add />
    </QueryClientProvider>,
  );
}

function inputUnder(labelText) {
  return screen.getByText(labelText).parentElement.querySelector("input");
}

async function openTab(user, name) {
  await waitFor(() => expect(screen.queryByText(/loading/i)).not.toBeInTheDocument());
  await user.click(screen.getByRole("button", { name: /structure/i }));
  await user.click(screen.getByRole("button", { name: new RegExp(`^${name}$`) }));
}

const createCall = (path) =>
  fetch.mock.calls.find(([url, opts]) => String(url) === path && opts?.method === "POST");

const createBody = (path) => JSON.parse(createCall(path)[1].body);

const ratingPuts = () =>
  fetch.mock.calls
    .filter(([url, opts]) => String(url).startsWith("/api/me/ratings/") && opts?.method === "PUT")
    .map(([url, opts]) => ({ url: String(url), body: JSON.parse(opts.body) }));

beforeEach(() => {
  showToast.mockReset();
  viewer.keepsList = true;
  vi.mocked(notesApi.fetchSections).mockResolvedValue([]);
  vi.mocked(notesApi.fetchNotes).mockResolvedValue([]);
  vi.stubGlobal("fetch", mockFetch());
  vi.stubGlobal("scrollTo", vi.fn());
});

describe("Add page — a viewer who keeps a list rates the group it creates", () => {
  it("the Franchise tab sends rating and expectation in its one POST", async () => {
    const user = userEvent.setup();
    mount();
    await openTab(user, "Franchise");
    await user.type(
      await screen.findByPlaceholderText("English franchise name"),
      "New Franchise",
    );
    await user.selectOptions(screen.getByLabelText("My Rating"), "A");
    await user.selectOptions(screen.getByLabelText("Expectation"), "High");
    await user.click(screen.getByRole("button", { name: /append entry/i }));

    await waitFor(() =>
      expect(showToast).toHaveBeenCalledWith("success", "Franchise added successfully."),
    );
    const body = createBody("/api/franchise/");
    expect(body.rating).toEqual({ my_rating: "A", expectation: "High" });
    expect(ratingPuts()).toHaveLength(0);
    expect(body).not.toHaveProperty("my_rating");
    expect(body).not.toHaveProperty("franchise_expectation");
    expect(body).not.toHaveProperty("expectation");
  });

  it("the Collection tab sends a rating and an expectation in its one POST", async () => {
    const user = userEvent.setup();
    mount();
    await openTab(user, "Collection");
    await user.type(inputUnder("Collection Name EN"), "Marvel");
    await user.selectOptions(screen.getByLabelText("My Rating"), "S");
    await user.selectOptions(screen.getByLabelText("Expectation"), "Low");
    await user.click(screen.getByRole("button", { name: /append entry/i }));

    await waitFor(() =>
      expect(showToast).toHaveBeenCalledWith("success", "Collection added successfully."),
    );
    expect(createBody("/api/collection/").rating).toEqual({
      my_rating: "S",
      expectation: "Low",
    });
    expect(ratingPuts()).toHaveLength(0);
  });

  it("the Series tab sends a rating and an expectation in its one POST", async () => {
    const user = userEvent.setup();
    mount();
    await openTab(user, "Series");
    await user.type(screen.getByPlaceholderText("Search existing franchises..."), "Test");
    await user.click(await screen.findByText("Test Franchise"));
    await user.type(inputUnder("Series Name EN"), "Saga");
    await user.selectOptions(screen.getByLabelText("My Rating"), "B");
    await user.selectOptions(screen.getByLabelText("Expectation"), "Medium");
    await user.click(screen.getByRole("button", { name: /append entry/i }));

    await waitFor(() =>
      expect(showToast).toHaveBeenCalledWith("success", "Series added successfully."),
    );
    expect(createBody("/api/series/").rating).toEqual({
      my_rating: "B",
      expectation: "Medium",
    });
    expect(ratingPuts()).toHaveLength(0);
  });

  it("sends no rating when nothing was chosen", async () => {
    const user = userEvent.setup();
    mount();
    await openTab(user, "Franchise");
    await user.type(
      await screen.findByPlaceholderText("English franchise name"),
      "New Franchise",
    );
    expect(screen.getByLabelText("My Rating")).toHaveValue("");
    await user.click(screen.getByRole("button", { name: /append entry/i }));

    await waitFor(() => expect(createCall("/api/franchise/")).toBeTruthy());
    await waitFor(() =>
      expect(showToast).toHaveBeenCalledWith("success", "Franchise added successfully."),
    );
    expect(createBody("/api/franchise/")).not.toHaveProperty("rating");
    expect(ratingPuts()).toHaveLength(0);
  });

  it("a refused franchise save says why, and no rating is written apart from it", async () => {
    vi.stubGlobal("fetch", mockFetch({ createOk: false }));
    const user = userEvent.setup();
    mount();
    await openTab(user, "Franchise");
    await user.type(
      await screen.findByPlaceholderText("English franchise name"),
      "New Franchise",
    );
    await user.selectOptions(screen.getByLabelText("My Rating"), "A");
    await user.click(screen.getByRole("button", { name: /append entry/i }));

    await waitFor(() =>
      expect(showToast).toHaveBeenCalledWith("error", "Not saved: no."),
    );
    expect(createBody("/api/franchise/").rating).toEqual({ my_rating: "A" });
    expect(ratingPuts()).toHaveLength(0);
    expect(showToast).not.toHaveBeenCalledWith("success", expect.anything());
  });
});

describe("Add page — a viewer without a list sees and sends no rating", () => {
  beforeEach(() => {
    viewer.keepsList = false;
  });

  it("the Franchise tab offers neither, and its save sends neither", async () => {
    const user = userEvent.setup();
    mount();
    await openTab(user, "Franchise");
    await user.type(
      await screen.findByPlaceholderText("English franchise name"),
      "New Franchise",
    );
    expect(screen.queryByLabelText("My Rating")).not.toBeInTheDocument();
    expect(screen.queryByLabelText("Expectation")).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /append entry/i }));
    await waitFor(() => expect(createCall("/api/franchise/")).toBeTruthy());
    const body = JSON.parse(createCall("/api/franchise/")[1].body);
    expect(body.franchise_name_en).toBe("New Franchise");
    expect(body).not.toHaveProperty("my_rating");
    expect(body).not.toHaveProperty("franchise_expectation");
    expect(body).not.toHaveProperty("rating");
    await waitFor(() =>
      expect(showToast).toHaveBeenCalledWith("success", "Franchise added successfully."),
    );
    expect(ratingPuts()).toHaveLength(0);
  });

  it.each(["Collection", "Series"])("the %s tab offers no rating", async (name) => {
    const user = userEvent.setup();
    mount();
    await openTab(user, name);
    expect(await screen.findByText(`${name} Name EN`)).toBeInTheDocument();
    expect(screen.queryByLabelText("My Rating")).not.toBeInTheDocument();
  });

  it("the franchise an anime's save quick-creates carries no expectation", async () => {
    const user = userEvent.setup();
    mount();
    await waitFor(() => expect(screen.queryByText(/loading/i)).not.toBeInTheDocument());
    await user.type(screen.getByPlaceholderText("English title"), "Test Anime");
    // A franchise named but not picked: the save offers to create it.
    await user.type(
      screen.getByPlaceholderText("Search or type new franchise..."),
      "Brand New",
    );
    await user.click(screen.getByRole("button", { name: /append entry/i }));

    const dialog = await screen.findByRole("dialog");
    expect(dialog).not.toHaveTextContent("Expectation");
    await user.click(screen.getByRole("button", { name: "Create and proceed" }));

    await waitFor(() => expect(createCall("/api/franchise/")).toBeTruthy());
    const body = JSON.parse(createCall("/api/franchise/")[1].body);
    expect(body.franchise_name_en).toBe("Test Anime");
    expect(body).not.toHaveProperty("franchise_expectation");
  });
});

// An entity's rating is the viewer's own too, and an entity has no
// expectation: the Person and Studio tabs send the rating alone, under
// `rating`, in the create's one POST.
describe("Add page — a viewer who keeps a list rates the entity it creates", () => {
  async function openEntityTab(user, name) {
    await waitFor(() => expect(screen.queryByText(/loading/i)).not.toBeInTheDocument());
    await user.click(screen.getByRole("button", { name: "Entity" }));
    await user.click(screen.getByRole("button", { name: new RegExp(`^${name}$`) }));
  }

  it.each([
    ["Person", "/api/person/", "Kana Hanazawa"],
    ["Studio", "/api/studio/", "Sunrise"],
  ])("the %s tab sends the rating alone in its one POST", async (name, create, typed) => {
    const user = userEvent.setup();
    mount();
    await openEntityTab(user, name);
    // The first name field - the Person tab leads with a MAL search box.
    const nameInput = screen
      .getAllByRole("textbox")
      .find((el) => !/search/i.test(el.getAttribute("aria-label") || ""));
    await user.type(nameInput, typed);
    expect(screen.queryByLabelText("Expectation")).not.toBeInTheDocument();
    await user.selectOptions(screen.getByLabelText("My Rating"), "A+");
    await user.click(screen.getByRole("button", { name: /append entry/i }));

    await waitFor(() => expect(createCall(create)).toBeDefined());
    const body = createBody(create);
    expect(body.rating).toEqual({ my_rating: "A+" });
    expect(body).not.toHaveProperty("my_rating");
    expect(ratingPuts()).toHaveLength(0);
  });

  it("the Person tab offers no rating to a viewer who keeps no list", async () => {
    viewer.keepsList = false;
    const user = userEvent.setup();
    mount();
    await openEntityTab(user, "Person");
    expect(screen.getAllByRole("textbox").length).toBeGreaterThan(0);
    expect(screen.queryByLabelText("My Rating")).not.toBeInTheDocument();
  });
});

// The catalogue POST of every entity with a content rating carries it: Normal
// unless the admin picks another.
describe("Add page — the entity tabs send a content rating", () => {
  async function openEntityTab(user, name) {
    await waitFor(() => expect(screen.queryByText(/loading/i)).not.toBeInTheDocument());
    await user.click(screen.getByRole("button", { name: "Entity" }));
    await user.click(screen.getByRole("button", { name: new RegExp(`^${name}$`) }));
  }

  async function typeName(user, typed) {
    const nameInput = screen
      .getAllByRole("textbox")
      .find((el) => !/search/i.test(el.getAttribute("aria-label") || ""));
    await user.type(nameInput, typed);
  }

  it.each([
    ["Person", "/api/person/", "Kana Hanazawa"],
    ["Studio", "/api/studio/", "Sunrise"],
    ["Publisher", "/api/publisher/", "Muse"],
  ])("the %s tab sends Normal by default and the picked rating otherwise", async (name, create, typed) => {
    const user = userEvent.setup();
    mount();
    await openEntityTab(user, name);
    await typeName(user, typed);
    expect(screen.getByLabelText("Content rating")).toHaveValue("normal");
    await user.selectOptions(screen.getByLabelText("Content rating"), "borderline");
    await user.click(screen.getByRole("button", { name: /append entry/i }));

    await waitFor(() => expect(createCall(create)).toBeDefined());
    expect(JSON.parse(createCall(create)[1].body).content_rating).toBe("borderline");
  });
});
