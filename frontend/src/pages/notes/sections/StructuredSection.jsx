// Frontend: renders one `structured`-shaped section - the shape whose fields
// come from the registry rather than from this file.
//
// Every other component in this directory knows its own columns: TextLinks
// renders a body and some links because that is what `text_links` means. This
// one renders whatever `section.fields` says, so a guide section that grows a
// "region" is a registry edit and nothing here changes. That is the whole
// reason the shape exists - the game guide sections need a dozen different
// field sets, and a component apiece would be a dozen near-identical files.
//
// Where a value is stored is also the registry's business: a field naming a
// `column` reads and writes that column at the top level of the payload, and
// one naming none lives under `fields[key]`. `fromNote`, `toPayload` and
// `readValue` are the only places that know the difference.
//
// Two more things come from the registry rather than from this file:
//   - a `names` field (a list of free-text names, always under `fields`) gets
//     NamesInput, which suggests `nameSuggestions` - the page's cast; one
//     naming a `tag_category` suggests that category's values instead
//     (`optionValues`, fetched by NotesContext most-used first), and a value
//     typed that the category does not hold is created by the save;
//   - a section naming `group_by` reads as one group per name of that field
//     (groupedRows.js). The GROUPS are ordered - by the owner's stored order,
//     `groupOrder`, which a drag of a group header rewrites through
//     `onGroupOrderChange`. Rows are not moved inside a group, since one row
//     can sit in two; a toggle switches to the flat list, where they are;
//   - a section naming `groupable_by` (a `select` field) gets a toggle that
//     reads it one group per value. Nothing extra is stored for it: the
//     groups follow the rows' `sort_index`, so moving a group or a row within
//     one saves the whole section's row order through `onReorder`. On a
//     `hierarchical` section only a top-level row carries the value, so the
//     ROOTS are grouped, each drawn with its subtree, and a child's form does
//     not ask for one;
//   - a free-text `select` naming an `option_category` suggests that
//     category's values (`optionValues`, fetched by NotesContext) as it is
//     typed in. It stays free text;
//   - a `text` or `names` field naming `suggest_from` (a section key)
//     suggests the names of the owner's rows of that section instead -
//     `sectionTitles`, which NotesContext builds from the rows it already
//     holds, so a side quest's NPCs are offered from its 角色 Characters. It
//     stays free text too, and a `names` field suggests these rather than the
//     cast;
//   - a field naming `suggest_kind_from` suggests the types of that section's
//     rows (`sectionKinds`), its own section's for a group or a style. In a
//     list row, picking a name also fills the type that goes with it;
//   - a `nested_groups` section's group is a path, and its grouped view draws
//     groups inside groups (groupPaths.js);
//   - a `loadout` section's lists read as one build (Loadout.jsx), and its
//     form keeps a list with no rows to a button;
//   - a field naming `shown_when` ({field, value}) is drawn - in the form and
//     on the read view - only while that field of the same row holds that
//     value, a missing value reading as its default (`shownFor`). Display
//     only: a hidden field keeps what it stores. A `view_hidden` field is
//     left off the read view altogether; it only steers others. A field
//     naming `view_labels` ({value: label}) is read only while it holds one
//     of those values (blank reading as its default), as that label, at the
//     right end of the row's line (`flags`) - NG Reset reads "Resets on NG"
//     on a "yes" row and nothing otherwise.
// None of them names a section: any section declaring them gets them.
//
// One pair is named here: a section carrying both `amount_collected` and
// `amount_total` reads them as one "collected/total" value with no label
// (`AmountPair`), the viewer's own count editable in place before the slash.
//
// A field marked `personal` (an item's collected, an enemy's beaten, a stat's
// "Mine", a mod's status) is the VIEWER's own value, not the row's: the row is
// catalogue, the value lives in the viewer's note mark. So it is never part of
// the row's form or its catalogue save (`catalogueFields`), and is drawn on
// the read view as its own control instead (`PersonalValue`, or
// `PersonalRemark` under the bodies for a multi-line one), written
// through `onMark` by a viewer who may mark (`canMark`) - whether or not it
// may write the catalogue section. A section with a value a new cycle resets
// carries the NG reset button (`NgResetButton`). Both are provisional UI.
//
// A `mixed` section holds catalogue rows and the viewer's own personal rows
// (`note.personal`). Who may edit, move or add under each row is the
// provider's (NotesContext's rowAccessFor), handed in as `canEditRow`,
// `canMoveRow` and `canAddUnder`; each defaults to `canWrite`, which is what
// every other section means by them. A move sends the ids of the rows the
// viewer may move and no others, and steps over the rest (movedAmong); a
// group moves only when every row of the section is the viewer's to move,
// since a group move renumbers them all. A personal row carries a "Mine"
// chip. Provisional UI.
//
// And one field type points outside the notes: a `choice_node` field (a save's
// "At node") names a point in the owner game's choice graph. It is edited as a
// select of that game's points and read as the point's title, both drawn by
// components/game-choices/ChoiceNodeField. The game's id is the owner id the
// provider hands in, held in a context here so it does not have to be threaded
// through every form and row.
import { Fragment, createContext, useContext, useMemo, useRef, useState } from "react";

import {
  DragHandle,
  SortableItem,
  SortableList,
  arrayMove,
} from "../../../components/ui/Sortable";
import {
  ChoiceNodeName,
  ChoiceNodeSelect,
} from "../../../components/game-choices/ChoiceNodeField";
import SuggestInput from "../../../components/forms/SuggestInput";
import NamesInput from "./NamesInput";
import {
  groupNotes,
  groupRoots,
  groupedIds,
  movedGroupOrder,
  movedRow,
  movedTreeIds,
  namesOf,
  setGroups,
  treeIds,
} from "./groupedRows";

import { Button, eyebrowCls } from "../../../components/ui/primitives";
import {
  flatGroups,
  groupSize,
  groupTree,
  movedGroups,
  renamedPath,
} from "./groupPaths";
import Loadout, { isLoadoutList } from "./Loadout";
import {
  EmptyHint,
  GroupName,
  ItemActions,
  MineChip,
  SaveCancel,
  SectionCard,
  isPersonal,
  ShowAllToggle,
  VISIBLE_ENTRIES,
  brandTagCls,
  capEntries,
  DraftPopup,
  SUGGEST_ROWS,
  inputCls,
  rowCls,
  tagButtonCls,
  tagCls,
  useEntryCap,
} from "./ui";
import AutoGrowTextarea from "../../../components/ui/AutoGrowTextarea";
import { formatProgress, stepDown, stepUp } from "../../../lib/progressStep";
import { LinkPairPills, LinkPairsEditor } from "./LinkPairs";
import {
  hasLinkPair,
  pairsFromLinks,
  pairsIncomplete,
  pairsToLinks,
} from "./linkPairValues";

// The owner's id, for a `choice_node` field: the game whose points it offers.
const OwnerIdContext = createContext(null);
// The values of every suggestion category the page fetched, by category name,
// for a free-text select naming an `option_category`.
const OptionValuesContext = createContext({});
// {section key: [names]} - the owner's rows' titles per section, for a field
// naming `suggest_from`.
const SectionTitlesContext = createContext({});
// `{ own, kinds }`: this section's key, and {section key: kindSuggestions} for
// a field naming `suggest_kind_from`.
const SectionKindsContext = createContext({ own: null, kinds: {} });

const isBlank = (v) =>
  v == null ||
  (typeof v === "string" && !v.trim()) ||
  (Array.isArray(v) && !v.length);

// A field's starting form value. Links and lists start as an array so the
// editors below never have to special-case a first row; a scalar starts on
// the registry's `default` where it declares one, which is how a new
// collectible opens on "not collected" and a new enemy on "to beat".
// Fields whose form value is an array rather than a string.
const ARRAY_TYPES = new Set(["links", "list", "names"]);

const emptyValue = (field) =>
  ARRAY_TYPES.has(field.type) ? [] : field.default || "";

// The fields a row's form edits and its catalogue save sends: every field but
// a personal one, which is the viewer's own and written through its mark.
const catalogueFields = (section) => section.fields.filter((f) => !f.personal);

// Whether `field`'s shown_when holds, reading the steering field's value
// through `valueOf(key)`; blank reads as that field's default. A field with no
// rule is always shown.
const shownFor = (section, field, valueOf) => {
  const rule = field.shown_when;
  if (!rule) return true;
  const steer = section.fields.find((f) => f.key === rule.field);
  const raw = valueOf(rule.field);
  return (isBlank(raw) ? steer?.default ?? "" : raw) === rule.value;
};

// Every field, the personal ones too: the create form may ask for them.
const emptyDraft = (section) =>
  Object.fromEntries(section.fields.map((f) => [f.key, emptyValue(f)]));

// The personal values an edit form changed, as the mark to write beside the
// catalogue save: each drawn value that differs from what the row read, a
// blank one sent as null, which clears it. A value its shown_when hides is
// left as it is.
const editMarks = (section, val, note) => {
  const marks = {};
  for (const f of section.fields) {
    if (!f.personal || !shownFor(section, f, (key) => val[key])) continue;
    const out = String(val[f.key] ?? "").trim();
    const was = String(readValue(f, note) ?? "").trim();
    if (out !== was) marks[f.key] = out || null;
  }
  return marks;
};

// The section as a viewer who may mark but not write a row edits it: only
// the viewer's own fields.
const personalSection = (section) => ({
  ...section,
  fields: section.fields.filter((f) => f.personal),
});
const hasPersonalFields = (section) => section.fields.some((f) => f.personal);

// A catalogue save and the mark beside it, as one onUpdate. The mark is
// passed only when something personal changed.
const saveRow = (onUpdate, id, payload, marks) => {
  if (Object.keys(marks).length) onUpdate(id, payload, marks);
  else onUpdate(id, payload);
};

// The save of a viewer who may mark a row but not write it: the personal
// values the form changed, as one mark, and nothing when none changed.
const saveMarksOnly = (onMark, section, val, note) => {
  const marks = editMarks(section, val, note);
  if (Object.keys(marks).length) onMark(note.system_id, marks);
};

