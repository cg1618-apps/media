// A cast as the save sends it, and the new characters the save asks about.
import { describe, expect, it } from "vitest";

import {
  castSavePayload,
  newCastCharacters,
  quickCreateCharacter,
  withNewCharacters,
} from "./castSave";

const AOI = { key: "typed:1", name_cn: "Aoi", display_name_field: "cn" };
const EDWARD = { key: "mal:11", name_en: "Edward Elric", mal_id: 11, mal_link: "m/11" };

describe("castSavePayload", () => {
  it("sends the API row and nothing the editor holds for show", () => {
    const [sent] = castSavePayload([
      {
        system_id: "k1",
        character_id: "c1",
        character_name: "Shinichi",
        character_public_id: 4,
        identity_id: "i1",
        identity_name: "Conan",
        identity_row: true,
        voices: [{ person_id: "p1", person_name: "Yamaguchi", remark: "" }],
        role: "",
        position: 2,
        photo_file: null,
        photo_focus: null,
        display_photo_file: "a.jpg",
        fallback_photo_file: "a.jpg",
        credited_name: "  Kid  ",
        remark: "lead",
      },
    ]);
    expect(sent).toEqual({
      character_id: "c1",
      identity_id: "i1",
      voices: [{ person_id: "p1", remark: null }],
      role: null,
      position: 2,
      photo_file: null,
      photo_focus: null,
      credited_name: "Kid",
      remark: "lead",
    });
  });

  it("passes through what the save is to create", () => {
    const sent = castSavePayload([
      {
        character_id: null,
        character_name: "Aoi",
        new_character: AOI,
        identity_id: null,
        voices: [
          { person_id: null, person_name: "Romi Park", new_person: { name: "Romi Park" }, remark: "child" },
        ],
        position: 0,
      },
      {
        character_id: null,
        new_character: AOI,
        identity_id: null,
        identity_name: "Aoi",
        identity_row: true,
        new_identity: { same_as_character: true },
        position: 1,
      },
    ]);
    expect(sent[0]).toMatchObject({
      character_id: null,
      new_character: AOI,
      identity_id: null,
      voices: [{ new_person: { name: "Romi Park" }, remark: "child" }],
    });
    expect(sent[0]).not.toHaveProperty("new_identity");
    expect(sent[1]).toMatchObject({
      new_character: AOI,
      identity_id: null,
      new_identity: { same_as_character: true },
    });
  });

  it("drops a row naming no character and a voice naming no person", () => {
    const sent = castSavePayload([
      { character_id: null, character_name: "typed, never picked", position: 0 },
      {
        character_id: "c1",
        position: 1,
        voices: [
          { person_id: null, person_name: "typed, never resolved", remark: "x" },
          { person_id: "p1", remark: "" },
        ],
      },
    ]);
    expect(sent).toHaveLength(1);
    expect(sent[0].voices).toEqual([{ person_id: "p1", remark: null }]);
  });

  it("sends a saved id over a stale new mark", () => {
    const [sent] = castSavePayload([
      {
        character_id: "c1",
        new_character: AOI,
        identity_id: "i1",
        new_identity: { name_cn: "x" },
        voices: [{ person_id: "p1", new_person: { name: "x" } }],
      },
    ]);
    expect(sent).not.toHaveProperty("new_character");
    expect(sent).not.toHaveProperty("new_identity");
    expect(sent.voices).toEqual([{ person_id: "p1", remark: null }]);
  });

  it("takes a missing cast as empty", () => {
    expect(castSavePayload(undefined)).toEqual([]);
  });
});

describe("newCastCharacters", () => {
  it("lists each new character once, by key, with its first row's remark", () => {
    const cast = [
      { character_id: "c1", remark: "saved" },
      { character_id: null, new_character: AOI, remark: " lead " },
      { character_id: null, new_character: EDWARD, remark: "" },
      { character_id: null, new_character: AOI, identity_row: true, remark: "disguise" },
    ];
    expect(newCastCharacters(cast)).toEqual([
      { key: "typed:1", newCharacter: AOI, remark: "lead", rows: [1, 3] },
      { key: "mal:11", newCharacter: EDWARD, remark: null, rows: [2] },
    ]);
  });

  it("is empty for a cast of saved characters", () => {
    expect(newCastCharacters([{ character_id: "c1" }, { character_id: null }])).toEqual([]);
  });
});

describe("quickCreateCharacter", () => {
  it("carries the cast row's remark when the character has none", () => {
    expect(quickCreateCharacter({ newCharacter: AOI, remark: "lead" })).toEqual({
      ...AOI,
      remark: "lead",
    });
    expect(quickCreateCharacter({ newCharacter: { ...AOI, remark: "own" }, remark: "lead" }).remark).toBe(
      "own",
    );
    expect(quickCreateCharacter({ newCharacter: AOI, remark: null })).toBe(AOI);
  });
});

describe("withNewCharacters", () => {
  it("writes each answer into every row of its key", () => {
    const cast = [
      { character_id: null, new_character: AOI },
      { character_id: "c1" },
      { character_id: null, new_character: AOI, identity_row: true },
    ];
    const answer = { ...AOI, gender: "女" };
    const next = withNewCharacters(cast, newCastCharacters(cast), [answer]);
    expect(next[0].new_character).toBe(answer);
    expect(next[2].new_character).toBe(answer);
    expect(next[1]).toBe(cast[1]);
    expect(cast[0].new_character).toBe(AOI);
  });
});
