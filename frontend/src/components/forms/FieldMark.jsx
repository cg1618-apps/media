// Frontend: the Does not exist mark of one field of a media entry's edit form.
//
// MarkButton sits beside the field's label and toggles the mark; MarkedValue
// takes the input's place while the field is marked, greyed, so a marked
// field cannot also be typed into. The mark is saved with the form.
import { useFieldMark } from "../../contexts/CompletenessContext";

export function MarkButton({ mark }) {
  return (
    <button
      type="button"
      onClick={mark.toggle}
      aria-pressed={mark.marked}
      aria-label={
        mark.marked
          ? `Unmark ${mark.label}`
          : mark.lacksDay
            ? `Mark the day of ${mark.label} as does not exist`
            : `Mark ${mark.label} as does not exist`
      }
      className="font-mono text-[10px] text-text-faint hover:text-brand border border-border hover:border-brand/40 rounded px-1.5 leading-4 transition"
    >
      {mark.marked ? "Unmark" : mark.lacksDay ? "No day" : "Does not exist"}
    </button>
  );
}

/** A date short of a day keeps its input when marked: the mark says only
 * that no day exists, and the year or month stays editable. */
export function MarkedDay() {
  return (
    <p className="font-mono text-[10px] text-text-faint mt-0.5">
      Day does not exist
    </p>
  );
}

export function MarkedValue({ label }) {
  return (
    <div
      data-marked-field
      className="w-full border border-dashed border-border rounded-lg px-3 py-2 text-sm font-medium text-text-faint bg-surface-2"
    >
      {label} — does not exist
    </div>
  );
}

/**
 * A block that is not a single Field - the cast, the sources, the cover, the
 * book units - with its own label row: the label, the mark button, and the
 * block itself or its greyed mark.
 */
export function MarkableBlock({ markKey, children }) {
  const mark = useFieldMark(markKey);
  if (!mark) return children;
  return (
    <div className="space-y-1">
      <div className="flex justify-end">
        <MarkButton mark={mark} />
      </div>
      {mark.marked ? <MarkedValue label={mark.label} /> : children}
    </div>
  );
}
