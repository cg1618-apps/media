// Frontend: every media entry type's Add save runs the single-entry Replace
// (POST data-control/replace) once the entry exists, then re-reads it. The
// server fetches nothing on create, so this is the only fetch the new entry
// gets. The toast says how the Replace went: green on success, the server's
// message in yellow on a warning, and a yellow "saved, but" on an error -
// the entry is saved whichever.
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { beforeEach, describe, expect, it, vi } from "vitest";

import Add from "./Add";
import { endpoints } from "../../api/endpoints";
import * as autofill from "../../lib/autofill";
import * as notesApi from "../notes/api";

vi.mock("../notes/api");

const showToast = vi.fn();
vi.mock("../../hooks/useToast", () => ({
  useToast: () => ({ showToast }),
}));

vi.mock("../../contexts/AuthContext", () => ({
  useAuth: () => ({
    has: () => true,
    visibleGatedTypes: ["h-comic", "h-game", "hentai"],
    user: { username: "admin" },
    modes: [],
  }),
}));

vi.mock("../../lib/autofill", async (importOriginal) => {
  const actual = await importOriginal();
  return { ...actual, buildAutofillPatch: vi.fn() };
});

const FRANCHISE = { system_id: "f1", franchise_name_en: "Test Franchise" };
const IN_FRANCHISE = { franchise_id: "f1", franchise_text: "Test Franchise" };

// [type, tab label, name column, success toast, extra form fields]
const TYPES = [
  ["anime", "Anime", "anime_name_en", "Entry appended and enriched successfully.", IN_FRANCHISE],
  ["anime-movie", "Anime Movie", "anime_movie_name_en", "Anime movie appended and enriched successfully.", IN_FRANCHISE],
  ["movie", "Movie", "movie_name_en", "Movie appended successfully.", {}],
  ["tv-show", "TV Show", "tv_name_en", "TV Show appended successfully.", {}],
  ["cartoon", "Cartoon", "cartoon_name_en", "Cartoon appended successfully.", IN_FRANCHISE],
  ["manga", "Manga", "manga_name_en", "Manga appended successfully.", IN_FRANCHISE],
  ["book", "Book", "book_name_en", "Book appended successfully.", IN_FRANCHISE],
  ["comic", "Comic", "comic_name_en", "Comic appended successfully.", IN_FRANCHISE],
  ["game", "Game", "game_name_en", "Game appended successfully.", IN_FRANCHISE],
  ["h-comic", "H-Comic", "h_comic_name_en", "H-Comic appended successfully.", { ...IN_FRANCHISE, region: "JP" }],
  ["h-game", "H-Game", "h_game_name_en", "H-Game appended successfully.", IN_FRANCHISE],
  ["hentai", "Hentai", "hentai_name_en", "Hentai appended successfully.", IN_FRANCHISE],
];

function json(body, { ok = true, status = 200 } = {}) {
  return Promise.resolve({ ok, status, json: () => Promise.resolve(body) });
}

