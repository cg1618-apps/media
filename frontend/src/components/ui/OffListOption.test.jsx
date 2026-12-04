import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import OffListOption from "./OffListOption";
import StatusOptions from "./StatusOptions";

function renderSelect(children, value) {
  return render(
    <select aria-label="Field" value={value} onChange={() => {}}>
      <option value="">—</option>
      {children}
    </select>,
  );
}

describe("OffListOption", () => {
  it("shows a stored value its list does not offer, marked and selected", () => {
    renderSelect(
      <OffListOption owner="anime" field="airing_status" options={["Airing"]} value="Airng" />,
      "Airng",
    );
    expect(screen.getByRole("option", { name: "Airng (not on its list)" })).toBeInTheDocument();
    expect(screen.getByRole("combobox", { name: "Field" })).toHaveValue("Airng");
  });

  it("adds nothing for a value on the list", () => {
    renderSelect(
      <OffListOption owner="anime" field="airing_status" options={["Airing"]} value="Airing" />,
      "",
    );
    expect(screen.queryByText(/not on its list/)).toBeNull();
  });

  it("adds nothing for a field that is not a fixed choice", () => {
    renderSelect(
      <OffListOption owner="anime" field="season_num" options={[1, 2]} value="7" />,
      "",
    );
    expect(screen.queryByText(/not on its list/)).toBeNull();
  });

  it("StatusOptions shows a stored status off its list", () => {
    renderSelect(<StatusOptions statuses={["Active", "Paused"]} value="Watching" />, "Watching");
    expect(screen.getByRole("option", { name: "Watching (not on its list)" })).toBeInTheDocument();
  });
});
