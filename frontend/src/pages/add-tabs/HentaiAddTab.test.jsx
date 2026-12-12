// Frontend: the hentai form.
//
// The form carries cartoon's episode pair and nothing more; and it offers
// only franchises of the restricted family, the ones the server lets a hentai
// sit in. The Modify tab renders the same body, so this pins both.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import HentaiAddTab from "./HentaiAddTab";
import { defaultHentai } from "../../config/formFactories";

vi.mock("../../contexts/AuthContext", () => ({
  useAuth: () => ({ has: () => true, visibleGatedTypes: ["h-comic", "hentai"] }),
}));

const SOURCES = { options: [], studios: [], publishers: {}, people: {} };

function Harness({ franchises = [], entries = [], onPick = () => {}, onMalPick = () => {} }) {
  const [form, setForm] = useState(defaultHentai());
  return (
    <HentaiAddTab
      franchiseCollections={{}}
      htf={form}
      uht={(k, v) => setForm((p) => ({ ...p, [k]: v }))}
      allFranchises={franchises}
      allHentai={entries}
      applyHentaiEntryAutofill={onPick}
      applyMalPick={onMalPick}
      seriesItemsForHentai={[]}
      sources={SOURCES}
    />
  );
}

function renderTab(props) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <Harness {...props} />
    </QueryClientProvider>
  );
}

beforeEach(() => {
  vi.stubGlobal(
    "fetch",
    vi.fn(() => Promise.resolve({ ok: true, json: () => Promise.resolve([]) }))
  );
});

const field = (label) =>
  screen.queryByRole("spinbutton", { name: label }) ??
  screen.queryByRole("combobox", { name: label }) ??
  screen.queryByRole("textbox", { name: label });

describe("HentaiAddTab", () => {
  it("asks for the five names, hentai's classification and the watch axis", () => {
    renderTab();
    for (const label of [
      "Hentai Name CN",
      "Hentai Name EN",
      "Hentai Name Alt",
      "Hentai Name Romaji",
      "Hentai Name JP",
      "Source Material",
      "Originality",
      "Series Number",
      "Airing Status",
      "Watching Status",
      "My Rating",
      "Usefulness",
      "MAL Link",
    ]) {
      expect(field(label), label).toBeInTheDocument();
    }
    expect(field("Watching Status")).toHaveValue("Might Watch");
    expect(screen.getByText("Studio")).toBeInTheDocument();
    expect(screen.getByText("Director")).toBeInTheDocument();
    expect(screen.getByText("Genre Relation")).toBeInTheDocument();
  });

  it("credits an author beside the studio and director, as h-comic does", () => {
    renderTab();
    expect(screen.getByText("Author")).toBeInTheDocument();
    expect(screen.getByPlaceholderText("Select or type author...")).toBeInTheDocument();
  });

  it("offers the episode pair", async () => {
    const user = userEvent.setup();
    renderTab();
    await user.type(field("Total Episodes"), "4");
    await user.type(field("Episodes Finished"), "2");
    expect(field("Total Episodes")).toHaveValue(4);
    expect(field("Episodes Finished")).toHaveValue(2);
  });

  it("offers no anime-only counter and no MAL id", () => {
    renderTab();
    for (const label of [
      "Previous Episodes",
      "Special Episodes",
      "MAL ID",
      "Reading Status",
    ]) {
      expect(field(label), label).toBeNull();
    }
  });

  it("offers a cast", () => {
    // The seiyuu column itself is CastEditor's, asserted in its own test.
    renderTab();
    expect(screen.getByText("Cast")).toBeInTheDocument();
  });

  it("offers the restricted family's franchises and no mainstream one", async () => {
    const user = userEvent.setup();
    renderTab({
      franchises: [
        { system_id: "f1", franchise_name_en: "Mainstream Fate", franchise_type: "Anime" },
        { system_id: "f2", franchise_name_en: "Adult Fate", franchise_type: "H-Comic" },
        { system_id: "f3", franchise_name_en: "Adult Anime", franchise_type: "Hentai" },
        { system_id: "f4", franchise_name_en: "Adult Game", franchise_type: "H-Game" },
      ],
    });
    await user.click(screen.getByPlaceholderText("Search or type new franchise..."));
    expect(screen.getByText("Adult Fate")).toBeInTheDocument();
    expect(screen.getByText("Adult Anime")).toBeInTheDocument();
    expect(screen.getByText("Adult Game")).toBeInTheDocument();
    expect(screen.queryByText("Mainstream Fate")).toBeNull();
  });
});

