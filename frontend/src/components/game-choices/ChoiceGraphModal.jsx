// Frontend: the whole choice graph, in a popup.
//
// The card on the game page is a still preview; a story with forty items does
// not read at that size, so "View all" opens this - the AnnouncementModal
// pattern, wider. Pan, zoom and a minimap; Escape closes; the page behind does
// not scroll while it is open.
//
// TABS above the canvas: the main story, then one per named group (a side
// quest, say). Each tab is its own story; a connection never leaves its tab.
//
// Three columns. The canvas in the middle. A RIGHT RAIL, hidden or shown from
// the header, listing the tab's starts and endings: each expands in place,
// and "Show in graph" centres the canvas on it and selects it. And on the
// LEFT, a drawer that opens with whatever is selected or being written, and
// closes with its own button or a click on the empty canvas.
//
// Every item - a block, a choice or a condition - opens the same drawer and
// takes the same actions; only a block has a kind. What a viewer may do
// depends on two different permissions:
//   - everyone can open an item or a connection and read it, with the
//     viewer's own saves on it;
//   - a viewer holding self.personal_notes (`canMark`) marks an item done and
//     keeps a note of their own on it, behind its pen (Edit note) button;
//   - a catalogue admin (`isAdmin`, i.e. manage.catalog) edits the graph:
//     Edit, Add next, Insert before / after, Link, Unlink and Delete on an
//     item, Disconnect on a connection, the groups, and dragging from one
//     item's bottom handle onto another to connect them.
import { useEffect, useRef, useState } from "react";

import {
  useAddNextChoiceNode,
  useChoiceTree,
  useCreateChoiceEdge,
  useCreateChoiceGroup,
  useCreateChoiceNode,
  useDeleteChoiceEdge,
  useDeleteChoiceGroup,
  useDeleteChoiceNode,
  useInsertChoiceNode,
  usePatchChoiceGroup,
  usePatchChoiceNode,
  useSetChoiceMark,
  useUnlinkChoiceNode,
} from "../../api/mutations/useGameChoiceMutations";
import { Button, Eyebrow, eyebrowCls } from "../ui/primitives";
import ChoiceGraph from "./ChoiceGraph";
import {
  BLOCK_KINDS,
  ITEM_TYPES,
  blocksOfKind,
  edgesFrom,
  edgesInto,
  groupGraph,
  isBlock,
  itemLabel,
  itemsByLabel,
  saveLabel,
} from "./choiceGraphData";
import { useChoiceGraphView } from "./useChoiceGraphView";

const inputCls =
  "w-full border border-border-strong bg-surface text-text px-2 py-1.5 text-sm focus:outline-none focus:ring-2 focus:ring-brand";
const labelCls = eyebrowCls;
const linkCls = "text-left text-sm text-text-muted hover:text-brand";

const errorText = (e) => e?.message || "Could not reach the server.";

/** Runs one write, keeping its error for the form that asked for it. */
function useAction() {
  const [error, setError] = useState(null);
  const run = async (fn) => {
    setError(null);
    try {
      await fn();
      return true;
    } catch (e) {
      setError(errorText(e));
      return false;
    }
  };
  return { error, setError, run };
}

// --- Forms ------------------------------------------------------------------

function FormButtons({ busy, disabled, submitLabel, onCancel }) {
  return (
    <div className="flex justify-end gap-2">
      <Button type="button" size="sm" kind="ghost" onClick={onCancel}>
        Cancel
      </Button>
      <Button type="submit" size="sm" kind="primary" disabled={busy || disabled}>
        {submitLabel}
      </Button>
    </div>
  );
}

/**
 * An item's fields: type, a block's kind, title, description - and, on a new
 * item for a viewer who can mark, their own Done and note, saved with it.
 */
