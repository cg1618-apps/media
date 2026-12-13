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
//   3. RANKS. Over what is left, an item's rank is its longest path from an
//      item nothing leads to. Longest rather than shortest, so a rejoin sits
//      below every path that rejoins there rather than beside the shortest.
//   4. ORDER WITHIN A RANK. An item under its leftmost parent, in the order
//      of that parent's connections; sort_index only breaks ties, such as
//      between items nothing leads to. So the order items were created in
//      never crosses two arrows, and an item's next items stay together
//      under it.
//   5. PLACE. Every item has its own size (sizeOf, from its content). A rank
//      is as tall as its tallest item and the next rank starts a gap below
//      it; within a rank items sit side by side with a gap between them,
//      centred on x = 0, each vertically centred in its rank. So nothing
//      overlaps, whatever the sizes.

// --- Sizing -----------------------------------------------------------------
//
// React Flow would measure the DOM, but the layout must not, so an item's size
// is estimated from its text. The components apply the returned width and
// height inline and use the same paddings and line heights as below, so the
// estimate and the drawing cannot drift far: when the estimate is short, the
// text is clamped rather than spilling out.
//
// Text width is the character count times an average glyph width, a CJK
// character (or any other full-width one) counting double - close enough for
// the Noto Sans TC body face at these sizes.

/** Block (a story part): a rectangle. */
export const BLOCK = {
  MIN_WIDTH: 120,
  MAX_WIDTH: 220,
  PAD_X: 12, // px-3
  PAD_Y: 8, // py-2
  BORDER: 2, // 1px each side; a done block's ring sits outside the box
  CHAR: 6.5, // text-xs, average Latin glyph
  TITLE_LINE: 16, // text-xs leading-4
  TITLE_LINES: 2, // line-clamp-2
  ICON: 16, // the start or ending icon, with its gap
  EXCERPT_CHAR: 6, // text-[11px]
  EXCERPT_LINE: 14, // leading-[14px]
  EXCERPT_LINES: 2, // the shared description, line-clamp-2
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
  TITLE_LINES: 2,
  ICON: 16, // the choice or condition icon, with its gap
  EXCERPT_CHAR: 5.5, // text-[10px]
  EXCERPT_LINE: 13, // leading-[13px]
  EXCERPT_LINES: 2,
  GAP: 2, // mt-0.5
};

/** Room between items in a rank, and between one rank and the next. */
export const CHOICE_COLUMN_GAP = 32;
export const CHOICE_RANK_GAP = 44;

// Full-width scripts: CJK ideographs and punctuation, kana, hangul, the
// full-width forms. Each such character is as wide as two Latin ones.
const WIDE = /[ᄀ-ᅟ⺀-꓏가-힣豈-﫿︰-﹏＀-｠￠-￦]/u;

/** Estimated width of `text` in px at `charWidth` per Latin character. */
export function textWidth(text, charWidth) {
  let units = 0;
  for (const ch of String(text || "")) units += WIDE.test(ch) ? 2 : 1;
  return units * charWidth;
}

const clamp = (v, lo, hi) => Math.min(hi, Math.max(lo, v));

/** Lines `width` px of text takes in a column `inner` px wide, at most `max`. */
const lineCount = (width, inner, max) => clamp(Math.ceil(width / inner), 1, max);

/**
 * The drawn size of one item, `{ width, height }`, from its content alone.
 *
 * `item` is a graph item (a block, a choice or a condition) and `note` the
 * viewer's own note on it (or nothing). A title-only item is compact: as wide
 * as its title within the clamp, one or two lines tall. A shared description
 * takes the full width and adds a clamped excerpt; the viewer's note takes the
 * full width and adds one line.
 */
export function sizeOf(item, note) {
  const isBlock = item?.type === "block";
  const S = isBlock ? BLOCK : PILL;
  const title = item?.title || "";
  const content = (item?.content || "").trim();
  const ownNote = (note || "").trim();
  // A block shows an icon only for a start or an ending; a pill always does.
  const icon = !isBlock || item?.kind === "start" || item?.kind === "ending" ? S.ICON : 0;
  const titleWidth = textWidth(title, S.CHAR) + icon;

  const chrome = 2 * S.PAD_X + S.BORDER;
  const width =
    content || ownNote
      ? S.MAX_WIDTH
      : clamp(Math.ceil(titleWidth + chrome), S.MIN_WIDTH, S.MAX_WIDTH);
  const inner = width - chrome;

  let height = 2 * S.PAD_Y + S.BORDER + lineCount(titleWidth, inner, S.TITLE_LINES) * S.TITLE_LINE;
  if (content) {
    height +=
      S.GAP + lineCount(textWidth(content, S.EXCERPT_CHAR), inner, S.EXCERPT_LINES) * S.EXCERPT_LINE;
  }
  if (ownNote) height += S.GAP + S.EXCERPT_LINE;
  return { width, height };
}

