// DataHistory's deleted-records table: a tombstone keeps the type label it was
// written under, so a book deleted before Novel became Book still reads
// "Novel" and must get the same franchise/series detail as one labelled "Book".
// A character identity's tombstone carries its character's name in `category`.
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import DataHistory from "./DataHistory";

const DELETED = [
  {
    id: 1,
    timestamp: "2026-11-01T10:00:00Z",
    type: "Novel",
    name_cn: "舊書",
    franchise_cn: "Old Franchise",
    series_cn: "Old Series",
  },
  {
    id: 2,
    timestamp: "2026-11-02T10:00:00Z",
    type: "Book",
    name_cn: "新書",
    franchise_cn: "New Franchise",
    series_cn: "New Series",
  },
  {
    id: 3,
    timestamp: "2026-11-03T10:00:00Z",
    type: "Character Identity",
    name_cn: "Disguise",
    category: "Yuki",
  },
];

function ok(body) {
  return Promise.resolve({ ok: true, json: () => Promise.resolve(body) });
}

afterEach(() => vi.unstubAllGlobals());

describe("DataHistory - deleted records", () => {
  it("shows the franchise and series of a book tombstone under either label", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn((url) => ok(String(url).startsWith("/api/system/deleted") ? DELETED : [])),
    );
    render(
      <MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
        <DataHistory />
      </MemoryRouter>,
    );

    expect(await screen.findByText("Franchise: Old Franchise")).toBeInTheDocument();
    expect(screen.getByText("Series: Old Series")).toBeInTheDocument();
    expect(screen.getByText("Franchise: New Franchise")).toBeInTheDocument();
    expect(screen.getByText("Series: New Series")).toBeInTheDocument();
  });

  it("shows a deleted identity's character", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn((url) => ok(String(url).startsWith("/api/system/deleted") ? DELETED : [])),
    );
    render(
      <MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
        <DataHistory />
      </MemoryRouter>,
    );

    expect(await screen.findByText("Character: Yuki")).toBeInTheDocument();
  });
});

// Recent adds and edits: one server list, eight a page, each row a link.
const CHANGES = Array.from({ length: 10 }, (_, i) => ({
  change: i === 0 ? "Edited" : "Added",
  type: i === 0 ? "Franchise" : "Studio",
  route: i === 0 ? "franchise" : "studio",
  public_id: i + 1,
  name_cn: `中文 ${i}`,
  name_en: `Name ${i}`,
  timestamp: `2026-11-${String(20 - i).padStart(2, "0")}T10:00:00Z`,
}));

describe("DataHistory - recent adds and edits", () => {
  it("lists the server's list eight a page, newest first", async () => {
    const fetchMock = vi.fn((url) =>
      ok(String(url).startsWith("/api/system/history") ? CHANGES : []),
    );
    vi.stubGlobal("fetch", fetchMock);
    render(
      <MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
        <DataHistory />
      </MemoryRouter>,
    );

    expect(await screen.findByText("Name 0")).toBeInTheDocument();
    expect(screen.getByText("Edited")).toBeInTheDocument();
    expect(screen.getByText("Name 7")).toBeInTheDocument();
    expect(screen.queryByText("Name 8")).not.toBeInTheDocument();
    expect(screen.getByText("Page 1 of 2")).toBeInTheDocument();
    // One list from the server, not every type's list read and sorted here.
    const urls = fetchMock.mock.calls.map(([url]) => String(url));
    expect(urls).toContain("/api/system/history");
    expect(urls.some((url) => url.startsWith("/api/anime"))).toBe(false);
  });
});

describe("DataHistory - deleting a record", () => {
  function renderWith(fetchMock) {
    vi.stubGlobal("fetch", fetchMock);
    render(
      <MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
        <DataHistory />
      </MemoryRouter>,
    );
  }

  const deletes = (fetchMock) =>
    fetchMock.mock.calls.filter(([, init]) => init?.method === "DELETE");

  it("asks to confirm, and deletes nothing when refused", async () => {
    const fetchMock = vi.fn((url) =>
      ok(String(url).startsWith("/api/system/deleted") ? DELETED : []),
    );
    const confirmed = vi.fn(() => false);
    vi.stubGlobal("confirm", confirmed);
    renderWith(fetchMock);

    fireEvent.click((await screen.findAllByTitle("Delete this record"))[0]);

    expect(confirmed).toHaveBeenCalledTimes(1);
    expect(deletes(fetchMock)).toHaveLength(0);
  });

  it("deletes the record once confirmed", async () => {
    const fetchMock = vi.fn((url) =>
      ok(String(url).startsWith("/api/system/deleted") ? DELETED : []),
    );
    vi.stubGlobal("confirm", () => true);
    renderWith(fetchMock);

    fireEvent.click((await screen.findAllByTitle("Delete this record"))[0]);

    await waitFor(() => expect(deletes(fetchMock)).toHaveLength(1));
  });
});
