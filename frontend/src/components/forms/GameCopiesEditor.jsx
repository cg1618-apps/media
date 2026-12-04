// Frontend: form component for a game's copies (one row per copy owned or wanted).
//
// Controlled exactly the way BookUnitsEditor is: no internal state, the
// parent owns `items`, and every add / remove / edit / drag goes out through
// onChange with `position` renumbered 1..n. The array handed in is never
// written to — each mutation builds a new one.
import {
  GAME_ACQUISITION_KINDS,
  GAME_COPY_FORMATS,
  GAME_OWNERSHIP_KINDS,
  GAME_STOREFRONTS,
  PRICE_CURRENCIES,
} from "../../config/fieldOptions";
import { isValidReleaseDate } from "../../lib/releaseDate";
import { DragHandle, SortableItem, SortableList, arrayMove } from "../ui/Sortable";
import OffListOption from "../ui/OffListOption";

const baseCls =
  "border border-border rounded-lg px-3 py-2 text-sm font-medium focus:outline-none focus:ring-2 focus:ring-brand bg-surface";
const selectCls = baseCls + " w-36 shrink-0";
const smallSelectCls = baseCls + " w-28 shrink-0";
const priceCls = baseCls + " w-24 shrink-0";
const dateCls = baseCls + " w-32 shrink-0";
const remarkCls = baseCls + " flex-1 basis-40 min-w-0";

// A row is named by its storefront where it has one, so the select labels
// read "Ownership for Steam" rather than "Ownership for row 2".
function rowName(entry, i) {
  return entry.storefront || `copy ${i + 1}`;
}

function Select({ label, value, options, onChange, className = selectCls }) {
  return (
    <select
      className={className}
      value={value || ""}
      aria-label={label}
      onChange={(e) => onChange(e.target.value || null)}
    >
      <option value="">—</option>
      <OffListOption options={options} value={value} />
      {options.map((o) => (
        <option key={o} value={o}>
          {o}
        </option>
      ))}
    </select>
  );
}

export default function GameCopiesEditor({ items, onChange }) {
  const rows = items || [];

  const renumber = (list) => list.map((r, i) => ({ ...r, position: i + 1 }));

  const addEntry = () =>
    onChange(
      renumber([
        ...rows,
        {
          storefront: "",
          ownership: "",
          copy_format: "",
          acquisition: "",
          price_paid: "",
          price_currency: "",
          acquired_date: "",
          sell_price: "",
          sell_currency: "",
          hours_played: "",
          remark: "",
        },
      ]),
    );

  const removeEntry = (i) => onChange(renumber(rows.filter((_, j) => j !== i)));

  const updateEntry = (i, field, value) =>
    onChange(rows.map((x, j) => (j === i ? { ...x, [field]: value } : x)));

  // Drag a row by its handle, then renumber. `position` is not unique in
  // the database, so a move cannot trip a constraint mid-save. A copy not
  // saved yet has no system_id, so it is identified by its index.
  const rowIds = rows.map((r, i) => r.system_id || `new-${i}`);
  const move = (from, to) => onChange(renumber(arrayMove(rows, from, to)));

  return (
    <div className="space-y-2">
      <SortableList ids={rowIds} onMove={move}>
        {rows.map((entry, i) => {
          const name = rowName(entry, i);
          const dateInvalid = !isValidReleaseDate(entry.acquired_date);
          return (
            <SortableItem
              key={rowIds[i]}
              id={rowIds[i]}
              className="flex gap-1.5 items-start"
            >
              <DragHandle label={name} className="pt-2" />

              {/* The fields wrap among themselves; the drag handle and
                  the remove button sit outside the wrapping group, so a row
                  too wide for its container squeezes the remark onto its own
                  line instead of pushing the remove button off the row. */}
              <div className="flex flex-wrap gap-1.5 items-center flex-1 min-w-0">
                <Select
                  label={`Storefront for ${name}`}
                  value={entry.storefront}
                  options={GAME_STOREFRONTS}
                  onChange={(v) => updateEntry(i, "storefront", v)}
                />
                <Select
                  label={`Ownership for ${name}`}
                  value={entry.ownership}
                  options={GAME_OWNERSHIP_KINDS}
                  onChange={(v) => updateEntry(i, "ownership", v)}
                  className={smallSelectCls}
                />
                <Select
                  label={`Format for ${name}`}
                  value={entry.copy_format}
                  options={GAME_COPY_FORMATS}
                  onChange={(v) => updateEntry(i, "copy_format", v)}
                  className={smallSelectCls}
                />
                <Select
                  label={`Acquisition for ${name}`}
                  value={entry.acquisition}
                  options={GAME_ACQUISITION_KINDS}
                  onChange={(v) => updateEntry(i, "acquisition", v)}
                  className={smallSelectCls}
                />

                <input
                  className={priceCls}
                  type="number"
                  step="any"
                  placeholder="paid"
                  aria-label={`Price paid for ${name}`}
                  value={entry.price_paid ?? ""}
                  onChange={(e) => updateEntry(i, "price_paid", e.target.value)}
                />
                <Select
                  label={`Currency for ${name}`}
                  value={entry.price_currency}
                  options={PRICE_CURRENCIES}
                  onChange={(v) => updateEntry(i, "price_currency", v)}
                  className={priceCls}
                />

                {/* Free text, not <input type="date">: acquired_date carries the
                    same year-only / month-only precision release_date does. */}
                <input
                  className={
                    dateInvalid
                      ? `${dateCls} border-danger accent-danger focus:ring-danger`
                      : dateCls
                  }
                  placeholder="2024-05-17"
                  aria-label={`Acquired date for ${name}`}
                  value={entry.acquired_date ?? ""}
                  onChange={(e) => updateEntry(i, "acquired_date", e.target.value)}
                />

                {/* Records only: neither rolls up into the game's own hours
                    played or into the spend statistics. */}
                <input
                  className={priceCls}
                  type="number"
                  step="any"
                  placeholder="sold"
                  aria-label={`Sell price for ${name}`}
                  value={entry.sell_price ?? ""}
                  onChange={(e) => updateEntry(i, "sell_price", e.target.value)}
                />
                <Select
                  label={`Sell currency for ${name}`}
                  value={entry.sell_currency}
                  options={PRICE_CURRENCIES}
                  onChange={(v) => updateEntry(i, "sell_currency", v)}
                  className={priceCls}
                />
                <input
                  className={priceCls}
                  type="number"
                  step="any"
                  min="0"
                  placeholder="hours"
                  aria-label={`Hours played for ${name}`}
                  value={entry.hours_played ?? ""}
                  onChange={(e) => updateEntry(i, "hours_played", e.target.value)}
                />

                <input
                  className={remarkCls}
                  placeholder="Remark"
                  aria-label={`Remark for ${name}`}
                  value={entry.remark ?? ""}
                  onChange={(e) => updateEntry(i, "remark", e.target.value)}
                />
              </div>

              <button
                type="button"
                className="text-danger/70 hover:text-danger px-1 shrink-0 pt-2.5"
                aria-label={`Remove ${name}`}
                onClick={() => removeEntry(i)}
              >
                <i className="fas fa-times" />
              </button>
            </SortableItem>
          );
        })}
      </SortableList>
      <button
        type="button"
        className="text-xs text-brand hover:underline mt-1"
        onClick={addEntry}
      >
        + Add copy
      </button>
    </div>
  );
}
