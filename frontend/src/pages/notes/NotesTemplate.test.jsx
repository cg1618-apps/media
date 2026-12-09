// Frontend: tests for NotesTemplate - which registry sections it draws, and
// where: the Notes card, a group card, or a card of its own.
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";

import NotesTemplate from "./NotesTemplate";
import * as api from "./api";

vi.mock("./api");
// A catalogue writer: these sections have catalogue scope, so their write
// controls follow manage.catalog. It also keeps personal values
// (self.personal_notes), so a song list's own status is a select.
vi.mock("../../contexts/AuthContext", () => ({
  useAuth: () => ({
    has: (p) => p === "manage.catalog" || p === "self.personal_notes",
  }),
}));

const SECTIONS = [
  { key: "remark", shape: "text_links", label: "Remark", kinds: [] },
  { key: "overview", shape: "text", label: "Overview", kinds: [] },
  { key: "trivia", shape: "text", label: "Trivia", kinds: [] },
];

const NOTES = [
  { system_id: "n1", section: "remark", content: "keep me", sort_index: 0 },
  { system_id: "n2", section: "overview", content: "an overview", sort_index: 0 },
];

beforeEach(() => {
  vi.mocked(api.fetchSections).mockResolvedValue(SECTIONS);
  vi.mocked(api.fetchNotes).mockResolvedValue(NOTES);
});

const renderTemplate = (props = {}) =>
  render(
    <NotesTemplate ownerType="anime" ownerId="abc" {...props} />,
  );

describe("NotesTemplate sections", () => {
  it("renders every registry section", async () => {
    renderTemplate();
    await waitFor(() => expect(screen.getByText("Remark")).toBeInTheDocument());
    expect(screen.getByText("Overview")).toBeInTheDocument();
    expect(screen.getByText("Trivia")).toBeInTheDocument();
  });

  // 備註 Remark is a list like any other: its row is drawn as an item, not
  // loaded into a single editable box.
  it("draws a remark row as a list item", async () => {
    renderTemplate();
    await waitFor(() => expect(screen.getByText("keep me")).toBeInTheDocument());
    expect(screen.queryByDisplayValue("keep me")).not.toBeInTheDocument();
  });
});

// Grouping: sections sharing a `group` render inside one card BESIDE the Notes
// card, not within it, and every ungrouped section stays inside Notes.
const GROUPED = [
  { key: "overview", shape: "text", label: "Overview", kinds: [] },
  {
    key: "op",
    shape: "music_track",
    label: "OP",
    kinds: ["normal"],
    default_kind: "normal",
    statuses: ["Need"],
    group: "music",
    group_label: "音樂 Music",
    group_icon: "fa-music",
  },
  {
    key: "ed",
    shape: "music_track",
    label: "ED",
    kinds: ["normal"],
    default_kind: "normal",
    statuses: ["Need"],
    group: "music",
    group_label: "音樂 Music",
    group_icon: "fa-music",
  },
  { key: "trivia", shape: "text", label: "Trivia", kinds: [] },
];

describe("NotesTemplate groups", () => {
  beforeEach(() => {
    vi.mocked(api.fetchSections).mockResolvedValue(GROUPED);
    // Both cards need a row: an empty card opens collapsed, which would hide
    // the very sections these tests are placing.
    vi.mocked(api.fetchNotes).mockResolvedValue([
      { system_id: "m1", section: "op", title: "紅蓮華", status: "Need" },
      { system_id: "o1", section: "overview", content: "an overview" },
    ]);
  });

  it("renders one group card holding its sections, once", async () => {
    renderTemplate();
    await waitFor(() =>
      expect(screen.getByText("音樂 Music")).toBeInTheDocument(),
    );
    expect(screen.getAllByText("音樂 Music")).toHaveLength(1);
    expect(screen.getByText("OP")).toBeInTheDocument();
    expect(screen.getByText("ED")).toBeInTheDocument();
    // A grouped row still renders through its shape component.
    expect(screen.getByText("紅蓮華")).toBeInTheDocument();
  });

  it("leaves ungrouped sections outside the card", async () => {
    renderTemplate();
    // Wait for the group label this test reaches for, not for a section that
    // may paint a tick earlier - see the collapse-when-empty test below.
    await waitFor(() =>
      expect(screen.getByText("音樂 Music")).toBeInTheDocument(),
    );
    const group = screen.getByText("音樂 Music").closest("div.bg-surface");
    expect(group).not.toBeNull();
    expect(group.textContent).not.toContain("Trivia");
    expect(screen.getByText("Trivia")).toBeInTheDocument();
  });

  it("renders the group card beside the Notes card, not inside it", async () => {
    renderTemplate();
    await waitFor(() =>
      expect(screen.getByText("音樂 Music")).toBeInTheDocument(),
    );
    const notesCard = screen.getByText("Notes").closest("div.bg-surface");
    expect(notesCard.textContent).not.toContain("音樂 Music");
    expect(notesCard.textContent).toContain("Overview");
    // Peers under one parent, so the page lays them out with equal weight.
    const groupCard = screen.getByText("音樂 Music").closest("div.bg-surface");
    // Each card sits in its own contents anchor (TocSection); the anchors are
    // the siblings.
    expect(groupCard.closest("[data-toc]").parentElement).toBe(
      notesCard.closest("[data-toc]").parentElement,
    );
  });
});

