import { describe, expect, it } from "vitest";
import {
  BOOK_UNIT_KINDS_BY_TYPE,
  BOOK_VOLUME_ONLY_TYPES,
  arcCursorForChapters,
  arcCursorFromView,
  arcProgressView,
  arcStep,
  arcCountShown,
  countsChapters,
  countsVolumes,
  progressDisplayOptions,
  wholeArcStep,
  effectiveProgressDisplay,
  kindsForType,
  unitDisplayKey,
} from "./bookUnits";
import { BOOK_TYPES } from "../config/fieldOptions";

describe("unitDisplayKey", () => {
  it("uses the explicit key when there is one", () => {
    expect(unitDisplayKey("volume", 1, "第一卷")).toBe("第一卷");
  });

  it("generates a key from kind and position otherwise", () => {
    expect(unitDisplayKey("volume", 1, "")).toBe("Vol 1");
    expect(unitDisplayKey("arc", 2, null)).toBe("Arc 2");
    expect(unitDisplayKey("story", 3, "   ")).toBe("Story 3");
    expect(unitDisplayKey("chapter", 4, undefined)).toBe("Ch 4");
  });

  it("keeps a fractional position", () => {
    expect(unitDisplayKey("volume", 1.5, null)).toBe("Vol 1.5");
  });
});

describe("kindsForType", () => {
  it("maps each book type to its kinds", () => {
    expect(kindsForType("輕小說")).toEqual(["volume"]);
    expect(kindsForType("小說")).toEqual(["volume"]);
    expect(kindsForType("網路小說")).toEqual(["arc"]);
    expect(kindsForType("其他")).toEqual(["volume", "story", "chapter"]);
  });

  it("gives 短篇集 and 指南/設定集 the same kinds as 其他", () => {
    expect(kindsForType("短篇集")).toEqual(["volume", "story", "chapter"]);
    expect(kindsForType("指南/設定集")).toEqual(["volume", "story", "chapter"]);
  });

  it("knows every type in the book vocabulary", () => {
    expect(Object.keys(BOOK_UNIT_KINDS_BY_TYPE).sort()).toEqual([...BOOK_TYPES].sort());
  });

  it("falls back to volume for an unknown type", () => {
    expect(kindsForType(null)).toEqual(["volume"]);
  });
});

