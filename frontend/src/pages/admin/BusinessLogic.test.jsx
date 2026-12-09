// The read-only Business Logic page.
//
// Pins that the steps render numbered in the order the data gives them, a
// step's `on` beside it and its nested steps numbered under it, that no
// lede sentence sits above the topics, and that the topics and their steps
// follow the code's order (app/services/calculation.py,
// app/services/domain/post_processing.py, app/services/pipelines/).
import { render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";

import BusinessLogic from "./BusinessLogic";
import { BUSINESS_LOGIC_TOPICS } from "./businessLogicTopics";

function renderPage(props) {
  return render(
    <MemoryRouter>
      <BusinessLogic {...props} />
    </MemoryRouter>,
  );
}

const titles = (steps) => steps.map((s) => (typeof s === "string" ? s : s.title));
const topic = (key) => BUSINESS_LOGIC_TOPICS.find((t) => t.key === key);

describe("BusinessLogic", () => {
  it("renders each step numbered, with its `on` and nested steps", () => {
    const topics = [
      {
        key: "demo",
        title: "Demo",
        steps: ["First", { title: "Second", on: "Anime", steps: ["Inner"] }],
      },
    ];
    renderPage({ topics });

    expect(within(screen.getByTestId("topic-demo")).getByText("Demo")).toBeInTheDocument();
    expect(within(screen.getByTestId("demo-1")).getByText("First")).toBeInTheDocument();
    expect(within(screen.getByTestId("demo-2")).getByText("Anime")).toBeInTheDocument();
    expect(within(screen.getByTestId("demo-2.1")).getByText("Inner")).toBeInTheDocument();
  });

  it("has a topic per pipeline, in order", () => {
    expect(BUSINESS_LOGIC_TOPICS.map((t) => t.title)).toEqual([
      "Post-processing",
      "Sync",
      "Calculate All",
      "Calculate & Review",
      "Autofill & Update",
      "Autofill & Update (entity)",
      "Fill",
      "Replace",
      "Fill All / Replace All",
      "Pull",
      "Backup",
      "Clean Orphans",
      "Calculate & Fix runs and checks",
    ]);
  });

  it("lists post-processing's parts in post_processing.py's order", () => {
    expect(titles(topic("post-processing").steps)).toEqual([
      "Count cleanup",
      "Bahamut link marked available",
      "Season from Japanese release month",
      "Season part from name",
      "\"Season 1\" when it is the franchise's only one",
      "SteamDB link from the Steam appid",
      "Anime Movie ONA dates",
      "Status default",
      "Completion agreement",
    ]);
  });

  it("lists Sync's parts in sync_type's order", () => {
    expect(titles(topic("sync").steps)).toEqual([
      "Seasonal rows",
      "Tag scopes",
      "Book totals and reader's position",
      "H-Comic region columns",
      "Size groups",
      "Built-in orders",
      "Labels",
    ]);
  });

  it("lists Calculate All's steps in calculate_work_steps' order", () => {
    expect(titles(topic("calculate-all").steps)).toEqual([
      "Ids read from links",
      "Post-processing",
      "Seed sequel relations",
      "Sync",
    ]);
  });

  it("lists entity Autofill's steps in the /autofill routes' order", () => {
    const steps = topic("entity-autofill").steps;
    expect(titles(steps)).toEqual([
      "Ids read from links",
      "No source link: 422, nothing fetched",
      "Fetch, blank fields only",
      "Display name prefers a filled CN name",
      "Save",
      "Result shown; not logged",
    ]);
    expect(titles(steps[2].steps)).toEqual([
      "MAL",
      "IGDB id looked up from the page link's slug",
      "IGDB",
      "TMDB, by the IMDb id",
    ]);
  });

  it("renders the real content with no lede above it", () => {
    const { container } = renderPage();
    expect(screen.getByRole("heading", { name: "Business Logic" })).toBeInTheDocument();
    expect(container.querySelector("header p")).toBeNull();
    expect(within(screen.getByTestId("calculate-all-4")).getByText("Sync")).toBeInTheDocument();
    expect(
      within(screen.getByTestId("calculate-fix-2")).getByText("Runs"),
    ).toBeInTheDocument();
  });
});
