// Frontend: personal values on catalogue rows (note marks).
//
// Some values on a catalogue row are each viewer's own - an item's collected
// status and amount, an enemy's beaten, a stat's "Mine", a song's status. They
// are written through PUT /api/notes/{id}/mark (`api.markNote`), never through
// the catalogue PATCH, and they are edited inline on the row by anyone holding
// self.personal_notes, whether or not it may write the catalogue section.
//
// Every refusal below renders rows carrying personal values, so a missing
// control is the gate refusing and not an empty section; each is paired with
// the holder's mirror on the same rows.
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import NotesTemplate from "./NotesTemplate";
import * as api from "./api";

vi.mock("./api");

let held = new Set();
let features = new Set();
vi.mock("../../contexts/AuthContext", () => ({
  useAuth: () => ({
    has: (p) => held.has(p),
    hasFeature: (f) => features.has(f),
  }),
}));

const showToast = vi.fn();
vi.mock("../../hooks/useToast", () => ({ useToast: () => ({ showToast }) }));

const ITEMS = {
  key: "items",
  shape: "structured",
  label: "道具 Items",
  scope: "catalog",
  require_any: [],
  hierarchical: false,
  fields: [
    { key: "name", label: "Name", type: "text", column: "title", options: [] },
    {
      key: "collected",
      label: "Collected",
      type: "select",
      column: "status",
      options: ["not collected", "enough collected", "fully collected", "skip", "inapplicable"],
      default: "not collected",
      personal: true,
      granted: null,
      ng_resets: true,
    },
    {
      key: "has_amount",
      label: "Amount",
      type: "select",
      column: null,
      options: ["yes", "no"],
      default: "no",
      view_hidden: true,
    },
    {
      key: "amount_total",
      label: "Total",
      type: "text",
      column: null,
      options: [],
      shown_when: { field: "has_amount", value: "yes" },
    },
    {
      key: "amount_collected",
      label: "Collected amount",
      type: "text",
      column: null,
      options: [],
      personal: true,
      granted: null,
      ng_resets: true,
      shown_when: { field: "has_amount", value: "yes" },
    },
    {
      key: "ng_reset",
      label: "NG Reset",
      type: "select",
      column: null,
      options: ["yes", "no"],
      default: "no",
      view_labels: { yes: "Resets on NG" },
    },
  ],
};

const STATS = {
  key: "stats_and_points",
  shape: "structured",
  label: "屬性&配點 Stats",
  scope: "catalog",
  require_any: [],
  hierarchical: false,
  fields: [
    { key: "name", label: "Stat", type: "text", column: "title", options: [] },
    {
      key: "my_value",
      label: "Mine",
      type: "text",
      column: null,
      options: [],
      quick_edit: true,
      personal: true,
      granted: null,
    },
  ],
};

const MOD_STATUS = {
  key: "status",
  label: "Status",
  type: "select",
  column: "status",
  options: ["using", "dropped"],
  personal: true,
  granted: "mod_status",
};
const modsSection = (withStatus) => ({
  key: "mods_and_tools",
  shape: "structured",
  label: "模組&工具 Mods",
  scope: "catalog",
  require_any: [],
  hierarchical: false,
  fields: [
    { key: "name", label: "Name", type: "text", column: "title", options: [] },
    ...(withStatus ? [MOD_STATUS] : []),
  ],
});

const OP = {
  key: "op",
  shape: "music_track",
  label: "OP",
  scope: "catalog",
  kinds: [],
  default_kind: null,
  kind_category: null,
  statuses: ["Need", "Pending", "No Full Version", "Done"],
  default_status: null,
  personal_status: true,
  status_granted: "music_status",
  type_status_section: "music_status",
  type_statuses: ["All Done", "Done", "Need", "Pending", "No Full Version", "Not Done"],
  type_status_default: "Not Done",
};
const MUSIC_STATUS = {
  key: "music_status",
  shape: "text",
  label: "Music status",
  scope: "catalog",
  hidden: true,
  personal_status: true,
  status_granted: "music_status",
};

