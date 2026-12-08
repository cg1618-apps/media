// Frontend: the tab bar and empty tab the tabbed Calculate & Fix pop-ups
// share (Find Duplicates, Single-Entry Groups), so they look alike.

export function ReviewTabBar({ tabs, active, onSelect }) {
  return (
    <div
      role="tablist"
      className="flex flex-wrap border-b border-border bg-surface-2 px-4 pt-3 gap-1"
    >
      {tabs.map((t) => (
        <button
          key={t.key}
          type="button"
          role="tab"
          aria-selected={active === t.key}
          onClick={() => onSelect(t.key)}
          className={`px-4 py-2 text-xs font-black rounded-t-lg transition border-b-2 -mb-px ${
            active === t.key
              ? "border-brand text-brand bg-surface"
              : "border-transparent text-text-faint hover:text-text-muted hover:bg-surface-2"
          }`}
        >
          {t.label}
          {t.count > 0 && (
            <span className="ml-1.5 bg-brand-soft text-brand text-[9px] font-bold px-1.5 py-0.5 rounded-full">
              {t.count}
            </span>
          )}
        </button>
      ))}
    </div>
  );
}

export function EmptyTab({ children }) {
  return (
    <div className="text-center py-8 text-text-faint">
      <p className="font-bold text-sm">{children}</p>
    </div>
  );
}