// --- Layout -----------------------------------------------------------------

const NO_MARKS = new Map();

/**
 * @param nodes one story's items
 * @param edges the connections between them
 * @param marks the viewer's marks, item id → mark (marksByNode); only a
 *   note's presence matters here, since it adds a line to the item
 * @returns {{
 *   items: Object<string, {x, y, width, height, rank}>,
 *   arrows: Array<{id, from, to, isReturn}>,
 * }} positions are top-left corners; an arrow's id is its connection's
 */
export function choiceLayout(nodes = [], edges = [], marks = NO_MARKS) {
  // Input order breaks every tie, so equal sort_index values stay stable.
  const order = new Map(nodes.map((n, i) => [n.id, i]));
  const bySortIndex = (a, b) =>
    (a.sort_index ?? 0) - (b.sort_index ?? 0) || order.get(a.id) - order.get(b.id);
  const sorted = [...nodes].sort(bySortIndex);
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

  const size = new Map(sorted.map((n) => [n.id, sizeOf(n, marks.get(n.id)?.note)]));
  const outgoing = new Map(sorted.map((n) => [n.id, []]));
  const hasIncoming = new Set();
  for (const a of arrows) {
    outgoing.get(a.from).push(a);
    hasIncoming.add(a.to);
  }

  // 1. Roots.
  let roots = sorted.filter((n) => n.type === "block" && n.kind === "start");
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

  // 3. Ranks: longest path over the forward arrows, in topological order.
  const parents = new Map(sorted.map((n) => [n.id, []]));
  const indegree = new Map(sorted.map((n) => [n.id, 0]));
  for (const a of arrows) {
    if (back.has(a.id)) continue;
    parents.get(a.to).push(a);
    indegree.set(a.to, indegree.get(a.to) + 1);
  }
  const rank = new Map(sorted.map((n) => [n.id, 0]));
  const queue = sorted.map((n) => n.id).filter((id) => indegree.get(id) === 0);
  for (let i = 0; i < queue.length; i++) {
    const id = queue[i];
    for (const a of outgoing.get(id)) {
      if (back.has(a.id)) continue;
      rank.set(a.to, Math.max(rank.get(a.to), rank.get(id) + 1));
      indegree.set(a.to, indegree.get(a.to) - 1);
      if (indegree.get(a.to) === 0) queue.push(a.to);
    }
  }

  // 4 and 5. Order and place, rank by rank, so every parent is placed first.
  const layers = [];
  for (const n of sorted) (layers[rank.get(n.id)] ||= []).push(n);
  const centreX = new Map();
  const placed = {};
  const sortKey = (n) => {
    // [leftmost parent's x, place among that parent's connections, sort_index, input order]
    let parent = [Infinity, 0];
    for (const a of parents.get(n.id)) {
      const k = [centreX.get(a.from) ?? Infinity, a.sort];
      if (k[0] < parent[0] || (k[0] === parent[0] && k[1] < parent[1])) parent = k;
    }
    return [parent[0], parent[1], n.sort_index ?? 0, order.get(n.id)];
  };
  const compare = (a, b) => {
    for (let i = 0; i < a.key.length; i++) {
      if (a.key[i] !== b.key[i]) return a.key[i] < b.key[i] ? -1 : 1;
    }
    return 0;
  };

  let top = 0;
  for (const layer of layers) {
    if (!layer?.length) continue;
    const keyed = layer.map((n) => ({ n, key: sortKey(n) })).sort(compare);
    const total =
      keyed.reduce((sum, { n }) => sum + size.get(n.id).width, 0) +
      CHOICE_COLUMN_GAP * (keyed.length - 1);
    const height = Math.max(...keyed.map(({ n }) => size.get(n.id).height));
    let left = -total / 2;
    for (const { n } of keyed) {
      const { width, height: h } = size.get(n.id);
      centreX.set(n.id, left + width / 2);
      placed[n.id] = { x: left, y: top + (height - h) / 2, width, height: h, rank: rank.get(n.id) };
      left += width + CHOICE_COLUMN_GAP;
    }
    top += height + CHOICE_RANK_GAP;
  }

  return {
    items: placed,
    arrows: arrows.map((a) => ({ id: a.id, from: a.from, to: a.to, isReturn: back.has(a.id) })),
  };
}
