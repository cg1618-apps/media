// Frontend: tests for the `structured` shape - the one whose fields come from
// the registry rather than from the component.
//
// What these pin is the contract with the backend spec: where a field's value
// goes in the payload (its column, or the `fields` blob), that a section with
// no blob-backed field sends `fields: null` rather than an empty object, and
// that the reorder and quick-edit affordances call the right handler with the
// right shape of argument.
import { fireEvent, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import StructuredSection from "./StructuredSection";

// Mirrors `controls`: every field claims a column, so nothing reaches `fields`.
const CONTROLS = {
  key: "controls",
  shape: "structured",
  label: "操作 Controls",
  require_any: [],
  hierarchical: false,
  fields: [
    { key: "control", label: "Control", type: "text", column: "title", options: [] },
    {
      key: "description",
      label: "Description",
      type: "textarea",
      column: "content",
      options: [],
    },
    { key: "links", label: "Links", type: "links", column: "links", options: [] },
  ],
};

// A section exercising the other half: a blob-backed scalar, a closed select,
// a quick-edit value and a nested list.
const ENEMIES = {
  key: "enemies",
  shape: "structured",
  label: "敵人 Enemies",
  require_any: [],
  hierarchical: false,
  fields: [
    { key: "tier", label: "Tier", type: "select", column: "kind", options: [] },
    { key: "name", label: "Name", type: "text", column: "title", options: [] },
    { key: "region", label: "Region", type: "text", column: null, options: [] },
    {
      key: "beaten",
      label: "Status",
      type: "select",
      column: "status",
      options: ["to beat", "beaten"],
    },
    {
      key: "tries",
      label: "Tries",
      type: "text",
      column: null,
      options: [],
      quick_edit: true,
    },
    {
      key: "drops",
      label: "Drops",
      type: "list",
      column: null,
      options: [],
      item_fields: [
        { key: "item", label: "Item", type: "text", column: null, options: [] },
        { key: "rate", label: "Rate", type: "text", column: null, options: [] },
      ],
    },
  ],
};

const renderSection = (props = {}) =>
  render(
    <StructuredSection
      section={CONTROLS}
      notes={[]}
      canWrite
      onCreate={() => {}}
      onUpdate={() => {}}
      onDelete={() => {}}
      onReorder={() => {}}
      {...props}
    />,
  );

it("renders a row from the field spec, column-backed and blob-backed alike", () => {
  renderSection({
    section: ENEMIES,
    notes: [
      {
        system_id: "n1",
        kind: "Boss",
        title: "Malenia",
        status: "to beat",
        fields: {
          region: "Haligtree",
          tries: "47",
          drops: [{ item: "Great Rune", rate: "100%" }],
        },
      },
    ],
  });

  expect(screen.getByText("Malenia")).toBeInTheDocument();
  expect(screen.getByText("Boss")).toBeInTheDocument();
  expect(screen.getByText("Haligtree")).toBeInTheDocument();
  expect(screen.getByText("to beat")).toBeInTheDocument();
  // The nested list renders as a table headed by its item field labels.
  expect(screen.getByRole("columnheader", { name: "Item" })).toBeInTheDocument();
  expect(screen.getByText("Great Rune")).toBeInTheDocument();
  expect(screen.getByText("100%")).toBeInTheDocument();
});

it("sends a column-backed field at the top level and nothing in fields", async () => {
  const onCreate = vi.fn();
  renderSection({ onCreate });

  await userEvent.click(screen.getByRole("button", { name: /add$/i }));
  await userEvent.type(screen.getByLabelText("Control"), "L2 + O");
  await userEvent.type(screen.getByLabelText("Description"), "Parry.");
  await userEvent.click(screen.getByRole("button", { name: "Save" }));

  expect(onCreate).toHaveBeenCalledWith({
    section: "controls",
    title: "L2 + O",
    content: "Parry.",
    links: null,
    // Null rather than {}: a section whose every field claims a column stores
    // no blob at all, and an empty object would read back as one.
    fields: null,
  });
});

it("sends a blob-backed field inside fields", async () => {
  const onCreate = vi.fn();
  renderSection({ section: ENEMIES, onCreate });

  await userEvent.click(screen.getByRole("button", { name: /add$/i }));
  await userEvent.type(screen.getByLabelText("Name"), "Radahn");
  await userEvent.type(screen.getByLabelText("Region"), "Caelid");
  await userEvent.click(screen.getByRole("button", { name: "Save" }));

  expect(onCreate).toHaveBeenCalledWith(
    expect.objectContaining({
      section: "enemies",
      title: "Radahn",
      fields: { region: "Caelid" },
    }),
  );
});

it("offers a closed select's options and no others", async () => {
  renderSection({ section: ENEMIES });
  await userEvent.click(screen.getByRole("button", { name: /add$/i }));

  const status = screen.getByLabelText("Status");
  expect(
    within(status)
      .getAllByRole("option")
      .map((o) => o.value),
  ).toEqual(["", "to beat", "beaten"]);
  // A select with no options is free text - the open vocabularies (tier,
  // group, type) are typed in, not chosen.
  expect(screen.getByLabelText("Tier").tagName).toBe("INPUT");
});

it("refuses to save a row where every field is blank", async () => {
  const onCreate = vi.fn();
  renderSection({ onCreate });

  await userEvent.click(screen.getByRole("button", { name: /add$/i }));
  await userEvent.click(screen.getByRole("button", { name: "Save" }));

  expect(onCreate).not.toHaveBeenCalled();
});

it("refuses to save unless one of a require_any group is filled", async () => {
  const onCreate = vi.fn();
  const section = {
    ...CONTROLS,
    require_any: [["control", "description"]],
    fields: [
      ...CONTROLS.fields.filter((f) => f.key !== "links"),
      { key: "links", label: "Links", type: "links", column: "links", options: [] },
    ],
  };
  renderSection({ section, onCreate });

  await userEvent.click(screen.getByRole("button", { name: /add$/i }));
  // A link alone makes the row non-empty, so only require_any can refuse it -
  // which is what makes this a test of require_any rather than of emptiness.
  await userEvent.type(screen.getByPlaceholderText("https://..."), "https://x.com");
  await userEvent.click(screen.getByRole("button", { name: "Save" }));
  expect(onCreate).not.toHaveBeenCalled();

  await userEvent.type(screen.getByLabelText("Control"), "L2");
  await userEvent.click(screen.getByRole("button", { name: "Save" }));
  expect(onCreate).toHaveBeenCalled();
});

it("reorders by sending the section's ids in their new order", async () => {
  const onReorder = vi.fn();
  renderSection({
    notes: [
      { system_id: "a", title: "first" },
      { system_id: "b", title: "second" },
    ],
    onReorder,
  });

  fireEvent.keyDown(screen.getByLabelText("Reorder first"), { key: "ArrowDown" });
  expect(onReorder).toHaveBeenCalledWith("controls", ["b", "a"]);
});

it("refuses a move while the last one is still being saved", () => {
  const onReorder = vi.fn();
  renderSection({
    notes: [
      { system_id: "a", title: "first" },
      { system_id: "b", title: "second" },
    ],
    onReorder,
    reordering: true,
  });

  expect(screen.getByLabelText("Reorder first")).toBeDisabled();
  fireEvent.keyDown(screen.getByLabelText("Reorder first"), { key: "ArrowDown" });
  expect(onReorder).not.toHaveBeenCalled();
});

it("reorders a nested list's rows in the form, saved with the row", async () => {
  const onUpdate = vi.fn();
  renderSection({
    section: ENEMIES,
    notes: [
      {
        system_id: "n1",
        title: "Malenia",
        fields: {
          drops: [
            { item: "Great Rune", rate: "100%" },
            { item: "Hand of Malenia", rate: "100%" },
          ],
        },
      },
    ],
    onUpdate,
  });

  await userEvent.click(screen.getByRole("button", { name: "Edit" }));
  fireEvent.keyDown(screen.getByLabelText("Reorder Drops row 2"), { key: "ArrowUp" });
  // The inputs follow their row, not their slot.
  expect(screen.getByLabelText("Drops row 1 Item")).toHaveValue("Hand of Malenia");
  expect(screen.getByLabelText("Drops row 2 Item")).toHaveValue("Great Rune");
  // Nothing is saved until the row's own Save.
  expect(onUpdate).not.toHaveBeenCalled();

  await userEvent.click(screen.getByRole("button", { name: "Save" }));
  expect(onUpdate.mock.calls[0][1].fields.drops).toEqual([
    { item: "Hand of Malenia", rate: "100%" },
    { item: "Great Rune", rate: "100%" },
  ]);
});

it("shows no reorder handle on a single row", () => {
  renderSection({ notes: [{ system_id: "a", title: "only" }] });
  expect(screen.queryByRole("button", { name: /^Reorder /i })).toBeNull();
});

it("quick-edits one field without opening the row, merging the blob", async () => {
  const onUpdate = vi.fn();
  renderSection({
    section: ENEMIES,
    notes: [
      {
        system_id: "n1",
        title: "Malenia",
        fields: { region: "Haligtree", tries: "47" },
      },
    ],
    onUpdate,
  });

  const input = screen.getByLabelText("Tries");
  await userEvent.clear(input);
  await userEvent.type(input, "48");
  await userEvent.tab();

  // The whole blob, not just the edited key: a PATCH replaces `fields`
  // wholesale, so sending one key alone would drop the region.
  expect(onUpdate).toHaveBeenCalledWith("n1", {
    fields: { region: "Haligtree", tries: "48" },
  });
});

it("shows a quick-edit value as a read-only tag for a guest", () => {
  renderSection({
    section: ENEMIES,
    canWrite: false,
    notes: [{ system_id: "n1", title: "Malenia", fields: { tries: "47" } }],
  });

  expect(screen.queryByLabelText("Tries")).toBeNull();
  expect(screen.getByText(/Tries\s*47/)).toBeInTheDocument();
});

it("heads a row with its title column, not with the first filled text field", () => {
  // `enemies` asks for the region before the name, because that is the order
  // the form reads best in. The heading must not follow that order.
  render(
    <StructuredSection
      section={ENEMIES}
      notes={[
        {
          system_id: "n1",
          title: "Malenia",
          fields: { region: "Haligtree" },
        },
      ]}
      canWrite
      onCreate={() => {}}
      onUpdate={() => {}}
      onDelete={() => {}}
    />,
  );

  // The heading is the name; the region is a tag beside it.
  expect(screen.getByText("Malenia").className).toContain("text-sm");
  expect(screen.getByText("Haligtree").className).not.toContain("text-sm");
});

// --- Hierarchical sections -------------------------------------------------

// Mirrors a 劇情列表&任務 Story & Quests strand: an order number or a name, nesting to
// any depth.
const STORY_LIST = {
  key: "story_list_main",
  shape: "structured",
  label: "主線 Main",
  require_any: [["order", "name"]],
  hierarchical: true,
  fields: [
    { key: "order", label: "No.", type: "text", column: "locator", options: [] },
    { key: "name", label: "Name", type: "text", column: "title", options: [] },
    {
      key: "description",
      label: "Description",
      type: "textarea",
      column: "content",
      options: [],
    },
    { key: "links", label: "Links", type: "links", column: "links", options: [] },
  ],
};

// A chapter, a scene inside it, and a beat inside that: three levels, which
// is the shape the group is actually for.
const TREE = [
  { system_id: "c1", locator: "1", title: "Limgrave", parent_id: null },
  { system_id: "s1", locator: "1.1", title: "The Gate", parent_id: "c1" },
  { system_id: "b1", locator: "1.1.1", title: "Tree Sentinel", parent_id: "s1" },
  { system_id: "c2", locator: "2", title: "Liurnia", parent_id: null },
];

const renderTree = (props = {}) =>
  render(
    <StructuredSection
      section={STORY_LIST}
      notes={TREE}
      canWrite
      onCreate={() => {}}
      onUpdate={() => {}}
      onDelete={() => {}}
      onReorder={() => {}}
      {...props}
    />,
  );

it("nests rows under their parent to any depth", () => {
  renderTree();

  const gate = screen.getByText("The Gate").closest("div.pt-2");
  // The grandchild renders INSIDE the child, not beside it.
  expect(within(gate).getByText("Tree Sentinel")).toBeInTheDocument();
  // ...and the second root does not.
  expect(within(gate).queryByText("Liurnia")).toBeNull();
});

it("reorders within one set of siblings, sending only those ids", () => {
  const onReorder = vi.fn();
  renderTree({ onReorder });

  // Only the two roots have a sibling to move among; an only child gets no
  // handle at all.
  const handles = screen.getAllByRole("button", { name: /^Reorder / });
  expect(handles.map((h) => h.getAttribute("aria-label"))).toEqual([
    "Reorder Limgrave",
    "Reorder Liurnia",
  ]);

  // A root moves among the roots only: down from the last root is nowhere.
  fireEvent.keyDown(screen.getByLabelText("Reorder Liurnia"), { key: "ArrowDown" });
  expect(onReorder).not.toHaveBeenCalled();

  fireEvent.keyDown(screen.getByLabelText("Reorder Limgrave"), { key: "ArrowDown" });
  // The whole section, flattened depth-first with the move applied - the
  // endpoint refuses a payload that does not name every note of the section,
  // and a depth-first order leaves sort_index ascending as the page draws.
  expect(onReorder).toHaveBeenCalledWith("story_list_main", [
    "c2",
    "c1",
    "s1",
    "b1",
  ]);
});

it("adds a child under the row whose button was pressed", async () => {
  const onCreate = vi.fn();
  renderTree({ onCreate });

  await userEvent.click(
    screen.getByRole("button", { name: "Add entry under The Gate" }),
  );
  await userEvent.type(screen.getByLabelText("Name"), "Second beat");
  await userEvent.click(screen.getByRole("button", { name: "Save" }));

  expect(onCreate).toHaveBeenCalledWith(
    expect.objectContaining({
      section: "story_list_main",
      title: "Second beat",
      parent_id: "s1",
    }),
  );
});

it("adds a root with no parent_id when the card's own Add is used", async () => {
  const onCreate = vi.fn();
  renderTree({ onCreate });

  await userEvent.click(screen.getByRole("button", { name: /^add$/i }));
  await userEvent.type(screen.getByLabelText("No."), "3");
  await userEvent.click(screen.getByRole("button", { name: "Save" }));

  const payload = onCreate.mock.calls[0][0];
  expect(payload.locator).toBe("3");
  expect(payload).not.toHaveProperty("parent_id");
});

it("saves an entry with only an order number, and refuses one with neither", async () => {
  const onCreate = vi.fn();
  renderTree({ onCreate, notes: [] });

  await userEvent.click(screen.getByRole("button", { name: /^add$/i }));
  // A description alone is a body with nothing to call it: require_any bites.
  await userEvent.type(screen.getByLabelText("Description"), "Something happens");
  await userEvent.click(screen.getByRole("button", { name: "Save" }));
  expect(onCreate).not.toHaveBeenCalled();

  await userEvent.type(screen.getByLabelText("No."), "3.2");
  await userEvent.click(screen.getByRole("button", { name: "Save" }));
  expect(onCreate).toHaveBeenCalled();
});

it("shows an orphaned row at the top level rather than hiding it", () => {
  // The router refuses a parent from another owner or section and a delete
  // cascades, so this should not arise — but dropping the row would hide it
  // with nothing to say so.
  renderTree({
    notes: [{ system_id: "x", title: "Stray", parent_id: "does-not-exist" }],
  });
  expect(screen.getByText("Stray")).toBeInTheDocument();
});

it("offers no nesting affordance on a flat section", () => {
  renderSection({ notes: [{ system_id: "a", title: "only" }] });
  expect(screen.queryByRole("button", { name: /add entry under/i })).toBeNull();
});

// --- Per-field defaults ----------------------------------------------------

// Mirrors 收集物 Collectibles: a closed status the row starts on.
const COLLECTIBLES = {
  key: "collectibles",
  shape: "structured",
  label: "收集物 Collectibles",
  require_any: [],
  hierarchical: false,
  fields: [
    { key: "name", label: "Name", type: "text", column: "title", options: [] },
    {
      key: "description",
      label: "Description",
      type: "textarea",
      column: "content",
      options: [],
    },
    {
      key: "collected",
      label: "Collected",
      type: "select",
      column: "status",
      options: ["not collected", "enough collected", "fully collected", "skip"],
      default: "not collected",
    },
  ],
};

it("opens a new row on the field's default", async () => {
  renderSection({ section: COLLECTIBLES });
  await userEvent.click(screen.getByRole("button", { name: /^add$/i }));
  expect(screen.getByLabelText("Collected")).toHaveValue("not collected");
});

it("refuses to save a row carrying nothing but its default", async () => {
  // The music_track rule, generalised: a value that is always set cannot be
  // the thing that makes a row worth storing, or every untouched draft saves.
  const onCreate = vi.fn();
  renderSection({ section: COLLECTIBLES, onCreate });

  await userEvent.click(screen.getByRole("button", { name: /^add$/i }));
  await userEvent.click(screen.getByRole("button", { name: "Save" }));
  expect(onCreate).not.toHaveBeenCalled();

  await userEvent.type(screen.getByLabelText("Name"), "Golden Seed");
  await userEvent.click(screen.getByRole("button", { name: "Save" }));
  expect(onCreate).toHaveBeenCalledWith(
    expect.objectContaining({ title: "Golden Seed", status: "not collected" }),
  );
});

it("refuses a row whose only filled field is a CHANGED default", async () => {
  // Choosing "skip" and nothing else is still a row saying nothing - the rule
  // is about which fields count, not about whether the value was touched.
  const onCreate = vi.fn();
  renderSection({ section: COLLECTIBLES, onCreate });

  await userEvent.click(screen.getByRole("button", { name: /^add$/i }));
  await userEvent.selectOptions(screen.getByLabelText("Collected"), "skip");
  await userEvent.click(screen.getByRole("button", { name: "Save" }));
  expect(onCreate).not.toHaveBeenCalled();
});

it("names a closed select beside it in the form, and not a free-text field", async () => {
  renderSection({ section: COLLECTIBLES });
  await userEvent.click(screen.getByRole("button", { name: /^add$/i }));
  const labels = [...document.querySelectorAll("[data-form-label]")].map((l) => l.textContent);
  expect(labels).toEqual(["Collected"]);
  // The label sits on the select's own row.
  const select = screen.getByLabelText("Collected");
  expect(select.closest("div.flex")).toHaveTextContent("Collected");
});

it("leaves a saved row's own status alone when editing it", async () => {
  const onUpdate = vi.fn();
  renderSection({
    section: COLLECTIBLES,
    notes: [{ system_id: "n1", title: "Golden Seed", status: "fully collected" }],
    onUpdate,
  });

  await userEvent.click(screen.getByRole("button", { name: "Edit" }));
  // The default seeds a NEW row; an existing one reads back what it holds.
  expect(screen.getByLabelText("Collected")).toHaveValue("fully collected");
});

// A singleton structured section: one row per owner, of a type and a status.
// No registry section is one today, but the component keeps the rule.
const ONE_ROW = {
  key: "one_row",
  shape: "structured",
  label: "One Row",
  singleton: true,
  require_any: [],
  hierarchical: false,
  fields: [
    {
      key: "type",
      label: "Type",
      type: "select",
      column: "kind",
      options: ["normal", "different version"],
      default: "normal",
    },
    {
      key: "status",
      label: "Status",
      type: "select",
      column: "status",
      options: ["Need", "Done"],
    },
  ],
};

it("offers Add on an empty singleton section", () => {
  renderSection({ section: ONE_ROW, notes: [] });
  expect(screen.getByRole("button", { name: "Add" })).toBeInTheDocument();
});

it("offers no Add once a singleton section holds its one row", () => {
  renderSection({
    section: ONE_ROW,
    notes: [{ system_id: "n1", kind: "normal", status: "Need" }],
  });
  expect(screen.queryByRole("button", { name: "Add" })).not.toBeInTheDocument();
  // The row is still editable - that is how the one entry changes.
  expect(screen.getByRole("button", { name: "Edit" })).toBeInTheDocument();
});

// A row whose only filled field is a body has no heading, no tags and no
// quick-edit value. The heading line must then render nothing at all - a
// `length && ...` there renders the number 0 as text.
it("draws no stray 0 for a row with only a body", () => {
  renderSection({
    notes: [{ system_id: "n1", content: "Press X to parry." }],
  });
  const body = screen.getByText("Press X to parry.");
  expect(body.parentElement.textContent).toBe("Press X to parry.");
});

// --- Field-level suggestions ----------------------------------------------

// Mirrors 角色 Characters' Group: a free-text select naming a suggestion
// category, beside one that names none.
const CHARACTERS = {
  key: "characters",
  shape: "structured",
  label: "角色 Characters",
  require_any: [],
  hierarchical: false,
  fields: [
    {
      key: "group",
      label: "Group",
      type: "select",
      column: "kind",
      options: [],
      option_category: "Character Group",
    },
    { key: "region", label: "Region", type: "select", column: null, options: [], option_category: null },
    { key: "name", label: "Name", type: "text", column: "title", options: [] },
  ],
};

it("suggests a free-text select's values from its option category, keeping it free text", async () => {
  const onCreate = vi.fn();
  renderSection({
    section: CHARACTERS,
    onCreate,
    optionValues: { "Character Group": ["Heroes", "Villains"] },
  });
  await userEvent.click(screen.getByRole("button", { name: /^add$/i }));

  const group = screen.getByLabelText("Group");
  expect(group).toHaveAttribute("role", "combobox");
  await userEvent.click(group);
  expect(screen.getByText("Heroes")).toBeInTheDocument();
  expect(screen.getByText("Villains")).toBeInTheDocument();

  // Still free text: a value no suggestion offers is what is saved.
  await userEvent.type(group, "Bystanders");
  await userEvent.type(screen.getByLabelText("Name"), "Ranni");
  await userEvent.click(screen.getByRole("button", { name: "Save" }));
  expect(onCreate).toHaveBeenCalledWith(
    expect.objectContaining({ kind: "Bystanders", title: "Ranni" }),
  );
});

it("leaves a free-text select without a category a plain input", async () => {
  renderSection({
    section: CHARACTERS,
    optionValues: { "Character Group": ["Heroes"] },
  });
  await userEvent.click(screen.getByRole("button", { name: /^add$/i }));
  expect(screen.getByLabelText("Region")).not.toHaveAttribute("role");
});

// --- Titled links ------------------------------------------------------------

// A section of one required links field and nothing else.
const LINKS_ONLY = {
  ...CONTROLS,
  key: "links_only",
  label: "Links Only",
  groupable_by: null,
  fields: [
    {
      key: "links",
      label: "Links",
      type: "links",
      column: "links",
      options: [],
      required: true,
    },
  ],
};

it("sends a links field as titled pairs", async () => {
  const onCreate = vi.fn();
  renderSection({ section: LINKS_ONLY, onCreate });

  await userEvent.click(screen.getByRole("button", { name: /add$/i }));
  await userEvent.type(screen.getByLabelText("Link text"), "Perlica");
  await userEvent.type(screen.getByLabelText("Link URL"), "https://b23.tv/x");
  await userEvent.click(screen.getByRole("button", { name: "Save" }));

  expect(onCreate).toHaveBeenCalledWith(
    expect.objectContaining({
      links: [{ text: "Perlica", url: "https://b23.tv/x" }],
    }),
  );
});

it("refuses a required links field holding only a title", async () => {
  const onCreate = vi.fn();
  renderSection({ section: LINKS_ONLY, onCreate });

  await userEvent.click(screen.getByRole("button", { name: /add$/i }));
  await userEvent.type(screen.getByLabelText("Link text"), "Perlica");
  await userEvent.click(screen.getByRole("button", { name: "Save" }));
  expect(onCreate).not.toHaveBeenCalled();
});

it("draws each link with its title", () => {
  renderSection({
    section: LINKS_ONLY,
    notes: [
      {
        system_id: "a",
        links: [
          { text: "Perlica", url: "https://b23.tv/x" },
          { text: null, url: "https://a.example/y" },
        ],
      },
    ],
  });
  expect(screen.getByRole("link", { name: /Perlica/ })).toHaveAttribute(
    "href",
    "https://b23.tv/x",
  );
  expect(screen.getByRole("link", { name: /a\.example/ })).toBeInTheDocument();
});

// --- A multi-line personal value -------------------------------------------

// Mirrors 敵人 Enemies' My Remark: a personal textarea, the viewer's own,
// written through its mark rather than the catalogue save.
const WITH_REMARK = {
  key: "enemies",
  shape: "structured",
  label: "敵人 Enemies",
  require_any: [],
  hierarchical: false,
  fields: [
    { key: "name", label: "Name", type: "text", column: "title", options: [] },
    {
      key: "description",
      label: "Description",
      type: "textarea",
      column: "content",
      options: [],
    },
    {
      key: "my_remark",
      label: "My Remark",
      type: "textarea",
      column: null,
      options: [],
      personal: true,
    },
  ],
};

it("reads My Remark on the row, view only, and writes it from the edit form", async () => {
  const onMark = vi.fn();
  const onUpdate = vi.fn();
  renderSection({
    section: WITH_REMARK,
    notes: [{ system_id: "n1", title: "Malenia", fields: { my_remark: "Parry." } }],
    canWrite: false,
    canMark: true,
    onMark,
    onUpdate,
  });
  // On the row it is text, not a box.
  expect(screen.queryByRole("textbox", { name: "My Remark" })).not.toBeInTheDocument();
  expect(screen.getByText("Parry.")).toBeInTheDocument();

  // A viewer who may mark but not write the row edits only their own values.
  expect(screen.queryByRole("button", { name: "Delete" })).not.toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Edit" }));
  expect(screen.queryByLabelText("Name")).not.toBeInTheDocument();
  const box = screen.getByRole("textbox", { name: "My Remark" });
  expect(box.tagName).toBe("TEXTAREA");
  expect(box).toHaveValue("Parry.");
  await userEvent.type(box, "{Enter}Waterfowl: run.");
  await userEvent.click(screen.getByRole("button", { name: "Save" }));

  expect(onMark).toHaveBeenCalledTimes(1);
  expect(onMark).toHaveBeenCalledWith("n1", { my_remark: "Parry.\nWaterfowl: run." });
  expect(onUpdate).not.toHaveBeenCalled();
});

it("writes nothing when the remark is saved unchanged, and null when emptied", async () => {
  const onMark = vi.fn();
  renderSection({
    section: WITH_REMARK,
    notes: [{ system_id: "n1", title: "Malenia", fields: { my_remark: "Parry." } }],
    canWrite: false,
    canMark: true,
    onMark,
  });
  await userEvent.click(screen.getByRole("button", { name: "Edit" }));
  await userEvent.click(screen.getByRole("button", { name: "Save" }));
  expect(onMark).not.toHaveBeenCalled();

  await userEvent.click(screen.getByRole("button", { name: "Edit" }));
  await userEvent.clear(screen.getByRole("textbox", { name: "My Remark" }));
  await userEvent.click(screen.getByRole("button", { name: "Save" }));
  expect(onMark).toHaveBeenCalledWith("n1", { my_remark: null });
});

it("draws no My Remark on a row that holds none", () => {
  renderSection({
    section: WITH_REMARK,
    notes: [{ system_id: "n1", title: "Malenia", fields: {} }],
    canMark: true,
  });
  expect(screen.queryByText("My Remark")).not.toBeInTheDocument();
});

it("gives a viewer who may write the row the whole form and Delete (the mirror)", async () => {
  const onUpdate = vi.fn();
  renderSection({
    section: WITH_REMARK,
    notes: [{ system_id: "n1", title: "Malenia", fields: { my_remark: "Parry." } }],
    canWrite: true,
    canMark: true,
    onUpdate,
  });
  expect(screen.getByRole("button", { name: "Delete" })).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Edit" }));
  expect(screen.getByLabelText("Name")).toHaveValue("Malenia");
  expect(screen.getByRole("textbox", { name: "My Remark" })).toHaveValue("Parry.");
});

it("offers no Edit to a viewer who may neither write nor mark", () => {
  renderSection({
    section: WITH_REMARK,
    notes: [{ system_id: "n1", title: "Malenia", fields: { my_remark: "Parry." } }],
    canWrite: false,
    canMark: false,
  });
  expect(screen.queryByRole("button", { name: "Edit" })).not.toBeInTheDocument();
});

it("reads My Remark with its line breaks for a viewer who may not mark", () => {
  renderSection({
    section: WITH_REMARK,
    notes: [
      {
        system_id: "n1",
        title: "Malenia",
        content: "Blade of Miquella.",
        fields: { my_remark: "Parry.\nRun." },
      },
    ],
    canWrite: false,
  });
  expect(screen.queryByRole("textbox", { name: "My Remark" })).not.toBeInTheDocument();
  const remark = screen.getByText(/Parry\./);
  expect(remark.textContent).toBe("Parry.\nRun.");
  expect(remark).toHaveClass("whitespace-pre-wrap");
  // Drawn once: not again as a catalogue body beside the description.
  expect(screen.getAllByText(/Parry\./)).toHaveLength(1);
});

// --- Tag fields --------------------------------------------------------------

// A `names` field naming a `tag_category`: the H-Comic highlight Label.
const HIGHLIGHTS = {
  ...CHARACTERS,
  key: "h_comic_highlights",
  label: "亮點 Highlights",
  fields: [
    { key: "who", label: "Who", type: "names", column: null, options: [], required: true },
    {
      key: "label",
      label: "Label",
      type: "names",
      column: null,
      options: [],
      tag_category: "H-Comic Highlight Label",
    },
  ],
};

it("offers a tag field its category's values in the order served, and saves several", async () => {
  const onCreate = vi.fn();
  renderSection({
    section: HIGHLIGHTS,
    onCreate,
    // Served most-used first; the picker keeps that order.
    optionValues: { "H-Comic Highlight Label": ["Pool", "Attic", "Office"] },
  });
  await userEvent.click(screen.getByRole("button", { name: /^add$/i }));
  const inputs = screen.getAllByRole("combobox");
  const label = inputs[1];
  await userEvent.click(label);
  const offered = screen.getAllByRole("option").map((o) => o.textContent);
  expect(offered).toEqual(["Pool", "Attic", "Office"]);
  await userEvent.click(screen.getByText("Pool"));
  // A label the category does not hold is taken as typed; the save creates it.
  await userEvent.type(label, "Rooftop{Enter}");
  await userEvent.type(inputs[0], "Ana{Enter}");
  await userEvent.click(screen.getByRole("button", { name: "Save" }));
  expect(onCreate).toHaveBeenCalledWith(
    expect.objectContaining({
      fields: expect.objectContaining({ label: ["Pool", "Rooftop"], who: ["Ana"] }),
    }),
  );
});

// 結局 Endings: the viewer's status on an ending is a button from "not yet" to
// "reached" on the row; any other value is changed in the edit form.
const ENDINGS = {
  key: "endings",
  shape: "structured",
  label: "結局 Endings",
  scope: "catalog",
  require_any: [],
  hierarchical: false,
  fields: [
    { key: "name", label: "Name", type: "text", column: "title", options: [] },
    {
      key: "completion",
      label: "Status",
      type: "select",
      column: "status",
      options: ["not yet", "reached", "skipped"],
      personal: true,
    },
  ],
};

const ending = (status) => [{ system_id: "e1", title: "True End", status }];

it("marks an ending reached with one click", async () => {
  const onMark = vi.fn();
  renderSection({ section: ENDINGS, notes: ending("not yet"), canMark: true, onMark });
  expect(screen.queryByRole("combobox", { name: "Status" })).not.toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Status: not yet" }));
  expect(onMark).toHaveBeenCalledWith("e1", { completion: "reached" });
});

it("reads a reached ending as a tag, not a button", () => {
  renderSection({ section: ENDINGS, notes: ending("reached"), canMark: true, onMark: vi.fn() });
  expect(screen.queryByRole("button", { name: /^Status:/ })).not.toBeInTheDocument();
  expect(screen.getByText("reached")).toBeInTheDocument();
});

it("reads a skipped ending as a tag, not a button", () => {
  renderSection({ section: ENDINGS, notes: ending("skipped"), canMark: true, onMark: vi.fn() });
  expect(screen.queryByRole("button", { name: /^Status:/ })).not.toBeInTheDocument();
  expect(screen.getByText("skipped")).toBeInTheDocument();
});

it("keeps the edit form's ending status a select (the mirror)", async () => {
  renderSection({ section: ENDINGS, notes: ending("not yet"), canMark: true, onMark: vi.fn() });
  await userEvent.click(screen.getByRole("button", { name: "Edit" }));
  expect(screen.getByLabelText("Status").tagName).toBe("SELECT");
});

it("gives a viewer who may not mark the ending status as a tag", () => {
  renderSection({ section: ENDINGS, notes: ending("reached"), canMark: false });
  expect(screen.queryByRole("button", { name: /^Status:/ })).not.toBeInTheDocument();
  expect(screen.getByText("reached")).toBeInTheDocument();
});

// 物品 and 敵人: the two plain states flip on a click, every other one is text,
// and the states that count as had or beaten are in brand ink.
const statusSection = (key, label, options) => ({
  key: "rows",
  shape: "structured",
  label: "Rows",
  scope: "catalog",
  require_any: [],
  hierarchical: false,
  fields: [
    { key: "name", label: "Name", type: "text", column: "title", options: [] },
    { key, label, type: "select", column: "status", options, default: options[0], personal: true },
  ],
});
const COLLECTED_ROWS = statusSection("collected", "Collected", [
  "not collected", "collected", "enough collected", "fully collected", "skip", "inapplicable",
]);
const BEATEN_ROWS = statusSection("beaten", "Status", ["to beat", "beaten", "cheesed", "skip"]);
const statusRow = (status) => [{ system_id: "r1", section: "rows", title: "Row", status }];

it.each([
  ["to beat", "beaten"],
  ["beaten", "to beat"],
])("flips an enemy from %s to %s with one click", async (from, to) => {
  const onMark = vi.fn();
  renderSection({ section: BEATEN_ROWS, notes: statusRow(from), canMark: true, onMark });
  await userEvent.click(screen.getByRole("button", { name: `Status: ${from}` }));
  expect(onMark).toHaveBeenCalledWith("r1", { beaten: to });
});

it.each([
  [COLLECTED_ROWS, "enough collected", true],
  [COLLECTED_ROWS, "fully collected", true],
  [COLLECTED_ROWS, "skip", false],
  [BEATEN_ROWS, "cheesed", true],
  [BEATEN_ROWS, "skip", false],
])("reads $1 as text, in brand ink: $2", (section, status, brand) => {
  renderSection({ section, notes: statusRow(status), canMark: true, onMark: vi.fn() });
  const tag = screen.getByText(status);
  expect(tag.tagName).toBe("SPAN");
  expect(screen.queryByRole("combobox")).toBeNull();
  expect(tag.classList.contains("bg-brand")).toBe(brand);
});

// 支線任務: a click moves a quest one step on, and never back.
const QUEST_ROWS = statusSection("done", "Status", [
  "to do", "in progress", "done", "missed", "skip",
]);

it.each([
  ["to do", "in progress"],
  ["in progress", "done"],
])("moves a quest from %s to %s with one click", async (from, to) => {
  const onMark = vi.fn();
  renderSection({ section: QUEST_ROWS, notes: statusRow(from), canMark: true, onMark });
  await userEvent.click(screen.getByRole("button", { name: `Status: ${from}` }));
  expect(onMark).toHaveBeenCalledWith("r1", { done: to });
});

it.each(["done", "missed", "skip"])("reads a %s quest as a tag, not a button", (status) => {
  renderSection({ section: QUEST_ROWS, notes: statusRow(status), canMark: true, onMark: vi.fn() });
  expect(screen.queryByRole("button", { name: /^Status:/ })).not.toBeInTheDocument();
  expect(screen.getByText(status)).toBeInTheDocument();
});

// 屬性&配點: three bare numbers say nothing, so each tag is named.
it("names a view_named value's tag and draws a view_accent one in brand ink", () => {
  const text = (key, label, extra) => ({ key, label, type: "text", options: [], ...extra });
  renderSection({
    section: {
      ...ENDINGS,
      fields: [
        text("name", "Stat", { column: "title" }),
        text("min_value", "Min", { view_named: true }),
        text("rec_value", "Rec", { view_named: true, view_accent: true }),
        text("region", "Region"),
      ],
    },
    notes: [
      {
        system_id: "s1",
        title: "活力",
        fields: { min_value: "19", rec_value: "26 / 33", region: "North" },
      },
    ],
  });
  expect(screen.getByText("Min 19").classList).not.toContain("bg-brand");
  expect(screen.getByText("Rec 26 / 33").classList).toContain("bg-brand");
  // The mirror: a field without the flag keeps its bare value.
  expect(screen.getByText("North")).toBeInTheDocument();
});

it("borders a status that is a button and fills one that is only read", () => {
  const { unmount } = renderSection({
    section: COLLECTED_ROWS,
    notes: statusRow("not collected"),
    canMark: true,
    onMark: vi.fn(),
  });
  const button = screen.getByRole("button", { name: /: not collected$/ });
  expect(button).toHaveClass("border-border-strong");
  expect(button).not.toHaveClass("bg-surface-3");
  unmount();

  renderSection({ section: COLLECTED_ROWS, notes: statusRow("not collected"), canMark: false });
  const tag = screen.getByText("not collected");
  expect(tag.tagName).toBe("SPAN");
  expect(tag).toHaveClass("bg-surface-3", "border-transparent");
});
