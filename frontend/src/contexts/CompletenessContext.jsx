// Frontend: the Does not exist marks of the media entry an edit form is open
// on, for the fields deep inside the form that draw a mark button.
//
// Modify provides it (hooks/useCompleteness.js); with no provider - the Add
// page, every non-entry form - useFieldMark answers null and a field draws
// exactly as it always has.
import { createContext, useContext } from "react";

const CompletenessContext = createContext(null);

/**
 * `value` is { fields: {key: field}, marks: Set, toggle(key) }, where a field
 * is one row of the completeness answer's `fields`.
 */
export function CompletenessProvider({ value, children }) {
  return (
    <CompletenessContext.Provider value={value}>
      {children}
    </CompletenessContext.Provider>
  );
}

/**
 * The mark of field `key`, or null when the field gets no button: no
 * provider, a key outside the type's table, a field not needed on this media
 * entry (its condition is not met), or one already holding a value - a value
 * clears a mark, so there is nothing to mark. A date short of a day is not a
 * value: its mark says no fuller date exists, and `lacksDay` says so.
 */
export function useFieldMark(key) {
  const ctx = useContext(CompletenessContext);
  if (!ctx || !key) return null;
  const field = ctx.fields?.[key];
  if (!field || !field.applies) return null;
  const marked = ctx.marks.has(key);
  if (!marked && field.filled) return null;
  return {
    key,
    label: field.label,
    marked,
    lacksDay: Boolean(field.lacks_day),
    toggle: () => ctx.toggle(key),
  };
}