describe("HentaiAddTab - auto-fill from an existing entry", () => {
  it("offers the existing hentai and hands the picked one over", async () => {
    // The second entry proves the box filters rather than listing everything.
    const onPick = vi.fn();
    const entries = [
      { system_id: "e1", hentai_name_cn: "既有條目", franchise_id: null },
      { system_id: "e2", hentai_name_cn: "其他", franchise_id: null },
    ];
    renderTab({ entries, onPick });

    await userEvent.type(
      screen.getByRole("textbox", { name: "Auto-fill from existing entry" }),
      "既有",
    );
    expect(screen.queryByRole("option", { name: /其他/ })).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole("option", { name: /既有條目/ }));

    expect(onPick).toHaveBeenCalledWith(entries[0]);
  });
});

// The form's layout, read off the DOM: section headers carry
// data-form-section, and each field's label is a <label> under the last
// header before it.
const sectionTitles = (container) =>
  [...container.querySelectorAll("[data-form-section]")].map((el) =>
    el.getAttribute("data-form-section"),
  );
const labelsBySection = (container) => {
  const out = {};
  let current = null;
  for (const el of container.querySelectorAll("[data-form-section], label")) {
    if (el.hasAttribute("data-form-section")) {
      current = el.getAttribute("data-form-section");
      out[current] = [];
    } else if (current) {
      out[current].push(el.textContent.trim());
    }
  }
  return out;
};

describe("HentaiAddTab layout", () => {
  it("renders the canonical sections in order", () => {
    const { container } = renderTab();
    expect(sectionTitles(container)).toEqual([
      "Titles & Naming",
      "My Tracker",
      "Information",
      "Genres",
      "Production",
      "Cast",
      "Links & Sources",
      "Cover",
    ]);
  });

  it("lists the names CN first, labelled Romaji", () => {
    const { container } = renderTab();
    const names = labelsBySection(container)["Titles & Naming"].filter((l) =>
      l.startsWith("Hentai Name"),
    );
    expect(names).toEqual([
      "Hentai Name CN",
      "Hentai Name EN",
      "Hentai Name Romaji",
      "Hentai Name JP",
      "Hentai Name Alt",
    ]);
  });

  it("pairs finished before total in My Tracker, with no flags in it", () => {
    const { container } = renderTab();
    const tracker = labelsBySection(container)["My Tracker"];
    expect(tracker.slice(0, 6)).toEqual([
      "Watching Status",
      "My Rating",
      "Usefulness",
      "Episodes Finished",
      "Total Episodes",
      "Paused at",
    ]);
    // The flags are in the page's marks section (EntryFlags).
    expect(tracker).toHaveLength(6);
  });

  it("puts the airing status, release date and classification under Information", () => {
    const { container } = renderTab();
    expect(labelsBySection(container)["Information"]).toEqual([
      "Airing Status",
      "Release Date",
      "Source Material",
      "Originality",
      "Series Number",
    ]);
  });
});

describe("HentaiAddTab MAL search", () => {
  it("asks /api/hentai/search-mal and hands the pick to applyMalPick", async () => {
    const row = { external_id: "368", link: "https://myanimelist.net/anime/368", title: "Bible Black" };
    global.fetch.mockImplementation(() =>
      Promise.resolve({ ok: true, json: () => Promise.resolve([row]) }),
    );
    const onMalPick = vi.fn();
    const user = userEvent.setup();
    renderTab({ onMalPick });

    await user.type(screen.getByRole("textbox", { name: "Search MAL" }), "bible");
    await user.click(await screen.findByRole("option", { name: /Bible Black/ }));

    expect(global.fetch).toHaveBeenCalledWith(
      "/api/hentai/search-mal?q=bible&limit=10",
      expect.anything(),
    );
    expect(onMalPick).toHaveBeenCalledWith(row);
  });
});
