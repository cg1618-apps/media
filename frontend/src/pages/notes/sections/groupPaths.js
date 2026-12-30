// Frontend: groups that nest, and what the rows of one section suggest to the
// fields of another, as pure data.
//
// A section with `nested_groups` (天賦 Talents) keeps each row's group as a
// path in one column, "攻擊系 > 蓄力系", the way the API stores it
// (canonical_group_path in app/utils/note_sections.py). A group is only ever a
// path some row carries, or the start of one: nothing stores a group itself.
import { groupRoots, movedGroupOrder } from "./groupedRows";

export const GROUP_SEPARATOR = " > ";

/** The levels of a group path, outermost first; [] for none. */
export function groupLevels(path) {
  return (path || "")
    .replaceAll("＞", ">")
    .split(">")
    .map((level) => level.trim())
    .filter(Boolean);
}

const joined = (levels) => levels.join(GROUP_SEPARATOR);

/** The path of the group `path` sits in, "" for a top-level one. */
export function parentPath(path) {
  return joined(groupLevels(path).slice(0, -1));
}

/** `path` with its own name replaced: what renaming that group makes of it. */
export function renamedPath(path, name) {
  return joined([...groupLevels(parentPath(path)), name]);
}

/**
 * The roots of a tree as groups inside groups: `[{ path, name, nodes,
 * groups }]`, each level in order of first appearance, `nodes` the roots filed
 * in the group itself. A trailing `path: null` group holds the roots with no
 * group, present only when there are some.
 */
export function groupTree(roots, column) {
  const top = [];
  const byPath = new Map();
  const groupAt = (levels) => {
    const path = joined(levels);
    if (byPath.has(path)) return byPath.get(path);
    const group = { path, name: levels.at(-1), nodes: [], groups: [] };
    byPath.set(path, group);
    (levels.length > 1 ? groupAt(levels.slice(0, -1)).groups : top).push(group);
    return group;
  };
  const ungrouped = [];
  for (const { name, nodes } of groupRoots(roots, column)) {
    const levels = groupLevels(name);
    (levels.length ? groupAt(levels).nodes : ungrouped).push(...nodes);
  }
  if (ungrouped.length) {
    top.push({ path: null, name: null, nodes: ungrouped, groups: [] });
  }
  return top;
}

/** Every group of a groupTree in drawn order: its own rows, then the groups
 * inside it. */
export function flatGroups(groups) {
  return groups.flatMap((g) => [g, ...flatGroups(g.groups)]);
}

/** How many roots a group holds, those of the groups inside it included. */
export function groupSize(group) {
  return flatGroups([group]).reduce((n, g) => n + g.nodes.length, 0);
}

/**
 * A groupTree with the group at `from` among `siblings` moved to `to`. A group
 * never leaves the one it is in; `siblings` is matched by identity, and the
 * nameless group stays last.
 */
export function movedGroups(groups, siblings, from, to) {
  if (groups !== siblings) {
    return groups.map((g) => ({
      ...g,
      groups: movedGroups(g.groups, siblings, from, to),
    }));
  }
  const byName = new Map(groups.map((g) => [g.name, g]));
  return [
    ...movedGroupOrder(groups, from, to).map((name) => byName.get(name)),
    ...groups.filter((g) => g.name === null),
  ];
}

/**
 * What the rows of `section` suggest to a field naming it as
 * `suggest_kind_from`: `{ own, others, byTitle }`.
 *
 * `own` is for the section's own group or type field: every value its rows
 * carry, and where groups nest every group above one, as whole paths. `others`
 * is for a field of another section, where the bare name reads better: every
 * level of every path. `byTitle` is the type a row's name goes with (the
 * innermost group, for a path), read off the top-level row it sits under,
 * since only that one carries it. Two rows of one name: the first typed one.
 */
export function kindSuggestions(section, rows) {
  // A game's own section groups by a field in `fields` rather than by `kind`.
  const groupField = section?.fields?.find((f) => f.key === section.groupable_by);
  const kindOf = (row) =>
    groupField && !groupField.column ? row.fields?.[groupField.key] : row.kind;
  const levelsOf = (kind) => {
    if (section?.nested_groups) return groupLevels(kind);
    const value = (kind || "").trim();
    return value ? [value] : [];
  };
  const byId = new Map(rows.map((row) => [row.system_id, row]));
  const rootOf = (row) => {
    let at = row;
    const seen = new Set();
    while (at.parent_id && byId.has(at.parent_id) && !seen.has(at.system_id)) {
      seen.add(at.system_id);
      at = byId.get(at.parent_id);
    }
    return at;
  };
  const own = new Set();
  const others = new Set();
  const byTitle = {};
  for (const row of rows) {
    const levels = levelsOf(kindOf(rootOf(row)));
    levels.forEach((level, i) => {
      own.add(joined(levels.slice(0, i + 1)));
      others.add(level);
    });
    const title = (row.title || "").trim();
    if (title && levels.length && !Object.hasOwn(byTitle, title)) {
      byTitle[title] = levels.at(-1);
    }
  }
  return { own: [...own], others: [...others], byTitle };
}
