// Frontend: read-only renderer for one order's steps.
//
// Used in two places at two densities: compact inside the Franchise/Collection
// page tab, roomy on the standalone /order/:id page. Guests see it too,
// so nothing here writes - except the follower's own skip mark, drawn beside
// each step only when the page passes `skips` (the order's page does, for a
// viewer who follows the order).
//
// A step's list status is the viewer's own, so it is drawn only for a holder
// of self.list (useViewScope().ownData), at the far right of the row. The
// standalone page also passes `colourCoded`, which tints the status and
// importance chips (config/orderColors.js, design rule 5's third
// exception); the franchise and collection tab keeps them in ink.
import { useMemo, useState } from "react";
import { Link } from "react-router-dom";

import { ADMIN_TABS } from "../../config/adminTabs";
import { MEDIA_CONFIG } from "../../config/mediaRegistry";
import { IMPORTANCE_CHIPS, statusChip } from "../../config/orderColors";
import { useViewScope } from "../../hooks/useViewScope";
import { getCoverUrl, FALLBACK_SVG, focusStyle, thumbUrl } from "../../lib/covers";
import { Chip, ClearAllButton, Eyebrow } from "../ui/primitives";
import LazyImage from "../ui/LazyImage";
import SkipToggle from "./SkipToggle";

// The one map of a step's type to its name; the editor reads it too.
export const TYPE_LABELS = {
  anime: "Anime",
  "anime-movie": "Anime Movie",
  movie: "Movie",
  "tv-show": "TV Show",
  cartoon: "Cartoon",
  manga: "Manga",
  book: "Book",
  comic: "Comic",
  game: "Game",
  "h-comic": "H-Comic",
  "h-game": "H-Game",
  hentai: "Hentai",
};

// Types a step always covers whole, so an admin is never offered a from/to.
// A movie is one sitting; a hentai step names the entry, never a range of
// its episodes; manga and books are stepped through as a unit here rather than by
// chapter; a game or h-game step names the work, never a range of it, as the
// backend's order resolver has it. Anything not listed - including a
// null media_type - keeps the inputs, so an unrecognised type loses no
// control.
const WHOLE_ONLY_TYPES = new Set([
  "movie",
  "anime-movie",
  "manga",
  "book",
  "game",
  "h-comic",
  "h-game",
  "hentai",
]);

export const supportsEpisodeRange = (mediaType) =>
  !WHOLE_ONLY_TYPES.has(mediaType);

// What a step's range counts in, for the refusal below; a comic run counts
// issues. Mirrors RANGE_UNITS in app/services/domain/order.py.
const RANGE_UNIT_WORDS = { comic: "issue" };

/**
 * Why a step's range is refused, or null - the server's refusal, word for
 * word (step_range_problem in app/services/domain/order.py). `start` and
 * `end` are numbers or blank ("" / null); `total` is the media entry's
 * episode or issue total, null when unknown, which sets no limit.
 */
export function rangeProblem(mediaType, start, end, total) {
  const from = start === "" || start == null ? null : Number(start);
  const to = end === "" || end == null ? null : Number(end);
  if (from == null && to == null) return null;
  if (!supportsEpisodeRange(mediaType)) {
    return "A step of this media type covers the whole media entry and takes no range.";
  }
  if (from != null && to != null && to < from) {
    return "A step's range cannot end before it starts.";
  }
  if (total != null && [from, to].some((v) => v != null && v > total)) {
    const unit = RANGE_UNIT_WORDS[mediaType] || "episode";
    return `A step's range cannot go past the media entry's last ${unit} (${total}).`;
  }
  return null;
}

// The unit a step's from/to pair is counted in. Manga and books store chapter
// numbers, a comic run stores issue numbers, and everything else stores
// episodes. An unlisted or null type falls back to "Ep", matching the label
// those steps have always carried.
const RANGE_UNITS = { manga: "Ch", book: "Ch", comic: "#" };

/** "Ep 1-10", "Ep 5", "Ch 1-40", "# 1-12" — or nothing when the step is the whole entry. */
export function rangeLabel(item) {
  if (item.ep_start == null && item.ep_end == null) return null;
  const unit = RANGE_UNITS[item.media_type] || "Ep";
  if (item.ep_start != null && item.ep_end != null) {
    return item.ep_start === item.ep_end
      ? `${unit} ${item.ep_start}`
      : `${unit} ${item.ep_start}-${item.ep_end}`;
  }
  return item.ep_start != null
    ? `${unit} ${item.ep_start}+`
    : `${unit} up to ${item.ep_end}`;
}

