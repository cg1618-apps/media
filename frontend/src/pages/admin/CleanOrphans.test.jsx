import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import CleanOrphansModal, { CleanOrphansReport } from "./CleanOrphans";

const showToast = vi.fn();
vi.mock("../../hooks/useToast", () => ({ useToast: () => ({ showToast }) }));

/**
 * The review screen's job is to be honest about what disappears. These tests
 * pin the three claims that make it honest: nothing is selected for you,
 * select-all will not sweep up rows you made since the last backup, and a
 * quote is shown as surviving rather than as deleted.
 */

const report = {
  last_backup_at: "2026-09-10T10:00:00",
  totals: { candidates: 2, list_rows: 1 },
  anomalies: [],
  tabs: {
    Media: [
      {
        tab: "Media",
        system_id: "a",
        public_id: 12,
        label: "Anime",
        display_name: "Old Show",
        created_at: "2026-09-01T00:00:00",
        updated_at: "2026-09-01T00:00:00",
        children: 0,
        blast_radius: {
          deleted: { credits: 7, list_rows: 1 },
          detached: { quotes: 2 },
        },
      },
      {
        tab: "Media",
        system_id: "b",
        public_id: 13,
        label: "Anime",
        display_name: "Added Today",
        created_at: "2026-09-11T09:00:00",
        updated_at: "2026-09-11T09:00:00",
        children: 0,
        blast_radius: { deleted: {}, detached: {} },
      },
    ],
    Collection: [],
  },
};

function renderReport(overrides = {}) {
  return render(
    <CleanOrphansReport report={{ ...report, ...overrides }} onApply={() => {}} />,
  );
}

// Delete asks to confirm, with the count; a test answers yes unless it says
// otherwise.
let confirmed;
beforeEach(() => {
  confirmed = vi.fn(() => true);
  vi.stubGlobal("confirm", confirmed);
});
afterEach(() => vi.unstubAllGlobals());

describe("CleanOrphansReport", () => {
  it("starts with nothing selected", () => {
    renderReport();
    const boxes = screen.getAllByRole("checkbox");
    expect(boxes.length).toBeGreaterThan(0);
    boxes.forEach((box) => expect(box.checked).toBe(false));
  });

  it("select-all skips rows created after the last backup", () => {
    renderReport();
    fireEvent.click(screen.getByTestId("select-all-Media"));
    expect(screen.getByTestId("row-a").checked).toBe(true);
    expect(screen.getByTestId("row-b").checked).toBe(false);
  });

  it("marks a row newer than the last backup", () => {
    renderReport();
    expect(screen.getByTestId("newer-b")).toBeTruthy();
    expect(screen.queryByTestId("newer-a")).toBeNull();
  });

  it("still lets a newer row be ticked by hand", () => {
    renderReport();
    fireEvent.click(screen.getByTestId("row-b"));
    expect(screen.getByTestId("row-b").checked).toBe(true);
  });

  it("shows deleted and detached counts as different things", () => {
    renderReport();
    const summary = screen.getByTestId("blast-a").textContent;
    expect(summary).toMatch(/7/);
    expect(summary).toMatch(/delete/i);
    expect(summary).toMatch(/2/);
    expect(summary).toMatch(/detach|survive|keep/i);
  });

  it("calls back with exactly the ticked ids", () => {
    let sent = null;
    render(
      <CleanOrphansReport report={report} onApply={(items) => (sent = items)} />,
    );
    fireEvent.click(screen.getByTestId("row-a"));
    fireEvent.click(screen.getByTestId("apply"));
    expect(sent).toEqual([{ tab: "Media", system_id: "a" }]);
  });

  it("asks to confirm with the count before it applies", () => {
    const onApply = vi.fn();
    render(<CleanOrphansReport report={report} onApply={onApply} />);
    fireEvent.click(screen.getByTestId("row-a"));
    fireEvent.click(screen.getByTestId("row-b"));
    confirmed.mockReturnValue(false);

    fireEvent.click(screen.getByTestId("apply"));

    expect(confirmed).toHaveBeenCalledWith(expect.stringMatching(/^Delete 2 selected rows\?/));
    expect(onApply).not.toHaveBeenCalled();

    confirmed.mockReturnValue(true);
    fireEvent.click(screen.getByTestId("apply"));
    expect(onApply).toHaveBeenCalledTimes(1);
  });

  it("will not apply when nothing is ticked", () => {
    let called = false;
    render(
      <CleanOrphansReport report={report} onApply={() => (called = true)} />,
    );
    fireEvent.click(screen.getByTestId("apply"));
    expect(called).toBe(false);
  });

  it("says so plainly when there has never been a successful backup", () => {
    renderReport({ last_backup_at: null });
    expect(screen.getByTestId("backup-stamp").textContent).toMatch(/never|no /i);
  });

  it("treats every row as new when there is no backup to compare against", () => {
    renderReport({ last_backup_at: null });
    fireEvent.click(screen.getByTestId("select-all-Media"));
    expect(screen.getByTestId("row-a").checked).toBe(false);
    expect(screen.getByTestId("row-b").checked).toBe(false);
  });

  it("surfaces anomalies rather than hiding them", () => {
    renderReport({ anomalies: ["Anime: 3 detail row(s) have no media parent."] });
    expect(screen.getByTestId("anomalies").textContent).toMatch(/no media parent/);
  });
});