// The personal values a create form chose, as the mark to write once the row
// exists: the ones drawn, filled, and not merely their default - a mark
// holding the default says nothing a missing one does not.
const draftMarks = (section, val) => {
  const marks = {};
  for (const f of section.fields) {
    if (!f.personal || !shownFor(section, f, (key) => val[key])) continue;
    const out = String(val[f.key] ?? "").trim();
    if (out && out !== (f.default || "")) marks[f.key] = out;
  }
  return marks;
};

// One saved row as form state. A column-backed field comes from the column,
// everything else from the `fields` blob. `withPersonal` adds the viewer's own
// personal values, which a read puts where the field lives too.
const fromNote = (section, note, withPersonal = false) =>
  Object.fromEntries(
    (withPersonal ? section.fields : catalogueFields(section)).map((f) => {
      const raw = f.column ? note[f.column] : (note.fields || {})[f.key];
      if (f.type === "links") return [f.key, pairsFromLinks(raw)];
      if (ARRAY_TYPES.has(f.type)) return [f.key, raw || []];
      return [f.key, raw == null ? "" : String(raw)];
    }),
  );

// Form state as the API wants it: column fields at the top level, the rest
// under `fields`. Blank scalars are sent as null so the row stores a null
// column rather than an empty string, matching every other shape here.
const toPayload = (section, val) => {
  const payload = {};
  const fields = {};
  for (const f of catalogueFields(section)) {
    const raw = val[f.key];
    let out;
    if (f.type === "links") {
      out = pairsToLinks(raw);
      if (!out.length) out = null;
    } else if (f.type === "names") {
      // Deduplicated, blanks dropped: the server refuses a blank name.
      out = [...new Set(namesOf(raw))];
      if (!out.length) out = null;
    } else if (f.type === "list") {
      out = (raw || []).filter((row) =>
        f.item_fields.some((item) => !isBlank(row[item.key])),
      );
      if (!out.length) out = null;
    } else {
      out = (raw || "").trim() || null;
    }
    if (f.column) payload[f.column] = out;
    else if (out !== null) fields[f.key] = out;
  }
  // An all-column section (controls, skills, endings) sends no blob at all
  // rather than an empty object, so its rows read back with `fields` null.
  payload.fields = Object.keys(fields).length ? fields : null;
  return payload;
};

// The section as the form for one row sees it: without the field `omitKey`
// names, if any. A child row of a hierarchical `groupable_by` section is the
// case - only a top-level row carries a group, so its form does not ask.
const withoutField = (section, omitKey) =>
  omitKey
    ? { ...section, fields: section.fields.filter((f) => f.key !== omitKey) }
    : section;

// toPayload for a form that left `omitKey` out. A column-backed omitted field
// is sent as null, which clears a stray value rather than leaving it for the
// backend to refuse; a blob-backed one simply drops out of `fields`.
const payloadWithout = (section, val, omitKey) => {
  const payload = toPayload(withoutField(section, omitKey), val);
  const omitted = omitKey && section.fields.find((f) => f.key === omitKey);
  if (omitted?.column) payload[omitted.column] = null;
  return payload;
};

// The row has to say something, and may have to say specific things. Mirrors
// _validate_structured in app/schemas/note.py so Save is disabled rather than
// returning a 422 - including the rule that a DEFAULTED field cannot be what
// makes a row worth storing, or an untouched draft would save itself on the
// strength of a status nobody chose.
// A personal field never counts: it is not part of the row.
// A links field is blank until one of its links has a URL, and a title still
// waiting for its URL holds Save back rather than being dropped.
const fieldBlank = (field, value) =>
  field?.type === "links" ? !hasLinkPair(value) : isBlank(value);

const invalid = (section, val) => {
  const own = catalogueFields(section);
  if (own.some((f) => f.type === "links" && pairsIncomplete(val[f.key])))
    return true;
  const carrying = own.filter((f) => !f.default);
  if ((carrying.length ? carrying : own).every((f) => fieldBlank(f, val[f.key])))
    return true;
  if (own.some((f) => f.required && fieldBlank(f, val[f.key])))
    return true;
  return (section.require_any || []).some((group) =>
    group.every((key) =>
      fieldBlank(section.fields.find((f) => f.key === key), val[key]),
    ),
  );
};

// --- Editors --------------------------------------------------------------

// A repeatable row of sub-fields: a build's armour pieces, a team's members.
// Held in form state and saved with the row, so it has no ids and no
// endpoint of its own - it is one value of one field.
//
// Its rows are dragged into order like every other list, which needs an id
// per row that follows the row as it moves - an index would hand the dragged
// row's identity (and its focused handle) to whichever row lands in its place.
// So the editor keeps a key per row beside the value, moved, removed and added
// with it. The keys are the editor's own and are never saved.
let listRowSeq = 0;
const mintListKey = () => `list-row-${listRowSeq++}`;

// How a list row's inputs are laid out: `[grid, last cell]`. `inline` is the
// loadout's, one line per row on a desktop.
const listCells = (field, inline) => {
  if (inline && isLoadoutList(field)) {
    return [
      "grid-cols-[7rem_1fr] sm:grid-cols-[7rem_1fr_1.2fr]",
      "col-span-2 sm:col-span-1",
    ];
  }
  if (inline) return ["grid-cols-[1fr_4.5rem_4.5rem]", ""];
  return [field.item_fields.length > 1 ? "grid-cols-2" : "grid-cols-1", ""];
};

function ListEditor({ field, rows, onChange, inline = false }) {
  const list = rows?.length ? rows : [];
  const [keys, setKeys] = useState(() => list.map(mintListKey));
  // A value that changed length from outside (not through this editor) gets
  // keys for its new rows rather than a crash; the ones it kept stay put.
  const ids = list.map((_, i) => keys[i] ?? `list-row-extra-${i}`);
  const update = (nextRows, nextKeys) => {
    setKeys(nextKeys);
    onChange(nextRows);
  };
  const setRow = (i, patch) =>
    onChange(list.map((r, j) => (j === i ? { ...r, ...patch } : r)));
  const move = (from, to) =>
    update(arrayMove(list, from, to), arrayMove(ids, from, to));
  const blank = Object.fromEntries(field.item_fields.map((f) => [f.key, ""]));
  const { kinds } = useContext(SectionKindsContext);
  // A picked name brings the type its own row has. The patch repeats the name:
  // the pick's onChange was built from the same rows, and this one lands last.
  const pickFor = (i, item) => {
    const source = item.suggest_from;
    const typeField =
      source && field.item_fields.find((f) => f.suggest_kind_from === source);
    if (!typeField) return undefined;
    return (name) => {
      const kind = kinds[source]?.byTitle[name];
      if (kind) setRow(i, { [item.key]: name, [typeField.key]: kind });
    };
  };
  const cells = listCells(field, inline);

  return (
    <div className="space-y-1.5">
      <p className={eyebrowCls}>
        {field.label}
      </p>
      <SortableList ids={ids} onMove={move}>
        {list.map((row, i) => (
          <SortableItem key={ids[i]} id={ids[i]} className="flex gap-1 items-start">
            {list.length > 1 && (
              <DragHandle label={`${field.label} row ${i + 1}`} className="pt-1.5" />
            )}
            {/* A one-column list is a list of texts; half a row would clip it. */}
            <div
              className={`flex-1 min-w-0 grid gap-1 ${cells[0]}`}
            >
              {field.item_fields.map((item, j) => (
                <div
                  key={item.key}
                  className={`min-w-0 ${j === field.item_fields.length - 1 ? cells[1] : ""}`}
                >
                  <ScalarInput
                    field={item}
                    value={row[item.key] || ""}
                    onChange={(v) => setRow(i, { [item.key]: v })}
                    onPick={pickFor(i, item)}
                    ariaLabel={`${field.label} row ${i + 1} ${item.label}`}
                  />
                </div>
              ))}
            </div>
            <button
              type="button"
              onClick={() =>
                update(
                  list.filter((_, j) => j !== i),
                  ids.filter((_, j) => j !== i),
                )
              }
              aria-label={`Remove ${field.label} row`}
              title="Remove"
              className="text-text-faint hover:text-danger px-1 pt-1.5"
            >
              <i className="fas fa-times text-xs"></i>
            </button>
          </SortableItem>
        ))}
      </SortableList>
      <button
        type="button"
        onClick={() => update([...list, blank], [...ids, mintListKey()])}
        className="font-mono text-[11px] text-text-muted hover:text-brand transition"
      >
        + Add {field.label.toLowerCase()}
      </button>
    </div>
  );
}

// One text, textarea or select input. A select with no options is free text:
// the guide sections' type, group and tier are open vocabularies stored in
// the same columns a closed one would use.
// A closed list's options, plus the value a row holds that is on it no more.
const optionsWith = (options, value) =>
  isBlank(value) || options.includes(value) ? options : [...options, value];

