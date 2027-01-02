// Frontend: the game detail page's progress block.
//
// A game has no episode counter. Its progress is playtime against the
// main-story estimate, plus achievements when the game reports a total —
// so the block must render nothing at all rather than a misleading "0 h".
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";

import { AuthProvider } from "../../contexts/AuthContext";
import { ToastProvider } from "../../hooks/useToast";
import Game, { GameCopiesSection, GameProgress, outOf, yesNo } from "./Game";

describe("GameProgress", () => {
  it("shows playtime against the Main + Extra estimate", () => {
    render(
      <GameProgress game={{ hours_played: 32.5, hltb_main: 45, hltb_main_extra: 70 }} />,
    );
    expect(screen.getByText(/32\.5 h/)).toBeInTheDocument();
    expect(screen.getByText(/70 h/)).toBeInTheDocument();
    expect(screen.queryByText(/45 h/)).not.toBeInTheDocument();
  });

  it("falls back to the Main estimate when Main + Extra is missing", () => {
    render(<GameProgress game={{ hours_played: 32.5, hltb_main: 45 }} />);
    expect(screen.getByText(/45 h/)).toBeInTheDocument();
  });

  it("shows achievements only when a total is known", () => {
    const { rerender } = render(
      <GameProgress game={{ achievements_earned: 12, achievements_total: 40 }} />
    );
    expect(screen.getByText(/12 \/ 40/)).toBeInTheDocument();

    rerender(<GameProgress game={{ achievements_earned: 12 }} />);
    expect(screen.queryByText(/12 \/ 40/)).not.toBeInTheDocument();
  });

  it("renders nothing rather than a zero when there is no playtime", () => {
    const { container } = render(<GameProgress game={{}} />);
    expect(container).toBeEmptyDOMElement();
  });
});

// The renderer for steam_progress_sync, the one boolean left in the card. The
// four completion axes moved to GameCompletionBlock, which has its own tests.
describe("yesNo", () => {
  it("renders the two answers and drops the unknown", () => {
    expect(yesNo(true)).toBe("Yes");
    expect(yesNo(false)).toBe("No");
    expect(yesNo(null)).toBeNull();
    expect(yesNo(undefined)).toBeNull();
  });
});

// The two Metacritic figures sit on different scales — critics out of 100,
// users out of 10 — so each carries its denominator, and an unscored game
// shows the card's em dash rather than a zero.
describe("outOf", () => {
  it("keeps each score on its own scale", () => {
    expect(outOf(96, 100)).toBe("96 / 100");
    expect(outOf(8.6, 10)).toBe("8.6 / 10");
  });

  it("drops a missing or unreadable score", () => {
    expect(outOf(null, 100)).toBeNull();
    expect(outOf("", 10)).toBeNull();
    expect(outOf("n/a", 100)).toBeNull();
  });
});

// The copies a game is owned in are stored and saved by the form, but the
// detail page used to count them in the Info card and never show them. This
// section is the missing display.
describe("GameCopiesSection", () => {
  const steam = {
    system_id: "c1",
    position: 1,
    storefront: "Steam",
    ownership: "Owned",
    copy_format: "Digital",
    acquisition: "Bought",
    price_paid: "9.99",
    price_currency: "USD",
    acquired_date: "2024-05-17",
    remark: "summer sale",
    sell_price: "7.50",
    sell_currency: "EUR",
    hours_played: 12.5,
  };

  it("shows every field of a copy", () => {
    render(<GameCopiesSection copies={[steam]} />);
    expect(screen.getByText("Steam")).toBeInTheDocument();
    expect(screen.getByText("Owned")).toBeInTheDocument();
    expect(screen.getByText("Digital")).toBeInTheDocument();
    expect(screen.getByText("Bought")).toBeInTheDocument();
    expect(screen.getByText("USD 9.99")).toBeInTheDocument();
    expect(screen.getByText("2024-05-17")).toBeInTheDocument();
    expect(screen.getByText("summer sale")).toBeInTheDocument();
    expect(screen.getByText("sold EUR 7.50")).toBeInTheDocument();
    expect(screen.getByText("12.5 h")).toBeInTheDocument();
  });

  it("orders the rows by position", () => {
    const { container } = render(
      <GameCopiesSection
        copies={[
          { system_id: "b", position: 2, storefront: "GOG" },
          { system_id: "a", position: 1, storefront: "Steam" },
        ]}
      />
    );
    expect(container.textContent.indexOf("Steam")).toBeLessThan(
      container.textContent.indexOf("GOG")
    );
  });

  // A price with no currency beside it is still worth showing; a currency
  // with no price is not.
  it("drops an empty price instead of printing a bare currency", () => {
    render(
      <GameCopiesSection copies={[{ system_id: "c", storefront: "GOG", price_currency: "USD" }]} />
    );
    expect(screen.queryByText(/USD/)).not.toBeInTheDocument();
  });

  it("renders nothing when the game has no copies", () => {
    const { container } = render(<GameCopiesSection copies={[]} />);
    expect(container).toBeEmptyDOMElement();
  });

  it("offers no Edit to a viewer who cannot track", () => {
    render(<GameCopiesSection copies={[steam]} />);
    expect(screen.queryByRole("button", { name: "Edit" })).toBeNull();
  });
});

