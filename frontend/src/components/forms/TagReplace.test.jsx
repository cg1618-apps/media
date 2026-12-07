// TagReplace's contracts: the picker lists the series' and then the rest of
// the franchise's other entries that carry a tag, a pick REPLACES each named
// field with the source's value - clearing one the source has empty - and a
// field the picker is not given (exclusive_source, on anime) is never touched
// however much the source holds of it.
import { useState } from "react";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";

import TagCompare from "./TagCompare";
import TagReplace from "./TagReplace";
import useTagSources from "../../hooks/useTagSources";
import { GENRE_LABEL_KEYS } from "../../lib/genreLabelFields";

const SIBLINGS = [
  // Newest first, as the list endpoint returns them: the franchise-only entry
  // comes before the same-series one, so series-first ordering is the
  // picker's doing and not the fixture's.
  {
    system_id: "e4",
    anime_name_cn: "劇場版",
    series_id: "s2",
    genre_main: "Drama",
    genre_sub: "",
    label: "",
  },
  {
    system_id: "e1",
    anime_name_cn: "第一季",
    series_id: "s1",
    genre_main: "Action, Fantasy",
    genre_sub: "",
    label: "原創",
    exclusive_source: "Netflix",
  },
  // The entry being edited: never offered as its own source.
  { system_id: "e2", anime_name_cn: "第二季", series_id: "s1", genre_main: "Action" },
  // Nothing to copy, so not offered either.
  { system_id: "e3", anime_name_cn: "OVA", series_id: "s1", genre_main: "", label: null },
];