const ROWS = [
  {
    system_id: "i1",
    section: "items",
    title: "Golden Seed",
    status: "not collected",
    fields: { has_amount: "yes", amount_total: "30", ng_reset: "yes" },
    sort_index: 0,
  },
  {
    system_id: "s1",
    section: "stats_and_points",
    title: "Vigor",
    fields: { my_value: "20" },
    sort_index: 0,
  },
  { system_id: "m1", section: "mods_and_tools", title: "Seamless Co-op", status: "using", sort_index: 0 },
  { system_id: "song1", section: "op", title: "紅蓮華", status: "Need", sort_index: 0 },
  { system_id: "ms1", section: "music_status", kind: "op", status: "Not Done", sort_index: 0 },
];

beforeEach(() => {
  vi.clearAllMocks();
  vi.mocked(api.fetchSections).mockResolvedValue([
    ITEMS,
    STATS,
    modsSection(true),
    OP,
    MUSIC_STATUS,
  ]);
  vi.mocked(api.fetchNotes).mockResolvedValue(ROWS);
  vi.mocked(api.markNote).mockResolvedValue({});
  vi.mocked(api.ngReset).mockResolvedValue({ cleared: 3 });
  vi.mocked(api.updateNote).mockResolvedValue({});
  features = new Set(["music_status", "mod_status"]);
});

async function renderAs(permissions) {
  held = new Set(permissions);
  render(<NotesTemplate ownerType="game" ownerId="g1" />);
  await waitFor(() => expect(screen.getByText("Golden Seed")).toBeInTheDocument());
}

const card = (label) => within(screen.getByText(label).closest(".bg-surface"));

// A user: self.personal_notes, no manage.catalog.
const USER = ["self.list", "self.personal_notes"];

describe("a personal value is a mark", () => {
  it("flips collected with its button, through PUT mark and never the catalogue PATCH", async () => {
    await renderAs(USER);
    const items = card("道具 Items");

    await userEvent.click(items.getByRole("button", { name: "Collected: not collected" }));

    expect(api.markNote).toHaveBeenCalledTimes(1);
    expect(api.markNote).toHaveBeenCalledWith("i1", { collected: "collected" });
    expect(api.updateNote).not.toHaveBeenCalled();
  });

  it("flips collected back to not collected", async () => {
    vi.mocked(api.fetchNotes).mockResolvedValue([
      { ...ROWS[0], status: "collected" },
      ...ROWS.slice(1),
    ]);
    await renderAs(USER);
    await userEvent.click(
      card("道具 Items").getByRole("button", { name: "Collected: collected" }),
    );
    expect(api.markNote).toHaveBeenCalledWith("i1", { collected: "not collected" });
  });

  it("reads any other collect status as a tag, changed only in the edit form", async () => {
    vi.mocked(api.fetchNotes).mockResolvedValue([
      { ...ROWS[0], status: "fully collected" },
      ...ROWS.slice(1),
    ]);
    await renderAs(USER);
    const items = card("道具 Items");
    expect(items.queryByRole("button", { name: /^Collected:/ })).toBeNull();
    expect(items.getByText("fully collected")).toBeInTheDocument();
  });

  it("draws nothing for an inapplicable collect status, which the edit form still holds", async () => {
    vi.mocked(api.fetchNotes).mockResolvedValue([
      { ...ROWS[0], status: "inapplicable" },
      { ...ROWS[0], system_id: "i2", title: "Larval Tear", status: "skip", sort_index: 1 },
      ...ROWS.slice(1),
    ]);
    await renderAs(USER);
    const items = card("道具 Items");
    expect(items.getByText("Golden Seed")).toBeInTheDocument();
    expect(items.queryByText("inapplicable")).toBeNull();
    // The next row's status is still read: only this value is left out.
    expect(items.getByText("skip")).toBeInTheDocument();

    await userEvent.click(items.getAllByRole("button", { name: "Edit" })[0]);
    expect(items.getByLabelText("Collected")).toHaveValue("inapplicable");
  });

  it("edits the user's own values in the row's form, through PUT mark only", async () => {
    await renderAs(USER);
    const items = card("道具 Items");
    // The user may not write the catalogue row: Edit opens their own values
    // only, and there is nothing to delete.
    expect(items.queryByRole("button", { name: "Delete" })).toBeNull();
    await userEvent.click(items.getByRole("button", { name: "Edit" }));
    expect(items.queryByLabelText("Name")).toBeNull();

    await userEvent.selectOptions(items.getByLabelText("Collected"), "fully collected");
    await userEvent.click(items.getByRole("button", { name: "Save" }));

    expect(api.markNote).toHaveBeenCalledTimes(1);
    expect(api.markNote).toHaveBeenCalledWith("i1", { collected: "fully collected" });
    expect(api.updateNote).not.toHaveBeenCalled();
  });

  it("saves the collected amount on blur, through PUT mark", async () => {
    await renderAs(USER);
    const amount = card("道具 Items").getByLabelText("Collected amount");
    await userEvent.type(amount, "12");
    await userEvent.tab();

    expect(api.markNote).toHaveBeenCalledWith("i1", { amount_collected: "12" });
    expect(api.updateNote).not.toHaveBeenCalled();
  });

  it("saves a stat's Mine through PUT mark", async () => {
    await renderAs(USER);
    const mine = card("屬性&配點 Stats").getByLabelText("Mine");
    await userEvent.clear(mine);
    await userEvent.type(mine, "40");
    await userEvent.tab();

    expect(api.markNote).toHaveBeenCalledTimes(1);
    expect(api.markNote).toHaveBeenCalledWith("s1", { my_value: "40" });
    expect(api.updateNote).not.toHaveBeenCalled();
  });

  it("marks a song's status and the list's status under the key status", async () => {
    await renderAs(USER);
    const op = card("OP");
    await userEvent.click(op.getByRole("button", { name: "紅蓮華 status: Need" }));
    expect(api.markNote).toHaveBeenCalledWith("song1", { status: "Done" });

    await userEvent.selectOptions(op.getByLabelText("OP status"), "All Done");
    expect(api.markNote).toHaveBeenCalledWith("ms1", { status: "All Done" });

    expect(api.updateNote).not.toHaveBeenCalled();
    expect(api.createNote).not.toHaveBeenCalled();
  });
});