function ItemForm({ heading, initial, busy, error, submitLabel, withMine, onSubmit, onCancel }) {
  const [type, setType] = useState(initial?.type || "block");
  const [kind, setKind] = useState(initial?.kind || "part");
  const [title, setTitle] = useState(initial?.title || "");
  const [content, setContent] = useState(initial?.content || "");
  const [done, setDone] = useState(false);
  const [note, setNote] = useState("");
  const submit = (e) => {
    e.preventDefault();
    if (!title.trim()) return;
    onSubmit({
      item: {
        type,
        ...(type === "block" ? { kind } : {}),
        title: title.trim(),
        content: content.trim() || null,
      },
      mine: withMine ? { done, note: note.trim() || null } : null,
    });
  };
  return (
    <form onSubmit={submit} className="space-y-2">
      {heading ? <Eyebrow>{heading}</Eyebrow> : null}
      <div className="flex gap-2">
        <label className="block flex-1 space-y-1">
          <span className={labelCls}>Type</span>
          <select value={type} onChange={(e) => setType(e.target.value)} className={inputCls}>
            {ITEM_TYPES.map((t) => (
              <option key={t.key} value={t.key}>
                {t.label}
              </option>
            ))}
          </select>
        </label>
        {type === "block" ? (
          <label className="block flex-1 space-y-1">
            <span className={labelCls}>Kind</span>
            <select value={kind} onChange={(e) => setKind(e.target.value)} className={inputCls}>
              {BLOCK_KINDS.map((k) => (
                <option key={k.key} value={k.key}>
                  {k.label}
                </option>
              ))}
            </select>
          </label>
        ) : null}
      </div>
      <label className="block space-y-1">
        <span className={labelCls}>Title</span>
        <input
          autoFocus
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          className={inputCls}
        />
      </label>
      <label className="block space-y-1">
        <span className={labelCls}>Description</span>
        <textarea
          rows={3}
          value={content}
          onChange={(e) => setContent(e.target.value)}
          className={inputCls}
        />
      </label>
      {withMine ? (
        <div className="space-y-2 border-t border-border pt-2">
          <label className="flex items-center gap-2 text-sm text-text">
            <input
              type="checkbox"
              checked={done}
              onChange={(e) => setDone(e.target.checked)}
              className="accent-brand"
            />
            Done
          </label>
          <label className="block space-y-1">
            <span className={labelCls}>My note</span>
            <textarea
              rows={2}
              value={note}
              onChange={(e) => setNote(e.target.value)}
              placeholder="Only you see this"
              className={inputCls}
            />
          </label>
        </div>
      ) : null}
      {error ? <p className="text-xs text-danger">{error}</p> : null}
      <FormButtons
        busy={busy}
        disabled={!title.trim()}
        submitLabel={submitLabel}
        onCancel={onCancel}
      />
    </form>
  );
}

/** A select of items, grouped Start, Part, Ending, Choice, Condition. */
function ItemSelect({ label, nodes, value, onChange, disabled }) {
  return (
    <select
      aria-label={label}
      value={value}
      disabled={disabled}
      onChange={(e) => onChange(e.target.value)}
      className={inputCls}
    >
      <option value="">Pick an item</option>
      {itemsByLabel(nodes).map((group) => (
        <optgroup key={group.key} label={group.label}>
          {group.nodes.map((n) => (
            <option key={n.id} value={n.id}>
              {n.title}
            </option>
          ))}
        </optgroup>
      ))}
    </select>
  );
}

const SCOPES = [
  { key: "tree", label: "With what follows" },
  { key: "alone", label: "This item only" },
];

function ScopeSelect({ label, value, onChange, disabled }) {
  return (
    <label className="block space-y-1">
      <span className={labelCls}>{label}</span>
      <select
        value={value}
        disabled={disabled}
        onChange={(e) => onChange(e.target.value)}
        className={inputCls}
      >
        {SCOPES.map((s) => (
          <option key={s.key} value={s.key}>
            {s.label}
          </option>
        ))}
      </select>
    </label>
  );
}

// Link: one new connection between this item and another of its tab. Above
// (the default) leads from this item to the picked one; Below leads from the
// picked one to this item. Nothing else changes. An item it is already
// connected to that way is not offered.
const LINK_DIRECTIONS = [
  { key: "above", label: "Above" },
  { key: "below", label: "Below" },
];

/** The connection a Link makes, `{ from_node_id, to_node_id }`. */
export const linkConnection = (nodeId, direction, targetId) =>
  direction === "below"
    ? { from_node_id: targetId, to_node_id: nodeId }
    : { from_node_id: nodeId, to_node_id: targetId };

function LinkForm({ node, nodes, edges, busy, error, onSubmit, onCancel }) {
  const [direction, setDirection] = useState("above");
  const [target, setTarget] = useState("");
  const connected = new Set(
    direction === "below"
      ? edgesInto(edges, node.id).map((e) => e.from_node_id)
      : edgesFrom(edges, node.id).map((e) => e.to_node_id)
  );
  const targets = nodes.filter((n) => n.id !== node.id && !connected.has(n.id));
  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        if (target) onSubmit(linkConnection(node.id, direction, target));
      }}
      className="space-y-2"
    >
      <Eyebrow>Link</Eyebrow>
      <select
        aria-label="Direction"
        value={direction}
        onChange={(e) => {
          setDirection(e.target.value);
          setTarget("");
        }}
        className={inputCls}
      >
        {LINK_DIRECTIONS.map((d) => (
          <option key={d.key} value={d.key}>
            {d.label}
          </option>
        ))}
      </select>
      <ItemSelect label="Item" nodes={targets} value={target} onChange={setTarget} />
      {error ? <p className="text-xs text-danger">{error}</p> : null}
      <FormButtons busy={busy} disabled={!target} submitLabel="Link" onCancel={onCancel} />
    </form>
  );
}