function stubList(list = SIBLINGS) {
  const fetchMock = vi.fn(() =>
    Promise.resolve({ ok: true, json: () => Promise.resolve(list) }),
  );
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

// TagReplace is controlled: its onChange is the form's `ua`, so a minimal
// parent holds the state.
function Form({
  initial,
  spy,
  entryId = "e2",
  franchiseId = "f1",
  seriesId = "s1",
  fields = GENRE_LABEL_KEYS,
  what,
}) {
  const [values, setValues] = useState(initial);
  const tags = useTagSources({
    mediaType: "anime",
    franchiseId,
    seriesId,
    entryId,
    fields,
    what,
    onChange: (k, v) => {
      spy(k, v);
      setValues((p) => ({ ...p, [k]: v }));
    },
  });
  return (
    <>
      <TagReplace tags={tags} />
      {fields.map((key) => (
        <TagCompare key={key} tags={tags} field={key} value={values[key]} />
      ))}
    </>
  );
}

afterEach(() => {
  vi.unstubAllGlobals();
});

const LABEL = "Replace genres & labels from";

it("lists the series' entries first, then the rest of the franchise", async () => {
  const fetchMock = stubList();
  render(<Form initial={{}} spy={vi.fn()} />);

  const picker = await screen.findByLabelText(LABEL);
  expect(fetchMock.mock.calls[0][0]).toBe("/api/anime/?franchise_id=f1");
  const groups = [...picker.querySelectorAll("optgroup")].map((g) => [
    g.label,
    [...g.querySelectorAll("option")].map((o) => o.textContent),
  ]);
  // exclusive_source does not count towards the number shown.
  expect(groups).toEqual([
    ["This series", ["第一季 (3)"]],
    ["Rest of the franchise", ["劇場版 (1)"]],
  ]);
  expect(picker.querySelector("option").textContent).toBe(
    "Replace genres & labels from…",
  );
});

it("lists the franchise flat when the entry has no series", async () => {
  stubList();
  render(<Form initial={{}} spy={vi.fn()} seriesId={null} />);

  const picker = await screen.findByLabelText(LABEL);
  expect(picker.querySelectorAll("optgroup")).toHaveLength(0);
  const options = [...picker.querySelectorAll("option")].map((o) => o.textContent);
  expect(options).toEqual(["Replace genres & labels from…", "劇場版 (1)", "第一季 (3)"]);
});

it("replaces each field with the source's, clearing one the source has empty", async () => {
  stubList();
  const spy = vi.fn();
  render(
    <Form
      initial={{ genre_main: "Comedy", genre_sub: "Isekai", label: "", exclusive_source: "" }}
      spy={spy}
    />,
  );

  const picker = await screen.findByLabelText(LABEL);
  fireEvent.change(picker, { target: { value: "e1" } });

  await waitFor(() => expect(spy).toHaveBeenCalled());
  // genre_main is replaced, not merged: Comedy is gone. genre_sub held
  // Isekai and the source holds none, so it is cleared - that is the
  // difference from a merge, and the fixture's non-empty genre_sub is what
  // makes this assertion bite.
  expect(Object.fromEntries(spy.mock.calls)).toEqual({
    genre_main: "Action, Fantasy",
    genre_sub: "",
    label: "原創",
  });
  // The fixture's exclusive_source is non-empty, so this proves the replace
  // skipped it rather than finding nothing to copy.
  expect(spy.mock.calls.map(([k]) => k)).not.toContain("exclusive_source");
  expect(await screen.findByRole("status")).toHaveTextContent(
    "Replaced genres & labels with 第一季's. Save to keep them.",
  );
});

it("names what it replaces in its own words when given them", async () => {
  stubList([{ system_id: "e1", anime_name_cn: "第一季", series_id: "s1", genre_main: "A" }]);
  render(<Form initial={{}} spy={vi.fn()} fields={["genre_main"]} what="genres" />);
  const picker = await screen.findByLabelText("Replace genres from");
  fireEvent.change(picker, { target: { value: "e1" } });
  expect(await screen.findByRole("status")).toHaveTextContent(
    "Replaced genres with 第一季's. Save to keep them.",
  );
});

it("renders nothing without a franchise, and fetches nothing", () => {
  const fetchMock = stubList();
  const { container } = render(<Form initial={{}} spy={vi.fn()} franchiseId="" />);
  expect(container).toBeEmptyDOMElement();
  expect(fetchMock).not.toHaveBeenCalled();
});

// Modify: edit and save media entry A, switch to its sibling B, replace from
// A. The list read while A was open holds A's tags as they were before the
// save; the replace must use A's saved ones.
const A_BEFORE = {
  system_id: "a",
  anime_name_cn: "第一季",
  series_id: "s1",
  genre_main: "Action",
  genre_sub: "",
  label: "",
};
const A_SAVED = { ...A_BEFORE, genre_main: "Action, Drama", genre_sub: "Isekai", label: "原創" };
const B = { system_id: "b", anime_name_cn: "第二季", series_id: "s1", genre_main: "Comedy" };

function stubServer(state) {
  const fetchMock = vi.fn((url) => {
    const body = url.includes("?franchise_id=")
      ? [state.a, B]
      : url.endsWith("/a")
        ? state.a
        : B;
    return Promise.resolve({ ok: true, json: () => Promise.resolve(body) });
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

it("replaces from the source's saved tags after it was saved and the form switched", async () => {
  const state = { a: A_BEFORE };
  stubServer(state);
  const spy = vi.fn();
  const { rerender } = render(<Form initial={{}} spy={spy} entryId="a" />);
  await screen.findByLabelText(LABEL);

  state.a = A_SAVED; // A is saved
  rerender(<Form initial={{}} spy={spy} entryId="b" />);
  const picker = await screen.findByLabelText(LABEL);
  fireEvent.change(picker, { target: { value: "a" } });

  await waitFor(() => expect(spy).toHaveBeenCalledTimes(3));
  expect(Object.fromEntries(spy.mock.calls)).toEqual({
    genre_main: "Action, Drama",
    genre_sub: "Isekai",
    label: "原創",
  });
});

it("replaces from the source's saved tags when the form did not switch (Add)", async () => {
  const state = { a: A_BEFORE };
  stubServer(state);
  const spy = vi.fn();
  render(<Form initial={{}} spy={spy} entryId={undefined} />);
  const picker = await screen.findByLabelText(LABEL);

  state.a = A_SAVED; // A changes after the list was read
  fireEvent.change(picker, { target: { value: "a" } });

  await waitFor(() => expect(spy).toHaveBeenCalledTimes(3));
  expect(Object.fromEntries(spy.mock.calls)).toEqual({
    genre_main: "Action, Drama",
    genre_sub: "Isekai",
    label: "原創",
  });
});

it("refreshes the offered media entries when the picker is focused", async () => {
  const list = [A_BEFORE];
  const fetchMock = vi.fn(() =>
    Promise.resolve({ ok: true, json: () => Promise.resolve([...list]) }),
  );
  vi.stubGlobal("fetch", fetchMock);
  render(<Form initial={{}} spy={vi.fn()} entryId={undefined} />);
  const picker = await screen.findByLabelText(LABEL);
  list.push({ ...B, system_id: "c", anime_name_cn: "第三季" });
  fireEvent.focus(picker);
  await waitFor(() =>
    expect([...picker.querySelectorAll("option")].map((o) => o.textContent)).toContain(
      "第三季 (1)",
    ),
  );
});

// --- Compare with… ------------------------------------------------------------

const COMPARE = "Compare genres & labels with";
const runsOf = (field) => {
  const box = document.querySelector(`[data-compare="${field}"]`);
  if (!box) return null;
  return Object.fromEntries(
    [...box.querySelectorAll("[data-run]")].map((run) => [
      run.dataset.run,
      [...run.querySelectorAll("span:not(:first-child)")].map((c) => c.textContent),
    ]),
  );
};

it("offers the same media entries to compare with as to replace from", async () => {
  stubList();
  render(<Form initial={{}} spy={vi.fn()} />);
  const replace = await screen.findByLabelText(LABEL);
  const compare = screen.getByLabelText(COMPARE);
  const offered = (select) =>
    [...select.querySelectorAll("option")].slice(1).map((o) => o.textContent);
  expect(offered(compare)).toEqual(offered(replace));
  expect(compare.querySelector("option").textContent).toBe("Compare with…");
});

it("marks each field's tags shared, only here or only there, replacing nothing", async () => {
  stubList();
  const spy = vi.fn();
  render(
    <Form
      initial={{ genre_main: "Action, Comedy", genre_sub: "Isekai", label: "原創" }}
      spy={spy}
    />,
  );
  fireEvent.change(await screen.findByLabelText(COMPARE), { target: { value: "e1" } });

  await waitFor(() => expect(runsOf("genre_main")).not.toBeNull());
  expect(runsOf("genre_main")).toEqual({
    Shared: ["Action"],
    "Only here": ["Comedy"],
    "Only there": ["Fantasy"],
  });
  expect(runsOf("genre_sub")).toEqual({ "Only here": ["Isekai"] });
  expect(runsOf("label")).toEqual({ Shared: ["原創"] });
  expect(spy).not.toHaveBeenCalled();
  expect(screen.getByLabelText(COMPARE)).toHaveValue("e1");
});

it("compares with this form's current values as they change", async () => {
  stubList();
  render(<Form initial={{ genre_main: "Comedy" }} spy={vi.fn()} />);
  fireEvent.change(await screen.findByLabelText(COMPARE), { target: { value: "e1" } });
  await waitFor(() => expect(runsOf("genre_main")).not.toBeNull());
  expect(runsOf("genre_main")["Only here"]).toEqual(["Comedy"]);

  // Replacing from the compared media entry makes every tag shared.
  fireEvent.change(screen.getByLabelText(LABEL), { target: { value: "e1" } });
  await waitFor(() =>
    expect(runsOf("genre_main")).toEqual({ Shared: ["Action", "Fantasy"] }),
  );
});

it("clears the comparison when the franchise or series changes, or on the blank option", async () => {
  stubList();
  const { rerender } = render(<Form initial={{}} spy={vi.fn()} />);
  const pick = async () => {
    fireEvent.change(await screen.findByLabelText(COMPARE), { target: { value: "e1" } });
    await waitFor(() => expect(runsOf("genre_main")).not.toBeNull());
  };

  await pick();
  rerender(<Form initial={{}} spy={vi.fn()} seriesId="s2" />);
  expect(runsOf("genre_main")).toBeNull();
  expect(screen.getByLabelText(COMPARE)).toHaveValue("");

  await pick();
  rerender(<Form initial={{}} spy={vi.fn()} seriesId="s2" franchiseId="f2" />);
  expect(runsOf("genre_main")).toBeNull();

  rerender(<Form initial={{}} spy={vi.fn()} seriesId="s2" />);
  await pick();
  fireEvent.change(screen.getByLabelText(COMPARE), { target: { value: "" } });
  await waitFor(() => expect(runsOf("genre_main")).toBeNull());
});

it("clears the comparison when the compared media entry leaves the list", async () => {
  const list = [...SIBLINGS];
  vi.stubGlobal(
    "fetch",
    vi.fn(() => Promise.resolve({ ok: true, json: () => Promise.resolve([...list]) })),
  );
  render(<Form initial={{}} spy={vi.fn()} />);
  const compare = await screen.findByLabelText(COMPARE);
  fireEvent.change(compare, { target: { value: "e1" } });
  await waitFor(() => expect(runsOf("genre_main")).not.toBeNull());

  list.splice(list.findIndex((e) => e.system_id === "e1"), 1);
  fireEvent.focus(compare);
  await waitFor(() => expect(runsOf("genre_main")).toBeNull());
});
