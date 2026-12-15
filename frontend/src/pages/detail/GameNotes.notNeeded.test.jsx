// Frontend: the game Modify tab's notes write their Not needed marks - one
// section's toggle replaces the set, Mark empty sections asks the server
// which are empty - and only a catalogue editor gets either control.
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

const game = { system_id: "g1", note_section_marks: { lore: "not_needed" } };

describe("GameNotes Not needed marks", () => {
  it("hands the template the stored marks and a change handler", () => {
    render(<GameNotes game={game} />);
    expect(templateProps.notNeeded).toEqual(["lore"]);
    expect(typeof templateProps.onNotNeededChange).toBe("function");
  });

  it("writes the whole set when a section is toggled", async () => {
    global.fetch.mockReturnValue(
      answer({ note_section_marks: { lore: "not_needed", timeline: "not_needed" } }),
    );
    render(<GameNotes game={game} />);
    await act(() => templateProps.onNotNeededChange("timeline", true));
    const [url, options] = global.fetch.mock.calls[0];
    expect(url).toBe("/api/note-section-marks/game/g1");
    expect(options.method).toBe("PUT");
    expect(JSON.parse(options.body)).toEqual({ sections: ["lore", "timeline"] });
    expect(templateProps.notNeeded).toEqual(["lore", "timeline"]);
  });

  it("marks the empty sections through the server", async () => {
    global.fetch.mockReturnValue(
      answer({
        note_section_marks: { lore: "not_needed", remark: "not_needed" },
        marked: ["remark"],
      }),
    );
    render(<GameNotes game={game} />);
    fireEvent.click(screen.getByRole("button", { name: "Mark empty sections not needed" }));
    await waitFor(() => expect(templateProps.notNeeded).toEqual(["lore", "remark"]));
    const [url, options] = global.fetch.mock.calls[0];
    expect(url).toBe("/api/note-section-marks/game/g1/mark-empty");
    expect(options.method).toBe("POST");
    expect(showToast).toHaveBeenCalledWith("success", "Marked 1 empty section not needed.");
  });

  it("gives a viewer without manage.catalog neither control", () => {
    canCatalog = false;
    render(<GameNotes game={game} />);
    expect(
      screen.queryByRole("button", { name: "Mark empty sections not needed" }),
    ).not.toBeInTheDocument();
    expect(templateProps.onNotNeededChange).toBeUndefined();
  });

  it("does the same for an h-game", async () => {
    global.fetch.mockReturnValue(answer({ note_section_marks: null }));
    render(<HGameNotes hGame={{ system_id: "h1", note_section_marks: null }} />);
    expect(templateProps.notNeeded).toEqual([]);
    await act(() => templateProps.onNotNeededChange("remark", false));
    expect(global.fetch.mock.calls[0][0]).toBe("/api/note-section-marks/h-game/h1");
  });
});
