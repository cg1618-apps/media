// Frontend: the choice graph's layered layout and its item sizes.
//
// Every item - a block, a choice or a condition - is laid out the same way,
// and every connection is one arrow. The shapes the owner's graphs take: a
// block with choices under it, choices that rejoin, a loop back up the story,
// an item nothing connects to, and a story that is all loop. Then the order
// within a rank, sizing, and that nothing ever overlaps.
import { describe, expect, it } from "vitest";

import {
  BLOCK,
  CHOICE_COLUMN_GAP,
  CHOICE_RANK_GAP,
  PILL,
  choiceLayout,
  sizeOf,
  textWidth,
} from "./choiceLayout";

const block = (id, kind = "part", sort_index = 0, content = null) => ({
  id,
  type: "block",
  kind,
  title: id,
  content,
  sort_index,
});
const pill = (id, type = "choice", sort_index = 0, content = null) => ({
  id,
  type,
  kind: null,
  title: id,
  content,
  sort_index,
});
const conn = (id, from, to, sort_index = 0) => ({
  id,
  from_node_id: from,
  to_node_id: to,
  sort_index,
});

const ranksOf = (layout) =>
  Object.fromEntries(Object.entries(layout.items).map(([id, p]) => [id, p.rank]));
const returns = (layout) => layout.arrows.filter((a) => a.isReturn).map((a) => a.id);
const centre = (p) => p.x + p.width / 2;

const overlaps = (a, b) =>
  a.x < b.x + b.width && b.x < a.x + a.width && a.y < b.y + b.height && b.y < a.y + a.height;
function expectNoOverlap(layout) {
  const all = Object.values(layout.items);
  for (let i = 0; i < all.length; i++) {
    for (let j = i + 1; j < all.length; j++) expect(overlaps(all[i], all[j])).toBe(false);
  }
}

