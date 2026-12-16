// Frontend: a Modify save sends back what the entry already holds. The entry
// endpoint keeps an explicit null (PUT replaces), so a field
// the editor never loaded into its form state goes out as null and wipes the
// stored value - silently, on every save, for a field the admin never touched.
// These open an entry by deep link (?type=&id=), press Save, and read the
// body the page sent.
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import Modify from "./Modify";
import * as notesApi from "../notes/api";

vi.mock("../notes/api");

const showToast = vi.fn();
vi.mock("../../hooks/useToast", () => ({
  useToast: () => ({ showToast }),
}));
vi.mock("../../contexts/AuthContext", () => ({
  useAuth: () => ({
    has: () => true,
    visibleGatedTypes: [],
    user: { username: "admin" },
  }),
}));

const ok = (body) =>
  Promise.resolve({
    ok: true,
    status: 200,
    json: () => Promise.resolve(body),
  });

// `listPath` is the type's list endpoint, `entryPath` its row endpoint.
// `credits` is what GET /api/credits/{type}/{id} answers, when it matters.
function mockFetch(listPath, entryPath, entry, credits) {
  return vi.fn((url, options = {}) => {
    const u = String(url);
    const method = options.method || "GET";
    if (method === "GET" && u.startsWith(`${listPath}/?`)) return ok([entry]);
    if (method === "GET" && credits && u.startsWith("/api/credits/"))
      return ok(credits);
    if (method === "PUT" && u === entryPath) return ok(entry);
    // Credits, cast, sources, form defaults, enrichment, the other lists:
    // irrelevant to what the save sends.
    return ok([]);
  });
}

beforeEach(() => {
  showToast.mockReset();
  vi.mocked(notesApi.fetchSections).mockResolvedValue([]);
  vi.mocked(notesApi.fetchNotes).mockResolvedValue([]);
});

// Every media entry belongs to a franchise (R1): a save without one is
// refused before anything is sent, so the fixtures carry one.
const FRANCHISE = { franchise_id: "f-1" };

async function saveAndReadBody({ type, listPath, entry: row, credits, settled }) {
  const entry = { ...FRANCHISE, ...row };
  const entryPath = `${listPath}/${entry.system_id}`;
  const fetchMock = mockFetch(listPath, entryPath, entry, credits);
  vi.stubGlobal("fetch", fetchMock);
  const user = userEvent.setup();
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[`/modify?type=${type}&id=${entry.system_id}`]}>
        <Modify />
      </MemoryRouter>
    </QueryClientProvider>,
  );
  const save = await screen.findByRole("button", { name: /save changes|save & replace/i });
  // The credits merge lands after the editor opens; a save before it would
  // not carry them.
  if (credits)
    await waitFor(() =>
      expect(
        fetchMock.mock.calls.some(([url]) =>
          String(url).startsWith("/api/credits/"),
        ),
      ).toBe(true),
    );
  if (settled) await settled();
  await user.click(save);
  let call;
  await waitFor(() => {
    call = fetchMock.mock.calls.find(
      ([url, opts]) => String(url) === entryPath && opts?.method === "PUT",
    );
    expect(call).toBeTruthy();
  });
  vi.unstubAllGlobals();
  return { body: JSON.parse(call[1].body), fetchMock };
}

const RANKS = { anilist_rank: 120, anilist_popularity_rank: 45 };