describe("the outcome of a write", () => {
  const editMine = async () => {
    await renderAs(USER);
    const mine = card("屬性&配點 Stats").getByLabelText("Mine");
    await userEvent.clear(mine);
    await userEvent.type(mine, "40");
    await userEvent.tab();
    return mine;
  };

  it("toasts a value saved in place", async () => {
    await editMine();
    await waitFor(() => expect(showToast).toHaveBeenCalledWith("success", "Saved"));
    expect(showToast).toHaveBeenCalledTimes(1);
  });

  it("toasts the reason when it fails, and keeps what was typed", async () => {
    vi.mocked(api.markNote).mockRejectedValue(new Error("Too long."));
    const mine = await editMine();
    await waitFor(() => expect(showToast).toHaveBeenCalledWith("error", "Too long."));
    expect(showToast).toHaveBeenCalledTimes(1);
    expect(mine).toHaveValue("40");
  });

  it("toasts nothing when the value did not change", async () => {
    await renderAs(USER);
    await userEvent.click(card("屬性&配點 Stats").getByLabelText("Mine"));
    await userEvent.tab();
    expect(api.markNote).not.toHaveBeenCalled();
    expect(showToast).not.toHaveBeenCalled();
  });

  it("toasts a delete, and one that fails", async () => {
    await renderAs(["manage.catalog"]);
    const remove = () =>
      userEvent.click(card("屬性&配點 Stats").getByRole("button", { name: "Delete" }));
    await remove();
    await waitFor(() => expect(showToast).toHaveBeenCalledWith("success", "Deleted"));

    vi.mocked(api.deleteNote).mockRejectedValueOnce(new Error("Not found"));
    await remove();
    await waitFor(() => expect(showToast).toHaveBeenCalledWith("error", "Not found"));
  });
});

