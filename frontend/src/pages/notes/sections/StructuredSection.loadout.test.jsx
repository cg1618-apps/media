// Frontend: 配裝&流派 Builds & Styles, whose lists read as one build and whose
// rows are suggested from the game's own notes.
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, it, vi } from "vitest";

import StructuredSection from "./StructuredSection";

const text = (key, label, extra = {}) => ({
  key,
  label,
  type: "text",
  column: null,
  options: [],
  item_fields: [],
  ...extra,
});
const gear = (key, label, source) => ({
  ...text(key, label),
  type: "list",
  item_fields: [
    text("type", "Type", { suggest_kind_from: source }),
    text("name", "Name", { suggest_from: source }),
    text("remark", "Remark"),
  ],
});
const BUILDS = {
  key: "builds_and_styles",
  shape: "structured",
  label: "配裝&流派 Builds & Styles",
  require_any: [],
  hierarchical: false,
  groupable_by: "style",
  loadout: true,
  fields: [
    text("style", "Style", {
      type: "select",
      column: "kind",
      suggest_kind_from: "builds_and_styles",
    }),
    text("name", "Build", { column: "title" }),
    {
      ...text("stats", "Stats"),
      type: "list",
      item_fields: [
        text("name", "Stat", { suggest_from: "stats_and_points" }),
        text("min_value", "Min"),
        text("rec_value", "Rec"),
      ],
    },
    gear("armor", "Armor", "equipment"),
    gear("weapons", "Weapons", "weapons"),
  ],
};
const build = (id, title, kind, fields) => ({
  system_id: id,
  section: "builds_and_styles",
  title,
  kind,
  fields,
});

const renderBuilds = (props = {}) =>
  render(
    <StructuredSection
      section={BUILDS}
      notes={[]}
      canWrite
      onCreate={() => {}}
      onUpdate={() => {}}
      onDelete={() => {}}
      onReorder={() => {}}
      sectionTitles={{ weapons: ["Katana", "Mystery"], stats_and_points: ["Vigor"] }}
      sectionKinds={{
        weapons: { own: ["刀"], others: ["刀"], byTitle: { Katana: "刀" } },
        builds_and_styles: { own: ["技巧"], others: ["技巧"], byTitle: {} },
      }}
      {...props}
    />,
  );

const openAdd = () => userEvent.click(screen.getByRole("button", { name: /^add$/i }));

it("groups builds by style, the ones with none last", () => {
  renderBuilds({
    notes: [
      build("1", "Plain", null, null),
      build("2", "Blade", "技巧", { weapons: [{ name: "Katana" }] }),
    ],
  });
  expect(screen.getByRole("button", { name: "Group by style" })).toHaveAttribute(
    "aria-pressed",
    "true",
  );
  expect(
    screen.getAllByTestId("group-header").map((h) => within(h).getByRole("heading").textContent),
  ).toEqual(["技巧", "No style"]);
});

it("draws the lists as one loadout, leaving out a column nothing fills", () => {
  renderBuilds({
    notes: [
      build("1", "Full", null, {
        stats: [{ name: "Vigor", min_value: "20", rec_value: "30" }],
        weapons: [{ type: "刀", name: "Katana", remark: "main" }],
      }),
    ],
  });
  expect(screen.getByRole("list", { name: "Stats" })).toHaveTextContent("Vigor20→ 30");
  const weapons = screen.getByRole("region", { name: "Weapons" });
  expect(within(weapons).getByText("刀")).toBeInTheDocument();
  expect(within(weapons).getByText("main")).toBeInTheDocument();
  expect(screen.getByText("Remark")).toBeInTheDocument();
  expect(screen.queryByRole("region", { name: "Armor" })).toBeNull();
});

it("shows a build of one bare weapon as its name alone", () => {
  renderBuilds({
    notes: [build("1", "Bare", null, { weapons: [{ name: "方舟劍聖" }] })],
  });
  expect(screen.getByText("方舟劍聖")).toBeInTheDocument();
  expect(screen.queryByText("Type")).toBeNull();
  expect(screen.queryByText("Remark")).toBeNull();
});

it("keeps an unused list to a button, and suggests types from the notes", async () => {
  renderBuilds();
  await openAdd();
  expect(screen.queryByLabelText("Weapons row 1 Type")).toBeNull();
  await userEvent.click(screen.getByRole("button", { name: "+ Weapons" }));
  expect(screen.queryByRole("button", { name: "+ Weapons" })).toBeNull();
  expect(screen.getByRole("button", { name: "+ Armor" })).toBeInTheDocument();

  await userEvent.click(screen.getByLabelText("Weapons row 1 Type"));
  expect(screen.getByRole("option", { name: "刀" })).toBeInTheDocument();
  await userEvent.click(screen.getByLabelText("Style"));
  expect(screen.getByRole("option", { name: "技巧" })).toBeInTheDocument();
});

it("fills in the type of a picked name, and saves both", async () => {
  const onCreate = vi.fn();
  renderBuilds({ onCreate });
  await openAdd();
  await userEvent.click(screen.getByRole("button", { name: "+ Weapons" }));
  await userEvent.click(screen.getByLabelText("Weapons row 1 Name"));
  await userEvent.click(screen.getByRole("option", { name: "Katana" }));
  expect(screen.getByLabelText("Weapons row 1 Type")).toHaveValue("刀");
  await userEvent.click(screen.getByRole("button", { name: "Save" }));
  expect(onCreate).toHaveBeenCalledWith(
    expect.objectContaining({
      fields: { weapons: [{ type: "刀", name: "Katana", remark: "" }] },
    }),
  );
});

it("leaves the typed type alone when the picked name has none", async () => {
  renderBuilds();
  await openAdd();
  await userEvent.click(screen.getByRole("button", { name: "+ Weapons" }));
  await userEvent.type(screen.getByLabelText("Weapons row 1 Type"), "槍");
  await userEvent.click(screen.getByLabelText("Weapons row 1 Name"));
  await userEvent.click(screen.getByRole("option", { name: "Mystery" }));
  expect(screen.getByLabelText("Weapons row 1 Name")).toHaveValue("Mystery");
  expect(screen.getByLabelText("Weapons row 1 Type")).toHaveValue("槍");
});
