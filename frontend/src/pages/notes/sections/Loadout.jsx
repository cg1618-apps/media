// Frontend: the lists of a `loadout` section's row (配裝&流派 Builds & Styles)
// read as one build rather than as a table apiece.
//
// The lists of type / name / remark are one table on a desktop - the list's
// name, then the three columns - and on a phone one block per list, each
// remark under its name. Any other list is the build's stats: a line above the
// table on a desktop, a panel of its own on a phone. Both widths are the same
// elements placed differently, so nothing is drawn twice.
import { eyebrowCls } from "../../../components/ui/primitives";

const ROW_KEYS = ["type", "name", "remark"];

/** Whether a list field is one of type / name / remark rows. */
export const isLoadoutList = (field) =>
  field.type === "list" &&
  field.item_fields.map((f) => f.key).join() === ROW_KEYS.join();

const text = (value) => (typeof value === "string" ? value.trim() : "");

// Min and Rec are drawn as "20 → 30" on a desktop, each in its own column on a
// phone. With only one of them, the desktop line says which.
function StatLine({ field, rows }) {
  return (
    <ul
      aria-label={field.label}
      className="bg-surface-2 px-3 py-2 sm:bg-transparent sm:p-0 sm:flex sm:flex-wrap sm:gap-x-7 sm:gap-y-1"
    >
      <li aria-hidden="true" className={`${eyebrowCls} grid grid-cols-[1fr_4rem_4rem] pb-1 sm:hidden`}>
        <span>{field.label}</span>
        <span className="text-right">Min</span>
        <span className="text-right">Rec</span>
      </li>
      {rows.map((row, i) => {
        const min = text(row.min_value);
        const rec = text(row.rec_value);
        return (
          <li
            key={i}
            className="grid grid-cols-[1fr_4rem_4rem] items-baseline border-t border-border py-1 text-sm sm:flex sm:gap-2 sm:border-0 sm:py-0"
          >
            <span className="text-text">{text(row.name) || "—"}</span>
            <span className="text-right font-mono text-text-muted">
              {min && !rec && <span className="hidden sm:inline">Min </span>}
              {min}
            </span>
            <span className="text-right font-mono font-semibold text-text">
              {rec && (
                <span className="hidden font-normal text-text-muted sm:inline">
                  {min ? "→ " : "Rec "}
                </span>
              )}
              {rec}
            </span>
          </li>
        );
      })}
    </ul>
  );
}

// `typed` and `remarked` say whether ANY row of the build has the value: a
// column nothing fills is left out, so a build of one weapon reads as its name.
const columnsOf = (typed, remarked) => {
  if (typed && remarked) return "sm:grid-cols-[6.5rem_6rem_minmax(0,1fr)_minmax(0,1.2fr)]";
  if (typed) return "sm:grid-cols-[6.5rem_6rem_minmax(0,1fr)]";
  if (remarked) return "sm:grid-cols-[6.5rem_minmax(0,1fr)_minmax(0,1.2fr)]";
  return "sm:grid-cols-[6.5rem_minmax(0,1fr)]";
};

function GearList({ field, rows, typed, remarked, columns }) {
  const listTyped = rows.some((row) => text(row.type));
  return (
    <section aria-label={field.label} className="sm:border-t sm:border-border">
      <h6 className={`${eyebrowCls} flex items-center gap-2 sm:hidden`}>
        {field.label}
        <span className="flex-1 border-t border-dotted border-border-strong/60" />
      </h6>
      <ul>
        {rows.map((row, i) => (
          <li
            key={i}
            className={`grid gap-x-3 py-1 text-sm ${
              listTyped ? "grid-cols-[5rem_minmax(0,1fr)]" : "grid-cols-1"
            } ${columns}`}
          >
            <span aria-hidden="true" className={`${eyebrowCls} hidden leading-5 sm:block`}>
              {i === 0 ? field.label : ""}
            </span>
            {typed && (
              <span
                className={`text-text-muted break-words ${listTyped ? "" : "hidden sm:block"}`}
              >
                {text(row.type)}
              </span>
            )}
            <span className="font-medium text-text break-words">{text(row.name) || "—"}</span>
            {remarked && (
              <span
                className={`text-xs leading-5 text-text-muted break-words sm:col-start-auto ${
                  listTyped ? "col-start-2" : ""
                } ${text(row.remark) ? "" : "hidden sm:block"}`}
              >
                {text(row.remark)}
              </span>
            )}
          </li>
        ))}
      </ul>
    </section>
  );
}

/** `lists` is `[{ field, rows }]`, each holding at least one row. */
export default function Loadout({ lists }) {
  const stats = lists.filter(({ field }) => !isLoadoutList(field));
  const gear = lists.filter(({ field }) => isLoadoutList(field));
  const has = (key) => gear.some(({ rows }) => rows.some((row) => text(row[key])));
  const typed = has("type");
  const remarked = has("remark");
  const columns = columnsOf(typed, remarked);
  return (
    <div className="mt-1 space-y-3">
      {stats.map(({ field, rows }) => (
        <StatLine key={field.key} field={field} rows={rows} />
      ))}
      {gear.length > 0 && (
        <div className="space-y-3 sm:space-y-0">
          <div
            aria-hidden="true"
            className={`${eyebrowCls} hidden gap-x-3 pb-1 sm:grid ${columns}`}
          >
            <span />
            {typed && <span>Type</span>}
            <span>Name</span>
            {remarked && <span>Remark</span>}
          </div>
          {gear.map(({ field, rows }) => (
            <GearList
              key={field.key}
              field={field}
              rows={rows}
              typed={typed}
              remarked={remarked}
              columns={columns}
            />
          ))}
        </div>
      )}
    </div>
  );
}
