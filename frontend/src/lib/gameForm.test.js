// Frontend: the game form's fields as Add and Modify save them. The
// developer and publisher are quick-created like every other field.
import { describe, expect, it } from "vitest";
import { gameSourceFields } from "./gameForm";

const split = (raw) =>
  (raw || "")
    .split(",")
    .map((s) => s.trim())
    .filter(Boolean);

const FORM = {
  studio: "FromSoftware",
  publisher: "Bandai Namco",
  director: "Hidetaka Miyazaki",
  game_genre: "角色扮演",
};

describe("gameForm", () => {
  it("hands the developer and the game-scoped publisher to ensureSourceValues", () => {
    const fields = gameSourceFields(FORM, split);
    expect(fields).toContainEqual({
      source: { kind: "studio" },
      values: ["FromSoftware"],
    });
    expect(fields).toContainEqual({
      source: { kind: "publisher", scope: "game" },
      values: ["Bandai Namco"],
    });
    expect(fields).toContainEqual({
      source: { kind: "person", role: "director", scope: "game" },
      values: ["Hidetaka Miyazaki"],
    });
  });
});