// Unlink or Delete: with what follows (the default) or this item only, asked
// once more in place. With what follows reads the tree first, so the button
// says how many items it acts on. Not ConfirmModal: its own Escape listener
// would close this popup along with itself.
function ScopeConfirm({ gameId, node, verb, busy, error, onSubmit, onCancel }) {
  const [scope, setScope] = useState("tree");
  const tree = useChoiceTree(gameId, node.id, scope === "tree");
  const count = scope === "tree" ? tree.data?.node_ids?.length : 1;
  const noun = count === 1 ? "item" : "items";
  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        onSubmit(scope === "tree");
      }}
      className="space-y-2"
    >
      <Eyebrow>{verb}</Eyebrow>
      <ScopeSelect label={verb} value={scope} onChange={setScope} />
      {error ? <p className="text-xs text-danger">{error}</p> : null}
      <div className="flex justify-end gap-2">
        <Button type="button" size="sm" kind="ghost" onClick={onCancel}>
          Keep
        </Button>
        <Button type="submit" size="sm" kind="danger" disabled={busy || !count}>
          {count ? `${verb} ${count} ${noun}` : "Counting…"}
        </Button>
      </div>
    </form>
  );
}

// The viewer's own done box and note on one item. The box saves as it is
// ticked. The note reads as text until its pen (Edit note), and saves with Save. Both
// answer to `canMark` (self.personal_notes), never to manage.catalog: the
// note is the viewer's own, not the catalogue's. Keyed by the caller on the
// saved mark, so a refetch re-seeds it.
function MarkEditor({ id, mark, gameId }) {
  const setMark = useSetChoiceMark(gameId);
  const { error, setError, run } = useAction();
  const done = Boolean(mark?.done);
  const note = mark?.note || "";
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState(note);
  const save = (next) => run(() => setMark.mutateAsync({ id, done, note: note || null, ...next }));
  return (
    <div className="space-y-2 border-t border-border pt-3">
      <Eyebrow>Mine</Eyebrow>
      <label className="flex items-center gap-2 text-sm text-text">
        <input
          type="checkbox"
          checked={done}
          disabled={setMark.isPending}
          onChange={(e) => save({ done: e.target.checked })}
          className="accent-brand"
        />
        Done
      </label>
      {editing ? (
        <form
          className="space-y-2"
          onSubmit={async (e) => {
            e.preventDefault();
            if (await save({ note: draft.trim() || null })) setEditing(false);
          }}
        >
          <label className="block space-y-1">
            <span className={labelCls}>My note</span>
            <textarea
              autoFocus
              rows={3}
              value={draft}
              onChange={(e) => setDraft(e.target.value)}
              placeholder="Only you see this"
              className={inputCls}
            />
          </label>
          <FormButtons
            busy={setMark.isPending}
            submitLabel="Save"
            onCancel={() => {
              setError(null);
              setDraft(note);
              setEditing(false);
            }}
          />
        </form>
      ) : (
        <div className="space-y-1">
          <div className="flex items-center gap-2">
            <span className={labelCls}>My note</span>
            <button
              type="button"
              onClick={() => setEditing(true)}
              aria-label="Edit note"
              title="Edit note"
              className="text-xs text-text-faint hover:text-brand focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand"
            >
              <i className="fas fa-pen" aria-hidden="true"></i>
            </button>
          </div>
          {note ? (
            <p data-testid="my-note" className="whitespace-pre-wrap text-sm text-text">
              {note}
            </p>
          ) : (
            <p className="text-xs text-text-faint">No note.</p>
          )}
        </div>
      )}
      {error ? <p className="text-xs text-danger">{error}</p> : null}
    </div>
  );
}

function Description({ content }) {
  return content ? (
    <p className="whitespace-pre-wrap text-sm text-text">{content}</p>
  ) : (
    <p className="text-xs text-text-faint">No description.</p>
  );
}

/** Saves the viewer's own Done and note on a just-created item, if any. */
function useSaveMine(gameId) {
  const setMark = useSetChoiceMark(gameId);
  return async (id, mine) => {
    if (!id || !mine || (!mine.done && !mine.note)) return;
    await setMark.mutateAsync({ id, ...mine });
  };
}

