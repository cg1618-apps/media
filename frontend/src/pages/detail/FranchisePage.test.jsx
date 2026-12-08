// Frontend: the franchise hub's media tab counts.
//
// Every media tab carries the number of entries it lists. A tab whose label
// had no count showed "Game 0" beside a full list of games.
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { beforeEach, describe, expect, it, vi } from "vitest";
import FranchisePage from "./FranchisePage";
import { ToastProvider } from "../../hooks/useToast";
import { AuthProvider } from "../../contexts/AuthContext";
import { PageTitleProvider } from "../../contexts/PageTitleContext";

// The canvas needs a real layout engine, and the Relations tab is tested here
// only for the link above it.
vi.mock("../../components/relations/RelationGraph", () => ({
  default: () => null,
}));

const FRANCHISE = {
  system_id: "FR001",
  franchise_name_en: "Elden Ring",
  franchise_type: "Game",
};

const GAMES = [
  {
    system_id: "GM001",
    game_name_en: "Elden Ring",
    game_type: "Base Game",
    playing_status: "Completed",
  },
  {
    system_id: "GM002",
    game_name_en: "Shadow of the Erdtree",
    game_type: "DLC",
    playing_status: "Plan to Play",
  },
];

const H_GAMES = [
  {
    system_id: "HG001",
    h_game_name_en: "Doujin Game",
    playing_status: "Plan to Play",
  },
];

const ANIME = [{ system_id: "AN001", anime_name_en: "Season 1", airing_type: "TV" }];
const MANGA = [{ system_id: "MG001", manga_name_en: "Volume 1" }];

function jsonRes(body) {
  return Promise.resolve({ ok: true, json: () => Promise.resolve(body) });
}

let franchise = FRANCHISE;
let me = [];

beforeEach(() => {
  franchise = FRANCHISE;
  me = [];
  vi.stubGlobal(
    "fetch",
    vi.fn((url, init = {}) => {
      const u = String(url);
      if (u.startsWith("/api/auth/me")) return jsonRes(me);
      if (init.method === "PUT" && u.startsWith("/api/me/ratings/")) {
        const body = JSON.parse(init.body);
        return jsonRes({
          owner_type: "franchise",
          owner_id: "FR001",
          my_rating: body.my_rating ?? franchise.my_rating ?? null,
          expectation: body.expectation ?? franchise.franchise_expectation ?? null,
        });
      }
      if (init.method === "PATCH" && u.startsWith("/api/franchise/FR001")) {
        return jsonRes({ ...franchise, ...JSON.parse(init.body) });
      }
      if (u.startsWith("/api/franchise/FR001")) return jsonRes(franchise);
      if (u.startsWith("/api/game/")) return jsonRes(GAMES);
      if (u.startsWith("/api/h-game/")) return jsonRes(H_GAMES);
      if (u.startsWith("/api/anime/")) return jsonRes(ANIME);
      if (u.startsWith("/api/manga/")) return jsonRes(MANGA);
      return jsonRes([]);
    }),
  );
});

const hGameFetched = () =>
  fetch.mock.calls.some(([url]) => String(url).startsWith("/api/h-game/"));

function renderPage() {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={["/franchise/FR001"]}>
        <AuthProvider>
          <ToastProvider>
            <PageTitleProvider>
              <Routes>
                <Route
                  path="/franchise/:publicId/:slug?"
                  element={<FranchisePage />}
                />
              </Routes>
            </PageTitleProvider>
          </ToastProvider>
        </AuthProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe("FranchisePage tab counts", () => {
  it("counts the Game tab", async () => {
    renderPage();
    expect(
      await screen.findByRole("button", { name: /^Game\s*2$/ }),
    ).toBeInTheDocument();
  });
});

// Anime and Manga are separate franchise types: each offers its own list.
describe("FranchisePage AniManga tabs", () => {
  it("a Manga franchise offers the Manga list and not the Anime one", async () => {
    franchise = { ...FRANCHISE, franchise_type: "Manga" };
    renderPage();
    expect(
      await screen.findByRole("button", { name: /^Manga\s*1$/ }),
    ).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /^Anime\s*1$/ })).toBeNull();
  });

  it("an Anime, Manga franchise offers both", async () => {
    franchise = { ...FRANCHISE, franchise_type: "Anime, Manga" };
    renderPage();
    expect(
      await screen.findByRole("button", { name: /^Anime\s*1$/ }),
    ).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /^Manga\s*1$/ })).toBeInTheDocument();
  });
});

describe("FranchisePage browser tab", () => {
  it("names the franchise as its heading does", async () => {
    renderPage();
    await waitFor(() => expect(document.title).toBe("Elden Ring"));
  });
});

