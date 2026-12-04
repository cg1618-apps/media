// The server's fixed-choice registry (app/services/domain/fixed_choices.py),
// written out as fixedChoices.json, against what each form offers. The server
// refuses a value its list does not hold, so a select offering a value the
// server's list lacks would offer a save that fails, and one missing a value
// would hide a choice the server accepts. tests/unit/test_fixed_choices.py
// pins the JSON to the Python registry.
import { describe, expect, it } from "vitest";

import FIXED_CHOICES from "./fixedChoices.json";
import { getFieldMap } from "./formFields";
import {
  GAME_ACQUISITION_KINDS,
  GAME_COPY_FORMATS,
  GAME_OWNERSHIP_KINDS,
  GAME_STOREFRONTS,
  H_GAME_ART_STYLES,
  H_GAME_AUDIO_AVAILABILITY,
  H_GAME_H_ART_STYLES,
  H_GAME_H_PRESENTATIONS,
  H_GAME_PLATFORMS,
  PRICE_CURRENCIES,
  offListOption,
} from "./fieldOptions";

// h-game's multi-choice fields: HGameAddTab renders their tick boxes from
// these lists directly, so the field registry carries no options for them.
const MULTI_CHOICE = {
  "h-game": {
    dialogue_audio: H_GAME_AUDIO_AVAILABILITY,
    sound_effect: H_GAME_AUDIO_AVAILABILITY,
    h_presentation: H_GAME_H_PRESENTATIONS,
    art_style: H_GAME_ART_STYLES,
    h_art_style: H_GAME_H_ART_STYLES,
    platform: H_GAME_PLATFORMS,
  },
};

const valuesOf = (options) =>
  options.map((o) => (typeof o === "string" ? o : o.value)).filter((v) => v !== "");

describe("fixed-choice lists", () => {
  for (const [type, fields] of Object.entries(FIXED_CHOICES.entries)) {
    for (const [key, values] of Object.entries(fields)) {
      it(`${type} ${key} offers the server's list`, () => {
        const multi = MULTI_CHOICE[type]?.[key];
        if (multi) {
          expect(multi).toEqual(values);
          return;
        }
        const field = getFieldMap(type)[key];
        expect(field, `${type} has no form field ${key}`).toBeDefined();
        expect(field.options, `${type} ${key} has no options`).toBeDefined();
        expect(valuesOf(field.options)).toEqual(values);
      });
    }
  }

  it("game copies offer the server's lists", () => {
    const copy = FIXED_CHOICES.records["game-copy"];
    expect(GAME_STOREFRONTS).toEqual(copy.storefront);
    expect(GAME_OWNERSHIP_KINDS).toEqual(copy.ownership);
    expect(GAME_COPY_FORMATS).toEqual(copy.copy_format);
    expect(GAME_ACQUISITION_KINDS).toEqual(copy.acquisition);
    expect(PRICE_CURRENCIES).toEqual(copy.price_currency);
    expect(PRICE_CURRENCIES).toEqual(copy.sell_currency);
  });
});

describe("offListOption", () => {
  it("marks a stored value its list does not offer", () => {
    expect(offListOption(["A", "B"], "Z")).toEqual({
      value: "Z",
      label: "Z (not on its list)",
    });
  });

  it("marks nothing for a value on the list, or a blank", () => {
    expect(offListOption(["A", "B"], "A")).toBeNull();
    expect(offListOption(["A", "B"], "")).toBeNull();
    expect(offListOption(["A", "B"], null)).toBeNull();
    expect(offListOption([{ value: "A", label: "a" }], "A")).toBeNull();
  });
});
