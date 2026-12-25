// Frontend: the h-game detail page.
//
// What it has that Game's page does not: the multi-choice facts (null is "not
// recorded", [] is "none of these"), the DLsite links beside Steam under
// Where to Play, and 亮點 Highlights, a personal section whose group order is
// the viewer's own highlight_group_order - moved on the page by a holder of
// self.personal_notes and saved whole by PUT /api/me/highlight-group-order,
// never by the entry PATCH.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";

import { AuthProvider } from "../../contexts/AuthContext";
import { ToastProvider } from "../../hooks/useToast";
import HGame, { choiceText } from "./HGame";

// The registry entry as GET /api/notes/sections serves it for an h-game: no
// owner_where, since every h-game takes it.
const HIGHLIGHTS = {
  key: "h_game_highlights",
  shape: "structured",
  scope: "personal",
  label: "亮點 Highlights",
  require_any: [],
  hierarchical: false,
  group_by: "female_characters",
  owner_where: {},
  fields: [
    {
      key: "female_characters",
      label: "Female Characters",
      type: "names",
      column: null,
      required: true,
      options: [],
    },
    { key: "route_scene", label: "Route / Scene", type: "text", column: "locator", options: [] },
  ],
};

const note = (id, female) => ({
  system_id: id,
  section: "h_game_highlights",
  locator: null,
  content: null,
  kind: null,
  status: null,
  fields: { female_characters: female },
});

const ENTRY = {
  // No public_id: useCanonicalPath would otherwise rewrite the URL to it,
  // and the mock below answers for the system_id only.
  system_id: "hg1",
  h_game_name_en: "Aitch Game",
  franchise_id: null,
  series_id: null,
  cover_image_file: null,
  sources: [],
  content_labels: [],
  credit_refs: {},
  copies: [],
  steam_link: "https://store.steampowered.com/app/1/",
  dlsite_link_jp: "https://www.dlsite.com/maniax/work/=/product_id/RJ1.html",
  dlsite_link_tw: null,
  dialogue_audio: [],
  h_presentation: null,
  art_style: ["2D", "Live2D"],
  platform: ["Steam", "DLsite"],
  highlight_group_order: ["Ahri", "Bora"],
};

// A `user`: its own notes and list, no catalogue writes.
const USER_PERMISSIONS = ["self.list", "self.personal_notes"];

function mockFetch(entry, notes, permissions = USER_PERMISSIONS) {
  const fetchMock = vi.fn((url, options = {}) => {
    const u = String(url);
    let body = [];
    if (u.startsWith("/api/auth/me")) {
      body = {
        is_admin: permissions.includes("manage.catalog"),
        username: "cg1618",
        role: permissions.includes("manage.catalog") ? "super" : "user",
        permissions,
        visible_gated_types: ["h-comic", "h-game"],
      };
    } else if (u.startsWith("/api/me/highlight-group-order/")) {
      body = { media_id: entry.system_id, ...JSON.parse(options.body) };
    } else if (u.startsWith(`/api/h-game/${entry.system_id}`)) {
      body =
        options.method === "PATCH" ? { ...entry, ...JSON.parse(options.body) } : entry;
    } else if (u.startsWith("/api/notes/sections")) {
      body = [HIGHLIGHTS];
    } else if (u.startsWith("/api/notes")) {
      body = notes;
    }
    return Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve(body) });
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

afterEach(() => vi.unstubAllGlobals());

function mount() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <AuthProvider>
        <ToastProvider>
          <MemoryRouter initialEntries={["/h-game/hg1"]}>
            <Routes>
              <Route path="/h-game/:publicId/:slug?" element={<HGame />} />
            </Routes>
          </MemoryRouter>
        </ToastProvider>
      </AuthProvider>
    </QueryClientProvider>
  );
}

describe("choiceText", () => {
  it("keeps not-recorded and none-of-these apart", () => {
    expect(choiceText(null)).toBeNull();
    expect(choiceText(undefined)).toBeNull();
    expect(choiceText([])).toBe("None");
    expect(choiceText(["一般對話", "H場景"])).toBe("一般對話 · H場景");
  });
});