describe("who edits a personal value", () => {
  it("gives a viewer without self.personal_notes no personal control, only the values", async () => {
    await renderAs(["manage.catalog"]);

    expect(screen.queryByLabelText("Collected")).toBeNull();
    expect(screen.queryByRole("button", { name: /^Collected:/ })).toBeNull();
    expect(screen.queryByLabelText("Collected amount")).toBeNull();
    expect(screen.queryByLabelText("Mine")).toBeNull();
    expect(screen.queryByRole("button", { name: /^紅蓮華 status/ })).toBeNull();
    expect(screen.queryByLabelText("OP status")).toBeNull();
    expect(screen.queryByRole("button", { name: "NG reset" })).toBeNull();
    // The rows are there and read: the refusal is the gate's.
    expect(screen.getByText("not collected")).toBeInTheDocument();
    expect(screen.getByText("Mine 20")).toBeInTheDocument();
    expect(screen.getByText("Need")).toBeInTheDocument();
  });

  it("gives the holder every personal control on the same rows (the mirror)", async () => {
    await renderAs(USER);

    expect(screen.getByRole("button", { name: "Collected: not collected" })).toBeInTheDocument();
    expect(screen.getByLabelText("Collected amount")).toBeInTheDocument();
    expect(screen.getByLabelText("Mine")).toHaveValue("20");
    expect(screen.getByRole("button", { name: "紅蓮華 status: Need" })).toBeInTheDocument();
    expect(screen.getByLabelText("OP status")).toHaveValue("Not Done");
    expect(card("模組&工具 Mods").getByLabelText("Status")).toHaveValue("using");
    expect(screen.getByRole("button", { name: "NG reset" })).toBeInTheDocument();
  });

  it("draws no control for a granted value the sections listing leaves out", async () => {
    vi.mocked(api.fetchSections).mockResolvedValue([ITEMS, modsSection(false)]);
    await renderAs(USER);

    const mods = card("模組&工具 Mods");
    expect(mods.getByText("Seamless Co-op")).toBeInTheDocument();
    expect(mods.queryByLabelText("Status")).toBeNull();
    // The ungranted value on the same page still has its control.
    expect(screen.getByRole("button", { name: "Collected: not collected" })).toBeInTheDocument();
  });

  it("draws no control for a granted value whose feature the account lacks", async () => {
    // The listing still carries both granted values, so their absence is the
    // feature check's doing; the mirror above holds both features.
    features = new Set();
    await renderAs(USER);

    expect(screen.queryByRole("button", { name: /^紅蓮華 status/ })).toBeNull();
    expect(screen.queryByLabelText("OP status")).toBeNull();
    expect(card("模組&工具 Mods").queryByLabelText("Status")).toBeNull();
    expect(screen.getByText("Need")).toBeInTheDocument();
    // The ungranted values on the same page still have their controls.
    expect(screen.getByRole("button", { name: "Collected: not collected" })).toBeInTheDocument();
    expect(screen.getByLabelText("Mine")).toHaveValue("20");
  });
});

describe("NG reset", () => {
  it("posts once for the owner after the inline confirm, and not before", async () => {
    await renderAs(USER);

    await userEvent.click(screen.getByRole("button", { name: "NG reset" }));
    expect(api.ngReset).not.toHaveBeenCalled();

    await userEvent.click(screen.getByRole("button", { name: "Reset" }));
    await waitFor(() => expect(api.ngReset).toHaveBeenCalledTimes(1));
    expect(api.ngReset).toHaveBeenCalledWith("game", "g1");
    await waitFor(() => expect(showToast).toHaveBeenCalledWith("success", expect.stringContaining("3")));
  });

  it("sends nothing when the confirm is cancelled", async () => {
    await renderAs(USER);

    await userEvent.click(screen.getByRole("button", { name: "NG reset" }));
    await userEvent.click(screen.getByRole("button", { name: "Cancel" }));

    expect(api.ngReset).not.toHaveBeenCalled();
    expect(screen.getByRole("button", { name: "NG reset" })).toBeInTheDocument();
  });

  it("is not offered on a section with nothing a new cycle resets", async () => {
    await renderAs(USER);
    expect(card("屬性&配點 Stats").queryByRole("button", { name: "NG reset" })).toBeNull();
    expect(card("道具 Items").getByRole("button", { name: "NG reset" })).toBeInTheDocument();
  });
});