describe("arcStep", () => {
  const arcs = [{ ch_count: 100 }, { ch_count: 112 }];

  it("steps forward inside the current arc", () => {
    expect(arcStep(arcs, 1, 100, 1)).toEqual({ arc_fin: 1, ch_fin_in_arc: 101 });
  });

  it("rolls into the next arc when the current one completes", () => {
    expect(arcStep(arcs, 1, 111, 1)).toEqual({ arc_fin: 2, ch_fin_in_arc: 0 });
  });

  it("borrows from the previous arc when stepping back past zero", () => {
    expect(arcStep(arcs, 1, 0, -1)).toEqual({ arc_fin: 0, ch_fin_in_arc: 99 });
  });

  it("clamps at the very beginning", () => {
    expect(arcStep(arcs, 0, 0, -1)).toEqual({ arc_fin: 0, ch_fin_in_arc: 0 });
  });

  it("keeps counting past the last recorded arc", () => {
    expect(arcStep([{ ch_count: 100 }], 1, 40, 1)).toEqual({
      arc_fin: 1,
      ch_fin_in_arc: 41,
    });
  });

  // Mirrors the Python normalize_arc_progress arithmetic (app side) — see
  // task-10 ruling 2. Uses a three-arc list so a single step can cross more
  // than one boundary in each direction.
  const threeArcs = [{ ch_count: 10 }, { ch_count: 5 }, { ch_count: 20 }];

  it("crosses more than one boundary going up: rolls through the too-short arc 2 into arc 3", () => {
    // arc_fin 0 (reading arc 1), 8/10 chapters in; +9 finishes arc 1's
    // remaining 2, all of arc 2 (5), landing 2 chapters into arc 3.
    expect(arcStep(threeArcs, 0, 8, 9)).toEqual({ arc_fin: 2, ch_fin_in_arc: 2 });
  });

  it("crosses more than one boundary going down: borrows back through all of arc 2 into arc 1", () => {
    // The exact reverse of the case above.
    expect(arcStep(threeArcs, 2, 2, -9)).toEqual({ arc_fin: 0, ch_fin_in_arc: 8 });
  });

  it("clamps at zero even when the downward step would cross multiple boundaries", () => {
    expect(arcStep(threeArcs, 1, 0, -100)).toEqual({ arc_fin: 0, ch_fin_in_arc: 0 });
  });

  it("the anchor example: arc 1 has 100 chapters, arc 2 has 112", () => {
    const arcs = [{ ch_count: 100 }, { ch_count: 112 }];
    // 100 chapters into arc 1, +1 rolls into arc 2 at chapter 1.
    expect(arcStep(arcs, 0, 100, 1)).toEqual({ arc_fin: 1, ch_fin_in_arc: 1 });
    // arc 2 = 101/112, closing it (+11) lands exactly at arc 2 finished.
    expect(arcStep(arcs, 1, 101, 11)).toEqual({ arc_fin: 2, ch_fin_in_arc: 0 });
  });

  // A chapter count is a float, and a step goes to the next whole chapter
  // in its direction (lib/progressStep.js), not one chapter on.
  it("steps a fractional chapter to the next whole one", () => {
    expect(arcStep(arcs, 1, 2.5, 1)).toEqual({ arc_fin: 1, ch_fin_in_arc: 3 });
    expect(arcStep(arcs, 1, 2.5, -1)).toEqual({ arc_fin: 1, ch_fin_in_arc: 2 });
  });

  it("steps half a chapter back to the arc's start without borrowing", () => {
    expect(arcStep(arcs, 1, 0.5, -1)).toEqual({ arc_fin: 1, ch_fin_in_arc: 0 });
  });

  it("rolls into the next arc when a fractional step completes one", () => {
    expect(arcStep(threeArcs, 0, 9.5, 1)).toEqual({ arc_fin: 1, ch_fin_in_arc: 0 });
  });
});

describe("effectiveProgressDisplay", () => {
  const arcUnits = [{ unit_kind: "arc", position: 1, ch_count: 100 }];
  const volUnits = [{ unit_kind: "volume", position: 1 }];
  const storyUnits = [{ unit_kind: "story", position: 1 }];
  const chapterUnits = [{ unit_kind: "chapter", position: 1 }];

  it("網路小說 with arc rows renders arc_ch", () => {
    expect(effectiveProgressDisplay({ type: "網路小說", units: arcUnits })).toBe("arc_ch");
  });

  it("網路小說 without arc rows renders ch", () => {
    expect(effectiveProgressDisplay({ type: "網路小說", units: [] })).toBe("ch");
    expect(effectiveProgressDisplay({ type: "網路小說", units: volUnits })).toBe("ch");
  });

  it("輕小說 and 小說 render volumes", () => {
    expect(effectiveProgressDisplay({ type: "輕小說", units: [] })).toBe(
      "vol_original",
    );
    expect(effectiveProgressDisplay({ type: "小說", units: [] })).toBe(
      "vol_original",
    );
  });

  it("其他 with volume rows (or no rows) renders volumes", () => {
    expect(effectiveProgressDisplay({ type: "其他", units: volUnits })).toBe(
      "vol_original",
    );
    expect(effectiveProgressDisplay({ type: "其他", units: [] })).toBe(
      "vol_original",
    );
  });

  it.each(["短篇集", "指南/設定集"])("%s follows 其他's rule", (type) => {
    expect(effectiveProgressDisplay({ type, units: [] })).toBe("vol_original");
    expect(effectiveProgressDisplay({ type, units: storyUnits })).toBe("ch");
    expect(effectiveProgressDisplay({ type, units: chapterUnits })).toBe("ch");
  });

  it("其他 with story or chapter rows renders ch", () => {
    expect(effectiveProgressDisplay({ type: "其他", units: storyUnits })).toBe(
      "ch",
    );
    expect(effectiveProgressDisplay({ type: "其他", units: chapterUnits })).toBe(
      "ch",
    );
  });

  // Superseded rule: a stored progress_display used to win outright, whatever
  // the type. Now that the dropdown is built per type, an override the type
  // cannot render (a volume counter on 網路小說, a chapter counter on a light
  // book) would show a row that does not exist, so the type has the last
  // word. See "the override must suit the type" below.
  it("a stored progress_display wins whenever the type supports it", () => {
    expect(
      effectiveProgressDisplay({
        type: "網路小說",
        units: arcUnits,
        progress_display: "ch",
      }),
    ).toBe("ch");
    expect(
      effectiveProgressDisplay({
        type: "輕小說",
        units: [],
        progress_display: "vol_tw",
      }),
    ).toBe("vol_tw");
  });
});