/**
 * Describes an order's scope from the media types its steps use.
 *
 * `short` is for tight spots (a <select> option, a list subtitle); `full`
 * names the types and is used where there is room. Returns null for an empty
 * order, which has no scope to describe yet.
 */
// Icons come from the admin tab registry rather than a second hand-kept map,
// so a media type looks the same here as everywhere else in the app.
const TYPE_ICONS = Object.fromEntries(ADMIN_TABS.map((t) => [t.key, t.icon]));

export function mediaScope(mediaTypes) {
  const types = mediaTypes || [];
  if (types.length === 0) return null;

  const chips = types.map((t) => ({
    slug: t,
    label: TYPE_LABELS[t] || t,
    icon: TYPE_ICONS[t] || "fa-circle",
  }));

  if (types.length === 1) {
    return {
      cross: false,
      icon: chips[0].icon,
      short: `${chips[0].label} only`,
      full: `${chips[0].label} only`,
      chips,
    };
  }
  return {
    cross: true,
    // Reads as "several stacked types"; exists in both FontAwesome 5 and 6,
    // which this project mixes.
    icon: "fa-layer-group",
    short: "Cross-type",
    full: `Cross-type · ${chips.map((c) => c.label).join(" · ")}`,
    chips,
  };
}

/**
 * The scope rendered as its own line, meant to sit directly above an order's
 * title so it reads before the name rather than competing with the other
 * badges below it.
 */
export function MediaScopeLine({ mediaTypes, className = "", short = false }) {
  const scope = mediaScope(mediaTypes);
  if (!scope) return null;

  // Compact form for a row subtitle, where the per-type chips would not fit.
  if (short) {
    return <Eyebrow as="span" className={className}>{scope.short}</Eyebrow>;
  }

  return (
    <Eyebrow as="p" className={`flex flex-wrap items-center gap-1.5 ${className}`}>
      {scope.cross ? (
        <>
          Cross-type
          <span aria-hidden="true">·</span>
          {scope.chips.map((c) => (
            <span key={c.slug} className="text-text-muted">
              {c.label}
            </span>
          ))}
        </>
      ) : (
        scope.full
      )}
    </Eyebrow>
  );
}

// One type pill. Drawn as the dashboard's type filter draws its pills, so a
// type filter looks the same wherever the app offers one.
const typePillClass = (active) =>
  `px-2.5 py-1 border font-mono text-[11px] transition-colors ${
    active
      ? "border-brand text-brand"
      : "border-border text-text-faint hover:text-text hover:border-border-strong"
  }`;

/**
 * The scope line as a control: a cross-type order's types become toggle pills
 * that narrow the guide to one type, with "All" undoing it. A single-type
 * order has nothing to narrow, so its one type is drawn as a static pill in
 * the selected style - the same component, with no control in it.
 *
 * `value` is the slug picked, or null for every step; clicking the picked
 * type again returns to null, as the dashboard's pills do.
 */
export function MediaTypeFilter({ mediaTypes, value, onChange, className = "" }) {
  const scope = mediaScope(mediaTypes);
  if (!scope) return null;

  if (!scope.cross) {
    return (
      <div
        className={`flex flex-wrap items-center gap-2 ${className}`}
        data-testid="order-type-scope"
      >
        <Eyebrow as="span" className="mr-1">Single-type</Eyebrow>
        <span className={typePillClass(true)}>{scope.chips[0].label}</span>
      </div>
    );
  }

  return (
    <div
      role="group"
      aria-label="Filter steps by type"
      className={`flex flex-wrap items-center gap-2 ${className}`}
      data-testid="order-type-scope"
    >
      <Eyebrow as="span" className="mr-1">Cross-type</Eyebrow>
      {[{ slug: null, label: "All" }, ...scope.chips].map((c) => {
        const active = value === c.slug;
        return (
          <button
            key={c.slug ?? "all"}
            type="button"
            aria-pressed={active}
            onClick={() => onChange(active || c.slug === null ? null : c.slug)}
            className={`${typePillClass(active)} focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand`}
          >
            {c.label}
          </button>
        );
      })}
    </div>
  );
}

/**
 * "Ep. Special 0", "Ep. Special 17.5A" — the episode a special sits at, a
 * label shown as written, not a count. It arrives as text; this tests for null
 * rather than falsiness all the same. Anime is the only type with the column.
 */
export function specialLabel(item) {
  if (item.ep_special == null) return null;
  return `Ep. Special ${item.ep_special}`;
}

