// Frontend: the extra <option> a fixed-choice <select> shows for a stored
// value its list does not offer - restored by a Pull, or older data - so the
// Modify form shows it, marked "<value> (not on its list)", instead of
// reading as blank. The server lets a save keep it and refuses only a change
// to an off-list value (app/services/domain/fixed_choices.py).
//
// `owner` and `field` name the field in fixedChoices.json (the server's
// registry, written out): a media type under `entries`, a record such as
// "game-copy" under `records`. A field the registry does not hold renders
// nothing, so a select helper shared with free-form fields can render this
// for every field it draws.
import FIXED_CHOICES from "../../config/fixedChoices.json";
import { offListOption } from "../../config/fieldOptions";

export function isFixedChoice(owner, field) {
  return Boolean(
    FIXED_CHOICES.entries[owner]?.[field] ?? FIXED_CHOICES.records[owner]?.[field],
  );
}

export default function OffListOption({ owner, field, options, value }) {
  if (owner && field && !isFixedChoice(owner, field)) return null;
  const extra = offListOption(options, value);
  if (!extra) return null;
  return <option value={extra.value}>{extra.label}</option>;
}
