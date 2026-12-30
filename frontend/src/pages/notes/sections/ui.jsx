// Frontend: the chrome shared by every notes section — card, row actions,
// save/cancel, link pills and row reorder. These used to be private helpers
// inside the 1500-line NotesTemplate; the shape components each own one file
// now, so the chrome lives here instead of being duplicated four times.
//
// Styled as archive slips (see docs/frontend/design-system.md): a flat
// bordered surface, a mono eyebrow title on a dotted rule, hairline dividers
// between rows. The cards stay `div.bg-surface` because NotesTemplate.test.jsx
// locates them by that selector.
import { createContext, useContext, useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";

import { Button } from "../../../components/ui/primitives";
import { DragHandle, SortableItem, SortableList, arrayMove } from "../../../components/ui/Sortable";

// Collapse state for a card whose emptiness decides its default.
//
// An empty section opens collapsed so a page of mostly-blank headers stays
// readable; anything holding rows opens expanded. The flag is DERIVED from the
// count rather than seeded into state at mount, because a card that fetches its
// own rows (quotes, memes) counts zero on its first render and fills in a tick
// later - a mount-time seed would leave it wrongly collapsed for good. A count
// of null/undefined means "not known yet" and never auto-collapses.
//
// `override` records an explicit click and wins from then on, so a card the
// reader opened by hand does not slam shut when its last row is deleted.
//
// `openWhenEmpty` opts a card out of the empty default: a song list carries its
// own status, which says something even with no songs, so it opens anyway.
function useCollapsed(count, openWhenEmpty = false) {
  const [override, setOverride] = useState(null);
  return [override === null ? !openWhenEmpty && count === 0 : override, setOverride];
}

export const inputCls =
  "w-full border border-border-strong bg-surface text-text px-3 py-1.5 text-sm focus:outline-none focus:ring-2 focus:ring-brand focus:border-brand";

// How many suggestions a note form's input shows before its list scrolls: few
// enough to leave the form's other inputs in reach.
export const SUGGEST_ROWS = 4;

// A mono tag for a row's locator / kind / status, in three looks that say what
// it is. Colour never encodes a category.
//   tagCls        only read: a grey fill, no border.
//   tagButtonCls  pressed to change something: a border, no fill.
//   brandTagCls   done, chosen or stressed, read or pressed: filled in light,
//                 where a purple outline is hard to read on paper; outlined in
//                 dark.
const tagShape =
  "inline-flex items-center border px-1.5 py-[3px] font-mono text-[11px] font-medium leading-none whitespace-nowrap";
export const tagCls = `${tagShape} border-transparent bg-surface-3 text-text`;
export const tagButtonCls = `${tagShape} border-border-strong text-text cursor-pointer hover:border-brand hover:text-brand`;
export const brandTagCls = `${tagShape} border-brand bg-brand text-on-brand dark:bg-transparent dark:text-brand`;

// A row inside a section: a hairline above, no box.
export const rowCls = "border-t border-border pt-2 first:border-t-0 first:pt-0";

const chevron = (collapsed) => (
  <span
    aria-hidden="true"
    className="font-mono text-[10px] text-text-faint select-none"
  >
    {collapsed ? "+" : "−"}
  </span>
);

const countCls = "font-mono text-[10px] text-text-faint tabular-nums";

// What the notes provider plugs into a section's card beyond the section's
// own rows, without any shape component having to know about it.
//
// - `appendix` is drawn at the end of the card body, after the section's own
//   rows, its draft and its fold toggle: the read-only rows the entry's series
//   and franchise hold in the same section (`GroupNotes`).
// - `appendixCount` is how many rows the appendix holds. It joins the card's
//   own count, so a section with no rows of its own but some of its group's
//   opens rather than collapsing, and its "No entries." hint stays away.
// - `bare` draws a card's body with no card around it - no header, no Add, no
//   collapse. That is how a group's rows render inside the entry's card
//   through the very shape component, and so the very read view, the section
//   already uses.
//
// - `notNeeded` is the game Modify page's Not needed mark on the section,
//   `{ marked, onToggle, busy }`: the card draws a toggle for it in its
//   header (`NotNeededToggle`). Null everywhere else, so no other card draws
//   one.
//
// - `manage` is the editor's controls over one of a game's own sections
//   (專屬系統): move up, move down and edit. Null everywhere else.
//
// The default is an ordinary card, so a section rendered anywhere else is
// unchanged.
const SectionCardContext = createContext({
  bare: false,
  appendix: null,
  appendixCount: 0,
  notNeeded: null,
  manage: null,
});
export const SectionCardProvider = SectionCardContext.Provider;

// The mark after a section's title that says whose rows it holds: a small
// circled letter in the title's mono ink, with the meaning in its tooltip and
// accessible name - a drawn circle rather than the Ⓟ glyph, which the mono
// font sets unevenly.
function ScopeBadge({ letter, name, title }) {
  return (
    <span
      role="img"
      aria-label={name}
      title={title}
      className="inline-flex items-center justify-center w-3.5 h-3.5 ml-1.5 rounded-full border border-current font-mono text-[8px] leading-none normal-case tracking-normal align-middle"
    >
      {letter}
    </span>
  );
}

// P, for a PERSONAL section (`scope: "personal"`): its rows are each viewer's
// own, never the catalogue's.
export function PersonalBadge() {
  return <ScopeBadge letter="P" name="Personal" title="Personal - only you see your rows here" />;
}

// M, for a section whose writer picks each row's kind (`kind_choice` - 優點,
// 缺點, 優缺點): public rows everyone reads, mixed with each viewer's own.
export function MixedBadge() {
  return (
    <ScopeBadge
      letter="M"
      name="Mixed"
      title="Mixed - public rows everyone reads, plus your own personal rows"
    />
  );
}

// Whether a section mixes public rows with each viewer's own by choice.
export const isMixedByChoice = (section) => Boolean(section?.kind_choice);

// Whether a section's rows are each viewer's own.
export const isPersonal = (section) => section?.scope === "personal";

// `actions` are extra header controls drawn before Add - a section's view
// toggles. They sit in the header's click-shielded strip, so pressing one
// never collapses the card. `openWhenEmpty` - see useCollapsed. `personal`
// draws PersonalBadge after the label, and `mixed` MixedBadge.
export function SectionCard({
  label,
  personal = false,
  mixed = false,
  count,
  canWrite,
  onAdd,
  actions,
  openWhenEmpty,
  children,
}) {
  const { bare, appendix, appendixCount, notNeeded, manage } = useContext(SectionCardContext);
  const total = appendixCount ? (count || 0) + appendixCount : count;
  const [collapsed, setCollapsed] = useCollapsed(total, openWhenEmpty);
  if (bare) return <div className="space-y-2">{children}</div>;
  return (
    <div className="bg-surface border border-border">
      <div
        className="flex items-center gap-3 px-3 py-2 border-b border-border cursor-pointer select-none"
        onClick={() => setCollapsed(!collapsed)}
      >
        <h4 className="font-mono text-[10px] text-text-muted shrink-0">
          {label}
          {personal && <PersonalBadge />}
          {mixed && <MixedBadge />}
        </h4>
        {total > 0 && <span className={countCls}>{total}</span>}
        <span className="flex-1 border-t border-dotted border-border-strong/60" />
        <div
          className="flex items-center gap-2 shrink-0"
          onClick={(e) => e.stopPropagation()}
        >
          {notNeeded && <NotNeededToggle label={label} {...notNeeded} />}
          {manage}
          {actions}
          {canWrite && onAdd && (
            <Button
              type="button"
              size="sm"
              onClick={() => {
                // The draft row renders in the body, so adding to a collapsed
                // (i.e. empty) section has to open it or the form never shows.
                setCollapsed(false);
                onAdd();
              }}
            >
              Add
            </Button>
          )}
          <span onClick={() => setCollapsed(!collapsed)}>{chevron(collapsed)}</span>
        </div>
      </div>
      {!collapsed && (
        <div className="p-3 space-y-2">
          {children}
          {appendix}
        </div>
      )}
    </div>
  );
}

// A game section's Not needed mark, on the Modify page: pressed while the
// section is marked, which keeps it off the detail page for everyone. The
// section stays here, so it can be unmarked.
export function NotNeededToggle({ label, marked, onToggle, busy = false }) {
  return (
    <button
      type="button"
      aria-pressed={marked}
      aria-label={`${label}: Not needed`}
      title={marked ? "Hidden on the detail page" : "Shown on the detail page"}
      disabled={busy}
      onClick={onToggle}
      className={`${marked ? `${brandTagCls} hover:opacity-80` : tagButtonCls} disabled:opacity-40`}
    >
      Not needed
    </button>
  );
}

// The card a group of sections renders inside - 音樂 Music holds OP, ED,
// Insert, OST, OP/ED 變動 and 插入曲. It is a sibling of the Notes card, not a
// section within it, so it wears the same chrome as that card: a group is a
// peer of Notes, and nesting one card two deep read as a subsection of it.
// Each child is still its own SectionCard, so a group collapses as a unit and
// its subsections collapse individually. `showCount` is for the Notes card,
// which borrows this chrome to gain the same collapse-when-empty behaviour but
// has never worn a count badge. `icon` is accepted (the registry still sends
// one) and ignored: section titles do not carry icons. `openWhenEmpty` - see
// useCollapsed; the music group passes it, since its lists open when empty.
export function GroupCard({ label, count, showCount = true, openWhenEmpty, children }) {
  const [collapsed, setCollapsed] = useCollapsed(count, openWhenEmpty);
  return (
    <div className="bg-surface border border-border">
      <div
        className="flex items-center gap-3 px-4 py-2.5 border-b border-border cursor-pointer select-none"
        onClick={() => setCollapsed(!collapsed)}
      >
        <h3 className="font-mono text-[11px] text-text-muted shrink-0">
          {label}
        </h3>
        {showCount && count > 0 && <span className={countCls}>{count}</span>}
        <span className="flex-1 border-t border-dotted border-border-strong/60" />
        {chevron(collapsed)}
      </div>
      {!collapsed && <div className="p-4 space-y-3">{children}</div>}
    </div>
  );
}

// Edit and Delete on a saved row. Both follow `canWrite` unless the caller
// splits them: a viewer who may mark a catalogue row but not write it edits
// their own values and deletes nothing.
export function ItemActions({
  canWrite,
  canEdit = canWrite,
  canDelete = canWrite,
  onEdit,
  onDelete,
}) {
  if (!canEdit && !canDelete) return null;
  return (
    <div className="flex gap-1 shrink-0 mt-0.5">
      {canEdit && (
        <button
          type="button"
          onClick={onEdit}
          aria-label="Edit"
          title="Edit"
          className="text-text-faint hover:text-brand text-xs px-1"
        >
          <i className="fas fa-pencil-alt"></i>
        </button>
      )}
      {canDelete && (
        <button
          type="button"
          onClick={onDelete}
          aria-label="Delete"
          title="Delete"
          className="text-text-faint hover:text-danger text-xs px-1"
        >
          <i className="fas fa-trash"></i>
        </button>
      )}
    </div>
  );
}

// A named group header's name, renamable in place. `children` is how the name
// reads; given `onRename`, a pencil beside it turns it into an input holding
// the name, and Enter or leaving the input calls `onRename(newName)` with the
// trimmed value - unless it is blank or unchanged - while Escape puts the name
// back. Without `onRename` (a viewer with no row of the group to edit, or the
// nameless group) it is only the name.
export function GroupName({ name, onRename, inputClassName = "", children }) {
  const [editing, setEditing] = useState(false);
  const [value, setValue] = useState(name);
  // Set once the edit has ended, so the blur that follows Enter or Escape -
  // the input leaving the page - does not end it a second time.
  const ended = useRef(false);

  if (editing) {
    const end = (save) => {
      if (ended.current) return;
      ended.current = true;
      setEditing(false);
      const next = value.trim();
      if (save && next && next !== name) onRename(next);
    };
    return (
      <input
        aria-label="Group name"
        autoFocus
        value={value}
        onChange={(e) => setValue(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === "Enter") {
            e.preventDefault();
            end(true);
          } else if (e.key === "Escape") {
            e.preventDefault();
            end(false);
          }
        }}
        onBlur={() => end(true)}
        className={`${inputCls} ${inputClassName}`}
      />
    );
  }
  return (
    <>
      {children}
      {onRename && (
        <button
          type="button"
          onClick={() => {
            ended.current = false;
            setValue(name);
            setEditing(true);
          }}
          aria-label={`Rename group ${name}`}
          title="Rename group"
          className="text-text-faint hover:text-brand text-[10px] px-1"
        >
          <i className="fas fa-pencil-alt"></i>
        </button>
      )}
    </>
  );
}