describe("countsChapters", () => {
  it("is false for the volume-only types", () => {
    expect(countsChapters({ type: "輕小說" })).toBe(false);
    expect(countsChapters({ type: "小說" })).toBe(false);
  });

  it("is true for 網路小說 and 其他", () => {
    expect(countsChapters({ type: "網路小說" })).toBe(true);
    expect(countsChapters({ type: "其他" })).toBe(true);
  });

  it("is true for an unset or unrecognised type, matching the server", () => {
    expect(countsChapters({})).toBe(true);
    expect(countsChapters({ type: "Serial" })).toBe(true);
    expect(countsChapters(null)).toBe(true);
  });
});

describe("BOOK_VOLUME_ONLY_TYPES", () => {
  it("is derived from the kind map, not typed a second time", () => {
    expect([...BOOK_VOLUME_ONLY_TYPES].sort()).toEqual(["小說", "輕小說"]);
    for (const type of BOOK_VOLUME_ONLY_TYPES) {
      expect(BOOK_UNIT_KINDS_BY_TYPE[type]).toEqual(["volume"]);
    }
  });
});

describe("countsVolumes", () => {
  it("is false for 網路小說, whose volume columns are kept but never shown", () => {
    expect(countsVolumes({ type: "網路小說" })).toBe(false);
  });

  it("is true for every other type", () => {
    for (const type of ["輕小說", "小說", "其他", "Serial", undefined]) {
      expect(countsVolumes({ type })).toBe(true);
    }
    expect(countsVolumes(null)).toBe(true);
  });
});

describe("progressDisplayOptions", () => {
  const values = (book) => progressDisplayOptions(book).map((o) => o.value);
  const arcs = [{ unit_kind: "arc", position: 1, ch_count: 100 }];

  it("offers only volume counters for the volume-only types", () => {
    expect(values({ type: "輕小說", units: [] })).toEqual([
      "",
      "vol_original",
      "vol_tw",
    ]);
    expect(values({ type: "小說", units: [] })).toEqual([
      "",
      "vol_original",
      "vol_tw",
    ]);
  });

  it("offers only chapters for a 網路小說 with no arc rows yet", () => {
    expect(values({ type: "網路小說", units: [] })).toEqual(["", "ch"]);
  });

  it("adds the arc counters once a 網路小說 has arc rows", () => {
    expect(values({ type: "網路小說", units: arcs })).toEqual([
      "",
      "ch",
      "arc",
      "arc_ch",
    ]);
  });

  it("never offers a volume counter for 網路小說", () => {
    expect(values({ type: "網路小說", units: arcs })).not.toContain("vol_tw");
    expect(values({ type: "網路小說", units: arcs })).not.toContain("vol_original");
  });

  it("offers volumes and chapters for 其他 and for an unset type", () => {
    const expected = ["", "vol_original", "vol_tw", "ch"];
    expect(values({ type: "其他", units: [] })).toEqual(expected);
    expect(values({ units: [] })).toEqual(expected);
  });

  it("labels the blank option with what it derives to", () => {
    const [blank] = progressDisplayOptions({ type: "網路小說", units: [] });
    expect(blank.value).toBe("");
    expect(blank.label).toMatch(/default/i);
    expect(blank.label).toMatch(/CH/i);
  });

  it("every option carries a label", () => {
    for (const o of progressDisplayOptions({ type: "網路小說", units: arcs })) {
      expect(o.label).toBeTruthy();
    }
  });
});

