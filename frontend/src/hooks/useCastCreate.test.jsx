// The save-time question about a cast's new characters: asked only when the
// cast holds one, Quick create or Fill in details one character at a time,
// the answer written into every row of its key, Cancel answering null.
// Identities and seiyuu are never asked about.
import { act, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { useCastCreate } from "./useCastCreate";

const AOI = { key: "typed:1", name_cn: "Aoi", display_name_field: "cn" };
const EDWARD = {
  key: "mal:11",
  name_en: "Edward Elric",
  mal_id: 11,
  mal_link: "https://myanimelist.net/character/11",
  photo_url: null,
};
const RIN = { key: "typed:2", name_cn: "Rin", display_name_field: "cn", gender: "女" };

const CAST = [
  { character_id: "c1", character_name: "Saved", remark: "kept" },
  { character_id: null, character_name: "Aoi", new_character: AOI, remark: "lead" },
  { character_id: null, character_name: "Edward Elric", new_character: EDWARD, remark: "" },
  {
    character_id: null,
    character_name: "Aoi",
    new_character: AOI,
    identity_row: true,
    new_identity: { same_as_character: true },
    remark: "disguise",
  },
];

function mountHook() {
  let hook;
  function Harness() {
    hook = useCastCreate();
    return hook.castCreateModal;
  }
  render(<Harness />);
  const run = (cast) => {
    let result;
    act(() => {
      result = hook.confirmNewCast(cast);
    });
    return result;
  };
  return { run };
}

const dialog = () => screen.findByRole("dialog", { name: /Create new character/ });
const click = (user, name) => user.click(screen.getByRole("button", { name }));

beforeEach(() => {
  vi.stubGlobal("fetch", vi.fn());
});

describe("useCastCreate", () => {
  it("answers a cast with no new character unchanged, without asking", async () => {
    const { run } = mountHook();
    const cast = [
      { character_id: "c1", voices: [{ person_id: null, new_person: { name: "Romi" } }] },
      { character_id: "c1", identity_row: true, new_identity: { name_cn: "Kid" } },
    ];
    await expect(run(cast)).resolves.toBe(cast);
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("Quick create: each character as its row holds it, the row's remark carried over", async () => {
    const user = userEvent.setup();
    const { run } = mountHook();
    const result = run(CAST);
    const box = await dialog();
    expect(within(box).getByText("2 new characters")).toBeInTheDocument();
    expect(within(box).getByText("Aoi")).toBeInTheDocument();
    expect(within(box).getByText("Edward Elric")).toBeInTheDocument();
    await click(user, "Quick create");
    const cast = await result;
    expect(cast[0]).toBe(CAST[0]);
    expect(cast[1].new_character).toEqual({ ...AOI, remark: "lead" });
    // The identity row of the same key gets the same character.
    expect(cast[3].new_character).toBe(cast[1].new_character);
    expect(cast[3].new_identity).toEqual({ same_as_character: true });
    // A blank remark carries nothing.
    expect(cast[2].new_character).toEqual(EDWARD);
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(fetch).not.toHaveBeenCalled();
  });

  it("Fill in details: one form per character, prefilled, its edits in every row of the key", async () => {
    const user = userEvent.setup();
    const { run } = mountHook();
    const result = run(CAST);
    await dialog();
    await click(user, "Fill in details");

    expect(screen.getByText("1 of 2")).toBeInTheDocument();
    expect(screen.getByLabelText("Character name CN")).toHaveValue("Aoi");
    expect(screen.getByLabelText("Character remark")).toHaveValue("lead");
    await user.type(screen.getByLabelText("Character name EN"), "Aoi Hinami");
    await user.selectOptions(screen.getByLabelText("Gender"), "女");
    await click(user, "Next");

    expect(screen.getByText("2 of 2")).toBeInTheDocument();
    expect(screen.getByLabelText("Character name EN")).toHaveValue("Edward Elric");
    expect(screen.getByLabelText("Character remark")).toHaveValue("");
    // Back keeps what was typed.
    await click(user, "Back");
    expect(screen.getByLabelText("Character name EN")).toHaveValue("Aoi Hinami");
    await click(user, "Next");
    await user.type(screen.getByLabelText("Character name JP"), "エドワード");
    await user.type(screen.getByLabelText("Character remark"), "older brother");
    expect(screen.queryByRole("button", { name: "Next" })).toBeNull();
    await click(user, "Create and proceed");

    const cast = await result;
    expect(cast[1].new_character).toEqual({
      ...AOI,
      name_en: "Aoi Hinami",
      name_jp: null,
      name_alt: null,
      gender: "女",
      remark: "lead",
    });
    expect(cast[3].new_character).toBe(cast[1].new_character);
    expect(cast[2].new_character).toMatchObject({
      key: "mal:11",
      mal_id: 11,
      name_en: "Edward Elric",
      name_jp: "エドワード",
      gender: null,
      remark: "older brother",
      // MAL gave no display choice; the first filled name is shown.
      display_name_field: "en",
    });
  });

  it("Quick create the rest: the steps not reached are created as their rows hold them", async () => {
    const user = userEvent.setup();
    const { run } = mountHook();
    const result = run([
      { character_id: null, new_character: AOI, remark: "" },
      { character_id: null, new_character: RIN, remark: "twin" },
    ]);
    await dialog();
    await click(user, "Fill in details");
    await user.type(screen.getByLabelText("Character name EN"), "Aoi");
    await click(user, "Quick create the rest");
    const cast = await result;
    expect(cast[0].new_character).toMatchObject({ name_en: "Aoi", name_cn: "Aoi" });
    expect(cast[1].new_character).toMatchObject({
      key: "typed:2",
      name_cn: "Rin",
      gender: "女",
      remark: "twin",
    });
  });

  it("will not go on from a character with no name", async () => {
    const user = userEvent.setup();
    const { run } = mountHook();
    run([
      { character_id: null, new_character: AOI },
      { character_id: null, new_character: RIN },
    ]);
    await dialog();
    await click(user, "Fill in details");
    await user.clear(screen.getByLabelText("Character name CN"));
    expect(screen.getByText("Give the new character at least one name.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Next" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Quick create the rest" })).toBeDisabled();
  });

  it.each([
    ["on the choice", false],
    ["on a step", true],
  ])("Cancel %s answers null", async (_, inDetails) => {
    const user = userEvent.setup();
    const { run } = mountHook();
    const result = run(CAST);
    await dialog();
    if (inDetails) await click(user, "Fill in details");
    await click(user, "Cancel");
    await expect(result).resolves.toBeNull();
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("asks afresh each time, without the last question's forms", async () => {
    const user = userEvent.setup();
    const { run } = mountHook();
    let result = run([{ character_id: null, new_character: AOI }]);
    await dialog();
    await click(user, "Fill in details");
    await user.type(screen.getByLabelText("Character name EN"), "Typed");
    await click(user, "Cancel");
    await result;
    result = run([{ character_id: null, new_character: AOI }]);
    await dialog();
    await click(user, "Fill in details");
    expect(screen.getByLabelText("Character name EN")).toHaveValue("");
    await click(user, "Cancel");
    await result;
  });
});