describe("choiceLayout", () => {
  it("hangs an item's next items under it, in the order of its connections", () => {
    const nodes = [block("s", "start"), pill("a"), pill("b", "condition")];
    // Input order disagrees with the connections' order on purpose.
    const edges = [conn("toA", "s", "a", 1), conn("toB", "s", "b", 0)];
    const layout = choiceLayout(nodes, edges);

    expect(ranksOf(layout)).toEqual({ s: 0, a: 1, b: 1 });
    expect(layout.items.b.x).toBeLessThan(layout.items.a.x);
    // A rank starts below the tallest item of the one above it.
    const s = layout.items.s;
    expect(layout.items.a.y).toBeGreaterThanOrEqual(s.y + s.height + CHOICE_RANK_GAP);
    // A lone item in its rank is centred, and items in a rank are a gap apart.
    expect(centre(s)).toBe(0);
    const { a, b } = layout.items;
    expect(a.x).toBe(b.x + b.width + CHOICE_COLUMN_GAP);
    expect(layout.arrows).toEqual([
      { id: "toB", from: "s", to: "b", isReturn: false },
      { id: "toA", from: "s", to: "a", isReturn: false },
    ]);
  });

  it("joins every type to every type: a block, a choice and a condition in one chain", () => {
    const nodes = [block("s", "start"), pill("c"), pill("k", "condition"), block("e", "ending")];
    const edges = [conn("1", "s", "c"), conn("2", "c", "k"), conn("3", "k", "e")];
    const layout = choiceLayout(nodes, edges);
    expect(ranksOf(layout)).toEqual({ s: 0, c: 1, k: 2, e: 3 });
    expect(returns(layout)).toEqual([]);
  });

  describe("roots", () => {
    it("roots the story at its start blocks, even one something leads back to", () => {
      // `s` is led back to by `m`, but it is the start: the arrow up is the return.
      const nodes = [block("m", "part", 0), block("s", "start", 1)];
      const layout = choiceLayout(nodes, [conn("down", "s", "m"), conn("up", "m", "s")]);
      expect(ranksOf(layout)).toEqual({ s: 0, m: 1 });
      expect(returns(layout)).toEqual(["up"]);
    });

    it("without a start, roots it at the items nothing leads to", () => {
      const nodes = [block("b", "part", 0), pill("a", "choice", 1)];
      const layout = choiceLayout(nodes, [conn("ab", "a", "b")]);
      expect(ranksOf(layout)).toEqual({ a: 0, b: 1 });
    });

    it("roots a story that is all loop at its first item by sort_index", () => {
      const nodes = [block("a", "part", 1), pill("b", "choice", 0)];
      const layout = choiceLayout(nodes, [conn("ab", "a", "b"), conn("ba", "b", "a")]);
      expect(ranksOf(layout)).toEqual({ b: 0, a: 1 });
      expect(returns(layout)).toEqual(["ab"]);
    });
  });

  describe("back arrows", () => {
    it("draws a connection back to an item on the way down as a return", () => {
      // A hub asks a question; one answer goes back to the hub.
      const nodes = [block("s", "start"), block("hub"), pill("again"), block("e", "ending")];
      const edges = [
        conn("in", "s", "hub"),
        conn("ask", "hub", "again"),
        conn("back", "again", "hub"),
        conn("out", "hub", "e", 1),
      ];
      const layout = choiceLayout(nodes, edges);
      expect(returns(layout)).toEqual(["back"]);
      // The return is left out of ranking: the hub does not sink below its answer.
      expect(ranksOf(layout)).toEqual({ s: 0, hub: 1, again: 2, e: 2 });
    });

    it("finds the loops of items no root reaches too", () => {
      const nodes = [block("s", "start", 0), block("x", "part", 1), pill("y", "choice", 2)];
      const layout = choiceLayout(nodes, [conn("xy", "x", "y"), conn("yx", "y", "x")]);
      expect(returns(layout)).toEqual(["yx"]);
      expect(ranksOf(layout)).toEqual({ s: 0, x: 0, y: 1 });
      expectNoOverlap(layout);
    });
  });

  it("puts an item several paths rejoin below the longest of them", () => {
    // s -> x -> m -> y -> j, and s -> short -> j.
    const nodes = [
      block("s", "start"),
      pill("x"),
      block("m"),
      pill("y"),
      pill("short"),
      block("j", "ending"),
    ];
    const edges = [
      conn("1", "s", "x", 0),
      conn("2", "s", "short", 1),
      conn("3", "x", "m"),
      conn("4", "m", "y"),
      conn("5", "y", "j"),
      conn("6", "short", "j"),
    ];
    const layout = choiceLayout(nodes, edges);
    expect(ranksOf(layout)).toEqual({ s: 0, x: 1, short: 1, m: 2, y: 3, j: 4 });
    expect(returns(layout)).toEqual([]);
  });

  describe("order within a rank", () => {
    it("keeps a right-hand item's child on the right, even when it was created first", () => {
      // s leads to L (left) and R (right). R's child `rc` was created before
      // L's child `lc` - a lower sort_index and earlier in the input - yet
      // `lc` must sit under L, left of `rc`, or the two arrows would cross.
      const nodes = [
        block("s", "start", 0),
        pill("L", "choice", 1),
        pill("R", "choice", 2),
        block("rc", "part", 3),
        block("lc", "part", 9),
      ];
      const edges = [
        conn("sL", "s", "L", 0),
        conn("sR", "s", "R", 1),
        conn("Rrc", "R", "rc"),
        conn("Llc", "L", "lc"),
      ];
      const layout = choiceLayout(nodes, edges);
      const { L, R, lc, rc } = layout.items;
      expect(L.x).toBeLessThan(R.x);
      expect(lc.x).toBeLessThan(rc.x);
    });

    it("follows an item's leftmost parent when it has several", () => {
      // `j` is led to from L (left) and R (right); `rOnly` only from R. With
      // its leftmost parent left of R, `j` sits left of `rOnly`, whatever
      // their sort_index says.
      const nodes = [
        block("s", "start", 0),
        pill("L", "choice", 1),
        pill("R", "choice", 2),
        block("rOnly", "part", 3),
        block("j", "part", 9),
      ];
      const edges = [
        conn("sL", "s", "L", 0),
        conn("sR", "s", "R", 1),
        conn("Rr", "R", "rOnly", 0),
        conn("Rj", "R", "j", 1),
        conn("Lj", "L", "j", 0),
      ];
      const layout = choiceLayout(nodes, edges);
      expect(layout.items.j.x).toBeLessThan(layout.items.rOnly.x);
    });

    it("breaks a tie between items nothing leads to by sort_index", () => {
      const nodes = [block("b", "part", 2), block("a", "part", 1), block("c", "part", 3)];
      const layout = choiceLayout(nodes, []);
      const xs = ["a", "b", "c"].map((id) => layout.items[id].x);
      expect(xs).toEqual([...xs].sort((p, q) => p - q));
    });
  });

  it("still places an item nothing connects to, beside the start", () => {
    const nodes = [block("s", "start"), block("c"), block("lonely", "ending")];
    const layout = choiceLayout(nodes, [conn("l", "s", "c")]);
    expect(Object.keys(layout.items).sort()).toEqual(["c", "lonely", "s"]);
    expect(layout.items.lonely.rank).toBe(0);
    expectNoOverlap(layout);
  });

  it("ignores a connection to or from an item the story does not hold, and a self-loop", () => {
    const layout = choiceLayout(
      [block("s", "start"), pill("c")],
      [conn("orphan", "gone", "s"), conn("away", "s", "gone"), conn("self", "c", "c"), conn("ok", "s", "c")],
    );
    expect(layout.arrows.map((a) => a.id)).toEqual(["ok"]);
    expect(ranksOf(layout)).toEqual({ s: 0, c: 1 });
  });

  it("returns an empty layout for an empty story", () => {
    expect(choiceLayout([], [])).toEqual({ items: {}, arrows: [] });
  });

  it("never overlaps, with items of mixed types and sizes across many ranks", () => {
    const long = "A long description of what happens in this part of the story. ".repeat(3);
    const nodes = [
      block("s", "start", 0, long),
      pill("c1", "choice", 1),
      pill("c2", "choice", 2, long),
      pill("k", "condition", 3),
      block("p1", "part", 4),
      block("p2", "part", 5, long),
      block("p3", "part", 6),
      block("e1", "ending", 7, long),
      block("e2", "ending", 8),
    ];
    const edges = [
      conn("1", "s", "c1", 0),
      conn("2", "s", "c2", 1),
      conn("3", "s", "k", 2),
      conn("4", "c1", "p1"),
      conn("5", "c2", "p2"),
      conn("6", "p1", "e1", 0),
      conn("7", "p1", "p3", 1),
      conn("8", "p2", "p3"),
      conn("9", "p3", "e2"),
      conn("10", "p2", "e1", 1),
    ];
    const layout = choiceLayout(nodes, edges);
    expectNoOverlap(layout);
    // Ranks never interleave: every item of a later rank is below every item of
    // an earlier one.
    const all = Object.values(layout.items);
    for (const a of all) {
      for (const b of all) {
        if (a.rank < b.rank) expect(a.y + a.height).toBeLessThan(b.y);
      }
    }
  });

  it("gives an item with the viewer's note an extra line", () => {
    const nodes = [block("s", "start"), pill("c")];
    const plain = choiceLayout(nodes, []).items;
    const marks = new Map([
      ["s", { note: "remember" }],
      ["c", { note: "risky" }],
    ]);
    const noted = choiceLayout(nodes, [], marks).items;
    expect(noted.s.height).toBe(plain.s.height + BLOCK.GAP + BLOCK.EXCERPT_LINE);
    expect(noted.c.height).toBe(plain.c.height + PILL.GAP + PILL.EXCERPT_LINE);
  });
});

