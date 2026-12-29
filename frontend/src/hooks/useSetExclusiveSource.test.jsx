// useSetExclusiveSource: picking a platform writes both fields and unmarks Main
// Sources; clearing it writes the one field.
import { renderHook } from "@testing-library/react";
import { expect, it, vi } from "vitest";

import { CompletenessProvider } from "../contexts/CompletenessContext";
import { useSetExclusiveSource } from "./useSetExclusiveSource";

function setup(form, marks = []) {
  const u = vi.fn();
  const toggle = vi.fn();
  const value = {
    fields: { main_sources: { label: "Main Sources", applies: true, filled: false } },
    marks: new Set(marks),
    toggle,
  };
  const { result } = renderHook(() => useSetExclusiveSource(form, u), {
    wrapper: ({ children }) => (
      <CompletenessProvider value={value}>{children}</CompletenessProvider>
    ),
  });
  return { set: result.current, u, toggle };
}

const row = { kind: "access", bucket: "main", name: "Netflix", url: "", available: true };

it("unmarks Main Sources marked Does not exist, since it now holds a row", () => {
  const { set, u, toggle } = setup({ sources: [] }, ["main_sources"]);
  set("Netflix");
  expect(u).toHaveBeenCalledWith("sources", [row]);
  expect(toggle).toHaveBeenCalledWith("main_sources");
});

it("toggles nothing when Main Sources is not marked", () => {
  const { set, toggle } = setup({ sources: [] });
  set("Netflix");
  expect(toggle).not.toHaveBeenCalled();
});

it("leaves the sources alone when cleared", () => {
  const { set, u, toggle } = setup({ sources: [row] }, ["main_sources"]);
  set("");
  expect(u.mock.calls).toEqual([["exclusive_source", ""]]);
  expect(toggle).not.toHaveBeenCalled();
});