// The header's entry total and the cover's completion are taken over every
// listed tab, each type judged by its own status field. The line above the
// name carries the total only.
describe("FranchisePage header totals", () => {
  it("counts the games, and leaves their completion to the cover", async () => {
    renderPage();
    expect(await screen.findByText(/·\s+2 entries$/)).toBeInTheDocument();
    expect(screen.queryByText(/% completed/)).toBeNull();
    expect(screen.getByText("1 / 2 · 50%")).toBeInTheDocument();
  });
});

// The lineage row names the collection and counts the series only when there
// is one: a franchise outside every collection says no "None".
describe("FranchisePage lineage", () => {
  it("draws neither a collection nor a series count when there is none", async () => {
    renderPage();
    await screen.findByRole("button", { name: /^Game\s*2$/ });
    expect(screen.queryByText("Collection")).toBeNull();
    expect(screen.queryByText("None")).toBeNull();
  });

  it("names the collection and counts the series when there are some", async () => {
    franchise = { ...FRANCHISE, collection_id: "CL001" };
    const base = fetch.getMockImplementation();
    fetch.mockImplementation((url, init) => {
      const u = String(url);
      if (u.startsWith("/api/collection/CL001"))
        return jsonRes({ system_id: "CL001", collection_name_en: "Souls" });
      if (u.startsWith("/api/series/"))
        return jsonRes([{ system_id: "SR001", series_name_en: "Main Line" }]);
      return base(url, init);
    });
    renderPage();
    // The breadcrumb links it too.
    expect(await screen.findAllByRole("link", { name: "Souls" })).toHaveLength(2);
    expect(screen.getByText("Collection")).toBeInTheDocument();
    // The lineage count, beside the Series slip's own.
    expect(screen.getAllByText("Series").length).toBeGreaterThan(1);
  });
});

// The franchise hub calls every rewatch / reread / replay mark "To Redo".
describe("FranchisePage To Redo", () => {
  const EDITOR = { username: "editor", role: "super", is_admin: true, permissions: ["manage.catalog", "self.list"] };

  it("labels the rewatch control To Redo", async () => {
    franchise = { ...FRANCHISE, franchise_type: "Anime" };
    me = EDITOR;
    renderPage();
    expect(await screen.findByText("To Redo")).toBeInTheDocument();
    expect(screen.queryByText(/To (Rewatch|Reread|Replay)/)).toBeNull();
  });
});

