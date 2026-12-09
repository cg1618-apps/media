// The save-time creation of a form's missing collection, franchise and series:
// a name-match check per new group, then one confirmation per group to create,
// the collection's first, then the franchise's, each filled from the record's
// names; the form is pointed at every group used or created.
import { act, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { useGroupQuickCreate } from "./useGroupQuickCreate";

vi.mock("../contexts/AuthContext", () => ({
  useAuth: () => ({ has: () => true, visibleGatedTypes: [] }),
}));

const FRANCHISE_NAMES = { en: "Frieren", cn: "芙莉蓮", roman: "Sousou", jp: "", alt: "" };
const SERIES_NAMES = { en: "Frieren", cn: "芙莉蓮", roman: "", jp: "", alt: "" };
const NEW_FRANCHISE = { franchise: { names: FRANCHISE_NAMES, type: "Anime" } };
const NEW_SERIES = { series: { names: SERIES_NAMES, text: "Frieren S1" } };

const json = (body, ok = true) =>
  Promise.resolve({ ok, status: ok ? 200 : 500, json: () => Promise.resolve(body) });

// `matches` - what each /api/<kind>/name-matches answers, by kind.
function mockFetch({ seriesOk = true, matches = {} } = {}) {
  return vi.fn((url, options = {}) => {
    const u = String(url);
    const matchKind = u.match(/^\/api\/(collection|franchise|series)\/name-matches$/)?.[1];
    if (matchKind) return json(matches[matchKind] ?? []);
    if (u === "/api/collection/" && options.method === "POST")
      return json({ system_id: "c-new", collection_name_en: "Frieren-verse" });
    if (u === "/api/franchise/" && options.method === "POST")
      return json({
        system_id: "f-new",
        franchise_name_en: "Frieren",
        franchise_name_cn: "芙莉蓮",
      });
    if (u === "/api/series/" && options.method === "POST")
      return seriesOk
        ? json({ system_id: "s-new", series_name_en: "Frieren S1" })
        : json(null, false);
    return json([]);
  });
}

const posts = (path) =>
  fetch.mock.calls.filter(([url, opts]) => String(url) === path && opts?.method === "POST");
const bodyOf = (path) => JSON.parse(posts(path)[0][1].body);

// Renders the hook and hands back a `run(args)` that starts a save's
// createMissingGroups and a promise of what it answered.
function mountHook() {
  const showToast = vi.fn();
  const update = vi.fn();
  let hook;
  function Harness() {
    hook = useGroupQuickCreate({ showToast });
    return hook.groupCreateModal;
  }
  render(<Harness />);
  const run = (args) => {
    let result;
    act(() => {
      result = hook.createMissingGroups({ franchiseId: null, seriesId: null, update, ...args });
    });
    return result;
  };
  return { run, showToast, update };
}

const confirm = (user) => user.click(screen.getByRole("button", { name: "Create and proceed" }));
const cancel = (user) => user.click(screen.getByRole("button", { name: "Cancel" }));

beforeEach(() => {
  vi.stubGlobal("fetch", mockFetch());
});

describe("useGroupQuickCreate", () => {
  it("asks nothing when both groups exist", async () => {
    const { run } = mountHook();
    await expect(run({ franchiseId: "f-1", seriesId: "s-1" })).resolves.toEqual({
      franchiseId: "f-1",
      seriesId: "s-1",
    });
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });

  it("franchise only: one confirmation, filled from the entry's names", async () => {
    const user = userEvent.setup();
    const { run, update } = mountHook();
    const result = run(NEW_FRANCHISE);
    await screen.findByRole("dialog", { name: "Create new franchise" });
    expect(screen.getByLabelText("Franchise name EN")).toHaveValue("Frieren");
    expect(screen.getByLabelText("Franchise name CN")).toHaveValue("芙莉蓮");
    expect(screen.getByLabelText("Franchise name Roman")).toHaveValue("Sousou");
    await confirm(user);
    await expect(result).resolves.toEqual({ franchiseId: "f-new", seriesId: null });
    expect(bodyOf("/api/franchise/")).toMatchObject({
      franchise_name_en: "Frieren",
      franchise_type: "Anime",
    });
    expect(posts("/api/series/")).toHaveLength(0);
    expect(update).toHaveBeenCalledWith("franchise_id", "f-new");
    expect(update).toHaveBeenCalledWith("franchise_text", "芙莉蓮");
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });

  // An existing series already names a franchise, so it cannot sit under one
  // this save would create: refuse before asking or writing anything.
  it("a new franchise with an existing series creates nothing and says why", async () => {
    const { run, showToast, update } = mountHook();
    await expect(run({ ...NEW_FRANCHISE, seriesId: "s-other" })).resolves.toBeNull();
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(posts("/api/franchise/")).toHaveLength(0);
    expect(update).not.toHaveBeenCalled();
    expect(showToast).toHaveBeenCalledWith("error", "That series belongs to another franchise");
  });

  it("series only: one confirmation, filled from the entry's names, under the existing franchise", async () => {
    const user = userEvent.setup();
    const { run, update } = mountHook();
    const result = run({ franchiseId: "f-1", ...NEW_SERIES });
    await screen.findByRole("dialog", { name: "Create new series" });
    expect(screen.getByLabelText("Series name EN")).toHaveValue("Frieren");
    expect(screen.getByLabelText("Series name CN")).toHaveValue("芙莉蓮");
    expect(screen.getByText("Frieren S1")).toBeInTheDocument();
    expect(screen.queryByLabelText("Franchise name EN")).not.toBeInTheDocument();
    await confirm(user);
    await expect(result).resolves.toEqual({ franchiseId: "f-1", seriesId: "s-new" });
    expect(bodyOf("/api/series/")).toMatchObject({
      franchise_id: "f-1",
      series_name_en: "Frieren",
    });
    expect(posts("/api/franchise/")).toHaveLength(0);
    expect(update).toHaveBeenCalledWith("series_id", "s-new");
  });

  it("both: the franchise confirmation first, then the series one under the new franchise", async () => {
    const user = userEvent.setup();
    const { run } = mountHook();
    const result = run({ ...NEW_FRANCHISE, ...NEW_SERIES });

    await screen.findByRole("dialog", { name: "Create new franchise" });
    expect(screen.queryByLabelText("Series name EN")).not.toBeInTheDocument();
    expect(screen.getByLabelText("Franchise name EN")).toHaveValue("Frieren");
    expect(posts("/api/franchise/")).toHaveLength(0);
    await confirm(user);

    await screen.findByRole("dialog", { name: "Create new series" });
    expect(posts("/api/franchise/")).toHaveLength(1);
    expect(posts("/api/series/")).toHaveLength(0);
    expect(screen.queryByLabelText("Franchise name EN")).not.toBeInTheDocument();
    expect(screen.getByLabelText("Series name EN")).toHaveValue("Frieren");
    expect(screen.getByLabelText("Series name CN")).toHaveValue("芙莉蓮");
    await confirm(user);

    await expect(result).resolves.toEqual({ franchiseId: "f-new", seriesId: "s-new" });
    expect(bodyOf("/api/series/")).toMatchObject({ franchise_id: "f-new" });
  });

  it("both: cancelling the franchise confirmation creates nothing and asks nothing more", async () => {
    const user = userEvent.setup();
    const { run, update } = mountHook();
    const result = run({ ...NEW_FRANCHISE, ...NEW_SERIES });
    await screen.findByRole("dialog", { name: "Create new franchise" });
    await cancel(user);
    await expect(result).resolves.toBeNull();
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(posts("/api/franchise/")).toHaveLength(0);
    expect(posts("/api/series/")).toHaveLength(0);
    expect(update).not.toHaveBeenCalled();
  });

  it("both: cancelling the series confirmation keeps the franchise and points the form at it", async () => {
    const user = userEvent.setup();
    const { run, update } = mountHook();
    const result = run({ ...NEW_FRANCHISE, ...NEW_SERIES });
    await screen.findByRole("dialog", { name: "Create new franchise" });
    await confirm(user);
    await screen.findByRole("dialog", { name: "Create new series" });
    await cancel(user);
    await expect(result).resolves.toBeNull();
    expect(posts("/api/franchise/")).toHaveLength(1);
    expect(posts("/api/series/")).toHaveLength(0);
    expect(update).toHaveBeenCalledWith("franchise_id", "f-new");
    expect(update).not.toHaveBeenCalledWith("series_id", expect.anything());
  });

  it("a failed series create keeps the franchise, points the form at it, and says which failed", async () => {
    vi.stubGlobal("fetch", mockFetch({ seriesOk: false }));
    const user = userEvent.setup();
    const { run, update, showToast } = mountHook();
    const result = run({ ...NEW_FRANCHISE, ...NEW_SERIES });
    await screen.findByRole("dialog", { name: "Create new franchise" });
    await confirm(user);
    await screen.findByRole("dialog", { name: "Create new series" });
    await confirm(user);
    await expect(result).resolves.toBeNull();
    expect(showToast).toHaveBeenCalledWith("error", "Failed to create series");
    expect(update).toHaveBeenCalledWith("franchise_id", "f-new");
    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
  });

  it("a second save's confirmation is filled from that save's names, not the first's", async () => {
    const user = userEvent.setup();
    const { run } = mountHook();
    const first = run(NEW_FRANCHISE);
    await screen.findByRole("dialog", { name: "Create new franchise" });
    await cancel(user);
    await first;
    run({ franchise: { names: { ...FRANCHISE_NAMES, en: "Dandadan", cn: "" }, type: "Anime" } });
    await screen.findByRole("dialog", { name: "Create new franchise" });
    expect(screen.getByLabelText("Franchise name EN")).toHaveValue("Dandadan");
    expect(screen.getByLabelText("Franchise name CN")).toHaveValue("");
  });

  describe("the name-match check", () => {
    const FRANCHISE_MATCH = {
      system_id: "f-old",
      name: "Frieren (old)",
      franchise_type: "Anime, Manga",
    };
    const RESTRICTED_MATCH = { system_id: "f-h", name: "Frieren H", franchise_type: "H-Comic" };
    const SERIES_MATCH = { system_id: "s-old", name: "Frieren S1 (old)", franchise_id: "f-1" };

    it("sends the new group's names under its own columns", async () => {
      const user = userEvent.setup();
      const { run } = mountHook();
      run(NEW_FRANCHISE);
      await screen.findByRole("dialog", { name: "Create new franchise" });
      expect(bodyOf("/api/franchise/name-matches")).toEqual({
        names: {
          franchise_name_en: "Frieren",
          franchise_name_cn: "芙莉蓮",
          franchise_name_roman: "Sousou",
        },
      });
      await cancel(user);
    });

    it("a match, Use existing: the form takes it, no dialog, nothing created", async () => {
      vi.stubGlobal("fetch", mockFetch({ matches: { franchise: [FRANCHISE_MATCH] } }));
      const user = userEvent.setup();
      const { run, update } = mountHook();
      const result = run(NEW_FRANCHISE);
      const popup = await screen.findByRole("dialog", { name: "Existing franchise" });
      await user.click(within(popup).getByRole("button", { name: "Use existing" }));
      await expect(result).resolves.toEqual({ franchiseId: "f-old", seriesId: null });
      expect(posts("/api/franchise/")).toHaveLength(0);
      expect(update).toHaveBeenCalledWith("franchise_id", "f-old");
      expect(update).toHaveBeenCalledWith("franchise_text", "Frieren (old)");
      expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    });

    it("several matches: Use existing takes the one chosen", async () => {
      const second = { ...FRANCHISE_MATCH, system_id: "f-old-2", name: "Frieren (older)" };
      vi.stubGlobal("fetch", mockFetch({ matches: { franchise: [FRANCHISE_MATCH, second] } }));
      const user = userEvent.setup();
      const { run } = mountHook();
      const result = run(NEW_FRANCHISE);
      await screen.findByRole("dialog", { name: "Existing franchise" });
      const row = screen.getByText("Frieren (older)").closest("tr");
      await user.click(within(row).getByRole("button", { name: "Use existing" }));
      await expect(result).resolves.toEqual({ franchiseId: "f-old-2", seriesId: null });
    });

    it("a match, Create new: the dialog, then the create", async () => {
      vi.stubGlobal("fetch", mockFetch({ matches: { franchise: [FRANCHISE_MATCH] } }));
      const user = userEvent.setup();
      const { run } = mountHook();
      const result = run(NEW_FRANCHISE);
      await screen.findByRole("dialog", { name: "Existing franchise" });
      await user.click(screen.getByRole("button", { name: "Create new" }));
      await screen.findByRole("dialog", { name: "Create new franchise" });
      expect(posts("/api/franchise/")).toHaveLength(0);
      await confirm(user);
      await expect(result).resolves.toEqual({ franchiseId: "f-new", seriesId: null });
      expect(posts("/api/franchise/")).toHaveLength(1);
    });

    it("a match, Cancel: stops the save and creates nothing", async () => {
      vi.stubGlobal("fetch", mockFetch({ matches: { franchise: [FRANCHISE_MATCH] } }));
      const user = userEvent.setup();
      const { run, update } = mountHook();
      const result = run({ ...NEW_FRANCHISE, ...NEW_SERIES });
      await screen.findByRole("dialog", { name: "Existing franchise" });
      await cancel(user);
      await expect(result).resolves.toBeNull();
      expect(posts("/api/franchise/")).toHaveLength(0);
      expect(update).not.toHaveBeenCalled();
      expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    });

    // The restricted match would bite for an h-comic; for an anime it is of
    // another family, so the dialog comes straight up.
    it("a franchise of another family is no match", async () => {
      vi.stubGlobal("fetch", mockFetch({ matches: { franchise: [RESTRICTED_MATCH] } }));
      const { run } = mountHook();
      run(NEW_FRANCHISE);
      await screen.findByRole("dialog", { name: "Create new franchise" });
      expect(posts("/api/franchise/name-matches")).toHaveLength(1);
      expect(screen.queryByRole("dialog", { name: "Existing franchise" })).not.toBeInTheDocument();
    });

    it("a franchise of the same family is a match (the mirror)", async () => {
      vi.stubGlobal("fetch", mockFetch({ matches: { franchise: [RESTRICTED_MATCH] } }));
      const { run } = mountHook();
      run({ franchise: { names: FRANCHISE_NAMES, type: "Hentai" } });
      await screen.findByRole("dialog", { name: "Existing franchise" });
      expect(screen.getByText("Frieren H")).toBeInTheDocument();
    });

    it("the Series tab's franchise, with no implied type, keeps every match", async () => {
      vi.stubGlobal(
        "fetch",
        mockFetch({ matches: { franchise: [RESTRICTED_MATCH, FRANCHISE_MATCH] } })
      );
      const { run } = mountHook();
      run({ franchise: { names: FRANCHISE_NAMES, types: [] } });
      await screen.findByRole("dialog", { name: "Existing franchise" });
      expect(screen.getByText("Frieren H")).toBeInTheDocument();
      expect(screen.getByText("Frieren (old)")).toBeInTheDocument();
    });

    it("a series match under the series' franchise: Use existing", async () => {
      vi.stubGlobal("fetch", mockFetch({ matches: { series: [SERIES_MATCH] } }));
      const user = userEvent.setup();
      const { run, update } = mountHook();
      const result = run({ franchiseId: "f-1", ...NEW_SERIES });
      const popup = await screen.findByRole("dialog", { name: "Existing series" });
      await user.click(within(popup).getByRole("button", { name: "Use existing" }));
      await expect(result).resolves.toEqual({ franchiseId: "f-1", seriesId: "s-old" });
      expect(posts("/api/series/")).toHaveLength(0);
      expect(update).toHaveBeenCalledWith("series_id", "s-old");
      expect(update).toHaveBeenCalledWith("series_text", "Frieren S1 (old)");
    });

    it("a series under another franchise is no match", async () => {
      vi.stubGlobal("fetch", mockFetch({ matches: { series: [SERIES_MATCH] } }));
      const { run } = mountHook();
      run({ franchiseId: "f-2", ...NEW_SERIES });
      await screen.findByRole("dialog", { name: "Create new series" });
      expect(posts("/api/series/name-matches")).toHaveLength(1);
    });

    it("an existing franchise picked from the pop-up: its series are matched", async () => {
      vi.stubGlobal(
        "fetch",
        mockFetch({
          matches: {
            franchise: [{ ...FRANCHISE_MATCH, system_id: "f-1" }],
            series: [SERIES_MATCH],
          },
        })
      );
      const user = userEvent.setup();
      const { run } = mountHook();
      const result = run({ ...NEW_FRANCHISE, ...NEW_SERIES });
      await user.click(
        within(await screen.findByRole("dialog", { name: "Existing franchise" })).getByRole(
          "button",
          { name: "Use existing" }
        )
      );
      await user.click(
        within(await screen.findByRole("dialog", { name: "Existing series" })).getByRole("button", {
          name: "Use existing",
        })
      );
      await expect(result).resolves.toEqual({ franchiseId: "f-1", seriesId: "s-old" });
      expect(posts("/api/franchise/")).toHaveLength(0);
      expect(posts("/api/series/")).toHaveLength(0);
    });

    it("a series under a franchise created moments ago is not matched", async () => {
      vi.stubGlobal(
        "fetch",
        mockFetch({ matches: { series: [{ ...SERIES_MATCH, franchise_id: "f-new" }] } })
      );
      const user = userEvent.setup();
      const { run } = mountHook();
      run({ ...NEW_FRANCHISE, ...NEW_SERIES });
      await screen.findByRole("dialog", { name: "Create new franchise" });
      await confirm(user);
      await screen.findByRole("dialog", { name: "Create new series" });
      expect(posts("/api/series/name-matches")).toHaveLength(0);
    });
  });

  describe("a new collection", () => {
    const NEW_COLLECTION = {
      collection: { names: { ...FRANCHISE_NAMES, roman: "" }, text: "Frieren-verse" },
    };

    it("is created first, before the franchise, and the form points at it", async () => {
      const user = userEvent.setup();
      const { run, update } = mountHook();
      const result = run({ ...NEW_COLLECTION, ...NEW_FRANCHISE });
      await screen.findByRole("dialog", { name: "Create new collection" });
      expect(screen.getByLabelText("Collection name EN")).toHaveValue("Frieren");
      expect(bodyOf("/api/collection/name-matches")).toEqual({
        names: { collection_name_en: "Frieren", collection_name_cn: "芙莉蓮" },
      });
      expect(posts("/api/franchise/name-matches")).toHaveLength(0);
      await confirm(user);
      await screen.findByRole("dialog", { name: "Create new franchise" });
      expect(bodyOf("/api/collection/")).toMatchObject({
        collection_name_en: "Frieren",
        collection_name_roman: null,
      });
      await confirm(user);
      await expect(result).resolves.toEqual({
        collectionId: "c-new",
        franchiseId: "f-new",
        seriesId: null,
      });
      expect(update).toHaveBeenCalledWith("collection_id", "c-new");
      expect(update).toHaveBeenCalledWith("collection_text", "Frieren-verse");
    });

    it("a match, Use existing: the form takes it and nothing is created", async () => {
      vi.stubGlobal(
        "fetch",
        mockFetch({ matches: { collection: [{ system_id: "c-old", name: "Frieren World" }] } })
      );
      const user = userEvent.setup();
      const { run, update } = mountHook();
      const result = run(NEW_COLLECTION);
      const popup = await screen.findByRole("dialog", { name: "Existing collection" });
      await user.click(within(popup).getByRole("button", { name: "Use existing" }));
      await expect(result).resolves.toEqual({
        collectionId: "c-old",
        franchiseId: null,
        seriesId: null,
      });
      expect(posts("/api/collection/")).toHaveLength(0);
      expect(update).toHaveBeenCalledWith("collection_id", "c-old");
      expect(update).toHaveBeenCalledWith("collection_text", "Frieren World");
    });

    it("Cancel stops the save: no collection, no franchise asked", async () => {
      const user = userEvent.setup();
      const { run, update } = mountHook();
      const result = run({ ...NEW_COLLECTION, ...NEW_FRANCHISE });
      await screen.findByRole("dialog", { name: "Create new collection" });
      await cancel(user);
      await expect(result).resolves.toBeNull();
      expect(posts("/api/collection/")).toHaveLength(0);
      expect(posts("/api/franchise/name-matches")).toHaveLength(0);
      expect(update).not.toHaveBeenCalled();
      expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    });
  });
});