describe("NotesTemplate contents labels", () => {
  beforeEach(() => {
    vi.mocked(api.fetchSections).mockResolvedValue([
      { key: "overview", shape: "text", label: "Overview", kinds: [] },
      {
        key: "op",
        shape: "text",
        label: "OP",
        kinds: [],
        group: "music",
        group_label: "音樂 Music",
        group_icon: "fa-music",
      },
      {
        key: "resources",
        shape: "text",
        label: "資源 Resources",
        kinds: [],
        standalone: true,
      },
    ]);
    vi.mocked(api.fetchNotes).mockResolvedValue([
      { system_id: "o1", section: "overview", content: "an overview" },
    ]);
  });

  it("lists group and standalone cards by their Chinese name only", async () => {
    const { container } = renderTemplate();
    await waitFor(() =>
      expect(screen.getByText("資源 Resources")).toBeInTheDocument(),
    );
    const labels = Array.from(container.querySelectorAll("[data-toc]")).map((el) =>
      el.getAttribute("data-toc"),
    );
    expect(labels).toEqual(["Notes", "音樂", "資源"]);
    // The card keeps its whole label; only the contents shorten it.
    expect(screen.getByText("音樂 Music")).toBeInTheDocument();
  });
});

// Standalone: a section that names no group but sets `standalone` renders as
// its own top-level card. Resources and Questions each stand alone, so wrapping
// either in a GroupCard would stack its label in two headers.
const STANDALONE = [
  { key: "overview", shape: "text", label: "Overview", kinds: [] },
  {
    key: "op",
    shape: "text",
    label: "OP",
    kinds: [],
    group: "music",
    group_label: "音樂 Music",
    group_icon: "fa-music",
  },
  {
    key: "resources",
    shape: "text",
    label: "Resources",
    kinds: [],
    standalone: true,
  },
];

describe("NotesTemplate standalone sections", () => {
  beforeEach(() => {
    vi.mocked(api.fetchSections).mockResolvedValue(STANDALONE);
    // A row in the Notes card, so it does not open collapsed over Overview.
    vi.mocked(api.fetchNotes).mockResolvedValue([
      { system_id: "o1", section: "overview", content: "an overview" },
    ]);
  });

  it("renders a standalone section outside the Notes card and outside every group", async () => {
    renderTemplate();
    await waitFor(() =>
      expect(screen.getByText("音樂 Music")).toBeInTheDocument(),
    );
    expect(screen.getAllByText("Resources")).toHaveLength(1);
    const notesCard = screen.getByText("Notes").closest("div.bg-surface");
    expect(notesCard.textContent).toContain("Overview");
    expect(notesCard.textContent).not.toContain("Resources");
    const groupCard = screen.getByText("音樂 Music").closest("div.bg-surface");
    expect(groupCard.textContent).not.toContain("Resources");
  });

  it("renders it as a peer of the Notes and group cards", async () => {
    renderTemplate();
    await waitFor(() =>
      expect(screen.getByText("Resources")).toBeInTheDocument(),
    );
    const notesCard = screen.getByText("Notes").closest("div.bg-surface");
    const solo = screen.getByText("Resources").closest("div.bg-surface");
    expect(solo.closest("[data-toc]").parentElement).toBe(
      notesCard.closest("[data-toc]").parentElement,
    );
  });
});

