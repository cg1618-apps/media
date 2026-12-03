// Frontend: form component file for FormField.
import { useFieldMark } from "../../contexts/CompletenessContext";
import { MarkButton, MarkedDay, MarkedValue } from "./FieldMark";

export const inputCls =
  "w-full border border-border rounded-lg px-3 py-2 text-sm font-medium focus:outline-none focus:ring-2 focus:ring-brand bg-surface";
export const selectCls =
  "w-full border border-border rounded-lg px-3 py-2 text-sm font-bold focus:outline-none focus:ring-2 focus:ring-brand bg-surface";

/**
 * One labelled field. `markKey` is the field's key in the media type's data
 * completeness table (the form key, e.g. "mal_link"): on Modify, a field of
 * the table that is blank and needed draws a Does not exist button beside its
 * label, and a marked one shows its mark, greyed, in place of the input - but
 * a date short of a day keeps its input and says its day does not exist.
 * Anywhere else, or for a key outside the table, it changes nothing.
 */
export function Field({ label, required, half, hint, markKey, children }) {
  const mark = useFieldMark(markKey);
  const labelEl = (
    <label className="block text-[10px] font-bold text-text-faint mb-1">
      {label}
      {required && <span className="text-danger ml-0.5">*</span>}
    </label>
  );
  return (
    <div className={half ? "" : ""}>
      {mark ? (
        <div className="flex items-start justify-between gap-2">
          {labelEl}
          <MarkButton mark={mark} />
        </div>
      ) : (
        labelEl
      )}
      {mark?.marked && !mark.lacksDay ? <MarkedValue label={mark.label} /> : children}
      {mark?.marked && mark.lacksDay && <MarkedDay />}
      {hint && !mark?.marked && (
        <p className="text-[10px] text-text-faint mt-0.5">{hint}</p>
      )}
    </div>
  );
}

// A franchise can belong to a collection, and an entry filed under that
// franchise inherits the grouping without ever naming it. Shown under the
// Franchise picker so the wider grouping is visible while editing; read-only,
// since navigating away would drop an unsaved form.
export function CollectionNote({ franchiseId, franchiseCollections }) {
  const name = franchiseId ? franchiseCollections?.[franchiseId] : null;
  if (!name) return null;
  return (
    <p className="mt-1 inline-flex items-center gap-1.5 text-[10px] font-bold text-text-muted bg-surface-2 border border-border rounded-full px-2 py-0.5">
      <i className="fas fa-box-open text-text-faint"></i>
      Collection: {name}
    </p>
  );
}

// `data-form-section` carries the title so a test can read a form's section
// order without depending on the header's markup.
export function SectionHeader({ icon, title }) {
  return (
    <div
      data-form-section={title}
      className="flex items-center gap-2 pb-2 border-b border-border mt-6 mb-4"
    >
      <i className={`fas ${icon} text-brand text-sm`}></i>
      <span className="text-xs font-black text-text-muted">
        {title}
      </span>
    </div>
  );
}