// The anime tab's strip: the airing type and Completed, nothing else - no
// airing status, no watching-status pills and no 動畫瘋 toggle.
describe("FranchisePage anime filters", () => {
  it("offers the airing type and Completed only", async () => {
    franchise = { ...FRANCHISE, franchise_type: "Anime" };
    renderPage();
    await userEvent.click(await screen.findByRole("button", { name: /^Anime\s*1$/ }));
    expect(await screen.findByRole("group", { name: "Completed" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "OVA" })).toBeInTheDocument();
    expect(screen.queryByText(/動畫瘋/)).toBeNull();
    expect(screen.queryByRole("button", { name: "Airing" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Watching" })).toBeNull();
  });
});

// The Game tab sorts and filters, as the series hub's does.
describe("FranchisePage game tab", () => {
  it("filters by game type and resets with Clear all", async () => {
    renderPage();
    await userEvent.click(await screen.findByRole("button", { name: /^Game\s*2$/ }));
    expect(await screen.findByRole("combobox", { name: "Sort" })).toHaveValue("release_date");
    await userEvent.click(screen.getByRole("button", { name: "DLC" }));
    await waitFor(() => expect(screen.queryByText("Elden Ring", { selector: "a" })).toBeNull());
    expect(screen.getByText("Shadow of the Erdtree")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Clear all" }));
    expect(await screen.findByText("Elden Ring", { selector: "a" })).toBeInTheDocument();
  });
});

// The restricted family: an h-game may sit in a franchise of any of its three
// types, so a franchise typed H-Comic or Hentai asks for its h-games too, and
// a mainstream franchise never does.
describe("FranchisePage restricted family", () => {
  it.each(["H-Comic", "Hentai", "H-Game", "H-Comic, Hentai, H-Game"])(
    "lists the h-games of a %s franchise",
    async (franchiseType) => {
      franchise = { ...FRANCHISE, franchise_type: franchiseType };
      renderPage();
      expect(
        await screen.findByRole("button", { name: /^H-Game\s*1$/ }),
      ).toBeInTheDocument();
      expect(hGameFetched()).toBe(true);
    },
  );

  it("does not ask a mainstream franchise for h-games", async () => {
    renderPage();
    await screen.findByRole("button", { name: /^Game\s*2$/ });
    expect(hGameFetched()).toBe(false);
    expect(screen.queryByRole("button", { name: /^H-Game/ })).toBeNull();
  });
});

// The hub's graph is read-only; an admin reaches the editor through a link
// already scoped to this franchise, which /relations reads from ?owner=.
describe("FranchisePage relations link", () => {
  it("links a catalogue editor to /relations scoped to this franchise", async () => {
    // Super: is_admin is manage.catalog, which the admin role does not hold.
    me = { is_admin: true, username: "cg1618", role: "super", permissions: ["manage.catalog"] };
    renderPage();
    await userEvent.click(await screen.findByRole("button", { name: "Relations" }));
    expect(
      (await screen.findByRole("link", { name: "Edit relations" })).getAttribute("href"),
    ).toBe("/relations?owner=franchise:FR001");
  });

  it("draws no link for a guest", async () => {
    renderPage();
    await userEvent.click(await screen.findByRole("button", { name: "Relations" }));
    expect(screen.queryByRole("link", { name: "Edit relations" })).toBeNull();
  });
});

// A guest's hub: the franchise carries a rating and an expectation, and the
// member mirror draws both and offers the Characters tab, so their absence
// for a guest is the permissions' doing - self.list for the viewer's own
// rating and expectation, view.character for the Characters tab.
describe("FranchisePage for a guest", () => {
  const GUEST = { username: null, role: "guest", permissions: [] };
  const MEMBER = {
    username: "reader",
    role: "user",
    permissions: ["view.studio", "view.publisher", "view.person", "view.character", "view.search", "view.random_picker", "self.list"],
  };
  // The member without self.list: every view.* key, the same franchise.
  const READER = { ...MEMBER, permissions: MEMBER.permissions.filter((p) => p !== "self.list") };
  const ratingSelect = () => screen.queryByRole("option", { name: "Not rated" })?.closest("select");
  const putCalls = () => fetch.mock.calls.filter(([, init]) => init?.method === "PUT");
  const rated = { ...FRANCHISE, my_rating: "S", franchise_expectation: "High" };
  const characterFetched = () =>
    fetch.mock.calls.some(([url]) => String(url).startsWith("/api/character/"));

  it("draws no rating, no expectation and no Characters tab", async () => {
    franchise = rated;
    me = GUEST;
    renderPage();
    expect(await screen.findByRole("button", { name: /^Game\s*2$/ })).toBeInTheDocument();
    expect(screen.queryByLabelText("Rating S")).toBeNull();
    expect(screen.queryByText(/Expectation · High/)).toBeNull();
    expect(screen.queryByRole("button", { name: /^Characters/ })).toBeNull();
    expect(characterFetched()).toBe(false);
  });

  it("draws all three for a member", async () => {
    franchise = rated;
    me = MEMBER;
    renderPage();
    expect(await screen.findByRole("button", { name: /^Characters/ })).toBeInTheDocument();
    expect(screen.getByLabelText("Rating S")).toBeInTheDocument();
    expect(screen.getByText(/Expectation · High/)).toBeInTheDocument();
  });

  it("lets a member holding self.list save its own rating and expectation", async () => {
    franchise = rated;
    me = MEMBER;
    renderPage();
    await screen.findByRole("button", { name: /^Characters/ });
    // A Game franchise has nothing plannable at franchise level.
    expect(screen.queryByText("Plan next")).toBeNull();

    await userEvent.selectOptions(ratingSelect(), "A");
    await waitFor(() => expect(putCalls()).toHaveLength(1));
    expect(putCalls()[0][0]).toBe("/api/me/ratings/franchise/FR001");
    expect(JSON.parse(putCalls()[0][1].body)).toEqual({ my_rating: "A" });
    expect(await screen.findByLabelText("Rating A")).toBeInTheDocument();

    const expectationSelect = screen.getByRole("option", { name: "None" }).closest("select");
    await userEvent.selectOptions(expectationSelect, "");
    await waitFor(() => expect(putCalls()).toHaveLength(2));
    expect(JSON.parse(putCalls()[1][1].body)).toEqual({ expectation: null });
  });

  it("offers no editor, and draws no rating, without self.list", async () => {
    franchise = rated;
    me = READER;
    renderPage();
    expect(await screen.findByRole("button", { name: /^Characters/ })).toBeInTheDocument();
    expect(ratingSelect()).toBeFalsy();
    expect(screen.queryByLabelText("Rating S")).toBeNull();
    expect(screen.queryByText(/Expectation · High/)).toBeNull();
  });
});

// The 備註 Remark is a list section of the Notes card; the hero draws no
// remark box of its own, an editor's view included.
describe("FranchisePage remark", () => {
  const EDITOR = { username: "editor", role: "super", is_admin: true, permissions: ["manage.catalog"] };

  it("draws no hero remark box, even for an editor", async () => {
    franchise = FRANCHISE;
    me = EDITOR;
    renderPage();
    expect(await screen.findByRole("button", { name: /^Game\s*2$/ })).toBeInTheDocument();
    expect(screen.queryByPlaceholderText(/Overview notes/)).toBeNull();
  });
});

// Game is the last of the ungated media tabs; the gated ones follow it.
describe("FranchisePage media tab order", () => {
  it("puts Game after every other ungated type", async () => {
    franchise = { ...FRANCHISE, franchise_type: "Movie, Cartoon, Game" };
    const base = fetch.getMockImplementation();
    fetch.mockImplementation((url, init) => {
      const u = String(url);
      if (u.startsWith("/api/movies/"))
        return jsonRes([{ system_id: "MV001", movie_name_en: "Film" }]);
      if (u.startsWith("/api/cartoon/"))
        return jsonRes([{ system_id: "CT001", cartoon_name_en: "Toon" }]);
      return base(url, init);
    });
    renderPage();
    await screen.findByRole("button", { name: /^Game\s*2$/ });
    await screen.findByRole("button", { name: /^Cartoons\s*1$/ });
    const names = screen
      .getAllByRole("button")
      .map((b) => b.textContent.trim())
      .filter((n) => /^(Movies|Cartoons|Game)\s*\d+$/.test(n))
      .map((n) => n.replace(/\s*\d+$/, ""));
    expect(names).toEqual(["Movies", "Cartoons", "Game"]);
  });
});

// The Plan next controls offer only types the franchise holds entries for and
// may queue at franchise scope. A franchise with no anime offered an Anime
// toggle anyway, because an empty size-group map fell back to "anime".
describe("FranchisePage plan next toggles", () => {
  const EDITOR = {
    username: "editor",
    role: "super",
    is_admin: true,
    permissions: ["manage.catalog", "self.list"],
  };
  const LIST_HOLDER = { username: "member", role: "user", is_admin: false, permissions: ["self.list"] };
  const NO_LIST = { username: "reader", role: "user", is_admin: false, permissions: [] };

  it("offers a list holder the Plan next tick, without the size override", async () => {
    franchise = { ...FRANCHISE, franchise_type: "Anime" };
    me = LIST_HOLDER;
    renderPage();
    expect(await screen.findByText("Plan next")).toBeInTheDocument();
    expect(screen.getByRole("checkbox", { name: "anime" })).toBeInTheDocument();
    expect(screen.queryByRole("option", { name: /^Derived:/ })).toBeNull();
  });

  it("offers the editor the size override beside the tick", async () => {
    franchise = { ...FRANCHISE, franchise_type: "Anime" };
    me = EDITOR;
    renderPage();
    expect(await screen.findByText("Plan next")).toBeInTheDocument();
    expect(screen.getByRole("option", { name: /^Derived:/ })).toBeInTheDocument();
  });

  it("offers no plan mark to a viewer without a list", async () => {
    franchise = { ...FRANCHISE, franchise_type: "Anime" };
    me = NO_LIST;
    renderPage();
    expect(await screen.findByRole("button", { name: /^Anime\s*1$/ })).toBeInTheDocument();
    expect(screen.queryByText("Plan next")).toBeNull();
    expect(screen.queryByRole("checkbox", { name: "anime" })).toBeNull();
  });

  it("offers an Anime toggle on a franchise holding anime", async () => {
    franchise = { ...FRANCHISE, franchise_type: "Anime" };
    me = EDITOR;
    renderPage();
    expect(await screen.findByText("Plan next")).toBeInTheDocument();
    expect(screen.getByRole("checkbox", { name: "anime" })).toBeInTheDocument();
  });

  it("offers no Anime toggle on a franchise without anime", async () => {
    franchise = { ...FRANCHISE, franchise_type: "Game" };
    me = EDITOR;
    renderPage();
    expect(await screen.findByRole("button", { name: /^Game\s*2$/ })).toBeInTheDocument();
    expect(screen.queryByRole("checkbox", { name: "anime" })).toBeNull();
    // A game is queued per entry, so nothing here is plannable at all.
    expect(screen.queryByText("Plan next")).toBeNull();
  });
});

// The hub's wording: the viewer's own rating and expectation sit under
// "Personal Status", and a list carries no grey line describing what it holds
// (Game's was "Base games, DLC & expansions") - its title and count say it.
describe("FranchisePage labels", () => {
  it("titles the viewer's own slip Personal Status", async () => {
    me = { username: "reader", role: "user", permissions: ["self.list"] };
    renderPage();
    expect(await screen.findByText("Personal Status")).toBeInTheDocument();
    expect(screen.queryByText("Curation")).toBeNull();
  });

  it("draws no description under a list's title", async () => {
    renderPage();
    await userEvent.click(await screen.findByRole("button", { name: /^Game\s*2$/ }));
    expect(await screen.findByText("Shadow of the Erdtree")).toBeInTheDocument();
    expect(screen.queryByText(/Base games, DLC/)).toBeNull();
  });
});
