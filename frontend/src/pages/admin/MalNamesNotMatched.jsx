import { useState } from "react";
import { Link } from "react-router-dom";

import { fetchJson, jsonBody } from "../../api/client";
import { endpoints } from "../../api/endpoints";
import { useApiQuery } from "../../hooks/useApiQuery";
import { useToast } from "../../hooks/useToast";
import { ownerTypeLabel } from "../../config/mediaRegistry";
import ListCheckModal from "../../components/modals/ListCheckModal";

// MAL names not matched: each studio, author or illustrator a MAL fetch named
// and could not match, held by the fetch instead of created. Per row: Link to
// an existing studio or person - one of the candidates the fetch found, or
// any found by name here - or Create one. Either way the server credits it on
// the media entry and the row goes (app/services/domain/mal_unmatched.py).

const GROUPS = [
  { key: "none_found", heading: "None found" },
  { key: "several_found", heading: "Several found" },
];

const MATCHES_SHOWN = 8;

function entityName(entity) {
  return entity.display_name || entity.name_en || entity.name_cn || entity.name || "";
}

// The studios or people a name search offers, read once per kind.
function useEntities(target, enabled) {
  const url = target === "studio" ? endpoints.studio.list() : endpoints.person.list();
  return useApiQuery(["mal-name-link", target], url, { enabled }).data ?? [];
}

function LinkSearch({ row, busy, onLink }) {
  const [query, setQuery] = useState("");
  const entities = useEntities(row.target, query.trim().length > 0);
  const needle = query.trim().toLowerCase();
  const matches = needle
    ? entities
        .filter((e) => entityName(e).toLowerCase().includes(needle))
        .slice(0, MATCHES_SHOWN)
    : [];
  return (
    <div className="space-y-1">
      <input
        type="search"
        value={query}
        onChange={(e) => setQuery(e.target.value)}
        placeholder={row.target === "studio" ? "Find a studio" : "Find a person"}
        aria-label={`Find a ${row.target} for ${row.mal_name}`}
        className="w-full bg-surface border border-border-strong rounded-lg text-xs px-2 py-1"
      />
      {matches.map((entity) => (
        <LinkChoice
          key={entity.system_id}
          name={entityName(entity)}
          busy={busy}
          onLink={() => onLink(entity.system_id)}
        />
      ))}
    </div>
  );
}

function LinkChoice({ name, busy, onLink }) {
  return (
    <div className="flex items-center justify-between gap-2 text-xs">
      <span className="truncate">{name}</span>
      <button
        type="button"
        onClick={onLink}
        disabled={busy}
        aria-label={`Link to ${name}`}
        className="shrink-0 px-2 py-0.5 font-bold text-brand border border-brand/40 rounded hover:bg-brand-soft disabled:opacity-40"
      >
        Link
      </button>
    </div>
  );
}

function HeldName({ row, busy, onLink, onCreate }) {
  return (
    <li className="p-3 space-y-2">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0 text-xs text-text-muted">
          <p className="text-sm font-bold text-text truncate">
            {row.mal_link ? (
              <a href={row.mal_link} target="_blank" rel="noreferrer" className="hover:text-brand hover:underline">
                {row.mal_name}
              </a>
            ) : (
              row.mal_name
            )}
            {row.mal_id != null && (
              <span className="ml-2 font-mono font-normal text-text-faint">MAL {row.mal_id}</span>
            )}
          </p>
          <p className="truncate">
            <Link
              to={`/modify?id=${row.media.system_id}&type=${row.media.media_type}`}
              target="_blank"
              rel="noreferrer"
              className="hover:text-brand hover:underline"
            >
              {row.media.name}
            </Link>
            <span className="text-text-faint">
              {" "}· {ownerTypeLabel(row.media.media_type)} · {row.role_label}
            </span>
          </p>
        </div>
        <button
          type="button"
          onClick={onCreate}
          disabled={busy}
          aria-label={`Create ${row.mal_name}`}
          className="shrink-0 px-3 py-1 text-xs font-bold text-on-brand bg-brand rounded-lg hover:opacity-90 disabled:opacity-40"
        >
          Create
        </button>
      </div>
      {row.candidates.map((candidate) => (
        <LinkChoice
          key={candidate.system_id}
          name={candidate.name}
          busy={busy}
          onLink={() => onLink(candidate.system_id)}
        />
      ))}
      <LinkSearch row={row} busy={busy} onLink={onLink} />
    </li>
  );
}

export default function MalNamesNotMatchedModal({ result, onClose }) {
  const { showToast } = useToast();
  const [settled, setSettled] = useState(() => new Set());
  const [busy, setBusy] = useState(null);

  async function settle(row, url, body) {
    setBusy(row.id);
    try {
      const done = await fetchJson(url, { method: "POST", ...(body ? jsonBody(body) : {}) });
      setSettled((prev) => new Set(prev).add(row.id));
      showToast(
        "success",
        done.credited
          ? `${done.entity.name} credited on ${row.media.name}.`
          : `${done.entity.name} was already credited on ${row.media.name}.`,
      );
    } catch (e) {
      showToast(e.status === 409 ? "warning" : "error", e.message);
    } finally {
      setBusy(null);
    }
  }

  const groups = GROUPS.map((g) => ({
    ...g,
    rows: result[g.key].filter((row) => !settled.has(row.id)),
  })).filter((g) => g.rows.length > 0);

  return (
    <ListCheckModal title="MAL Names Not Matched" onClose={onClose} wide>
      {groups.length === 0 ? (
        <div className="text-center py-6">
          <i className="fas fa-check-circle text-4xl text-success block mb-3"></i>
          <p className="font-bold text-text-muted">Every name MAL gave was matched.</p>
        </div>
      ) : (
        groups.map((group) => (
          <section key={group.key} className="rounded-xl border border-border bg-surface-2">
            <h3 className="text-sm font-bold text-text border-b border-border p-3">
              {group.heading} ({group.rows.length})
            </h3>
            <ul className="divide-y divide-border">
              {group.rows.map((row) => (
                <HeldName
                  key={row.id}
                  row={row}
                  busy={busy !== null}
                  onLink={(targetId) =>
                    settle(row, endpoints.dataControl.linkMalName(row.id), { target_id: targetId })
                  }
                  onCreate={() => settle(row, endpoints.dataControl.createFromMalName(row.id))}
                />
              ))}
            </ul>
          </section>
        ))
      )}
    </ListCheckModal>
  );
}
