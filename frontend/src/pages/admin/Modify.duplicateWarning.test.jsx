// Frontend: a Modify save asks the duplicate warning first. The media entry's
// names go to its type's name-matches route with its own id left out; a match
// shows "Potential Duplicate", and Cancel stops the save while Proceed Anyway
// carries on to the write. A collection's, franchise's or series' Modify asks
// the same of its tier's name-matches route.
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

// A media entry save needs a franchise (R1).
const ENTRY = { system_id: "manga-1", manga_name_en: "Berserk", franchise_id: "f1" };
const MATCH = { system_id: "manga-2", public_id: 9, name: "berserk", franchise: "Berserk", season: null };

function mockFetch(matches) {
  return vi.fn((url, options = {}) => {
    const u = String(url);
    const method = options.method || "GET";
    if (method === "GET" && u.startsWith("/api/manga/?")) return ok([ENTRY]);
    if (method === "POST" && u === "/api/manga/name-matches") return ok(matches);
    if (method === "PUT" && u === "/api/manga/manga-1") return ok(ENTRY);
    return ok([]);
  });
}

const writes = (fetchMock) =>
  fetchMock.mock.calls.filter(
    ([url, opts]) => String(url) === "/api/manga/manga-1" && opts?.method === "PUT",
  );

async function openAndSave(fetchMock, path = "/modify?type=manga&id=manga-1") {
  vi.stubGlobal("fetch", fetchMock);
  const user = userEvent.setup();
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[path]}>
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

const FRANCHISE = { system_id: "fr-1", franchise_name_en: "Berserk", franchise_type: "Manga" };
const FRANCHISE_MATCH = { system_id: "fr-2", public_id: 4, name: "berserk", franchise: null, season: null };

function mockFranchiseFetch(matches) {
  return vi.fn((url, options = {}) => {
    const u = String(url);
    const method = options.method || "GET";
    if (method === "GET" && u.startsWith("/api/franchise/?")) return ok([FRANCHISE]);
    if (method === "POST" && u === "/api/franchise/name-matches") return ok(matches);
    if (method === "PUT" && u === "/api/franchise/fr-1") return ok(FRANCHISE);
    return ok([]);
  });
}

const franchiseWrites = (fetchMock) =>
  fetchMock.mock.calls.filter(
    ([url, opts]) => String(url) === "/api/franchise/fr-1" && opts?.method === "PUT",
  );

describe("Modify's duplicate warning on a franchise", () => {
  beforeEach(() => vi.stubGlobal("scrollTo", vi.fn()));

  it("sends the franchise's five names with itself left out, and saves on no match", async () => {
    const fetchMock = mockFranchiseFetch([]);
    await openAndSave(fetchMock, "/modify?type=franchise&id=fr-1");
    await waitFor(() => expect(franchiseWrites(fetchMock)).toHaveLength(1));
    const [, options] = fetchMock.mock.calls.find(
      ([url]) => String(url) === "/api/franchise/name-matches",
    );
    const body = JSON.parse(options.body);
    expect(body.exclude_id).toBe("fr-1");
    expect(Object.keys(body.names).sort()).toEqual(
      ["alt", "cn", "en", "jp", "roman"].map((k) => `franchise_name_${k}`).sort(),
    );
    expect(body.names.franchise_name_en).toBe("Berserk");
  });

  it("Cancel on a match stops the save", async () => {
    const fetchMock = mockFranchiseFetch([FRANCHISE_MATCH]);
    const user = await openAndSave(fetchMock, "/modify?type=franchise&id=fr-1");
    await screen.findByText("Potential Duplicate");
    await user.click(screen.getByRole("button", { name: "Cancel" }));
    await waitFor(() => expect(screen.queryByText("Potential Duplicate")).toBeNull());
    expect(franchiseWrites(fetchMock)).toHaveLength(0);
  });

  it("Proceed Anyway on a match saves", async () => {
    const fetchMock = mockFranchiseFetch([FRANCHISE_MATCH]);
    const user = await openAndSave(fetchMock, "/modify?type=franchise&id=fr-1");
    await screen.findByText("Potential Duplicate");
    await user.click(screen.getByRole("button", { name: "Proceed Anyway" }));
    await waitFor(() => expect(franchiseWrites(fetchMock)).toHaveLength(1));
  });
});
