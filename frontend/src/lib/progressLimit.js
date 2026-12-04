// Frontend: the two limits every count is held to, as the server words them
// (app/services/domain/count_limits.py) - the browser refuses first, with the
// same message, so a refused edit reads the same from either side.
//
// - Below 0: no count, total, progress, runtime, order step episode or unit
//   chapter count may be negative. "Episode total cannot be below 0."
// - Progress above its total: a list row's progress may not pass the total
//   it displays. "Episodes watched (13) is above the episode total (12)."
//   A blank total refuses nothing.
import { formatProgress } from "./progressStep";
import { effectiveProgressDisplay } from "./bookUnits";
import { H_COMIC_REGION_JP, H_COMIC_REGION_KR } from "./hComicRegion";

export const COUNT_LABELS = {
  ep_total: "Episode total",
  ep_previous: "Previous episodes",
  runtime_min: "Runtime",
  length_min: "Runtime",
  vol_total: "Volume total",
  vol_total_original: "Original volume total",
  vol_total_tw: "TW volume total",
  arc_total: "Arc total",
  ch_total: "Chapter total",
  issue_total: "Issue total",
  page_total: "Page total",
  ch_behind: "Chapters behind",
  achievements_total: "Achievements total",
  achievements_earned: "Achievements earned",
  ep_fin: "Episodes watched",
  vol_fin: "Volumes read",
  vol_fin_page: "Page in the current volume",
  ch_fin: "Chapters read",
  arc_fin: "Arcs read",
  ch_fin_in_arc: "Chapters in the current arc",
  issue_fin: "Issues read",
  page_fin: "Pages read",
  ep_start: "Start episode",
  ep_end: "End episode",
  position: "Position",
  ch_count: "Chapter count",
};

// Each progress field and the total it is compared with, as the refusal
// names them; Book's volume total depends on its display (bookOverruns).
const PROGRESS_TOTAL = {
  ep_fin: "the episode total",
  issue_fin: "the issue total",
  page_fin: "the page total",
  ch_fin: "the chapter total",
  vol_fin: "the volume total",
  arc_fin: "the number of arc rows",
  ch_fin_in_arc: "that arc's chapter count",
};

function toNumber(value) {
  if (value === null || value === undefined || value === "" || value === "?") return null;
  const n = Number(value);
  return Number.isFinite(n) ? n : null;
}

export function belowZeroMessage(field) {
  return `${COUNT_LABELS[field] || field} cannot be below 0.`;
}

export function aboveTotalMessage(field, value, total, totalLabel = PROGRESS_TOTAL[field]) {
  return `${COUNT_LABELS[field] || field} (${formatProgress(value)}) is above ${totalLabel} (${formatProgress(total)}).`;
}

/**
 * The refusal for one typed progress value, or null: below 0, or above
 * `total` when there is one. What a tracker calls before it saves.
 */
export function countRefusal(field, value, total, totalLabel) {
  const v = toNumber(value);
  if (v === null) return null;
  if (v < 0) return belowZeroMessage(field);
  const t = toNumber(total);
  if (t !== null && v > t) return aboveTotalMessage(field, v, t, totalLabel);
  return null;
}

/** The refusal for the first negative count among `values`, or null. */
export function negativeCountProblem(values) {
  for (const [field, value] of Object.entries(values || {})) {
    if (!(field in COUNT_LABELS)) continue;
    const v = toNumber(value);
    if (v !== null && v < 0) return belowZeroMessage(field);
  }
  return null;
}

const ONE_COUNTER = {
  anime: ["ep_fin", "ep_total"],
  "tv-show": ["ep_fin", "ep_total"],
  cartoon: ["ep_fin", "ep_total"],
  hentai: ["ep_fin", "ep_total"],
  comic: ["issue_fin", "issue_total"],
};

const VOLUME_TOTAL = {
  vol_original: ["vol_total_original", "the original volume total"],
  vol_tw: ["vol_total_tw", "the TW volume total"],
};

function bookOverrun(form) {
  const display = effectiveProgressDisplay(form);
  if (VOLUME_TOTAL[display]) {
    const [total, label] = VOLUME_TOTAL[display];
    return countRefusal("vol_fin", form.vol_fin, form[total], label);
  }
  if (display === "ch") return countRefusal("ch_fin", form.ch_fin, form.ch_total);
  const arcs = (form.units || []).filter((u) => u.unit_kind === "arc");
  return countRefusal("arc_fin", form.arc_fin, arcs.length);
}

/**
 * The first progress value of a media entry's form above the total it
 * displays, or null - the server's progress_overruns over a form's fields:
 * episodes or issues for the one-counter types, Manga's volumes and
 * chapters, Book by its effective progress display, H-Comic by its region.
 */
export function progressOverrunProblem(mediaType, form) {
  if (!form) return null;
  if (ONE_COUNTER[mediaType]) {
    const [field, total] = ONE_COUNTER[mediaType];
    return countRefusal(field, form[field], form[total]);
  }
  if (mediaType === "manga") {
    return (
      countRefusal("vol_fin", form.vol_fin, form.vol_total) ||
      countRefusal("ch_fin", form.ch_fin, form.ch_total)
    );
  }
  if (mediaType === "book") return bookOverrun(form);
  if (mediaType === "h-comic") {
    if (form.region === H_COMIC_REGION_JP) return countRefusal("page_fin", form.page_fin, form.page_total);
    if (form.region === H_COMIC_REGION_KR) return countRefusal("ch_fin", form.ch_fin, form.ch_total);
  }
  return null;
}

/** What an Add or Modify save of a media entry's form is refused for, or null. */
export function formCountProblem(mediaType, form) {
  if (!form) return null;
  const units = (form.units || []).map((u) => ({ position: u.position, ch_count: u.ch_count }));
  return (
    negativeCountProblem(form) ||
    units.map(negativeCountProblem).find(Boolean) ||
    progressOverrunProblem(mediaType, form)
  );
}
