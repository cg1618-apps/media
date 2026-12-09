// Frontend: what an Add save refuses before its one request, and what that
// request carries beside the record's columns.
//   - A media entry needs a name and a franchise (picked or typed), every
//     media type, Movie and TV Show included; a series needs its franchise.
//     A refusal is a toast, and nothing is sent.
//   - Content labels are asked about first, as Modify asks; Cancel sends
//     nothing, and OK sends them in the POST's `content_labels`.
//   - A ticked 待補充 rides in the POST's `needs_work`.
//   - A studio Add refused as already known links to the known record.
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { MemoryRouter } from "react-router-dom";

import Add from "./Add";
import { endpoints } from "../../api/endpoints";
import * as autofill from "../../lib/autofill";
import { entryNameRefusal } from "../../lib/naming";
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

vi.mock("../../lib/autofill", async (importOriginal) => {
  const actual = await importOriginal();
  return { ...actual, buildAutofillPatch: vi.fn() };
});

const FRANCHISE = { system_id: "f1", franchise_name_en: "Test Franchise" };
const IN_FRANCHISE = { franchise_id: "f1", franchise_text: "Test Franchise" };
const LABELS = [{ system_id: "l1", key: "nsfw", label: "NSFW", description: "" }];
const KNOWN_STUDIO = { system_id: "st-old", public_id: 7, name: "Sunrise" };

// [type, tab label, name column]
const FILMS = [
  ["movie", "Movie", "movie_name_en"],
  ["tv-show", "TV Show", "tv_name_en"],
];

function json(body, { ok = true, status = 200 } = {}) {
  return Promise.resolve({ ok, status, json: () => Promise.resolve(body) });
}

function mockFetch() {
  return vi.fn((url, options = {}) => {
    const u = String(url);
    const method = options.method || "GET";
    if (u === endpoints.contentLabels.list()) return json(LABELS);
    if (u.startsWith("/api/franchise/") && method === "GET") return json([FRANCHISE]);
    for (const [type, , nameKey] of FILMS) {
      const listUrl = endpoints.resource(type).list();
      if (u === `${listUrl}?limit=2000`)
        return json([{ system_id: `${type}-src`, [nameKey]: "Source Entry" }]);
      if (u === listUrl && method === "POST")
        return json({ system_id: `${type}-1`, [nameKey]: "New Entry" });
    }
    if (u === "/api/series/" && method === "POST")
      return json({ system_id: "s-new", series_name_en: "Saga" });
    if (u === "/api/studio/" && method === "POST")
      return json(
        { detail: 'Not saved: a studio named "Sunrise" already exists: Sunrise.' },
        { ok: false, status: 422 },
      );
    if (u === "/api/studio/name-matches" && method === "POST") return json([KNOWN_STUDIO]);
    return json([]);
  });
}

function mount() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <MemoryRouter>
      <QueryClientProvider client={client}>
        <Add />
      </QueryClientProvider>
    </MemoryRouter>,
  );
}

async function openTab(user, label) {
  await waitFor(() => expect(screen.queryByText(/loading/i)).not.toBeInTheDocument());
  if (label) await user.click(screen.getByRole("button", { name: label }));
}

// Fills the open tab's form through the auto-fill box with `patch`.
async function autofillWith(user, patch) {
  vi.mocked(autofill.buildAutofillPatch).mockReturnValue(patch);
  await user.type(screen.getByPlaceholderText(/^Auto-fill from existing entry/), "Source Entry");
  await user.click(await screen.findByText("Source Entry", { selector: "span" }));
}

const save = (user) => user.click(screen.getByRole("button", { name: /append entry/i }));

const posts = (url) =>
  fetch.mock.calls.filter(([u, o]) => String(u) === url && o?.method === "POST");

const postBody = (url) => JSON.parse(posts(url)[0][1].body);

beforeEach(() => {
  showToast.mockReset();
  vi.mocked(autofill.buildAutofillPatch).mockReset();
  vi.mocked(notesApi.fetchSections).mockResolvedValue([]);
  vi.mocked(notesApi.fetchNotes).mockResolvedValue([]);
  vi.stubGlobal("fetch", mockFetch());
  vi.stubGlobal("scrollTo", vi.fn());
  vi.stubGlobal("confirm", vi.fn(() => true));
  return () => vi.unstubAllGlobals();
});

describe("Add page — a media entry is refused before its request", () => {
  it.each(FILMS)("%s with no name is refused, and nothing is sent", async (type, label) => {
    const user = userEvent.setup();
    mount();
    await openTab(user, label);
    await save(user);

    await waitFor(() =>
      expect(showToast).toHaveBeenCalledWith("warning", entryNameRefusal(type)),
    );
    expect(posts(endpoints.resource(type).list())).toHaveLength(0);
  });

  it.each(FILMS)(
    "%s with no franchise is refused, and nothing is sent",
    async (type, label, nameKey) => {
      const user = userEvent.setup();
      mount();
      await openTab(user, label);
      await autofillWith(user, { [nameKey]: "New Entry" });
      await save(user);

      await waitFor(() =>
        expect(showToast).toHaveBeenCalledWith("warning", "Franchise is required."),
      );
      expect(posts(endpoints.resource(type).list())).toHaveLength(0);
      expect(posts(endpoints.resource(type).nameMatches())).toHaveLength(0);
    },
  );

  it.each(FILMS)(
    "%s with a franchise picked saves in one POST",
    async (type, label, nameKey) => {
      const user = userEvent.setup();
      mount();
      await openTab(user, label);
      await autofillWith(user, { [nameKey]: "New Entry", ...IN_FRANCHISE });
      await save(user);

      await waitFor(() =>
        expect(showToast).toHaveBeenCalledWith("success", `${label} added successfully.`),
      );
      expect(posts(endpoints.resource(type).list())).toHaveLength(1);
      expect(postBody(endpoints.resource(type).list()).franchise_id).toBe("f1");
      expect(showToast).not.toHaveBeenCalledWith("warning", "Franchise is required.");
    },
  );
});

