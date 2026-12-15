import ListCheckModal from "../../components/modals/ListCheckModal";

// Calculate & Review's pop-up: the three Calculate & Fix groups, a count per
// logic (app/services/review_summary.py, REVIEW_LOGICS). A count above 0
// opens that logic's own pop-up; 0 is greyed and does nothing. `parts` names
// a logic's numbers in the order they are shown; a logic without `parts`
// shows every number its counts carry (Data Completeness: one per tier).
export const REVIEW_GROUPS = [
  {
    label: "Calculate",
    rows: [
      { logic: "data_completeness", label: "Data Completeness" },
      { logic: "music_to_track", label: "Music To Track", parts: [["count", "anime"]] },
    ],
  },
  {
    label: "Runs",
    rows: [
      { logic: "uncast_characters", label: "Remove Uncast Characters", parts: [["count", "characters"]] },
      { logic: "orphan_seasonal_rows", label: "Seasonal Rows No Anime Holds", parts: [["count", "rows"]] },
      {
        logic: "covers",
        label: "Check & Download Covers",
        parts: [["missing", "missing"], ["not_linked", "not linked"], ["orphaned", "orphaned"]],
      },
      {
        logic: "alone_groups",
        label: "Single-Entry Groups",
        parts: [["franchise", "franchises"], ["series", "series"], ["collection", "collections"]],
      },
      {
        logic: "without_known_total",
        label: "Media Entries Without a Known Total",
        parts: [["finished", "finished"], ["not_finished", "not finished"]],
      },
      {
        logic: "mal_names_not_matched",
        label: "MAL Names Not Matched",
        parts: [["none_found", "none found"], ["several_found", "several found"]],
      },
      { logic: "free_games_with_list_price", label: "Free Games With a List Price", parts: [["count", "games"]] },
      {
        logic: "bought_copies_without_list_price",
        label: "Bought Copies Without a List Price",
        parts: [["count", "copies"]],
      },
      {
        logic: "not_needed_note_sections",
        label: "Not-Needed Note Sections With Rows",
        parts: [["count", "sections"]],
      },
      { logic: "duplicates", label: "Find Duplicates", parts: [["count", "duplicate groups"]] },
      { logic: "clean_orphans", label: "Clean Orphans", parts: [["count", "rows"]] },
    ],
  },
  {
    label: "Checks",
    rows: [
      ["without_franchise", "Media Entries and Series Without a Franchise"],
      ["franchises_without_type", "Franchises Without a Type"],
      ["empty_groups", "Empty Franchises and Series"],
      ["progress_above_total", "Progress Above Total"],
      ["book_totals", "Book Totals and Unit Rows"],
      ["values_not_on_list", "Values Not on Their List"],
      ["companies_without_igdb_link", "Companies on Games Without an IGDB Link"],
      ["relation_pair_rules", "Relations Breaking the Pair Rules"],
      ["order_steps_beyond_total", "Order Steps Beyond Their Total"],
      ["sequels_not_linked", "Sequels Not Linked"],
    ].map(([logic, label]) => ({ logic, label, parts: [["count", "rows"]] })),
  },
];

function CountButton({ n, label, onOpen, rowLabel }) {
  const open = n > 0;
  return (
    <button
      type="button"
      onClick={open ? onOpen : undefined}
      disabled={!open}
      aria-label={`${rowLabel}: ${n} ${label}`}
      className={`px-2 py-1 rounded-lg text-xs font-bold border transition ${
        open
          ? "border-brand/30 text-brand bg-brand-soft hover:border-brand/60"
          : "border-border text-text-faint bg-surface-2 opacity-60 cursor-default"
      }`}
    >
      {n} <span className="font-normal">{label}</span>
    </button>
  );
}

function Counts({ row, found, recounting, onOpen }) {
  if (recounting || found === undefined) {
    return <i className="fas fa-circle-notch fa-spin text-text-faint"></i>;
  }
  if (found.unreadable !== undefined) {
    return (
      <span className="text-xs font-bold text-warning" title={found.unreadable}>
        Sheet unreadable
      </span>
    );
  }
  if (found.error !== undefined) {
    return (
      <span className="text-xs font-bold text-danger" title={found.error}>
        Failed
      </span>
    );
  }
  const parts = row.parts ?? Object.keys(found).map((key) => [key, key]);
  return (
    <div className="flex flex-wrap justify-end gap-1.5">
      {parts.map(([key, label]) => (
        <CountButton
          key={key}
          n={found[key] ?? 0}
          label={label}
          rowLabel={row.label}
          onOpen={() => onOpen(row.logic)}
        />
      ))}
    </div>
  );
}

export default function ReviewSummaryModal({ counts, recounting = [], onOpen, onClose }) {
  return (
    <ListCheckModal title="Review summary" onClose={onClose} wide>
      {REVIEW_GROUPS.map((group) => (
        <section key={group.label} aria-label={group.label}>
          <h3 className="text-xs font-black text-text-faint mb-2">{group.label}</h3>
          <div className="divide-y divide-border border border-border rounded-xl">
            {group.rows.map((row) => (
              <div
                key={row.logic}
                className="flex items-center justify-between gap-3 px-3 py-2"
              >
                <span className="text-sm text-text">{row.label}</span>
                <Counts
                  row={row}
                  found={counts[row.logic]}
                  recounting={recounting.includes(row.logic)}
                  onOpen={onOpen}
                />
              </div>
            ))}
          </div>
        </section>
      ))}
    </ListCheckModal>
  );
}