// --- Panels -----------------------------------------------------------------

const ITEM_ACTIONS = [
  { key: "edit", label: "Edit" },
  { key: "next", label: "Add next" },
  { key: "before", label: "Insert before" },
  { key: "after", label: "Insert after" },
  { key: "link", label: "Link" },
  { key: "unlink", label: "Unlink" },
  { key: "delete", label: "Delete" },
];

function ItemPanel({ gameId, node, story, saves, mark, isAdmin, canMark, onOpen, onDeleted }) {
  const patch = usePatchChoiceNode(gameId);
  const addNext = useAddNextChoiceNode(gameId);
  const insert = useInsertChoiceNode(gameId);
  const link = useCreateChoiceEdge(gameId);
  const unlink = useUnlinkChoiceNode(gameId);
  const remove = useDeleteChoiceNode(gameId);
  const saveMine = useSaveMine(gameId);
  const { error, setError, run } = useAction();
  // null, or one of ITEM_ACTIONS' keys.
  const [mode, setMode] = useState(null);
  const switchMode = (next) => {
    setError(null);
    setMode(next);
  };
  const byId = new Map(story.nodes.map((n) => [n.id, n]));
  const nextItems = edgesFrom(story.edges, node.id)
    .map((e) => byId.get(e.to_node_id))
    .filter(Boolean);
  const fromItems = edgesInto(story.edges, node.id)
    .map((e) => byId.get(e.from_node_id))
    .filter(Boolean);

  // Creating next to this item: the new item, then the viewer's mark on it,
  // then the drawer moves to it.
  const create =
    (mutation, extra) =>
    async ({ item, mine }) => {
      let created = null;
      const ok = await run(async () => {
        created = await mutation.mutateAsync({ id: node.id, ...extra, ...item });
        await saveMine(created?.id, mine);
      });
      if (!ok) return;
      setMode(null);
      if (created?.id) onOpen({ type: "node", id: created.id });
    };
  const newKind = mode === "before" && isBlock(node) && node.kind === "start" ? "start" : "part";

  let form = null;
  if (mode === "edit") {
    form = (
      <ItemForm
        heading="Edit"
        initial={node}
        busy={patch.isPending}
        error={error}
        submitLabel="Save"
        onCancel={() => switchMode(null)}
        onSubmit={async ({ item }) => {
          if (await run(() => patch.mutateAsync({ id: node.id, data: item }))) setMode(null);
        }}
      />
    );
  } else if (mode === "next" || mode === "before" || mode === "after") {
    const heading = { next: "Add next", before: "Insert before", after: "Insert after" }[mode];
    form = (
      <ItemForm
        key={mode}
        heading={heading}
        initial={{ type: "block", kind: newKind }}
        busy={addNext.isPending || insert.isPending}
        error={error}
        submitLabel={heading}
        withMine={canMark}
        onCancel={() => switchMode(null)}
        onSubmit={mode === "next" ? create(addNext, {}) : create(insert, { position: mode })}
      />
    );
  } else if (mode === "link") {
    form = (
      <LinkForm
        node={node}
        nodes={story.nodes}
        edges={story.edges}
        busy={link.isPending}
        error={error}
        onCancel={() => switchMode(null)}
        onSubmit={async (body) => {
          if (await run(() => link.mutateAsync(body))) setMode(null);
        }}
      />
    );
  } else if (mode === "unlink") {
    form = (
      <ScopeConfirm
        gameId={gameId}
        node={node}
        verb="Unlink"
        busy={unlink.isPending}
        error={error}
        onCancel={() => switchMode(null)}
        onSubmit={async (withTree) => {
          if (await run(() => unlink.mutateAsync({ id: node.id, with_tree: withTree })))
            setMode(null);
        }}
      />
    );
  } else if (mode === "delete") {
    form = (
      <ScopeConfirm
        gameId={gameId}
        node={node}
        verb="Delete"
        busy={remove.isPending}
        error={error}
        onCancel={() => switchMode(null)}
        onSubmit={async (withTree) => {
          if (await run(() => remove.mutateAsync({ id: node.id, withTree }))) onDeleted();
        }}
      />
    );
  }

  const itemList = (label, items) =>
    items.length ? (
      <div className="space-y-1">
        <Eyebrow>{label}</Eyebrow>
        <ul className="space-y-0.5">
          {items.map((n) => (
            <li key={n.id}>
              <button
                type="button"
                onClick={() => onOpen({ type: "node", id: n.id })}
                className={linkCls}
              >
                {n.title}
              </button>
            </li>
          ))}
        </ul>
      </div>
    ) : null;

  return (
    <div className="space-y-3">
      <div>
        <Eyebrow>{itemLabel(node)}</Eyebrow>
        <h4 className="font-display text-lg font-semibold text-text">{node.title}</h4>
      </div>
      <Description content={node.content} />

      <div className="space-y-1">
        <Eyebrow>My saves here</Eyebrow>
        {saves.length ? (
          <ul className="space-y-0.5">
            {saves.map((s) => (
              <li key={s.system_id} className="text-sm text-text">
                {saveLabel(s)}
              </li>
            ))}
          </ul>
        ) : (
          <p className="text-xs text-text-faint">None of your saves is here.</p>
        )}
      </div>

      {itemList("Comes from", fromItems)}
      {itemList("Leads to", nextItems)}

      {canMark ? (
        <MarkEditor
          key={`${node.id}:${mark?.done}:${mark?.note}`}
          id={node.id}
          mark={mark}
          gameId={gameId}
        />
      ) : null}

      {isAdmin ? (
        <div className="space-y-3 border-t border-border pt-3">
          {form || (
            <div className="flex flex-wrap items-center gap-2">
              {ITEM_ACTIONS.map((a) => (
                <Button key={a.key} type="button" size="sm" onClick={() => switchMode(a.key)}>
                  {a.label}
                </Button>
              ))}
            </div>
          )}
        </div>
      ) : null}
    </div>
  );
}

