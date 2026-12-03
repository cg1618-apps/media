// Frontend: an entry's save creates the franchise and series it names.
//
// An Anime typed with a franchise and a series that do not exist asks for the
// franchise first, then the series, each showing the names it will get - the
// entry's, editable - and the franchise its types, the implied one locked on.
// Confirming both creates the franchise, then the series under it, then the
// entry in both; cancelling the franchise creates nothing, and cancelling the
// series keeps the franchise just created, with the form pointed at it.
import { render, screen, waitFor, within } from "@testing-library/react";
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

vi.mock("../../contexts/AuthContext", () => ({
  useAuth: () => ({
    has: () => true,
    visibleGatedTypes: [],
    user: { username: "admin" },
    modes: [],
  }),
}));

function json(body) {
  return Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve(body) });
}

function mockFetch() {
  return vi.fn((url, options = {}) => {
    const u = String(url);
    const method = options.method || "GET";
    if (u === "/api/franchise/" && method === "POST")
      return json({ system_id: "f-new", franchise_name_en: "Edited Franchise" });
    if (u === "/api/series/" && method === "POST")
      return json({ system_id: "s-new", series_name_en: "Edited Series" });
    if (u === "/api/anime/" && method === "POST")
      return json({ system_id: "a-new", anime_name_en: "Test Anime" });
    return json([]);
  });
}

const posts = (path) =>
  fetch.mock.calls.filter(([url, opts]) => String(url) === path && opts?.method === "POST");
const bodyOf = (path) => JSON.parse(posts(path)[0][1].body);

function mount() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <Add />
    </QueryClientProvider>,
  );
}

async function fillAnimeWithNewGroups(user) {
  await waitFor(() => expect(screen.queryByText(/loading/i)).not.toBeInTheDocument());
  await user.type(screen.getByPlaceholderText("English title"), "Test Anime");
  await user.type(screen.getByPlaceholderText("Search or type new franchise..."), "Brand New");
  await user.type(screen.getByPlaceholderText("Search or type new series..."), "New Saga");
  await user.click(screen.getByRole("button", { name: /append entry/i }));
  return screen.findByRole("dialog", { name: "Create new franchise" });
}

const confirmIn = (user, dialog) =>
  user.click(within(dialog).getByRole("button", { name: "Create and proceed" }));

beforeEach(() => {
  showToast.mockReset();
  vi.mocked(notesApi.fetchSections).mockResolvedValue([]);
  vi.mocked(notesApi.fetchNotes).mockResolvedValue([]);
  vi.stubGlobal("fetch", mockFetch());
  vi.stubGlobal("scrollTo", vi.fn());
});

describe("Add page — quick-creating the franchise and series", () => {
  it("asks for the franchise first, with the entry's names filled in, and creates nothing yet", async () => {
    const user = userEvent.setup();
    mount();
    const dialog = await fillAnimeWithNewGroups(user);
    expect(within(dialog).getByLabelText("Franchise name EN")).toHaveValue("Test Anime");
    expect(within(dialog).queryByLabelText("Series name EN")).not.toBeInTheDocument();
    const anime = within(dialog).getByRole("checkbox", { name: "Anime" });
    expect(anime).toBeChecked();
    expect(anime).toBeDisabled();
    // Only the mainstream family is offered for an anime's franchise.
    expect(within(dialog).queryByRole("checkbox", { name: "H-Comic" })).not.toBeInTheDocument();
    expect(posts("/api/franchise/")).toHaveLength(0);
    expect(posts("/api/series/")).toHaveLength(0);
  });

  it("creates both with the edited names and the added type, then the entry in them", async () => {
    const user = userEvent.setup();
    mount();
    const dialog = await fillAnimeWithNewGroups(user);
    const franchiseEn = within(dialog).getByLabelText("Franchise name EN");
    await user.clear(franchiseEn);
    await user.type(franchiseEn, "Edited Franchise");
    await user.click(within(dialog).getByRole("checkbox", { name: "Manga" }));
    await confirmIn(user, dialog);

    const seriesDialog = await screen.findByRole("dialog", { name: "Create new series" });
    expect(within(seriesDialog).getByText("New Saga")).toBeInTheDocument();
    const seriesEn = within(seriesDialog).getByLabelText("Series name EN");
    expect(seriesEn).toHaveValue("Test Anime");
    await user.clear(seriesEn);
    await user.type(seriesEn, "Edited Series");
    await confirmIn(user, seriesDialog);

    await waitFor(() => expect(posts("/api/anime/")).toHaveLength(1));
    expect(bodyOf("/api/franchise/")).toMatchObject({
      franchise_name_en: "Edited Franchise",
      franchise_type: "Anime, Manga",
    });
    expect(bodyOf("/api/series/")).toMatchObject({
      franchise_id: "f-new",
      series_name_en: "Edited Series",
    });
    expect(bodyOf("/api/anime/")).toMatchObject({ franchise_id: "f-new", series_id: "s-new" });
  });

  it("fills the new series from every name the entry has, as the franchise", async () => {
    const user = userEvent.setup();
    mount();
    await waitFor(() => expect(screen.queryByText(/loading/i)).not.toBeInTheDocument());
    await user.type(screen.getByPlaceholderText("Romanized title"), "Tesuto");
    await user.type(screen.getByPlaceholderText("Japanese title"), "テスト");
    const franchiseDialog = await fillAnimeWithNewGroups(user);
    await confirmIn(user, franchiseDialog);
    const seriesDialog = await screen.findByRole("dialog", { name: "Create new series" });
    expect(within(seriesDialog).getByLabelText("Series name EN")).toHaveValue("Test Anime");
    expect(within(seriesDialog).getByLabelText("Series name Roman")).toHaveValue("Tesuto");
    expect(within(seriesDialog).getByLabelText("Series name JP")).toHaveValue("テスト");
  });

  it("creates nothing when cancelled", async () => {
    const user = userEvent.setup();
    mount();
    const dialog = await fillAnimeWithNewGroups(user);
    await user.click(within(dialog).getByRole("button", { name: "Cancel" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
    expect(posts("/api/franchise/")).toHaveLength(0);
    expect(posts("/api/series/")).toHaveLength(0);
    expect(posts("/api/anime/")).toHaveLength(0);
  });

  it("keeps the franchise when the series is cancelled, and saving again asks only for the series", async () => {
    const user = userEvent.setup();
    mount();
    const dialog = await fillAnimeWithNewGroups(user);
    await confirmIn(user, dialog);
    const seriesDialog = await screen.findByRole("dialog", { name: "Create new series" });
    await user.click(within(seriesDialog).getByRole("button", { name: "Cancel" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
    expect(posts("/api/franchise/")).toHaveLength(1);
    expect(posts("/api/series/")).toHaveLength(0);
    expect(posts("/api/anime/")).toHaveLength(0);

    await user.click(screen.getByRole("button", { name: /append entry/i }));
    const again = await screen.findByRole("dialog", { name: "Create new series" });
    await confirmIn(user, again);
    await waitFor(() => expect(posts("/api/anime/")).toHaveLength(1));
    expect(posts("/api/franchise/")).toHaveLength(1);
    expect(bodyOf("/api/series/")).toMatchObject({ franchise_id: "f-new" });
    expect(bodyOf("/api/anime/")).toMatchObject({ franchise_id: "f-new", series_id: "s-new" });
  });
});
