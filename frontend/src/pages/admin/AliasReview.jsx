// Frontend: page component file for AliasReview - the source values no alias
// resolves yet.
//
// Every genre, theme, mode and platform MAL, TMDB and IGDB return for a
// non-gated entry is recorded against it; one that no alias resolves for the
// entry's type is pending, and is listed here by source and kind with the
// entries it was seen on. Each value takes one of three actions, every one
// previewed before it is confirmed (app/services/domain/alias_review.py):
//
//   Map         alias it to existing options; the recorded entries are
//               tagged, and an option is offered on their types if it was not;
//   New option  create the option in a category, then map to it;
//   Block       it becomes nothing on the chosen types; the tags its aliases
//               gave there are removed.
//
// manage.options, the key /api/aliases asks: super and the admin. The rules
// are docs/systems/aliases.md.
import { useMemo, useState } from "react";
import { Link } from "react-router-dom";

import { endpoints } from "../../api/endpoints";
import {
  useAliasPending,
  useBlockAlias,
  useMapAlias,
  useNewOptionAlias,
} from "../../api/mutations/useAliasReview";
import {
  AliasTypePicker,
  aliasTypesFor,
  orderedTypes,
  typesLabel,
} from "../../components/forms/AliasPicker";
import { inputCls } from "../../components/forms/FormField";
import MediaLoadingState from "../../components/layout/MediaLoadingState";
import ConfirmModal from "../../components/modals/ConfirmModal";
import { Button, Chip, Eyebrow } from "../../components/ui/primitives";
import { mediaTypeLabel } from "../../config/mediaRegistry";
import { useApiQuery } from "../../hooks/useApiQuery";
import { useToast } from "../../hooks/useToast";
import {
  categoriesForKind,
  defaultCategory,
  pendingSections,
  previewLines,
  reviewSourcesFor,
  SOURCE_LABELS,
} from "../../lib/aliasReview";
import { formatRequestDate } from "../../lib/requests";

const ACTION_LABELS = { map: "Map", new: "New option", block: "Block" };

// The form's starting types. Map and New option cover every type unless the
// value is blocked somewhere, when they start at the types it is pending on -
// a mapping that covers a blocked type is refused. Block starts at the types
// it is pending on.
function startingTypes(action, group) {
  if (action === "block" || group.blocked_types.length) return orderedTypes(group.media_types);
  return [];
}