describe("a catalogue edit", () => {
  it("leaves the personal fields out of the form of a viewer who cannot mark", async () => {
    await renderAs(["manage.catalog"]);
    const items = card("道具 Items");

    await userEvent.click(items.getByRole("button", { name: "Edit" }));
    expect(items.getByLabelText("Name")).toHaveValue("Golden Seed");
    expect(items.queryAllByLabelText("Collected")).toHaveLength(0);
    expect(items.queryAllByLabelText("Collected amount")).toHaveLength(0);
    await userEvent.click(items.getByRole("button", { name: "Save" }));

    expect(api.updateNote).toHaveBeenCalledTimes(1);
    const [id, payload] = vi.mocked(api.updateNote).mock.calls[0];
    expect(id).toBe("i1");
    expect(payload.title).toBe("Golden Seed");
    expect(payload).not.toHaveProperty("status");
    expect(payload.fields).toEqual({ has_amount: "yes", amount_total: "30", ng_reset: "yes" });
    expect(api.markNote).not.toHaveBeenCalled();
  });

  it("carries every value the row shows for a viewer who may mark (the mirror)", async () => {
    vi.mocked(api.fetchNotes).mockResolvedValue([
      { ...ROWS[0], fields: { ...ROWS[0].fields, amount_collected: "7" } },
      ...ROWS.slice(1),
    ]);
    await renderAs(["manage.catalog", "self.personal_notes"]);
    const items = card("道具 Items");
    await userEvent.click(items.getByRole("button", { name: "Edit" }));

    expect(items.getByLabelText("Collected")).toHaveValue("not collected");
    expect(items.getByLabelText("Total")).toHaveValue("30");
    expect(items.getByLabelText("Collected amount")).toHaveValue("7");
  });

  it("saves the catalogue through PATCH and only the changed personal values through the mark", async () => {
    await renderAs(["manage.catalog", "self.personal_notes"]);
    const items = card("道具 Items");
    await userEvent.click(items.getByRole("button", { name: "Edit" }));

    await userEvent.selectOptions(items.getByLabelText("Collected"), "enough collected");
    await userEvent.type(items.getByLabelText("Collected amount"), "12");
    await userEvent.click(items.getByRole("button", { name: "Save" }));

    await waitFor(() => expect(api.markNote).toHaveBeenCalledTimes(1));
    const [id, payload] = vi.mocked(api.updateNote).mock.calls[0];
    expect(id).toBe("i1");
    expect(payload).not.toHaveProperty("status");
    expect(payload.fields).toEqual({ has_amount: "yes", amount_total: "30", ng_reset: "yes" });
    expect(api.markNote).toHaveBeenCalledWith("i1", {
      collected: "enough collected",
      amount_collected: "12",
    });
  });

  it("writes no mark when no personal value changed", async () => {
    await renderAs(["manage.catalog", "self.personal_notes"]);
    const items = card("道具 Items");
    await userEvent.click(items.getByRole("button", { name: "Edit" }));
    await userEvent.click(items.getByRole("button", { name: "Save" }));

    await waitFor(() => expect(api.updateNote).toHaveBeenCalledTimes(1));
    expect(api.markNote).not.toHaveBeenCalled();
  });

  it("clears a personal value emptied in the form", async () => {
    vi.mocked(api.fetchNotes).mockResolvedValue([
      { ...ROWS[0], fields: { ...ROWS[0].fields, amount_collected: "7" } },
      ...ROWS.slice(1),
    ]);
    await renderAs(["manage.catalog", "self.personal_notes"]);
    const items = card("道具 Items");
    await userEvent.click(items.getByRole("button", { name: "Edit" }));
    await userEvent.clear(items.getByLabelText("Collected amount"));
    await userEvent.click(items.getByRole("button", { name: "Save" }));

    await waitFor(() => expect(api.markNote).toHaveBeenCalledWith("i1", { amount_collected: null }));
  });

  it("carries a stat's Mine in its edit form, and saves a change through the mark", async () => {
    await renderAs(["manage.catalog", "self.personal_notes"]);
    const stats = card("屬性&配點 Stats");
    await userEvent.click(stats.getByRole("button", { name: "Edit" }));
    // The row's inline control is replaced by the form, so this is the form's.
    const mine = stats.getByLabelText("Mine");
    expect(mine).toHaveValue("20");
    await userEvent.clear(mine);
    await userEvent.type(mine, "35");
    await userEvent.click(stats.getByRole("button", { name: "Save" }));

    await waitFor(() => expect(api.markNote).toHaveBeenCalledWith("s1", { my_value: "35" }));
    expect(vi.mocked(api.updateNote).mock.calls[0][1].fields).toBeNull();
  });

  it("asks no Mine in the edit form of a viewer who cannot mark", async () => {
    await renderAs(["manage.catalog"]);
    const stats = card("屬性&配點 Stats");
    await userEvent.click(stats.getByRole("button", { name: "Edit" }));
    expect(stats.getByLabelText("Stat")).toHaveValue("Vigor");
    expect(stats.queryByLabelText("Mine")).toBeNull();
  });
});