function ConnectionPanel({ gameId, edge, story, isAdmin, onOpen, onDeleted }) {
  const remove = useDeleteChoiceEdge(gameId);
  const { error, run } = useAction();
  const item = (id) => {
    const n = story.nodes.find((x) => x.id === id);
    return n ? (
      <button
        type="button"
        onClick={() => onOpen({ type: "node", id })}
        className="text-text hover:text-brand"
      >
        {n.title}
      </button>
    ) : (
      "a missing item"
    );
  };
  return (
    <div className="space-y-3">
      <div>
        <Eyebrow>Connection</Eyebrow>
        <p className="text-sm text-text-muted">
          From {item(edge.from_node_id)} to {item(edge.to_node_id)}
        </p>
      </div>
      {isAdmin ? (
        <div className="space-y-2 border-t border-border pt-3">
          <Button
            type="button"
            size="sm"
            kind="danger"
            disabled={remove.isPending}
            onClick={async () => {
              if (await run(() => remove.mutateAsync(edge.id))) onDeleted();
            }}
          >
            Disconnect
          </Button>
          {error ? <p className="text-xs text-danger">{error}</p> : null}
        </div>
      ) : null}
    </div>
  );
}

// --- Tabs: the main story and the groups -------------------------------------

function GroupTabs({ gameId, groups, nodes, active, isAdmin, onPick }) {
  const create = useCreateChoiceGroup(gameId);
  const rename = usePatchChoiceGroup(gameId);
  const remove = useDeleteChoiceGroup(gameId);
  const { error, setError, run } = useAction();
  // null, "add", "rename" or "delete".
  const [mode, setMode] = useState(null);
  const [name, setName] = useState("");
  const activeGroup = groups.find((g) => g.id === active) || null;
  const count = activeGroup ? nodes.filter((n) => n.group_id === activeGroup.id).length : 0;
  const close = () => {
    setError(null);
    setMode(null);
  };
  const begin = (next, initialName = "") => {
    setName(initialName);
    setMode(next);
  };
  const tabCls = (on) =>
    `border-b-2 px-3 py-1.5 text-sm ${
      on ? "border-brand text-text" : "border-transparent text-text-muted hover:text-text"
    }`;
  const submitName = async (e) => {
    e.preventDefault();
    if (!name.trim()) return;
    if (mode === "add") {
      let created = null;
      const ok = await run(async () => {
        created = await create.mutateAsync({ name: name.trim() });
      });
      if (!ok) return;
      close();
      if (created?.id) onPick(created.id);
    } else if (
      await run(() => rename.mutateAsync({ id: activeGroup.id, data: { name: name.trim() } }))
    ) {
      close();
    }
  };

  let controls = null;
  if (mode === "add" || mode === "rename") {
    controls = (
      <form className="flex items-center gap-2" onSubmit={submitName}>
        <input
          autoFocus
          aria-label="Group name"
          value={name}
          onChange={(e) => setName(e.target.value)}
          className="border border-border-strong bg-surface px-2 py-1 text-sm text-text"
        />
        <Button type="submit" size="sm" kind="primary" disabled={!name.trim()}>
          {mode === "add" ? "Add group" : "Rename"}
        </Button>
        <Button type="button" size="sm" kind="ghost" onClick={close}>
          Cancel
        </Button>
      </form>
    );
  } else if (mode === "delete") {
    controls = (
      <span className="inline-flex items-center gap-1">
        <Button
          type="button"
          size="sm"
          kind="danger"
          disabled={remove.isPending}
          onClick={async () => {
            if (await run(() => remove.mutateAsync(activeGroup.id))) {
              close();
              onPick(null);
            }
          }}
        >
          Delete group and {count} {count === 1 ? "item" : "items"}
        </Button>
        <Button type="button" size="sm" kind="ghost" onClick={close}>
          Keep
        </Button>
      </span>
    );
  } else {
    controls = (
      <>
        <Button type="button" size="sm" kind="ghost" onClick={() => begin("add")}>
          + Group
        </Button>
        {activeGroup ? (
          <>
            <Button
              type="button"
              size="sm"
              kind="ghost"
              onClick={() => begin("rename", activeGroup.name)}
            >
              Rename group
            </Button>
            <Button type="button" size="sm" kind="ghost" onClick={() => begin("delete")}>
              Delete group
            </Button>
          </>
        ) : null}
      </>
    );
  }

  return (
    <div className="flex flex-wrap items-center gap-x-1 gap-y-2 border-b border-border px-6 shrink-0">
      <div role="tablist" aria-label="Stories" className="flex flex-wrap items-center">
        <button
          type="button"
          role="tab"
          aria-selected={active === null}
          onClick={() => onPick(null)}
          className={tabCls(active === null)}
        >
          Main story
        </button>
        {groups.map((g) => (
          <button
            key={g.id}
            type="button"
            role="tab"
            aria-selected={active === g.id}
            onClick={() => onPick(g.id)}
            className={tabCls(active === g.id)}
          >
            {g.name}
          </button>
        ))}
      </div>
      {isAdmin ? (
        <div className="ml-auto flex flex-wrap items-center gap-2 py-1">
          {controls}
          {error ? <p className="text-xs text-danger">{error}</p> : null}
        </div>
      ) : null}
    </div>
  );
}