function ActionForm({ action, group, options, form, setForm }) {
  const categories = categoriesForKind(group.kind, group.source);
  // A block is per value, on any type; an alias only on the types its
  // category is on, and a category on one type has none to choose.
  const mediaTypes = action === "block" ? undefined : aliasTypesFor(form.category);
  const inCategory = options.filter((o) => o.category === form.category);

  function toggleOption(id) {
    const chosen = new Set(form.optionIds);
    if (chosen.has(id)) chosen.delete(id);
    else chosen.add(id);
    setForm({ ...form, optionIds: [...chosen] });
  }

  return (
    <div className="space-y-3 text-sm">
      {action !== "block" && (
        <label className="block">
          <Eyebrow as="span">Category</Eyebrow>
          <select
            className={inputCls}
            aria-label="Category"
            value={form.category}
            onChange={(e) => {
              const allowed = aliasTypesFor(e.target.value);
              const sources = reviewSourcesFor(e.target.value, group.source);
              setForm({
                ...form,
                category: e.target.value,
                source: sources.includes(form.source) ? form.source : sources[0],
                optionIds: [],
                mediaTypes: form.mediaTypes.filter((t) => allowed.includes(t)),
              });
            }}
          >
            {categories.map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>
        </label>
      )}
      {action !== "block" && (
        <label className="block">
          <Eyebrow as="span">Source</Eyebrow>
          <select
            className={inputCls}
            aria-label="Source"
            value={form.source}
            onChange={(e) => setForm({ ...form, source: e.target.value })}
          >
            {reviewSourcesFor(form.category, group.source).map((s) => (
              <option key={s} value={s}>
                {SOURCE_LABELS[s] ?? s}
              </option>
            ))}
          </select>
        </label>
      )}

      {action === "map" && (
        <fieldset>
          <Eyebrow as="legend">Options</Eyebrow>
          {inCategory.length === 0 ? (
            <p className="text-xs text-text-faint">{form.category} holds no value yet.</p>
          ) : (
            <div className="max-h-48 overflow-y-auto border border-border p-2 grid grid-cols-2 gap-1">
              {inCategory.map((o) => (
                <label key={o.system_id} className="flex items-center gap-2">
                  <input
                    type="checkbox"
                    checked={form.optionIds.includes(o.system_id)}
                    onChange={() => toggleOption(o.system_id)}
                  />
                  <span>{o.value}</span>
                </label>
              ))}
            </div>
          )}
        </fieldset>
      )}

      {action === "new" && (
        <label className="block">
          <Eyebrow as="span">Value</Eyebrow>
          <input
            className={inputCls}
            aria-label="New value"
            value={form.optionValue}
            onChange={(e) => setForm({ ...form, optionValue: e.target.value })}
          />
        </label>
      )}

      <div>
        {(mediaTypes === undefined || mediaTypes.length > 1) && (
          <>
            <Eyebrow>{action === "block" ? "Blocked on" : "Media types"}</Eyebrow>
            <AliasTypePicker
              types={form.mediaTypes}
              onChange={(types) => setForm({ ...form, mediaTypes: types })}
              label="Action media types"
              allowEmpty={action !== "block"}
              mediaTypes={mediaTypes}
            />
          </>
        )}
        {group.blocked_types.length > 0 && (
          <p className="text-xs text-text-faint mt-1">
            Blocked on {group.blocked_types.join(", ")}
          </p>
        )}
      </div>
    </div>
  );
}

function ValueRow({ group, onAction }) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <tr data-testid="alias-pending-row" className="border-b border-border align-top">
        <td className="px-3 py-2 font-bold text-text">{group.value}</td>
        <td className="px-3 py-2">
          <button
            type="button"
            onClick={() => setOpen((o) => !o)}
            aria-expanded={open}
            className="text-brand hover:text-brand-hover font-mono text-xs"
          >
            {group.entry_count} {group.entry_count === 1 ? "entry" : "entries"}
          </button>
        </td>
        <td className="px-3 py-2">
          <div className="flex flex-wrap gap-1">
            {group.media_types.map((t) => (
              <Chip key={t}>{mediaTypeLabel(t)}</Chip>
            ))}
          </div>
        </td>
        <td className="px-3 py-2 whitespace-nowrap font-mono text-xs text-text-faint">
          {formatRequestDate(group.last_seen_at)}
        </td>
        <td className="px-3 py-2">
          <div className="flex flex-wrap justify-end gap-2">
            <Button size="sm" onClick={() => onAction("map", group)}>
              Map
            </Button>
            <Button size="sm" onClick={() => onAction("new", group)}>
              New option
            </Button>
            <Button size="sm" kind="danger" onClick={() => onAction("block", group)}>
              Block
            </Button>
          </div>
        </td>
      </tr>
      {open && (
        <tr className="border-b border-border bg-surface-2">
          <td colSpan={5} className="px-3 py-2">
            <ul className="flex flex-wrap gap-x-4 gap-y-1 text-sm">
              {group.entries.map((e) => (
                <li key={e.media_id}>
                  <span className="font-mono text-[10px] text-text-faint mr-1">
                    {mediaTypeLabel(e.media_type)}
                  </span>
                  {e.nav_path ? (
                    <Link to={e.nav_path} className="text-text hover:text-brand">
                      {e.display_name || "Untitled"}
                    </Link>
                  ) : (
                    e.display_name
                  )}
                </li>
              ))}
            </ul>
          </td>
        </tr>
      )}
    </>
  );
}

