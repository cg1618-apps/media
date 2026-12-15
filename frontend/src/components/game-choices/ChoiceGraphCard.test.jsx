// Frontend: the choice graph's preview card.
//
// Pins the card's three faces - empty, populated and failed - and that the
// first-block action and the done count follow their own permissions:
// manage.catalog (isAdmin) for the first, self.personal_notes for the second.
// The preview is the main story's, a group's items showing only on the tabs;
// the endings count is every group's.
import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import ChoiceGraphCard from "./ChoiceGraphCard";
import {
  EMPTY_GRAPH,
  GAME_ID,
  GRAPH,
  SIDE,
  renderWithQuery,
  stubFetch,
  stubFlowDom,
} from "./testGraph";

let auth;
vi.mock("../../contexts/AuthContext", () => ({ useAuth: () => auth }));

const viewer = ({ isAdmin = false, perms = [] } = {}) => ({
  isAdmin,
  has: (p) => perms.includes(p),
});

beforeEach(() => {
  stubFlowDom();
  auth = viewer();
});

afterEach(() => {
  vi.unstubAllGlobals();
  document.body.style.overflow = "";
});

describe("ChoiceGraphCard", () => {
  it("is titled and reads the graph for its game", async () => {
    const fetchMock = stubFetch(GRAPH);
    renderWithQuery(<ChoiceGraphCard gameId={GAME_ID} title="Game" />);
    expect(screen.getByText("分歧 Choices")).toBeInTheDocument();
    await screen.findByTestId("choice-preview");
    expect(fetchMock.mock.calls[0][0]).toBe(`/api/game-choice/graph?game_id=${GAME_ID}`);
  });

  it("offers an admin the first block on an empty graph", async () => {
    stubFetch(EMPTY_GRAPH);
    auth = viewer({ isAdmin: true });
    renderWithQuery(<ChoiceGraphCard gameId={GAME_ID} />);

    expect(await screen.findByText(/No story parts yet/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "View all" })).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Add the first block" }));
    // The modal opens on the new-item form, a start by default.
    expect(await screen.findByRole("dialog")).toBeInTheDocument();
    expect(screen.getByText("New item")).toBeInTheDocument();
    expect(screen.getByLabelText("Type")).toHaveValue("block");
    expect(screen.getByLabelText("Kind")).toHaveValue("start");
  });

  it("shows the empty state without the action to anyone else", async () => {
    stubFetch(EMPTY_GRAPH);
    renderWithQuery(<ChoiceGraphCard gameId={GAME_ID} />);
    expect(await screen.findByText(/No story parts yet/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Add the first block" })).not.toBeInTheDocument();
  });

  it("draws the main story's preview and counts every ending done, groups included", async () => {
    stubFetch(GRAPH);
    auth = viewer({ perms: ["self.personal_notes"] });
    renderWithQuery(<ChoiceGraphCard gameId={GAME_ID} />);

    // Three endings: two in the main story (one done), one in the side group
    // (done). Parts and choices are not counted.
    const counts = await screen.findByTestId("choice-counts");
    expect(counts).toHaveTextContent(/^2 \/ 3 endings$/);
    expect(screen.getByRole("button", { name: "View all" })).toBeInTheDocument();
    // The done mark reaches the preview's block.
    await waitFor(() =>
      expect(screen.getByTestId("choice-item-n-good")).toHaveAttribute("data-done", "true"),
    );
    expect(screen.getByTestId("choice-item-n-bad")).toHaveAttribute("data-done", "false");
    expect(screen.getByTestId("choice-item-c-cross")).toHaveAttribute("data-type", "choice");
    expect(screen.getByTestId("choice-item-k-luck")).toHaveAttribute("data-type", "condition");
  });

  it("does not draw a group's items in the preview", async () => {
    stubFetch(GRAPH);
    renderWithQuery(<ChoiceGraphCard gameId={GAME_ID} />);
    const preview = await screen.findByTestId("choice-preview");
    await waitFor(() => expect(within(preview).getAllByTestId(/^choice-item-/)).toHaveLength(7));
    for (const id of ["q-start", "q-ask", "q-end"]) {
      expect(within(preview).queryByTestId(`choice-item-${id}`)).toBeNull();
    }
  });

  it("counts a group's endings even when the main story is empty", async () => {
    stubFetch({ ...GRAPH, nodes: GRAPH.nodes.filter((n) => n.group_id === SIDE) });
    auth = viewer({ perms: ["self.personal_notes"] });
    renderWithQuery(<ChoiceGraphCard gameId={GAME_ID} />);
    const counts = await screen.findByTestId("choice-counts");
    expect(counts).toHaveTextContent(/^1 \/ 1 ending$/);
  });

  it("gives a viewer who keeps no personal notes the total alone", async () => {
    stubFetch(GRAPH);
    renderWithQuery(<ChoiceGraphCard gameId={GAME_ID} />);
    const counts = await screen.findByTestId("choice-counts");
    expect(counts).toHaveTextContent(/^3 endings$/);
  });

  it("links to the full page when given its path", async () => {
    stubFetch(GRAPH);
    renderWithQuery(<ChoiceGraphCard gameId={GAME_ID} pagePath="/choices/game/12" />);
    await screen.findByTestId("choice-counts");
    expect(screen.getByRole("link", { name: "Open page" })).toHaveAttribute("href", "/choices/game/12");
  });

  it("offers no page link without a path (the mirror)", async () => {
    stubFetch(GRAPH);
    renderWithQuery(<ChoiceGraphCard gameId={GAME_ID} />);
    await screen.findByTestId("choice-counts");
    expect(screen.queryByRole("link", { name: "Open page" })).toBeNull();
  });

  it("says so when the graph cannot be read", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => ({
        ok: false,
        status: 500,
        statusText: "Server Error",
        json: async () => ({ detail: "boom" }),
      })),
    );
    renderWithQuery(<ChoiceGraphCard gameId={GAME_ID} />);
    expect(await screen.findByText(/Could not load the choices: boom/)).toBeInTheDocument();
  });
});
