// Frontend: what the choice graph reads off its rows, kept pure so the
// components stay drawing code.
//
// The vocabulary: an ITEM is a block (a part of the story, with a kind -
// start, part or ending), a choice (the player picks) or a condition (the game
// decides). All three are one shape and connect the same way; the type is for
// the reader. A CONNECTION is a plain arrow from one item to another. Items
// sit in the main story or in one named GROUP, drawn on its own tab.

// The three types of item, in the order a select offers them. Mirrors the
// CHECK on game_choice_node.type.
export const ITEM_TYPES = [
  { key: "block", label: "Block", icon: null },
  { key: "choice", label: "Choice", icon: "fa-code-branch" },
  { key: "condition", label: "Condition", icon: "fa-circle-question" },
];

// The three kinds of block. Mirrors the CHECK on game_choice_node.kind.
export const BLOCK_KINDS = [
  { key: "start", label: "Start" },
  { key: "part", label: "Part" },
  { key: "ending", label: "Ending" },
];

export const itemType = (type) => ITEM_TYPES.find((t) => t.key === type) || ITEM_TYPES[0];
export const blockKindLabel = (kind) => BLOCK_KINDS.find((k) => k.key === kind)?.label || kind;
export const isBlock = (item) => item?.type === "block";

/** What an item is, as one word: a block's kind, otherwise its type. */
export const itemLabel = (item) =>
  isBlock(item) ? blockKindLabel(item.kind) : itemType(item?.type).label;

const bySortIndex = (a, b) => (a.sort_index ?? 0) - (b.sort_index ?? 0);

/** The items of one group (null: the main story). */
export const itemsOfGroup = (nodes = [], groupId = null) =>
  nodes.filter((n) => (n.group_id ?? null) === groupId);

/**
 * One group's part of the graph: its items and the connections between them.
 * A connection never leaves its group, so this loses nothing.
 */
export function groupGraph(graph, groupId = null) {
  const nodes = itemsOfGroup(graph?.nodes || [], groupId);
  const ids = new Set(nodes.map((n) => n.id));
  const edges = (graph?.edges || []).filter(
    (e) => ids.has(e.from_node_id) && ids.has(e.to_node_id),
  );
  return { nodes, edges };
}

/** The connections out of one item, in their own order. */
export const edgesFrom = (edges = [], nodeId) =>
  edges.filter((e) => e.from_node_id === nodeId).sort(bySortIndex);

/** The connections into one item. */
export const edgesInto = (edges = [], nodeId) => edges.filter((e) => e.to_node_id === nodeId);

// The `saves` note section's link field, stored in `note.fields`.
export const SAVES_SECTION = "saves";
export const CHOICE_NODE_FIELD = "choice_node";

/** item id → the viewer's saves linked to it, in the notes' own order. */
export function savesByNode(notes = []) {
  const map = new Map();
  for (const note of notes) {
    if (note.section !== SAVES_SECTION) continue;
    const nodeId = note.fields?.[CHOICE_NODE_FIELD];
    if (!nodeId) continue;
    if (!map.has(nodeId)) map.set(nodeId, []);
    map.get(nodeId).push(note);
  }
  return map;
}

/** How one save reads in a tooltip or a list: "3 · Before the bridge". */
export const saveLabel = (save) =>
  [save.locator, save.title].filter(Boolean).join(" · ") || "Unnamed save";

/** The viewer's marks, item id → mark. */
export const marksByNode = (marks = []) => new Map(marks.map((m) => [m.node_id, m]));

/**
 * `{ parts, choices, endings, endingsDone }` - the card's summary line, over
 * the main story only: a side group's ending is not one of the story's.
 * Parts counts every block; choices counts choices and conditions.
 */
export function graphCounts(graph, marks = new Map()) {
  const nodes = itemsOfGroup(graph?.nodes || [], null);
  const endings = nodes.filter((n) => isBlock(n) && n.kind === "ending");
  return {
    parts: nodes.filter(isBlock).length,
    choices: nodes.filter((n) => !isBlock(n)).length,
    endings: endings.length,
    endingsDone: endings.filter((n) => marks.get(n.id)?.done).length,
  };
}

/** The blocks of one kind, in sort_index order. */
export const blocksOfKind = (nodes = [], kind) =>
  nodes.filter((n) => isBlock(n) && n.kind === kind).sort(bySortIndex);

/**
 * An item list grouped for a select: Start, Part, Ending, Choice, Condition,
 * empty groups dropped.
 */
export function itemsByLabel(nodes = []) {
  const groups = [
    ...BLOCK_KINDS.map((k) => ({ key: k.key, label: k.label, nodes: blocksOfKind(nodes, k.key) })),
    ...ITEM_TYPES.filter((t) => t.key !== "block").map((t) => ({
      key: t.key,
      label: t.label,
      nodes: nodes.filter((n) => n.type === t.key).sort(bySortIndex),
    })),
  ];
  return groups.filter((g) => g.nodes.length);
}