// A personal row in a mixed section: the viewer's own, not the catalogue's.
// Provisional UI.
export function MineChip() {
  return (
    <span className={tagCls} title="Your own row, not the catalogue's">
      Mine
    </span>
  );
}

// The Personal / Public choice on a row of a `kind_choice` section, for a
// viewer who writes both kinds. Two toggle buttons, the chosen one in brand
// ink - the look of a section's view toggles.
export function KindChoice({ personal, onChange }) {
  const option = (label, value) => (
    <button
      type="button"
      aria-pressed={personal === value}
      onClick={() => onChange(value)}
      className={`${personal === value ? brandTagCls : tagButtonCls} cursor-pointer`}
    >
      {label}
    </button>
  );
  return (
    <div role="group" aria-label="Kind" className="flex items-center gap-1.5">
      {option("Personal", true)}
      {option("Public", false)}
    </div>
  );
}

// --- The draft popup ------------------------------------------------------

// A new row's form, in a floating panel rather than at the end of its card.
// A long section put the form a long scroll away from the Add button that
// opened it, and copying from the existing rows meant scrolling back and forth.
//
// It is a NON-MODAL dialog (`aria-modal="false"`): no backdrop, no focus trap,
// no scroll lock, so the page behind it stays readable, scrollable, selectable
// and clickable while it is open - the point is to copy from the rows into
// it. It opens docked at the bottom right of the viewport, can be dragged by
// its header anywhere on screen, and scrolls inside itself when the form is
// taller than the screen. Focus moves into it on open.
//
// It closes only through `onClose` (the × in its header, which the caller
// wires to its Cancel) or the form's own Save and Cancel - never on Escape or
// an outside click, which with a non-modal panel are exactly what a reader
// does while copying, and would throw away a half-written row.
//
// Portalled to <body> so no card's overflow or a sortable row's transform can
// clip or shift it. Popups open at once step diagonally so none hides
// another; `z-40` keeps them under the modals (`z-50`).
const openPopups = [];
const POPUP_STEP = 24;

