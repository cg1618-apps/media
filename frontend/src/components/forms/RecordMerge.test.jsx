// The Delete page's Merge action for media entries and groups.
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, describe, expect, it, vi } from "vitest";

import RecordMerge, {
  franchiseFamilies,
  mergeCandidates,
  mergeLabel,
  onePerRecord,
} from "./RecordMerge";

describe("mergeCandidates", () => {
  const anime = { system_id: "a", franchise_type: "Anime" };
  const manga = { system_id: "m", franchise_type: "Manga, Book" };
  const hentai = { system_id: "h", franchise_type: "Hentai" };
  const untyped = { system_id: "u", franchise_type: null };

  it("never offers the record itself", () => {
    expect(mergeCandidates("anime", { system_id: 1 }, [{ system_id: 1 }, { system_id: 2 }]))
      .toEqual([{ system_id: 2 }]);
  });

  it("offers a franchise only franchises of its own family", () => {
    expect(mergeCandidates("franchise", anime, [anime, manga, hentai, untyped]))
      .toEqual([manga, untyped]);
    expect(mergeCandidates("franchise", hentai, [anime, manga, hentai, untyped, { system_id: "g", franchise_type: "H-Game" }]))
      .toEqual([{ system_id: "g", franchise_type: "H-Game" }]);
  });

  it("offers a series only series of the same franchise", () => {
    const series = [
      { system_id: 1, franchise_id: "f" },
      { system_id: 2, franchise_id: "f" },
      { system_id: 3, franchise_id: "g" },
    ];
    expect(mergeCandidates("series", series[0], series)).toEqual([series[1]]);
  });

  it("reads an untyped franchise as mainstream", () => {
    expect(franchiseFamilies(null)).toEqual(["mainstream"]);
    expect(franchiseFamilies("Anime, Hentai")).toEqual(["mainstream", "restricted"]);
  });

  it("names the record kind", () => {
    expect(mergeLabel("franchise")).toBe("Franchise");
    expect(mergeLabel("anime-movie")).toBe("Anime Movie");
  });
});

describe("RecordMerge", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  function renderMerge(props) {
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    return render(
      <QueryClientProvider client={client}>
        <MemoryRouter>
          <RecordMerge
            type="anime"
            record={{ system_id: "loser", anime_name_en: "Loser" }}
            items={[
              { system_id: "loser", anime_name_en: "Loser" },
              { system_id: "keeper", anime_name_en: "Keeper" },
            ]}
            title={(item) => item.anime_name_en}
            renderPicker={({ items, onSelect }) => (
              <div>
                {items.map((item) => (
                  <button key={item.system_id} onClick={() => onSelect(item)}>
                    pick {item.anime_name_en}
                  </button>
                ))}
              </div>
            )}
            onMerged={vi.fn()}
            onError={vi.fn()}
            {...props}
          />
        </MemoryRouter>
      </QueryClientProvider>,
    );
  }

  it("posts the selected record into the one picked, which survives", async () => {
    const fetchMock = vi.fn(async () => ({ ok: true, status: 200, json: async () => ({}) }));
    globalThis.fetch = fetchMock;
    const onMerged = vi.fn();
    const user = userEvent.setup();
    renderMerge({ onMerged });

    await user.click(screen.getByRole("button", { name: /merge into another anime/i }));
    expect(screen.queryByRole("button", { name: /pick loser/i })).toBeNull();
    await user.click(screen.getByRole("button", { name: /pick keeper/i }));
    expect(screen.getByText("Survives")).toBeInTheDocument();
    expect(screen.getByText(/Needs Work mark: the survivor's is kept and this one's dropped/)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /confirm merge/i }));

    const [url, options] = fetchMock.mock.calls.find(([u]) => String(u).endsWith("/merge"));
    expect(url).toBe("/api/anime/keeper/merge");
    expect(options.method).toBe("POST");
    expect(JSON.parse(options.body)).toEqual({ source_id: "loser" });
    expect(onMerged).toHaveBeenCalled();
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("reports a refused merge with the server's message", async () => {
    globalThis.fetch = vi.fn(async (url) =>
      String(url).endsWith("/merge")
        ? { ok: false, status: 422, json: async () => ({ detail: "Refused here." }) }
        : { ok: true, status: 200, json: async () => ({}) },
    );
    const onError = vi.fn();
    const onMerged = vi.fn();
    const user = userEvent.setup();
    renderMerge({ onError, onMerged });

    await user.click(screen.getByRole("button", { name: /merge into another anime/i }));
    await user.click(screen.getByRole("button", { name: /pick keeper/i }));
    await user.click(screen.getByRole("button", { name: /confirm merge/i }));

    expect(onError).toHaveBeenCalledWith("Refused here.");
    expect(screen.getByRole("alert")).toHaveTextContent("Refused here.");
    expect(onMerged).not.toHaveBeenCalled();
  });
});

describe("onePerRecord", () => {
  it("names what the survivor keeps when both have one", () => {
    expect(onePerRecord("book")).toMatch(/book units/);
    expect(onePerRecord("game")).toMatch(/choice graph/);
    expect(onePerRecord("h-game")).toMatch(/choice graph/);
    expect(onePerRecord("anime")).toBe("Where both have a Needs Work mark");
  });
});
