// Frontend: the single sources editor behind every media type's Sources
// block, replacing the eight copy-pasted free-form source blocks (see
// AnimeAddTab.jsx around line 672 for the editor this supersedes).
//
// Row shape: { kind, bucket, name, url, available }. `kind` is "access",
// "reference" or "guide"; `bucket` is "main" (vocabulary-backed, availability
// tristate meaningful only for main ACCESS rows) or "other"/"restricted" (free
// text, availability not applicable). The editor offers reference rows in
// bucket "main" only - reference is a fixed vocabulary (official site,
// Twitter, AniList, ...). A game's and an h-game's Guides and Notes ("guide")
// have all three buckets, in a group of their own.
//
// Rows are identified and spliced BY INDEX, never by name. The old editors'
// payload conversion (`Object.fromEntries` over name) silently collapsed two
// rows sharing a name; storing an array and always mapping/filtering by
// index (`j === i`, `j !== i`) means duplicate names never collide.
import { inputCls, selectCls } from "./FormField";
import SuggestInput from "./SuggestInput";
import { MarkButton, MarkedValue } from "./FieldMark";
import { useFieldMark } from "../../contexts/CompletenessContext";
import { getSourceValues } from "../../lib/formatters";
import { restrictedSourcesFor } from "../../lib/restrictedSources";
import { usePrefillPicks } from "../../contexts/RestrictedPrefillContext";

function updateRow(value, index, patch) {
  return value.map((row, j) => (j === index ? { ...row, ...patch } : row));
}

function removeRow(value, index) {
  return value.filter((_, j) => j !== index);
}

function addRow(bucket, kind = "access", name = "") {
  return { kind, bucket, name, url: "", available: null };
}

// The suggested names this bucket does not hold yet, in suggestion order.
function missingSuggestions(value, indices, suggestions) {
  const present = new Set(indices.map((i) => (value[i].name || "").trim()));
  return suggestions.filter((name) => !present.has(name));
}

function RowActions({ onRemove }) {
  return (
    <button
      type="button"
      aria-label="Remove source"
      className="text-danger/70 hover:text-danger px-1 shrink-0"
      onClick={onRemove}
    >
      <i className="fas fa-times" />
    </button>
  );
}

function availableToSelectValue(available) {
  if (available === true) return "true";
  if (available === false) return "false";
  return "";
}

function selectValueToAvailable(raw) {
  if (raw === "true") return true;
  if (raw === "false") return false;
  return null;
}

// Shared renderer for both vocabulary-backed groups (main access rows and
// reference rows). `showAvailability` is the only visible difference: the
// tristate is meaningful only for main access rows (a watched platform
// either currently streams it or doesn't) and not for reference rows (a
// wiki/official-site link either has a URL or it doesn't - there is no
// "unavailable" wiki page).
function VocabRows({ indices, names, showAvailability, onChange, value }) {
  return (
    <div className="space-y-2">
      {indices.map((index) => {
        const row = value[index];
        return (
          <div key={index} className="flex gap-2 items-center">
            <select
              className={selectCls}
              value={row.name}
              onChange={(e) =>
                onChange(updateRow(value, index, { name: e.target.value }))
              }
            >
              <option value="">—</option>
              {names.map((name) => (
                <option key={name} value={name}>
                  {name}
                </option>
              ))}
            </select>
            {showAvailability && (
              <select
                className={selectCls}
                value={availableToSelectValue(row.available)}
                onChange={(e) =>
                  onChange(
                    updateRow(value, index, {
                      available: selectValueToAvailable(e.target.value),
                    }),
                  )
                }
              >
                <option value="">—</option>
                <option value="true">Available</option>
                <option value="false">Not available</option>
              </select>
            )}
            <input
              className={inputCls}
              type="url"
              placeholder="https://... (optional)"
              value={row.url}
              onChange={(e) =>
                onChange(updateRow(value, index, { url: e.target.value }))
              }
            />
            <RowActions
              onRemove={() => onChange(removeRow(value, index))}
            />
          </div>
        );
      })}
    </div>
  );
}

