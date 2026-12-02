// Frontend: a Modify save asks the duplicate warning first. The media entry's
// names go to its type's name-matches route with its own id left out; a match
// shows "Potential Duplicate", and Cancel stops the save while Proceed Anyway
// carries on to the write.
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import Modify from "./Modify";
import * as notesApi from "../notes/api";

vi.mock("../notes/api");
vi.mock("../../hooks/useToast", () => ({ useToast: () => ({ showToast: vi.fn() }) }));
vi.mock("../../contexts/AuthContext", () => ({
  useAuth: () => ({ has: () => true, visibleGatedTypes: [], user: { username: "admin" } }),
}));

const ok = (body) => Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve(body) });

const ENTRY = { system_id: "manga-1", manga_name_en: "Berserk" };
const MATCH = { system_id: "manga-2", public_id: 9, name: "berserk", franchise: "Berserk", season: null };

function mockFetch(matches) {
  return vi.fn((url, options = {}) => {
    const u = String(url);
    const method = options.method || "GET";
    if (method === "GET" && u.startsWith("/api/manga/?")) return ok([ENTRY]);
    if (method === "POST" && u === "/api/manga/name-matches") return ok(matches);
    if ((method === "PATCH" || method === "PUT") && u === "/api/manga/manga-1") return ok(ENTRY);
    return ok([]);
  });
}

const writes = (fetchMock) =>
  fetchMock.mock.calls.filter(
    ([url, opts]) => String(url) === "/api/manga/manga-1" && ["PATCH", "PUT"].includes(opts?.method),
  );

async function openAndSave(fetchMock) {
  vi.stubGlobal("fetch", fetchMock);
  const user = userEvent.setup();
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={["/modify?type=manga&id=manga-1"]}>
        <Modify />
      </MemoryRouter>
    </QueryClientProvider>,
  );
  await user.click(await screen.findByRole("button", { name: /save changes|save & replace/i }));
  return user;
}

beforeEach(() => {
  vi.mocked(notesApi.fetchSections).mockResolvedValue([]);
  vi.mocked(notesApi.fetchNotes).mockResolvedValue([]);
});
afterEach(() => vi.unstubAllGlobals());

describe("Modify's duplicate warning", () => {
  it("sends the names with the media entry itself left out, and saves on no match", async () => {
    const fetchMock = mockFetch([]);
    await openAndSave(fetchMock);
    await waitFor(() => expect(writes(fetchMock)).toHaveLength(1));
    const [, options] = fetchMock.mock.calls.find(([url]) => String(url) === "/api/manga/name-matches");
    const body = JSON.parse(options.body);
    expect(body.exclude_id).toBe("manga-1");
    expect(body.names.manga_name_en).toBe("Berserk");
    expect(screen.queryByText("Potential Duplicate")).toBeNull();
  });

  it("Cancel on a match stops the save", async () => {
    const fetchMock = mockFetch([MATCH]);
    const user = await openAndSave(fetchMock);
    await screen.findByText("Potential Duplicate");
    expect(screen.getByText("berserk")).toBeTruthy();
    await user.click(screen.getByRole("button", { name: "Cancel" }));
    await waitFor(() => expect(screen.queryByText("Potential Duplicate")).toBeNull());
    expect(writes(fetchMock)).toHaveLength(0);
  });

  it("Proceed Anyway on a match saves", async () => {
    const fetchMock = mockFetch([MATCH]);
    const user = await openAndSave(fetchMock);
    await screen.findByText("Potential Duplicate");
    await user.click(screen.getByRole("button", { name: "Proceed Anyway" }));
    await waitFor(() => expect(writes(fetchMock)).toHaveLength(1));
  });
});