describe("Modify save keeps what the entry holds", () => {
  it.each([
    ["anime", "/api/anime", { anime_name_en: "A" }],
    ["anime-movie", "/api/anime-movie", { anime_movie_name_en: "AM" }],
    ["manga", "/api/manga", { manga_name_en: "M" }],
    ["book", "/api/book", { book_name_en: "N" }],
  ])("%s keeps its AniList ranks", async (type, listPath, names) => {
    const { body } = await saveAndReadBody({
      type,
      listPath,
      entry: { system_id: `${type}-1`, ...names, ...RANKS },
    });
    expect(body.anilist_rank).toBe(120);
    expect(body.anilist_popularity_rank).toBe(45);
  });

  // mal_rank is a string column ("#1234" as MAL prints it); parsing it as a
  // number turns that into NaN, which JSON sends as null.
  it.each([
    ["manga", "/api/manga", { manga_name_en: "M" }],
    ["book", "/api/book", { book_name_en: "N" }],
  ])("%s keeps its MAL rank as text", async (type, listPath, names) => {
    const { body } = await saveAndReadBody({
      type,
      listPath,
      entry: { system_id: `${type}-1`, ...names, mal_rank: "#1234" },
    });
    expect(body.mal_rank).toBe("#1234");
  });

  // A count the entry does not hold loads as blank and saves as null - "not
  // recorded" - on every reading type, comic's issue count included.
  it.each([
    ["manga", "/api/manga", { manga_name_en: "M" }, ["vol_fin", "vol_fin_page", "ch_fin"]],
    ["book", "/api/book", { book_name_en: "N" }, ["vol_fin", "arc_fin", "ch_fin"]],
    ["comic", "/api/comic", { comic_name_en: "C" }, ["issue_fin"]],
  ])("%s sends a blank finished count as null", async (type, listPath, names, counts) => {
    const { body } = await saveAndReadBody({
      type,
      listPath,
      entry: { system_id: `${type}-1`, ...names },
    });
    for (const key of counts) expect(body[key]).toBeNull();
  });

  it("movie keeps its IMDb rating", async () => {
    const { body } = await saveAndReadBody({
      type: "movie",
      listPath: "/api/movies",
      entry: { system_id: "movie-1", movie_name_en: "Mv", imdb_rating: 7.8 },
    });
    expect(body.imdb_rating).toBe(7.8);
  });

  // The Not needed marks ride in the one PUT, and only when the form changed
  // them: an untouched set is left out, so the save cannot undo a mark cleared
  // elsewhere since the form loaded.
  describe.each([
    ["game", "/api/game", { game_name_en: "G" }],
    ["h-game", "/api/h-game", { h_game_name_en: "HG" }],
  ])("%s's Not needed marks", (type, listPath, names) => {
    const entry = {
      system_id: `${type}-1`,
      ...names,
      note_section_marks: { lore: "not_needed" },
    };
    const SECTION = {
      key: "timeline",
      label: "Timeline",
      shape: "text_links",
      kinds: [],
      scope: "catalog",
    };

    it("are left out of a save that did not touch them", async () => {
      const { body } = await saveAndReadBody({ type, listPath, entry });
      expect(body).not.toHaveProperty("not_needed_sections");
    });

    it("are sent whole once a section is toggled, with no request before Save", async () => {
      vi.mocked(notesApi.fetchSections).mockResolvedValue([SECTION]);
      // A row, so the Notes card does not open collapsed over the toggle.
      vi.mocked(notesApi.fetchNotes).mockResolvedValue([
        { system_id: "n1", section: "timeline", content: "row", sort_index: 0 },
      ]);
      let before;
      const { body, fetchMock } = await saveAndReadBody({
        type,
        listPath,
        entry,
        settled: async () => {
          const toggle = await screen.findByRole("button", { name: "Timeline: Not needed" });
          const sent = globalThis.fetch.mock.calls.length;
          await userEvent.click(toggle);
          expect(toggle).toHaveAttribute("aria-pressed", "true");
          before = globalThis.fetch.mock.calls
            .slice(sent)
            .filter(([url]) => String(url).includes("note-section-marks"));
        },
      });
      expect(before).toEqual([]);
      expect(body.not_needed_sections).toEqual(["lore", "timeline"]);
      expect(
        fetchMock.mock.calls.filter(([url]) => String(url).includes("note-section-marks")),
      ).toEqual([]);
    });
  });

  it("comic keeps its Comic Vine id", async () => {
    const { body } = await saveAndReadBody({
      type: "comic",
      listPath: "/api/comic",
      entry: {
        system_id: "comic-1",
        comic_name_en: "C",
        comicvine_id: 4050,
        comicvine_link: "https://comicvine.gamespot.com/x/4050-4050/",
      },
    });
    expect(body.comicvine_id).toBe(4050);
  });

  // Every entry needs at least one name. A form whose names are all blank is
  // refused before anything is sent; the named saves above are the mirror.
  it.each([
    ["movie", "/api/movies", "A Movie entry needs at least one name."],
    ["anime", "/api/anime", "An Anime entry needs at least one name."],
  ])("%s refuses a save with no name", async (type, listPath, refusal) => {
    const entry = { system_id: `${type}-1` };
    const entryPath = `${listPath}/${entry.system_id}`;
    const fetchMock = mockFetch(listPath, entryPath, entry);
    vi.stubGlobal("fetch", fetchMock);
    const user = userEvent.setup();
    const client = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });
    render(
      <QueryClientProvider client={client}>
        <MemoryRouter initialEntries={[`/modify?type=${type}&id=${entry.system_id}`]}>
          <Modify />
        </MemoryRouter>
      </QueryClientProvider>,
    );
    const save = await screen.findByRole("button", { name: /save changes|save & replace/i });
    await user.click(save);
    await waitFor(() => expect(showToast).toHaveBeenCalledWith("warning", refusal));
    expect(
      fetchMock.mock.calls.some(
        ([url, opts]) => String(url) === entryPath && opts?.method,
      ),
    ).toBe(false);
    vi.unstubAllGlobals();
  });

  // A typed genre the vocabulary does not hold yet travels in the save's own
  // tags, and the server creates it inside the save (scoped to anime) - the
  // page sends no option request of its own.
  it("anime sends a genre it does not know yet in the save's tags", async () => {
    const { body, fetchMock } = await saveAndReadBody({
      type: "anime",
      listPath: "/api/anime",
      entry: { system_id: "anime-1", anime_name_en: "A" },
      credits: { credits: {}, tags: { genre_main: ["Brand New Genre"] } },
      settled: () => screen.findAllByText("Brand New Genre"),
    });
    expect(body.tags.genre_main).toEqual(["Brand New Genre"]);
    expect(
      fetchMock.mock.calls.some(
        ([url, opts]) => String(url).startsWith("/api/options") && opts?.method === "POST",
      ),
    ).toBe(false);
  });

  // One request: the credits and tags ride in the PUT, never a PUT of their own.
  it("anime sends its credits and tags in the one PUT", async () => {
    const { body, fetchMock } = await saveAndReadBody({
      type: "anime",
      listPath: "/api/anime",
      entry: { system_id: "anime-1", anime_name_en: "A" },
    });
    expect(body).toHaveProperty("credits");
    expect(body).toHaveProperty("tags");
    const writes = fetchMock.mock.calls
      .filter(([, opts]) => opts?.method && opts.method !== "GET")
      .map(([url, opts]) => `${opts.method} ${String(url)}`);
    expect(writes.filter((w) => w.startsWith("PUT /api/anime/"))).toEqual([
      "PUT /api/anime/anime-1",
    ]);
    for (const separate of ["/api/credits", "/api/casting", "/api/content-labels", "/api/options", "/api/needs-work"]) {
      expect(writes.some((w) => w.includes(separate))).toBe(false);
    }
  });

  // Every media entry needs a franchise (R1): blank is refused with the
  // server's words and nothing is sent. The saves above carry one - the mirror.
  it("refuses a save with no franchise, and sends nothing", async () => {
    const entry = { system_id: "anime-nf", anime_name_en: "A" };
    const entryPath = `/api/anime/${entry.system_id}`;
    const fetchMock = mockFetch("/api/anime", entryPath, entry);
    vi.stubGlobal("fetch", fetchMock);
    const user = userEvent.setup();
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={client}>
        <MemoryRouter initialEntries={[`/modify?type=anime&id=${entry.system_id}`]}>
          <Modify />
        </MemoryRouter>
      </QueryClientProvider>,
    );
    await user.click(
      await screen.findByRole("button", { name: /save changes|save & replace/i }),
    );
    await waitFor(() =>
      expect(showToast).toHaveBeenCalledWith("warning", "Franchise is required."),
    );
    expect(
      fetchMock.mock.calls.some(
        ([, opts]) => opts?.method && opts.method !== "GET",
      ),
    ).toBe(false);
    vi.unstubAllGlobals();
  });
});