describe("effectiveProgressDisplay — the override must suit the type", () => {
  it("honours an override the type supports", () => {
    expect(
      effectiveProgressDisplay({ type: "輕小說", units: [], progress_display: "vol_tw" }),
    ).toBe("vol_tw");
  });

  it("ignores a volume override on a 網路小說 and derives instead", () => {
    // Pull and Fill write this column; a 網路小說 has no volume row to show.
    expect(
      effectiveProgressDisplay({ type: "網路小說", units: [], progress_display: "vol_tw" }),
    ).toBe("ch");
  });

  it("ignores a chapter override on a volume-only type", () => {
    expect(
      effectiveProgressDisplay({ type: "輕小說", units: [], progress_display: "ch" }),
    ).toBe("vol_original");
  });

  it("ignores an arc override when the book has no arc rows", () => {
    expect(
      effectiveProgressDisplay({ type: "網路小說", units: [], progress_display: "arc_ch" }),
    ).toBe("ch");
    expect(
      effectiveProgressDisplay({ type: "網路小說", units: [], progress_display: "arc" }),
    ).toBe("ch");
  });

  it("honours an arc override once arc rows exist", () => {
    const units = [{ unit_kind: "arc", position: 1, ch_count: 100 }];
    expect(
      effectiveProgressDisplay({ type: "網路小說", units, progress_display: "arc" }),
    ).toBe("arc");
  });

  it("ignores a value nothing recognises", () => {
    expect(
      effectiveProgressDisplay({ type: "網路小說", units: [], progress_display: "nonsense" }),
    ).toBe("ch");
  });
});

describe("wholeArcStep", () => {
  const arcs = [
    { unit_kind: "arc", position: 1, ch_count: 100 },
    { unit_kind: "arc", position: 2, ch_count: 112 },
    { unit_kind: "arc", position: 3, ch_count: 90 },
  ];

  it("finishes one more arc and resets the in-arc cursor", () => {
    expect(wholeArcStep(arcs, 1, 40, 1)).toEqual({ arc_fin: 2, ch_fin_in_arc: 0 });
  });

  it("steps back a whole arc", () => {
    expect(wholeArcStep(arcs, 2, 0, -1)).toEqual({ arc_fin: 1, ch_fin_in_arc: 0 });
  });

  it("clamps at zero", () => {
    expect(wholeArcStep(arcs, 0, 0, -1)).toEqual({ arc_fin: 0, ch_fin_in_arc: 0 });
  });

  it("clamps at the last arc", () => {
    expect(wholeArcStep(arcs, 3, 0, 1)).toEqual({ arc_fin: 3, ch_fin_in_arc: 0 });
  });

  it("steps a fractional arc count to the next whole one", () => {
    expect(wholeArcStep(arcs, 1.5, 0, 1)).toEqual({ arc_fin: 2, ch_fin_in_arc: 0 });
    expect(wholeArcStep(arcs, 1.5, 0, -1)).toEqual({ arc_fin: 1, ch_fin_in_arc: 0 });
  });
});

