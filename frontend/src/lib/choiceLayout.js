// Frontend: positions and sizes for a game's choice graph.
//
// Pure, no DOM, and no stored positions: the layout is a function of the rows,
// so the same graph always draws the same way and the function is tested on
// its own. Layered top to bottom - a start at the top, the endings below the
// items that lead to them. It lays out one story: the main story, or one
// group, whose connections never leave it.
//
// Every ITEM is laid out the same way - a block, a choice or a condition -
// and every CONNECTION is one arrow. Only the size differs: a block is a
// rectangle (BLOCK), a choice or a condition a smaller pill (PILL).
//
// Items may rejoin and the story may loop (a hub you come back to, a question
// asked again), so the graph is not a tree and not necessarily acyclic. The
// steps:
//
//   1. ROOTS. The `start` blocks; failing those, the items nothing leads to;
//      failing those (a story that is one big loop), the first by sort_index.
//   2. BACK ARROWS. A depth-first walk from the roots marks every arrow that
//      leads back to an item still on the walk's stack. Those are the returns
//      - drawn as return arrows, and left out of ranking, which is what makes
//      the rest acyclic. Items no root reaches are walked afterwards, in
//      sort_index order, so they are still placed and their own loops are
//      still found.
//   3. BRANCHES. A story with several starts is laid out as one branch per
//      start, side by side in start order (sort_index, input order breaking
//      ties), CHOICE_BRANCH_GAP apart, all tops at y = 0. A start's branch is
//      every item its forward arrows reach without passing through another
//      start; an item several starts reach belongs to the first of them, and
//      the later start's arrow crosses over to it. Items no start reaches go
//      in one more branch of their own, at the right. A story with one start,
//      or none, is a single branch, and an item nothing reaches sits in it
//      beside the start. Every branch is ranked, ordered and placed below on
//      its own; an arrow from one branch to another takes no part in that and
//      is drawn straight from its item to the other, without waypoints.
//   4. RANKS. Over the forward arrows within a branch, an item's rank is its
//      longest path from an item nothing in the branch leads to. Longest
//      rather than shortest, so a rejoin sits below every path that rejoins
//      there rather than beside the shortest.
//   5. LANES. A forward arrow that skips ranks gets a lane: one narrow
//      virtual item (CHOICE_LANE_WIDTH) in every rank it passes, which is
//      ordered and placed like a real item. So real items sit beside the
//      arrow, never on it - the usual layered-layout (Sugiyama) waypoints.
//   6. ORDER WITHIN A RANK. An item (or a lane) under its leftmost parent, in
//      the order of that parent's connections; sort_index only breaks ties,
//      such as between items nothing leads to. A lane counts as its arrow's
//      target for the tie-break, and is the parent of the next lane or of the
//      target. So the order items were created in never crosses two arrows,
//      and an item's next items stay together under it.
//   7. PLACE. Every item has its own size (sizeOf, from its content). A rank
//      is as tall as its tallest item and the next rank starts a gap below
//      it; within a rank items and lanes sit side by side with a gap between
//      them, centred on x = 0 (the first branch; later branches are shifted
//      right), each item vertically centred in its rank. So nothing overlaps,
//      whatever the sizes. An arrow's `points` are its lane's top and bottom
//      in every rank it passes, so it runs straight down through each rank
//      and only bends in the gaps between ranks.

// --- Sizing -----------------------------------------------------------------
//
// React Flow would measure the DOM, but the layout must not, so an item's size
// is estimated from its text. The components apply the returned width and use
// the returned height as a minimum, with the same paddings and line heights as
// below, so the estimate and the drawing cannot drift far: every line of text
// is shown, and should the estimate fall short the box grows rather than
// clipping it.
//
// Text width is the character count times an average glyph width, a CJK
// character (or any other full-width one) counting double - close enough for
// the Noto Sans TC body face at these sizes. Text that wraps is counted
// WRAP_SLACK wider, for the room a line loses by breaking between words, so
// the estimate errs tall rather than letting an item reach into the next
// rank. A description or a note keeps its own line breaks; each paragraph is
// counted on its own.

/** Block (a story part): a rectangle. */
export const BLOCK = {
  MIN_WIDTH: 120,
  MAX_WIDTH: 220,
  PAD_X: 12, // px-3
  PAD_Y: 8, // py-2
  BORDER: 2, // 1px each side; a done block's ring sits outside the box
  CHAR: 6.5, // text-xs, average Latin glyph
  TITLE_LINE: 16, // text-xs leading-4
  ICON: 16, // the start or ending icon (or the note icon), with its gap
  EXCERPT_CHAR: 6, // text-[11px]
  EXCERPT_LINE: 14, // leading-[14px]
  GAP: 4, // between the title and an excerpt (mt-1)
};