export function DraftPopup({ title, onClose, children }) {
  const panel = useRef(null);
  // How many popups were already open when this one opened, for its diagonal
  // step. Read once; the list itself is written by the effect below.
  const [step] = useState(() => openPopups.length);
  // Where the reader dragged it to; null is the docked corner.
  const [pos, setPos] = useState(null);

  useEffect(() => {
    const mine = {};
    openPopups.push(mine);
    panel.current?.querySelector("input, select, textarea")?.focus();
    return () => {
      const i = openPopups.indexOf(mine);
      if (i >= 0) openPopups.splice(i, 1);
    };
  }, []);

  const startDrag = (e) => {
    if (e.button !== 0 || e.target.closest("button")) return;
    const box = panel.current.getBoundingClientRect();
    const dx = e.clientX - box.left;
    const dy = e.clientY - box.top;
    const move = (ev) => {
      const maxX = Math.max(0, window.innerWidth - box.width);
      const maxY = Math.max(0, window.innerHeight - 40);
      setPos({
        x: Math.min(Math.max(0, ev.clientX - dx), maxX),
        y: Math.min(Math.max(0, ev.clientY - dy), maxY),
      });
    };
    const stop = () => {
      window.removeEventListener("pointermove", move);
      window.removeEventListener("pointerup", stop);
    };
    window.addEventListener("pointermove", move);
    window.addEventListener("pointerup", stop);
    e.preventDefault();
  };

  const offset = step * POPUP_STEP;
  const placement = pos
    ? { left: pos.x, top: pos.y }
    : { right: 16 + offset, bottom: 16 + offset };

  return createPortal(
    <div
      ref={panel}
      role="dialog"
      aria-modal="false"
      aria-label={title}
      style={placement}
      className="fixed z-40 flex flex-col w-[min(28rem,calc(100vw-2rem))] max-h-[80vh] bg-surface border border-border-strong shadow-xl"
    >
      <div
        onPointerDown={startDrag}
        className="flex items-center gap-3 px-3 py-2 border-b border-border cursor-move select-none touch-none"
      >
        <h4 className="font-mono text-[10px] text-text-muted truncate">
          {title}
        </h4>
        <span className="flex-1 border-t border-dotted border-border-strong/60" />
        <button
          type="button"
          onClick={onClose}
          aria-label="Close"
          title="Close"
          className="text-text-faint hover:text-text px-1 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand"
        >
          <i className="fas fa-times text-xs"></i>
        </button>
      </div>
      <div className="p-3 overflow-y-auto">{children}</div>
    </div>,
    document.body,
  );
}

