// Frontend: per-media-type plan toggle and size-bucket override for a
// franchise or series.
//
// The override dropdown's blank option means "use whatever Calculate derived",
// and the derived value shows as the placeholder so the effective bucket is
// always visible without having to guess which map won.
//
// The plan tick is the viewer's own mark, offered to every list holder; the
// size override is a catalogue edit, drawn only when `onOverride` is given
// (an editor). Without it the effective group shows as plain text.
import { SIZE_GROUPS } from "../../config/planNextGroups";
import { effectiveBucket } from "../../utils/planNext";

import { sectionTitleCls } from "../ui/primitives";
export default function SizeGroupControls({
  mediaTypes,
  planned,
  derived,
  manual,
  onTogglePlan,
  onOverride,
}) {
  if (!mediaTypes.length) return null;

  return (
    <div className="space-y-3">
      {mediaTypes.map((mediaType) => {
        const groups = SIZE_GROUPS[mediaType] ?? [];
        const derivedKey = derived?.[mediaType] ?? null;
        const derivedLabel =
          groups.find((g) => g.key === derivedKey)?.label ?? "none";
        return (
          <div key={mediaType} className="flex flex-wrap items-center gap-x-3 gap-y-1">
            <label className="flex items-center gap-2 w-40 cursor-pointer">
              <input
                type="checkbox"
                checked={planned.has(mediaType)}
                onChange={(e) => onTogglePlan(mediaType, e.target.checked)}
                className="w-4 h-4 accent-brand"
              />
              <span className={sectionTitleCls}>
                {mediaType.replace("-", " ")}
              </span>
            </label>

            {groups.length > 0 && !onOverride && (
              <span className="text-sm text-text-muted">
                {groups.find(
                  (g) => g.key === effectiveBucket(derived, manual, mediaType),
                )?.label ?? "No size group"}
              </span>
            )}
            {groups.length > 0 && onOverride && (
              <select
                className="max-w-full bg-surface border border-border-strong px-2 py-1 text-sm text-text focus:outline-none focus:ring-2 focus:ring-brand"
                value={manual?.[mediaType] ?? ""}
                onChange={(e) => onOverride(mediaType, e.target.value || null)}
              >
                <option value="">Derived: {derivedLabel}</option>
                {groups.map((g) => (
                  <option key={g.key} value={g.key}>
                    {g.label}
                  </option>
                ))}
              </select>
            )}
          </div>
        );
      })}
    </div>
  );
}