/** A choice or a condition: a pill. */
export const PILL = {
  MIN_WIDTH: 72,
  MAX_WIDTH: 180,
  PAD_X: 10, // px-2.5
  PAD_Y: 4, // py-1
  BORDER: 2,
  CHAR: 6, // text-[11px]
  TITLE_LINE: 14, // leading-[14px]
  ICON: 16, // the choice or condition icon (or the note icon), with its gap
  EXCERPT_CHAR: 5.5, // text-[10px]
  EXCERPT_LINE: 13, // leading-[13px]
  GAP: 2, // mt-0.5
};

/** The done check beside a title, with its gap. */
export const DONE_CHECK = 16;

/** Room between items in a rank, and between one rank and the next. */
export const CHOICE_COLUMN_GAP = 32;
export const CHOICE_RANK_GAP = 44;
/** Room between one start's branch and the next. */
export const CHOICE_BRANCH_GAP = 3 * CHOICE_COLUMN_GAP;
/** Width of an arrow's lane through a rank it passes; the column gap sits either side. */
export const CHOICE_LANE_WIDTH = 8;

/** How much wider wrapped text is counted, for the room lost at line breaks. */
const WRAP_SLACK = 1.1;

// Full-width scripts: CJK ideographs and punctuation, kana, hangul, the
// full-width forms. Each such character is as wide as two Latin ones.
const WIDE = /[ᄀ-ᅟ⺀-꓏가-힣豈-﫿︰-﹏＀-｠￠-￦]/u;

/** Estimated width of `text` in px at `charWidth` per Latin character. */
export function textWidth(text, charWidth) {
  let units = 0;
  for (const ch of String(text || "")) units += WIDE.test(ch) ? 2 : 1;
  return units * charWidth;
}

const clamp = (v, lo, hi) => Math.min(hi, Math.max(lo, v));

/** Lines `text` takes in a column `column` px wide, each paragraph on its own. */
function lineCount(text, charWidth, column) {
  let lines = 0;
  for (const paragraph of String(text).split("\n")) {
    const width = textWidth(paragraph, charWidth);
    lines += width <= column ? 1 : Math.ceil((width * WRAP_SLACK) / column);
  }
  return lines;
}

/**
 * The drawn size of one item, `{ width, height }`, from its content alone.
 *
 * `item` is a graph item (a block, a choice or a condition), `note` the
 * viewer's own note on it (or nothing) and `done` whether the viewer marked it
 * done, which puts a check beside the title. A title-only item is compact: as wide
 * as its title within MIN_WIDTH and MAX_WIDTH, and as many lines tall as its
 * title wraps to. A shared description takes the full width and adds every
 * line it wraps to; so does the viewer's note, beside its icon.
 */
export function sizeOf(item, note, done = false) {
  const isBlock = item?.type === "block";
  const S = isBlock ? BLOCK : PILL;
  // The title is drawn as one paragraph; its whitespace collapses.
  const title = (item?.title || "").replace(/\s+/g, " ");
  const content = (item?.content || "").trim();
  const ownNote = (note || "").trim();
  // A block shows an icon only for a start or an ending; a pill always does.
  const kindIcon = !isBlock || item?.kind === "start" || item?.kind === "ending" ? S.ICON : 0;
  const icon = kindIcon + (done ? DONE_CHECK : 0);

  const chrome = 2 * S.PAD_X + S.BORDER;
  const width =
    content || ownNote
      ? S.MAX_WIDTH
      : clamp(Math.ceil(textWidth(title, S.CHAR) + icon + chrome), S.MIN_WIDTH, S.MAX_WIDTH);
  const inner = width - chrome;

  let height = 2 * S.PAD_Y + S.BORDER + lineCount(title, S.CHAR, inner - icon) * S.TITLE_LINE;
  if (content) height += S.GAP + lineCount(content, S.EXCERPT_CHAR, inner) * S.EXCERPT_LINE;
  if (ownNote) {
    height += S.GAP + lineCount(ownNote, S.EXCERPT_CHAR, inner - S.ICON) * S.EXCERPT_LINE;
  }
  return { width, height };
}

// --- Layout -----------------------------------------------------------------

const NO_MARKS = new Map();

/**
 * @param nodes one story's items
 * @param edges the connections between them
 * @param marks the viewer's marks, item id → mark (marksByNode); only a
 *   note's presence matters here, since it adds lines to the item
 * @returns {{
 *   items: Object<string, {x, y, width, height, rank, branch}>,
 *   arrows: Array<{id, from, to, isReturn, points: Array<{x, y}>}>,
 * }} positions are top-left corners; `rank` counts within the item's
 *   `branch` (0 = the first start's, or the only one); an arrow's id is its
 *   connection's, and its `points` are the waypoints between its two items -
 *   empty unless it is a forward arrow that skips ranks
 */