export function SaveCancel({ onSave, onCancel }) {
  return (
    <div className="flex gap-2 mt-2">
      <Button type="button" kind="primary" size="sm" onClick={onSave}>
        Save
      </Button>
      <Button type="button" size="sm" onClick={onCancel}>
        Cancel
      </Button>
    </div>
  );
}

// `label` overrides the text shown - a link's own title. Without one the pill
// shows the link's host.
//
// `titled` draws the label as body text instead of a small mono tag: a link
// with its own title is usually the whole entry, so it reads like a line of
// the note rather than like a source chip. It wraps rather than being cut to
// a fixed width, so a long title shows as much as the row has room for.
export function LinkPill({ url, label: given, titled = false }) {
  const label =
    given ||
    (() => {
      try {
        return new URL(url).hostname;
      } catch {
        return url;
      }
    })();
  if (titled) {
    return (
      <a
        href={url}
        target="_blank"
        rel="noopener noreferrer"
        className="inline-flex items-baseline gap-1.5 max-w-full min-w-0 text-sm text-text hover:text-brand transition"
      >
        <i className="fas fa-external-link-alt text-[10px] text-text-faint shrink-0"></i>
        <span className="min-w-0 break-words">{label}</span>
      </a>
    );
  }
  return (
    <a
      href={url}
      target="_blank"
      rel="noopener noreferrer"
      className="inline-flex items-center gap-1 font-mono text-[11px] text-text-muted hover:text-brand border border-border px-1.5 py-0.5 max-w-[200px] truncate transition"
    >
      <i className="fas fa-external-link-alt text-[9px]"></i>
      {label}
    </a>
  );
}

