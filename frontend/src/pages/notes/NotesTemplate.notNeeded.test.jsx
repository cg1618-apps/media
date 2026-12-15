// Frontend: tests for a game's note sections marked Not needed - left out of
// the detail page (`hiddenSections`), and toggled on the Modify page
// (`notNeeded` with `onNotNeededChange`).
import { fireEvent, render, screen, waitFor } from "@testing-library/react";

import { NotesProvider } from "./NotesContext";
import NotesTemplate, { NotesBlocks, NotesGroup } from "./NotesTemplate";
import * as api from "./api";

vi.mock("./api");
vi.mock("../../contexts/AuthContext", () => ({
  useAuth: () => ({ has: (p) => p === "manage.catalog" }),
}));

const SECTIONS = [
  { key: "remark", shape: "text_links", label: "Remark", kinds: [], scope: "catalog" },
  {
    key: "lore",
    shape: "text_links",
    label: "Lore",
    kinds: [],
    scope: "catalog",
    group: "worldbuilding",
    group_label: "世界觀 Worldbuilding",
  },
  {
    key: "timeline",
    shape: "text_links",
    label: "Timeline",
    kinds: [],
    scope: "catalog",
    group: "worldbuilding",
    group_label: "世界觀 Worldbuilding",
  },
  {
    key: "todo_now",
    shape: "text_links",
    label: "Doing now",
    kinds: [],
    scope: "catalog",
    group: "todo",
    group_label: "待辦 Todo",
  },
];

// Every section holds a row, so no card opens collapsed over what is tested.
const NOTES = SECTIONS.map((s, i) => ({
  system_id: `n${i}`,
  section: s.key,
  content: `${s.key} row`,
  sort_index: 0,
}));

beforeEach(() => {
  vi.mocked(api.fetchSections).mockResolvedValue(SECTIONS);
  vi.mocked(api.fetchNotes).mockResolvedValue(NOTES);
});

const renderDetail = (hiddenSections) =>
  render(
    <NotesProvider ownerType="game" ownerId="g1" hiddenSections={hiddenSections}>
      <NotesGroup groupKey="todo" />
      <NotesBlocks hideGroups={["todo"]} />
    </NotesProvider>,
  );

describe("the detail page", () => {
  it("leaves out a section marked not needed", async () => {
    renderDetail(["lore"]);
    await waitFor(() => expect(screen.getByText("Timeline")).toBeInTheDocument());
    expect(screen.queryByText("Lore")).not.toBeInTheDocument();
    expect(screen.queryByText("lore row")).not.toBeInTheDocument();
    expect(screen.getByText("世界觀 Worldbuilding")).toBeInTheDocument();
  });

  it("leaves out a card whose every section is marked", async () => {
    renderDetail(["lore", "timeline"]);
    await waitFor(() => expect(screen.getByText("Remark")).toBeInTheDocument());
    expect(screen.queryByText("世界觀 Worldbuilding")).not.toBeInTheDocument();
  });

  it("leaves out a group drawn elsewhere, and the Notes card, when marked", async () => {
    renderDetail(["todo_now", "remark"]);
    await waitFor(() => expect(screen.getByText("Lore")).toBeInTheDocument());
    expect(screen.queryByText("Doing now")).not.toBeInTheDocument();
    expect(screen.queryByText("Notes")).not.toBeInTheDocument();
  });

  it("draws no Not needed toggle", async () => {
    renderDetail([]);
    await waitFor(() => expect(screen.getByText("Lore")).toBeInTheDocument());
    expect(screen.queryByRole("button", { name: /Not needed/ })).not.toBeInTheDocument();
  });
});

describe("the Modify page", () => {
  it("keeps a marked section and shows it pressed", async () => {
    render(
      <NotesTemplate
        ownerType="game"
        ownerId="g1"
        notNeeded={["lore"]}
        onNotNeededChange={() => {}}
      />,
    );
    const lore = await screen.findByRole("button", { name: "Lore: Not needed" });
    expect(lore).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByText("lore row")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Timeline: Not needed" })).toHaveAttribute(
      "aria-pressed",
      "false",
    );
  });

  it("toggles a section's mark", async () => {
    const onNotNeededChange = vi.fn();
    render(
      <NotesTemplate
        ownerType="game"
        ownerId="g1"
        notNeeded={["lore"]}
        onNotNeededChange={onNotNeededChange}
      />,
    );
    fireEvent.click(await screen.findByRole("button", { name: "Timeline: Not needed" }));
    expect(onNotNeededChange).toHaveBeenCalledWith("timeline", true);
    fireEvent.click(screen.getByRole("button", { name: "Lore: Not needed" }));
    expect(onNotNeededChange).toHaveBeenCalledWith("lore", false);
  });

  it("draws no toggle without the change handler", async () => {
    render(<NotesTemplate ownerType="game" ownerId="g1" notNeeded={["lore"]} />);
    await waitFor(() => expect(screen.getByText("Lore")).toBeInTheDocument());
    expect(screen.queryByRole("button", { name: /Not needed/ })).not.toBeInTheDocument();
  });
});