describe("a stat's Mine steps with − and +", () => {
  const withMine = (value) =>
    vi.mocked(api.fetchNotes).mockResolvedValue(
      ROWS.map((r) => (r.system_id === "s1" ? { ...r, fields: { my_value: value } } : r)),
    );
  const stats = () => card("屬性&配點 Stats");
  const plus = () => stats().getByRole("button", { name: "Mine: one more" });
  const minus = () => stats().getByRole("button", { name: "Mine: one less" });
  const sent = () => vi.mocked(api.markNote).mock.calls.map(([, values]) => values.my_value);

  it("adds and takes one, through PUT mark", async () => {
    await renderAs(USER);
    await userEvent.click(plus());
    await waitFor(() => expect(api.markNote).toHaveBeenLastCalledWith("s1", { my_value: "21" }));
    // The mocked reload still answers 20, so the next step starts there.
    await waitFor(() => expect(api.fetchNotes).toHaveBeenCalledTimes(2));
    await userEvent.click(minus());
    await waitFor(() => expect(api.markNote).toHaveBeenLastCalledWith("s1", { my_value: "19" }));
    expect(api.updateNote).not.toHaveBeenCalled();
  });

  it("counts every tap made before the first is saved, one write at a time", async () => {
    await renderAs(USER);
    let finish;
    vi.mocked(api.markNote).mockImplementationOnce(
      () => new Promise((resolve) => (finish = () => resolve({}))),
    );
    await userEvent.click(plus());
    await userEvent.click(plus());
    await userEvent.click(plus());
    expect(sent()).toEqual(["21"]);
    finish();
    await waitFor(() => expect(sent()).toEqual(["21", "22", "23"]));
  });

  it("steps from a number just typed, not from the saved one", async () => {
    await renderAs(USER);
    vi.mocked(api.markNote).mockImplementationOnce(
      () => new Promise((resolve) => setTimeout(() => resolve({}), 50)),
    );
    const mine = stats().getByLabelText("Mine");
    await userEvent.clear(mine);
    await userEvent.type(mine, "40");
    await userEvent.click(plus());
    await waitFor(() => expect(sent()).toEqual(["40", "41"]));
  });

  it("starts a blank value from zero, with − off", async () => {
    withMine(null);
    await renderAs(USER);
    expect(minus()).toBeDisabled();
    await userEvent.click(plus());
    await waitFor(() => expect(sent()).toEqual(["1"]));
  });

  it("offers no step on a value that is not a number", async () => {
    withMine("40/60");
    await renderAs(USER);
    expect(plus()).toBeDisabled();
    expect(minus()).toBeDisabled();
  });

  it("reads as a tag with no steps for a viewer who cannot mark", async () => {
    await renderAs(["manage.catalog"]);
    expect(stats().getByText(/Mine\s*20/)).toBeInTheDocument();
    expect(stats().queryByRole("button", { name: /^Mine:/ })).toBeNull();
  });
});