// --- The entry cap --------------------------------------------------------

// How many rows a section shows before the rest fold behind "Show all". Three
// keeps a page of sections scannable; the count badge on the card already says
// how many there are in all.
export const VISIBLE_ENTRIES = 3;

// The rows a section draws: all of them when unfolded, otherwise the first
// VISIBLE_ENTRIES plus any row `keep` pins - the row being edited, so folding
// the section never throws away a half-written form. A pinned row keeps its
// place in the list rather than jumping to the end.
export function capEntries(items, expanded, keep) {
  if (expanded || items.length <= VISIBLE_ENTRIES) return items;
  return items.filter((item, i) => i < VISIBLE_ENTRIES || (keep ? keep(item) : false));
}

// The fold state for one list of rows. `visible` is what to draw, `toggle` is
// the props for ShowAllToggle, and `expand` is for a caller that moves a row
// past the cap and so has to unfold the list, or the row would vanish.
//
// Starts folded, and stays however the reader left it: rows arriving or going
// do not reset it.
export function useEntryCap(items, { keep } = {}) {
  const [expanded, setExpanded] = useState(false);
  return {
    visible: capEntries(items, expanded, keep),
    toggle: {
      total: items.length,
      expanded,
      onToggle: () => setExpanded(!expanded),
    },
    expand: () => setExpanded(true),
  };
}

