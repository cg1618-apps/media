// Frontend: the Does not exist mark on a Modify form field. The button shows
// only under a completeness provider, on a field that applies and holds no
// value; a marked field shows its greyed mark in place of its input.
import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { Field } from "./FormField";
import { MarkableBlock } from "./FieldMark";
import { CompletenessProvider } from "../../contexts/CompletenessContext";

const fields = {
  mal_link: { key: "mal_link", label: "MAL Link", applies: true, filled: false },
  studio: { key: "studio", label: "Studio", applies: true, filled: true },
  season_part: { key: "season_part", label: "Season/Part", applies: false, filled: false },
  cast: { key: "cast", label: "Cast", applies: true, filled: false },
};

function form(marks = [], toggle = vi.fn()) {
  return render(
    <CompletenessProvider value={{ fields, marks: new Set(marks), toggle }}>
      <Field label="MAL Link" markKey="mal_link">
        <input aria-label="mal" />
      </Field>
      <Field label="Studio" markKey="studio">
        <input aria-label="studio" />
      </Field>
      <Field label="Season" markKey="season_part">
        <input aria-label="season" />
      </Field>
      <MarkableBlock markKey="cast">
        <div>cast editor</div>
      </MarkableBlock>
    </CompletenessProvider>,
  );
}

describe("Does not exist marks", () => {
  it("draws a button only on a blank field that applies", () => {
    form();
    expect(screen.getByRole("button", { name: "Mark MAL Link as does not exist" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "Mark Cast as does not exist" })).toBeTruthy();
    expect(screen.queryByRole("button", { name: /Studio/ })).toBeNull();
    expect(screen.queryByRole("button", { name: /Season/ })).toBeNull();
  });

  it("toggles the field's key", () => {
    const toggle = vi.fn();
    form([], toggle);
    fireEvent.click(screen.getByRole("button", { name: "Mark MAL Link as does not exist" }));
    expect(toggle).toHaveBeenCalledWith("mal_link");
  });

  it("shows a marked field greyed in place of its input", () => {
    form(["mal_link", "cast"]);
    expect(screen.queryByLabelText("mal")).toBeNull();
    expect(screen.queryByText("cast editor")).toBeNull();
    expect(screen.getByText("MAL Link — does not exist")).toBeTruthy();
    expect(
      screen.getByRole("button", { name: "Unmark MAL Link" }).getAttribute("aria-pressed"),
    ).toBe("true");
    expect(screen.getByLabelText("studio")).toBeTruthy();
  });

  it("draws nothing without a provider", () => {
    render(
      <Field label="MAL Link" markKey="mal_link">
        <input aria-label="mal" />
      </Field>,
    );
    expect(screen.queryByRole("button")).toBeNull();
    expect(screen.getByLabelText("mal")).toBeTruthy();
  });
});
