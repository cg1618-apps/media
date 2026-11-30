// The save-time creation of an entry's missing franchise and series: one
// confirmation per new group, the franchise's first, each filled from the
// entry's names; the form is pointed at every group that was created.
import { act, render, screen, waitFor } from "@testing-library/react";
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

function mockFetch({ seriesOk = true } = {}) {
  return vi.fn((url, options = {}) => {
    const u = String(url);
    if (u === "/api/franchise/" && options.method === "POST")
      return json({ system_id: "f-new", franchise_name_en: "Frieren", franchise_name_cn: "芙莉蓮" });
    if (u === "/api/series/" && options.method === "POST")
      return seriesOk ? json({ system_id: "s-new", series_name_en: "Frieren S1" }) : json(null, false);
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
    expect(bodyOf("/api/franchise/")).toMatchObject({ franchise_name_en: "Frieren", franchise_type: "Anime" });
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
    expect(bodyOf("/api/series/")).toMatchObject({ franchise_id: "f-1", series_name_en: "Frieren" });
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
});
