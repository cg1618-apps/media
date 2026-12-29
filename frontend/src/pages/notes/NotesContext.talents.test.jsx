// Frontend: 天賦 Talents through the page - groups inside groups, a talent
// under a talent - and what a build is offered from them.
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import { NotesProvider } from "./NotesContext";
import { NotesGroup } from "./NotesTemplate";
import * as api from "./api";

vi.mock("./api");
vi.mock("../../contexts/AuthContext", () => ({
  useAuth: () => ({ has: () => true, hasFeature: () => true }),
}));

const field = (key, label, extra) => ({
  key,
  label,
  type: "text",
  column: null,
  options: [],
  item_fields: [],
  ...extra,
});
const base = {
  shape: "structured",
  scope: "catalog",
  require_any: [],
  group: "builds",
  group_label: "養成&流派 Builds & Growth",
};
const TALENTS = {
  ...base,
  key: "talents",
  label: "天賦 Talents",
  hierarchical: true,
  groupable_by: "group",
  nested_groups: true,
  require_any: [["name"]],
  fields: [
    field("group", "Group", {
      type: "select",
      column: "kind",
      suggest_kind_from: "talents",
    }),
    field("name", "Name", { column: "title" }),
    field("remark", "Remark", { type: "textarea", column: "content" }),
  ],
};
const BUILDS = {
  ...base,
  key: "builds_and_styles",
  label: "配裝&流派 Builds & Styles",
  hierarchical: false,
  loadout: true,
  fields: [
    field("name", "Build", { column: "title" }),
    field("talents", "天賦", {
      type: "list",
      item_fields: [
        field("type", "Type", { suggest_kind_from: "talents" }),
        field("name", "Name", { suggest_from: "talents" }),
        field("remark", "Remark"),
      ],
    }),
  ],
};
const talent = (id, title, kind, sort_index, parent_id = null) => ({
  system_id: id,
  section: "talents",
  title,
  kind,
  sort_index,
  parent_id,
  content: null,
  links: null,
  fields: null,
});

beforeEach(async () => {
  vi.mocked(api.fetchSections).mockResolvedValue([TALENTS, BUILDS]);
  vi.mocked(api.fetchNotes).mockResolvedValue([
    talent("own", "Rage", "Attack", 0),
    talent("ch", "Charge", "Attack > Heavy", 1),
    talent("combo", "Combo", null, 2, "ch"),
    talent("back", "Backstab", "Attack > Back", 3),
    talent("hp", "Regain", "Survival", 4),
  ]);
  vi.mocked(api.renameGroup).mockResolvedValue({ renamed: 1 });
  vi.mocked(api.reorderNotes).mockResolvedValue({});
  render(
    <NotesProvider ownerType="game" ownerId="g1">
      <NotesGroup groupKey="builds" />
    </NotesProvider>,
  );
  await screen.findByText("Rage");
});
afterEach(() => {
  vi.resetAllMocks();
  localStorage.clear();
});

const region = (name) => screen.getByRole("region", { name });

it("draws a group inside its group, and a talent under its talent", () => {
  expect(within(region("Attack")).getByText("Rage")).toBeInTheDocument();
  const heavy = within(region("Attack")).getByRole("region", { name: "Heavy" });
  expect(within(heavy).getByText("Charge")).toBeInTheDocument();
  expect(within(heavy).getByText("Combo")).toBeInTheDocument();
  expect(within(region("Survival")).queryByText("Charge")).toBeNull();
});

it("moves an inner group within its own, and an outer one with all it holds", async () => {
  fireEvent.keyDown(screen.getByLabelText("Reorder group Back"), { key: "ArrowUp" });
  await waitFor(() =>
    expect(api.reorderNotes).toHaveBeenLastCalledWith("game", "g1", "talents", [
      "own",
      "back",
      "ch",
      "combo",
      "hp",
    ]),
  );
});

it("moves an outer group with the groups inside it", async () => {
  fireEvent.keyDown(screen.getByLabelText("Reorder group Survival"), { key: "ArrowUp" });
  await waitFor(() =>
    expect(api.reorderNotes).toHaveBeenLastCalledWith("game", "g1", "talents", [
      "hp",
      "own",
      "ch",
      "combo",
      "back",
    ]),
  );
});

it("renames an inner group by its whole path", async () => {
  await userEvent.click(screen.getByRole("button", { name: "Rename group Heavy" }));
  const input = screen.getByLabelText("Group name");
  expect(input).toHaveValue("Heavy");
  await userEvent.clear(input);
  await userEvent.type(input, "Charged{Enter}");
  expect(api.renameGroup).toHaveBeenCalledWith(
    "game",
    "g1",
    "talents",
    "Attack > Heavy",
    "Attack > Charged",
  );
});

it("offers paths to a talent, and bare groups and the innermost one to a build", async () => {
  const names = () => screen.getAllByRole("option").map((o) => o.textContent);
  const [addTalent, addBuild] = screen.getAllByRole("button", { name: /^add$/i });
  await userEvent.click(addTalent);
  await userEvent.click(screen.getByLabelText("Group"));
  expect(names()).toEqual(["Attack", "Attack > Heavy", "Attack > Back", "Survival"]);
  await userEvent.click(screen.getByRole("button", { name: "Cancel" }));

  await userEvent.click(addBuild);
  await userEvent.click(screen.getByRole("button", { name: "+ 天賦" }));
  await userEvent.click(screen.getByLabelText("天賦 row 1 Type"));
  expect(names()).toEqual(["Attack", "Heavy", "Back", "Survival"]);
  await userEvent.click(screen.getByLabelText("天賦 row 1 Name"));
  await userEvent.click(screen.getByRole("option", { name: "Combo" }));
  expect(screen.getByLabelText("天賦 row 1 Type")).toHaveValue("Heavy");
});
