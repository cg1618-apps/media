// Frontend: a franchise's Related box on Modify is a part of the form - its
// changes are held on the page and sent by the record's Save, in its one PUT,
// as the whole related list. Nothing goes to /related before that.
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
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
vi.mock("../../contexts/AuthContext", () => ({
  useAuth: () => ({
    has: () => true,
    visibleGatedTypes: [],
    user: { username: "cg1618" },
    modes: [],
  }),
}));

const ok = (body) =>
  Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve(body) });

const FRANCHISE = { system_id: "c1", franchise_name_en: "Avengers", franchise_type: "Anime" };
const SAVE_URL = "/api/franchise/c1";
const RELATED = [
  { kind: "franchise", system_id: "f2", public_id: 2, display_name: "X-Men", remark: null },
];

function mockFetch() {
  return vi.fn((url, options = {}) => {
    const u = String(url);
    const method = options.method || "GET";
    if (method === "GET" && u === "/api/franchise/c1/related") return ok(RELATED);
    if (method === "GET" && u.startsWith("/api/franchise/?")) return ok([FRANCHISE]);
    if (method === "PUT" && u === SAVE_URL) return ok(FRANCHISE);
    return ok([]);
  });
}

const writes = (fetchMock) =>
  fetchMock.mock.calls
    .filter(([, opts]) => opts?.method && opts.method !== "GET")
    .map(([url, opts]) => `${opts.method} ${url}`);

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
  vi.mocked(notesApi.fetchSections).mockResolvedValue([]);
  vi.mocked(notesApi.fetchNotes).mockResolvedValue([]);
  vi.stubGlobal("scrollTo", vi.fn());
});

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("Modify - the franchise's Related box", () => {
  it("writes nothing until Save, which sends the whole list in the franchise's PUT", async () => {
    const fetchMock = mockFetch();
    vi.stubGlobal("fetch", fetchMock);
    const user = userEvent.setup();
    mount();

    const remark = await screen.findByLabelText("Remark for X-Men");
    fireEvent.change(remark, { target: { value: "crossover" } });
    expect(writes(fetchMock)).toEqual([]);

    await user.click(screen.getByRole("button", { name: /save changes/i }));
    await waitFor(() => expect(writes(fetchMock)).toContain(`PUT ${SAVE_URL}`));
    const body = JSON.parse(
      fetchMock.mock.calls.find(([u, o]) => u === SAVE_URL && o?.method === "PUT")[1].body,
    );
    expect(body.related).toEqual([{ kind: "franchise", id: "f2", remark: "crossover" }]);
    expect(writes(fetchMock).some((w) => w.includes("/related"))).toBe(false);
  });

  it("sends no related key when the box was left as it was", async () => {
    const fetchMock = mockFetch();
    vi.stubGlobal("fetch", fetchMock);
    const user = userEvent.setup();
    mount();

    await screen.findByLabelText("Remark for X-Men");
    await user.click(screen.getByRole("button", { name: /save changes/i }));
    await waitFor(() => expect(writes(fetchMock)).toContain(`PUT ${SAVE_URL}`));
    const body = JSON.parse(
      fetchMock.mock.calls.find(([u, o]) => u === SAVE_URL && o?.method === "PUT")[1].body,
    );
    expect(body).not.toHaveProperty("related");
  });
});