/**
 * Folds a flat step list into the blocks a page draws: part boxes and the
 * loose runs between them.
 *
 * Parts do not sort the guide — reading order is the server's, and a part is
 * whichever run of *adjacent* steps shares a section_id. The backend keeps
 * those runs unbroken, so one part is always one box.
 *
 * Step numbers run 1..N across the whole guide, never restarting inside a
 * part: the reader counts steps, not steps-within-a-part.
 *
 * A step naming a part that is not in `sections` — a deleted part, or a
 * hand-edited Sheets restore pointing at another order's — falls into a loose
 * run rather than vanishing, so an admin can see it and fix it.
 *
 * `includeEmpty` adds a box for a part that holds no steps yet, placed by its
 * own `position` in the same stream as the items. The editor needs those (you
 * have to be able to drop the first step into a new part); the guide does not,
 * since an empty part has nothing to wrap.
 *
 * `numberOf` overrides the 1..N count with a number of the caller's choosing -
 * the guide passes each step's place in the whole order when a type filter
 * narrows it, so a filtered step keeps the number it has unfiltered.
 */
export function buildBlocks(
  items,
  sections,
  { includeEmpty = false, numberOf } = {}
) {
  const byId = new Map((sections || []).map((s) => [s.system_id, s]));
  const rows = items || [];

  const blocks = [];
  const filled = new Set();
  let number = 0;

  const push = (block) => {
    blocks.push(block);
    return block;
  };

  // Parts with no steps, in stream order, drained as the items pass them by.
  const empties = includeEmpty
    ? (sections || [])
        .filter((s) => !rows.some((i) => i.section_id === s.system_id))
        .sort(
          (a, b) =>
            (a.position ?? Number.MAX_SAFE_INTEGER) -
            (b.position ?? Number.MAX_SAFE_INTEGER)
        )
    : [];
  let nextEmpty = 0;

  for (const item of rows) {
    // An empty part sits wherever its position falls among the steps, which is
    // where the admin created it.
    while (
      nextEmpty < empties.length &&
      (empties[nextEmpty].position ?? Number.MAX_SAFE_INTEGER) <=
        (item.position ?? Number.MAX_SAFE_INTEGER)
    ) {
      const section = empties[nextEmpty++];
      filled.add(section.system_id);
      push({ kind: "part", key: `part-${section.system_id}`, section, rows: [] });
    }

    const section = item.section_id ? byId.get(item.section_id) : null;
    const last = blocks[blocks.length - 1];
    number += 1;
    const row = { item, number: numberOf ? numberOf(item) : number };

    if (section) {
      if (last?.kind === "part" && last.section.system_id === section.system_id) {
        last.rows.push(row);
      } else {
        filled.add(section.system_id);
        push({
          kind: "part",
          key: `part-${section.system_id}`,
          section,
          rows: [row],
        });
      }
    } else if (last?.kind === "loose") {
      last.rows.push(row);
    } else {
      push({ kind: "loose", key: `loose-${blocks.length}`, rows: [row] });
    }
  }

  // Anything anchored past the last step, plus every empty part when the guide
  // has no steps at all.
  for (let i = nextEmpty; i < empties.length; i += 1) {
    const section = empties[i];
    if (filled.has(section.system_id)) continue;
    push({ kind: "part", key: `part-${section.system_id}`, section, rows: [] });
  }

  return blocks;
}

function entryPath(item) {
  const navPath = MEDIA_CONFIG[item.media_type]?.navPath;
  return navPath ? `${navPath}/${item.entry_id}` : null;
}

// The importance chip. Normal has none either way; uncoloured, Essential and
// Recommended are ink and Optional the muted tone, as the tab draws them.
function ImportanceChip({ importance, colourCoded }) {
  if (!["Essential", "Recommended", "Optional"].includes(importance)) return null;
  if (colourCoded) {
    return <Chip hue={IMPORTANCE_CHIPS[importance]}>{importance}</Chip>;
  }
  return <Chip tone={importance === "Optional" ? "muted" : "ink"}>{importance}</Chip>;
}

