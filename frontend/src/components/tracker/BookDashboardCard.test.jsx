// Frontend: tests for the dashboard card's arc_ch chapter stepper.
//
// arc_fin/ch_fin_in_arc are the authoritative two-stage cursor; ch_fin and
// arc_total are derived server-side from them on every write (see
// app/services/domain/book_units.py derive_book_catalog). A stepper that
// PATCHes ch_fin (or arc_fin) alone gets silently recomputed away by the
// very request that sent it. The chapter stepper must instead compute the
// next cursor with arcStep and PATCH both fields together.
import { render, screen, fireEvent } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";

import BookDashboardCard from "./BookDashboardCard";
import { ToastContext, ToastProvider } from "../../hooks/useToast";

function renderCard(book, onProgressChange = vi.fn()) {
  render(
    <MemoryRouter>
      <ToastProvider>
        <BookDashboardCard book={book} canTrack onProgressChange={onProgressChange} />
      </ToastProvider>
    </MemoryRouter>,
  );
  return onProgressChange;
}

describe("BookDashboardCard — arc_ch chapter stepper", () => {
  const units = [
    { unit_kind: "arc", position: 1, ch_count: 100 },
    { unit_kind: "arc", position: 2, ch_count: 112 },
  ];

  it("steps a chapter forward and PATCHes both arc_fin and ch_fin_in_arc together", () => {
    const book = {
      system_id: "n1",
      progress_display: "arc_ch",
      units,
      arc_fin: 1,
      ch_fin_in_arc: 101,
      arc_total: 2,
      ch_total: 212,
      ch_fin: 201,
    };
    const onProgressChange = renderCard(book);

    fireEvent.click(screen.getByLabelText("One chapter forward"));

    expect(onProgressChange).toHaveBeenCalledWith(
      "n1",
      { arc_fin: 1, ch_fin_in_arc: 102 },
      { arc_fin: 1, ch_fin_in_arc: 101 },
    );
  });

  it("rolls over into the next arc when the step crosses the arc's chapter count", () => {
    const book = {
      system_id: "n1",
      progress_display: "arc_ch",
      units,
      arc_fin: 1,
      ch_fin_in_arc: 111,
      arc_total: 2,
      ch_total: 212,
      ch_fin: 211,
    };
    const onProgressChange = renderCard(book);

    fireEvent.click(screen.getByLabelText("One chapter forward"));

    expect(onProgressChange).toHaveBeenCalledWith(
      "n1",
      { arc_fin: 2, ch_fin_in_arc: 0 },
      { arc_fin: 1, ch_fin_in_arc: 111 },
    );
  });
});

describe("BookDashboardCard — Decision G effective display mode", () => {
  const units = [
    { unit_kind: "arc", position: 1, ch_count: 100 },
    { unit_kind: "arc", position: 2, ch_count: 112 },
  ];

  it("a new 網路小說 with arc rows and no stored progress_display renders the two-stage tracker, not a volume counter", () => {
    const book = {
      system_id: "n4",
      type: "網路小說",
      progress_display: "",
      units,
      arc_fin: 0,
      ch_fin_in_arc: 0,
      arc_total: 2,
      ch_total: 212,
      ch_fin: 0,
      vol_fin: 0,
      vol_total_original: null,
    };
    renderCard(book);

    expect(screen.getByLabelText("One chapter forward")).toBeInTheDocument();
    expect(screen.queryByLabelText("One volume forward")).not.toBeInTheDocument();
  });

  it("a book stuck on the legacy `ch` display that has since grown arc rows still routes the chapter stepper through the two-stage cursor (c80c84a's fix, reachable through this branch too)", () => {
    const book = {
      system_id: "n5",
      type: "網路小說",
      progress_display: "ch",
      units,
      arc_fin: 0,
      ch_fin_in_arc: 99,
      arc_total: 2,
      ch_total: 212,
      ch_fin: 99,
    };
    const onProgressChange = renderCard(book);

    fireEvent.click(screen.getByLabelText("One chapter forward"));

    // 99 -> 100 crosses arc 1's own boundary (ch_count 100), so the step
    // rolls into arc 2 rather than sitting at 100/100.
    expect(onProgressChange).toHaveBeenCalledWith(
      "n5",
      { arc_fin: 1, ch_fin_in_arc: 0 },
      { arc_fin: 0, ch_fin_in_arc: 99 },
    );
  });
});

describe("BookDashboardCard — non-derived paths are unaffected", () => {
  it("still PATCHes ch_fin directly for a book with no arc rows", () => {
    const book = {
      system_id: "n2",
      progress_display: "ch",
      units: [],
      ch_fin: 5,
      ch_total: 300,
    };
    const onProgressChange = renderCard(book);

    fireEvent.click(screen.getByLabelText("One chapter forward"));

    expect(onProgressChange).toHaveBeenCalledWith(
      "n2",
      { ch_fin: 6 },
      { ch_fin: 5 },
    );
  });

  it("still PATCHes vol_fin directly for the volume stepper", () => {
    const book = {
      system_id: "n3",
      progress_display: "vol_original",
      units: [],
      vol_fin: 2,
      vol_total_original: 10,
    };
    const onProgressChange = renderCard(book);

    fireEvent.click(screen.getByLabelText("One volume forward"));

    expect(onProgressChange).toHaveBeenCalledWith(
      "n3",
      { vol_fin: 3 },
      { vol_fin: 2 },
    );
  });
});

