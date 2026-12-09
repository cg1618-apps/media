// Frontend: an Add tab has no row id until its entry is saved, so
// ImagePicker cannot attach the picked image at pick time - it hands the
// image id up as `pending_image_id` instead (see ImagePicker.jsx's module
// comment and config/formFactories.js). This mirrors Add.person.test.jsx for
// a MEDIA entry tab rather than an entity tab. The anime's one POST carries
// that id as `cover_image_id`, and the server attaches it inside the same
// commit as the entry - so nothing is attached from the page, and a refused
// save leaves no attach behind to orphan the upload.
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

const attachUploadedImage = vi.fn();
// Mocking the module ImagePicker.jsx resolves to (shared by every Add tab) -
// a stub button stands in for the real upload widget so the test exercises
// Add.jsx's save flow, not file inputs and FormData.
vi.mock("../../components/forms/ImagePicker", () => ({
  default: ({ onChange }) => (
    <button
      type="button"
      onClick={() => onChange("library/new.jpg", "img-1")}
    >
      Simulate image pick
    </button>
  ),
  attachUploadedImage: (...args) => attachUploadedImage(...args),
}));

const FRANCHISE = { system_id: "f1", franchise_name_en: "Test Franchise" };

function mockFetch(animeResponse, { createOk = true } = {}) {
  return vi.fn((url, options = {}) => {
    const u = String(url);
    const method = options.method || "GET";
    if (u.startsWith("/api/franchise/") && method === "GET") {
      return Promise.resolve({
        ok: true,
        status: 200,
        json: () => Promise.resolve([FRANCHISE]),
      });
    }
    if (u === "/api/anime/" && method === "POST" && !createOk) {
      return Promise.resolve({
        ok: false,
        status: 422,
        json: () => Promise.resolve({ detail: "Not saved." }),
      });
    }
    // The create, and the re-read after the Replace.
    if (
      (u === "/api/anime/" && method === "POST") ||
      (u === `/api/anime/${animeResponse.system_id}` && method === "GET")
    ) {
      return Promise.resolve({
        ok: true,
        status: 200,
        json: () => Promise.resolve(animeResponse),
      });
    }
    // Every other GET the initial page load fires (franchise/series/sources/
    // form-defaults/etc.) and every other side-effect POST (credits, cast,
    // the Replace) is irrelevant to this flow.
    return Promise.resolve({
      ok: true,
      status: 200,
      json: () => Promise.resolve([]),
    });
  });
}

beforeEach(() => {
  showToast.mockReset();
  attachUploadedImage.mockReset();
  vi.mocked(notesApi.fetchSections).mockResolvedValue([]);
  vi.mocked(notesApi.fetchNotes).mockResolvedValue([]);
});

function mount() {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={client}>
      <Add />
    </QueryClientProvider>,
  );
}

// Anime is the default tab, so there is no group/tab click - just wait for
// the initial page load (which fetches allFranchises, among other things).
async function fillAnimeForm(user) {
  await waitFor(() =>
    expect(screen.queryByText(/loading/i)).not.toBeInTheDocument(),
  );
  await user.type(
    screen.getByPlaceholderText("English title"),
    "Test Anime",
  );
  await user.click(
    screen.getByPlaceholderText("Search or type new franchise..."),
  );
  await user.click(screen.getByRole("option", { name: "Test Franchise" }));
}

const animePost = (fetchMock) =>
  fetchMock.mock.calls.find(
    ([u, o]) => String(u) === "/api/anime/" && o?.method === "POST",
  );

describe("Add page — Anime tab image attach", () => {
  it("sends the picked image as cover_image_id in the one POST", async () => {
    const fetchMock = mockFetch({ system_id: "anime-1", anime_name_en: "Test Anime" });
    vi.stubGlobal("fetch", fetchMock);
    const user = userEvent.setup();

    mount();
    await fillAnimeForm(user);
    await user.click(
      screen.getByRole("button", { name: /simulate image pick/i }),
    );
    await user.click(screen.getByRole("button", { name: /append entry/i }));

    await waitFor(() =>
      expect(showToast).toHaveBeenCalledWith("success", "Anime added successfully."),
    );
    expect(JSON.parse(animePost(fetchMock)[1].body).cover_image_id).toBe("img-1");
    expect(attachUploadedImage).not.toHaveBeenCalled();
    expect(
      fetchMock.mock.calls.some(([u]) => String(u).startsWith("/api/images")),
    ).toBe(false);

    vi.unstubAllGlobals();
  });

  it("sends no cover_image_id when no image was picked", async () => {
    const fetchMock = mockFetch({ system_id: "anime-4", anime_name_en: "Test Anime" });
    vi.stubGlobal("fetch", fetchMock);
    const user = userEvent.setup();

    mount();
    await fillAnimeForm(user);
    await user.click(screen.getByRole("button", { name: /append entry/i }));

    await waitFor(() => expect(animePost(fetchMock)).toBeDefined());
    expect(JSON.parse(animePost(fetchMock)[1].body)).not.toHaveProperty("cover_image_id");

    vi.unstubAllGlobals();
  });

  it("a refused save says why and attaches nothing", async () => {
    vi.stubGlobal(
      "fetch",
      mockFetch({ system_id: "anime-2", anime_name_en: "Test Anime" }, { createOk: false }),
    );
    const user = userEvent.setup();

    mount();
    await fillAnimeForm(user);
    await user.click(
      screen.getByRole("button", { name: /simulate image pick/i }),
    );
    await user.click(screen.getByRole("button", { name: /append entry/i }));

    await waitFor(() =>
      expect(showToast).toHaveBeenCalledWith("error", "Not saved."),
    );
    expect(attachUploadedImage).not.toHaveBeenCalled();
    expect(showToast).not.toHaveBeenCalledWith("success", expect.anything());

    vi.unstubAllGlobals();
  });
});

// Notes hang off an entry's system_id, so the form cannot carry them; once the
// entry exists the page shows that entry's notes, as the Modify tab does.
describe("Add page — notes for the created entry", () => {
  it("shows the new entry's notes only once it is saved", async () => {
    vi.stubGlobal(
      "fetch",
      mockFetch({ system_id: "anime-3", anime_name_en: "Test Anime" }),
    );
    const user = userEvent.setup();

    mount();
    await fillAnimeForm(user);
    expect(screen.queryByText(/^Notes for/)).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /append entry/i }));

    expect(
      await screen.findByRole("region", { name: "Notes for Test Anime" }),
    ).toBeInTheDocument();
    expect(notesApi.fetchNotes).toHaveBeenCalledWith("anime", "anime-3");

    vi.unstubAllGlobals();
  });
});