function StepRow({ item, index, roomy, showStatus, colourCoded, skips }) {
  const label = rangeLabel(item);
  const special = specialLabel(item);
  const path = entryPath(item);

  // A deleted entry leaves the step behind on purpose, so it stays visible and
  // can be removed rather than silently vanishing from the guide.
  if (item.missing) {
    return (
      <li className="flex items-center gap-3 py-3 px-3 border border-dashed border-border-strong bg-surface-2">
        <span className="w-7 h-7 shrink-0 border border-border-strong text-text-faint font-mono text-xs flex items-center justify-center">
          {index}
        </span>
        <span className="text-sm text-text-muted">Entry no longer exists</span>
      </li>
    );
  }

  const body = (
    <>
      <span
        className={`shrink-0 border border-brand text-brand font-display font-bold flex items-center justify-center ${
          roomy ? "w-9 h-9 text-base" : "w-7 h-7 text-sm"
        }`}
      >
        {index}
      </span>

      <div
        className={`shrink-0 overflow-hidden bg-surface-2 border border-border ${
          roomy ? "w-14 h-20" : "w-10 h-14"
        }`}
      >
        <LazyImage
          src={thumbUrl(getCoverUrl(item.cover_image_file))}
          alt=""
          onError={(e) => {
            e.currentTarget.src = FALLBACK_SVG;
          }}
          className="h-full w-full object-cover"
          style={focusStyle(item.cover_image_focus)}
        />
      </div>

      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-center gap-1.5">
          <span
            className={`font-display font-bold text-text truncate ${
              roomy ? "text-base" : "text-sm"
            }`}
          >
            {item.display_name}
          </span>
          {label && <Chip>{label}</Chip>}
          <ImportanceChip importance={item.importance} colourCoded={colourCoded} />
        </div>

        <div className="flex flex-wrap items-center gap-2 mt-1 font-mono text-[11px] text-text-faint">
          <span>{TYPE_LABELS[item.media_type] || item.media_type}</span>
          {item.release_display && <span>{item.release_display}</span>}
          {item.total_episodes != null && (
            <span>{item.total_episodes} total</span>
          )}
          {special && <Chip>{special}</Chip>}
        </div>

        {item.note && (
          <p
            className={`text-text-muted mt-1 ${
              roomy ? "text-sm" : "text-xs"
            }`}
          >
            {item.note}
          </p>
        )}
      </div>

      {/*
        Not on the list is no chip at all. A status this build has no tone
        for keeps the ink chip rather than going missing.
      */}
      {showStatus && item.status && (
        <Chip
          hue={colourCoded ? statusChip(item.status) : null}
          className="shrink-0 self-center"
          data-testid="step-status"
        >
          {item.status}
        </Chip>
      )}
    </>
  );

  const rowClass = `flex items-center gap-3 border transition-colors ${
    roomy ? "py-3 px-4" : "py-2.5 px-3"
  } ${
    item.importance === "Optional"
      ? "border-border bg-surface-2 opacity-75 hover:opacity-100 hover:border-border-strong"
      : "border-border bg-surface hover:border-border-strong"
  }`;

  const row = path ? (
    <Link to={path} className={rowClass}>
      {body}
    </Link>
  ) : (
    <div className={rowClass}>{body}</div>
  );

  // The skip toggle sits beside the row, not inside it: the row is a link,
  // and a button inside a link is neither valid nor reachable on its own.
  if (!skips) return <li>{row}</li>;
  const stepId = item.system_id;
  return (
    <li className="flex items-center gap-2">
      <div className={`min-w-0 flex-1 ${skips.skipped.has(stepId) ? "opacity-60" : ""}`}>
        {row}
      </div>
      <SkipToggle
        listId={skips.listId}
        step={{ step_id: stepId, skipped: skips.skipped.has(stepId) }}
        className="shrink-0"
      />
    </li>
  );
}

// The three ways a reader can narrow a guide. "essentials" is the answer to
// "what is the shortest path through this?", which hiding optional steps alone
// does not give - a franchise can be mostly Normal steps and still have a
// handful that carry the story.
const FILTERS = [
  { key: "all", label: "All" },
  { key: "no-optional", label: "Hide optional" },
  { key: "essentials", label: "Essentials only" },
];

/**
 * `limit` caps how many steps are drawn inline - the hub pages pass one so a
 * long cross-franchise order does not run the page off the screen, and point
 * `fullHref` at the order's own page for the rest. The full page itself passes
 * neither and draws every step.
 *
 * `typeFilter` narrows the guide to one media type's steps (the standalone
 * page's MediaTypeFilter sets it). Unlike the importance filters, which
 * renumber what they leave 1..N, a type filter keeps every step's number from
 * the whole order: the anime steps of an order are read against the full
 * order, so step 7 stays step 7.
 *
 * `skips` is `{ listId, skipped }` - the followed order's id and a Set of the
 * step ids the follower skips - and draws a skip toggle beside every step,
 * plus a Hide skipped toggle that, like a type filter, keeps every step's
 * number from the whole order. Left out, the guide draws neither.
 *
 * `onTypeFilterChange`, when given, lets the guide's Clear all reset the
 * page's type filter along with its own filters, so the page's whole filter
 * set clears at once.
 */