// `suggestions` are offered while typing and `prefill` by the prefill button,
// never enforced: the bucket is free text, so any other name is still
// accepted, and a chosen name can still be edited for this one row.
function FreeTextRows({
  indices,
  bucket,
  kind = "access",
  label,
  addLabel,
  onChange,
  value,
  suggestions = [],
  prefill = [],
}) {
  const missing = missingSuggestions(value, indices, prefill);
  return (
    <div>
      <label className="block text-[10px] font-bold text-text-faint mb-1">
        {label}
      </label>
      <div className="space-y-2">
        {indices.map((index) => {
          const row = value[index];
          return (
            <div key={index} className="flex gap-2 items-center">
              <SuggestInput
                className={inputCls}
                placeholder="Source name"
                aria-label={`${label} name`}
                options={suggestions}
                value={row.name}
                onChange={(name) => onChange(updateRow(value, index, { name }))}
              />
              <input
                className={inputCls}
                type="url"
                placeholder="https://... (optional)"
                value={row.url}
                onChange={(e) =>
                  onChange(updateRow(value, index, { url: e.target.value }))
                }
              />
              <RowActions
                onRemove={() => onChange(removeRow(value, index))}
              />
            </div>
          );
        })}
        <div className="flex gap-4">
          <button
            type="button"
            className="text-xs text-brand hover:underline mt-1"
            onClick={() => onChange([...value, addRow(bucket, kind)])}
          >
            + {addLabel}
          </button>
          {missing.length > 0 && (
            <button
              type="button"
              className="text-xs text-brand hover:underline mt-1"
              onClick={() =>
                onChange([
                  ...value,
                  ...missing.map((name) => addRow(bucket, kind, name)),
                ])
              }
            >
              + Prefill suggested ({missing.length})
            </button>
          )}
        </div>
      </div>
    </div>
  );
}

// `restrictedSources` is `{ prefill, suggestions }` for the restricted bucket
// (lib/restrictedSources.js), looked up from `mediaType` and the picked
// prefill (contexts/RestrictedPrefillContext.jsx) unless given - h-comic
// passes its own, since its list depends on the region.
//
// `showRestricted` false drops the restricted group: /defaults picks those
// names separately (RestrictedPrefillEditor below), so its `sources` default
// holds every other row.
//
// `showAccess` false drops the access group entirely - games have no "where
// can I play this" source: that is the Platform tag, and which copy was bought
// is game_copy. It is a prop rather than a media-type check here because the
// unscoped Platform values (Netflix, Prime Video) would otherwise still be
// offered on a game, an empty vocabulary being no signal at all.
// Mirrors SERIALIZATION_ACCESS_TYPES in app/utils/source_fields.py.
const SERIALIZATION_ACCESS_TYPES = new Set(["manga", "book"]);
// Mirrors GUIDE_SOURCE_TYPES there: the types with a Guides and Notes group.
const GUIDE_SOURCE_TYPES = new Set(["game", "h-game"]);
const GUIDE_LABEL = "Guides and Notes";

// A bucket's label, with the Does not exist button beside it when it has one.
function MarkableLabel({ label, mark }) {
  const labelEl = (
    <label className="block text-[10px] font-bold text-text-faint mb-1">
      {label}
    </label>
  );
  if (!mark) return labelEl;
  return (
    <div className="flex items-start justify-between gap-2">
      {labelEl}
      <MarkButton mark={mark} />
    </div>
  );
}