// --- The right rail: starts and endings -------------------------------------

function RailItem({ node, mark, canMark, showDone, onShow }) {
  const [open, setOpen] = useState(false);
  const done = Boolean(mark?.done);
  return (
    <li data-testid={`rail-item-${node.id}`} className="border-b border-border last:border-b-0">
      <button
        type="button"
        aria-expanded={open}
        onClick={() => setOpen((v) => !v)}
        className="flex w-full items-center gap-2 py-1.5 text-left text-sm text-text hover:text-brand"
      >
        <i
          className={`fas fa-chevron-${open ? "down" : "right"} w-2.5 text-[9px] text-text-faint`}
          aria-hidden="true"
        ></i>
        <span className="min-w-0 flex-1 truncate">{node.title}</span>
        {showDone && done ? (
          <i className="fas fa-check text-xs text-brand" title="Done" aria-label="Done"></i>
        ) : null}
      </button>
      {open ? (
        <div className="space-y-2 pb-2 pl-4">
          <Description content={node.content} />
          {canMark ? (
            <>
              <p className="text-xs text-text-muted">{done ? "Done" : "Not done yet"}</p>
              {mark?.note ? (
                <p className="whitespace-pre-wrap text-xs text-text-muted">
                  <span className={labelCls}>My note </span>
                  {mark.note}
                </p>
              ) : null}
            </>
          ) : null}
          <Button type="button" size="sm" onClick={() => onShow(node.id)}>
            Show in graph
          </Button>
        </div>
      ) : null}
    </li>
  );
}

function RailSection({ label, nodes, marks, canMark, showDone, onShow }) {
  const [open, setOpen] = useState(true);
  return (
    <section className="space-y-1">
      <button
        type="button"
        aria-expanded={open}
        onClick={() => setOpen((v) => !v)}
        className="flex w-full items-center justify-between font-mono text-[10px] text-text-faint hover:text-text"
      >
        <span>
          {label} ({nodes.length})
        </span>
        <i className={`fas fa-chevron-${open ? "up" : "down"}`} aria-hidden="true"></i>
      </button>
      {open ? (
        nodes.length ? (
          <ul>
            {nodes.map((n) => (
              <RailItem
                key={n.id}
                node={n}
                mark={marks.get(n.id)}
                canMark={canMark}
                showDone={showDone}
                onShow={onShow}
              />
            ))}
          </ul>
        ) : (
          <p className="text-xs text-text-faint">None yet.</p>
        )
      ) : null}
    </section>
  );
}

// --- Modal ------------------------------------------------------------------

