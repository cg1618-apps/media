// Frontend: the game form's credit and tag fields, as the Add and Modify
// pages hand them to ensureSourceValues before a save.
//
// One list for both pages, as lib/hGameForm.js is for h-game. Every field is
// quick-created when its typed value is new - the developer and publisher as
// a studio or publisher, matched and created like anime's studio - with the
// `game` scope where the field has one, so the new value is offered by the
// picker that created it.
import {
  GAME_PUBLISHER_SOURCE,
  GAME_STUDIO_SOURCE,
} from "../config/formFields/fieldMeta";

const GAME_SOURCE_FIELDS = [
  ["studio", GAME_STUDIO_SOURCE],
  ["publisher", GAME_PUBLISHER_SOURCE],
  ["director", { kind: "person", role: "director", scope: "game" }],
  ["composer", { kind: "person", role: "composer", scope: "game" }],
  ["game_genre", { kind: "option", category: "Game Genre", scope: "game" }],
  ["game_theme", { kind: "option", category: "Game Theme", scope: "game" }],
  ["game_mode", { kind: "option", category: "Game Mode", scope: "game" }],
  ["combat_mode", { kind: "option", category: "Combat Mode", scope: "game" }],
  ["game_platform", { kind: "option", category: "Game Platform", scope: "game" }],
  ["label", { kind: "option", category: "Label", scope: "game" }],
];

/** `[{source, values}]` for ensureSourceValues: every field it may create. */
export function gameSourceFields(form, split) {
  return GAME_SOURCE_FIELDS.map(([key, source]) => ({
    source,
    values: split(form[key]),
  }));
}