export default function SourcesEditor({
  value,
  onChange,
  mediaType,
  sources,
  showAccess = true,
  showRestricted = true,
  restrictedSources,
}) {
  const picks = usePrefillPicks(mediaType);
  const restricted = restrictedSources || restrictedSourcesFor(mediaType, "", picks);
  const rows = value || [];
  // The two vocabulary buckets are fields of the data completeness table;
  // on Modify each can be marked Does not exist (components/forms/FieldMark).
  const mainMark = useFieldMark("main_sources");
  const referenceMark = useFieldMark("reference_sources");
  const mainIndices = [];
  const referenceIndices = [];
  const otherIndices = [];
  const restrictedIndices = [];
  const guideIndices = { main: [], other: [], restricted: [] };
  rows.forEach((row, i) => {
    if (row.kind === "guide") {
      (guideIndices[row.bucket] || guideIndices.other).push(i);
    } else if (row.bucket === "main" && row.kind === "reference") {
      referenceIndices.push(i);
    } else if (row.bucket === "main") {
      mainIndices.push(i);
    } else if (row.bucket === "restricted") {
      restrictedIndices.push(i);
    } else {
      otherIndices.push(i);
    }
  });

  // A manga's or book's main sources are where it is serialized, so they
  // draw from the Serialization Platform vocabulary - all of it, since its
  // values are scoped to manga alone and book reads the same list - rather
  // than from Platform. The server resolves them the same way
  // (category_for_kind in app/utils/source_fields.py).
  const platforms = SERIALIZATION_ACCESS_TYPES.has(mediaType)
    ? getSourceValues(sources, { kind: "option", category: "Serialization Platform" })
    : getSourceValues(sources, {
        kind: "option",
        category: "Platform",
        scope: mediaType,
        usage: "watch",
      });
  // No `usage` here: usage is a Platform-only concept (watch vs origin).
  // Reference Source values carry no usage tag, so filtering on one would
  // wrongly exclude every reference option.
  const referenceNames = getSourceValues(sources, {
    kind: "option",
    category: "Reference Source",
    scope: mediaType,
  });
  const showGuides = GUIDE_SOURCE_TYPES.has(mediaType);
  const guideNames = getSourceValues(sources, {
    kind: "option",
    category: "Guide Source",
    scope: mediaType,
  });

  return (
    <div className="space-y-4">
      {showAccess && (
        <div>
          <MarkableLabel label="Main Sources" mark={mainMark} />
          {mainMark?.marked ? (
            <MarkedValue label={mainMark.label} />
          ) : (
            <>
              <VocabRows
                indices={mainIndices}
                names={platforms}
                showAvailability
                onChange={onChange}
                value={rows}
              />
              <button
                type="button"
                className="text-xs text-brand hover:underline mt-1"
                onClick={() => onChange([...rows, addRow("main", "access")])}
              >
                + Add main source
              </button>
            </>
          )}
        </div>
      )}
      <div>
        <MarkableLabel label="Reference Sources" mark={referenceMark} />
        {referenceMark?.marked ? (
          <MarkedValue label={referenceMark.label} />
        ) : (
          <>
            <VocabRows
              indices={referenceIndices}
              names={referenceNames}
              showAvailability={false}
              onChange={onChange}
              value={rows}
            />
            <button
              type="button"
              className="text-xs text-brand hover:underline mt-1"
              onClick={() => onChange([...rows, addRow("main", "reference")])}
            >
              + Add reference source
            </button>
          </>
        )}
      </div>
      <FreeTextRows
        indices={otherIndices}
        bucket="other"
        label="Other Sources"
        addLabel="Add other source"
        onChange={onChange}
        value={rows}
      />
      {showRestricted && (
        <FreeTextRows
          indices={restrictedIndices}
          bucket="restricted"
          label="Restricted Sources"
          addLabel="Add restricted source"
          onChange={onChange}
          value={rows}
          suggestions={restricted.suggestions}
          prefill={restricted.prefill}
        />
      )}
      {showGuides && (
        <>
          <div>
            <MarkableLabel label={GUIDE_LABEL} />
            <VocabRows
              indices={guideIndices.main}
              names={guideNames}
              showAvailability={false}
              onChange={onChange}
              value={rows}
            />
            <button
              type="button"
              className="text-xs text-brand hover:underline mt-1"
              onClick={() => onChange([...rows, addRow("main", "guide")])}
            >
              + Add guide source
            </button>
          </div>
          <FreeTextRows
            indices={guideIndices.other}
            bucket="other"
            kind="guide"
            label={`Other ${GUIDE_LABEL}`}
            addLabel="Add other guide"
            onChange={onChange}
            value={rows}
          />
          {showRestricted && (
            <FreeTextRows
              indices={guideIndices.restricted}
              bucket="restricted"
              kind="guide"
              label={`Restricted ${GUIDE_LABEL}`}
              addLabel="Add restricted guide"
              onChange={onChange}
              value={rows}
            />
          )}
        </>
      )}
    </div>
  );
}

/**
 * The names one prefill variant starts a new entry with, edited on /defaults
 * as restricted rows: every name the variant has is offered while typing,
 * and the prefill button adds whichever are missing. `value` is the list of
 * names; blank rows are kept while editing and ignored when resolved.
 */
export function RestrictedPrefillEditor({ label, value, onChange, names }) {
  const rows = (value || []).map((name) => addRow("restricted", "access", name));
  return (
    <FreeTextRows
      indices={rows.map((_, i) => i)}
      bucket="restricted"
      label={label}
      addLabel="Add prefilled source"
      onChange={(next) => onChange(next.map((row) => row.name))}
      value={rows}
      suggestions={names}
      prefill={names}
    />
  );
}
