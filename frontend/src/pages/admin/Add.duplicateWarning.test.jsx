// Frontend: an Add save asks the duplicate warning before it creates
// anything - on Cartoon too, a type the warning once skipped. A match shows
// "Potential Duplicate"; Cancel stops the save, Proceed Anyway creates.
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import Add from "./Add";
import { endpoints } from "../../api/endpoints";
import * as autofill from "../../lib/autofill";
import * as notesApi from "../notes/api";

vi.mock("../notes/api");
vi.mock("../../hooks/useToast", () => ({ useToast: () => ({ showToast: vi.fn() }) }));
vi.mock("../../lib/autofill", async (importOriginal) => {
  const actual = await importOriginal();
  return { ...actual, buildAutofillPatch: vi.fn() };
});

const FRANCHISE = { system_id: "f1", franchise_name_en: "Test Franchise" };
const SOURCE = { system_id: "c-src", cartoon_name_en: "Source Cartoon" };
const MATCH = { system_id: "c-old", public_id: 3, name: "New Cartoon!", franchise: "Test Franchise", season: "S1" };
const LIST = endpoints.resource("cartoon").list();

const json = (body) => Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve(body) });

function mockFetch(matches) {
  return vi.fn((url, options = {}) => {
    const u = String(url);
    const method = options.method || "GET";
    if (u.startsWith("/api/franchise/") && method === "GET") return json([FRANCHISE]);
    if (u === `${LIST}?limit=2000`) return json([SOURCE]);
    if (u === "/api/cartoon/name-matches" && method === "POST") return json(matches);
    if (u === LIST && method === "POST") return json({ system_id: "c-1", cartoon_name_en: "New Cartoon" });
    return json([]);
  });
}

const creates = (fetchMock) =>
  fetchMock.mock.calls.filter(([url, opts]) => String(url) === LIST && opts?.method === "POST");

async function fillAndSave(fetchMock) {
  vi.stubGlobal("fetch", fetchMock);
  vi.mocked(autofill.buildAutofillPatch).mockReturnValue({
    cartoon_name_en: "New Cartoon",
    franchise_id: "f1",
    franchise_text: "Test Franchise",
  });
  const user = userEvent.setup();
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <Add />
    </QueryClientProvider>,
  );
  await waitFor(() => expect(screen.queryByText(/loading/i)).not.toBeInTheDocument());
  await user.click(screen.getByRole("button", { name: "Cartoon" }));
  await user.type(screen.getByPlaceholderText(/^Auto-fill from existing entry/), "Source Cartoon");
  await user.click(await screen.findByText("Source Cartoon", { selector: "span" }));
  await user.click(screen.getByRole("button", { name: /append entry/i }));
  return user;
}

beforeEach(() => {
  vi.mocked(autofill.buildAutofillPatch).mockReset();
  vi.mocked(notesApi.fetchSections).mockResolvedValue([]);
  vi.mocked(notesApi.fetchNotes).mockResolvedValue([]);
});
afterEach(() => vi.unstubAllGlobals());

describe("Add's duplicate warning", () => {
  it("Cancel on a match creates nothing", async () => {
    const fetchMock = mockFetch([MATCH]);
    const user = await fillAndSave(fetchMock);
    await screen.findByText("Potential Duplicate");
    expect(screen.getByText("New Cartoon!")).toBeTruthy();
    expect(screen.getByText("S1")).toBeTruthy();
    const [, options] = fetchMock.mock.calls.find(([url]) => String(url) === "/api/cartoon/name-matches");
    expect(JSON.parse(options.body)).toMatchObject({
      names: { cartoon_name_en: "New Cartoon" },
      exclude_id: null,
    });
    await user.click(screen.getByRole("button", { name: "Cancel" }));
    await waitFor(() => expect(screen.queryByText("Potential Duplicate")).toBeNull());
    expect(creates(fetchMock)).toHaveLength(0);
  });

  it("Proceed Anyway on a match creates the media entry", async () => {
    const fetchMock = mockFetch([MATCH]);
    const user = await fillAndSave(fetchMock);
    await screen.findByText("Potential Duplicate");
    await user.click(screen.getByRole("button", { name: "Proceed Anyway" }));
    await waitFor(() => expect(creates(fetchMock)).toHaveLength(1));
  });
});