/**
 * The whole graph - header, tabs, drawer, canvas and the Starts & endings
 * rail - filling its container. The popup and the full page (ChoicesPage)
 * both draw this; `headerEnd` is what each puts at the header's right end
 * (the popup's Close, the page's way back).
 */
export function ChoiceGraphWorkspace({
  gameId,
  title,
  isAdmin = false,
  canMark = false,
  startAdding = false,
  titleId,
  headerEnd = null,
}) {
  const { query, graph, marks, saves, reloadNotes } = useChoiceGraphView(gameId);
  const createNode = useCreateChoiceNode(gameId);
  const createEdge = useCreateChoiceEdge(gameId);
  const saveMine = useSaveMine(gameId);
  // The tab: null is the main story, otherwise a group's id.
  const [tab, setTab] = useState(null);
  // What the drawer shows: null, {type: "add"}, {type: "node", id} or
  // {type: "edge", id} - a connection.
  const [panel, setPanel] = useState(startAdding && isAdmin ? { type: "add" } : null);
  const [railOpen, setRailOpen] = useState(true);
  // "Show in graph" requests; the nonce makes a repeat request a new one.
  const [focus, setFocus] = useState(null);
  const nonce = useRef(0);
  const add = useAction();
  const drag = useAction();

  const open = (next) => {
    add.setError(null);
    drag.setError(null);
    setPanel(next);
  };

  const groups = graph?.groups || [];
  // A tab whose group was deleted elsewhere falls back to the main story.
  const activeTab = tab && groups.some((g) => g.id === tab) ? tab : null;
  const story = groupGraph(graph, activeTab);
  const selected = panel?.type === "node" || panel?.type === "edge" ? panel : null;
  const panelNode =
    panel?.type === "node" ? (graph?.nodes || []).find((n) => n.id === panel.id) : null;
  const panelEdge =
    panel?.type === "edge" ? (graph?.edges || []).find((e) => e.id === panel.id) : null;

  const pickTab = (next) => {
    setTab(next);
    open(null);
  };

  const showInGraph = (id) => {
    open({ type: "node", id });
    nonce.current += 1;
    setFocus({ type: "node", id, nonce: nonce.current });
  };

  // A drag on the canvas: a connection between two items.
  const onConnect = (intent) =>
    drag.run(() => createEdge.mutateAsync({ from_node_id: intent.from, to_node_id: intent.to }));

  let panelBody = null;
  if (panel?.type === "add") {
    panelBody = (
      <ItemForm
        heading="New item"
        initial={{ type: "block", kind: story.nodes.length ? "part" : "start" }}
        busy={createNode.isPending}
        error={add.error}
        submitLabel="Add"
        withMine={canMark}
        onCancel={() => open(null)}
        onSubmit={async ({ item, mine }) => {
          let created = null;
          const ok = await add.run(async () => {
            created = await createNode.mutateAsync({ ...item, group_id: activeTab });
            await saveMine(created?.id, mine);
          });
          if (ok) open(created?.id ? { type: "node", id: created.id } : null);
        }}
      />
    );
  } else if (panelNode) {
    panelBody = (
      <ItemPanel
        key={panelNode.id}
        gameId={gameId}
        node={panelNode}
        story={groupGraph(graph, panelNode.group_id ?? null)}
        saves={saves.get(panelNode.id) || []}
        mark={marks.get(panelNode.id)}
        isAdmin={isAdmin}
        canMark={canMark}
        onOpen={open}
        onDeleted={() => {
          open(null);
          // Deleting items clears every save's link to them server-side.
          reloadNotes?.();
        }}
      />
    );
  } else if (panelEdge) {
    panelBody = (
      <ConnectionPanel
        key={panelEdge.id}
        gameId={gameId}
        edge={panelEdge}
        story={story}
        isAdmin={isAdmin}
        onOpen={open}
        onDeleted={() => open(null)}
      />
    );
  }

  return (
    <>
      <div className="px-6 py-3 border-b border-border flex justify-between items-center gap-3 shrink-0">
        <div className="min-w-0">
          <div className={eyebrowCls}>分歧 Choices</div>
          <h3 id={titleId} className="font-display text-xl font-semibold text-text truncate">
            {title || "Choices"}
          </h3>
        </div>
        <div className="flex items-center gap-2 shrink-0">
          {isAdmin ? (
            <Button type="button" size="sm" onClick={() => open({ type: "add" })}>
              Add block
            </Button>
          ) : null}
          <Button
            type="button"
            size="sm"
            kind="ghost"
            aria-pressed={railOpen}
            onClick={() => setRailOpen((v) => !v)}
          >
            Starts &amp; endings
          </Button>
          {headerEnd}
        </div>
      </div>

      {query.isSuccess ? (
        <GroupTabs
          gameId={gameId}
          groups={groups}
          nodes={graph?.nodes || []}
          active={activeTab}
          isAdmin={isAdmin}
          onPick={pickTab}
        />
      ) : null}

      <div className="flex flex-1 min-h-0">
        {panelBody ? (
          <aside
            aria-label="Details"
            className="w-80 max-w-[60%] shrink-0 overflow-y-auto border-r border-border bg-surface p-4"
          >
            <div className="mb-2 flex justify-end">
              <button
                type="button"
                onClick={() => open(null)}
                aria-label="Close panel"
                className="text-xs text-text-faint hover:text-text"
              >
                <i className="fas fa-xmark"></i>
              </button>
            </div>
            {panelBody}
          </aside>
        ) : null}

        <div className="relative flex-1 min-w-0 bg-surface-2">
          {query.isLoading ? (
            <p className="p-6 text-sm text-text-faint">Loading…</p>
          ) : query.isError ? (
            <p className="p-6 text-sm text-danger">
              Could not load the choices: {errorText(query.error)}
            </p>
          ) : story.nodes.length === 0 ? (
            <p className="p-6 text-sm text-text-faint">
              Nothing here yet.{isAdmin ? " Add the first block to start this story." : ""}
            </p>
          ) : (
            <ChoiceGraph
              key={activeTab || "main"}
              graph={story}
              marks={marks}
              saves={saves}
              interactive
              editable={isAdmin}
              selected={selected}
              focus={focus}
              onSelect={open}
              onConnect={onConnect}
              onPaneClick={() => {
                if (selected) open(null);
              }}
            />
          )}
          {isAdmin && story.nodes.length > 0 ? (
            <p className="pointer-events-none absolute left-3 top-3 max-w-[80%] font-mono text-[10px] text-text-faint">
              Drag from an item&apos;s bottom handle to another item to connect them; click an arrow
              to disconnect it
            </p>
          ) : null}
          {drag.error ? (
            <p
              role="alert"
              className="absolute bottom-3 left-3 border border-danger bg-surface px-2 py-1 text-xs text-danger"
            >
              {drag.error}
            </p>
          ) : null}
        </div>

        {railOpen ? (
          <aside
            aria-label="Starts and endings"
            className="w-64 max-w-[40%] shrink-0 space-y-4 overflow-y-auto border-l border-border bg-surface p-4"
          >
            <RailSection
              label="Starts"
              nodes={blocksOfKind(story.nodes, "start")}
              marks={marks}
              canMark={canMark}
              showDone={false}
              onShow={showInGraph}
            />
            <RailSection
              label="Endings"
              nodes={blocksOfKind(story.nodes, "ending")}
              marks={marks}
              canMark={canMark}
              showDone
              onShow={showInGraph}
            />
          </aside>
        ) : null}
      </div>
    </>
  );
}

