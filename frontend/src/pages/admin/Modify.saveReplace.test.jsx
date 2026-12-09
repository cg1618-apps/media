// Frontend: on every media entry type, Modify's "Save & Replace" - and Enter
// in a field, which submits the form - saves the entry then runs the
// single-entry Replace (POST data-control/replace), while "Save" saves the
// edit alone. Every type saves by one PUT, with no query parameter: the save
// itself fetches nothing. Every type answers with the same toast wording,
// "<Type> updated successfully." or, after Replace, "<Type> updated and
// enriched successfully.". A warning from the Replace is a yellow toast with
// the server's message. A group, which has no Replace, keeps one "Save
// Changes" button.
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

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
  Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve(body) });

// Every media entry belongs to a franchise (R1): a save without one is
// refused before anything is sent, so every fixture carries one.
const F = { franchise_id: "f-1" };

// [type, list path, names, the label its toasts name it by]
const TYPES = [
  ["anime", "/api/anime", { anime_name_en: "A", ...F }, "Anime"],
  ["anime-movie", "/api/anime-movie", { anime_movie_name_en: "AM", ...F }, "Anime Movie"],
  ["movie", "/api/movies", { movie_name_en: "M", ...F }, "Movie"],
  ["tv-show", "/api/tv-shows", { tv_name_en: "T", ...F }, "TV Show"],
  ["cartoon", "/api/cartoon", { cartoon_name_en: "C", ...F }, "Cartoon"],
  ["manga", "/api/manga", { manga_name_en: "M", ...F }, "Manga"],
  ["book", "/api/book", { book_name_en: "B", ...F }, "Book"],
  ["comic", "/api/comic", { comic_name_en: "K", ...F }, "Comic"],
  ["game", "/api/game", { game_name_en: "G", ...F }, "Game"],
  ["h-comic", "/api/h-comic", { h_comic_name_en: "HC", region: "JP", ...F }, "H-Comic"],
  ["h-game", "/api/h-game", { h_game_name_en: "HG", ...F }, "H-Game"],
  ["hentai", "/api/hentai", { hentai_name_en: "H", ...F }, "Hentai"],
];

beforeEach(() => {
  showToast.mockReset();
  vi.mocked(notesApi.fetchSections).mockResolvedValue([]);
  vi.mocked(notesApi.fetchNotes).mockResolvedValue([]);
});

function open(type, listPath, entry, replaceAnswer = { status: "success" }) {
  const entryPath = `${listPath}/${entry.system_id}`;
  const fetchMock = vi.fn((url, options = {}) => {
    const u = String(url);
    const method = options.method || "GET";
    if (method === "GET" && u.startsWith(`${listPath}/?`)) return ok([entry]);
    if (method === "POST" && u.startsWith("/api/data-control/replace/"))
      return ok(replaceAnswer);
    if ((method === "PATCH" || method === "PUT") && u.split("?")[0] === entryPath)
      return ok(entry);
    if (method === "GET" && u.startsWith(entryPath)) return ok(entry);
    return ok([]);
  });
  vi.stubGlobal("fetch", fetchMock);
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[`/modify?type=${type}&id=${entry.system_id}`]}>
        <Modify />
      </MemoryRouter>
    </QueryClientProvider>,
  );
  const saves = () =>
    fetchMock.mock.calls.filter(
      ([url, opts]) =>
        String(url).split("?")[0] === entryPath &&
        (opts?.method === "PATCH" || opts?.method === "PUT"),
    );
  const saved = () => saves().length > 0;
  const replaced = () =>
    fetchMock.mock.calls.some(
      ([url, opts]) =>
        String(url).startsWith(`/api/data-control/replace/${type}/`) &&
        opts?.method === "POST",
    );
  return { saved, saves, replaced };
}

describe("Modify save, with and without Replace", () => {
  it.each(TYPES)("%s: Save & Replace saves, then runs Replace", async (type, listPath, names, label) => {
    const { saves, replaced } = open(type, listPath, { system_id: `${type}-1`, ...names });
    await userEvent.setup().click(
      await screen.findByRole("button", { name: /save & replace/i }),
    );
    await waitFor(() => expect(replaced()).toBe(true));
    expect(saves().map(([url, opts]) => [String(url), opts.method])).toEqual([
      [`${listPath}/${type}-1`, "PUT"],
    ]);
    await waitFor(() =>
      expect(showToast).toHaveBeenCalledWith(
        "success",
        `${label} updated and enriched successfully.`,
      ),
    );
    vi.unstubAllGlobals();
  });

  it("a Replace that warns is a yellow toast with the server's message", async () => {
    const message = "K saved, but: Comic Vine: hourly budget spent; try again later";
    const { replaced } = open(
      "comic",
      "/api/comic",
      { system_id: "comic-1", comic_name_en: "K", ...F },
      { status: "warning", message, warnings: ["Comic Vine: hourly budget spent; try again later"] },
    );
    await userEvent.setup().click(
      await screen.findByRole("button", { name: /save & replace/i }),
    );
    await waitFor(() => expect(showToast).toHaveBeenCalledWith("warning", message));
    expect(replaced()).toBe(true);
    expect(showToast).not.toHaveBeenCalledWith("success", expect.anything());
    vi.unstubAllGlobals();
  });

  it.each(TYPES)("%s: Save saves the edit without Replace", async (type, listPath, names, label) => {
    const { saves, replaced } = open(type, listPath, { system_id: `${type}-1`, ...names });
    await userEvent.setup().click(await screen.findByRole("button", { name: /^save$/i }));
    await waitFor(() => expect(saves()).toHaveLength(1));
    expect(String(saves()[0][0])).toBe(`${listPath}/${type}-1`);
    expect(saves()[0][1].method).toBe("PUT");
    await waitFor(() =>
      expect(showToast).toHaveBeenCalledWith("success", `${label} updated successfully.`),
    );
    // The mirror of the test above, on the same entry: the save ran, and
    // Replace did not.
    expect(replaced()).toBe(false);
    vi.unstubAllGlobals();
  });

  it("Save sits left of Save & Replace, white against its brand fill", async () => {
    open("anime", "/api/anime", { system_id: "anime-1", anime_name_en: "A" });
    const replace = await screen.findByRole("button", { name: /save & replace/i });
    const plain = screen.getByRole("button", { name: /^save$/i });
    expect(plain.nextElementSibling).toBe(replace);
    expect(plain.className).toContain("bg-raised");
    expect(replace.className).toContain("bg-brand");
    vi.unstubAllGlobals();
  });

  it("Enter in a field still saves with Replace", async () => {
    const { saved, replaced } = open("anime", "/api/anime", {
      system_id: "anime-1",
      anime_name_en: "A",
      ...F,
    });
    const button = await screen.findByRole("button", { name: /save & replace/i });
    // Enter in a field submits the form through its default (submit) button.
    fireEvent.submit(button.closest("form"));
    await waitFor(() => expect(replaced()).toBe(true));
    expect(saved()).toBe(true);
    vi.unstubAllGlobals();
  });

  it("a group, which has no Replace, keeps one Save Changes button", async () => {
    open("collection", "/api/collection", { system_id: "col-1", collection_name_en: "C" });
    expect(await screen.findByRole("button", { name: /save changes/i })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /save & replace/i })).toBeNull();
    expect(screen.queryByRole("button", { name: /^save$/i })).toBeNull();
    vi.unstubAllGlobals();
  });
});