function ScalarInput({ field, value, onChange, onPick, ariaLabel }) {
  const label = ariaLabel || field.label;
  const optionValues = useContext(OptionValuesContext);
  const sectionTitles = useContext(SectionTitlesContext);
  const { own, kinds } = useContext(SectionKindsContext);
  if (field.suggest_kind_from) {
    const from = kinds[field.suggest_kind_from];
    return (
      <SuggestInput
        value={value}
        onChange={onChange}
        options={(field.suggest_kind_from === own ? from?.own : from?.others) || []}
        visibleRows={SUGGEST_ROWS}
        aria-label={label}
        placeholder={field.placeholder || field.label}
        className={inputCls}
      />
    );
  }
  if (field.type === "text" && field.suggest_from) {
    return (
      <SuggestInput
        value={value}
        onChange={onChange}
        onPick={onPick}
        options={sectionTitles?.[field.suggest_from] || []}
        visibleRows={SUGGEST_ROWS}
        aria-label={label}
        placeholder={field.placeholder || field.label}
        className={inputCls}
      />
    );
  }
  if (field.type === "select" && !field.options.length && field.option_category) {
    return (
      <SuggestInput
        value={value}
        onChange={onChange}
        options={optionValues?.[field.option_category] || []}
        visibleRows={SUGGEST_ROWS}
        aria-label={label}
        placeholder={field.placeholder || field.label}
        className={inputCls}
      />
    );
  }
  if (field.type === "select" && field.options.length) {
    return (
      <select
        value={value}
        aria-label={label}
        onChange={(e) => onChange(e.target.value)}
        className={inputCls}
      >
        <option value="">{field.label}…</option>
        {optionsWith(field.options, value).map((o) => (
          <option key={o} value={o}>
            {o}
          </option>
        ))}
      </select>
    );
  }
  if (field.type === "textarea") {
    return (
      <AutoGrowTextarea
        value={value}
        aria-label={label}
        onChange={(e) => onChange(e.target.value)}
        placeholder={field.placeholder || field.label}
        className={inputCls}
      />
    );
  }
  return (
    <input
      value={value}
      aria-label={label}
      onChange={(e) => onChange(e.target.value)}
      placeholder={field.placeholder || field.label}
      className={inputCls}
    />
  );
}

function ChoiceNodeInput({ field, value, onChange }) {
  const ownerId = useContext(OwnerIdContext);
  return (
    <ChoiceNodeSelect
      field={field}
      gameId={ownerId}
      value={value}
      onChange={onChange}
      className={inputCls}
    />
  );
}

// `withPersonal` adds the viewer's own personal values, for a viewer who may
// mark: the form then holds everything the row shows. A create form writes
// them as a mark once the row exists (`draftMarks`); an edit form writes the
// ones it changed beside the catalogue save (`editMarks`). The saved row's
// inline controls set them too, without opening the form.
function StructuredForm({ section, val, setVal, nameSuggestions, withPersonal = false }) {
  const sectionTitles = useContext(SectionTitlesContext);
  const optionValues = useContext(OptionValuesContext);
  const shown = (withPersonal ? section.fields : catalogueFields(section)).filter(
    (f) => shownFor(section, f, (key) => val[key]),
  );
  // A loadout's lists with no rows are one line of buttons, where the last of
  // its lists would be, rather than an empty heading each.
  const lists = shown.filter((f) => f.type === "list");
  const unused = section.loadout ? lists.filter((f) => !val[f.key]?.length) : [];
  const unusedButtons = unused.length > 0 && (
    <div key="unused-lists" className="flex flex-wrap gap-1.5">
      {unused.map((f) => (
        <button
          key={f.key}
          type="button"
          onClick={() =>
            setVal({
              ...val,
              [f.key]: [Object.fromEntries(f.item_fields.map((i) => [i.key, ""]))],
            })
          }
          className={`${tagButtonCls} cursor-pointer`}
        >
          {`+ ${f.label}`}
        </button>
      ))}
    </div>
  );
  return (
    <div className="space-y-2">
      {shown.map((field) => {
        const set = (v) => setVal({ ...val, [field.key]: v });
        if (field.type === "names") {
          return (
            <NamesInput
              key={field.key}
              label={field.label}
              value={val[field.key] || []}
              onChange={set}
              suggestions={
                field.tag_category
                  ? optionValues?.[field.tag_category] || []
                  : field.suggest_from
                    ? sectionTitles?.[field.suggest_from] || []
                    : nameSuggestions
              }
            />
          );
        }
        if (field.type === "links") {
          return (
            <LinkPairsEditor key={field.key} pairs={val[field.key]} onChange={set} />
          );
        }
        if (field.type === "choice_node") {
          return (
            <ChoiceNodeInput
              key={field.key}
              field={field}
              value={val[field.key]}
              onChange={set}
            />
          );
        }
        if (field.type === "list") {
          const last = field === lists.at(-1);
          return (
            <Fragment key={field.key}>
              {!unused.includes(field) && (
                <ListEditor
                  field={field}
                  rows={val[field.key]}
                  onChange={set}
                  inline={Boolean(section.loadout)}
                />
              )}
              {last && unusedButtons}
            </Fragment>
          );
        }
        const input = (
          <ScalarInput
            key={field.key}
            field={field}
            value={val[field.key]}
            onChange={set}
          />
        );
        if (!labelledInForm(field)) return input;
        return (
          <div key={field.key} className="flex items-center gap-3">
            <span data-form-label className="w-32 shrink-0 text-sm text-text-muted">
              {field.label}
            </span>
            <div className="min-w-0 flex-1">{input}</div>
          </div>
        );
      })}
    </div>
  );
}

// The form fields whose name is written beside the input: a closed select,
// whose chosen value ("yes", "no") does not say what it answers, and the two
// amounts, whose numbers do not either. Every other input carries its name as
// its placeholder.
const labelledInForm = (field) =>
  (field.type === "select" && field.options.length > 0) ||
  field.key === AMOUNT_COLLECTED ||
  field.key === AMOUNT_TOTAL;

// --- Read view ------------------------------------------------------------

// Where a field's saved value lives: its column, or the `fields` blob.
const readValue = (field, note) =>
  field.column ? note[field.column] : (note.fields || {})[field.key];

// The value that names the row, rendered as its heading so a list of enemies
// reads as names rather than as a wall of tags.
//
// The `title` column is what a name is stored in by convention, so it wins
// outright - `enemies` declares region BEFORE name (the form asks in that
// order), and taking the first filled text field would head every row with
// its region.
function rowHeading(section, note) {
  const field =
    section.fields.find(
      (f) => f.column === "title" && !isBlank(readValue(f, note)),
    ) ||
    section.fields.find((f) => f.type === "text" && !isBlank(readValue(f, note)));
  return field ? { field, value: readValue(field, note) } : null;
}