// Collapse defaults: a card with no rows opens collapsed, so a page of mostly
// empty sections reads as a list of headers instead of a wall of "No entries.".
// The header always renders - only the body is hidden - which is why every
// assertion below is about the body, not the label.
describe("NotesTemplate collapse-when-empty", () => {
  const COLLAPSE = [
    { key: "overview", shape: "text", label: "Overview", kinds: [] },
    { key: "trivia", shape: "text", label: "Trivia", kinds: [] },
    {
      key: "op",
      shape: "text",
      label: "OP",
      kinds: [],
      group: "music",
      group_label: "音樂 Music",
      group_icon: "fa-music",
    },
  ];

  beforeEach(() => {
    vi.mocked(api.fetchSections).mockResolvedValue(COLLAPSE);
  });

  it("collapses an empty section and leaves a filled one open", async () => {
    vi.mocked(api.fetchNotes).mockResolvedValue([
      { system_id: "n1", section: "overview", content: "an overview" },
    ]);
    renderTemplate();
    await waitFor(() =>
      expect(screen.getByText("an overview")).toBeInTheDocument(),
    );
    // Trivia has no rows, so its "No entries." hint stays behind the header.
    const trivia = screen.getByText("Trivia").closest("div.bg-surface");
    expect(trivia.textContent).not.toContain("No entries.");
  });

  it("collapses the Notes card and the group card when both are empty", async () => {
    vi.mocked(api.fetchNotes).mockResolvedValue([]);
    renderTemplate();
    // Wait for the GROUP card, not for "Notes". The two cards are siblings
    // rendered from one sections fetch, and the Notes header can paint a tick
    // before the group does - so waiting on "Notes" and then reaching for
    // the group synchronously is a race the test loses on a slower machine.
    // Wait for the last thing to arrive, then assert on both.
    await waitFor(() =>
      expect(screen.getByText("音樂 Music")).toBeInTheDocument(),
    );
    const notesCard = screen.getByText("Notes").closest("div.bg-surface");
    expect(notesCard.textContent).not.toContain("Overview");
    const groupCard = screen.getByText("音樂 Music").closest("div.bg-surface");
    expect(groupCard.textContent).not.toContain("OP");
  });

  it("keeps a group open when one of its sections has rows", async () => {
    vi.mocked(api.fetchNotes).mockResolvedValue([
      { system_id: "n1", section: "op", content: "紅蓮華" },
    ]);
    renderTemplate();
    await waitFor(() =>
      expect(screen.getByText("音樂 Music")).toBeInTheDocument(),
    );
    expect(screen.getByText("紅蓮華")).toBeInTheDocument();
  });

  it("opens a collapsed card when it is clicked", async () => {
    vi.mocked(api.fetchNotes).mockResolvedValue([]);
    renderTemplate();
    // Wait for the GROUP label, never for "Notes". The loading spinner has its
    // own <h3>Notes</h3>, so waiting on that text is satisfied before the fetch
    // resolves - and the click then lands on a heading that does not expand
    // anything. The group card only exists once loading is false.
    await waitFor(() =>
      expect(screen.getByText("音樂 Music")).toBeInTheDocument(),
    );
    fireEvent.click(screen.getByText("Notes"));
    expect(screen.getByText("Overview")).toBeInTheDocument();
    fireEvent.click(screen.getByText("Overview"));
    expect(screen.getByText("No entries.")).toBeInTheDocument();
  });

  it("opens an empty section when Add is clicked, and the draft in its popup", async () => {
    vi.mocked(api.fetchNotes).mockResolvedValue([]);
    renderTemplate();
    // Same reason as above: "Notes" is also the spinner's heading.
    await waitFor(() =>
      expect(screen.getByText("音樂 Music")).toBeInTheDocument(),
    );
    fireEvent.click(screen.getByText("Notes"));
    const trivia = screen.getByText("Trivia").closest("div.bg-surface");
    fireEvent.click(within(trivia).getByRole("button", { name: /Add/ }));
    const popup = screen.getByRole("dialog", { name: "Add to Trivia" });
    expect(within(popup).getByRole("textbox")).toBeInTheDocument();
  });
});