describe("HGame detail page", () => {
  it("lists the DLsite link beside Steam under Where to Play", async () => {
    mockFetch(ENTRY, []);
    mount();
    await screen.findByRole("heading", { name: "Aitch Game" });
    const play = screen.getByRole("region", { name: "Where to Play" });
    expect(within(play).getByRole("link", { name: /Steam store page/ })).toHaveAttribute(
      "href",
      ENTRY.steam_link
    );
    expect(within(play).getByRole("link", { name: /DLsite \(JP\)/ })).toHaveAttribute(
      "href",
      ENTRY.dlsite_link_jp
    );
    // No TW link recorded, so no TW row.
    expect(within(play).queryByRole("link", { name: /DLsite \(TW\)/ })).toBeNull();
  });

  it("orders highlight groups by the viewer's order and saves a move whole to /api/me", async () => {
    const fetchMock = mockFetch(ENTRY, [note("n1", ["Bora"]), note("n2", ["Ahri"])]);
    mount();
    expect(await screen.findByText("亮點 Highlights")).toBeInTheDocument();
    // Bora's row came first, but the stored order puts Ahri first.
    const names = () =>
      screen
        .getAllByTestId("group-header")
        .map((h) => within(h).getByRole("heading").textContent);
    expect(names()).toEqual(["Ahri", "Bora"]);

    fireEvent.keyDown(await screen.findByLabelText("Reorder group Bora"), { key: "ArrowUp" });

    const findPut = () =>
      fetchMock.mock.calls.find(
        ([url, options]) =>
          String(url) === "/api/me/highlight-group-order/hg1" && options?.method === "PUT"
      );
    await waitFor(() => expect(findPut()).toBeDefined());
    const put = findPut();
    // The handles stay frozen until that save has come back.
    await waitFor(() => expect(screen.getByLabelText("Reorder group Ahri")).not.toBeDisabled());
    expect(JSON.parse(put[1].body)).toEqual({ group_order: ["Bora", "Ahri"] });
    // The entry PATCH no longer carries the order.
    expect(
      fetchMock.mock.calls.some(([, options]) => options?.method === "PATCH")
    ).toBe(false);
  });

  // The mirror: two groups, so a reorder would be offered if the gate let it.
  it("offers no group reorder to a viewer without self.personal_notes", async () => {
    mockFetch(ENTRY, [note("n1", ["Bora"]), note("n2", ["Ahri"])], ["manage.catalog"]);
    mount();
    expect(await screen.findByText("亮點 Highlights")).toBeInTheDocument();
    expect(screen.getAllByTestId("group-header")).toHaveLength(2);
    expect(screen.queryByLabelText("Reorder group Bora")).toBeNull();
    expect(screen.queryByLabelText("Reorder group Ahri")).toBeNull();
  });

  // An empty studio_refs is what bites: `[].length` is 0, and React prints a
  // bare 0 where a false condition prints nothing.
  // The viewer's copies are edited in the Copies section, not on the My
  // tracker card; with none yet, the section still shows for a viewer who can
  // track, so a first copy can be added.
  it("edits copies in the Copies section, not on the My tracker card", async () => {
    mockFetch(ENTRY, []);
    mount();
    await screen.findByRole("heading", { name: "Aitch Game" });
    const copies = (await screen.findByRole("heading", { name: "Copies" })).closest("section");
    expect(screen.queryByRole("combobox", { name: /^Storefront for/ })).toBeNull();

    fireEvent.click(within(copies).getByRole("button", { name: "Edit" }));
    fireEvent.click(within(copies).getByRole("button", { name: /Add copy/i }));
    expect(within(copies).getAllByRole("combobox", { name: /^Storefront for/ })).toHaveLength(1);
  });

  // Mirror case: no self.list, so no copies of the viewer's, no Edit, and
  // with none recorded no section at all.
  it("shows no Copies section to a viewer without self.list when there are none", async () => {
    mockFetch(ENTRY, [], []);
    mount();
    await screen.findByRole("heading", { name: "Aitch Game" });
    expect(screen.queryByRole("heading", { name: "Copies" })).toBeNull();
  });

  it("prints no stray zero when no developer is credited", async () => {
    mockFetch({ ...ENTRY, studio: null, studio_refs: [] }, []);
    mount();
    await screen.findByRole("heading", { name: "Aitch Game" });
    expect(screen.queryByText("0")).toBeNull();
  });

  it("splits the h-game's facts across Information, Presentation, Production & Release and Library", async () => {
    mockFetch(
      {
        ...ENTRY,
        playstyle: "ADV",
        studio: "Aitch Soft",
        release_status: "Released",
        sound_effect: ["Moans"],
        price_original_jp: "2200",
        ownership: "Owned",
      },
      []
    );
    mount();

    const card = async (title) =>
      within((await screen.findByRole("heading", { name: title })).closest("section"));

    const info = await card("Information");
    expect(info.getByText("ADV")).toBeInTheDocument();
    expect(info.getByText("Steam · DLsite")).toBeInTheDocument();
    expect(info.queryByText("2D · Live2D")).toBeNull();

    const presentation = await card("Presentation");
    expect(presentation.getByText("2D · Live2D")).toBeInTheDocument();
    expect(presentation.getByText("Moans")).toBeInTheDocument();

    const production = await card("Production & Release");
    expect(production.getByText("Aitch Soft")).toBeInTheDocument();
    expect(production.getByText("Released")).toBeInTheDocument();

    expect(production.getByText("JPY 2200")).toBeInTheDocument();

    const both = await card("Library & Copies");
    expect(both.getByRole("heading", { name: "Library" })).toBeInTheDocument();
    expect((await card("Library")).getByText("Owned")).toBeInTheDocument();
  });

  it("gives Genre, Theme and each h-genre a row of their own on the Genres card", async () => {
    mockFetch(
      {
        ...ENTRY,
        h_game_genre: "ADV",
        h_game_theme: "Fantasy",
        h_genre_plot: "Romance",
        h_genre_appearance: "Elf",
        h_genre_relation: "Couple",
      },
      []
    );
    mount();

    const body = (await screen.findByRole("heading", { name: "Genres" }))
      .nextElementSibling;
    expect([...body.children].map((row) => row.textContent)).toEqual([
      "GenreADV",
      "ThemeFantasy",
      "Genre PlotRomance",
      "Genre AppearanceElf",
      "Genre RelationCouple",
    ]);
  });

  it("shows the recorded time-to-beat figures on Information", async () => {
    mockFetch(
      { ...ENTRY, hltb_main: null, hltb_main_extra: 12, hltb_completionist: 20.5 },
      []
    );
    mount();

    const info = within(
      (await screen.findByRole("heading", { name: "Information" })).closest("section")
    );
    expect(info.queryByText("Time to Beat (Main)")).toBeNull();
    expect(info.getByText("Time to Beat (Main + Extra)")).toBeInTheDocument();
    expect(info.getByText("12 h")).toBeInTheDocument();
    expect(info.getByText("Time to Beat (Completionist)")).toBeInTheDocument();
    expect(info.getByText("20.5 h")).toBeInTheDocument();
  });

  it("leaves the time-to-beat row out when no figure is recorded", async () => {
    mockFetch(ENTRY, []);
    mount();
    await screen.findByRole("heading", { name: "Aitch Game" });
    expect(screen.queryByText(/Time to Beat/)).toBeNull();
  });
});