describe("CleanOrphansReport counts", () => {
  it("names every cascade the scan counts, the cover file included", () => {
    renderReport({
      tabs: {
        Media: [
          {
            ...report.tabs.Media[0],
            blast_radius: {
              deleted: {
                relations: 2,
                order_steps: 3,
                plan_rows: 1,
                game_copies: 1,
                book_units: 4,
                ratings: 5,
                cover_file: 1,
              },
              detached: {},
            },
          },
        ],
      },
    });
    const summary = screen.getByTestId("blast-a").textContent;
    expect(summary).toMatch(/2 relations/);
    expect(summary).toMatch(/3 order steps/);
    expect(summary).toMatch(/1 plan rows/);
    expect(summary).toMatch(/1 game copies/);
    expect(summary).toMatch(/4 book units/);
    expect(summary).toMatch(/5 book unit ratings/);
    expect(summary).toMatch(/1 cover file/);
  });
});

function jsonResponse(body, ok = true) {
  return Promise.resolve({
    ok,
    status: ok ? 200 : 503,
    json: () => Promise.resolve(body),
  });
}

function renderModal(props) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <CleanOrphansModal onClose={() => {}} {...props} />
    </QueryClientProvider>,
  );
}

describe("CleanOrphansModal", () => {
  afterEach(() => {
    showToast.mockReset();
  });

  it("scans on open and shows the report", async () => {
    const fetchMock = vi.fn(() => jsonResponse(report));
    vi.stubGlobal("fetch", fetchMock);
    renderModal();

    expect(await screen.findByTestId("row-a")).toBeTruthy();
    expect(fetchMock).toHaveBeenCalledWith(
      "/api/data-control/clean/scan",
      expect.anything(),
    );
  });

  it("shows an aborted scan's message and lists nothing", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(() =>
        jsonResponse({ detail: "Could not read the 'Movies' tab." }, false),
      ),
    );
    renderModal();

    expect((await screen.findByTestId("clean-error")).textContent).toMatch(
      /Movies/,
    );
    expect(screen.queryByTestId("apply")).toBeNull();
  });

  it("deletes the ticked rows, reports back, and scans again", async () => {
    const after = { ...report, tabs: { Media: [report.tabs.Media[1]] } };
    const fetchMock = vi
      .fn()
      .mockImplementationOnce(() => jsonResponse(report))
      .mockImplementationOnce(() =>
        jsonResponse({ deleted: 1, per_tab: { Media: 1 }, skipped: [] }),
      )
      .mockImplementationOnce(() => jsonResponse(after));
    vi.stubGlobal("fetch", fetchMock);
    const onApplied = vi.fn();
    renderModal({ onApplied });

    fireEvent.click(await screen.findByTestId("row-a"));
    fireEvent.click(screen.getByTestId("apply"));

    await waitFor(() => expect(screen.queryByTestId("row-a")).toBeNull());
    expect(fetchMock).toHaveBeenCalledTimes(3);
    expect(JSON.parse(fetchMock.mock.calls[1][1].body)).toEqual({
      items: [{ tab: "Media", system_id: "a" }],
    });
    expect(onApplied).toHaveBeenCalledWith(
      expect.objectContaining({ deleted: 1 }),
    );
    expect(screen.getByTestId("row-b").checked).toBe(false);
  });

  it("lists each row the re-scan spared, with why", async () => {
    const fetchMock = vi
      .fn()
      .mockImplementationOnce(() => jsonResponse(report))
      .mockImplementationOnce(() =>
        jsonResponse({
          deleted: 0,
          per_tab: {},
          skipped: [{ tab: "Media", system_id: "a", reason: "already gone" }],
        }),
      )
      .mockImplementationOnce(() => jsonResponse({ ...report, tabs: { Media: [] } }));
    vi.stubGlobal("fetch", fetchMock);
    vi.stubGlobal("confirm", () => true);
    renderModal();

    fireEvent.click(await screen.findByTestId("row-a"));
    fireEvent.click(screen.getByTestId("apply"));

    const spared = await screen.findByTestId("spared");
    expect(spared.textContent).toMatch(/1 row not deleted/);
    expect(spared.textContent).toMatch(/Old Show · Media: already gone/);
  });

  it("closes from either Close button", async () => {
    vi.stubGlobal("fetch", vi.fn(() => jsonResponse(report)));
    const onClose = vi.fn();
    renderModal({ onClose });
    await screen.findByTestId("row-a");

    screen
      .getAllByRole("button", { name: "Close" })
      .forEach((button) => fireEvent.click(button));
    expect(onClose).toHaveBeenCalledTimes(2);
  });

  it("is a yellow toast, deleting nothing, while a Pull or a Backup runs", async () => {
    const busy = "A pull is running. Run this once it has finished.";
    const fetchMock = vi.fn((url) =>
      url === "/api/data-control/clean/apply"
        ? Promise.resolve({ ok: false, status: 409, json: () => Promise.resolve({ detail: busy }) })
        : jsonResponse(report),
    );
    vi.stubGlobal("fetch", fetchMock);
    const onApplied = vi.fn();
    renderModal({ onApplied });

    fireEvent.click(await screen.findByTestId("row-a"));
    fireEvent.click(screen.getByTestId("apply"));

    await waitFor(() => expect(showToast).toHaveBeenCalledWith("warning", busy));
    expect(screen.queryByTestId("clean-error")).toBeNull();
    expect(onApplied).not.toHaveBeenCalled();
    // Refused: no re-scan, the list stays as it was.
    expect(fetchMock.mock.calls.filter(([url]) => url.includes("clean/scan"))).toHaveLength(1);
    expect(screen.getByTestId("row-a")).toBeTruthy();
  });
});