// The music group: `music_status` is a hidden section - no card of its own -
// whose rows are the song lists' own statuses, handed to each list by kind.
describe("NotesTemplate hidden sections and list statuses", () => {
  const music = { group: "music", group_label: "音樂 Music", group_icon: "fa-music" };
  const MUSIC = [
    {
      key: "music_status",
      shape: "music_status",
      label: "音樂狀態 Music Status",
      kinds: ["op", "ed"],
      statuses: ["All Done", "Done", "Need", "Pending", "Not Done"],
      hidden: true,
      ...music,
    },
    ...["op", "ed"].map((key) => ({
      key,
      shape: "music_track",
      label: key.toUpperCase(),
      kinds: [],
      statuses: ["Need", "Pending", "Done"],
      kind_category: key === "op" ? "Song Type" : null,
      link_text_category: "Song Source",
      type_status_section: "music_status",
      type_statuses: ["All Done", "Done", "Need", "Pending", "Not Done"],
      type_status_default: "Not Done",
      ...music,
    })),
  ];
  const STATUS_ROWS = [
    { system_id: "s1", section: "music_status", kind: "op", status: "All Done" },
    { system_id: "s2", section: "music_status", kind: "ed", status: "Need" },
  ];

  beforeEach(() => {
    vi.mocked(api.fetchSections).mockResolvedValue(MUSIC);
    vi.mocked(api.fetchOptionValues).mockClear();
    vi.mocked(api.fetchOptionValues).mockImplementation(async (category) =>
      category === "Song Type" ? ["normal"] : ["YouTube"],
    );
  });

  it("keeps an empty music card open, so every list shows its status", async () => {
    vi.mocked(api.fetchNotes).mockResolvedValue(STATUS_ROWS);
    renderTemplate();
    await waitFor(() => expect(screen.getByText("音樂 Music")).toBeInTheDocument());
    const groupCard = screen.getByText("音樂 Music").closest("div.bg-surface");
    // Two status rows and no songs: nothing to count, but the lists carry a
    // status each, so the card and both lists are open.
    expect(groupCard.textContent).not.toContain("2");
    expect(screen.getByLabelText("OP status")).toHaveValue("All Done");
    expect(screen.getByLabelText("ED status")).toHaveValue("Need");
    expect(within(groupCard).getAllByText("No entries.")).toHaveLength(2);
  });

  it("keeps a music card open with no status rows at all", async () => {
    // No songs and no status row - each list reads its default, which is
    // still worth seeing. With no row there is nothing to mark, so it is a tag.
    vi.mocked(api.fetchNotes).mockResolvedValue([]);
    renderTemplate();
    await waitFor(() => expect(screen.getByText("音樂 Music")).toBeInTheDocument());
    expect(screen.queryByLabelText("OP status")).not.toBeInTheDocument();
    expect(screen.getAllByText("Not Done")).toHaveLength(2);
  });

  it("renders no card for the hidden section and gives each list its own status", async () => {
    vi.mocked(api.fetchNotes).mockResolvedValue([
      ...STATUS_ROWS,
      { system_id: "n1", section: "op", title: "紅蓮華", links: [] },
    ]);
    renderTemplate();
    await waitFor(() => expect(screen.getByText("紅蓮華")).toBeInTheDocument());
    expect(screen.queryByText("音樂狀態 Music Status")).not.toBeInTheDocument();
    expect(screen.getByLabelText("OP status")).toHaveValue("All Done");
    expect(screen.getByLabelText("ED status")).toHaveValue("Need");
  });

  it("fetches each suggestion category once, for this owner type", async () => {
    vi.mocked(api.fetchNotes).mockResolvedValue(STATUS_ROWS);
    renderTemplate();
    await waitFor(() => expect(api.fetchOptionValues).toHaveBeenCalledTimes(2));
    expect(api.fetchOptionValues).toHaveBeenCalledWith("Song Type", "anime");
    expect(api.fetchOptionValues).toHaveBeenCalledWith("Song Source", "anime");
  });
});

// A structured section's suggestions come from its FIELDS, not from the
// section: 角色 Characters' Group names "Character Group".
describe("NotesTemplate field suggestion categories", () => {
  const CHARACTERS = {
    key: "characters",
    shape: "structured",
    label: "角色 Characters",
    kinds: [],
    require_any: [],
    hierarchical: false,
    groupable_by: null,
    fields: [
      {
        key: "group",
        label: "Group",
        type: "select",
        column: "kind",
        options: [],
        option_category: "Character Group",
      },
      { key: "name", label: "Name", type: "text", column: "title", options: [], option_category: null },
    ],
  };

  beforeEach(() => {
    vi.mocked(api.fetchSections).mockResolvedValue([CHARACTERS]);
    vi.mocked(api.fetchNotes).mockResolvedValue([]);
    vi.mocked(api.fetchOptionValues).mockClear();
    vi.mocked(api.fetchOptionValues).mockResolvedValue(["Heroes"]);
  });

  it("fetches a field's option category for this owner type", async () => {
    renderTemplate({ ownerType: "game" });
    await waitFor(() => expect(api.fetchOptionValues).toHaveBeenCalledTimes(1));
    expect(api.fetchOptionValues).toHaveBeenCalledWith("Character Group", "game");
  });
});

// A tag field's picker is read from /api/notes/tag-values, per field, not
// from its category's plain option list.
describe("NotesTemplate tag fields", () => {
  const HIGHLIGHTS = {
    key: "h_comic_highlights",
    shape: "structured",
    label: "亮點 Highlights",
    kinds: [],
    require_any: [],
    hierarchical: false,
    groupable_by: null,
    fields: [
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

  beforeEach(() => {
    vi.mocked(api.fetchSections).mockResolvedValue([HIGHLIGHTS]);
    vi.mocked(api.fetchNotes).mockResolvedValue([]);
    vi.mocked(api.fetchOptionValues).mockClear();
    vi.mocked(api.fetchTagValues).mockClear();
    vi.mocked(api.fetchTagValues).mockResolvedValue(["Pool", "Office"]);
  });

  it("reads the field's picker, most-used first, and not the plain option list", async () => {
    renderTemplate({ ownerType: "h-comic" });
    await waitFor(() =>
      expect(api.fetchTagValues).toHaveBeenCalledWith("h_comic_highlights", "label"),
    );
    expect(api.fetchOptionValues).not.toHaveBeenCalled();
  });
});
