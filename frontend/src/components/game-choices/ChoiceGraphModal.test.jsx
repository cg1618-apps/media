// Frontend: the choice graph's popup.
//
// It opens from the card and closes on Escape, giving the page its scroll
// back. Its controls answer to two different permissions, so each is tested
// both ways: the graph's edit controls and the groups to manage.catalog
// (isAdmin), the done box and personal note to self.personal_notes
// (canMark). Every editor action is pinned to the endpoint, method and body
// it sends. An item's drawer lists the viewer's saves sitting on it; those
// come from the page's notes. Tabs switch the canvas and the rail between the
// main story and each group. The right rail lists the tab's starts and
// endings and finds one in the graph.
//
// jsdom draws no arrows, so a click on a connection and a drag between two
// handles are driven through the canvas's own callbacks: the real ChoiceGraph
// is rendered, and its props are kept to call.
import { Profiler } from "react";
import { act, fireEvent, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import ChoiceGraphCard from "./ChoiceGraphCard";
import ChoiceGraphModal from "./ChoiceGraphModal";
import {
  GAME_ID,
  GRAPH,
  SIDE,
  findCall,
  renderWithQuery,
  stubFetch,
  stubFlowDom,
} from "./testGraph";

let auth;
vi.mock("../../contexts/AuthContext", () => ({ useAuth: () => auth }));

// The modal's canvas: rendered for real, its latest props kept.
const canvas = vi.hoisted(() => ({ props: null }));
vi.mock("./ChoiceGraph", async (importOriginal) => {
  const actual = await importOriginal();
  const Real = actual.default;
  function Recorded(props) {
    if (props.interactive) canvas.props = props;
    return <Real {...props} />;
  }
  return { ...actual, default: Recorded };
});

// The page's notes: two saves on the bridge, one on nothing, one other section.
let notesContext;
vi.mock("../../pages/notes/NotesContext", () => ({
  useOptionalNotes: () => notesContext,
}));
const save = (id, locator, title, choiceNode) => ({
  system_id: id,
  section: "saves",
  locator,
  title,
  fields: choiceNode ? { choice_node: choiceNode } : null,
});

// What following the bridge reaches: itself, its three next items, the two endings.
const BRIDGE_TREE = {
  "/api/game-choice/nodes/n-bridge/tree": {
    node_ids: ["n-bridge", "c-cross", "c-back", "k-luck", "n-good", "n-bad"],
  },
};

beforeEach(() => {
  stubFlowDom();
  canvas.props = null;
  auth = { isAdmin: false, has: () => false };
  notesContext = {
    notes: [
      save("s1", "3", "Before the bridge", "n-bridge"),
      save("s2", "Auto 1", null, "n-bridge"),
      save("s3", "7", "Somewhere", null),
      { system_id: "x", section: "todo", fields: { choice_node: "n-bridge" } },
    ],
    reloadNotes: vi.fn(),
  };
});

afterEach(() => {
  vi.unstubAllGlobals();
  document.body.style.overflow = "";
});

const renderModal = (props = {}) =>
  renderWithQuery(
    <ChoiceGraphModal gameId={GAME_ID} title="A game" onClose={() => {}} {...props} />,
  );

const drawer = () => screen.getByRole("complementary", { name: "Details" });
const queryDrawer = () => screen.queryByRole("complementary", { name: "Details" });
const rail = () => screen.getByRole("complementary", { name: "Starts and endings" });
const button = (name, root = screen) => root.getByRole("button", { name });
/** The drawer's open form, found by its submit button. */
const formOf = (submit) => within(drawer()).getByRole("button", { name: submit }).closest("form");

/** Opens an item's drawer by clicking it on the canvas. */
const openItem = async (id) => {
  fireEvent.click(await screen.findByTestId(`choice-item-${id}`));
  return drawer();
};
/** Opens a connection's drawer, as a click on its arrow does. */
const openConnection = async (id) => {
  await screen.findByTestId("choice-item-n-start");
  act(() => canvas.props.onSelect({ type: "edge", id }));
  return drawer();
};
const callIndex = (fetchMock, method, url) =>
  fetchMock.mock.calls.findIndex(([u, init]) => u === url && init?.method === method);

const EDIT_CONTROLS = [
  "Add block",
  "Edit",
  "Add next",
  "Insert before",
  "Insert after",
  "Link",
  "Unlink",
  "Delete",
  "+ Group",
  "Rename group",
  "Delete group",
];

describe("ChoiceGraphModal", () => {
  it("opens from View all and closes on Escape, giving the scroll back", async () => {
    stubFetch(GRAPH);
    renderWithQuery(<ChoiceGraphCard gameId={GAME_ID} title="A game" />);
    fireEvent.click(await screen.findByRole("button", { name: "View all" }));

    const dialog = screen.getByRole("dialog");
    expect(dialog).toHaveAttribute("aria-modal", "true");
    expect(document.body.style.overflow).toBe("hidden");

    fireEvent.keyDown(window, { key: "Escape" });
    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
    expect(document.body.style.overflow).toBe("");
  });

  it("stays open when a press inside ends on the backdrop, as selecting text does", async () => {
    stubFetch(GRAPH);
    const onClose = vi.fn();
    renderModal({ isAdmin: true, onClose });
    await openItem("n-good");
    fireEvent.click(button("Edit", within(drawer())));
    const title = within(drawer()).getByLabelText("Title");
    const backdrop = screen.getByRole("dialog").parentElement;
    // A drag-select from the title out past the popup: the press is on the
    // input, the release on the backdrop, and the click goes to the backdrop.
    fireEvent.mouseDown(title);
    fireEvent.mouseUp(backdrop);
    fireEvent.click(backdrop);
    expect(onClose).not.toHaveBeenCalled();
    expect(within(drawer()).getByLabelText("Title")).toBeInTheDocument();
  });

  it("closes on a click that starts and ends on the backdrop (the mirror)", async () => {
    stubFetch(GRAPH);
    const onClose = vi.fn();
    renderModal({ onClose });
    await screen.findByTestId("choice-item-n-start");
    const backdrop = screen.getByRole("dialog").parentElement;
    fireEvent.mouseDown(backdrop);
    fireEvent.mouseUp(backdrop);
    fireEvent.click(backdrop);
    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it("shows Edit note as a pen icon, not as text beside the item's own Edit", async () => {
    stubFetch(GRAPH);
    renderModal({ canMark: true, isAdmin: true });
    await openItem("n-good");
    const pen = button("Edit note", within(drawer()));
    expect(pen).toHaveTextContent("");
    expect(pen.querySelector(".fa-pen")).not.toBeNull();
    expect(pen).toHaveAttribute("title", "Edit note");
  });

  it("draws every item of the main story once, and badges the ones holding saves", async () => {
    stubFetch(GRAPH);
    renderModal();
    const bridge = await screen.findByTestId("choice-item-n-bridge");
    const badge = within(bridge).getByTestId("save-badge");
    expect(badge).toHaveTextContent("3 Auto 1");
    expect(badge).toHaveAttribute("title", "3 · Before the bridge\nAuto 1");
    // A save on nothing, and a non-save row naming the block, badge nothing.
    expect(within(screen.getByTestId("choice-item-n-start")).queryByTestId("save-badge")).toBeNull();

    expect(screen.getAllByTestId(/^choice-item-/)).toHaveLength(7);
    expect(screen.queryByTestId("choice-item-q-start")).toBeNull();

    fireEvent.click(bridge);
    expect(within(drawer()).getByText("3 · Before the bridge")).toBeInTheDocument();
    expect(within(drawer()).getByText("Auto 1")).toBeInTheDocument();
  });

  it("opens every item in the same drawer: its type, title, description and neighbours", async () => {
    stubFetch(GRAPH);
    renderModal();
    let panel = await openItem("k-luck");
    expect(within(panel).getByText("Condition")).toBeInTheDocument();
    expect(within(panel).getByRole("heading", { name: "Luck ≥ 5" })).toBeInTheDocument();
    expect(within(panel).getByText("Rolled at the gate")).toBeInTheDocument();
    expect(within(panel).getByText("None of your saves is here.")).toBeInTheDocument();

    panel = await openItem("n-bridge");
    expect(within(panel).getByText("Part")).toBeInTheDocument();
    expect(within(panel).getByText("Comes from")).toBeInTheDocument();
    expect(button("Prologue", within(panel))).toBeInTheDocument();
    const leads = within(panel).getByText("Leads to").parentElement;
    expect(within(leads).getAllByRole("button").map((b) => b.textContent)).toEqual([
      "Cross it",
      "Turn back",
      "Luck ≥ 5",
    ]);

    // A neighbour opens in its place.
    fireEvent.click(button("Cross it", within(panel)));
    expect(within(drawer()).getByRole("heading", { name: "Cross it" })).toBeInTheDocument();
    expect(within(drawer()).getByText("Choice")).toBeInTheDocument();
    expect(within(drawer()).getByText("No description.")).toBeInTheDocument();
  });

  it("closes the drawer from its own button and from a click on the empty canvas", async () => {
    stubFetch(GRAPH);
    renderModal();
    await openItem("n-bridge");
    fireEvent.click(screen.getByRole("button", { name: "Close panel" }));
    expect(queryDrawer()).toBeNull();

    await openItem("n-bridge");
    act(() => canvas.props.onPaneClick());
    expect(queryDrawer()).toBeNull();
  });

  describe("gates", () => {
    it("hides every edit control, and the groups', from a viewer who is not an admin", async () => {
      stubFetch(GRAPH);
      renderModal({ isAdmin: false, canMark: true });
      await openItem("n-bridge");
      for (const name of EDIT_CONTROLS) {
        expect(screen.queryByRole("button", { name })).not.toBeInTheDocument();
      }
      expect(canvas.props.editable).toBe(false);

      // Nor on a group's tab.
      fireEvent.click(screen.getByRole("tab", { name: "The well" }));
      await screen.findByTestId("choice-item-q-start");
      for (const name of ["+ Group", "Rename group", "Delete group"]) {
        expect(screen.queryByRole("button", { name })).not.toBeInTheDocument();
      }

      // A connection reads, and cannot be disconnected.
      fireEvent.click(screen.getByRole("tab", { name: "Main story" }));
      const panel = await openConnection("e-cross");
      expect(within(panel).getByText("Connection")).toBeInTheDocument();
      expect(within(panel).queryByRole("button", { name: "Disconnect" })).toBeNull();
    });

    it("gives an admin every item action, and the canvas its drag", async () => {
      stubFetch(GRAPH);
      renderModal({ isAdmin: true });
      expect(button("Add block")).toBeInTheDocument();
      expect(await screen.findByRole("button", { name: "+ Group" })).toBeInTheDocument();
      const panel = await openItem("c-cross");
      for (const name of ["Edit", "Add next", "Insert before", "Insert after", "Link", "Unlink", "Delete"]) {
        expect(button(name, within(panel))).toBeInTheDocument();
      }
      expect(canvas.props.editable).toBe(true);
    });

    it("offers no Mine section without self.personal_notes, on a block or a choice", async () => {
      stubFetch(GRAPH);
      renderModal({ canMark: false, isAdmin: true });
      await openItem("n-good");
      expect(within(drawer()).queryByText("Mine")).toBeNull();
      expect(screen.queryByRole("checkbox", { name: "Done" })).not.toBeInTheDocument();
      expect(screen.queryByRole("button", { name: "Edit note" })).not.toBeInTheDocument();
      // The done styling still comes from the marks the graph sent.
      expect(screen.getByTestId("choice-item-n-good")).toHaveAttribute("data-done", "true");

      await openItem("c-cross");
      expect(screen.queryByRole("checkbox", { name: "Done" })).not.toBeInTheDocument();

      // Nor on a new item's form.
      fireEvent.click(button("Add next", within(drawer())));
      expect(within(drawer()).queryByRole("checkbox", { name: "Done" })).toBeNull();
      expect(within(drawer()).queryByLabelText("My note")).toBeNull();
    });

    it("gives a viewer who can mark but not edit the catalogue Done and Edit note", async () => {
      const fetchMock = stubFetch(GRAPH);
      renderModal({ canMark: true, isAdmin: false });
      await openItem("n-good");
      expect(within(drawer()).getByText("Mine")).toBeInTheDocument();
      expect(screen.getByRole("checkbox", { name: "Done" })).toBeChecked();
      expect(screen.queryByRole("button", { name: "Edit" })).toBeNull();

      fireEvent.click(button("Edit note"));
      fireEvent.change(screen.getByLabelText("My note"), { target: { value: "Mine" } });
      fireEvent.click(button("Save"));
      await waitFor(() =>
        expect(findCall(fetchMock, "PUT", "/api/game-choice/nodes/n-good/mark")?.body).toEqual({
          done: true,
          note: "Mine",
        }),
      );
    });
  });

  describe("adding an item", () => {
    it("adds an item to the main story from the header, unconnected", async () => {
      const fetchMock = stubFetch(GRAPH, { id: "n-new" });
      renderModal({ isAdmin: true });
      await screen.findByTestId("choice-item-n-bridge");
      fireEvent.click(button("Add block"));
      const panel = drawer();
      expect(within(panel).getByText("New item")).toBeInTheDocument();
      // The story already has items: a part, not a start.
      expect(within(panel).getByLabelText("Type")).toHaveValue("block");
      expect(within(panel).getByLabelText("Kind")).toHaveValue("part");

      fireEvent.change(within(panel).getByLabelText("Type"), { target: { value: "choice" } });
      // Only a block has a kind.
      expect(within(panel).queryByLabelText("Kind")).toBeNull();
      fireEvent.change(within(panel).getByLabelText("Title"), { target: { value: "Swim" } });
      fireEvent.change(within(panel).getByLabelText("Description"), { target: { value: "Cold water" } });
      fireEvent.click(button("Add", within(panel)));

      await waitFor(() =>
        expect(findCall(fetchMock, "POST", "/api/game-choice/nodes")?.body).toEqual({
          game_id: GAME_ID,
          type: "choice",
          title: "Swim",
          content: "Cold water",
          group_id: null,
        }),
      );
      // A viewer who cannot mark writes no mark.
      expect(fetchMock.mock.calls.some(([, init]) => init?.method === "PUT")).toBe(false);
    });

    it("adds an item to the active tab's group", async () => {
      const fetchMock = stubFetch(GRAPH, { id: "q-new" });
      renderModal({ isAdmin: true });
      fireEvent.click(await screen.findByRole("tab", { name: "The well" }));
      await screen.findByTestId("choice-item-q-start");
      fireEvent.click(button("Add block"));
      fireEvent.change(within(drawer()).getByLabelText("Kind"), { target: { value: "ending" } });
      fireEvent.change(within(drawer()).getByLabelText("Title"), { target: { value: "Dry end" } });
      fireEvent.click(button("Add", within(drawer())));

      await waitFor(() =>
        expect(findCall(fetchMock, "POST", "/api/game-choice/nodes")?.body).toEqual({
          game_id: GAME_ID,
          type: "block",
          kind: "ending",
          title: "Dry end",
          content: null,
          group_id: SIDE,
        }),
      );
    });

    it("writes a new item's Done and My note through its mark once the create returns its id", async () => {
      const fetchMock = stubFetch(GRAPH, { id: "n-new" });
      renderModal({ isAdmin: true, canMark: true });
      await screen.findByTestId("choice-item-n-bridge");
      fireEvent.click(button("Add block"));
      const form = formOf("Add");
      fireEvent.change(within(form).getByLabelText("Title"), { target: { value: "Swim" } });
      fireEvent.click(within(form).getByRole("checkbox", { name: "Done" }));
      fireEvent.change(within(form).getByLabelText("My note"), { target: { value: " Cold " } });
      fireEvent.click(within(form).getByRole("button", { name: "Add" }));

      await waitFor(() =>
        expect(findCall(fetchMock, "PUT", "/api/game-choice/nodes/n-new/mark")?.body).toEqual({
          done: true,
          note: "Cold",
        }),
      );
      // The mark is written after the create, and the create carries no mark.
      expect(callIndex(fetchMock, "PUT", "/api/game-choice/nodes/n-new/mark")).toBeGreaterThan(
        callIndex(fetchMock, "POST", "/api/game-choice/nodes"),
      );
      const created = findCall(fetchMock, "POST", "/api/game-choice/nodes").body;
      expect(created).not.toHaveProperty("done");
      expect(created).not.toHaveProperty("note");
    });

    it("writes no mark for a new item left not done and without a note", async () => {
      const fetchMock = stubFetch(GRAPH, { id: "n-new" });
      renderModal({ isAdmin: true, canMark: true });
      await screen.findByTestId("choice-item-n-bridge");
      fireEvent.click(button("Add block"));
      fireEvent.change(within(drawer()).getByLabelText("Title"), { target: { value: "Swim" } });
      fireEvent.click(button("Add", within(drawer())));
      await waitFor(() => expect(findCall(fetchMock, "POST", "/api/game-choice/nodes")).toBeTruthy());
      expect(findCall(fetchMock, "PUT", "/api/game-choice/nodes/n-new/mark")).toBeNull();
    });

    it("adds next through /next, with the item's own fields only", async () => {
      const fetchMock = stubFetch(GRAPH, { id: "n-new" });
      renderModal({ isAdmin: true });
      const panel = await openItem("n-bridge");
      fireEvent.click(button("Add next", within(panel)));
      fireEvent.change(within(drawer()).getByLabelText("Type"), { target: { value: "condition" } });
      fireEvent.change(within(drawer()).getByLabelText("Title"), { target: { value: "Night" } });
      fireEvent.click(button("Add next", within(drawer())));

      await waitFor(() =>
        expect(findCall(fetchMock, "POST", "/api/game-choice/nodes/n-bridge/next")?.body).toEqual({
          type: "condition",
          title: "Night",
          content: null,
        }),
      );
    });

    it("writes the mark of an item added next, for a viewer who can mark", async () => {
      const fetchMock = stubFetch(GRAPH, { id: "n-new" });
      renderModal({ isAdmin: true, canMark: true });
      await openItem("c-cross");
      fireEvent.click(button("Add next", within(drawer())));
      const form = formOf("Add next");
      fireEvent.change(within(form).getByLabelText("Title"), { target: { value: "Far bank" } });
      fireEvent.change(within(form).getByLabelText("My note"), { target: { value: "Wet" } });
      fireEvent.click(within(form).getByRole("button", { name: "Add next" }));

      await waitFor(() =>
        expect(findCall(fetchMock, "PUT", "/api/game-choice/nodes/n-new/mark")?.body).toEqual({
          done: false,
          note: "Wet",
        }),
      );
      expect(findCall(fetchMock, "POST", "/api/game-choice/nodes/c-cross/next")?.body).toEqual({
        type: "block",
        kind: "part",
        title: "Far bank",
        content: null,
      });
    });

    it("inserts after through /insert", async () => {
      const fetchMock = stubFetch(GRAPH, { id: "n-gate" });
      renderModal({ isAdmin: true });
      await openItem("n-bridge");
      fireEvent.click(button("Insert after", within(drawer())));
      expect(within(drawer()).getByLabelText("Kind")).toHaveValue("part");
      fireEvent.change(within(drawer()).getByLabelText("Title"), { target: { value: "The gate" } });
      fireEvent.click(button("Insert after", within(drawer())));

      await waitFor(() =>
        expect(findCall(fetchMock, "POST", "/api/game-choice/nodes/n-bridge/insert")?.body).toEqual({
          position: "after",
          type: "block",
          kind: "part",
          title: "The gate",
          content: null,
        }),
      );
    });

    it("inserts before a part as a part, and before a start as a start", async () => {
      const fetchMock = stubFetch(GRAPH, { id: "n-new" });
      renderModal({ isAdmin: true });
      await openItem("n-bridge");
      fireEvent.click(button("Insert before", within(drawer())));
      expect(within(drawer()).getByLabelText("Kind")).toHaveValue("part");
      fireEvent.click(button("Cancel", within(drawer())));

      await openItem("n-start");
      fireEvent.click(button("Insert before", within(drawer())));
      expect(within(drawer()).getByLabelText("Kind")).toHaveValue("start");
      fireEvent.change(within(drawer()).getByLabelText("Title"), { target: { value: "Cold open" } });
      fireEvent.click(button("Insert before", within(drawer())));

      await waitFor(() =>
        expect(findCall(fetchMock, "POST", "/api/game-choice/nodes/n-start/insert")?.body).toEqual({
          position: "before",
          type: "block",
          kind: "start",
          title: "Cold open",
          content: null,
        }),
      );
    });

    it("sends nothing for a blank title", async () => {
      const fetchMock = stubFetch(GRAPH);
      renderModal({ isAdmin: true });
      await openItem("n-bridge");
      fireEvent.click(button("Add next", within(drawer())));
      fireEvent.change(within(drawer()).getByLabelText("Title"), { target: { value: "   " } });
      expect(button("Add next", within(drawer()))).toBeDisabled();
      expect(findCall(fetchMock, "POST", "/api/game-choice/nodes/n-bridge/next")).toBeNull();
    });
  });

  describe("editing an item", () => {
    it("edits a block's type fields, title and description", async () => {
      const fetchMock = stubFetch(GRAPH);
      renderModal({ isAdmin: true });
      await openItem("n-bridge");
      fireEvent.click(button("Edit", within(drawer())));
      expect(within(drawer()).getByLabelText("Title")).toHaveValue("The bridge");
      expect(within(drawer()).getByLabelText("Description")).toHaveValue("A troll guards it.");
      fireEvent.change(within(drawer()).getByLabelText("Title"), { target: { value: "The old bridge" } });
      fireEvent.change(within(drawer()).getByLabelText("Kind"), { target: { value: "ending" } });
      fireEvent.click(button("Save", within(drawer())));

      await waitFor(() =>
        expect(findCall(fetchMock, "PATCH", "/api/game-choice/nodes/n-bridge")?.body).toEqual({
          type: "block",
          kind: "ending",
          title: "The old bridge",
          content: "A troll guards it.",
        }),
      );
    });

    it("turns a choice into a condition", async () => {
      const fetchMock = stubFetch(GRAPH);
      renderModal({ isAdmin: true });
      await openItem("c-cross");
      fireEvent.click(button("Edit", within(drawer())));
      expect(within(drawer()).getByLabelText("Type")).toHaveValue("choice");
      fireEvent.change(within(drawer()).getByLabelText("Type"), { target: { value: "condition" } });
      fireEvent.click(button("Save", within(drawer())));

      await waitFor(() =>
        expect(findCall(fetchMock, "PATCH", "/api/game-choice/nodes/c-cross")?.body).toEqual({
          type: "condition",
          title: "Cross it",
          content: null,
        }),
      );
    });
  });

  describe("linking", () => {
    it("links above by default: one connection from this item to the picked one", async () => {
      const fetchMock = stubFetch(GRAPH);
      renderModal({ isAdmin: true });
      await openItem("n-bridge");
      fireEvent.click(button("Link", within(drawer())));
      expect(within(drawer()).getByLabelText("Direction")).toHaveValue("above");

      const item = within(drawer()).getByLabelText("Item");
      // Not the item itself, nothing it already leads to, nothing from another group.
      for (const name of ["The bridge", "Cross it", "Luck ≥ 5", "At the well"]) {
        expect(within(item).queryByRole("option", { name })).toBeNull();
      }
      // The item that leads here is offered: above it closes a loop.
      expect(within(item).getByRole("option", { name: "Prologue" })).toBeInTheDocument();
      fireEvent.change(item, { target: { value: "n-bad" } });
      fireEvent.click(button("Link", within(drawer())));

      await waitFor(() =>
        expect(findCall(fetchMock, "POST", "/api/game-choice/edges")?.body).toEqual(
          expect.objectContaining({ from_node_id: "n-bridge", to_node_id: "n-bad" }),
        ),
      );
      // Nothing moves: no unlink, no old link route.
      expect(findCall(fetchMock, "POST", "/api/game-choice/nodes/n-bridge/unlink")).toBeFalsy();
      expect(findCall(fetchMock, "POST", "/api/game-choice/nodes/n-bridge/link")).toBeFalsy();
    });

    it("links below: one connection from the picked item to this one", async () => {
      const fetchMock = stubFetch(GRAPH);
      renderModal({ isAdmin: true });
      await openItem("n-bridge");
      fireEvent.click(button("Link", within(drawer())));
      fireEvent.change(within(drawer()).getByLabelText("Direction"), { target: { value: "below" } });

      const item = within(drawer()).getByLabelText("Item");
      // Prologue already leads here, so below it is not offered; what follows is.
      expect(within(item).queryByRole("option", { name: "Prologue" })).toBeNull();
      expect(within(item).queryByRole("option", { name: "The bridge" })).toBeNull();
      expect(within(item).getByRole("option", { name: "Cross it" })).toBeInTheDocument();
      fireEvent.change(item, { target: { value: "n-good" } });
      fireEvent.click(button("Link", within(drawer())));

      await waitFor(() =>
        expect(findCall(fetchMock, "POST", "/api/game-choice/edges")?.body).toEqual(
          expect.objectContaining({ from_node_id: "n-good", to_node_id: "n-bridge" }),
        ),
      );
    });

    it("offers no keep or move choice", async () => {
      stubFetch(GRAPH);
      renderModal({ isAdmin: true });
      await openItem("n-bridge");
      fireEvent.click(button("Link", within(drawer())));
      expect(within(drawer()).queryByRole("checkbox", { name: "Keep current connections" })).toBeNull();
      expect(within(drawer()).queryByLabelText("Move")).toBeNull();
    });
  });

  describe("unlinking and deleting", () => {
    it("unlinks with what follows by default, saying how many items it acts on", async () => {
      const fetchMock = stubFetch(GRAPH, { id: null }, BRIDGE_TREE);
      renderModal({ isAdmin: true });
      await openItem("n-bridge");
      fireEvent.click(button("Unlink", within(drawer())));
      expect(within(drawer()).getByLabelText("Unlink")).toHaveValue("tree");
      fireEvent.click(await within(drawer()).findByRole("button", { name: "Unlink 6 items" }));

      await waitFor(() =>
        expect(findCall(fetchMock, "POST", "/api/game-choice/nodes/n-bridge/unlink")?.body).toEqual({
          with_tree: true,
        }),
      );
      // The item stays, and so does its drawer.
      await waitFor(() => expect(button("Unlink", within(drawer()))).toBeInTheDocument());
      expect(within(drawer()).getByRole("heading", { name: "The bridge" })).toBeInTheDocument();
      expect(notesContext.reloadNotes).not.toHaveBeenCalled();
    });

    it("unlinks this item only", async () => {
      const fetchMock = stubFetch(GRAPH, { id: null }, BRIDGE_TREE);
      renderModal({ isAdmin: true });
      await openItem("n-bridge");
      fireEvent.click(button("Unlink", within(drawer())));
      fireEvent.change(within(drawer()).getByLabelText("Unlink"), { target: { value: "alone" } });
      fireEvent.click(button("Unlink 1 item", within(drawer())));

      await waitFor(() =>
        expect(findCall(fetchMock, "POST", "/api/game-choice/nodes/n-bridge/unlink")?.body).toEqual({
          with_tree: false,
        }),
      );
    });

    it("Keep backs out of an unlink without sending anything", async () => {
      const fetchMock = stubFetch(GRAPH, { id: null }, BRIDGE_TREE);
      renderModal({ isAdmin: true });
      await openItem("n-bridge");
      fireEvent.click(button("Unlink", within(drawer())));
      fireEvent.click(button("Keep", within(drawer())));
      expect(button("Unlink", within(drawer()))).toBeInTheDocument();
      expect(findCall(fetchMock, "POST", "/api/game-choice/nodes/n-bridge/unlink")).toBeNull();
    });

    it("deletes with what follows by default, then the page re-reads its saves", async () => {
      const fetchMock = stubFetch(GRAPH, { id: null }, BRIDGE_TREE);
      renderModal({ isAdmin: true });
      await openItem("n-bridge");
      fireEvent.click(button("Delete", within(drawer())));
      fireEvent.click(await within(drawer()).findByRole("button", { name: "Delete 6 items" }));

      await waitFor(() =>
        expect(
          findCall(fetchMock, "DELETE", "/api/game-choice/nodes/n-bridge?with_tree=true"),
        ).toBeTruthy(),
      );
      // The items' saves lost their link server-side; the page re-reads them.
      await waitFor(() => expect(notesContext.reloadNotes).toHaveBeenCalled());
      expect(queryDrawer()).toBeNull();
    });

    it("deletes this item only", async () => {
      const fetchMock = stubFetch(GRAPH, { id: null }, BRIDGE_TREE);
      renderModal({ isAdmin: true });
      await openItem("n-bridge");
      fireEvent.click(button("Delete", within(drawer())));
      fireEvent.change(within(drawer()).getByLabelText("Delete"), { target: { value: "alone" } });
      fireEvent.click(button("Delete 1 item", within(drawer())));

      await waitFor(() =>
        expect(
          findCall(fetchMock, "DELETE", "/api/game-choice/nodes/n-bridge?with_tree=false"),
        ).toBeTruthy(),
      );
      await waitFor(() => expect(notesContext.reloadNotes).toHaveBeenCalled());
    });
  });

  describe("connections", () => {
    it("opens a clicked connection, whose ends open their items", async () => {
      stubFetch(GRAPH);
      renderModal();
      const panel = await openConnection("e-cross");
      expect(panel).toHaveTextContent("From The bridge to Cross it");
      expect(canvas.props.selected).toEqual({ type: "edge", id: "e-cross" });
      fireEvent.click(button("Cross it", within(panel)));
      expect(within(drawer()).getByRole("heading", { name: "Cross it" })).toBeInTheDocument();
    });

    it("Disconnect deletes the connection and closes the panel", async () => {
      const fetchMock = stubFetch(GRAPH);
      renderModal({ isAdmin: true });
      const panel = await openConnection("e-luck");
      fireEvent.click(button("Disconnect", within(panel)));
      await waitFor(() =>
        expect(findCall(fetchMock, "DELETE", "/api/game-choice/edges/e-luck")).toBeTruthy(),
      );
      await waitFor(() => expect(queryDrawer()).toBeNull());
    });

    it("connects two items dragged together", async () => {
      const fetchMock = stubFetch(GRAPH);
      renderModal({ isAdmin: true });
      await screen.findByTestId("choice-item-n-start");
      await act(() => canvas.props.onConnect({ from: "k-luck", to: "n-good" }));
      expect(findCall(fetchMock, "POST", "/api/game-choice/edges")?.body).toEqual({
        game_id: GAME_ID,
        from_node_id: "k-luck",
        to_node_id: "n-good",
      });
    });
  });

  describe("marks", () => {
    it("marks a block done through its item's mark", async () => {
      const fetchMock = stubFetch(GRAPH);
      renderModal({ canMark: true });
      await openItem("n-bad");
      fireEvent.click(screen.getByRole("checkbox", { name: "Done" }));
      await waitFor(() =>
        expect(findCall(fetchMock, "PUT", "/api/game-choice/nodes/n-bad/mark")?.body).toEqual({
          done: true,
          note: null,
        }),
      );
    });

    it("marks a choice the same way, its note behind Edit note", async () => {
      const fetchMock = stubFetch(GRAPH);
      renderModal({ canMark: true });
      const panel = await openItem("c-cross");
      expect(within(panel).queryByLabelText("My note")).toBeNull();
      fireEvent.click(button("Edit note", within(panel)));
      fireEvent.change(within(panel).getByLabelText("My note"), { target: { value: "Safe" } });
      fireEvent.click(button("Save", within(panel)));
      await waitFor(() =>
        expect(findCall(fetchMock, "PUT", "/api/game-choice/nodes/c-cross/mark")?.body).toEqual({
          done: false,
          note: "Safe",
        }),
      );
    });

    it("shows the viewer's existing mark: a done block with its note", async () => {
      stubFetch(GRAPH);
      renderModal({ canMark: true });
      await openItem("n-good");
      expect(screen.getByRole("checkbox", { name: "Done" })).toBeChecked();
      expect(screen.getByTestId("my-note")).toHaveTextContent("Got it");
      fireEvent.click(button("Edit note"));
      expect(screen.getByLabelText("My note")).toHaveValue("Got it");
    });

    it("cancelling an edited note sends nothing and shows the saved one", async () => {
      const fetchMock = stubFetch(GRAPH);
      renderModal({ canMark: true });
      await openItem("n-good");
      fireEvent.click(button("Edit note"));
      fireEvent.change(screen.getByLabelText("My note"), { target: { value: "Changed" } });
      fireEvent.click(button("Cancel"));
      expect(screen.getByTestId("my-note")).toHaveTextContent("Got it");
      expect(findCall(fetchMock, "PUT", "/api/game-choice/nodes/n-good/mark")).toBeNull();
    });
  });

  describe("tabs and groups", () => {
    it("switches the canvas and the rail to a group's items, and back", async () => {
      stubFetch(GRAPH);
      renderModal({ canMark: true });
      await screen.findByTestId("choice-item-n-start");
      expect(screen.getByRole("tab", { name: "Main story" })).toHaveAttribute("aria-selected", "true");
      await openItem("n-bridge");

      fireEvent.click(screen.getByRole("tab", { name: "The well" }));
      expect(screen.getByRole("tab", { name: "The well" })).toHaveAttribute("aria-selected", "true");
      await screen.findByTestId("choice-item-q-start");
      expect(screen.getAllByTestId(/^choice-item-/).map((el) => el.dataset.testid).sort()).toEqual([
        "choice-item-q-ask",
        "choice-item-q-end",
        "choice-item-q-start",
      ]);
      expect(canvas.props.graph.edges.map((e) => e.id).sort()).toEqual(["q-1", "q-2"]);
      // Switching tabs closes the drawer.
      expect(queryDrawer()).toBeNull();

      const r = rail();
      expect(button("Starts (1)", within(r))).toBeInTheDocument();
      expect(button("Endings (1)", within(r))).toBeInTheDocument();
      expect(within(r).getByTestId("rail-item-q-start")).toHaveTextContent("At the well");
      expect(within(within(r).getByTestId("rail-item-q-end")).getByLabelText("Done")).toBeInTheDocument();
      expect(within(r).queryByTestId("rail-item-n-good")).toBeNull();

      fireEvent.click(screen.getByRole("tab", { name: "Main story" }));
      await screen.findByTestId("choice-item-n-start");
      expect(screen.queryByTestId("choice-item-q-start")).toBeNull();
      expect(within(rail()).getByTestId("rail-item-n-good")).toBeInTheDocument();
    });

    it("says an empty group is empty", async () => {
      stubFetch({ ...GRAPH, groups: [...GRAPH.groups, { id: "g-empty", game_id: GAME_ID, name: "Empty", sort_index: 1 }] });
      renderModal({ isAdmin: true });
      fireEvent.click(await screen.findByRole("tab", { name: "Empty" }));
      expect(screen.getByText(/Nothing here yet/)).toBeInTheDocument();
      expect(screen.queryByTestId(/^choice-item-/)).toBeNull();
    });

    it("+ Group creates a group by name", async () => {
      const fetchMock = stubFetch(GRAPH, { id: "g-new" });
      renderModal({ isAdmin: true });
      fireEvent.click(await screen.findByRole("button", { name: "+ Group" }));
      fireEvent.change(screen.getByLabelText("Group name"), { target: { value: " Side quest " } });
      fireEvent.click(button("Add group"));
      await waitFor(() =>
        expect(findCall(fetchMock, "POST", "/api/game-choice/groups")?.body).toEqual({
          game_id: GAME_ID,
          name: "Side quest",
        }),
      );
    });

    it("offers Rename group and Delete group only on a group's tab", async () => {
      stubFetch(GRAPH);
      renderModal({ isAdmin: true });
      await screen.findByRole("button", { name: "+ Group" });
      expect(screen.queryByRole("button", { name: "Rename group" })).toBeNull();
      expect(screen.queryByRole("button", { name: "Delete group" })).toBeNull();
      fireEvent.click(screen.getByRole("tab", { name: "The well" }));
      expect(button("Rename group")).toBeInTheDocument();
      expect(button("Delete group")).toBeInTheDocument();
    });

    it("renames the active group", async () => {
      const fetchMock = stubFetch(GRAPH);
      renderModal({ isAdmin: true });
      fireEvent.click(await screen.findByRole("tab", { name: "The well" }));
      fireEvent.click(button("Rename group"));
      expect(screen.getByLabelText("Group name")).toHaveValue("The well");
      fireEvent.change(screen.getByLabelText("Group name"), { target: { value: "The dry well" } });
      fireEvent.click(button("Rename"));
      await waitFor(() =>
        expect(findCall(fetchMock, "PATCH", `/api/game-choice/groups/${SIDE}`)?.body).toEqual({
          name: "The dry well",
        }),
      );
    });

    it("deletes the active group and its items after asking, then shows the main story", async () => {
      const fetchMock = stubFetch(GRAPH);
      renderModal({ isAdmin: true });
      fireEvent.click(await screen.findByRole("tab", { name: "The well" }));
      fireEvent.click(button("Delete group"));
      fireEvent.click(button("Delete group and 3 items"));
      await waitFor(() =>
        expect(findCall(fetchMock, "DELETE", `/api/game-choice/groups/${SIDE}`)).toBeTruthy(),
      );
      await waitFor(() =>
        expect(screen.getByRole("tab", { name: "Main story" })).toHaveAttribute("aria-selected", "true"),
      );
    });
  });
});

describe("ChoiceGraphModal right rail", () => {
  it("lists the starts and the endings, with the endings' done checks", async () => {
    stubFetch(GRAPH);
    renderModal({ canMark: true });
    await screen.findByTestId("choice-item-n-good");

    const r = rail();
    expect(button("Starts (1)", within(r))).toBeInTheDocument();
    expect(button("Endings (2)", within(r))).toBeInTheDocument();
    expect(within(r).getByTestId("rail-item-n-start")).toHaveTextContent("Prologue");
    expect(within(within(r).getByTestId("rail-item-n-good")).getByLabelText("Done")).toBeInTheDocument();
    expect(within(within(r).getByTestId("rail-item-n-bad")).queryByLabelText("Done")).toBeNull();
    // No part, choice or condition is listed.
    for (const id of ["n-bridge", "c-cross", "k-luck"]) {
      expect(within(r).queryByTestId(`rail-item-${id}`)).toBeNull();
    }
  });

  it("collapses a section", async () => {
    stubFetch(GRAPH);
    renderModal();
    await screen.findByTestId("choice-item-n-good");
    fireEvent.click(button("Endings (2)", within(rail())));
    expect(within(rail()).queryByTestId("rail-item-n-good")).toBeNull();
    expect(within(rail()).getByTestId("rail-item-n-start")).toBeInTheDocument();
  });

  it("expands an ending in place, and Show in graph selects it", async () => {
    stubFetch(GRAPH);
    renderModal({ canMark: true });
    await screen.findByTestId("choice-item-n-good");
    const item = within(rail()).getByTestId("rail-item-n-good");
    fireEvent.click(within(item).getByRole("button", { name: /Good end/ }));

    expect(within(item).getByText("No description.")).toBeInTheDocument();
    expect(within(item).getByText("Done")).toBeInTheDocument();
    expect(within(item).getByText("Got it")).toBeInTheDocument();

    fireEvent.click(button("Show in graph", within(item)));
    const panel = drawer();
    expect(within(panel).getByRole("heading", { name: "Good end" })).toBeInTheDocument();
    expect(canvas.props.selected).toEqual({ type: "node", id: "n-good" });
    expect(canvas.props.focus).toMatchObject({ id: "n-good" });
    // The drawer opens on the left and the rail stays where it was.
    expect(rail()).toBeInTheDocument();
  });

  it("can be hidden from the header", async () => {
    stubFetch(GRAPH);
    renderModal();
    await screen.findByTestId("choice-item-n-good");
    fireEvent.click(button("Starts & endings"));
    expect(screen.queryByRole("complementary", { name: "Starts and endings" })).toBeNull();
  });
});

describe("ChoiceGraphModal settles", () => {
  // A graph reported to freeze the browser on "View all": a start connected
  // to a part, and a second part nothing connects to. React Flow is given a
  // ResizeObserver that reports, and elements that measure, so the
  // measurement round trip runs as it does in a browser; the popup must then
  // stop rendering rather than loop.
  const FROZE = {
    groups: [],
    nodes: [
      { id: "s", game_id: GAME_ID, group_id: null, type: "block", kind: "start", title: "sta", content: null, sort_index: 0 },
      { id: "c1", game_id: GAME_ID, group_id: null, type: "block", kind: "part", title: "ch1", content: null, sort_index: 1 },
      { id: "c2", game_id: GAME_ID, group_id: null, type: "choice", kind: null, title: "ch2", content: null, sort_index: 2 },
    ],
    edges: [{ id: "l", game_id: GAME_ID, from_node_id: "s", to_node_id: "c1", sort_index: 0 }],
    marks: [],
  };

  beforeEach(() => {
    class MeasuringObserver {
      constructor(cb) {
        this.cb = cb;
      }
      observe(el) {
        setTimeout(() => this.cb([{ target: el, contentRect: { width: 800, height: 600 } }], this), 0);
      }
      unobserve() {}
      disconnect() {}
    }
    vi.stubGlobal("ResizeObserver", MeasuringObserver);
    vi.spyOn(HTMLElement.prototype, "offsetWidth", "get").mockImplementation(function () {
      return parseFloat(this.style.width) || 800;
    });
    vi.spyOn(HTMLElement.prototype, "offsetHeight", "get").mockImplementation(function () {
      return parseFloat(this.style.height) || 600;
    });
  });
  afterEach(() => vi.restoreAllMocks());

  it("opens from the card with every control showing, and stops rendering", async () => {
    stubFetch(FROZE);
    auth = { isAdmin: true, has: () => true };
    notesContext = { notes: [], reloadNotes: vi.fn() };
    let commits = 0;
    renderWithQuery(
      <Profiler id="graph" onRender={() => commits++}>
        <ChoiceGraphCard gameId={GAME_ID} title="A game" />
      </Profiler>,
    );
    fireEvent.click(await screen.findByRole("button", { name: "View all" }));
    const dialog = await screen.findByRole("dialog");
    expect(await within(dialog).findByTestId("choice-item-c2")).toBeInTheDocument();

    await new Promise((r) => setTimeout(r, 300));
    const settled = commits;
    await new Promise((r) => setTimeout(r, 300));
    expect(commits).toBe(settled);
    expect(commits).toBeLessThan(50);
  });
});
