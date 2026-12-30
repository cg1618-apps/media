// Frontend: 專屬系統 Unique Systems - the card of the sections one game defines
// for itself, and the form that defines them.
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import NotesTemplate from "./NotesTemplate";
import * as api from "./api";

vi.mock("./api");

let held = new Set();
vi.mock("../../contexts/AuthContext", () => ({
  useAuth: () => ({ has: (p) => held.has(p), hasFeature: () => false }),
}));
const showToast = vi.fn();
vi.mock("../../hooks/useToast", () => ({ useToast: () => ({ showToast }) }));

const CARD = "專屬系統 Unique Systems";
const card = (key, label, group, groupLabel) => ({
  key, label, shape: "structured", scope: "catalog", require_any: [], kinds: [],
  fields: [{ key: "name", label: "Name", type: "text", column: "title", options: [] }],
  group, group_label: groupLabel, group_icon: "fa-x",
});
const GEAR = card("weapon", "Weapons", "gear", "Gear card");
const DEX = card("enemy", "Enemies", "compendium", "Dex card");
const own = (id, label, fields = [], extra = {}) => {
  const base = card(`custom:${id}`, label, "unique_systems", CARD);
  return { ...base, custom: true, fields: [...base.fields, ...fields], ...extra };
};
const FORGE = own(
  "s1",
  "Ember Forging",
  [
    { key: "f_side", label: "Side", type: "select", column: null, options: [], view_named: true },
    { key: "f_cost", label: "Cost", type: "text", column: null, options: [], view_named: true },
  ],
  { groupable_by: "f_side" },
);
const BONDS = own("s2", "Bonds");
const NOTES = [
  { system_id: "n1", section: "custom:s1", title: "Blade", sort_index: 0,
    fields: { f_side: "North", f_cost: "30" } },
];
const DEFINITION = {
  id: "s1", title: "Ember Forging", row_count: 1,
  fields: [
    { key: "f_side", label: "Side", type: "text", options: [], personal: false, group: true, removed: false },
    { key: "f_cost", label: "Cost", type: "number", options: [], personal: false, group: false, removed: false },
    { key: "f_old", label: "Old", type: "text", options: [], personal: false, group: false, removed: true },
  ],
};

beforeEach(() => {
  vi.clearAllMocks();
  held = new Set(["manage.catalog"]);
  vi.mocked(api.fetchSections).mockResolvedValue([GEAR, FORGE, BONDS, DEX]);
  vi.mocked(api.fetchNotes).mockResolvedValue(NOTES);
  vi.mocked(api.fetchUniqueSections).mockResolvedValue([DEFINITION]);
});

const show = (ownerType = "game") =>
  render(<NotesTemplate ownerType={ownerType} ownerId="g1" />);
const before = (a, b) =>
  Boolean(a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING);

describe("the card", () => {
  it("sits between 裝備 and 圖鑑 and draws rows by the game's own fields", async () => {
    show();
    const title = await screen.findByText(CARD);
    expect(before(screen.getByText("Gear card"), title)).toBe(true);
    expect(before(title, screen.getByText("Dex card"))).toBe(true);
    expect(screen.getByText("Blade")).toBeInTheDocument();
    expect(screen.getByText("North")).toBeInTheDocument();
    expect(api.fetchSections).toHaveBeenCalledWith("game", "g1");
  });

  it("steps a number that is Mine, under its field's name", async () => {
    held = new Set(["self.personal_notes"]);
    const rank = {
      key: "f_rank", label: "Rank", type: "text", column: null, options: [],
      view_named: true, personal: true, quick_edit: true,
    };
    vi.mocked(api.fetchSections).mockResolvedValue([own("s1", "Forge", [rank])]);
    vi.mocked(api.fetchNotes).mockResolvedValue([
      { system_id: "n1", section: "custom:s1", title: "Blade", fields: { f_rank: "4" } },
    ]);
    vi.mocked(api.markNote).mockResolvedValue({});
    show();
    expect(await screen.findByText(/Rank/)).toBeInTheDocument();
    await userEvent.setup().click(screen.getByRole("button", { name: "Rank: one more" }));
    await waitFor(() =>
      expect(api.markNote).toHaveBeenCalledWith("n1", { f_rank: "5" }),
    );
  });

  it("is there for an editor of a game with none, in the same place", async () => {
    vi.mocked(api.fetchSections).mockResolvedValue([GEAR, DEX]);
    show();
    const title = await screen.findByText(CARD);
    expect(before(screen.getByText("Gear card"), title)).toBe(true);
    expect(before(title, screen.getByText("Dex card"))).toBe(true);
  });

  it("is absent for a reader of a game with none, and for any other type", async () => {
    vi.mocked(api.fetchSections).mockResolvedValue([GEAR, DEX]);
    const { unmount } = show("anime");
    await screen.findByText("Gear card");
    expect(screen.queryByText(CARD)).not.toBeInTheDocument();
    unmount();
    held = new Set();
    vi.mocked(api.fetchSections).mockResolvedValue([DEX, FORGE]);
    vi.mocked(api.fetchNotes).mockResolvedValue([]);
    show();
    await waitFor(() => expect(api.fetchSections).toHaveBeenCalledTimes(2));
    expect(screen.queryByRole("button", { name: "Add section" })).not.toBeInTheDocument();
  });

  it("gives a reader the rows and no controls over the section", async () => {
    held = new Set();
    show();
    expect(await screen.findByText("Blade")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Edit section/ })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Add section" })).not.toBeInTheDocument();
  });
});