// The Copies section is where the viewer edits their own copies: Edit turns
// it into the form's copies editor, Save writes the list whole through
// PUT /api/me/copies and returns to the read view, Cancel drops the draft.
describe("GameCopiesSection — edit", () => {
  const copies = [
    { system_id: "c2", position: 2, storefront: "GOG", ownership: "Wishlist" },
    { system_id: "c1", position: 1, storefront: "Steam", ownership: "Owned" },
  ];

  afterEach(() => vi.unstubAllGlobals());

  function mountSection(props) {
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    return render(
      <QueryClientProvider client={client}>
        <ToastProvider>
          <GameCopiesSection ownerType="game" mediaId="g1" canEdit {...props} />
        </ToastProvider>
      </QueryClientProvider>
    );
  }

  it("shows Edit to a viewer who can track, and the read view until it is pressed", () => {
    mountSection({ copies });
    expect(screen.getByRole("button", { name: "Edit" })).toBeInTheDocument();
    expect(screen.queryByRole("combobox", { name: /^Storefront for/ })).toBeNull();
  });

  // Empty, the section stays for a viewer who can track, so a first copy
  // can be added; for anyone else it renders nothing (above).
  it("stays, with Edit, when a tracking viewer has no copies", () => {
    mountSection({ copies: [] });
    expect(screen.getByRole("heading", { name: "Copies" })).toBeInTheDocument();
    expect(screen.getByText("No copies.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Edit" })).toBeInTheDocument();
  });

  it("Edit opens the editor and Save writes the whole list, then returns to the read view", async () => {
    const fetchMock = vi.fn(() =>
      Promise.resolve({
        ok: true,
        status: 200,
        json: () => Promise.resolve({ media_id: "g1", copies: [] }),
      })
    );
    vi.stubGlobal("fetch", fetchMock);
    mountSection({ copies });

    fireEvent.click(screen.getByRole("button", { name: "Edit" }));
    expect(
      screen.getAllByRole("combobox", { name: /^Storefront for/ }).map((el) => el.value)
    ).toEqual(["Steam", "GOG"]);
    expect(screen.queryByRole("button", { name: "Edit" })).toBeNull();

    fireEvent.click(screen.getByRole("button", { name: "Remove GOG" }));
    fireEvent.click(screen.getByRole("button", { name: "Save" }));

    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
    const [url, init] = fetchMock.mock.calls[0];
    expect(url).toBe("/api/me/copies/g1");
    expect(init.method).toBe("PUT");
    expect(JSON.parse(init.body).copies).toEqual([
      expect.objectContaining({ system_id: "c1", storefront: "Steam" }),
    ]);
    await waitFor(() =>
      expect(screen.queryByRole("combobox", { name: /^Storefront for/ })).toBeNull()
    );
    expect(screen.getByRole("button", { name: "Edit" })).toBeInTheDocument();
  });

  it("Cancel drops the draft and restores the read view", () => {
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    mountSection({ copies });

    fireEvent.click(screen.getByRole("button", { name: "Edit" }));
    fireEvent.click(screen.getByRole("button", { name: "Remove GOG" }));
    fireEvent.click(screen.getByRole("button", { name: "Cancel" }));

    expect(screen.queryByRole("combobox", { name: /^Storefront for/ })).toBeNull();
    expect(screen.getByText("GOG")).toBeInTheDocument();
    expect(fetchMock).not.toHaveBeenCalled();

    // Reopened, the editor starts from the stored copies, not the dropped draft.
    fireEvent.click(screen.getByRole("button", { name: "Edit" }));
    expect(screen.getByRole("button", { name: "Remove GOG" })).toBeInTheDocument();
  });
});

