import { describe, expect, it } from "vitest";

import {
  flatGroups,
  groupLevels,
  groupSize,
  groupTree,
  kindSuggestions,
  movedGroups,
  renamedPath,
} from "./groupPaths";

const node = (id, kind) => ({ note: { system_id: id, kind }, children: [] });
const ROOTS = [
  node("a1", "Attack > Charge"),
  node("s1", "Survival"),
  node("a2", "Attack"),
  node("x", null),
  node("a3", "Attack > Back"),
];
const outline = (groups) =>
  groups.map((g) => [g.path, g.nodes.map((n) => n.note.system_id), outline(g.groups)]);

describe("groupTree", () => {
  it("draws a group inside the one above it, the ungrouped rows last", () => {
    const tree = groupTree(ROOTS, "kind");
    expect(outline(tree)).toEqual([
      [
        "Attack",
        ["a2"],
        [
          ["Attack > Charge", ["a1"], []],
          ["Attack > Back", ["a3"], []],
        ],
      ],
      ["Survival", ["s1"], []],
      [null, ["x"], []],
    ]);
    expect(groupSize(tree[0])).toBe(3);
    expect(flatGroups(tree).map((g) => g.name)).toEqual([
      "Attack",
      "Charge",
      "Back",
      "Survival",
      null,
    ]);
  });

  it("moves a group with what is inside it, and never out of its own", () => {
    const tree = groupTree(ROOTS, "kind");
    const paths = (groups) => flatGroups(groups).map((g) => g.path);
    expect(paths(movedGroups(tree, tree, 1, 0))).toEqual([
      "Survival",
      "Attack",
      "Attack > Charge",
      "Attack > Back",
      null,
    ]);
    expect(paths(movedGroups(tree, tree[0].groups, 0, 1))).toEqual([
      "Attack",
      "Attack > Back",
      "Attack > Charge",
      "Survival",
      null,
    ]);
  });
});

it("reads a path however it was typed, and renames only its last level", () => {
  expect(groupLevels(" A＞B > ")).toEqual(["A", "B"]);
  expect(renamedPath("A > B", "C")).toBe("A > C");
  expect(renamedPath("A", "C")).toBe("C");
});

describe("kindSuggestions", () => {
  const rows = [
    { system_id: "1", title: "Charge", kind: "Attack > Heavy" },
    { system_id: "2", title: "Combo", kind: null, parent_id: "1" },
    { system_id: "3", title: "Loose", kind: null },
  ];

  it("offers paths to the section itself and bare names to others", () => {
    const found = kindSuggestions({ nested_groups: true }, rows);
    expect(found.own).toEqual(["Attack", "Attack > Heavy"]);
    expect(found.others).toEqual(["Attack", "Heavy"]);
    // A nested talent has its top talent's group.
    expect(found.byTitle).toEqual({ Charge: "Heavy", Combo: "Heavy" });
  });

  it("leaves a plain type whole", () => {
    const found = kindSuggestions({}, [{ system_id: "1", title: "K", kind: "a > b" }]);
    expect(found).toEqual({ own: ["a > b"], others: ["a > b"], byTitle: { K: "a > b" } });
  });
});
