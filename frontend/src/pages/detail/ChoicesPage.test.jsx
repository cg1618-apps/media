// Frontend: the choice graph on a page of its own.
//
// The page draws the same workspace as the popup, for the game the URL names,
// with a way back to its detail page and no Close.
import { screen } from "@testing-library/react";
import { Route, Routes } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { GRAPH, renderWithQuery, stubFetch, stubFlowDom } from "../../components/game-choices/testGraph";
import ChoicesPage from "./ChoicesPage";

let auth;
vi.mock("../../contexts/AuthContext", () => ({ useAuth: () => auth }));
vi.mock("../../contexts/PageTitleContext", () => ({ usePageTitle: () => {} }));
vi.mock("../notes/NotesContext", () => ({
  NotesProvider: ({ children }) => children,
  useOptionalNotes: () => null,
}));

let item;
vi.mock("../../hooks/useMediaItem", () => ({ useMediaItem: () => item }));

const GAME = { system_id: "g-1", public_id: 12, game_name_en: "Elden Ring", game_name_cn: "艾爾登法環" };

function renderAt(path, type = "game") {
  return renderWithQuery(
    <Routes>
      <Route path={`/choices/${type}/:publicId`} element={<ChoicesPage type={type} />} />
    </Routes>,
    { path },
  );
}

beforeEach(() => {
  stubFlowDom();
  auth = { isAdmin: true, has: () => true };
  item = { isLoading: false, isError: false, data: GAME };
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("ChoicesPage", () => {
  it("draws the game's graph with the popup's controls and a way back", async () => {
    const fetchMock = stubFetch(GRAPH);
    renderAt("/choices/game/12");
    expect(await screen.findByTestId("choice-item-n-start")).toBeInTheDocument();
    expect(fetchMock.mock.calls[0][0]).toBe("/api/game-choice/graph?game_id=g-1");
    expect(screen.getByRole("button", { name: "Add block" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Starts & endings/ })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Back to the page/ })).toHaveAttribute(
      "href",
      "/game/12/elden-ring",
    );
    // A page, not a popup: nothing to close.
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(screen.queryByRole("button", { name: "Close" })).toBeNull();
  });

  it("says so when the game cannot be read", () => {
    stubFetch(GRAPH);
    item = { isLoading: false, isError: true, error: new Error("Not found"), data: undefined };
    renderAt("/choices/game/99");
    expect(screen.getByText(/Error Loading Choices/)).toBeInTheDocument();
  });
});