// The admin toolbar's Replace: the single-entry Replace route runs IGDB
// (fill-only) then Steam (playtime, achievements and the store figures
// drift), and the page is where an admin refreshes one entry.
describe("Game detail page — Replace", () => {
  const GAME = {
    system_id: "g1",
    game_name_en: "Test Game",
    franchise_id: null,
    series_id: null,
    cover_image_file: null,
  };

  function mockFetch({ isAdmin, game = GAME }) {
    const calls = [];
    vi.stubGlobal(
      "fetch",
      vi.fn((url, init) => {
        const u = String(url);
        calls.push({ url: u, method: init?.method || "GET" });
        let body = [];
        if (u.startsWith("/api/auth/me")) {
          body = {
            // The catalogue editor is super (manage.catalog); the admin role
            // does not hold it.
            is_admin: isAdmin,
            username: isAdmin ? "cg1618" : null,
            role: isAdmin ? "super" : "guest",
            permissions: isAdmin ? ["manage.catalog", "manage.pipelines"] : [],
          };
        } else if (u.startsWith("/api/game/g1")) {
          body = game;
        } else if (u.startsWith("/api/data-control/replace/")) {
          body = { status: "success", message: "done" };
        }
        return Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve(body) });
      })
    );
    return calls;
  }

  afterEach(() => vi.unstubAllGlobals());

  function mount() {
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    return render(
      <QueryClientProvider client={client}>
        <AuthProvider>
          <ToastProvider>
            <MemoryRouter initialEntries={["/game/g1"]}>
              <Routes>
                <Route path="/game/:publicId/:slug?" element={<Game />} />
              </Routes>
            </MemoryRouter>
          </ToastProvider>
        </AuthProvider>
      </QueryClientProvider>
    );
  }

  it("posts the single-entry Replace for this game", async () => {
    const calls = mockFetch({ isAdmin: true });
    mount();

    fireEvent.click(await screen.findByRole("button", { name: "Autofill & update" }));

    await waitFor(() =>
      expect(calls).toContainEqual({
        url: "/api/data-control/replace/game/g1",
        method: "POST",
      })
    );
  });

  // The mirror of the two below: an unfinished game the editor can finish,
  // so their missing button is the rule's doing, not the toolbar's.
  it("offers Mark completed on a game being played", async () => {
    mockFetch({ isAdmin: true, game: { ...GAME, playing_status: "Playing", release_status: "Released" } });
    mount();

    expect(await screen.findByRole("button", { name: "Mark completed" })).toBeInTheDocument();
  });

  it("offers no Mark completed on a game played anytime", async () => {
    mockFetch({ isAdmin: true, game: { ...GAME, playing_status: "Play Anytime", release_status: "Released" } });
    mount();

    await screen.findByRole("button", { name: "Autofill & update" });
    expect(screen.queryByRole("button", { name: "Mark completed" })).not.toBeInTheDocument();
  });

  it("offers no Mark completed on an ongoing game", async () => {
    mockFetch({ isAdmin: true, game: { ...GAME, playing_status: "Playing", release_status: "Ongoing" } });
    mount();

    await screen.findByRole("button", { name: "Autofill & update" });
    expect(screen.queryByRole("button", { name: "Mark completed" })).not.toBeInTheDocument();
  });

  // Mirror case: the same page, a guest, and no toolbar - so the admin test
  // above is finding the button because of isAdmin, not because it is always there.
  it("offers no Replace to a guest", async () => {
    mockFetch({ isAdmin: false });
    mount();

    await screen.findByRole("heading", { name: "Test Game" });
    expect(screen.queryByRole("button", { name: "Autofill & update" })).not.toBeInTheDocument();
  });

  // The vocabularies are media_tag rows the API returns as comma-joined
  // strings. Genre, theme and label have a card of their own; the modes stay
  // in Information beside Platform, since they say what kind of game it is.
  it("splits the game's facts across Information, Genres, Production & Release and Library", async () => {
    mockFetch({
      isAdmin: false,
      game: {
        ...GAME,
        game_platform: "PC",
        game_genre: "角色扮演, 冒險",
        game_theme: "奇幻",
        game_mode: "單人, 多人",
        combat_mode: "PvE",
        label: "神作",
        studio: "FromSoftware",
        release_status: "Released",
        current_patch: "1.12",
        metacritic_score: 96,
        price_original_us: "59.99",
        ownership: "Owned",
        steam_progress_sync: true,
      },
    });
    mount();

    const card = async (title) =>
      within((await screen.findByRole("heading", { name: title })).closest("section"));

    const info = await card("Information");
    expect(info.getByText("PC")).toBeInTheDocument();
    expect(info.getByText("單人, 多人")).toBeInTheDocument();
    expect(info.getByText("PvE")).toBeInTheDocument();
    expect(info.queryByText("角色扮演, 冒險")).toBeNull();
    expect(info.queryByText("Released")).toBeNull();

    const genres = await card("Genres");
    expect(genres.getByText("角色扮演, 冒險")).toBeInTheDocument();
    expect(genres.getByText("奇幻")).toBeInTheDocument();
    expect(genres.getByText("神作")).toBeInTheDocument();
    // Genre, theme and label each take a row of their own: the card body
    // holds three rows, in that order, one field apiece.
    const body = (await screen.findByRole("heading", { name: "Genres" }))
      .nextElementSibling;
    expect([...body.children].map((row) => row.textContent)).toEqual([
      "Genre角色扮演, 冒險",
      "Theme奇幻",
      "Label神作",
    ]);

    const production = await card("Production & Release");
    expect(production.getByText("FromSoftware")).toBeInTheDocument();
    expect(production.getByText("Released")).toBeInTheDocument();
    expect(production.getByText("1.12")).toBeInTheDocument();

    expect(production.getByText("USD 59.99")).toBeInTheDocument();
    // Metacritic is a score in the header, not a fact on the card.
    expect(info.queryByText(/Metacritic/)).toBeNull();
    const header = screen.getByRole("heading", { level: 1 }).closest("header");
    expect(within(header).getByText("Metacritic")).toBeInTheDocument();
    expect(within(header).getByText("96 / 100")).toBeInTheDocument();
    expect(within(header).getByText("Metacritic User")).toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "Reception" })).toBeNull();
    expect(screen.queryByRole("heading", { name: "Prices" })).toBeNull();

    // Library and Copies are the two parts of one card.
    const both = await card("Library & Copies");
    expect(both.getByRole("heading", { name: "Library" })).toBeInTheDocument();

    const library = await card("Library");
    expect(library.getByText("Owned")).toBeInTheDocument();
    expect(library.getByText("Steam Progress Sync")).toBeInTheDocument();
  });

  // Base Game on Information and Steam Progress Sync on Library are each left
  // out when unset; the test above shows them when set.
  it("leaves out an unset Base Game and Steam Progress Sync", async () => {
    mockFetch({
      isAdmin: false,
      game: { ...GAME, game_type: "Base Game", ownership: "Owned", base_game: null, steam_progress_sync: null },
    });
    mount();
    const card = async (title) =>
      within((await screen.findByRole("heading", { name: title })).closest("section"));
    const info = await card("Information");
    expect(info.getByText("Type")).toBeInTheDocument();
    expect(info.queryByText("Base Game", { selector: "div.font-mono" })).toBeNull();
    const library = await card("Library");
    expect(library.getByText("Owned")).toBeInTheDocument();
    expect(library.queryByText("Steam Progress Sync")).toBeNull();
  });

  // The three HowLongToBeat figures, in hours.
  // Only the ones recorded get a field; with none recorded the row is left out.
  it("shows the recorded time-to-beat figures on Information", async () => {
    mockFetch({
      isAdmin: false,
      game: { ...GAME, hltb_main: 45, hltb_main_extra: 72.5, hltb_completionist: null },
    });
    mount();

    const section = (await screen.findByRole("heading", { name: "Information" })).closest("section");
    const info = within(section);
    expect(info.getByText("Time to Beat (Main)")).toBeInTheDocument();
    expect(info.getByText("45 h")).toBeInTheDocument();
    expect(info.getByText("Time to Beat (Main + Extra)")).toBeInTheDocument();
    expect(info.getByText("72.5 h")).toBeInTheDocument();
    expect(info.queryByText("Time to Beat (Completionist)")).toBeNull();
  });

  it("leaves the time-to-beat row out when no figure is recorded", async () => {
    mockFetch({ isAdmin: false });
    mount();

    await screen.findByRole("heading", { name: "Test Game" });
    expect(screen.queryByText(/Time to Beat/)).toBeNull();
  });
});