describe("defining a section", () => {
  it("sends the title and fields of a new one, then reloads", async () => {
    const user = userEvent.setup();
    vi.mocked(api.createUniqueSection).mockResolvedValue({});
    show();
    await user.click(await screen.findByRole("button", { name: "Add section" }));
    await user.type(screen.getByLabelText("Section title"), "Runes");
    await user.click(screen.getByRole("button", { name: "Add field" }));
    await user.type(screen.getByLabelText("Field name"), "Tier");
    await user.selectOptions(screen.getByLabelText("Type of Tier"), "choice");
    await user.type(screen.getByLabelText("Choices of Tier"), "Low{enter}High");
    await user.click(screen.getByRole("button", { name: "Group by" }));
    await user.click(screen.getByRole("button", { name: "Save" }));

    expect(api.createUniqueSection).toHaveBeenCalledWith("g1", {
      title: "Runes",
      fields: [
        { key: null, label: "Tier", type: "choice", options: ["Low", "High"],
          personal: false, group: true, removed: false },
      ],
    });
    await waitFor(() => expect(api.fetchSections).toHaveBeenCalledTimes(2));
    expect(screen.queryByLabelText("Section title")).not.toBeInTheDocument();
  });

  it("keeps what was typed when the server refuses", async () => {
    const user = userEvent.setup();
    vi.mocked(api.createUniqueSection).mockRejectedValue(new Error("No."));
    show();
    await user.click(await screen.findByRole("button", { name: "Add section" }));
    await user.type(screen.getByLabelText("Section title"), "Runes");
    await user.click(screen.getByRole("button", { name: "Save" }));
    await waitFor(() => expect(showToast).toHaveBeenCalledWith("error", "No."));
    expect(screen.getByLabelText("Section title")).toHaveValue("Runes");
  });

  it("hides a removed field, restores one, and fixes Mine on a saved one", async () => {
    const user = userEvent.setup();
    vi.mocked(api.updateUniqueSection).mockResolvedValue({});
    show();
    await user.click(await screen.findByRole("button", { name: "Edit section Ember Forging" }));
    await user.click(await screen.findByRole("button", { name: "Remove Cost" }));
    await user.click(screen.getByRole("button", { name: "Restore Old" }));
    for (const mine of screen.getAllByRole("button", { name: "Mine" })) {
      expect(mine).toBeDisabled();
    }
    await user.click(screen.getByRole("button", { name: "Save" }));
    const [id, sent] = vi.mocked(api.updateUniqueSection).mock.calls[0];
    expect(id).toBe("s1");
    expect(Object.fromEntries(sent.fields.map((f) => [f.key, f.removed]))).toEqual({
      f_side: false, f_cost: true, f_old: false,
    });
  });

  it("asks before deleting, naming the rows that go", async () => {
    const user = userEvent.setup();
    vi.mocked(api.deleteUniqueSection).mockResolvedValue(undefined);
    show();
    await user.click(await screen.findByRole("button", { name: "Edit section Ember Forging" }));
    await user.click(await screen.findByRole("button", { name: "Delete section" }));
    expect(api.deleteUniqueSection).not.toHaveBeenCalled();
    const ask = screen.getByText("Delete it and its 1 row?").parentElement;
    await user.click(within(ask).getByRole("button", { name: "Delete" }));
    expect(api.deleteUniqueSection).toHaveBeenCalledWith("s1");
  });

  it("moves a section among the game's own", async () => {
    const user = userEvent.setup();
    vi.mocked(api.reorderUniqueSections).mockResolvedValue({});
    show();
    expect(await screen.findByRole("button", { name: "Move up Ember Forging" })).toBeDisabled();
    await user.click(screen.getByRole("button", { name: "Move down Ember Forging" }));
    expect(api.reorderUniqueSections).toHaveBeenCalledWith("g1", ["s2", "s1"]);
  });
});
