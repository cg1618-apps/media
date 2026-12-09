// Franchise Modify tab: a franchise's favourite-grid slot is not edited here.
// Slots are set only in the Fav 3×3 tab; this form keeps only the per-type
// 3x3 cover, which is still chosen from the franchise's own entries.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";

import FranchiseModifyTab from "./FranchiseModifyTab";

vi.mock("../../components/info/RelatedRecords", () => ({ default: () => null }));

let visibleGatedTypes = [];
vi.mock("../../contexts/AuthContext", () => ({
  useAuth: () => ({ has: () => true, visibleGatedTypes }),
}));

beforeEach(() => {
  visibleGatedTypes = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => ({ ok: true, json: async () => [] })),
  );
});

afterEach(() => {
  vi.unstubAllGlobals();
});

function renderForm(ff, lists = {}, editingItem = null) {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  render(
    <QueryClientProvider client={client}>
      <FranchiseModifyTab
        ff={ff}
        uf={() => {}}
        allAnime={[]}
        allAnimeMovies={[]}
        allMovies={[]}
        allTvShows={[]}
        allCartoons={[]}
        allMangas={[]}
        allBooks={[]}
        allComics={[]}
        allGames={[]}
        allHComics={[]}
        allHGames={[]}
        allHentai={[]}
        {...lists}
        collectionItems={[]}
        editingItem={editingItem}
      />
    </QueryClientProvider>,
  );
}

describe("FranchiseModifyTab favourite grid", () => {
  it("renders no slot field, even for a franchise that holds a slot", () => {
    renderForm({
      franchise_type: "Anime, Manga",
      type_slots: { Anime: 3, Manga: 1 },
    });

    expect(screen.queryByText(/Favorite Grid Slot/)).toBeNull();
    expect(screen.queryByText(/1–9 slot/)).toBeNull();
  });

  it("still offers the per-type 3x3 cover", () => {
    renderForm({ franchise_type: "Anime, Manga" });

    expect(screen.getByText("3x3 Cover — Anime")).toBeInTheDocument();
    expect(screen.getByText("3x3 Cover — Manga")).toBeInTheDocument();
  });
});

describe("FranchiseModifyTab cover picker", () => {
  const FRANCHISE = { system_id: "F1" };
  const lists = {
    allGames: [{ system_id: "G1", franchise_id: "F1", game_name_en: "Sentinel Game" }],
    allHGames: [
      { system_id: "HG1", franchise_id: "F1", h_game_name_en: "Sentinel H-Game" },
    ],
  };
  const offered = () =>
    screen
      .getAllByRole("option")
      .map((o) => o.textContent)
      .join(" | ");

  it("offers a game of the franchise", () => {
    renderForm({ franchise_type: "Game" }, lists, FRANCHISE);
    expect(offered()).toContain("Sentinel Game");
  });

  it("leaves out a gated type's media entry from a session that cannot see it", () => {
    renderForm({ franchise_type: "Game" }, lists, FRANCHISE);
    expect(offered()).not.toContain("Sentinel H-Game");
  });

  it("offers it to a session that can see the type", () => {
    visibleGatedTypes = ["h-game"];
    renderForm({ franchise_type: "Game, H-Game" }, lists, FRANCHISE);
    expect(offered()).toContain("Sentinel H-Game");
    expect(screen.getByText("3x3 Cover — H-Game")).toBeInTheDocument();
  });
});
