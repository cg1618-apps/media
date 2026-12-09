// Frontend: the existing groups a new collection, franchise or series would
// duplicate.
//
// Before a save creates a group (hooks/useGroupQuickCreate.jsx), the record's
// names are matched against the existing groups of that tier (POST
// /api/<kind>/name-matches). When any match, this pop-up names them and asks:
// Use existing - one choice per match - points the form at that group and
// creates nothing; Create new goes on to the create dialog
// (GroupCreateModal); Cancel stops the save.
import { Button, sectionTitleCls } from "../ui/primitives";

const cellCls = "py-1.5 pr-3 align-top";

// What tells two same-named matches apart: a series' franchise, a
// franchise's types.
function detailOf(kind, match) {
  if (kind === "series") return match.franchise || "—";
  if (kind === "franchise") return match.franchise_type || "—";
  return null;
}

/**
 * `kind` - "collection", "franchise" or "series".
 * `text` - what was typed in the picker, quoted when given.
 * `matches` - `[{ system_id, name, franchise, franchise_type }]`.
 * `onUseExisting(match)`, `onCreateNew()`, `onCancel()`.
 */
export default function GroupMatchModal({
  kind,
  text,
  matches,
  onUseExisting,
  onCreateNew,
  onCancel,
}) {
  const detailHeading = { series: "Franchise", franchise: "Franchise Type" }[kind];

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60">
      <div
        role="dialog"
        aria-modal="true"
        aria-label={`Existing ${kind}`}
        className="bg-surface border border-border shadow-xl max-w-lg w-full mx-4 max-h-[90vh] flex flex-col overflow-hidden"
      >
        <div className="px-6 py-3 border-b border-border">
          <h3 className={sectionTitleCls}>Existing {kind}</h3>
        </div>
        <div className="px-6 py-5 space-y-3 overflow-y-auto">
          {text && (
            <p className="text-sm text-text-muted">
              &quot;<span className="font-semibold text-text">{text}</span>&quot; shares a name
              with:
            </p>
          )}
          <table className="w-full text-xs">
            <thead>
              <tr className="text-left text-[10px] text-text-faint">
                <th className="pb-1 pr-3 font-normal">Name</th>
                {detailHeading && <th className="pb-1 pr-3 font-normal">{detailHeading}</th>}
                <th className="pb-1 font-normal">
                  <span className="sr-only">Choice</span>
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {matches.map((m) => (
                <tr key={m.system_id}>
                  <td className={`${cellCls} font-bold text-text`}>{m.name}</td>
                  {detailHeading && <td className={cellCls}>{detailOf(kind, m)}</td>}
                  <td className="py-1.5 align-top text-right">
                    <Button size="sm" onClick={() => onUseExisting(m)}>
                      Use existing
                    </Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <div className="px-6 py-3 border-t border-border flex gap-2 justify-end">
          <Button onClick={onCancel}>Cancel</Button>
          <Button kind="primary" onClick={onCreateNew}>
            Create new
          </Button>
        </div>
      </div>
    </div>
  );
}
