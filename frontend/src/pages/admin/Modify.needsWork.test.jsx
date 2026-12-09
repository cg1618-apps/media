// Frontend: Modify's editor carries the 待補充 Needs Work control.
//
// The field is seeded from the owner's stored mark (GET /api/needs-work/...)
// and drawn once that read has answered. Ticking it writes nothing: Save
// sends the mark as `needs_work` in the record's one PUT, and only when it
// differs from the stored one. It is drawn only for a manage.requests
// holder: the refusal viewer holds every other key, so the field's absence
// is that key's doing.
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import Modify from "./Modify";
import * as notesApi from "../notes/api";

vi.mock("../notes/api");
vi.mock("../../hooks/useToast", () => ({
  useToast: () => ({ showToast: vi.fn() }),
}));

const viewer = { handles: true };
vi.mock("../../contexts/AuthContext", () => ({
  useAuth: () => ({
    has: (permission) => permission !== "manage.requests" || viewer.handles,
    visibleGatedTypes: [],
    user: { username: "cg1618" },
    modes: [],
  }),
}));

const ok = (body) =>
  Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve(body) });

const FRANCHISE = { system_id: "c1", franchise_name_en: "Avengers", franchise_type: "Anime" };
const MARK_URL = "/api/needs-work/franchise/c1";
const SAVE_URL = "/api/franchise/c1";

// `stored` is the mark the owner holds when the editor opens.
function mockFetch({ stored = { flagged: false, note: null } } = {}) {
  return vi.fn((url, options = {}) => {
    const u = String(url);
    const method = options.method || "GET";
    if (u === MARK_URL && method === "GET")
      return ok({ owner_type: "franchise", owner_id: "c1", ...stored });
    if (method === "GET" && u.startsWith("/api/franchise/?")) return ok([FRANCHISE]);
    if (method === "PUT" && u === SAVE_URL) return ok(FRANCHISE);
    return ok([]);
  });
}

const writes = (fetchMock) =>
  fetchMock.mock.calls
    .filter(([, opts]) => opts?.method && opts.method !== "GET")
    .map(([url, opts]) => `${opts.method} ${url}`);
const markWrites = (fetchMock) =>
  writes(fetchMock).filter((w) => w.includes("/api/needs-work"));
const savedBody = (fetchMock) =>
  JSON.parse(
    fetchMock.mock.calls.find(([url, opts]) => url === SAVE_URL && opts?.method === "PUT")[1]
      .body,
  );

function mount() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={["/modify?type=franchise&id=c1"]}>
        <Modify />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

beforeEach(() => {
  viewer.handles = true;
  vi.mocked(notesApi.fetchSections).mockResolvedValue([]);
  vi.mocked(notesApi.fetchNotes).mockResolvedValue([]);
  vi.stubGlobal("scrollTo", vi.fn());
});

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("Modify - the Needs Work mark", () => {
  it("is not drawn for a viewer without manage.requests", async () => {
    viewer.handles = false;
    vi.stubGlobal("fetch", mockFetch());
    mount();

    expect(await screen.findByDisplayValue("Avengers")).toBeInTheDocument();
    expect(screen.queryByTestId("needs-work-add-field")).toBeNull();
  });

  it("sits in the marks section above the editor card, with no flags on a tier", async () => {
    vi.stubGlobal("fetch", mockFetch());
    mount();

    const control = await screen.findByTestId("needs-work-add-field");
    const marks = screen.getByTestId("form-marks-section");
    expect(marks.contains(control)).toBe(true);
    expect(within(marks).queryByTestId("entry-flags")).toBeNull();
    // Just the mark's name beside the box - no explanation.
    expect(control.querySelector("label").textContent).toBe("待補充");
    const heading = screen.getByRole("heading", { name: "Avengers" });
    expect(marks.compareDocumentPosition(heading) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });

  it("is seeded from the stored mark", async () => {
    vi.stubGlobal("fetch", mockFetch({ stored: { flagged: true, note: "cover" } }));
    mount();

    expect(await screen.findByRole("checkbox", { name: "待補充" })).toBeChecked();
    expect(screen.getByDisplayValue("cover")).toBeInTheDocument();
  });

  it("writes nothing on toggle, and Save sends the changed mark in the one PUT", async () => {
    const fetchMock = mockFetch();
    vi.stubGlobal("fetch", fetchMock);
    const user = userEvent.setup();
    mount();

    const box = await screen.findByRole("checkbox", { name: "待補充" });
    await user.click(box);
    expect(box).toBeChecked();
    expect(writes(fetchMock)).toEqual([]);

    await user.type(screen.getByLabelText("Needs Work note"), " art ");
    await user.click(screen.getByRole("button", { name: /save changes/i }));

    await waitFor(() => expect(writes(fetchMock)).toContain(`PUT ${SAVE_URL}`));
    expect(savedBody(fetchMock).needs_work).toEqual({ flagged: true, note: "art" });
    expect(markWrites(fetchMock)).toEqual([]);
    expect(writes(fetchMock).some((w) => w.startsWith("PATCH"))).toBe(false);
  });

  it("sends an unmarked owner as unflagged when the stored mark is ticked off", async () => {
    const fetchMock = mockFetch({ stored: { flagged: true, note: "cover" } });
    vi.stubGlobal("fetch", fetchMock);
    const user = userEvent.setup();
    mount();

    const box = await screen.findByRole("checkbox", { name: "待補充" });
    await waitFor(() => expect(box).toBeChecked());
    await user.click(box);
    await user.click(screen.getByRole("button", { name: /save changes/i }));

    await waitFor(() => expect(writes(fetchMock)).toContain(`PUT ${SAVE_URL}`));
    expect(savedBody(fetchMock).needs_work).toEqual({ flagged: false });
    expect(markWrites(fetchMock)).toEqual([]);
  });

  // The mirror: the same save with the mark as stored leaves it out.
  it("sends no needs_work when the mark is unchanged", async () => {
    const fetchMock = mockFetch({ stored: { flagged: true, note: "cover" } });
    vi.stubGlobal("fetch", fetchMock);
    const user = userEvent.setup();
    mount();

    const box = await screen.findByRole("checkbox", { name: "待補充" });
    await waitFor(() => expect(box).toBeChecked());
    await user.click(screen.getByRole("button", { name: /save changes/i }));

    await waitFor(() => expect(writes(fetchMock)).toContain(`PUT ${SAVE_URL}`));
    expect(savedBody(fetchMock)).not.toHaveProperty("needs_work");
    expect(markWrites(fetchMock)).toEqual([]);
  });
});
