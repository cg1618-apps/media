// Frontend: confirms one franchise or series an entry's save will create.
//
// An Add or Modify form that names a franchise or series which does not exist
// asks here before the entry is saved, so neither is minted without a yes.
// Each new group gets its own confirmation (hooks/useGroupQuickCreate.jsx
// asks for the franchise first, then the series). The dialog shows what will
// be written, as editable fields: the group's five names, filled from the
// entry's (lib/groupQuickCreate.js), and for a franchise its types - the one
// the entry's media type implies is ticked and cannot be unticked, and any
// other type of its family may be added; a franchise asked for by the Series
// tab starts with none ticked. A franchise needs at least one type, as the
// server requires. Confirm hands back the edited names (and types); nothing is
// created until then.
//
// It asks nothing else: an expectation is the viewer's own, set on the
// group's page, and a 備註 Remark is added in its Notes card once it exists.
import { useState } from "react";

import { inputCls } from "../forms/FormField";
import { Button, Eyebrow, sectionTitleCls } from "../ui/primitives";
import { GROUP_NAME_KEYS, hasAnyName, orderTypes } from "../../lib/groupQuickCreate";

const NAME_LABELS = { en: "EN", cn: "CN", roman: "Roman", jp: "JP", alt: "Alt" };

function NameFields({ kind, names, onChange }) {
  return (
    <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
      {GROUP_NAME_KEYS.map((key) => (
        <label key={key} className="block">
          <span className="block text-[10px] font-bold text-text-faint mb-1">
            Name {NAME_LABELS[key]}
          </span>
          <input
            aria-label={`${kind} name ${NAME_LABELS[key]}`}
            className={inputCls}
            value={names[key]}
            onChange={(e) => onChange({ ...names, [key]: e.target.value })}
          />
        </label>
      ))}
    </div>
  );
}

function TypeChoices({ offered, types, locked, onChange }) {
  return (
    <fieldset>
      <legend className="block text-[10px] font-bold text-text-faint mb-1">
        Franchise Type
      </legend>
      <div className="flex flex-wrap gap-x-3 gap-y-1.5">
        {offered.map((t) => {
          const checked = types.includes(t);
          const isLocked = locked.includes(t);
          return (
            <label
              key={t}
              className={`flex items-center gap-1.5 text-sm font-medium ${
                isLocked ? "text-text-muted" : "cursor-pointer"
              }`}
            >
              <input
                type="checkbox"
                checked={checked}
                disabled={isLocked}
                onChange={() =>
                  onChange(
                    orderTypes(
                      checked ? types.filter((x) => x !== t) : [...types, t],
                      offered,
                    ),
                  )
                }
                className="rounded accent-brand"
              />
              {t}
            </label>
          );
        })}
      </div>
    </fieldset>
  );
}

/**
 * `kind` - "franchise" or "series".
 * `group` - `{ names, text }`, plus `{ types, lockedTypes }` for a franchise;
 *   `text` is what was typed in the picker, quoted for a series.
 * `franchiseTypes` - the types a franchise may be given.
 * `onConfirm({ names })` for a series, `onConfirm({ names, types })` for a franchise.
 */
export default function GroupCreateModal({
  kind,
  group,
  franchiseTypes = [],
  onConfirm,
  onCancel,
}) {
  const isFranchise = kind === "franchise";
  const label = isFranchise ? "Franchise" : "Series";
  const [names, setNames] = useState(group.names);
  const [types, setTypes] = useState(() =>
    isFranchise
      ? orderTypes([...(group.types ?? []), ...(group.lockedTypes ?? [])], franchiseTypes)
      : [],
  );
  const named = hasAnyName(names);
  const typed = !isFranchise || types.length > 0;
  const ready = named && typed;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60">
      <div
        role="dialog"
        aria-modal="true"
        aria-label={`Create new ${kind}`}
        className="bg-surface border border-border shadow-xl max-w-lg w-full mx-4 max-h-[90vh] flex flex-col overflow-hidden"
      >
        <div className="px-6 py-3 border-b border-border">
          <h3 className={sectionTitleCls}>Create new {kind}</h3>
        </div>
        <div className="px-6 py-5 space-y-6 overflow-y-auto">
          <section className="space-y-3">
            <Eyebrow as="h4">{label}</Eyebrow>
            {!isFranchise && group.text && (
              <p className="text-sm text-text-muted">
                &quot;<span className="font-semibold text-text">{group.text}</span>&quot;
                does not match any existing series.
              </p>
            )}
            <NameFields kind={label} names={names} onChange={setNames} />
            {isFranchise && (
              <TypeChoices
                offered={franchiseTypes}
                types={types}
                locked={group.lockedTypes ?? []}
                onChange={setTypes}
              />
            )}
          </section>
          {!named && (
            <p className="text-sm text-danger">Give the new {kind} at least one name.</p>
          )}
          {!typed && (
            <p className="text-sm text-danger">Tick at least one franchise type.</p>
          )}
        </div>
        <div className="px-6 py-3 border-t border-border flex gap-2 justify-end">
          <Button onClick={onCancel}>Cancel</Button>
          <Button
            kind="primary"
            disabled={!ready}
            onClick={() => onConfirm(isFranchise ? { names, types } : { names })}
          >
            Create and proceed
          </Button>
        </div>
      </div>
    </div>
  );
}