describe("arcProgressView", () => {
  const arcs = [
    { unit_kind: "arc", position: 1, ch_count: 100 },
    { unit_kind: "arc", position: 2, ch_count: 40 },
  ];

  it("shows the arc being read, one-based, and the chapters read inside it", () => {
    expect(arcProgressView(arcs, 1, 7)).toMatchObject({ arcNumber: 2, chInArc: 7, arc: arcs[1] });
    expect(arcProgressView(arcs, 0, 0)).toMatchObject({ arcNumber: 1, chInArc: 0, arc: arcs[0] });
  });

  it("shows every recorded arc finished as the last arc, complete", () => {
    expect(arcProgressView(arcs, 2, 0)).toMatchObject({ arcNumber: 2, chInArc: 40, arc: arcs[1] });
  });

  it("shows reading past the last recorded arc as the arc after it, of unknown length", () => {
    expect(arcProgressView(arcs, 2, 5)).toMatchObject({ arcNumber: 3, chInArc: 5, arc: null });
  });
});

describe("arcCursorFromView", () => {
  const arcs = [
    { unit_kind: "arc", position: 1, ch_count: 100 },
    { unit_kind: "arc", position: 2, ch_count: 40 },
  ];

  it("turns a typed arc and chapter back into the stored cursor", () => {
    expect(arcCursorFromView(arcs, 2, 7)).toEqual({ arc_fin: 1, ch_fin_in_arc: 7 });
    expect(arcCursorFromView(arcs, 1, 0)).toEqual({ arc_fin: 0, ch_fin_in_arc: 0 });
  });

  it("carries chapters past the arc's end into the next arc, as the stepper does", () => {
    expect(arcCursorFromView(arcs, 1, 105)).toEqual({ arc_fin: 1, ch_fin_in_arc: 5 });
  });

  it("reads the complete last arc as every arc finished, round-tripping the view", () => {
    expect(arcCursorFromView(arcs, 2, 40)).toEqual({ arc_fin: 2, ch_fin_in_arc: 0 });
  });

  it("clamps the arc to the first, and to one past the last", () => {
    expect(arcCursorFromView(arcs, 0, 3)).toEqual({ arc_fin: 0, ch_fin_in_arc: 3 });
    expect(arcCursorFromView(arcs, 9, 3)).toEqual({ arc_fin: 2, ch_fin_in_arc: 3 });
  });
});

describe("arcCursorForChapters", () => {
  const arcs = [
    { unit_kind: "arc", position: 1, ch_count: 100 },
    { unit_kind: "arc", position: 2, ch_count: 40 },
  ];

  it("folds a total chapter count into the arcs", () => {
    expect(arcCursorForChapters(arcs, 0)).toEqual({ arc_fin: 0, ch_fin_in_arc: 0 });
    expect(arcCursorForChapters(arcs, 120)).toEqual({ arc_fin: 1, ch_fin_in_arc: 20 });
    expect(arcCursorForChapters(arcs, 145)).toEqual({ arc_fin: 2, ch_fin_in_arc: 5 });
  });

  it("stops folding at an arc of unknown length", () => {
    const open = [{ unit_kind: "arc", position: 1, ch_count: null }, arcs[1]];
    expect(arcCursorForChapters(open, 120)).toEqual({ arc_fin: 0, ch_fin_in_arc: 120 });
  });
});

describe("arcCountShown", () => {
  const units = [
    { unit_kind: "arc", position: 1 },
    { unit_kind: "arc", position: 2 },
    { unit_kind: "volume", position: 1 },
  ];

  it("is the arc total when it is known", () => {
    expect(arcCountShown({ arc_total: 7, units })).toBe(7);
  });

  it("is the number of arc rows when the total is blank", () => {
    expect(arcCountShown({ arc_total: null, units })).toBe(2);
    expect(arcCountShown({ units })).toBe(2);
  });

  it("is 0 for a book with neither", () => {
    expect(arcCountShown({ units: [] })).toBe(0);
  });
});
