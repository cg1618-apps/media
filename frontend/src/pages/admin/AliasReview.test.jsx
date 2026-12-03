// The Alias Review page: the pending values by source and kind, each row's
// entries behind its count, and the two-step action - a preview the server
// writes nothing for, then the confirm that does.
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import AliasReview from "./AliasReview";

vi.mock("../../hooks/useToast", () => ({
  useToast: () => ({ showToast: vi.fn() }),
}));

const PENDING = [
  {
    source: "mal",
    kind: "genre",
    value: "Fantasy",
    entry_count: 2,
    last_seen_at: "2026-12-01T10:00:00",
    media_types: ["anime", "manga"],
    blocked_types: [],
    entries: [
      { media_id: "a1", media_type: "anime", display_name: "Frieren", nav_path: "/anime/a1" },
      { media_id: "m1", media_type: "manga", display_name: "Berserk", nav_path: "/manga/m1" },
    ],
  },
  {
    source: "tmdb",
    kind: "genre",
    value: "Drama",
    entry_count: 1,
    last_seen_at: "2026-12-01T10:00:00",
    media_types: ["movie"],
    blocked_types: [],
    entries: [
      { media_id: "f1", media_type: "movie", display_name: "Dune", nav_path: "/movie/f1" },
    ],
  },
];

const OPTIONS = [{ system_id: "o1", category: "Genre Main", value: "奇幻" }];

const PREVIEW = {
  source: "mal",
  kind: "genre",
  value: "Fantasy",
  media_types: [],
  options: [{ option_id: "o1", category: "Genre Main", value: "奇幻" }],
  scope_additions: [],
  alias_changes: [],
  entries: 2,
  tags_added: 2,
  tags_removed: 0,
};

beforeEach(() => {
  vi.stubGlobal(
    "fetch",
    vi.fn((url, opts) => {
      const body =
        opts?.method === "POST"
          ? PREVIEW
          : String(url).startsWith("/api/options/")
            ? OPTIONS
            : PENDING;
      return Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve(body) });
    }),
  );
});
afterEach(() => vi.unstubAllGlobals());

function renderPage() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter>
        <AliasReview />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

const posts = () => fetch.mock.calls.filter(([, opts]) => opts?.method === "POST");

describe("AliasReview", () => {
  it("lists the pending values by source and kind", async () => {
    renderPage();
    expect(await screen.findByRole("region", { name: "MAL genre" })).toBeInTheDocument();
    expect(screen.getByRole("region", { name: "TMDB genre" })).toBeInTheDocument();
    expect(screen.getByText("2 pending")).toBeInTheDocument();
  });

  it("opens a value's entries as links", async () => {
    renderPage();
    fireEvent.click(await screen.findByRole("button", { name: "2 entries" }));
    expect(screen.getByRole("link", { name: "Frieren" })).toHaveAttribute("href", "/anime/a1");
  });

  it("maps with source All unless the value's own source is chosen", async () => {
    renderPage();
    const fantasy = (await screen.findAllByTestId("alias-pending-row"))[0];
    fireEvent.click(within(fantasy).getByRole("button", { name: "Map" }));
    const source = await screen.findByRole("combobox", { name: "Source" });
    expect(within(source).getAllByRole("option").map((o) => o.textContent)).toEqual([
      "All",
      "MAL",
    ]);
    fireEvent.change(source, { target: { value: "mal" } });
    fireEvent.click(screen.getByRole("checkbox"));
    fireEvent.click(screen.getByRole("button", { name: "Preview" }));
    await waitFor(() => expect(posts()).toHaveLength(1));
    expect(JSON.parse(posts()[0][1].body).source).toBe("mal");
  });

  it("previews a map before it writes, then confirms it", async () => {
    renderPage();
    const fantasy = (await screen.findAllByTestId("alias-pending-row"))[0];
    fireEvent.click(within(fantasy).getByRole("button", { name: "Map" }));
    fireEvent.click(await screen.findByRole("checkbox"));
    fireEvent.click(screen.getByRole("button", { name: "Preview" }));

    expect(await screen.findByText("2 tags are added to 2 entries.")).toBeInTheDocument();
    expect(posts()).toHaveLength(1);
    expect(JSON.parse(posts()[0][1].body)).toEqual({
      source: "all",
      kind: "genre",
      value: "Fantasy",
      option_ids: ["o1"],
      media_types: [],
      preview: true,
    });

    fireEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Map" }));
    await waitFor(() => expect(posts()).toHaveLength(2));
    expect(JSON.parse(posts()[1][1].body).preview).toBe(false);
  });

  it("starts a block at the types the value is pending on", async () => {
    renderPage();
    const fantasy = (await screen.findAllByTestId("alias-pending-row"))[0];
    fireEvent.click(within(fantasy).getByRole("button", { name: "Block" }));
    const chips = await screen.findByRole("group", { name: "Action media types" });
    expect(within(chips).getByRole("button", { name: "anime" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    expect(within(chips).getByRole("button", { name: "game" })).toHaveAttribute(
      "aria-pressed",
      "false",
    );
  });
});