describe("an item's amount", () => {
  const withItem = (fields) =>
    vi.mocked(api.fetchNotes).mockResolvedValue([{ ...ROWS[0], fields }, ...ROWS.slice(1)]);

  it("reads as collected/total with no label, the collected half editable", async () => {
    // No ng_reset on the row, so a "yes" tag could only be has_amount's.
    withItem({ has_amount: "yes", amount_total: "30" });
    await renderAs(USER);
    const items = card("道具 Items");
    expect(items.getByLabelText("Collected amount")).toBeInTheDocument();
    expect(items.getByText("/30")).toBeInTheDocument();
    expect(items.queryByText(/Total/)).toBeNull();
    // has_amount steers; it is never drawn as a tag of its own.
    expect(items.queryByText("yes")).toBeNull();
  });

  it("steps the collected amount with − and +, by whole numbers up to the total", async () => {
    withItem({ has_amount: "yes", amount_total: "30", amount_collected: "7" });
    await renderAs(USER);
    const items = card("道具 Items");
    await userEvent.click(items.getByRole("button", { name: "Collected amount: one more" }));
    expect(api.markNote).toHaveBeenLastCalledWith("i1", { amount_collected: "8" });
    await userEvent.click(items.getByRole("button", { name: "Collected amount: one less" }));
    expect(api.markNote).toHaveBeenLastCalledWith("i1", { amount_collected: "6" });
    expect(api.updateNote).not.toHaveBeenCalled();
  });

  it("stops + at the total and − at zero", async () => {
    withItem({ has_amount: "yes", amount_total: "30", amount_collected: "30" });
    await renderAs(USER);
    await userEvent.click(
      card("道具 Items").getByRole("button", { name: "Collected amount: one more" }),
    );
    expect(api.markNote).toHaveBeenLastCalledWith("i1", { amount_collected: "30" });
  });

  it("starts a blank amount from zero, with − off", async () => {
    withItem({ has_amount: "yes", amount_total: "30" });
    await renderAs(USER);
    const items = card("道具 Items");
    expect(items.getByRole("button", { name: "Collected amount: one less" })).toBeDisabled();
    await userEvent.click(items.getByRole("button", { name: "Collected amount: one more" }));
    expect(api.markNote).toHaveBeenLastCalledWith("i1", { amount_collected: "1" });
  });

  it("offers no step on an amount that is not a number", async () => {
    withItem({ has_amount: "yes", amount_total: "30", amount_collected: "most" });
    await renderAs(USER);
    const items = card("道具 Items");
    expect(items.getByRole("button", { name: "Collected amount: one more" })).toBeDisabled();
    expect(items.getByRole("button", { name: "Collected amount: one less" })).toBeDisabled();
  });

  it("reads as one tag for a viewer who cannot mark", async () => {
    await renderAs(["manage.catalog"]);
    expect(card("道具 Items").getByText("–/30")).toBeInTheDocument();
    expect(card("道具 Items").queryByRole("button", { name: /one more/ })).toBeNull();
  });

  it("is not drawn on a row whose has_amount is no or missing", async () => {
    // The same row and total as the mirror above, so the absence is has_amount's.
    for (const fields of [{ amount_total: "30" }, { has_amount: "no", amount_total: "30" }]) {
      withItem(fields);
      const { unmount } = render(<NotesTemplate ownerType="game" ownerId="g1" />);
      held = new Set(USER);
      await waitFor(() => expect(screen.getByText("Golden Seed")).toBeInTheDocument());
      const items = card("道具 Items");
      expect(items.queryByLabelText("Collected amount")).toBeNull();
      expect(items.queryByText(/30/)).toBeNull();
      // The collect status is still drawn: the row's personal values are there.
      expect(items.getByRole("button", { name: "Collected: not collected" })).toBeInTheDocument();
      unmount();
    }
  });
});

