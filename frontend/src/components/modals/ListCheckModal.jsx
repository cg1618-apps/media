// The Control Center's pop-up shell for a run or check: a title, a close
// button, a scrolling body and a footer holding Close plus the run's own
// action. `wide` is for a report with long rows (Clean Orphans).
export default function ListCheckModal({
  title,
  onClose,
  children,
  footer,
  wide = false,
}) {
  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
      onClick={(e) => e.target === e.currentTarget && onClose()}
    >
      <div
        className={`bg-surface rounded-2xl shadow-xl w-full ${wide ? "max-w-3xl" : "max-w-lg"} flex flex-col max-h-[90vh]`}
      >
        <div className="flex items-center justify-between px-6 py-4 border-b border-border">
          <h2 className="text-lg font-black text-text">{title}</h2>
          <button
            onClick={onClose}
            aria-label="Close"
            className="text-text-faint hover:text-text-muted transition text-lg"
          >
            <i className="fas fa-times"></i>
          </button>
        </div>
        <div className="p-6 flex flex-col gap-4 overflow-y-auto">{children}</div>
        <div className="flex justify-end gap-3 px-6 pb-5 border-t border-border pt-4">
          <button
            onClick={onClose}
            className="px-4 py-2 text-sm font-bold text-text-muted bg-surface-2 hover:bg-surface-3 rounded-lg transition"
          >
            Close
          </button>
          {footer}
        </div>
      </div>
    </div>
  );
}