/**
 * The graph in a popup over the game page. Escape or a click outside closes
 * it - a click that both starts and ends on the backdrop. A press inside that
 * is released outside, as selecting a field's text by dragging past the popup
 * is, closes nothing: its click lands on the backdrop, but it did not start
 * there. the page under it stops scrolling, and the cleanup gives the scroll
 * back however the popup goes away, a route change included.
 */
export default function ChoiceGraphModal({ onClose, ...props }) {
  const pressedOnBackdrop = useRef(false);
  useEffect(() => {
    const onKeyDown = (e) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [onClose]);
  useEffect(() => {
    const previous = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      document.body.style.overflow = previous;
    };
  }, []);

  return (
    <div
      className="fixed inset-0 z-[90] flex items-center justify-center bg-black/60 transition-opacity"
      onMouseDown={(e) => {
        pressedOnBackdrop.current = e.target === e.currentTarget;
      }}
      onClick={(e) => {
        const fromBackdrop = pressedOnBackdrop.current && e.target === e.currentTarget;
        pressedOnBackdrop.current = false;
        if (fromBackdrop) onClose();
      }}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="choice-graph-modal-title"
        className="bg-surface border border-border shadow-xl w-[95vw] max-w-7xl h-[90vh] flex flex-col overflow-hidden m-4"
      >
        <ChoiceGraphWorkspace
          {...props}
          titleId="choice-graph-modal-title"
          headerEnd={
            <button
              type="button"
              onClick={onClose}
              aria-label="Close"
              className="text-text-faint hover:text-text transition px-1.5 py-1 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand"
            >
              <i className="fas fa-times"></i>
            </button>
          }
        />
      </div>
    </div>
  );
}
