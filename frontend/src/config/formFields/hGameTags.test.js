// h-game's genre and theme are the gated H Game Genre and H Game Theme
// vocabularies under their own tag keys (h_game_genre, h_game_theme in
// app/utils/credit_roles.py), separate from game's Game Genre and Game Theme.
// Game is the mirror throughout: it keeps game_genre and game_theme.
import { describe, expect, it } from "vitest";

import { TYPE_FIELD_META } from "./fieldMeta";
import { defaultGame, defaultHGame } from "../formFactories";
import { hGameSourceFields } from "../../lib/hGameForm";
import { LIBRARY_CONFIGS } from "../../pages/library/configs";
import { applyFilterDefs, initialFilters } from "../../lib/libraryFilters";

const H_GAME_SOURCES = {
  h_game_genre: { kind: "option", category: "H Game Genre", scope: "h-game" },
  h_game_theme: { kind: "option", category: "H Game Theme", scope: "h-game" },
};

describe("h-game genre and theme", () => {
  it("draws the form fields from the gated vocabularies", () => {
    const meta = TYPE_FIELD_META["h-game"];
    for (const [key, source] of Object.entries(H_GAME_SOURCES)) {
      expect(meta[key].control).toBe("tags");
      expect(meta[key].source).toEqual(source);
    }
    expect(meta.game_genre).toBeUndefined();
    expect(meta.game_theme).toBeUndefined();
    // The mirror: game keeps its own vocabularies.
    expect(TYPE_FIELD_META.game.game_genre.source).toEqual({
      kind: "option",
      category: "Game Genre",
      scope: "game",
    });
  });

  it("starts both fields empty, under the new keys", () => {
    const form = defaultHGame();
    expect(form).toHaveProperty("h_game_genre", "");
    expect(form).toHaveProperty("h_game_theme", "");
    expect(form).not.toHaveProperty("game_genre");
    expect(defaultGame()).toHaveProperty("game_genre", "");
  });

  it("quick-creates a typed value in the gated vocabulary", () => {
    const fields = hGameSourceFields(
      { h_game_genre: "ADV", h_game_theme: "Fantasy", game_genre: "Wrong" },
      (v) => (v ? v.split(", ") : []),
    );
    const bySource = Object.fromEntries(fields.map((f) => [f.source.category, f.values]));
    expect(bySource["H Game Genre"]).toEqual(["ADV"]);
    expect(bySource["H Game Theme"]).toEqual(["Fantasy"]);
    expect(bySource["Game Genre"]).toBeUndefined();
  });

  it("filters the h-game library on h_game_genre and h_game_theme", () => {
    const defs = LIBRARY_CONFIGS["h-game"].filterDefs;
    const rows = [
      { system_id: "a", h_game_genre: "ADV", h_game_theme: "Fantasy" },
      { system_id: "b", h_game_genre: "RPG", h_game_theme: null },
      // A stale key a row no longer carries must not match.
      { system_id: "c", game_genre: "ADV" },
    ];
    const pick = (key, values) =>
      applyFilterDefs(
        rows,
        defs,
        { ...initialFilters(defs), [key]: new Set(values) },
        {},
        {},
      ).map((r) => r.system_id);
    expect(pick("gameGenre", ["ADV"])).toEqual(["a"]);
    expect(pick("gameTheme", ["Fantasy"])).toEqual(["a"]);

    // The mirror: game's library still reads game_genre.
    const gameDefs = LIBRARY_CONFIGS.game.filterDefs;
    expect(
      applyFilterDefs(
        rows,
        gameDefs,
        { ...initialFilters(gameDefs), gameGenre: new Set(["ADV"]) },
        {},
        {},
      ).map((r) => r.system_id),
    ).toEqual(["c"]);
  });
});
