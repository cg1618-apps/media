// The exclusive source of an anime or anime movie, and the rule tying it to
// the sources: the platform an entry is exclusive to must be one of its Main
// Sources, marked Available. Picking it makes it so (withExclusiveSource, as
// ensure_exclusive_source_row does in app/services/domain/sources.py); the
// problem below is for a row then removed or marked otherwise by hand.

// The form's value as the one name it holds, or "" when blank. undefined while
// the form has not loaded it (Modify, before the credits GET resolves).
export function exclusiveSourceValue(form) {
  const raw = form?.exclusive_source;
  if (raw === undefined) return undefined;
  const list = Array.isArray(raw) ? raw : String(raw || "").split(",");
  return list.map((s) => String(s).trim()).find(Boolean) || "";
}

const isMainRowFor = (row, name) =>
  (row.kind || "access") === "access" &&
  row.bucket === "main" &&
  (row.name || "").trim() === name;

// `rows` with an available main row for platform `name`: the row there marked
// available, its url kept, or a new one added. The same array when nothing
// changes.
export function withExclusiveSource(rows, name) {
  const list = rows || [];
  if (!name || list.some((row) => isMainRowFor(row, name) && row.available === true)) {
    return list;
  }
  const index = list.findIndex((row) => isMainRowFor(row, name));
  if (index === -1) {
    return [...list, { kind: "access", bucket: "main", name, url: "", available: true }];
  }
  return list.map((row, i) => (i === index ? { ...row, available: true } : row));
}

// Why the form cannot be saved as it stands, or null.
export function exclusiveSourceProblem(form) {
  const name = exclusiveSourceValue(form);
  if (!name) return null;
  const backed = (form.sources || []).some(
    (row) => isMainRowFor(row, name) && row.available === true,
  );
  return backed
    ? null
    : `Exclusive source ${name} needs a ${name} row under Main Sources marked Available.`;
}
