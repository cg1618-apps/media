// Frontend: the "Replace genres & labels from…" and "Compare with…" pickers
// beside a form's tag fields. `tags` is the form's useTagSources
// (hooks/useTagSources.js), which holds the sources, does the replacing and
// keeps the comparison; TagCompare draws the comparison under each field.
// Both pickers offer the same media entries - the series' first when the form
// has one - and neither is drawn when there is nothing to offer.
import { getDisplayName } from "../../lib/naming";

// The cast editor's picker style: a form control without the full width.
const pickerCls =
  "border border-border rounded-lg px-3 py-1 text-xs font-medium focus:outline-none focus:ring-2 focus:ring-brand bg-surface";

export default function TagReplace({ tags }) {
  const { mediaType, seriesId, what, sources, inSeries, elsewhere, tagCount } = tags;

  const option = (s) => (
    <option key={s.system_id} value={s.system_id}>
      {getDisplayName(s, mediaType)} ({tagCount(s)})
    </option>
  );
  const options = seriesId ? (
    <>
      {inSeries.length > 0 && <optgroup label="This series">{inSeries.map(option)}</optgroup>}
      {elsewhere.length > 0 && (
        <optgroup label="Rest of the franchise">{elsewhere.map(option)}</optgroup>
      )}
    </>
  ) : (
    elsewhere.map(option)
  );

  if (sources.length === 0) return null;
  return (
    <div className="flex flex-wrap items-center gap-3 mt-3">
      <select
        className={pickerCls}
        value=""
        aria-label={`Replace ${what} from`}
        onFocus={tags.refresh}
        onChange={(e) => tags.replaceFrom(e.target.value)}
      >
        <option value="">Replace {what} from…</option>
        {options}
      </select>
      <select
        className={pickerCls}
        value={tags.compared?.system_id ?? ""}
        aria-label={`Compare ${what} with`}
        onFocus={tags.refresh}
        onChange={(e) => tags.compareWith(e.target.value)}
      >
        <option value="">Compare with…</option>
        {options}
      </select>
      {tags.message && (
        <span className="text-xs text-text-muted" role="status">
          {tags.message}
        </span>
      )}
    </div>
  );
}
