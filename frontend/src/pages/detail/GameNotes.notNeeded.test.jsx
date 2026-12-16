// Frontend: the game Modify tab's notes mark sections Not needed in the form -
// a toggle changes the set, Mark empty sections asks the server which are
// empty, and neither writes - and only a catalogue editor gets either control.
import { useState } from "react";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";

import GameNotes from "./GameNotes";
import HGameNotes from "./HGameNotes";

let canCatalog = true;
vi.mock("../../contexts/AuthContext", () => ({
  useAuth: () => ({ has: (p) => canCatalog && p === "manage.catalog" }),
}));
const showToast = vi.fn();
vi.mock("../../hooks/useToast", () => ({ useToast: () => ({ showToast }) }));

// The template itself is NotesTemplate.notNeeded.test.jsx's subject; here it
// only shows what it was handed.
let templateProps = null;
vi.mock("../notes/NotesTemplate", () => ({
  default: (props) => {
    templateProps = props;
    return <div data-testid="notes" />;
  },
}));

function answer(body) {
  return Promise.resolve({ ok: true, json: () => Promise.resolve(body) });
}

beforeEach(() => {
  canCatalog = true;
  templateProps = null;
  showToast.mockReset();
  global.fetch = vi.fn();
});

const game = { system_id: "g1" };

// The Modify tab's part: it holds the marked keys in its form.
function Form({ initial = ["lore"], entry = game, onChange = () => {} }) {
  const [marked, setMarked] = useState(initial);
  return (
    <GameNotes
      game={entry}
      notNeeded={marked}
      onNotNeededChange={(keys) => {
        onChange(keys);
        setMarked(keys);
      }}
    />
  );
}

const markEmptyButton = () =>
  screen.getByRole("button", { name: "Mark empty sections not needed" });

describe("GameNotes Not needed marks", () => {
  it("changes the form alone when a section is toggled", () => {
    const onChange = vi.fn();
    render(<Form onChange={onChange} />);
    expect(templateProps.notNeeded).toEqual(["lore"]);
    act(() => templateProps.onNotNeededChange("timeline", true));
    expect(onChange).toHaveBeenLastCalledWith(["lore", "timeline"]);
    act(() => templateProps.onNotNeededChange("lore", false));
    expect(onChange).toHaveBeenLastCalledWith(["timeline"]);
    expect(global.fetch).not.toHaveBeenCalled();
  });

  it("adds the sections the server says are empty, and says to save", async () => {
    global.fetch.mockReturnValue(answer({ sections: ["lore", "remark", "timeline"] }));
    render(<Form />);
    fireEvent.click(markEmptyButton());
    await waitFor(() =>
      expect(templateProps.notNeeded).toEqual(["lore", "remark", "timeline"]),
    );
    expect(global.fetch).toHaveBeenCalledTimes(1);
    const [url, options] = global.fetch.mock.calls[0];
    expect(url).toBe("/api/note-section-marks/game/g1/empty");
    expect(options?.method ?? "GET").toBe("GET");
    expect(showToast).toHaveBeenCalledWith(
      "success",
      "Marked 2 empty sections not needed. Press Save to keep them.",
    );
  });

  it("says so when every empty section is marked already", async () => {
    global.fetch.mockReturnValue(answer({ sections: ["lore"] }));
    const onChange = vi.fn();
    render(<Form onChange={onChange} />);
    fireEvent.click(markEmptyButton());
    await waitFor(() =>
      expect(showToast).toHaveBeenCalledWith("success", "No empty section left to mark."),
    );
    expect(onChange).not.toHaveBeenCalled();
  });

  it("drops the answer when another game has been opened meanwhile", async () => {
    let resolve;
    global.fetch.mockReturnValue(new Promise((r) => (resolve = r)));
    const onChange = vi.fn();
    const { rerender } = render(<Form onChange={onChange} />);
    fireEvent.click(markEmptyButton());
    rerender(<Form onChange={onChange} entry={{ system_id: "g2" }} />);
    await act(async () => resolve(await answer({ sections: ["remark"] })));
    expect(onChange).not.toHaveBeenCalled();
  });

  it("gives a viewer without manage.catalog neither control", () => {
    canCatalog = false;
    render(<Form />);
    expect(
      screen.queryByRole("button", { name: "Mark empty sections not needed" }),
    ).not.toBeInTheDocument();
    expect(templateProps.onNotNeededChange).toBeUndefined();
  });

  it("does the same for an h-game", async () => {
    global.fetch.mockReturnValue(answer({ sections: ["remark"] }));
    const onChange = vi.fn();
    render(
      <HGameNotes hGame={{ system_id: "h1" }} notNeeded={[]} onNotNeededChange={onChange} />,
    );
    fireEvent.click(markEmptyButton());
    await waitFor(() => expect(onChange).toHaveBeenCalledWith(["remark"]));
    expect(global.fetch.mock.calls[0][0]).toBe("/api/note-section-marks/h-game/h1/empty");
  });
});