describe("Modify refuses a count the server would refuse", () => {
  async function pressSave(row) {
    const entry = { ...FRANCHISE, ...row };
    const entryPath = `/api/anime/${entry.system_id}`;
    const fetchMock = mockFetch("/api/anime", entryPath, entry);
    vi.stubGlobal("fetch", fetchMock);
    const user = userEvent.setup();
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={client}>
        <MemoryRouter initialEntries={[`/modify?type=anime&id=${entry.system_id}`]}>
          <Modify />
        </MemoryRouter>
      </QueryClientProvider>,
    );
    await user.click(
      await screen.findByRole("button", { name: /save changes|save & replace/i }),
    );
    const saved = () =>
      fetchMock.mock.calls.some(
        ([url, opts]) => String(url) === entryPath && opts?.method === "PUT",
      );
    return { saved, fetchMock };
  }

  afterEach(() => vi.unstubAllGlobals());

  it("refuses the editor's own episodes above the episode total, and sends nothing", async () => {
    const { saved } = await pressSave({
      system_id: "anime-9", anime_name_en: "A", ep_total: 12, ep_fin: 13,
    });
    await waitFor(() =>
      expect(showToast).toHaveBeenCalledWith(
        "warning",
        "Episodes watched (13) is above the episode total (12).",
      ),
    );
    expect(saved()).toBe(false);
  });

  it("saves the episodes at the total", async () => {
    const { saved } = await pressSave({
      system_id: "anime-10", anime_name_en: "A", ep_total: 12, ep_fin: 12,
    });
    await waitFor(() => expect(saved()).toBe(true));
  });
});