// A saved nested list, as a compact table. Column headings come from the
// field spec, so a list gains a column the same way a section gains a field.
function ListView({ field, rows }) {
  const used = field.item_fields.filter((item) =>
    rows.some((r) => !isBlank(r[item.key])),
  );
  if (!used.length) return null;
  return (
    <div className="mt-1">
      <p className="font-mono text-[10px] text-text-faint mb-0.5">
        {field.label}
      </p>
      <table className="w-full text-xs">
        <thead>
          <tr className="text-text-faint">
            {used.map((item) => (
              <th
                key={item.key}
                className="text-left font-mono text-[10px] font-normal pb-0.5"
              >
                {item.label}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, i) => (
            <tr key={i} className="border-t border-border">
              {used.map((item) => (
                <td key={item.key} className="py-0.5 pr-2 align-top text-text">
                  {row[item.key] || "—"}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

// The one field a reader edits without opening the row: a stat's own value,
// which changes while playing rather than while writing the guide. Saves on
// blur, like the book units' own remark field, and steps with − and +.
function QuickEdit({ field, note, canWrite, onUpdate }) {
  const save = (out) =>
    onUpdate(
      note.system_id,
      field.column
        ? { [field.column]: out }
        : { fields: { ...(note.fields || {}), [field.key]: out } },
    );
  return <QuickValue field={field} value={readValue(field, note)} editable={canWrite} onSave={save} />;
}

// A `quick_edit` value, whoever owns it: stepped where it may be edited, a
// labelled tag where it may not.
function QuickValue({ field, value, editable, onSave }) {
  if (!editable) return <InlineText field={field} value={value} editable={false} />;
  return <SteppedText field={field} value={value} label={field.label} onSave={onSave} />;
}

// A short free-text value edited in place and saved on blur, or read as a
// labelled tag. `onSave` gets the trimmed value, null for blank, and is not
// called when nothing changed. `bare` draws the input alone, for a value whose
// neighbours already say what it is (SteppedText).
function InlineText({ field, value, editable, onSave, bare = false }) {
  if (!editable) {
    return isBlank(value) ? null : (
      <span className={brandTagCls}>
        {field.label} {value}
      </span>
    );
  }
  const save = (next) => {
    if (String(next) === String(value ?? "")) return;
    onSave(next.trim() || null);
  };
  const input = (
    <input
      key={String(value ?? "")}
      defaultValue={value ?? ""}
      aria-label={field.label}
      onBlur={(e) => save(e.target.value)}
      className="w-16 border border-border-strong bg-surface text-text px-1.5 py-0.5 text-xs font-mono tabular-nums focus:outline-none focus:ring-2 focus:ring-brand"
    />
  );
  if (bare) return input;
  return (
    <label className="inline-flex items-center gap-1">
      <span className={eyebrowCls}>
        {field.label}
      </span>
      {input}
    </label>
  );
}

const stepCls =
  "border border-border-strong px-1 text-[9px] leading-[14px] text-text-muted hover:text-brand hover:border-brand disabled:opacity-40 disabled:pointer-events-none";

// A free-text value edited in place with − and + around it. They step only a
// number (or a blank, read as 0), by the tracker's rule: to the next integer,
// not below 0 and not past `max` when that is a number. `label` names the
// value and `suffix` follows it.
//
// Writes go one at a time, and a step made while one is on its way counts
// from the value being written rather than the saved one, so quick taps, or a
// tap straight after typing, lose nothing.
function SteppedText({ field, value, max, label, suffix, onSave, ...rest }) {
  const queue = useRef(Promise.resolve());
  const unsaved = useRef(null);
  const save = (out) => {
    const write = { out };
    unsaved.current = write;
    queue.current = queue.current
      .then(() => onSave(out))
      .finally(() => {
        if (unsaved.current === write) unsaved.current = null;
      });
  };
  const isNumeric = (v) => isBlank(v) || Number.isFinite(Number(v));
  const numeric = isNumeric(value);
  const step = (move) => {
    const from = unsaved.current ? unsaved.current.out : value;
    if (isNumeric(from)) save(String(formatProgress(move(from || 0, max))));
  };
  return (
    <span
      {...rest}
      className="inline-flex items-center gap-1 font-mono text-xs tabular-nums text-text-muted"
    >
      {label && <span className={eyebrowCls}>{label}</span>}
      <button
        type="button"
        aria-label={`${field.label}: one less`}
        disabled={!numeric || Number(value || 0) <= 0}
        onClick={() => step(stepDown)}
        className={stepCls}
      >
        <i className="fas fa-minus"></i>
      </button>
      <InlineText field={field} value={value} editable bare onSave={save} />
      {suffix}
      <button
        type="button"
        aria-label={`${field.label}: one more`}
        disabled={!numeric}
        onClick={() => step(stepUp)}
        className={stepCls}
      >
        <i className="fas fa-plus"></i>
      </button>
    </span>
  );
}

// The amount pair (see the top of this file): a row's count read as
// "collected/total", unlabelled. A viewer who may mark edits the collected
// half in place (SteppedText) through `onMark`; anyone else reads it. A
// blank half reads "–", and a row with neither half draws nothing for a
// reader.
const AMOUNT_COLLECTED = "amount_collected";
const AMOUNT_TOTAL = "amount_total";
const blankAs = (v) => (isBlank(v) ? "–" : v);

function AmountPair({ collected, total, note, canMark, onMark }) {
  const have = readValue(collected, note);
  const of = readValue(total, note);
  if (!canMark) {
    if (isBlank(have) && isBlank(of)) return null;
    return (
      <span data-amount className={`${tagCls} tabular-nums`}>
        {blankAs(have)}/{blankAs(of)}
      </span>
    );
  }
  return (
    <SteppedText
      data-amount
      field={collected}
      value={have}
      max={of}
      suffix={<span>/{blankAs(of)}</span>}
      onSave={(out) => onMark(note.system_id, { [collected.key]: out })}
    />
  );
}

// The personal values the read view draws as a button on some of their states:
// `flips` is {state: what a click makes it}. A collect status and an enemy's
// flip both ways; a quest's and an ending's only forward. A state `flips` does
// not name is a plain tag, changed in the edit form. `done` is the states drawn
// in brand ink; `unread` is one the read view draws nothing for.
const STATUS_TOGGLES = [
  {
    flips: { "not collected": "collected", collected: "not collected" },
    done: ["collected", "enough collected", "fully collected"],
    unread: "inapplicable",
    matches: (f) => f.key === "collected",
  },
  {
    flips: { "to beat": "beaten", beaten: "to beat" },
    done: ["beaten", "cheesed"],
    matches: (f) => f.key === "beaten",
  },
  {
    flips: { "to do": "in progress", "in progress": "done" },
    done: ["done"],
    matches: (f) => f.key === "done",
  },
  {
    flips: { "not yet": "reached" },
    done: ["reached"],
    matches: (f) => f.key === "completion",
  },
];

/** The toggle a field is, or null. */
const toggleOf = (field) => STATUS_TOGGLES.find((t) => t.matches(field)) || null;

const markSelectCls =
  "border border-border-strong bg-surface text-text px-1.5 py-0.5 font-mono text-[11px] focus:outline-none focus:ring-2 focus:ring-brand";

// One personal value on a saved row - the viewer's own, read from the row
// (the server puts the viewer's mark, or the default, where the field lives).
// A viewer who may mark edits it in place: a closed select changes on pick,
// free text saves on blur (a `quick_edit` one steps too), and each writes only
// this key through `onMark`.
// Anyone else reads it: a select's value as a tag, free text with its label.
// Provisional UI.
function PersonalValue({ field, note, canMark, onMark }) {
  const value = readValue(field, note);
  const mark = (out) => onMark(note.system_id, { [field.key]: out });
  // A status of STATUS_TOGGLES is a button on the states it flips from; any
  // other state ("fully collected", "cheesed", "skip") reads as a tag and is
  // changed in the edit form.
  const toggle = toggleOf(field);
  if (toggle) {
    if (isBlank(value) || value === toggle.unread) return null;
    const flip = toggle.flips[value];
    const done = toggle.done.includes(value);
    if (!canMark || !flip) {
      return <span className={done ? brandTagCls : tagCls}>{value}</span>;
    }
    return (
      <button
        type="button"
        // Only a status that flips back is a toggle to a screen reader.
        aria-pressed={toggle.flips[flip] === value ? done : undefined}
        aria-label={`${field.label}: ${value}`}
        title={`Mark ${flip}`}
        onClick={() => mark(flip)}
        className={
          done
            ? `${brandTagCls} hover:opacity-80`
            : tagButtonCls
        }
      >
        {value}
      </button>
    );
  }
  if (field.type === "select" && field.options.length) {
    if (!canMark) {
      return isBlank(value) ? null : (
        <span className={tagCls}>
          {field.view_named ? `${field.label} ${value}` : value}
        </span>
      );
    }
    const select = (
      <select
        value={value ?? ""}
        aria-label={field.label}
        onChange={(e) => mark(e.target.value || null)}
        className={markSelectCls}
      >
        <option value="">{field.label}…</option>
        {optionsWith(field.options, value).map((o) => (
          <option key={o} value={o}>
            {o}
          </option>
        ))}
      </select>
    );
    return field.view_named ? (
      <span className="inline-flex items-center gap-1">
        <span className={eyebrowCls}>{field.label}</span>
        {select}
      </span>
    ) : (
      select
    );
  }
  const Inline = field.quick_edit ? QuickValue : InlineText;
  return <Inline field={field} value={value} editable={canMark} onSave={mark} />;
}

// A multi-line personal value on a saved row (an enemy's My Remark), read
// under its label with its line breaks, and only when it holds something. It
// is written in the row's edit form, never in place.
function PersonalRemark({ field, note }) {
  const value = readValue(field, note);
  if (isBlank(value)) return null;
  return (
    <div className="space-y-0.5">
      <span className={eyebrowCls}>{field.label}</span>
      <p className="text-sm text-text whitespace-pre-wrap">{value}</p>
    </div>
  );
}

// Whether a new cycle of a game clears one of this section's personal values
// (POST /api/notes/ng-reset): the registry's `ng_resets`, served per field. A
// section that does gets the NG reset button.
const resetsOnNewCycle = (section) =>
  section.fields.some((f) => f.personal && f.ng_resets);

// "NG reset", confirmed in place rather than in a browser dialog. The reset
// covers the whole owner - every item section and the enemies - not just this
// card, and clears only the viewer's own values. Provisional UI.
function NgResetButton({ onNgReset }) {
  const [confirming, setConfirming] = useState(false);
  if (!confirming) {
    return (
      <Button type="button" size="sm" onClick={() => setConfirming(true)}>
        NG reset
      </Button>
    );
  }
  return (
    <span className="inline-flex items-center gap-2">
      <span className="font-mono text-[10px] text-text-muted">
        Clear my collected and beaten for this game?
      </span>
      <Button
        type="button"
        kind="danger"
        size="sm"
        onClick={() => {
          setConfirming(false);
          onNgReset();
        }}
      >
        Reset
      </Button>
      <Button type="button" size="sm" onClick={() => setConfirming(false)}>
        Cancel
      </Button>
    </span>
  );
}

// What to call a row in a control's accessible name. The heading where there
// is one, so nine nested Add buttons do not all read "Add entry under entry".
function rowLabel(section, note) {
  return rowHeading(section, note)?.value || "entry";
}


// A `names` field on a saved row, as tags. In a grouped section the group's
// own name is left out of its rows - the header already says it - so what is
// left reads as "with whom".
function NamesView({ field, note, omit }) {
  const names = namesOf(readValue(field, note)).filter((n) => n !== omit);
  if (!names.length) return null;
  return (
    <span className="inline-flex flex-wrap items-center gap-1">
      <span className={eyebrowCls}>
        {field.label}
      </span>
      {names.map((name) => (
        <span key={name} className={`${tagCls} normal-case tracking-normal`}>
          {name}
        </span>
      ))}
    </span>
  );
}

// `groupedBy` is the key of the field the row is drawn grouped by, if any: its
// value is the group header, so the row does not repeat it. `canWrite` is
// whether the viewer may write THIS row, which is all a quick edit asks.
function StructuredRow({
  section,
  note,
  canWrite,
  onUpdate,
  canMark = false,
  onMark,
  groupName,
  groupedBy,
}) {
  const heading = rowHeading(section, note);
  const headingKey = heading?.field.key;
  // The fields this row draws at all: its shown_when rules, read off the row.
  const fieldOf = (key) => section.fields.find((f) => f.key === key);
  const onRow = (f) =>
    !f.view_hidden &&
    shownFor(section, f, (key) => {
      const steer = fieldOf(key);
      return steer ? readValue(steer, note) : null;
    });
  const namesFields = section.fields.filter((f) => f.type === "names");
  const amountCollected = fieldOf(AMOUNT_COLLECTED);
  const amountTotal = fieldOf(AMOUNT_TOTAL);
  const amountPair = Boolean(
    amountCollected && amountTotal && onRow(amountCollected) && onRow(amountTotal),
  );
  const inPair = (f) => f.key === AMOUNT_COLLECTED || f.key === AMOUNT_TOTAL;

  // Short scalars become tags, the bodies become paragraphs, and the lists
  // and links render themselves. The heading is drawn once and skipped here.
  const tags = section.fields.filter(
    (f) =>
      f.key !== headingKey &&
      f.key !== groupedBy &&
      !f.quick_edit &&
      !f.personal &&
      !inPair(f) &&
      !f.view_labels &&
      onRow(f) &&
      (f.type === "text" || f.type === "select") &&
      !isBlank(readValue(f, note)),
  );
  const bodies = section.fields.filter(
    (f) => f.type === "textarea" && !f.personal && !isBlank(readValue(f, note)),
  );
  const quick = section.fields.filter((f) => f.quick_edit && !f.personal);
  const personal = section.fields.filter(
    (f) => f.personal && f.type !== "textarea" && !inPair(f) && onRow(f),
  );
  // A multi-line personal value is drawn under the bodies, not in the line.
  const remarks = section.fields.filter(
    (f) => f.personal && f.type === "textarea" && onRow(f),
  );
  // The relabelled exceptions, drawn last and pushed to the line's end.
  const flags = section.fields
    .filter((f) => f.view_labels && !f.personal && onRow(f))
    .map((f) => {
      const raw = readValue(f, note);
      const label = f.view_labels[isBlank(raw) ? f.default ?? "" : raw];
      return label ? { key: f.key, label } : null;
    })
    .filter(Boolean);
  const choiceNodes = section.fields.filter(
    (f) => f.type === "choice_node" && !isBlank(readValue(f, note)),
  );
  const lists = section.fields
    .filter((f) => f.type === "list" && (readValue(f, note) || []).length)
    .map((field) => ({ field, rows: readValue(field, note) }));
  const ownerId = useContext(OwnerIdContext);

  return (
    <div className="flex-1 min-w-0 space-y-1">
      {/* Booleans, not lengths: `0 && ...` renders the 0. */}
      {(heading ||
        note.personal ||
        tags.length > 0 ||
        quick.length > 0 ||
        personal.length > 0 ||
        amountPair ||
        flags.length > 0 ||
        choiceNodes.length > 0) && (
        <div className="flex flex-wrap items-center gap-1.5">
          {heading && (
            <span className="text-sm text-text font-medium">
              {heading.value}
            </span>
          )}
          {note.personal && <MineChip />}
          {tags.map((f) => (
            <span key={f.key} className={f.view_accent ? brandTagCls : tagCls}>
              {f.view_named ? `${f.label} ${readValue(f, note)}` : readValue(f, note)}
            </span>
          ))}
          {quick.map((f) => (
            <QuickEdit
              key={f.key}
              field={f}
              note={note}
              canWrite={canWrite}
              onUpdate={onUpdate}
            />
          ))}
          {personal.map((f) => (
            <PersonalValue
              key={f.key}
              field={f}
              note={note}
              canMark={canMark}
              onMark={onMark}
            />
          ))}
          {amountPair && (
            <AmountPair
              collected={amountCollected}
              total={amountTotal}
              note={note}
              canMark={canMark}
              onMark={onMark}
            />
          )}
          {choiceNodes.map((f) => (
            <ChoiceNodeName
              key={f.key}
              field={f}
              gameId={ownerId}
              value={readValue(f, note)}
              tagCls={tagCls}
            />
          ))}
          {flags.map((flag) => (
            <span key={flag.key} data-flag className={`${tagCls} ml-auto`}>
              {flag.label}
            </span>
          ))}
        </div>
      )}
      {namesFields.length > 0 && (
        <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
          {namesFields.map((f) => (
            <NamesView
              key={f.key}
              field={f}
              note={note}
              omit={f.key === groupedBy ? groupName : undefined}
            />
          ))}
        </div>
      )}
      {bodies.map((f) => (
        <div key={f.key} className="space-y-0.5">
          {f.view_named && <span className={eyebrowCls}>{f.label}</span>}
          <p className="text-sm text-text whitespace-pre-wrap">{readValue(f, note)}</p>
        </div>
      ))}
      {remarks.map((f) => (
        <PersonalRemark key={f.key} field={f} note={note} />
      ))}
      {section.loadout && lists.length > 0 ? (
        <Loadout lists={lists} />
      ) : (
        lists.map(({ field, rows }) => (
          <ListView key={field.key} field={field} rows={rows} />
        ))
      )}
      <div className="flex flex-wrap gap-1">
        {section.fields
          .filter((f) => f.type === "links")
          .map((f) => (
            <LinkPairPills key={f.key} links={readValue(f, note)} bare />
          ))}
      </div>
    </div>
  );
}

// --- The tree -------------------------------------------------------------

// Rows arrive flat, each carrying the id of the row it sits under, so the
// page builds the shape. A flat section takes the same path with every row a
// root, which is why there is one renderer rather than two.
//
// A row whose parent_id names something not in this list is treated as a
// root. That should not happen - the router refuses a parent from another
// owner or section, and a delete cascades - but dropping such a row would
// hide it with nothing to say so, and showing it at the top level is the
// failure a reader can actually see and fix.
function buildTree(notes, hierarchical) {
  if (!hierarchical) return notes.map((note) => ({ note, children: [] }));

  const nodes = new Map(
    notes.map((note) => [note.system_id, { note, children: [] }]),
  );
  const roots = [];
  for (const note of notes) {
    const node = nodes.get(note.system_id);
    const parent = note.parent_id ? nodes.get(note.parent_id) : null;
    (parent ? parent.children : roots).push(node);
  }
  return roots;
}

// --- Grouped read view ----------------------------------------------------

// One group of a grouped view: its header - a drag handle when `movable`, the
// name (or `noName` for the trailing nameless group), the row count - and its
// rows indented under it. A named group is a sortable item, movable or not:
// the handle is what makes it draggable, and only a movable group draws one.
// Given `onRename`, a named group's name is renamable in place (GroupName).
// The caller sets the `key`.
// `id` is what the sortable list knows it by, where the name alone is not
// unique (a nested group's is its path).
function GroupBlock({ id, name, noName, count, movable, onRename, eyebrow, children }) {
  const body = (
    <>
      <div data-testid="group-header" className="flex items-center gap-2 mb-1.5">
        {movable && <DragHandle label={`group ${name}`} />}
        {eyebrow && <span className={eyebrowCls}>{eyebrow}</span>}
        {name !== null ? (
          <GroupName
            name={name}
            onRename={onRename}
            inputClassName="max-w-xs py-0.5"
          >
            <h5 className="text-sm font-medium text-text">{name}</h5>
          </GroupName>
        ) : (
          <h5 className="text-sm font-medium text-text">
            <span className="text-text-faint">{noName}</span>
          </h5>
        )}
        <span className="font-mono text-[10px] text-text-faint tabular-nums">
          {count}
        </span>
        <span className="flex-1 border-t border-dotted border-border-strong/60" />
      </div>
      <div className="ml-3 pl-3 border-l border-border space-y-2">{children}</div>
    </>
  );
  const sectionProps = {
    "aria-label": name ?? noName,
    className: "border-t border-border pt-2 first:border-t-0 first:pt-0",
  };
  return name !== null ? (
    <SortableItem id={id ?? name} as="section" {...sectionProps}>
      {body}
    </SortableItem>
  ) : (
    <section {...sectionProps}>{body}</section>
  );
}

// The rows of a `group_by` section, one group per name (groupedRows.js).
//
// A group is what moves: dragged by the handle on its header (or stepped with
// the arrow keys on it), it saves the whole new order through
// `onGroupOrderChange`. The rows inside a group have no handle - their order
// is sort_index, and it does not matter. A row filed under two names is drawn
// under both, and editing it opens the form only where the edit was started.
//
// While a group order is being saved every group handle is disabled: the next
// move would be built from the order still in flight. The new order shows at
// once (`pending`), and a save that fails drops it again.
//
// The entry cap applies twice: each group shows its first VISIBLE_ENTRIES
// rows and folds the rest behind its own toggle, and the section shows its
// first VISIBLE_ENTRIES groups and folds the rest behind "Show all groups".
// A group holding the row being edited stays on screen, and the sortable list
// holds every group, folded or not, so the last group shown can be moved down
// past the fold - which unfolds the groups, or it would vanish.
//
// Grouped by a `select` field instead (`groupBy` is `section.groupable_by`),
// a row is in exactly one group and `onRowsReorder` is given: then the rows
// get handles too, a row moves only within its own group, and a group move
// and a row move both save the section's whole row order in grouped order -
// which is what the groups' order is. `busy` is that save being in flight.
//
// `canEditRow` and `canMoveRow` are the section's per-row rules (see the top
// of this file): a row takes a handle only when the viewer may move it, the
// rows a move steps over keep their places, and a group moves only when
// every row is movable.
//
// `onRenameGroup(from, to)` renames a named group; a group offers it when any
// of its rows is the viewer's to edit, since the server renames exactly
// those rows.
//
// Given `presetGroups` (setGroups' `{ id, name, by, notes }`), those are the
// groups, in that order: the 套裝 Set reading. Nothing moves and nothing is
// renamed there - rows and groups are moved in the type and flat views - and
// each row leaves out only the field its own group's header names. A set
// group's header carries the set field's label.
function GroupedRows({
  section,
  notes,
  canWrite,
  canEditRow = () => canWrite,
  canMoveRow = () => canWrite,
  groupBy = section.group_by,
  groupOrder,
  onGroupOrderChange,
  onRowsReorder,
  onRenameGroup,
  busy = false,
  onUpdate,
  onDelete,
  canMark,
  onMark,
  nameSuggestions,
  presetGroups = null,
  presetNoName,
}) {
  const [editKey, setEditKey] = useState(null);
  const [editVal, setEditVal] = useState({});
  // The order just saved, until the owner comes back with it. Keyed on the
  // order it was saved over, so a fresh `groupOrder` from the page wins
  // without an effect having to reset anything.
  const [pending, setPending] = useState(null);
  const [savingOrder, setSavingOrder] = useState(false);
  // The groups unfolded past the cap, by name (the nameless group by a key no
  // name can take, since a name is trimmed text and never empty).
  const [unfolded, setUnfolded] = useState(() => new Set());
  // Whether the groups themselves are unfolded past the first
  // VISIBLE_ENTRIES (see `shownGroups`).
  const [groupsExpanded, setGroupsExpanded] = useState(false);
  const order =
    pending && pending.base === groupOrder ? pending.order : groupOrder || [];

  const groupField = section.fields.find((f) => f.key === groupBy);
  const column = groupField?.type === "select" ? groupField.column : null;
  const preset = Boolean(presetGroups);
  const groups = presetGroups || groupNotes(notes, groupBy, order, column);
  // What tells one group from another in keys: a preset group's `id` (a type
  // and a set may share a name), else the name, "" for the nameless group.
  const gidOf = (g) => g.id ?? g.name ?? "";
  // The named groups come first and the nameless one, if any, last - so a
  // named group's index here is its index in `groups` too.
  const named = groups.filter((g) => g.name !== null);
  const unnamed = groups.filter((g) => g.name === null);
  // The groups drawn: the first VISIBLE_ENTRIES, the nameless one counting
  // last, plus any group holding the row being edited - the rest fold behind
  // "Show all groups". The sortable list still holds every named group, so
  // the last group shown can be moved down past the fold, which unfolds it.
  const shown = new Set(
    capEntries(groups, groupsExpanded, (g) =>
      Boolean(editKey?.startsWith(`${gidOf(g)}|`)),
    ),
  );
  const saveOrder = preset ? null : onRowsReorder || onGroupOrderChange;
  const canMove =
    canWrite && Boolean(saveOrder) && named.length > 1 && notes.every(canMoveRow);
  const locked = busy || savingOrder;
  const noName =
    presetNoName || `No ${(groupField?.label || "name").toLowerCase()}`;

  const unfold = (foldKey) =>
    setUnfolded((prev) => new Set(prev).add(foldKey));

  const move = (from, to) => {
    if (from === to) return;
    if (to >= VISIBLE_ENTRIES) setGroupsExpanded(true);
    const next = movedGroupOrder(groups, from, to);
    if (onRowsReorder) {
      const byName = new Map(groups.map((g) => [g.name, g]));
      onRowsReorder(groupedIds([...next.map((n) => byName.get(n)), ...unnamed]));
      return;
    }
    setPending({ base: groupOrder, order: next });
    // An owner whose save is asynchronous returns its promise, and the
    // handles stay frozen until it settles. The owner reports its own
    // failure; here a failure only means the order shown goes back to the
    // owner's.
    const saving = onGroupOrderChange(next);
    if (typeof saving?.then !== "function") return;
    setSavingOrder(true);
    saving
      .catch(() => setPending(null))
      .finally(() => setSavingOrder(false));
  };

  const moveRow = (gi, from, to) => {
    // A row moved past its group's cap would fold out of sight.
    if (to >= VISIBLE_ENTRIES) unfold(groups[gi].name ?? "");
    onRowsReorder(groupedIds(movedRow(groups, gi, from, to, canMoveRow)));
  };

  const renderGroup = (group, gi) => {
    const movable = canMove && group.name !== null;
    const foldKey = gidOf(group);
    const expanded = unfolded.has(foldKey);
    const rows = capEntries(
      group.notes,
      expanded,
      (n) => editKey === `${foldKey}|${n.system_id}`,
    );
    const toggleFold = () =>
      setUnfolded((prev) => {
        const next = new Set(prev);
        if (!next.delete(foldKey)) next.add(foldKey);
        return next;
      });
    const movableIds = group.notes.filter(canMoveRow).map((n) => n.system_id);
    const rowsMove = !preset && Boolean(onRowsReorder) && movableIds.length > 1;

    const renderRow = (n) => {
      const key = `${foldKey}|${n.system_id}`;
      const sortable = rowsMove && canMoveRow(n);
      const Row = sortable ? SortableItem : "div";
      const rowProps = sortable ? { id: n.system_id } : {};
      if (editKey === key) {
        return (
          <Row key={key} {...rowProps}>
            <StructuredForm
              section={canEditRow(n) ? section : personalSection(section)}
              val={editVal}
              setVal={setEditVal}
              nameSuggestions={nameSuggestions}
              withPersonal={canMark}
            />
            <SaveCancel
              onSave={() => {
                if (!canEditRow(n)) {
                  saveMarksOnly(onMark, section, editVal, n);
                  setEditKey(null);
                  return;
                }
                if (invalid(section, editVal)) return;
                saveRow(
                  onUpdate,
                  n.system_id,
                  toPayload(section, editVal),
                  canMark ? editMarks(section, editVal, n) : {},
                );
                setEditKey(null);
              }}
              onCancel={() => setEditKey(null)}
            />
          </Row>
        );
      }
      return (
        <Row key={key} {...rowProps} className="flex gap-2 items-start">
          {sortable && <DragHandle label={rowLabel(section, n)} className="pt-1" />}
          <StructuredRow
            section={section}
            note={n}
            canWrite={canEditRow(n)}
            onUpdate={onUpdate}
            canMark={canMark}
            onMark={onMark}
            groupName={group.name}
            groupedBy={preset ? group.by : groupBy}
          />
          <ItemActions
            canEdit={canEditRow(n) || (canMark && hasPersonalFields(section))}
            canDelete={canEditRow(n)}
            onEdit={() => {
              setEditKey(key);
              setEditVal(fromNote(section, n, canMark));
            }}
            onDelete={() => onDelete(n.system_id)}
          />
        </Row>
      );
    };

    const setField =
      preset && group.by && group.by !== groupBy
        ? section.fields.find((f) => f.key === group.by)
        : null;
    return (
      <GroupBlock
        key={preset ? group.id : group.name ?? "__unnamed__"}
        name={group.name}
        noName={noName}
        count={group.notes.length}
        movable={movable}
        eyebrow={setField?.label}
        onRename={
          !preset &&
          onRenameGroup &&
          group.name !== null &&
          group.notes.some(canEditRow)
            ? (to) => onRenameGroup(group.name, to)
            : undefined
        }
      >
        {rowsMove ? (
          // Every row of the group is in the list, folded or not, so a
          // row's place is its place in the whole group and the last row
          // shown can still be moved down past the fold.
          <SortableList
            ids={movableIds}
            onMove={(from, to) => moveRow(gi, from, to)}
            disabled={locked}
          >
            {rows.map(renderRow)}
          </SortableList>
        ) : (
          rows.map(renderRow)
        )}
        <ShowAllToggle
          total={group.notes.length}
          expanded={expanded}
          onToggle={toggleFold}
        />
      </GroupBlock>
    );
  };

  if (preset) {
    return (
      <div className="space-y-3">
        {groups.map((g, gi) => (shown.has(g) ? renderGroup(g, gi) : null))}
        <ShowAllToggle
          noun="groups"
          total={groups.length}
          expanded={groupsExpanded}
          onToggle={() => setGroupsExpanded(!groupsExpanded)}
        />
      </div>
    );
  }

  return (
    <div className="space-y-3">
      <SortableList ids={named.map((g) => g.name)} onMove={move} disabled={locked}>
        {named.map((g, gi) => (shown.has(g) ? renderGroup(g, gi) : null))}
      </SortableList>
      {unnamed.filter((g) => shown.has(g)).map((g) => renderGroup(g, groups.length - 1))}
      <ShowAllToggle
        noun="groups"
        total={groups.length}
        expanded={groupsExpanded}
        onToggle={() => setGroupsExpanded(!groupsExpanded)}
      />
    </div>
  );
}

// --- Section --------------------------------------------------------------

// Whether a `group_by` or `groupable_by` section is read grouped: on until
// the reader turns it off, and remembered per section in this browser. The
// 套裝 Set reading (`set_groupable_by`) is its own switch, off until turned
// on. Storage can be missing or refuse (a private window, blocked site data),
// which leaves the default.
function useGroupToggle(sectionKey, view = "grouped", byDefault = true) {
  const storageKey = `notes.${view}.${sectionKey}`;
  const [on, setOn] = useState(() => {
    try {
      const stored = localStorage.getItem(storageKey);
      return stored === null ? byDefault : stored !== "0";
    } catch {
      return byDefault;
    }
  });
  const set = (next) => {
    setOn(next);
    try {
      localStorage.setItem(storageKey, next ? "1" : "0");
    } catch {
      // Not remembered; the toggle still works for this visit.
    }
  };
  return [on, set];
}

const EMPTY_OPTION_VALUES = {};
const EMPTY_SECTION_TITLES = {};
const EMPTY_SECTION_KINDS = {};

// `ownerId` is the owner row's id, which only a `choice_node` field reads;
// `optionValues` is what a field naming an `option_category` suggests, and
// `sectionTitles` what a field naming `suggest_from` does, and `sectionKinds`
// what one naming `suggest_kind_from` does.
export default function StructuredSection({
  ownerId = null,
  optionValues = EMPTY_OPTION_VALUES,
  sectionTitles = EMPTY_SECTION_TITLES,
  sectionKinds = EMPTY_SECTION_KINDS,
  ...props
}) {
  const own = props.section.key;
  const kinds = useMemo(() => ({ own, kinds: sectionKinds }), [own, sectionKinds]);
  return (
    <OwnerIdContext.Provider value={ownerId}>
      <OptionValuesContext.Provider value={optionValues}>
        <SectionTitlesContext.Provider value={sectionTitles}>
          <SectionKindsContext.Provider value={kinds}>
            <StructuredSectionBody {...props} />
          </SectionKindsContext.Provider>
        </SectionTitlesContext.Provider>
      </OptionValuesContext.Provider>
    </OwnerIdContext.Provider>
  );
}

function StructuredSectionBody({
  section,
  notes,
  canWrite,
  canEditRow = () => canWrite,
  canMoveRow = () => canWrite,
  canAddUnder = () => canWrite,
  onCreate,
  onUpdate,
  onDelete,
  onReorder,
  canMark = false,
  onMark,
  onNgReset,
  nameSuggestions = [],
  groupOrder = null,
  onGroupOrderChange,
  onRenameGroup,
  reordering = false,
}) {
  // `null` means the draft is a root; an id means it is a child of that row.
  // `false` means no draft is open, which is why this is not a boolean.
  const [addingUnder, setAddingUnder] = useState(false);
  const [draft, setDraft] = useState(() => emptyDraft(section));
  const [editId, setEditId] = useState(null);
  const [editVal, setEditVal] = useState({});
  // The field a `groupable_by` section groups by: on a flat section, read
  // through GroupedRows; on a hierarchical one, by grouping the tree's roots.
  const groupableBy = section.groupable_by
    ? section.fields.find((f) => f.key === section.groupable_by) || null
    : null;
  // A group header's rename, for this section. Groups that are the choices of
  // a closed list are renamed where the list is.
  const renameGroup =
    onRenameGroup && !groupableBy?.options?.length
      ? (from, to) => onRenameGroup(section.key, from, to)
      : undefined;
  const groupableField = section.hierarchical ? null : groupableBy;
  const treeGroupField = section.hierarchical ? groupableBy : null;
  // An `always_grouped` section has no flat view to toggle to.
  const [toggledGrouped, setGroupedByField] = useGroupToggle(section.key);
  const groupedByField = Boolean(section.always_grouped) || toggledGrouped;
  // The 套裝 Set reading, which takes over from the type grouping while on.
  const setField =
    section.set_groupable_by && groupableBy && !section.hierarchical
      ? section.fields.find((f) => f.key === section.set_groupable_by) || null
      : null;
  const [toggledSet, setGroupedBySet] = useGroupToggle(section.key, "groupedSet", false);
  const groupedBySet = Boolean(setField) && toggledSet;
  // The tree's groups unfolded past the cap, by name ("" for the nameless one).
  const [unfolded, setUnfolded] = useState(() => new Set());
  // Whether the tree's groups themselves are unfolded past the first
  // VISIBLE_ENTRIES, as GroupedRows folds its groups.
  const [groupsExpanded, setGroupsExpanded] = useState(false);

  // Only a top-level row carries the group of a hierarchical section, so the
  // form leaves it out for a child: a draft under a row, or an edited row
  // that sits under one.
  const childOmit = treeGroupField?.key ?? null;
  const draftOmit = addingUnder ? childOmit : null;
  const editOmit = notes.find((n) => n.system_id === editId)?.parent_id
    ? childOmit
    : null;

  const closeDraft = () => {
    setDraft(emptyDraft(section));
    setAddingUnder(false);
  };

  const commit = () => {
    if (invalid(withoutField(section, draftOmit), draft)) return;
    const payload = {
      section: section.key,
      ...payloadWithout(section, draft, draftOmit),
      ...(addingUnder ? { parent_id: addingUnder } : {}),
    };
    const marks = canMark ? draftMarks(section, draft) : {};
    if (Object.keys(marks).length) onCreate(payload, marks);
    else onCreate(payload);
    closeDraft();
  };

  const saveEdit = () => {
    const note = notes.find((n) => n.system_id === editId);
    if (note && !canEditRow(note)) {
      saveMarksOnly(onMark, section, editVal, note);
      setEditId(null);
      return;
    }
    if (invalid(withoutField(section, editOmit), editVal)) return;
    saveRow(
      onUpdate,
      editId,
      payloadWithout(section, editVal, editOmit),
      canMark && note ? editMarks(section, editVal, note) : {},
    );
    setEditId(null);
  };

  const tree = buildTree(notes, section.hierarchical);
  // Drawn as groups of roots: a hierarchical `groupable_by` section with the
  // toggle on. Otherwise the whole tree is one group, which is what a move
  // flattens.
  const groupedTree = Boolean(treeGroupField) && groupedByField;
  // Nested groups are drawn from `nestedGroups`; `rootGroups` is then the same
  // groups in drawn order, each with only its own roots, which is what a move
  // flattens.
  const nestedGroups =
    groupedTree && section.nested_groups
      ? groupTree(tree, treeGroupField.column)
      : null;
  const rootGroups = nestedGroups
    ? flatGroups(nestedGroups)
    : groupedTree
      ? groupRoots(tree, treeGroupField.column)
      : [{ name: null, nodes: tree }];

  // The entry cap counts top-level rows only; a shown row shows all of its
  // children. A row stays on screen while it, or anything under it, is being
  // edited or is having a child drafted under it.
  const holds = (node, id) =>
    node.note.system_id === id || node.children.some((c) => holds(c, id));
  const cap = useEntryCap(tree, {
    keep: (node) =>
      (editId !== null && holds(node, editId)) ||
      (addingUnder && holds(node, addingUnder)),
  });

  // A move reorders SIBLINGS only - a row never changes parent by being
  // dragged - and then the whole section is renumbered in tree order.
  //
  // Sending just the moved row's siblings would be the smaller payload and
  // is refused: PATCH /api/notes/reorder takes ids naming exactly the section,
  // so a partial list is a loud 400 rather than a quiet partial renumber. That
  // is the right invariant to leave alone, and flattening depth-first is the
  // better answer anyway - `sort_index` ends up ascending in the order the
  // page actually draws, so a reader of the raw rows sees the tree's order too.
  //
  // `siblings` is the array being reordered: the roots (or one group's
  // roots), or a node's children. It is substituted by identity while
  // flattening (movedTreeIds), which is safe because these arrays are stable
  // for the render. Grouped, the flattening runs group after group, so the
  // groups' order - which is their first appearance - is kept.
  //
  // In a mixed section only the rows the viewer may move are sent (the server
  // renumbers that kind alone), and `from` and `to` index those among the
  // siblings.
  const movable = new Set(notes.filter(canMoveRow).map((n) => n.system_id));
  const sendOrder = (ids) => onReorder(section.key, ids.filter((id) => movable.has(id)));
  const unfold = (foldKey) => setUnfolded((prev) => new Set(prev).add(foldKey));
  const move = (siblings, from, to) => {
    if (from === to || !onReorder) return;
    // A top-level row moved past the cap would fold out of sight.
    if (to >= VISIBLE_ENTRIES) {
      if (siblings === tree) cap.expand();
      const group = groupedTree && rootGroups.find((g) => g.nodes === siblings);
      if (group) unfold(group.path ?? group.name ?? "");
    }
    sendOrder(movedTreeIds(rootGroups, siblings, from, to, canMoveRow));
  };

  // A group of roots moved: every row, depth-first, in the new group order,
  // with the nameless group still last.
  const moveGroup = (from, to) => {
    if (from === to || !onReorder) return;
    if (to >= VISIBLE_ENTRIES) setGroupsExpanded(true);
    const byName = new Map(rootGroups.map((g) => [g.name, g]));
    const unnamed = rootGroups.filter((g) => g.name === null);
    const next = movedGroupOrder(rootGroups, from, to).map((n) => byName.get(n));
    sendOrder([...next, ...unnamed].flatMap((g) => treeIds(g.nodes)));
  };

  // The same for nested groups: `siblings` is the level being reordered, and a
  // group stays inside the one it is in, taking its own groups along.
  const moveNestedGroup = (siblings, from, to) => {
    if (from === to || !onReorder) return;
    if (siblings === nestedGroups && to >= VISIBLE_ENTRIES) setGroupsExpanded(true);
    const next = flatGroups(movedGroups(nestedGroups, siblings, from, to));
    sendOrder(next.flatMap((g) => treeIds(g.nodes)));
  };

  // The draft opens in a popup (DraftPopup in ./ui), whether it is a root or a
  // child; a child's is named after the row it goes under.
  const draftParent = addingUnder
    ? notes.find((n) => n.system_id === addingUnder)
    : null;
  const renderDraft = () => (
    <DraftPopup
      title={
        draftParent
          ? `Add under ${rowLabel(section, draftParent)}`
          : `Add to ${section.label}`
      }
      onClose={closeDraft}
    >
      <StructuredForm
        section={withoutField(section, draftOmit)}
        val={draft}
        setVal={setDraft}
        nameSuggestions={nameSuggestions}
        withPersonal={canMark}
      />
      <SaveCancel onSave={commit} onCancel={closeDraft} />
    </DraftPopup>
  );

  // One sortable list per set of siblings, holding ALL of them even while the
  // top level is folded: a row's index is its place among every sibling, so
  // the move it makes is right, and the last row shown can still be moved
  // down past the fold (which unfolds the section). While a reorder of this
  // section is being saved (`reordering`) every handle is disabled.
  //
  // `shown` is which of `siblings` to draw: the top level passes its folded
  // rows, and every level below draws all of its children.
  const renderNodes = (siblings, depth, shown = siblings) => {
    const movableSiblings = siblings.filter((node) => canMoveRow(node.note));
    const sortable = Boolean(onReorder) && movableSiblings.length > 1;
    const rows = shown.map((node) => {
      const n = node.note;
      const editing = editId === n.system_id;
      const handled = sortable && canMoveRow(n);
      const Row = handled ? SortableItem : "div";
      const rowProps = handled ? { id: n.system_id } : {};
      return (
        <Row
          key={n.system_id}
          {...rowProps}
          className={depth === 0 ? rowCls : "pt-2"}
        >
          {editing ? (
            <div>
              <StructuredForm
                section={
                  canEditRow(n)
                    ? withoutField(section, editOmit)
                    : personalSection(section)
                }
                val={editVal}
                setVal={setEditVal}
                nameSuggestions={nameSuggestions}
                withPersonal={canMark}
              />
              <SaveCancel onSave={saveEdit} onCancel={() => setEditId(null)} />
            </div>
          ) : (
            <div className="flex gap-2 items-start">
              {handled && (
                <DragHandle label={rowLabel(section, n)} className="pt-0.5" />
              )}
              {/* A child never shows a group, and a grouped root's group
                  is its header. */}
              <StructuredRow
                section={section}
                note={n}
                canWrite={canEditRow(n)}
                onUpdate={onUpdate}
                canMark={canMark}
                onMark={onMark}
                groupedBy={
                  childOmit && (depth > 0 || groupedTree) ? childOmit : undefined
                }
              />
              {canWrite && section.hierarchical && canAddUnder(n) && (
                <button
                  type="button"
                  onClick={() => {
                    setDraft(emptyDraft(section));
                    setAddingUnder(n.system_id);
                  }}
                  aria-label={`Add entry under ${rowLabel(section, n)}`}
                  title="Add a nested entry"
                  className="text-text-faint hover:text-brand text-xs px-1 shrink-0 mt-0.5"
                >
                  <i className="fas fa-plus"></i>
                </button>
              )}
              <ItemActions
                canEdit={canEditRow(n) || (canMark && hasPersonalFields(section))}
                canDelete={canEditRow(n)}
                onEdit={() => {
                  setEditId(n.system_id);
                  setEditVal(fromNote(section, n, canMark));
                }}
                onDelete={() => onDelete(n.system_id)}
              />
            </div>
          )}
          {/* Children and this row's draft both sit inside it, indented by a
              rule rather than by padding alone - at three levels deep the
              indent on its own stops reading as nesting. */}
          {(node.children.length > 0 || addingUnder === n.system_id) && (
            <div className="ml-3 pl-3 border-l border-border mt-2 space-y-2">
              {renderNodes(node.children, depth + 1)}
              {addingUnder === n.system_id && renderDraft()}
            </div>
          )}
        </Row>
      );
    });
    if (!sortable) return rows;
    return (
      <SortableList
        ids={movableSiblings.map((node) => node.note.system_id)}
        onMove={(from, to) => move(siblings, from, to)}
        disabled={reordering}
      >
        {rows}
      </SortableList>
    );
  };

  // A singleton section holds one row per owner, so once it has that
  // row the way to change it is Edit, and Add goes. The backend refuses a
  // second row either way; this keeps the button from offering one.
  const openDraft =
    section.singleton && notes.length
      ? null
      : () => {
          setDraft(emptyDraft(section));
          setAddingUnder(null);
        };

  // The header toggle between the grouped view and the flat list, for a
  // section grouped by `field`. Only shown once there is something to group,
  // and never on an `always_grouped` section.
  const groupToggle = (field) =>
    !section.always_grouped &&
    notes.length > 0 && (
      <>
        <button
          type="button"
          aria-pressed={groupedByField && !groupedBySet}
          onClick={() => {
            // From the set reading, the type button goes to the type view.
            if (groupedBySet) {
              setGroupedBySet(false);
              setGroupedByField(true);
            } else {
              setGroupedByField(!groupedByField);
            }
          }}
          className={`${groupedByField && !groupedBySet ? brandTagCls : tagButtonCls} cursor-pointer`}
        >
          {`Group by ${(field?.label || "group").toLowerCase()}`}
        </button>
        {setField && (
          <button
            type="button"
            aria-pressed={groupedBySet}
            onClick={() => setGroupedBySet(!groupedBySet)}
            className={`${groupedBySet ? brandTagCls : tagButtonCls} cursor-pointer`}
          >
            {`Group by ${setField.label.toLowerCase()}`}
          </button>
        )}
      </>
    );

  // The header's controls: the NG reset button where this section holds a
  // value a new cycle clears and the viewer may mark, then any view toggle.
  const ngReset = canMark && onNgReset && resetsOnNewCycle(section) && (
    <NgResetButton onNgReset={onNgReset} />
  );
  const headerActions = (toggle) =>
    ngReset || toggle ? (
      <>
        {ngReset}
        {toggle}
      </>
    ) : undefined;

  // A hierarchical `groupable_by` section, grouped: one block per group of
  // roots, each root drawn with its subtree. The cap applies per group, to its
  // roots, as GroupedRows caps each of its groups.
  const renderGroupedTree = () => {
    const topGroups = nestedGroups || rootGroups;
    const named = topGroups.filter((g) => g.name !== null);
    const unnamed = topGroups.filter((g) => g.name === null);
    const mayMove = canWrite && Boolean(onReorder) && notes.every(canMoveRow);
    const noName = `No ${(treeGroupField.label || "group").toLowerCase()}`;
    const keep = (node) =>
      (editId !== null && holds(node, editId)) ||
      (addingUnder && holds(node, addingUnder));
    // The groups drawn, folded like GroupedRows': the first VISIBLE_ENTRIES
    // plus any group holding the row being edited or added under.
    const nodesIn = (g) => flatGroups([{ groups: [], ...g }]).flatMap((x) => x.nodes);
    const shown = new Set(
      capEntries(topGroups, groupsExpanded, (g) => nodesIn(g).some(keep)),
    );
    // `siblings` is how many named groups share this one's level: a lone one
    // has nowhere to move.
    const renderGroup = (group, siblings = named.length) => {
      const inner = group.groups || [];
      const id = group.path ?? group.name;
      const foldKey = id ?? "";
      const expanded = unfolded.has(foldKey);
      const toggleFold = () =>
        setUnfolded((prev) => {
          const next = new Set(prev);
          if (!next.delete(foldKey)) next.add(foldKey);
          return next;
        });
      return (
        <GroupBlock
          key={id ?? "__unnamed__"}
          id={id}
          name={group.name}
          noName={noName}
          count={nestedGroups ? groupSize(group) : group.nodes.length}
          movable={mayMove && siblings > 1 && group.name !== null}
          onRename={
            renameGroup &&
            group.name !== null &&
            nodesIn(group).some((node) => canEditRow(node.note))
              ? (to) => renameGroup(id, nestedGroups ? renamedPath(id, to) : to)
              : undefined
          }
        >
          {renderNodes(group.nodes, 0, capEntries(group.nodes, expanded, keep))}
          <ShowAllToggle
            total={group.nodes.length}
            expanded={expanded}
            onToggle={toggleFold}
          />
          {inner.length > 0 && (
            <SortableList
              ids={inner.map((g) => g.path)}
              onMove={(from, to) => moveNestedGroup(inner, from, to)}
              disabled={reordering}
            >
              {inner.map((g) => renderGroup(g, inner.length))}
            </SortableList>
          )}
        </GroupBlock>
      );
    };
    return (
      <div className="space-y-3">
        <SortableList
          ids={named.map((g) => g.path ?? g.name)}
          onMove={
            nestedGroups
              ? (from, to) => moveNestedGroup(nestedGroups, from, to)
              : moveGroup
          }
          disabled={reordering}
        >
          {named.map((g) => (shown.has(g) ? renderGroup(g) : null))}
        </SortableList>
        {unnamed.filter((g) => shown.has(g)).map((g) => renderGroup(g))}
        <ShowAllToggle
          noun="groups"
          total={topGroups.length}
          expanded={groupsExpanded}
          onToggle={() => setGroupsExpanded(!groupsExpanded)}
        />
      </div>
    );
  };

  if (treeGroupField) {
    return (
      <SectionCard
        label={section.label}
        personal={isPersonal(section)}
        count={notes.length}
        canWrite={canWrite}
        onAdd={openDraft}
        actions={headerActions(groupToggle(treeGroupField))}
      >
        {groupedTree ? (
          renderGroupedTree()
        ) : (
          <>
            {renderNodes(tree, 0, cap.visible)}
            <ShowAllToggle {...cap.toggle} />
          </>
        )}
        {addingUnder === null && renderDraft()}
        {!notes.length && addingUnder === false && <EmptyHint />}
      </SectionCard>
    );
  }

  if (groupableField) {
    const on = groupedByField || groupedBySet;
    return (
      <SectionCard
        label={section.label}
        personal={isPersonal(section)}
        count={notes.length}
        canWrite={canWrite}
        onAdd={openDraft}
        actions={headerActions(groupToggle(groupableField))}
      >
        {on ? (
          <GroupedRows
            section={section}
            notes={notes}
            canWrite={canWrite}
            canEditRow={canEditRow}
            canMoveRow={canMoveRow}
            groupBy={section.groupable_by}
            presetGroups={
              groupedBySet ? setGroups(notes, groupableField, setField.key) : null
            }
            presetNoName={
              groupedBySet
                ? `No ${groupableField.label.toLowerCase()} or ${setField.label.toLowerCase()}`
                : undefined
            }
            onRowsReorder={onReorder ? sendOrder : undefined}
            onRenameGroup={renameGroup}
            busy={reordering}
            onUpdate={onUpdate}
            onDelete={onDelete}
            canMark={canMark}
            onMark={onMark}
            nameSuggestions={nameSuggestions}
          />
        ) : (
          <>
            {renderNodes(tree, 0, cap.visible)}
            <ShowAllToggle {...cap.toggle} />
          </>
        )}
        {addingUnder === null && renderDraft()}
        {!notes.length && addingUnder === false && <EmptyHint />}
      </SectionCard>
    );
  }

  // Grouped by a `names` field, where a row naming two names sits in two
  // groups - so a row cannot be moved within a group without also moving in
  // the other one. Rows are reordered in the flat list instead, behind the
  // same toggle a `groupable_by` section has; the groups then show the rows
  // in that order. Group order is the owner's own (`groupOrder`), untouched.
  if (section.group_by && !section.hierarchical) {
    const on = groupedByField;
    return (
      <SectionCard
        label={section.label}
        personal={isPersonal(section)}
        count={notes.length}
        canWrite={canWrite}
        onAdd={openDraft}
        actions={headerActions(
          groupToggle(section.fields.find((f) => f.key === section.group_by)),
        )}
      >
        {on ? (
          <GroupedRows
            section={section}
            notes={notes}
            canWrite={canWrite}
            canEditRow={canEditRow}
            canMoveRow={canMoveRow}
            groupOrder={groupOrder}
            onGroupOrderChange={onGroupOrderChange}
            onRenameGroup={renameGroup}
            onUpdate={onUpdate}
            onDelete={onDelete}
            canMark={canMark}
            onMark={onMark}
            nameSuggestions={nameSuggestions}
          />
        ) : (
          <>
            {renderNodes(tree, 0, cap.visible)}
            <ShowAllToggle {...cap.toggle} />
          </>
        )}
        {addingUnder === null && renderDraft()}
        {!notes.length && addingUnder === false && <EmptyHint />}
      </SectionCard>
    );
  }

  return (
    <SectionCard
      label={section.label}
      personal={isPersonal(section)}
      count={notes.length}
      canWrite={canWrite}
      onAdd={openDraft}
      actions={headerActions(null)}
    >
      {renderNodes(tree, 0, cap.visible)}
      <ShowAllToggle {...cap.toggle} />
      {addingUnder === null && renderDraft()}
      {!notes.length && addingUnder === false && <EmptyHint />}
    </SectionCard>
  );
}