export function choiceLayout(nodes = [], edges = [], marks = NO_MARKS) {
  // Input order breaks every tie, so equal sort_index values stay stable.
  const order = new Map(nodes.map((n, i) => [n.id, i]));
  const bySortIndex = (a, b) =>
    (a.sort_index ?? 0) - (b.sort_index ?? 0) || order.get(a.id) - order.get(b.id);
  const sorted = [...nodes].sort(bySortIndex);
  const byId = new Map(sorted.map((n) => [n.id, n]));
  const edgeOrder = new Map(edges.map((e, i) => [e.id, i]));

  // A connection whose end the story does not hold has nothing to join.
  const arrows = edges
    .filter(
      (e) => order.has(e.from_node_id) && order.has(e.to_node_id) && e.from_node_id !== e.to_node_id,
    )
    .sort(
      (a, b) =>
        (a.sort_index ?? 0) - (b.sort_index ?? 0) || edgeOrder.get(a.id) - edgeOrder.get(b.id),
    )
    .map((e) => ({ id: e.id, from: e.from_node_id, to: e.to_node_id, sort: e.sort_index ?? 0 }));

  const size = new Map(
    sorted.map((n) => [n.id, sizeOf(n, marks.get(n.id)?.note, Boolean(marks.get(n.id)?.done))]),
  );
  const outgoing = new Map(sorted.map((n) => [n.id, []]));
  const hasIncoming = new Set();
  for (const a of arrows) {
    outgoing.get(a.from).push(a);
    hasIncoming.add(a.to);
  }

  // 1. Roots.
  const starts = sorted.filter((n) => n.type === "block" && n.kind === "start");
  let roots = starts;
  if (!roots.length) roots = sorted.filter((n) => !hasIncoming.has(n.id));
  if (!roots.length && sorted.length) roots = [sorted[0]];

  // 2. Back arrows, by an iterative DFS (a long story is a deep walk).
  const ON_STACK = 1;
  const DONE = 2;
  const state = new Map();
  const back = new Set();
  const walk = (start) => {
    if (state.has(start)) return;
    state.set(start, ON_STACK);
    const stack = [{ id: start, next: 0 }];
    while (stack.length) {
      const frame = stack[stack.length - 1];
      const out = outgoing.get(frame.id);
      if (frame.next >= out.length) {
        state.set(frame.id, DONE);
        stack.pop();
        continue;
      }
      const arrow = out[frame.next++];
      const seen = state.get(arrow.to);
      if (seen === ON_STACK) back.add(arrow.id);
      else if (!seen) {
        state.set(arrow.to, ON_STACK);
        stack.push({ id: arrow.to, next: 0 });
      }
    }
  };
  roots.forEach((n) => walk(n.id));
  sorted.forEach((n) => walk(n.id));

  // 3. Branches: each start claims what it reaches first, stopping at other
  // starts; what no start reaches is a branch of its own.
  const branchOf = new Map();
  if (starts.length > 1) {
    starts.forEach((s, i) => branchOf.set(s.id, i));
    starts.forEach((s, i) => {
      const queue = [s.id];
      for (let q = 0; q < queue.length; q++) {
        for (const a of outgoing.get(queue[q])) {
          if (back.has(a.id) || branchOf.has(a.to)) continue;
          branchOf.set(a.to, i);
          queue.push(a.to);
        }
      }
    });
    for (const n of sorted) if (!branchOf.has(n.id)) branchOf.set(n.id, starts.length);
  } else {
    for (const n of sorted) branchOf.set(n.id, 0);
  }
  // The arrows the layout is built from: forward, and within one branch.
  const ranked = arrows.filter(
    (a) => !back.has(a.id) && branchOf.get(a.from) === branchOf.get(a.to),
  );

  // 4. Ranks: longest path over the ranked arrows, in topological order. No
  // ranked arrow leaves its branch, so every branch is ranked on its own.
  const indegree = new Map(sorted.map((n) => [n.id, 0]));
  const rankedOut = new Map(sorted.map((n) => [n.id, []]));
  for (const a of ranked) {
    rankedOut.get(a.from).push(a);
    indegree.set(a.to, indegree.get(a.to) + 1);
  }
  const rank = new Map(sorted.map((n) => [n.id, 0]));
  const queue = sorted.map((n) => n.id).filter((id) => indegree.get(id) === 0);
  for (let i = 0; i < queue.length; i++) {
    const id = queue[i];
    for (const a of rankedOut.get(id)) {
      rank.set(a.to, Math.max(rank.get(a.to), rank.get(id) + 1));
      indegree.set(a.to, indegree.get(a.to) - 1);
      if (indegree.get(a.to) === 0) queue.push(a.to);
    }
  }

  // 5. Units: every item, and every lane of an arrow that skips ranks. A
  // unit's parents are what its arrows come down from: an item, or the lane
  // in the rank above.
  const unitOf = new Map();
  const layersOf = []; // branch → rank → units
  const addUnit = (branch, r, unit) => {
    const layers = (layersOf[branch] ||= []);
    (layers[r] ||= []).push(unit);
    return unit;
  };
  for (const n of sorted) {
    const { width, height } = size.get(n.id);
    const unit = {
      item: n,
      width,
      height,
      sortIndex: n.sort_index ?? 0,
      order: order.get(n.id),
      parents: [],
    };
    unitOf.set(n.id, addUnit(branchOf.get(n.id), rank.get(n.id), unit));
  }
  const lanes = new Map(); // arrow id → its lane units, top to bottom
  for (const a of ranked) {
    const branch = branchOf.get(a.from);
    const target = byId.get(a.to);
    let parent = { unit: unitOf.get(a.from), sort: a.sort };
    const lane = [];
    for (let r = rank.get(a.from) + 1; r < rank.get(a.to); r++) {
      const unit = addUnit(branch, r, {
        item: null,
        width: CHOICE_LANE_WIDTH,
        height: 0,
        sortIndex: target.sort_index ?? 0,
        order: order.get(a.to),
        parents: [parent],
      });
      lane.push(unit);
      parent = { unit, sort: 0 };
    }
    unitOf.get(a.to).parents.push(parent);
    if (lane.length) lanes.set(a.id, lane);
  }

  // 6 and 7. Order and place, branch by branch and rank by rank, so every
  // parent is placed first.
  const sortKey = (unit) => {
    // [leftmost parent's x, place among that parent's connections, sort_index, input order]
    let parent = [Infinity, 0];
    for (const p of unit.parents) {
      const k = [p.unit.cx ?? Infinity, p.sort];
      if (k[0] < parent[0] || (k[0] === parent[0] && k[1] < parent[1])) parent = k;
    }
    return [parent[0], parent[1], unit.sortIndex, unit.order];
  };
  const compare = (a, b) => {
    for (let i = 0; i < a.key.length; i++) {
      if (a.key[i] !== b.key[i]) return a.key[i] < b.key[i] ? -1 : 1;
    }
    return 0;
  };

  const placed = {};
  let right = null; // the right edge of the branches placed so far
  for (const layers of layersOf) {
    if (!layers) continue;
    const units = [];
    let top = 0;
    let minX = Infinity;
    let maxX = -Infinity;
    for (const layer of layers) {
      if (!layer?.length) continue;
      const keyed = layer.map((unit) => ({ unit, key: sortKey(unit) })).sort(compare);
      const total =
        keyed.reduce((sum, { unit }) => sum + unit.width, 0) + CHOICE_COLUMN_GAP * (keyed.length - 1);
      const height = Math.max(...keyed.map(({ unit }) => unit.height));
      let left = -total / 2;
      minX = Math.min(minX, left);
      maxX = Math.max(maxX, left + total);
      for (const { unit } of keyed) {
        unit.cx = left + unit.width / 2;
        unit.left = left;
        unit.top = top;
        unit.y = top + (height - unit.height) / 2;
        unit.bottom = top + height;
        units.push(unit);
        left += unit.width + CHOICE_COLUMN_GAP;
      }
      top += height + CHOICE_RANK_GAP;
    }
    // The first branch stays centred on x = 0; each later one starts a branch
    // gap right of the one before.
    const shift = right === null ? 0 : right + CHOICE_BRANCH_GAP - minX;
    right = maxX + shift;
    for (const unit of units) {
      unit.cx += shift;
      unit.left += shift;
      if (!unit.item) continue;
      const id = unit.item.id;
      placed[id] = {
        x: unit.left,
        y: unit.y,
        width: unit.width,
        height: unit.height,
        rank: rank.get(id),
        branch: branchOf.get(id),
      };
    }
  }

  return {
    items: placed,
    arrows: arrows.map((a) => ({
      id: a.id,
      from: a.from,
      to: a.to,
      isReturn: back.has(a.id),
      points: (lanes.get(a.id) || []).flatMap((unit) => [
        { x: unit.cx, y: unit.top },
        { x: unit.cx, y: unit.bottom },
      ]),
    })),
  };
}
