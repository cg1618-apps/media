// Frontend: what an edit form holds, keyed the way the data completeness
// field tables key it, for POST /api/completeness/{type}/{id}/preview.
//
// The tables themselves stay on the server (app/services/domain/
// completeness.py); the preview names the keys it reads (`fields` and
// `condition_fields`), and this module only knows how to read each one out of
// the form. A key the form does not hold is left out, and the server keeps
// the stored value for it.

const blank = (v) => v == null || String(v).trim() === "";

function sourceRows(form, kind) {
  return (form.sources || []).filter(
    (row) => row?.bucket === "main" && row?.kind === kind && !blank(row.name),
  );
}

// Keys whose value in the form is not form[key].
const READERS = {
  main_sources: (form) => sourceRows(form, "access"),
  reference_sources: (form) => sourceRows(form, "reference"),
  cast: (form) =>
    form.cast === undefined
      ? undefined
      : form.cast.filter((row) => row?.character_id || !blank(row?.character_name)),
  units: (form) => form.units,
  // A franchise typed but not yet picked is created on Save.
  franchise_id: (form) =>
    form.franchise_id || (form.franchise_text || "").trim() || null,
  // Anime keeps Season and Part apart in the form; the payload joins them.
  season_part: (form) =>
    "season_num" in form || "part_num" in form
      ? [form.season_num, form.part_num].filter((v) => !blank(v)).join(" ") || null
      : form.season_part,
  // Locked on for the gated types and edited outside the form body.
  content_labels: () => undefined,
};

/** {key: value} for every key the preview reads that the form holds. */
export function completenessValues(form, keys) {
  const values = {};
  for (const key of keys) {
    const value = READERS[key] ? READERS[key](form) : form[key];
    if (value !== undefined) values[key] = value;
  }
  return values;
}

/** The keys a completeness answer says it reads. */
export function completenessKeys(answer) {
  if (!answer) return [];
  return [
    ...answer.fields.map((f) => f.key),
    ...(answer.condition_fields || []),
  ];
}

/** A field a tier still needs, as it is named: "Release Date JP (no day)"
 * for a date short of a day, which holds a value and still misses. */
export function missingLabel({ label, lacks_day: lacksDay }) {
  return lacksDay ? `${label} (no day)` : label;
}

/** "MAL Link, Cast" - the labels of the fields a tier still needs. */
export function missingLabels(answer, tier) {
  if (!answer?.missing?.[tier]) return [];
  const fields = Object.fromEntries(answer.fields.map((f) => [f.key, f]));
  return answer.missing[tier].map((key) =>
    fields[key] ? missingLabel(fields[key]) : key,
  );
}

/** The tier above the one shown that the media entry could reach next. */
export function nextTier(answer) {
  if (!answer) return null;
  const order = answer.tiers.filter((t) => t in (answer.missing || {}));
  const index = order.indexOf(answer.tier);
  const above = index === -1 ? order : order.slice(0, index);
  return above.length ? above[above.length - 1] : null;
}