// The control under a capped list. Draws nothing when the list fits.
// `noun` names what folds when it is not rows - "groups" under a grouped
// section, so its toggle does not read like a group's own.
export function ShowAllToggle({ total, expanded, onToggle, noun }) {
  if (total <= VISIBLE_ENTRIES) return null;
  if (noun) {
    return (
      <button
        type="button"
        onClick={onToggle}
        aria-expanded={expanded}
        className="font-mono text-[11px] text-text-muted hover:text-brand transition"
      >
        {expanded ? `Show fewer ${noun}` : `Show all ${noun} (${total})`}
      </button>
    );
  }
  return (
    <button
      type="button"
      onClick={onToggle}
      aria-expanded={expanded}
      className="font-mono text-[11px] text-text-muted hover:text-brand transition"
    >
      {expanded ? "Show less" : `Show all (${total})`}
    </button>
  );
}

// --- Row reorder ----------------------------------------------------------

// Drag-to-reorder for a flat section: every shape but `structured`, which
// orders a tree and so does its own. `onReorder` and `reordering` come from
// NotesProvider; `cap` is the section's useEntryCap.
//
// The sortable list holds EVERY row's id even while the section is folded, so
// a row's index is its place among all of them and the last row shown can be
// moved down past the fold - which unfolds the section, or the row would
// vanish. Each move sends the whole section's order, which is what
// PATCH /api/notes/reorder takes. While a move is being saved every handle is
// disabled (`reordering`). Only a viewer who may write
// the section (`canWrite`), with two rows or more, gets handles.
//
// `canMoveRow(note)` narrows that to some rows, in a mixed section: only those
// take a handle, and a move sends their ids alone, in their new order - the
// server renumbers the viewer's kind of row and leaves the other. It defaults
// to `canWrite`, so every row of any other section moves.
//
// `personal` is for a `kind_choice` section, which draws its public and
// personal rows as two lists, each with its own reorder: every move sends
// the kind its list holds, and the server renumbers that kind alone. Left
// out, nothing is sent with the ids.
export function useRowReorder({
  section,
  notes,
  canWrite,
  canMoveRow = () => canWrite,
  onReorder,
  reordering,
  cap,
  personal,
}) {
  const ids = notes.filter(canMoveRow).map((n) => n.system_id);
  const movable = new Set(ids);
  return {
    on: Boolean(onReorder) && ids.length > 1,
    ids,
    has: (id) => movable.has(id),
    disabled: Boolean(reordering),
    move: (from, to) => {
      if (from === to) return;
      const landing = notes.findIndex((n) => n.system_id === ids[to]);
      if (landing >= VISIBLE_ENTRIES) cap.expand();
      const ordered = arrayMove(ids, from, to);
      if (personal === undefined) onReorder(section.key, ordered);
      else onReorder(section.key, ordered, personal);
    },
  };
}

// The rows of a section, sortable when `reorder.on`.
export function ReorderList({ reorder, children }) {
  if (!reorder.on) return <>{children}</>;
  return (
    <SortableList ids={reorder.ids} onMove={reorder.move} disabled={reorder.disabled}>
      {children}
    </SortableList>
  );
}

// One row: a SortableItem when the section is sortable and the row is one the
// viewer may move, a plain div otherwise.
export function ReorderRow({ reorder, id, className = "", children }) {
  if (!reorder.on || !reorder.has(id)) return <div className={className}>{children}</div>;
  return (
    <SortableItem id={id} className={className}>
      {children}
    </SortableItem>
  );
}

// What a row's grip is called for screen readers ("Reorder Episode 3"): the
// first of its name, locator, text or first link, cut short. A link is a URL
// string or, on the link-pair sections, a {text, url} pair.
export function noteLabel(note) {
  const link = (note.links || [])
    .map((l) => (typeof l === "string" ? l : l?.text || l?.url))
    .find(Boolean);
  const text = (note.title || note.locator || note.content || link || "").trim();
  if (!text) return "entry";
  return text.length > 40 ? `${text.slice(0, 40)}…` : text;
}

// The grip, or nothing when the section is not sortable or the row does not
// move.
export function ReorderHandle({ reorder, note, className = "" }) {
  if (!reorder.on || !reorder.has(note.system_id)) return null;
  return <DragHandle label={noteLabel(note)} className={className} />;
}

// Nothing when the card holds its group's rows instead: "No entries." above
// rows would contradict them.
export function EmptyHint() {
  const { appendixCount } = useContext(SectionCardContext);
  if (appendixCount) return null;
  return <p className="text-xs text-text-faint">No entries.</p>;
}