function mockFetch(type, nameKey, replaceAnswer) {
  const listUrl = endpoints.resource(type).list();
  const created = { system_id: `${type}-1`, [nameKey]: "New Entry" };
  const reread = { ...created, [nameKey]: "Enriched Entry" };
  return vi.fn((url, options = {}) => {
    const u = String(url);
    const method = options.method || "GET";
    if (u.startsWith("/api/franchise/") && method === "GET") return json([FRANCHISE]);
    if (u === `${listUrl}?limit=2000`)
      return json([{ system_id: `${type}-src`, [nameKey]: "Source Entry" }]);
    if (u === listUrl && method === "POST") return json(created);
    if (u === `/api/data-control/replace/${type}/${type}-1` && method === "POST")
      return replaceAnswer;
    if (u === endpoints.resource(type).detail(`${type}-1`) && method === "GET")
      return json(reread);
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

// Opens `label`'s tab, fills the form through the auto-fill box, and saves.
async function fillAndSave(label, patch) {
  vi.mocked(autofill.buildAutofillPatch).mockReturnValue(patch);
  const user = userEvent.setup();
  mount();
  await waitFor(() => expect(screen.queryByText(/loading/i)).not.toBeInTheDocument());
  if (label !== "Anime") await user.click(screen.getByRole("button", { name: label }));
  await user.type(screen.getByPlaceholderText(/^Auto-fill from existing entry/), "Source Entry");
  await user.click(await screen.findByText("Source Entry", { selector: "span" }));
  await user.click(screen.getByRole("button", { name: /append entry/i }));
}

const order = (fetchMock, type, listUrl) =>
  fetchMock.mock.calls
    .map(([url, opts]) => [String(url), opts?.method || "GET"])
    .filter(
      ([u, m]) =>
        (u === listUrl && m === "POST") ||
        (u.startsWith("/api/credits/") && m === "PUT") ||
        u.startsWith(`/api/data-control/replace/${type}/`) ||
        (u === endpoints.resource(type).detail(`${type}-1`) && m === "GET"),
    )
    .map(([u, m]) => `${m} ${u}`);

beforeEach(() => {
  showToast.mockReset();
  vi.mocked(autofill.buildAutofillPatch).mockReset();
  vi.mocked(notesApi.fetchSections).mockResolvedValue([]);
  vi.mocked(notesApi.fetchNotes).mockResolvedValue([]);
  vi.stubGlobal("scrollTo", vi.fn());
});

describe("Add page — the Replace after a create", () => {
  it.each(TYPES)(
    "%s: creates, saves its credits, then runs Replace and re-reads",
    async (type, label, nameKey, success, extra) => {
      const fetchMock = mockFetch(type, nameKey, json({ status: "success", message: "ok" }));
      vi.stubGlobal("fetch", fetchMock);

      await fillAndSave(label, { [nameKey]: "New Entry", ...extra });

      await waitFor(() => expect(showToast).toHaveBeenCalledWith("success", success));
      const listUrl = endpoints.resource(type).list();
      expect(order(fetchMock, type, listUrl)).toEqual([
        `POST ${listUrl}`,
        `PUT /api/credits/${type}/${type}-1`,
        `POST /api/data-control/replace/${type}/${type}-1`,
        `GET ${endpoints.resource(type).detail(`${type}-1`)}`,
      ]);
      vi.unstubAllGlobals();
    },
  );

  it("a Replace that warns is a yellow toast with the server's message", async () => {
    const message = "New Entry saved, but: Comic Vine: hourly budget spent; try again later";
    vi.stubGlobal(
      "fetch",
      mockFetch(
        "comic",
        "comic_name_en",
        json({
          status: "warning",
          message,
          warnings: ["Comic Vine: hourly budget spent; try again later"],
        }),
      ),
    );

    await fillAndSave("Comic", { comic_name_en: "New Entry", ...IN_FRANCHISE });

    await waitFor(() => expect(showToast).toHaveBeenCalledWith("warning", message));
    expect(showToast).not.toHaveBeenCalledWith("success", "Comic appended successfully.");
    vi.unstubAllGlobals();
  });

  it("a Replace that fails is a yellow 'saved, but' with the server's detail", async () => {
    vi.stubGlobal(
      "fetch",
      mockFetch(
        "movie",
        "movie_name_en",
        json({ detail: "Replace crashed." }, { ok: false, status: 500 }),
      ),
    );

    await fillAndSave("Movie", { movie_name_en: "New Entry" });

    await waitFor(() =>
      expect(showToast).toHaveBeenCalledWith(
        "warning",
        "Saved, but autofill failed: Replace crashed. - run Autofill later.",
      ),
    );
    expect(showToast).not.toHaveBeenCalledWith("success", "Movie appended successfully.");
    vi.unstubAllGlobals();
  });
});