describe("BookDashboardCard — the arc + chapter numbers name the arc being read", () => {
  const units = [
    { unit_kind: "arc", position: 1, ch_count: 100 },
    { unit_kind: "arc", position: 2, ch_count: 40 },
  ];
  const book = (extra) => ({
    system_id: "n6",
    progress_display: "arc_ch",
    units,
    arc_total: 2,
    ch_total: 140,
    ...extra,
  });

  it("shows the current arc, not the arcs finished", () => {
    renderCard(book({ arc_fin: 1, ch_fin_in_arc: 7 }));
    expect(screen.getByLabelText("Arc being read")).toHaveValue(2);
    expect(screen.getByLabelText("Chapters read in this arc")).toHaveValue(7);
  });

  it("shows every arc finished as the last arc, complete", () => {
    renderCard(book({ arc_fin: 2, ch_fin_in_arc: 0 }));
    expect(screen.getByLabelText("Arc being read")).toHaveValue(2);
    expect(screen.getByLabelText("Chapters read in this arc")).toHaveValue(40);
  });

  it("a typed arc starts at its beginning", () => {
    const onProgressChange = renderCard(book({ arc_fin: 0, ch_fin_in_arc: 7 }));
    fireEvent.change(screen.getByLabelText("Arc being read"), { target: { value: "2" } });
    fireEvent.blur(screen.getByLabelText("Arc being read"));
    expect(onProgressChange).toHaveBeenCalledWith(
      "n6",
      { arc_fin: 1, ch_fin_in_arc: 0 },
      { arc_fin: 0, ch_fin_in_arc: 7 },
    );
  });

  it("a typed chapter past the arc's end carries into the next arc", () => {
    const onProgressChange = renderCard(book({ arc_fin: 0, ch_fin_in_arc: 7 }));
    fireEvent.change(screen.getByLabelText("Chapters read in this arc"), {
      target: { value: "103" },
    });
    fireEvent.blur(screen.getByLabelText("Chapters read in this arc"));
    expect(onProgressChange).toHaveBeenCalledWith(
      "n6",
      { arc_fin: 1, ch_fin_in_arc: 3 },
      { arc_fin: 0, ch_fin_in_arc: 7 },
    );
  });
});

describe("BookDashboardCard — a typed count is held to the total the row displays", () => {
  function renderWithToast(book) {
    const onProgressChange = vi.fn();
    const showToast = vi.fn();
    render(
      <MemoryRouter>
        <ToastContext.Provider value={{ showToast, toasts: [] }}>
          <BookDashboardCard book={book} canTrack onProgressChange={onProgressChange} />
        </ToastContext.Provider>
      </MemoryRouter>,
    );
    return { onProgressChange, showToast };
  }

  const book = {
    system_id: "n9",
    type: "輕小說",
    progress_display: "vol_tw",
    units: [],
    vol_fin: 2,
    vol_total_tw: 12,
    vol_total_original: 20,
  };

  it("refuses volumes above the TW total, in the server's words", () => {
    const { onProgressChange, showToast } = renderWithToast(book);
    const input = screen.getByLabelText("Volumes read");
    fireEvent.change(input, { target: { value: "15" } });
    fireEvent.blur(input);
    expect(onProgressChange).not.toHaveBeenCalled();
    expect(showToast).toHaveBeenCalledWith(
      "error",
      "Volumes read (15) is above the TW volume total (12).",
    );
  });

  it("saves volumes at the TW total", () => {
    const { onProgressChange, showToast } = renderWithToast(book);
    const input = screen.getByLabelText("Volumes read");
    fireEvent.change(input, { target: { value: "12" } });
    fireEvent.blur(input);
    expect(onProgressChange).toHaveBeenCalledWith("n9", { vol_fin: 12 }, { vol_fin: 2 });
    expect(showToast).not.toHaveBeenCalled();
  });
});

// The arc count beside the arc box is the arc total when it is known, else
// the number of arc rows (arcCountShown, shared with the card and detail).
describe("BookDashboardCard — arc count", () => {
  const units = [
    { unit_kind: "arc", position: 1, ch_count: 100 },
    { unit_kind: "arc", position: 2, ch_count: 112 },
  ];
  const book = { system_id: "n1", progress_display: "arc_ch", units, arc_fin: 1, ch_fin_in_arc: 3 };

  it("shows the arc total when it is known", () => {
    renderCard({ ...book, arc_total: 5 });
    expect(screen.getByText("/5")).toBeInTheDocument();
  });

  it("shows the arc row count when the total is blank", () => {
    renderCard({ ...book, arc_total: null });
    expect(screen.getByText("/2")).toBeInTheDocument();
  });
});
