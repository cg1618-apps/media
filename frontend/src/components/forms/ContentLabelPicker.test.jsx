// ContentLabelPicker's contracts for Modify's save: the picker reports the set
// it loaded, so the page can tell which labels the admin is ADDING, and an
// entry a label save has hidden from the admin's own mode is told apart from
// one that is merely unreachable. A 404 after a label save means hidden - a
// hidden entry answers as a missing one - while any other failure says nothing.
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";

import ContentLabelPicker, {
  entryHiddenFromSession,
  GROUP_SCOPE_NOTES,
  labelsAdded,
  saveCollectionLabels,
  saveFranchiseLabels,
  saveEntryLabels,
  saveSeriesLabels,
  withNsfw,
} from "./ContentLabelPicker";

afterEach(() => {
  vi.unstubAllGlobals();
});

function stubFetch(byUrl) {
  const fetchMock = vi.fn((url) => {
    const [status, body] = byUrl(url);
    return Promise.resolve({
      ok: status >= 200 && status < 300,
      status,
      statusText: String(status),
      json: () => Promise.resolve(body),
    });
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

it("labelsAdded names only the keys the chosen set adds", () => {
  expect(labelsAdded(["a"], ["a", "nsfw"])).toEqual(["nsfw"]);
  expect(labelsAdded(["a", "nsfw"], ["a"])).toEqual([]);
  expect(labelsAdded([], [])).toEqual([]);
});

it("labelsAdded treats an unloaded set as empty", () => {
  expect(labelsAdded(undefined, ["nsfw"])).toEqual(["nsfw"]);
});

it("reports the set it loaded through onLoaded", async () => {
  stubFetch((url) =>
    url.includes("/entry/") ? [200, ["borderline"]] : [200, []],
  );
  const onLoaded = vi.fn();

  render(
    <ContentLabelPicker
      owner={{ kind: "entry", mediaType: "anime", id: "e1" }}
      value={[]}
      onChange={() => {}}
      onLoaded={onLoaded}
    />,
  );

  await waitFor(() => expect(onLoaded).toHaveBeenCalledWith(["borderline"]));
});

it("entryHiddenFromSession is true when the entry now answers 404", async () => {
  stubFetch(() => [404, { detail: "Anime not found" }]);
  expect(await entryHiddenFromSession("anime", "e1")).toBe(true);
});

it("entryHiddenFromSession is false while the entry still reads", async () => {
  const fetchMock = stubFetch(() => [200, { system_id: "e1" }]);
  expect(await entryHiddenFromSession("anime", "e1")).toBe(false);
  expect(fetchMock.mock.calls[0][0]).toBe("/api/anime/e1");
});

it("entryHiddenFromSession does not claim hidden on any other failure", async () => {
  stubFetch(() => [500, { detail: "boom" }]);
  expect(await entryHiddenFromSession("anime", "e1")).toBe(false);

  vi.stubGlobal("fetch", vi.fn(() => Promise.reject(new Error("offline"))));
  expect(await entryHiddenFromSession("anime", "e1")).toBe(false);
});


// --- The nsfw rule ----------------------------------------------------------

const VOCABULARY = [
  { system_id: "1", key: "nsfw", label: "NSFW", description: "不適合公開場合觀看", also_carries: [] },
  { system_id: "2", key: "erotica", label: "擦邊肉番", description: "", also_carries: ["nsfw"] },
];

// The same list with a label that brings nothing: the picker reads which
// labels bring nsfw from `also_carries`, so ecchi here is ticked alone, while
// erotica beside it still brings NSFW.
const ECCHI_ALONE = [
  ...VOCABULARY,
  { system_id: "3", key: "ecchi", label: "輕微色情", description: "", also_carries: [] },
];

it("withNsfw adds nsfw beside any other label, and only then", () => {
  expect(withNsfw(["erotica"])).toEqual(["erotica", "nsfw"]);
  expect(withNsfw(["nsfw"])).toEqual(["nsfw"]);
  expect(withNsfw([])).toEqual([]);
});

it("ticking a label ticks NSFW with it", async () => {
  stubFetch(() => [200, VOCABULARY]);
  const onChange = vi.fn();
  render(<ContentLabelPicker value={[]} onChange={onChange} />);

  fireEvent.click(await screen.findByLabelText("擦邊肉番"));

  expect(onChange).toHaveBeenCalledWith(["erotica", "nsfw"]);
});

it("NSFW is locked while another label is held, with the reason", async () => {
  stubFetch(() => [200, VOCABULARY]);
  render(<ContentLabelPicker value={["erotica", "nsfw"]} onChange={() => {}} />);

  const nsfw = await screen.findByLabelText("NSFW");
  expect(nsfw).toBeDisabled();
  expect(nsfw).toBeChecked();
  expect(nsfw.closest("label")).toHaveAttribute("title", "Carried with 擦邊肉番");
});

it("a label whose also_carries is empty is ticked without NSFW", async () => {
  stubFetch(() => [200, ECCHI_ALONE]);
  const onChange = vi.fn();
  render(<ContentLabelPicker value={[]} onChange={onChange} />);

  fireEvent.click(await screen.findByLabelText("輕微色情"));
  expect(onChange).toHaveBeenLastCalledWith(["ecchi"]);
  fireEvent.click(screen.getByLabelText("擦邊肉番"));
  expect(onChange).toHaveBeenLastCalledWith(["erotica", "nsfw"]);
});

it("NSFW is not locked by a label that does not bring it", async () => {
  stubFetch(() => [200, ECCHI_ALONE]);
  const onChange = vi.fn();
  render(<ContentLabelPicker value={["ecchi", "nsfw"]} onChange={onChange} />);

  const nsfw = await screen.findByLabelText("NSFW");
  expect(nsfw).not.toBeDisabled();
  fireEvent.click(nsfw);
  expect(onChange).toHaveBeenCalledWith(["ecchi"]);
});

it("NSFW alone can be unticked", async () => {
  stubFetch(() => [200, VOCABULARY]);
  const onChange = vi.fn();
  render(<ContentLabelPicker value={["nsfw"]} onChange={onChange} />);

  const nsfw = await screen.findByLabelText("NSFW");
  expect(nsfw).not.toBeDisabled();
  fireEvent.click(nsfw);
  expect(onChange).toHaveBeenCalledWith([]);
});


// --- Group owners -----------------------------------------------------------

// Every grouping tier reads its own set from its own endpoint.
it.each([
  ["collection", "/api/content-labels/collection/c1"],
  ["franchise", "/api/content-labels/franchise/c1"],
  ["series", "/api/content-labels/series/c1"],
])("a %s owner reads its set from its own endpoint", async (kind, url) => {
  const fetchMock = stubFetch((u) =>
    u === url ? [200, ["erotica", "nsfw"]] : [200, VOCABULARY],
  );
  const onLoaded = vi.fn();
  render(
    <ContentLabelPicker
      owner={{ kind, id: "c1" }}
      value={[]}
      onChange={() => {}}
      onLoaded={onLoaded}
    />,
  );

  await waitFor(() =>
    expect(onLoaded).toHaveBeenCalledWith(["erotica", "nsfw"]),
  );
  expect(fetchMock.mock.calls.map((call) => call[0])).toContain(url);
});

it("a group owner with no id yet reads nothing", async () => {
  const fetchMock = stubFetch(() => [200, VOCABULARY]);
  render(
    <ContentLabelPicker
      owner={{ kind: "series", id: null }}
      value={[]}
      onChange={() => {}}
    />,
  );
  await screen.findByLabelText("NSFW");
  expect(fetchMock.mock.calls.map((call) => call[0])).toEqual([
    "/api/content-labels/",
  ]);
});

function lastPut(fetchMock) {
  const [url, init] = fetchMock.mock.calls.at(-1);
  return { url, method: init.method, body: JSON.parse(init.body) };
}

it("saveCollectionLabels PUTs the set, with nsfw, to the collection", async () => {
  const fetchMock = stubFetch(() => [200, ["erotica", "nsfw"]]);
  await saveCollectionLabels("c1", ["erotica"]);
  expect(lastPut(fetchMock)).toEqual({
    url: "/api/content-labels/collection/c1",
    method: "PUT",
    body: { label_keys: ["erotica", "nsfw"] },
  });
});

it("saveSeriesLabels PUTs the set, with nsfw, to the series", async () => {
  const fetchMock = stubFetch(() => [200, ["erotica", "nsfw"]]);
  await saveSeriesLabels("s1", ["erotica"]);
  expect(lastPut(fetchMock)).toEqual({
    url: "/api/content-labels/series/s1",
    method: "PUT",
    body: { label_keys: ["erotica", "nsfw"] },
  });
});

it("an empty collection or series set is sent empty - nothing is required", async () => {
  const fetchMock = stubFetch(() => [200, []]);
  await saveCollectionLabels("c1", []);
  expect(lastPut(fetchMock).body).toEqual({ label_keys: [] });
  await saveSeriesLabels("s1", []);
  expect(lastPut(fetchMock).body).toEqual({ label_keys: [] });
});

it("saveFranchiseLabels still adds a gated franchise type's label", async () => {
  // The mirror of the case above: a franchise IS required to carry one, so
  // the empty-set result there is the tier's rule and not the saver's.
  const fetchMock = stubFetch(() => [200, []]);
  await saveFranchiseLabels("f1", [], "Hentai");
  expect(lastPut(fetchMock)).toEqual({
    url: "/api/content-labels/franchise/f1",
    method: "PUT",
    body: { label_keys: ["hentai", "nsfw"] },
  });
});

it("reports an admin's tick through onEdit and a load through onChange", async () => {
  stubFetch((url) =>
    url.includes("/entry/")
      ? [200, ["nsfw"]]
      : [
          200,
          [
            { system_id: "1", key: "nsfw", label: "NSFW", also_carries: [] },
            { system_id: "2", key: "ecchi", label: "輕微色情", also_carries: ["nsfw"] },
          ],
        ],
  );
  const onChange = vi.fn();
  const onEdit = vi.fn();

  render(
    <ContentLabelPicker
      owner={{ kind: "entry", mediaType: "anime", id: "e1" }}
      value={[]}
      onChange={onChange}
      onEdit={onEdit}
    />,
  );

  await waitFor(() => expect(onChange).toHaveBeenCalledWith(["nsfw"]));
  fireEvent.click(await screen.findByLabelText("輕微色情"));
  expect(onEdit).toHaveBeenCalledWith(["ecchi", "nsfw"]);
  expect(onChange).not.toHaveBeenCalledWith(["ecchi", "nsfw"]);
});

// --- Footnote ---------------------------------------------------------------

// An entry's picker carries no footnote; a grouping tier's says what its
// label cascades to (GROUP_SCOPE_NOTES).
it("draws no footnote unless a scope note is passed", async () => {
  stubFetch(() => [200, VOCABULARY]);
  const { container, rerender } = render(
    <ContentLabelPicker value={[]} onChange={() => {}} />,
  );
  await screen.findByLabelText("NSFW");
  expect(container.querySelector("p")).toBeNull();
  expect(container.textContent).not.toMatch(/hidden from anyone/);

  rerender(
    <ContentLabelPicker
      value={[]}
      onChange={() => {}}
      scopeNote={GROUP_SCOPE_NOTES.series}
    />,
  );
  expect(container.querySelector("p")).toHaveTextContent(GROUP_SCOPE_NOTES.series);
});


// --- Gated labels only where they belong -------------------------------------

// The full list, gated labels included: a media entry's picker hides the ones
// its type may not carry, a group's shows them all.
const WITH_GATED = [
  ...VOCABULARY,
  { system_id: "4", key: "hentai", label: "Hentai", description: "", also_carries: ["nsfw"] },
  { system_id: "5", key: "h-game", label: "H-Game", description: "", also_carries: ["nsfw"] },
  { system_id: "6", key: "h-comic", label: "H-Comic", description: "", also_carries: ["nsfw"] },
];
const GATED_NAMES = ["Hentai", "H-Game", "H-Comic"];

function shownGated() {
  return GATED_NAMES.filter((name) => screen.queryByLabelText(name));
}

it("an ungated media entry's picker shows no gated label", async () => {
  stubFetch(() => [200, WITH_GATED]);
  render(<ContentLabelPicker ownerType="anime" value={[]} onChange={() => {}} />);

  await screen.findByLabelText("擦邊肉番");
  expect(shownGated()).toEqual([]);
});

it("a gated media entry's picker shows its own gated label only", async () => {
  stubFetch((url) => (url.includes("/entry/") ? [200, ["hentai", "nsfw"]] : [200, WITH_GATED]));
  render(
    <ContentLabelPicker
      owner={{ kind: "entry", mediaType: "hentai", id: "e1" }}
      value={[]}
      onChange={() => {}}
    />,
  );

  await screen.findByLabelText("擦邊肉番");
  expect(shownGated()).toEqual(["Hentai"]);
});

it.each(["collection", "franchise", "series"])(
  "a %s's picker shows every gated label",
  async (tier) => {
    stubFetch(() => [200, WITH_GATED]);
    render(<ContentLabelPicker ownerType={tier} value={[]} onChange={() => {}} />);

    await screen.findByLabelText("擦邊肉番");
    expect(shownGated()).toEqual(GATED_NAMES);
  },
);

it("saveEntryLabels leaves out a gated label the type may not carry", async () => {
  const fetchMock = stubFetch(() => [200, []]);
  await saveEntryLabels("anime", "e1", ["erotica", "hentai", "nsfw"]);
  await saveEntryLabels("hentai", "e2", ["h-game", "nsfw"]);

  const bodies = fetchMock.mock.calls.map(([, init]) => JSON.parse(init.body).label_keys);
  expect(bodies[0]).toEqual(["erotica", "nsfw"]);
  expect(bodies[1]).toEqual(["hentai", "nsfw"]);
});
