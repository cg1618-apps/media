// Frontend: an Add tab has no row id until its entry is saved, so
// ImagePicker cannot attach the picked image at pick time - it hands the
// image id up as `pending_image_id` instead (see ImagePicker.jsx's module
// comment and config/formFactories.js). The Person tab's one POST carries
// that id as `image_id`, and the server attaches it in the same commit as
// the person - so nothing is attached from the page, and a refused save
// leaves no attach behind to orphan the upload.
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { beforeEach, describe, expect, it, vi } from "vitest";

import Add from "./Add";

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

function mockFetch(personResponse, { createOk = true } = {}) {
  return vi.fn((url, options = {}) => {
    const u = String(url);
    const method = options.method || "GET";
    if (u === "/api/person/" && method === "POST") {
      return Promise.resolve({
        ok: createOk,
        status: createOk ? 200 : 422,
        json: () =>
          Promise.resolve(createOk ? personResponse : { detail: "Not saved." }),
      });
    }
    // Every other GET the initial page load fires (anime/franchise/series/
    // sources/form-defaults/role-scopes/etc.) is irrelevant to this flow.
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

// The first name input. The tab's MAL and IMDb search boxes are textboxes
// too, and sit above the form.
function firstNameInput() {
  return screen
    .getAllByRole("textbox")
    .find((el) => !/^Search /.test(el.getAttribute("aria-label") || ""));
}

async function goToPersonTab(user) {
  await waitFor(() =>
    expect(screen.queryByText(/loading/i)).not.toBeInTheDocument(),
  );
  await user.click(screen.getByRole("button", { name: "Entity" }));
  await user.click(screen.getByRole("button", { name: "Person" }));
}

describe("Add page — Person tab image attach", () => {
  it("sends the picked image as image_id in the one POST", async () => {
    const fetchMock = mockFetch({ system_id: "person-1", display_name: "New Person" });
    vi.stubGlobal("fetch", fetchMock);
    const user = userEvent.setup();

    mount();
    await goToPersonTab(user);

    await user.type(firstNameInput(), "Ada Lovelace");
    await user.click(
      screen.getByRole("button", { name: /simulate image pick/i }),
    );
    await user.click(screen.getByRole("button", { name: /append entry/i }));

    await waitFor(() =>
      expect(showToast).toHaveBeenCalledWith(
        "success",
        "Person appended successfully.",
      ),
    );
    const [, init] = fetchMock.mock.calls.find(
      ([u, o]) => u === "/api/person/" && o?.method === "POST",
    );
    expect(JSON.parse(init.body).image_id).toBe("img-1");
    expect(attachUploadedImage).not.toHaveBeenCalled();
    expect(
      fetchMock.mock.calls.some(([u]) => String(u).startsWith("/api/images")),
    ).toBe(false);

    vi.unstubAllGlobals();
  });

  it("a refused person save says why and attaches nothing", async () => {
    vi.stubGlobal(
      "fetch",
      mockFetch(
        { system_id: "person-2", display_name: "Grace Hopper" },
        { createOk: false },
      ),
    );
    const user = userEvent.setup();

    mount();
    await goToPersonTab(user);

    await user.type(firstNameInput(), "Grace Hopper");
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

  it("carries the MAL link in the create payload", async () => {
    vi.stubGlobal(
      "fetch",
      mockFetch({ system_id: "person-3", display_name: "Kana Hanazawa" }),
    );
    const user = userEvent.setup();

    mount();
    await goToPersonTab(user);

    const nameInput = firstNameInput();
    await user.type(nameInput, "Kana Hanazawa");
    await user.type(
      screen.getByPlaceholderText("https://myanimelist.net/people/..."),
      "https://myanimelist.net/people/185",
    );
    await user.click(screen.getByRole("button", { name: /append entry/i }));

    await waitFor(() =>
      expect(fetch).toHaveBeenCalledWith(
        "/api/person/",
        expect.objectContaining({ method: "POST" }),
      ),
    );
    const [, init] = fetch.mock.calls.find(
      ([u, o]) => u === "/api/person/" && o?.method === "POST",
    );
    expect(JSON.parse(init.body)).toMatchObject({
      mal_link: "https://myanimelist.net/people/185",
    });

    vi.unstubAllGlobals();
  });

  it("carries the IMDb link in the create payload", async () => {
    vi.stubGlobal(
      "fetch",
      mockFetch({ system_id: "person-4", display_name: "Kana Hanazawa" }),
    );
    const user = userEvent.setup();

    mount();
    await goToPersonTab(user);

    await user.type(firstNameInput(), "Kana Hanazawa");
    await user.type(
      screen.getByPlaceholderText("https://www.imdb.com/name/..."),
      "https://www.imdb.com/name/nm2017929/",
    );
    await user.click(screen.getByRole("button", { name: /append entry/i }));

    await waitFor(() =>
      expect(fetch).toHaveBeenCalledWith(
        "/api/person/",
        expect.objectContaining({ method: "POST" }),
      ),
    );
    const [, init] = fetch.mock.calls.find(
      ([u, o]) => u === "/api/person/" && o?.method === "POST",
    );
    expect(JSON.parse(init.body)).toMatchObject({
      imdb_link: "https://www.imdb.com/name/nm2017929/",
    });

    vi.unstubAllGlobals();
  });

  it("links the IMDb page picked in the IMDb search, through TMDB", async () => {
    const base = mockFetch({ system_id: "person-6", display_name: "Keanu Reeves" });
    vi.stubGlobal(
      "fetch",
      vi.fn((url, options) => {
        const u = String(url);
        const json = (body) => Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve(body) });
        if (u.startsWith("/api/person/search-imdb")) {
          return json([
            {
              external_id: "person/6384",
              link: "https://www.themoviedb.org/person/6384",
              title: "Keanu Reeves",
              detail: "Acting",
            },
          ]);
        }
        if (u.startsWith("/api/person/tmdb-imdb-id")) {
          return json({ imdb_id: "nm0000206", imdb_link: "https://www.imdb.com/name/nm0000206/" });
        }
        return base(url, options);
      }),
    );
    const user = userEvent.setup();

    mount();
    await goToPersonTab(user);
    await user.type(screen.getByRole("textbox", { name: "Search IMDb" }), "keanu");
    await user.click(await screen.findByRole("option", { name: /Keanu Reeves/ }));

    await waitFor(() =>
      expect(screen.getByPlaceholderText("https://www.imdb.com/name/...")).toHaveValue(
        "https://www.imdb.com/name/nm0000206/",
      ),
    );
    expect(fetch).toHaveBeenCalledWith(
      "/api/person/tmdb-imdb-id?ref=person%2F6384",
      expect.anything(),
    );
    // A blank English name takes the picked name.
    expect(screen.getByRole("textbox", { name: "Name (English)" })).toHaveValue("Keanu Reeves");

    vi.unstubAllGlobals();
  });

  it("carries the AniList link, trimmed, in the create payload", async () => {
    vi.stubGlobal(
      "fetch",
      mockFetch({ system_id: "person-5", display_name: "Kana Hanazawa" }),
    );
    const user = userEvent.setup();

    mount();
    await goToPersonTab(user);

    await user.type(firstNameInput(), "Kana Hanazawa");
    await user.type(
      screen.getByPlaceholderText("https://anilist.co/staff/..."),
      " https://anilist.co/staff/95185 ",
    );
    await user.click(screen.getByRole("button", { name: /append entry/i }));

    await waitFor(() =>
      expect(fetch).toHaveBeenCalledWith(
        "/api/person/",
        expect.objectContaining({ method: "POST" }),
      ),
    );
    const [, init] = fetch.mock.calls.find(
      ([u, o]) => u === "/api/person/" && o?.method === "POST",
    );
    expect(JSON.parse(init.body)).toMatchObject({
      anilist_link: "https://anilist.co/staff/95185",
    });

    vi.unstubAllGlobals();
  });

  // A person carries no content labels: the rating alone sits in the
  // Profile section. The label list is served, so a picker would render if
  // the form still had one.
  it("offers no content-label picker and writes no labels", async () => {
    const labels = [
      { system_id: "l1", key: "nsfw", label: "NSFW", description: "" },
      { system_id: "l3", key: "erotica", label: "擦邊肉番", description: "" },
    ];
    const base = mockFetch({ system_id: "person-1", display_name: "New Person" });
    vi.stubGlobal(
      "fetch",
      vi.fn((url, options = {}) =>
        String(url) === "/api/content-labels/"
          ? Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve(labels) })
          : base(url, options),
      ),
    );
    const user = userEvent.setup();

    mount();
    await goToPersonTab(user);
    await user.type(firstNameInput(), "Ada Lovelace");
    expect(screen.getByLabelText("Content rating")).toBeInTheDocument();
    expect(screen.queryByRole("checkbox", { name: "擦邊肉番" })).toBeNull();
    await user.click(screen.getByRole("button", { name: /append entry/i }));

    await waitFor(() =>
      expect(fetch).toHaveBeenCalledWith("/api/person/", expect.objectContaining({ method: "POST" })),
    );
    expect(fetch.mock.calls.some(([u]) => String(u).startsWith("/api/content-labels/person"))).toBe(
      false,
    );

    vi.unstubAllGlobals();
  });
});

describe("Add page — Person tab back to the top", () => {
  it("scrolls to the top after a save, where the toast shows", async () => {
    vi.stubGlobal("fetch", mockFetch({ system_id: "person-1", display_name: "New Person" }));
    const scrollTo = vi.fn();
    vi.stubGlobal("scrollTo", scrollTo);
    const user = userEvent.setup();

    mount();
    await goToPersonTab(user);
    await user.type(firstNameInput(), "Ada Lovelace");
    await user.click(screen.getByRole("button", { name: /append entry/i }));

    await waitFor(() =>
      expect(showToast).toHaveBeenCalledWith("success", "Person appended successfully."),
    );
    expect(scrollTo).toHaveBeenCalledWith(0, 0);
    vi.unstubAllGlobals();
  });

  it("stays where it is when the save is refused (the mirror)", async () => {
    vi.stubGlobal(
      "fetch",
      mockFetch({ system_id: "person-2", display_name: "Grace Hopper" }, { createOk: false }),
    );
    const scrollTo = vi.fn();
    vi.stubGlobal("scrollTo", scrollTo);
    const user = userEvent.setup();

    mount();
    await goToPersonTab(user);
    await user.type(firstNameInput(), "Grace Hopper");
    await user.click(screen.getByRole("button", { name: /append entry/i }));

    await waitFor(() => expect(showToast).toHaveBeenCalledWith("error", "Not saved."));
    expect(scrollTo).not.toHaveBeenCalled();
    vi.unstubAllGlobals();
  });
});

describe("Add page — Person tab Autofill after the save", () => {
  it("runs the person's Autofill when the saved record has a source link", async () => {
    const fetchMock = mockFetch({
      system_id: "person-5",
      display_name: "Kana Hanazawa",
      mal_id: 185,
    });
    vi.stubGlobal("fetch", fetchMock);
    const user = userEvent.setup();

    mount();
    await goToPersonTab(user);
    await user.type(firstNameInput(), "Kana Hanazawa");
    await user.click(screen.getByRole("button", { name: /append entry/i }));

    await waitFor(() =>
      expect(fetchMock).toHaveBeenCalledWith(
        "/api/person/person-5/autofill",
        expect.objectContaining({ method: "POST" }),
      ),
    );
    vi.unstubAllGlobals();
  });

  it("asks nothing when the saved record has no source link", async () => {
    const fetchMock = mockFetch({ system_id: "person-6", display_name: "Nobody" });
    vi.stubGlobal("fetch", fetchMock);
    const user = userEvent.setup();

    mount();
    await goToPersonTab(user);
    await user.type(firstNameInput(), "Nobody");
    await user.click(screen.getByRole("button", { name: /append entry/i }));

    await waitFor(() =>
      expect(showToast).toHaveBeenCalledWith("success", "Person appended successfully."),
    );
    expect(fetchMock.mock.calls.some(([u]) => String(u).endsWith("/autofill"))).toBe(false);
    vi.unstubAllGlobals();
  });
});