describe("sizeOf", () => {
  const b = (title, content = null, kind = "part") => ({ type: "block", kind, title, content });
  const p = (title, content = null, type = "choice") => ({ type, kind: null, title, content });

  it("counts a CJK character as two Latin ones", () => {
    expect(textWidth("ab", 10)).toBe(20);
    expect(textWidth("分歧", 10)).toBe(40);
    expect(textWidth("", 10)).toBe(0);
  });

  it("keeps a title-only block compact: one line, as wide as its title within the clamp", () => {
    const short = sizeOf(b("Go"));
    expect(short.width).toBe(BLOCK.MIN_WIDTH);
    expect(short.height).toBe(2 * BLOCK.PAD_Y + BLOCK.BORDER + BLOCK.TITLE_LINE);

    const medium = sizeOf(b("The bridge over the river"));
    expect(medium.width).toBeGreaterThan(BLOCK.MIN_WIDTH);
    expect(medium.width).toBeLessThan(BLOCK.MAX_WIDTH);
    expect(medium.height).toBe(short.height);

    // A long title stops at the widest block and wraps to two lines, no more.
    const long = sizeOf(b("x".repeat(200)));
    expect(long.width).toBe(BLOCK.MAX_WIDTH);
    expect(long.height).toBe(short.height + BLOCK.TITLE_LINE);
  });

  it("makes a CJK title wider than a Latin one of the same length", () => {
    expect(sizeOf(b("分歧點分歧點分歧點")).width).toBeGreaterThan(sizeOf(b("abcdefghi")).width);
  });

  it("leaves room for a start or ending icon, and none for a part", () => {
    const part = sizeOf(b("The bridge at midnight", null, "part")).width;
    expect(sizeOf(b("The bridge at midnight", null, "ending")).width).toBe(part + BLOCK.ICON);
    expect(sizeOf(b("The bridge at midnight", null, "start")).width).toBe(part + BLOCK.ICON);
  });

  it("makes a block with a description larger than a title-only one", () => {
    const plain = sizeOf(b("The bridge"));
    const described = sizeOf(b("The bridge", "The troll asks for a toll."));
    expect(described.width).toBe(BLOCK.MAX_WIDTH);
    expect(described.height).toBe(plain.height + BLOCK.GAP + BLOCK.EXCERPT_LINE);
    // The excerpt is clamped to two lines however long the description is.
    const essay = sizeOf(b("The bridge", "word ".repeat(500)));
    expect(essay.height).toBe(plain.height + BLOCK.GAP + 2 * BLOCK.EXCERPT_LINE);
  });

  it("sizes a choice or a condition as a pill, smaller than a block", () => {
    const plain = sizeOf(p("Cross it"));
    expect(plain.height).toBe(2 * PILL.PAD_Y + PILL.BORDER + PILL.TITLE_LINE);
    expect(plain.height).toBeLessThan(sizeOf(b("Cross it")).height);
    expect(sizeOf(p("Go")).width).toBe(PILL.MIN_WIDTH);
    expect(sizeOf(p("Go")).width).toBeLessThan(sizeOf(b("Go")).width);
    // A condition is the same pill.
    expect(sizeOf(p("Cross it", null, "condition"))).toEqual(plain);

    const described = sizeOf(p("Cross it", "Pay the troll"));
    expect(described.width).toBe(PILL.MAX_WIDTH);
    expect(described.height).toBe(plain.height + PILL.GAP + PILL.EXCERPT_LINE);
  });

  it("always leaves a pill room for its icon", () => {
    const title = "Cross the river";
    expect(sizeOf(p(title)).width).toBe(
      Math.ceil(textWidth(title, PILL.CHAR) + PILL.ICON + 2 * PILL.PAD_X + PILL.BORDER),
    );
  });
});