export default function AliasReview() {
  const { showToast } = useToast();
  const { data: pending, isLoading, error } = useAliasPending();
  const { data: options } = useApiQuery(["options", "alias-review"], endpoints.options.list(), {
    params: { limit: 5000 },
  });
  const mapAlias = useMapAlias();
  const newOption = useNewOptionAlias();
  const blockAlias = useBlockAlias();
  const sections = useMemo(() => pendingSections(pending), [pending]);

  // { action, group, form } while the form is open; `preview` once the
  // server has said what the action would change.
  const [active, setActive] = useState(null);
  const [preview, setPreview] = useState(null);

  function open(action, group) {
    const category = defaultCategory(group.kind, group.media_types);
    setPreview(null);
    setActive({
      action,
      group,
      form: {
        category,
        source: reviewSourcesFor(category, group.source)[0],
        optionIds: [],
        optionValue: group.value,
        mediaTypes: startingTypes(action, group),
      },
    });
  }

  function request(preview) {
    const { action, group, form } = active;
    if (action === "map") {
      return [
        mapAlias,
        {
          source: form.source,
          kind: group.kind,
          value: group.value,
          option_ids: form.optionIds,
          media_types: form.mediaTypes,
          preview,
        },
      ];
    }
    if (action === "new") {
      return [
        newOption,
        {
          source: form.source,
          kind: group.kind,
          value: group.value,
          category: form.category,
          option_value: form.optionValue,
          media_types: form.mediaTypes,
          preview,
        },
      ];
    }
    return [
      blockAlias,
      { source: group.source, value: group.value, media_types: form.mediaTypes, preview },
    ];
  }

  async function askPreview() {
    const [mutation, body] = request(true);
    try {
      setPreview(await mutation.mutateAsync(body));
    } catch (err) {
      showToast("error", err.message || "Preview failed");
    }
  }

  async function confirm() {
    const [mutation, body] = request(false);
    try {
      await mutation.mutateAsync(body);
      showToast("success", `${ACTION_LABELS[active.action]}: '${active.group.value}' done`);
      setActive(null);
      setPreview(null);
    } catch (err) {
      showToast("error", err.message || "Action failed");
    }
  }

  const busy = mapAlias.isPending || newOption.isPending || blockAlias.isPending;
  const total = pending?.length ?? 0;

  return (
    <div className="max-w-[90rem] mx-auto px-4 sm:px-6 lg:px-8 py-8 w-full space-y-6">
      <header className="border-b border-border pb-4 flex items-baseline gap-3">
        <h1 className="font-display text-4xl font-semibold text-text leading-none">
          Alias Review
        </h1>
        {!isLoading && <Eyebrow>{total} pending</Eyebrow>}
      </header>

      {isLoading || error ? (
        <MediaLoadingState
          isLoading={isLoading}
          error={error}
          loadingText="Loading pending values..."
          errorTitle="Error loading pending values."
        />
      ) : total === 0 ? (
        <p className="text-sm text-text-muted">
          Nothing is pending. Every value a source has returned is mapped or
          blocked.
        </p>
      ) : (
        sections.map((section) => (
          <section key={section.key} aria-label={section.label} className="space-y-2">
            <h2 className="flex items-baseline gap-3">
              <span className="font-display text-xl font-semibold text-text">
                {section.label}
              </span>
              <Eyebrow>{section.values.length}</Eyebrow>
            </h2>
            <div className="overflow-x-auto border border-border">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-border bg-surface-2 text-left">
                    <th className="px-3 py-2"><Eyebrow>Value</Eyebrow></th>
                    <th className="px-3 py-2 w-28"><Eyebrow>Seen on</Eyebrow></th>
                    <th className="px-3 py-2"><Eyebrow>Types</Eyebrow></th>
                    <th className="px-3 py-2 w-40"><Eyebrow>Last seen</Eyebrow></th>
                    <th className="px-3 py-2 w-72"><span className="sr-only">Actions</span></th>
                  </tr>
                </thead>
                <tbody>
                  {section.values.map((group) => (
                    <ValueRow
                      key={`${group.source}:${group.kind}:${group.value}`}
                      group={group}
                      onAction={open}
                    />
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        ))
      )}

      {active && !preview && (
        <ConfirmModal
          title={`${ACTION_LABELS[active.action]} ${active.group.source} '${active.group.value}'`}
          confirmLabel="Preview"
          busy={busy}
          onConfirm={askPreview}
          onCancel={() => setActive(null)}
        >
          <ActionForm
            action={active.action}
            group={active.group}
            options={options ?? []}
            form={active.form}
            setForm={(form) => setActive({ ...active, form })}
          />
        </ConfirmModal>
      )}

      {active && preview && (
        <ConfirmModal
          title={`${ACTION_LABELS[active.action]} ${active.group.source} '${active.group.value}'`}
          confirmLabel={ACTION_LABELS[active.action]}
          danger={active.action === "block"}
          busy={busy}
          onConfirm={confirm}
          onCancel={() => setPreview(null)}
        >
          <p className="text-sm text-text mb-2">
            {active.action === "block" ? "Blocked on" : "Covers"}{" "}
            {typesLabel(preview.media_types)}
          </p>
          <ul className="text-sm text-text-muted list-disc pl-5 space-y-1">
            {previewLines(preview).map((line) => (
              <li key={line}>{line}</li>
            ))}
          </ul>
        </ConfirmModal>
      )}
    </div>
  );
}
