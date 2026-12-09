// The pop-up a save shows when a group it would create shares a name with an
// existing one: use that one, create a new one anyway, or stop.
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import GroupMatchModal from "./GroupMatchModal";

const MATCHES = [
  { system_id: "s-1", name: "Frieren S1", franchise: "Frieren" },
  { system_id: "s-2", name: "Frieren S2", franchise: "Frieren" },
];

function mount(props = {}) {
  const handlers = { onUseExisting: vi.fn(), onCreateNew: vi.fn(), onCancel: vi.fn() };
  render(
    <GroupMatchModal kind="series" text="Frieren" matches={MATCHES} {...handlers} {...props} />
  );
  return handlers;
}

describe("GroupMatchModal", () => {
  it("names every match, each with its own Use existing", () => {
    mount();
    const dialog = screen.getByRole("dialog", { name: "Existing series" });
    expect(within(dialog).getByText("Frieren S1")).toBeInTheDocument();
    expect(within(dialog).getByText("Frieren S2")).toBeInTheDocument();
    expect(within(dialog).getAllByRole("button", { name: "Use existing" })).toHaveLength(2);
  });

  it("Use existing hands back the chosen match", async () => {
    const user = userEvent.setup();
    const { onUseExisting, onCreateNew } = mount();
    const row = screen.getByText("Frieren S2").closest("tr");
    await user.click(within(row).getByRole("button", { name: "Use existing" }));
    expect(onUseExisting).toHaveBeenCalledWith(MATCHES[1]);
    expect(onCreateNew).not.toHaveBeenCalled();
  });

  it("Create new and Cancel each answer on their own", async () => {
    const user = userEvent.setup();
    const { onUseExisting, onCreateNew, onCancel } = mount();
    await user.click(screen.getByRole("button", { name: "Create new" }));
    expect(onCreateNew).toHaveBeenCalledTimes(1);
    await user.click(screen.getByRole("button", { name: "Cancel" }));
    expect(onCancel).toHaveBeenCalledTimes(1);
    expect(onUseExisting).not.toHaveBeenCalled();
  });

  it("shows a franchise match's types", () => {
    mount({
      kind: "franchise",
      matches: [{ system_id: "f-1", name: "Frieren", franchise_type: "Anime, Manga" }],
    });
    expect(screen.getByRole("dialog", { name: "Existing franchise" })).toBeInTheDocument();
    expect(screen.getByText("Anime, Manga")).toBeInTheDocument();
  });
});