// The playing status, rating and To Replay are the viewer's own list row:
// drawn and enabled for a holder of self.list who is not an editor, written
// through /api/me and never the catalogue PATCH, and not drawn without it.
// The completion axes are columns on the game, so they stay an editor's.
describe("Game detail page own tracker", () => {
  const GAME = {
    system_id: "g1",
    game_name_en: "Test Game",
    franchise_id: null,
    series_id: null,
    cover_image_file: null,
    playing_status: "Active Playing",
    my_rating: null,
    play_next: false,
    to_replay: false,
    completion_level: "Main Story",
    all_endings: "No",
  };

  function mockFetch({ admin = false, permissions = [], game = GAME, planRows = [] } = {}) {
    vi.stubGlobal(
      "fetch",
      vi.fn((url, init) => {
        const u = String(url);
        let body = [];
        if (u.startsWith("/api/plan-next/") && !init?.method) {
          body = planRows;
        } else if (init?.method === "PUT" && u.startsWith("/api/me/list/")) {
          body = { media_id: "g1", media_type: "game", ...JSON.parse(init.body) };
        } else if (init?.method === "PUT" && u.startsWith("/api/me/plan-flags/")) {
          body = JSON.parse(init.body);
        } else if (init?.method === "PATCH") {
          body = { ...GAME, ...JSON.parse(init.body) };
        } else if (u.startsWith("/api/auth/me")) {
          body = { is_admin: admin, username: "reader", role: admin ? "super" : "user", permissions };
        } else if (u.startsWith("/api/game/g1")) {
          body = game;
        }
        return Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve(body) });
      }),
    );
  }

  afterEach(() => vi.unstubAllGlobals());

  function mount() {
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    return render(
      <QueryClientProvider client={client}>
        <AuthProvider>
          <ToastProvider>
            <MemoryRouter initialEntries={["/game/g1"]}>
              <Routes>
                <Route path="/game/:publicId/:slug?" element={<Game />} />
              </Routes>
            </MemoryRouter>
          </ToastProvider>
        </AuthProvider>
      </QueryClientProvider>,
    );
  }

  const puts = (prefix) =>
    fetch.mock.calls.filter(([url, init]) => init?.method === "PUT" && String(url).startsWith(prefix));
  const patches = () => fetch.mock.calls.filter(([, init]) => init?.method === "PATCH");

  it("saves the playing status through /api/me/list for a list holder", async () => {
    mockFetch({ permissions: ["self.list"] });
    mount();
    const status = await screen.findByRole("combobox", { name: "Playing Status" });
    expect(status).toBeEnabled();
    fireEvent.change(status, { target: { value: "Completed" } });
    await waitFor(() => expect(puts("/api/me/list/")).toHaveLength(1));
    expect(puts("/api/me/list/")[0][0]).toBe("/api/me/list/g1");
    expect(JSON.parse(puts("/api/me/list/")[0][1].body)).toEqual({ playing_status: "Completed" });
    expect(patches()).toHaveLength(0);
  });

  it("saves To Replay through /api/me/plan-flags", async () => {
    mockFetch({ permissions: ["self.list"] });
    mount();
    fireEvent.click(await screen.findByRole("checkbox", { name: "To Replay" }));
    await waitFor(() => expect(puts("/api/me/plan-flags/")).toHaveLength(1));
    expect(puts("/api/me/plan-flags/")[0][0]).toBe("/api/me/plan-flags/g1");
    expect(JSON.parse(puts("/api/me/plan-flags/")[0][1].body)).toEqual({ to_replay: true });
    expect(patches()).toHaveLength(0);
  });

  it("saves Play Next through /api/me/plan-flags", async () => {
    mockFetch({ permissions: ["self.list"] });
    mount();
    fireEvent.click(await screen.findByRole("checkbox", { name: "Play Next" }));
    await waitFor(() => expect(puts("/api/me/plan-flags/")).toHaveLength(1));
    expect(puts("/api/me/plan-flags/")[0][0]).toBe("/api/me/plan-flags/g1");
    expect(JSON.parse(puts("/api/me/plan-flags/")[0][1].body)).toEqual({ play_next: true });
    expect(patches()).toHaveLength(0);
  });

  // The group the Plan page files the queued game under, set here too. The
  // mirror: the same row, with the game not queued, draws no picker.
  const NEXT_ROW = {
    system_id: "plan-1",
    kind: "next",
    media_type: "game",
    scope: "entry",
    target_id: "g1",
    display_name: "Test Game",
    platform_group: "Switch",
  };

  it("offers the platform group while the game is queued next", async () => {
    mockFetch({
      permissions: ["self.list"],
      game: { ...GAME, play_next: true },
      planRows: [NEXT_ROW],
    });
    mount();
    const select = await screen.findByRole("combobox", { name: /platform group for test game/i });
    expect(select).toHaveValue("Switch");
  });

  it("offers no platform group while the game is not queued", async () => {
    mockFetch({ permissions: ["self.list"], planRows: [NEXT_ROW] });
    mount();
    await screen.findByRole("checkbox", { name: "Play Next" });
    expect(screen.queryByRole("combobox", { name: /platform group/i })).toBeNull();
  });

  it("reads the completion axes without editing them, for a list holder who is not an editor", async () => {
    mockFetch({ permissions: ["self.list"] });
    mount();
    await screen.findByRole("combobox", { name: "Playing Status" });
    expect(screen.queryByLabelText("All Endings")).not.toBeInTheDocument();
    expect(screen.getByText("Main Story")).toBeInTheDocument();
  });

  it("draws no tracker without self.list", async () => {
    mockFetch({ permissions: [] });
    mount();
    await screen.findByRole("heading", { name: "Test Game" });
    expect(screen.queryByText("My tracker")).toBeNull();
    expect(screen.queryByRole("combobox", { name: "Playing Status" })).toBeNull();
    expect(screen.queryByRole("checkbox", { name: "To Replay" })).toBeNull();
  });

  it("gives an editor without self.list the completion axes, through the PATCH, and no tracker", async () => {
    mockFetch({ admin: true, permissions: ["manage.catalog"] });
    mount();
    const endings = await screen.findByLabelText("All Endings");
    expect(screen.queryByText("My tracker")).toBeNull();
    expect(screen.queryByRole("combobox", { name: "Playing Status" })).toBeNull();
    fireEvent.change(endings, { target: { value: "Yes" } });
    await waitFor(() => expect(patches()).toHaveLength(1));
    expect(String(patches()[0][0])).toBe("/api/game/g1");
    expect(JSON.parse(patches()[0][1].body)).toEqual({ all_endings: "Yes" });
    expect(puts("/api/me/")).toHaveLength(0);
  });
});
