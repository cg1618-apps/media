// Frontend: an entity editor's two save buttons, as the media Modify page has
// them. "Save" saves the edit and fetches nothing; "Save & Replace" - the
// form's submit - saves, then runs the entity's autofill. `onSave(event,
// { replace })` is the editor's save handler.
export default function SaveAndReplaceButtons({ submitting, disabled, onSave }) {
  return (
    <div className="flex justify-end gap-3">
      <button
        type="button"
        disabled={submitting || disabled}
        onClick={(e) => onSave(e, { replace: false })}
        className="flex items-center gap-2 px-6 py-3 bg-raised border border-border-strong text-text rounded-xl font-black text-sm hover:bg-surface-2 transition disabled:opacity-60"
      >
        <i className="fas fa-save"></i>
        Save
      </button>
      <button
        type="submit"
        disabled={submitting || disabled}
        className="flex items-center gap-2 px-6 py-3 bg-brand text-on-brand rounded-xl font-black text-sm hover:bg-brand-hover transition disabled:opacity-60"
      >
        {submitting ? (
          <i className="fas fa-spinner fa-spin"></i>
        ) : (
          <i className="fas fa-cloud-arrow-down"></i>
        )}
        {submitting ? "Saving..." : "Save & Replace"}
      </button>
    </div>
  );
}

