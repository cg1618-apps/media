import { render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import CollectionLibrary from "./CollectionLibrary";

vi.mock("../../hooks/useViewScope", () => ({ useViewScope: () => ({ ownData: false }) }));

const COLLECTIONS = [{ system_id: "c1", public_id: 1, collection_name_en: "Umbrella" }];
const FRANCHISES = [
  { system_id: "f1", public_id: 1, franchise_name_en: "Only Games", collection_id: "c1" },
];
// The franchise's only media entry with a cover is a game: the cover has to
// be found among every type the viewer may see, not the reading and watching
// types alone.
const GAMES = [
  { system_id: "g1", public_id: 1, franchise_id: "f1", cover_image_file: "game/g1.jpg" },
];

const requested = [];
beforeEach(() => {
  requested.length = 0;
  global.fetch = vi.fn((url) => {
    requested.push(url);
    const body = url.startsWith("/api/collection/")
      ? COLLECTIONS
      : url.startsWith("/api/franchise/")
        ? FRANCHISES
        : url.startsWith("/api/game/")
          ? GAMES
          : [];
    return Promise.resolve({ ok: true, json: () => Promise.resolve(body) });
  });
});

describe("CollectionLibrary covers", () => {
  it("borrows a cover from a member franchise's game", async () => {
    const { container } = render(
      <MemoryRouter>
        <CollectionLibrary />
      </MemoryRouter>,
    );
    await screen.findByText("Umbrella");
    await waitFor(() => {
      const srcs = [...container.querySelectorAll("img")].map((img) => img.getAttribute("src"));
      expect(srcs.some((src) => src?.includes("game/g1.jpg"))).toBe(true);
    });
  });

  it("asks for no gated type the session cannot see", async () => {
    render(
      <MemoryRouter>
        <CollectionLibrary />
      </MemoryRouter>,
    );
    await screen.findByText("Umbrella");
    expect(requested.some((url) => url.startsWith("/api/game/"))).toBe(true);
    expect(requested.some((url) => /\/api\/(h-comic|h-game|hentai)\//.test(url))).toBe(false);
  });
});