describe("creating an item", () => {
  const CURATOR = ["manage.catalog", "self.personal_notes"];

  async function openDraft(permissions) {
    vi.mocked(api.fetchNotes).mockResolvedValue(ROWS.slice(1));
    vi.mocked(api.createNote).mockResolvedValue({ system_id: "new1" });
    held = new Set(permissions);
    render(<NotesTemplate ownerType="game" ownerId="g1" />);
    await waitFor(() => expect(screen.getByText("Vigor")).toBeInTheDocument());
    await userEvent.click(card("道具 Items").getByRole("button", { name: "Add" }));
  }

  it("asks for the total only once Amount says yes", async () => {
    await openDraft(CURATOR);
    expect(screen.getByLabelText("Amount")).toHaveValue("no");
    expect(screen.queryByLabelText("Total")).toBeNull();
    expect(screen.queryByLabelText("Collected amount")).toBeNull();

    await userEvent.selectOptions(screen.getByLabelText("Amount"), "yes");
    expect(screen.getByLabelText("Total")).toBeInTheDocument();
    expect(screen.getByLabelText("Collected amount")).toBeInTheDocument();
  });

  it("opens a new row's NG Reset on no", async () => {
    await openDraft(CURATOR);
    expect(screen.getByLabelText("NG Reset")).toHaveValue("no");
  });

  it("picks the collect status and amount, written as a mark after the create", async () => {
    await openDraft(CURATOR);
    await userEvent.type(screen.getByLabelText("Name"), "Rune");
    await userEvent.selectOptions(screen.getByLabelText("Collected"), "enough collected");
    await userEvent.selectOptions(screen.getByLabelText("Amount"), "yes");
    await userEvent.type(screen.getByLabelText("Total"), "12");
    await userEvent.type(screen.getByLabelText("Collected amount"), "4");
    await userEvent.click(screen.getByRole("button", { name: "Save" }));

    await waitFor(() => expect(api.markNote).toHaveBeenCalledTimes(1));
    const [payload] = vi.mocked(api.createNote).mock.calls[0];
    expect(payload.title).toBe("Rune");
    expect(payload).not.toHaveProperty("status");
    expect(payload.fields).toEqual({ has_amount: "yes", amount_total: "12", ng_reset: "no" });
    expect(api.markNote).toHaveBeenCalledWith("new1", {
      collected: "enough collected",
      amount_collected: "4",
    });
  });

  it("writes no mark when only the defaults were left", async () => {
    await openDraft(CURATOR);
    await userEvent.type(screen.getByLabelText("Name"), "Rune");
    await userEvent.click(screen.getByRole("button", { name: "Save" }));

    await waitFor(() => expect(api.createNote).toHaveBeenCalledTimes(1));
    expect(api.markNote).not.toHaveBeenCalled();
  });

  it("does not ask a viewer who cannot mark for a collect status (the mirror is above)", async () => {
    await openDraft(["manage.catalog"]);
    expect(screen.getByLabelText("Name")).toBeInTheDocument();
    expect(screen.queryByLabelText("Collected")).toBeNull();
  });
});

describe("an item's edit form", () => {
  it("names every select and the two amounts beside their inputs, and nothing else", async () => {
    await renderAs(["manage.catalog", "self.personal_notes"]);
    const items = card("道具 Items");
    await userEvent.click(items.getByRole("button", { name: "Edit" }));
    const labels = [...document.querySelectorAll("[data-form-label]")].map(
      (l) => l.textContent,
    );
    expect(labels).toEqual(["Collected", "Amount", "Total", "Collected amount", "NG Reset"]);
    // The name, a free-text field, carries its name as its placeholder only.
    expect(items.getByLabelText("Name")).toHaveAttribute("placeholder", "Name");
  });
});

describe("an item's NG Reset", () => {
  const withItem = (fields) =>
    vi.mocked(api.fetchNotes).mockResolvedValue([{ ...ROWS[0], fields }, ...ROWS.slice(1)]);

  it("reads \"Resets on NG\" on a row that says yes, last on its line", async () => {
    withItem({ has_amount: "yes", amount_total: "30", ng_reset: "yes" });
    await renderAs(USER);
    const flag = card("道具 Items").getByText("Resets on NG");
    expect(flag.className).toContain("ml-auto");
    expect(flag.parentElement.lastElementChild).toBe(flag);
    expect(card("道具 Items").queryByText("yes")).toBeNull();
  });

  it("reads nothing on a row that does not reset, said or by default (the mirror)", async () => {
    for (const fields of [{ ng_reset: "no" }, {}]) {
      withItem(fields);
      const { unmount } = render(<NotesTemplate ownerType="game" ownerId="g1" />);
      held = new Set(USER);
      await waitFor(() => expect(screen.getByText("Golden Seed")).toBeInTheDocument());
      const items = card("道具 Items");
      expect(items.queryByText("Resets on NG")).toBeNull();
      expect(items.queryByText("no")).toBeNull();
      unmount();
    }
  });

});