describe("Add page — the marks ride in a media entry's one POST", () => {
  const movieUrl = () => endpoints.resource("movie").list();

  async function fillMovie(user) {
    mount();
    await openTab(user, "Movie");
    await autofillWith(user, { movie_name_en: "New Entry", ...IN_FRANCHISE });
  }

  it("asks before saving with a content label, and Cancel sends nothing", async () => {
    vi.mocked(window.confirm).mockReturnValue(false);
    const user = userEvent.setup();
    await fillMovie(user);
    const marks = screen.getByTestId("form-marks-section");
    await user.click(await within(marks).findByLabelText("NSFW"));
    await save(user);

    expect(window.confirm).toHaveBeenCalledWith(
      expect.stringContaining("Adding the content label nsfw hides"),
    );
    expect(posts(movieUrl())).toHaveLength(0);
    expect(showToast).not.toHaveBeenCalledWith("success", "Movie added successfully.");
  });

  it("sends the label in content_labels once the confirm is accepted", async () => {
    const user = userEvent.setup();
    await fillMovie(user);
    const marks = screen.getByTestId("form-marks-section");
    await user.click(await within(marks).findByLabelText("NSFW"));
    await save(user);

    await waitFor(() => expect(posts(movieUrl())).toHaveLength(1));
    expect(window.confirm).toHaveBeenCalledTimes(1);
    expect(postBody(movieUrl()).content_labels).toEqual(["nsfw"]);
    expect(
      fetch.mock.calls.some(
        ([u, o]) => String(u).startsWith("/api/content-labels/") && o?.method === "PUT",
      ),
    ).toBe(false);
  });

  it("asks nothing when no label is chosen", async () => {
    const user = userEvent.setup();
    await fillMovie(user);
    await save(user);

    await waitFor(() => expect(posts(movieUrl())).toHaveLength(1));
    expect(window.confirm).not.toHaveBeenCalled();
    expect(postBody(movieUrl()).content_labels).toEqual([]);
  });

  it("sends a ticked 待補充 as needs_work, and no separate mark request", async () => {
    const user = userEvent.setup();
    await fillMovie(user);
    const marks = screen.getByTestId("form-marks-section");
    await user.click(within(marks).getByRole("checkbox", { name: "待補充" }));
    await save(user);

    await waitFor(() => expect(posts(movieUrl())).toHaveLength(1));
    expect(postBody(movieUrl()).needs_work).toEqual({ flagged: true, note: null });
    expect(
      fetch.mock.calls.some(([u]) => String(u).startsWith("/api/needs-work/")),
    ).toBe(false);
  });
});

describe("Add page — a series needs its franchise", () => {
  async function openSeries(user) {
    await openTab(user, null);
    await user.click(screen.getByRole("button", { name: /structure/i }));
    await user.click(screen.getByRole("button", { name: /^Series$/ }));
    await user.type(
      screen.getByText("Series Name EN").parentElement.querySelector("input"),
      "Saga",
    );
  }

  it("is refused with the franchise left blank, and nothing is sent", async () => {
    const user = userEvent.setup();
    mount();
    await openSeries(user);
    await save(user);

    await waitFor(() =>
      expect(showToast).toHaveBeenCalledWith("warning", "Franchise is required."),
    );
    expect(posts("/api/series/")).toHaveLength(0);
    expect(posts("/api/series/name-matches")).toHaveLength(0);
  });

  it("saves with a franchise picked", async () => {
    const user = userEvent.setup();
    mount();
    await openSeries(user);
    await user.type(screen.getByPlaceholderText("Search existing franchises..."), "Test");
    await user.click(await screen.findByText("Test Franchise"));
    await save(user);

    await waitFor(() =>
      expect(showToast).toHaveBeenCalledWith("success", "Series added successfully."),
    );
    expect(postBody("/api/series/").franchise_id).toBe("f1");
  });
});

describe("Add page — a studio already known", () => {
  it("shows the server's words and links to the known studio", async () => {
    const user = userEvent.setup();
    mount();
    await openTab(user, null);
    await user.click(screen.getByRole("button", { name: "Entity" }));
    await user.click(screen.getByRole("button", { name: /^Studio$/ }));
    const nameInput = screen
      .getAllByRole("textbox")
      .find((el) => !/search/i.test(el.getAttribute("aria-label") || ""));
    await user.type(nameInput, "Sunrise");
    await save(user);

    await waitFor(() =>
      expect(showToast).toHaveBeenCalledWith(
        "error",
        'Not saved: a studio named "Sunrise" already exists: Sunrise.',
      ),
    );
    await waitFor(() => expect(posts("/api/studio/name-matches")).toHaveLength(1));
    const asked = postBody("/api/studio/name-matches");
    expect(Object.values(asked.names)).toContain("Sunrise");
    expect(asked.exclude_id).toBeNull();
    expect(await screen.findByText(/Already known:/)).toBeInTheDocument();
    // The slug is decorative; the known studio is its public_id.
    expect(screen.getByRole("link", { name: "Sunrise" })).toHaveAttribute(
      "href",
      expect.stringMatching(/^\/studio\/7(\/|$)/),
    );
  });
});
