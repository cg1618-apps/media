// Frontend: the "Potential Duplicate" question an Add or Modify save asks.
//
// Lists the media entries of the same type that share a name with the form
// (POST /api/<type>/name-matches), each with its franchise and season, and
// asks Proceed Anyway or Cancel. Nothing is refused: Proceed Anyway saves as
// though nothing had matched. hooks/useDuplicateWarning.jsx asks it.
import ConfirmModal from "./ConfirmModal";

const cellCls = "py-1.5 pr-3 align-top";

/** `matches` - `[{ system_id, name, franchise, season }]`. */
export default function DuplicateWarningModal({ matches, onProceed, onCancel }) {
  return (
    <ConfirmModal
      title="Potential Duplicate"
      confirmLabel="Proceed Anyway"
      onConfirm={onProceed}
      onCancel={onCancel}
    >
      <table className="w-full text-xs">
        <thead>
          <tr className="text-left text-[10px] text-text-faint">
            <th className="pb-1 pr-3 font-normal">Media entry</th>
            <th className="pb-1 pr-3 font-normal">Franchise</th>
            <th className="pb-1 font-normal">Season</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-border">
          {matches.map((m) => (
            <tr key={m.system_id}>
              <td className={`${cellCls} font-bold text-text`}>{m.name}</td>
              <td className={cellCls}>{m.franchise || "—"}</td>
              <td className="py-1.5 align-top">{m.season || "—"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </ConfirmModal>
  );
}