export default function OrderGuide({
  list,
  roomy = false,
  limit,
  fullHref,
  colourCoded = false,
  typeFilter = null,
  onTypeFilterChange,
  skips = null,
}) {
  const [filter, setFilter] = useState("all");
  const [hideSkippedPicked, setHideSkipped] = useState(false);
  const { ownData } = useViewScope();
  // Only a follower has skips to hide; an unfollow drops the filter with them.
  const hideSkipped = hideSkippedPicked && !!skips;

  const items = useMemo(() => list?.items || [], [list]);
  const optionalCount = items.filter((i) => i.importance === "Optional").length;
  const essentialCount = items.filter(
    (i) => i.importance === "Essential"
  ).length;
  const skippedCount = skips
    ? items.filter((i) => skips.skipped.has(i.system_id)).length
    : 0;

  // Each step's place in the whole order, read when a type filter or Hide
  // skipped is on.
  const placeOf = useMemo(
    () => new Map(items.map((item, i) => [item, i + 1])),
    [items]
  );
  const keepsNumbers = !!typeFilter || hideSkipped;

  const visible = useMemo(() => {
    let rows = typeFilter
      ? items.filter((i) => i.media_type === typeFilter)
      : items;
    if (hideSkipped) {
      rows = rows.filter((i) => !skips.skipped.has(i.system_id));
    }
    if (filter === "essentials") {
      return rows.filter((i) => i.importance === "Essential");
    }
    if (filter === "no-optional") {
      return rows.filter((i) => i.importance !== "Optional");
    }
    return rows;
  }, [items, filter, typeFilter, hideSkipped, skips]);

  const anyFilterOn = filter !== "all" || hideSkipped || !!typeFilter;
  const clearAll = () => {
    setFilter("all");
    setHideSkipped(false);
    onTypeFilterChange?.(null);
  };
  const showImportance = optionalCount > 0 || essentialCount > 0;

  // The cap applies to what the active filter leaves, so "Essentials only" on
  // a long order can still fit inline without truncation.
  const shown = limit ? visible.slice(0, limit) : visible;
  const hiddenCount = visible.length - shown.length;

  // Blocks are built from what survives the filter and the cap, not from the
  // whole order: a part whose every step is Optional disappears with them
  // rather than leaving a titled empty box behind.
  const blocks = useMemo(
    () =>
      buildBlocks(shown, list?.sections, {
        numberOf: keepsNumbers ? (item) => placeOf.get(item) : undefined,
      }),
    [shown, list?.sections, keepsNumbers, placeOf]
  );

  if (!list) return null;

  if (!items.length) {
    return (
      <div className="text-center py-10 border border-dashed border-border-strong">
        <p className="text-sm text-text-muted">This order has no steps yet.</p>
      </div>
    );
  }

  return (
    <div>
      {/*
        The note belongs to the order below it, not to the picker above, so it
        sits closer to the guide than to the controls it would otherwise look
        attached to. Padding rather than a margin: as the first child of this
        wrapper a top margin collapses out and merges with the picker's own
        bottom margin, leaving the gap unchanged.
      */}
      {list.remark && (
        <p
          className={`text-text-muted pt-3 mb-3 ${
            roomy ? "text-sm" : "text-xs"
          }`}
        >
          {list.remark}
        </p>
      )}

      {/*
        Only worth showing when a filter would actually change the list: a
        guide whose steps are all Normal has nothing to narrow to, and Hide
        skipped is a follower's alone. Clear all ends the strip and also
        resets the page's type filter.
      */}
      {(showImportance || skips || anyFilterOn) && (
        <div className="flex flex-wrap items-center gap-3 mb-3">
          {showImportance && (
            <div className="inline-flex items-center border border-border-strong divide-x divide-border-strong">
              {FILTERS.map((f) => {
                // Each option is hidden unless it has something to act on, so a
                // guide with optional steps but no essential ones does not offer
                // an "Essentials only" view that would come back empty.
                if (f.key === "no-optional" && optionalCount === 0) return null;
                if (f.key === "essentials" && essentialCount === 0) return null;
                const count =
                  f.key === "no-optional"
                    ? optionalCount
                    : f.key === "essentials"
                      ? essentialCount
                      : null;
                return (
                  <button
                    key={f.key}
                    type="button"
                    aria-pressed={filter === f.key}
                    onClick={() => setFilter(f.key)}
                    className={`font-mono text-[11px] px-2.5 py-1 transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand ${
                      filter === f.key
                        ? "bg-brand-soft text-brand"
                        : "text-text-muted hover:text-text"
                    }`}
                  >
                    {f.label}
                    {count != null && ` (${count})`}
                  </button>
                );
              })}
            </div>
          )}
          {skips && (
            <button
              type="button"
              aria-pressed={hideSkipped}
              onClick={() => setHideSkipped((v) => !v)}
              className={`font-mono text-[11px] px-2.5 py-1 border border-border-strong transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand ${
                hideSkipped
                  ? "bg-brand-soft text-brand"
                  : "text-text-muted hover:text-text"
              }`}
            >
              Hide skipped ({skippedCount})
            </button>
          )}
          <ClearAllButton active={anyFilterOn} onClick={clearAll} className="ml-auto" />
        </div>
      )}

      {/*
        A filter can empty the list even though the guide has steps, so this
        says so rather than leaving a blank space under the controls.
      */}
      {!visible.length && (
        <p className="text-sm text-text-muted py-6 text-center">
          No steps match this filter.
        </p>
      )}

      {/*
        Numbering follows the visible rows, so hiding optional steps renumbers
        1..N instead of leaving gaps the reader has to mentally close (a type
        filter and Hide skipped are the exception: they keep the whole order's
        numbers) — and it
        runs straight through the parts rather than restarting inside each one,
        because the reader counts steps, not steps-within-a-part.
      */}
      <div className="flex flex-col gap-2">
        {blocks.map((block) =>
          block.kind === "part" ? (
            <section
              key={block.key}
              className={`border border-border bg-surface ${
                roomy ? "mt-2 first:mt-0" : "mt-1.5 first:mt-0"
              }`}
            >
              {/*
                The part's name and note ride on the box rather than floating
                above the steps as a rule did, so which steps belong to the
                part is shown by the container instead of being inferred from
                where the next heading happens to start.
              */}
              <header className="px-3 py-2 border-b border-border">
                <div className="flex items-center gap-3">
                  <h4
                    className={`font-mono text-text-muted shrink-0 ${
                      roomy ? "text-xs" : "text-[11px]"
                    }`}
                  >
                    {block.section.section_name || "Untitled Section"}
                  </h4>
                  <span className="flex-1 border-t border-dotted border-border-strong/60" />
                  <Eyebrow as="span" className="whitespace-nowrap">
                    {block.rows.length}
                    {block.rows.length === 1 ? " step" : " steps"}
                  </Eyebrow>
                </div>
                {block.section.remark && (
                  <p className="text-xs text-text-muted mt-1">
                    {block.section.remark}
                  </p>
                )}
              </header>

              <ol className="flex flex-col gap-2 p-2">
                {block.rows.map((row) => (
                  <StepRow
                    key={row.item.system_id}
                    item={row.item}
                    index={row.number}
                    roomy={roomy}
                    showStatus={ownData}
                    colourCoded={colourCoded}
                    skips={skips}
                  />
                ))}
              </ol>
            </section>
          ) : (
            /*
              An unfiled run. It carries no frame on purpose: these steps
              belong to no part, and boxing them would invent a part the admin
              never made. They sit wherever their positions put them, which
              may be before, between or after the part boxes.
            */
            <ol key={block.key} className="flex flex-col gap-2">
              {block.rows.map((row) => (
                <StepRow
                  key={row.item.system_id}
                  item={row.item}
                  index={row.number}
                  roomy={roomy}
                  showStatus={ownData}
                  colourCoded={colourCoded}
                  skips={skips}
                />
              ))}
            </ol>
          )
        )}
      </div>

      {/*
        Truncation is stated rather than silent: a reader who sees ten steps
        needs to know the order does not end there.
      */}
      {hiddenCount > 0 && (
        <div className="mt-3 pt-3 border-t border-border flex items-center justify-between gap-3">
          <Eyebrow as="span">
            Showing {shown.length} of {visible.length} steps
          </Eyebrow>
          {fullHref && (
            <Link
              to={fullHref}
              className="text-xs font-medium text-text-muted hover:text-brand whitespace-nowrap"
            >
              See all {visible.length}
              <i className="fas fa-arrow-up-right-from-square ml-1"></i>
            </Link>
          )}
        </div>
      )}
    </div>
  );
}
