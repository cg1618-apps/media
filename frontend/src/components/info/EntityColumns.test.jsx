// Frontend: an entity page's columns, wide and narrow.
//
// On a narrow screen the rating, naming and profile sit beside the cover with
// one profile field to a row, and a character's tags keep a full-width card
// under a name of their own, so no page shows two Profile cards.
import { render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import EntityColumns from "./EntityColumns";

const setWide = (matches) =>
  vi.stubGlobal("matchMedia", () => ({
    matches,
    addEventListener: () => {},
    removeEventListener: () => {},
  }));

function mount(props) {
  return render(
    <EntityColumns
      heading={<h1>Aira</h1>}
      cover={<img alt="cover" />}
      rating={<p>my rating</p>}
      links={<p>links</p>}
      naming={<p>naming</p>}
      profileRows={[
        [
          { label: "Role", value: "Core" },
          { label: "Gender", value: "F" },
        ],
      ]}
      {...props}
    >
      <p>body</p>
    </EntityColumns>,
  );
}

const TAGS = { tagRows: [{ label: "Trait", value: "Loud" }], profileNote: "a note" };
const order = (container, ...texts) => texts.map((t) => container.textContent.indexOf(t));
const cardOf = (text) => screen.getByText(text).closest("section");

afterEach(() => vi.unstubAllGlobals());

describe("EntityColumns", () => {
  it("keeps one Profile card, tags included, on a wide screen", () => {
    setWide(true);
    const { container } = mount(TAGS);
    expect(screen.getAllByText("Profile")).toHaveLength(1);
    expect(screen.queryByText("Appearance & Trait")).toBeNull();
    expect(cardOf("Core")).toBe(cardOf("Loud"));
    expect(screen.getByText("Role").parentElement.parentElement).toBe(
      screen.getByText("Gender").parentElement.parentElement,
    );
    const at = order(container, "Aira", "my rating", "links", "naming", "Profile", "body");
    expect(at).toEqual([...at].sort((a, b) => a - b));
  });

  it("puts rating, naming and profile beside the cover on a narrow screen", () => {
    setWide(false);
    const { container } = mount(TAGS);
    const beside = screen.getByAltText("cover").parentElement.nextElementSibling;
    for (const text of ["my rating", "naming", "Core"]) {
      expect(beside).toContainElement(screen.getByText(text));
    }
    expect(beside).not.toContainElement(screen.getByText("links"));
    const at = order(container, "Aira", "my rating", "naming", "Profile", "links", "body");
    expect(at).toEqual([...at].sort((a, b) => a - b));
  });

  it("gives each profile field its own row, and the tags their own card, when narrow", () => {
    setWide(false);
    mount(TAGS);
    expect(screen.getByText("Role").parentElement.nextElementSibling).toBe(
      screen.getByText("Gender").parentElement,
    );
    expect(screen.getAllByText("Profile")).toHaveLength(1);
    expect(cardOf("Loud")).toHaveTextContent("Appearance & Trait");
    expect(cardOf("Loud")).not.toBe(cardOf("Core"));
    expect(screen.getByText("a note")).toBeInTheDocument();
  });

  it("draws no tag card for an entity without tags", () => {
    setWide(false);
    mount();
    expect(screen.getByText("Core")).toBeInTheDocument();
    expect(screen.queryByText("Appearance & Trait")).toBeNull();
  });
});
