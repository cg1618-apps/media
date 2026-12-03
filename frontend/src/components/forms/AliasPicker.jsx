// What external sources call this system option value.
//
// The third sibling of ScopePicker ("in which media types") and UsagePicker
// ("in which role"). It differs from both in the way that matters most, and
// the hint says so out loud: an option with no scopes is offered EVERYWHERE
// and one with no usages serves EVERY usage, but an option with no aliases
// simply cannot be resolved from an external string. Absence is permissive
// there and inert here.
//
// A row is a pair, not a flag, because the same Chinese value can be called
// different things by different APIs - and one API can have several names for
// it ("Role-playing (RPG)" and "RPG"). Each row may also be limited to some
// media types (none = every type): that is how 奇幻 lands in Genre Main on
// most types and Genre Sub on one, with two options and two limited aliases.
// Values land in system_option_alias and are resolved by
// app/services/domain/aliases.py, where a source value with no alias row is
// pending review on /alias-review rather than invented.
import { Field } from "./FormField";

// inputCls without its `w-full`. The two controls in a row size themselves —
// a fixed source box and an external-value box taking the rest — and a `w-full`
// in the shared string cannot be overridden by appending `w-36`: Tailwind
// resolves competing width utilities by CSS source order, not by the order
// they appear in a className, so `w-full` won and the select ate the row.
const rowFieldCls =
  "border border-border rounded-lg px-3 py-2 text-sm font-medium focus:outline-none focus:ring-2 focus:ring-brand bg-surface disabled:opacity-50";

// Mirrors ALIAS_ROW_SOURCES in app/utils/source_fields.py, the way USAGES in
// UsagePicker.jsx mirrors OPTION_USAGES: All, then the three sources. A
// source not on this list is rejected by SystemOptionCreate, so offering one
// here would only produce a 422. An All alias resolves a value whatever
// source returned it; a row of the value's own source covering the media
// entry's type takes precedence over it.
export const ALL_SOURCE = "all";
export const ALIAS_SOURCES = [ALL_SOURCE, "igdb", "mal", "tmdb"];

export const SOURCE_LABELS = { all: "All", igdb: "IGDB", mal: "MAL", tmdb: "TMDB" };

// Mirrors ALIAS_CATEGORIES in app/utils/source_fields.py: the four game
// fields IGDB fills and the three tag fields MAL's and TMDB's genres and
// themes land in. Only these may carry aliases, so the picker is not offered
// anywhere else — an alias on any other category would save and then do
// nothing, with nothing to say why.
export const ALIAS_CATEGORIES = [
  "Game Genre",
  "Game Theme",
  "Game Mode",
  "Game Platform",
  "Genre Main",
  "Genre Sub",
  "Label",
];

// The media types a source value is recorded on: every type but the gated
// three, in key order (alias_review.ungated_types on the backend). An alias
// limited to none of them covers every type.
export const ALIAS_MEDIA_TYPES = [
  "anime",
  "anime-movie",
  "movie",
  "tv-show",
  "cartoon",
  "manga",
  "book",
  "comic",
  "game",
];

// The media types an alias may be limited to without game: the types Genre
// Main and Genre Sub are on.
const GENRE_TYPES = ALIAS_MEDIA_TYPES.filter((t) => t !== "game");

// Mirrors ALIAS_CATEGORY_SOURCES in app/utils/source_fields.py: the sources
// each category takes, the first being a new row's default.
export const ALIAS_CATEGORY_SOURCES = {
  "Game Genre": ["igdb"],
  "Game Theme": ["igdb"],
  "Game Mode": ["igdb"],
  "Game Platform": ["igdb"],
  "Genre Main": [ALL_SOURCE, "mal", "tmdb"],
  "Genre Sub": [ALL_SOURCE, "mal", "tmdb"],
  Label: [ALL_SOURCE, "igdb", "mal", "tmdb"],
};

// Mirrors alias_media_types in app/services/domain/aliases.py: the types a
// category's alias may be limited to - the ungated types with a field of it.
const ALIAS_CATEGORY_TYPES = {
  "Game Genre": ["game"],
  "Game Theme": ["game"],
  "Game Mode": ["game"],
  "Game Platform": ["game"],
  "Genre Main": GENRE_TYPES,
  "Genre Sub": GENRE_TYPES,
  Label: ALIAS_MEDIA_TYPES,
};

/** The sources an alias of `category` may take. */
export function aliasSourcesFor(category) {
  return ALIAS_CATEGORY_SOURCES[category] ?? ALIAS_SOURCES;
}

/** The media types an alias of `category` may be limited to; one type
 * means there is nothing to choose. */
export function aliasTypesFor(category) {
  return ALIAS_CATEGORY_TYPES[category] ?? ALIAS_MEDIA_TYPES;
}

/** Whether this system_option category may carry alias rows at all. */
export function categoryHasAliases(category) {
  return ALIAS_CATEGORIES.includes(category);
}

/** `types` in ALIAS_MEDIA_TYPES order, each once, unknown keys dropped. */
export function orderedTypes(types) {
  const wanted = new Set(types || []);
  return ALIAS_MEDIA_TYPES.filter((t) => wanted.has(t));
}

/** "every type", or the types joined - how an alias row's reach reads. */
export function typesLabel(types) {
  const list = orderedTypes(types);
  return list.length ? list.join(", ") : "every type";
}

/**
 * The alias rows worth sending: trimmed, blank external values dropped, and
 * each (source, value) pair kept once. A row limited to some media types
 * carries them as `media_types`; a row covering every type carries none.
 *
 * Blank rows exist because "Add Alias" seeds one. A repeated pair would trip
 * uq_system_option_alias_normalised — the backend validator drops exact
 * duplicates too, but doing it here means the admin is not told they saved a
 * row that vanished. Two spellings differing only in case are both sent: the
 * server refuses them with a message naming both, since which to keep is the
 * admin's call.
 */
export function cleanAliases(aliases) {
  const seen = new Set();
  const out = [];
  for (const alias of aliases || []) {
    const value = (alias?.value ?? "").trim();
    if (!value) continue;
    const key = JSON.stringify([alias.source, value]);
    if (seen.has(key)) continue;
    seen.add(key);
    const types = orderedTypes(alias.media_types);
    out.push(
      types.length
        ? { source: alias.source, value, media_types: types }
        : { source: alias.source, value },
    );
  }
  return out;
}

/**
 * The body that removes one alias row from its option.
 *
 * An alias has no endpoint of its own, so deleting one is a PUT of the option
 * without it. Everything else goes back unchanged, and that is the whole point
 * of having this in one place: the PUT replaces the scope and usage lists
 * wholesale too, so a body carrying only the aliases would silently unscope
 * the value and drop it out of every dropdown.
 *
 * Matched on the (source, value) pair, not on the external value alone — one
 * option may hold the same string under two sources.
 */
export function optionWithoutAlias(option, source, value) {
  return {
    category: option.category,
    value: option.value,
    sort_order: option.sort_order ?? 0,
    remark: option.remark ?? null,
    scopes: option.scopes ?? [],
    usages: option.usages ?? [],
    aliases: (option.aliases || []).filter(
      (a) => !(a.source === source && a.value === value),
    ),
  };
}

/**
 * Chips for the media types an alias or a block covers. `allowEmpty` is an
 * alias's rule - none selected covers every type; a block needs at least one,
 * which its caller enforces.
 */
export function AliasTypePicker({
  types,
  onChange,
  disabled = false,
  label = "Media types",
  allowEmpty = true,
  mediaTypes = ALIAS_MEDIA_TYPES,
}) {
  const selected = new Set(types || []);
  function toggle(key) {
    const next = new Set(selected);
    if (next.has(key)) next.delete(key);
    else next.add(key);
    onChange(orderedTypes([...next]));
  }
  return (
    <div role="group" aria-label={label} className="flex flex-wrap items-center gap-1.5">
      {mediaTypes.map((key) => (
        <button
          key={key}
          type="button"
          disabled={disabled}
          aria-pressed={selected.has(key)}
          onClick={() => toggle(key)}
          className={`px-2 py-0.5 rounded-full border text-[11px] font-bold transition-colors disabled:opacity-50 ${
            selected.has(key)
              ? "bg-brand text-on-brand border-brand"
              : "bg-surface text-text-faint border-border hover:border-border-strong"
          }`}
        >
          {key}
        </button>
      ))}
      {allowEmpty && selected.size === 0 && (
        <span className="text-[11px] text-text-faint">every type</span>
      )}
    </div>
  );
}

export default function AliasPicker({ aliases, setAliases, category, disabled = false }) {
  const rows = aliases || [];
  const sources = aliasSourcesFor(category);
  const mediaTypes = aliasTypesFor(category);

  function edit(index, patch) {
    setAliases((prev) =>
      (prev || []).map((row, i) => (i === index ? { ...row, ...patch } : row)),
    );
  }

  return (
    <Field
      label="Aliases"
      hint="What an external API calls this value, and the media types each name is limited to. None = nothing maps to it — unlike scopes and usages, an empty list is not permissive."
    >
      <div className="space-y-3">
        {rows.length === 0 && (
          <p className="text-xs text-text-faint">
            No alias rows. A source value naming this value stays pending
            review until one is added.
          </p>
        )}
        {rows.map((row, i) => (
          <div key={i} className="space-y-1.5">
            <div className="flex gap-2">
              <select
                className={`${rowFieldCls} w-36 shrink-0`}
                value={row.source}
                disabled={disabled}
                aria-label={`Alias ${i + 1} source`}
                onChange={(e) => edit(i, { source: e.target.value })}
              >
                {/* A stored source the category no longer takes is still
                    shown, so the row reads as it is; saving it is refused. */}
                {(sources.includes(row.source) ? sources : [...sources, row.source]).map(
                  (s) => (
                    <option key={s} value={s}>
                      {SOURCE_LABELS[s] ?? s}
                    </option>
                  ),
                )}
              </select>
              <input
                className={`${rowFieldCls} flex-1 min-w-0`}
                value={row.value}
                disabled={disabled}
                aria-label={`Alias ${i + 1} external value`}
                placeholder="External name, e.g. Role-playing (RPG)"
                onChange={(e) => edit(i, { value: e.target.value })}
              />
              <button
                type="button"
                disabled={disabled}
                aria-label={`Remove alias ${i + 1}`}
                onClick={() =>
                  setAliases((prev) => (prev || []).filter((_, j) => j !== i))
                }
                className="px-3 py-2 text-danger/70 hover:text-danger border border-danger/40 rounded-lg hover:bg-danger/10 transition shrink-0"
              >
                <i className="fas fa-times text-xs"></i>
              </button>
            </div>
            {mediaTypes.length > 1 && (
              <AliasTypePicker
                types={row.media_types}
                disabled={disabled}
                label={`Alias ${i + 1} media types`}
                mediaTypes={mediaTypes}
                onChange={(types) => edit(i, { media_types: types })}
              />
            )}
          </div>
        ))}
        <button
          type="button"
          disabled={disabled}
          onClick={() =>
            setAliases((prev) => [
              ...(prev || []),
              { source: sources[0], value: "" },
            ])
          }
          className="text-xs font-bold text-brand hover:text-brand-hover disabled:text-text-faint disabled:hover:text-text-faint flex items-center gap-1.5 py-1"
        >
          <i className="fas fa-plus-circle"></i> Add Alias
        </button>
      </div>
    </Field>
  );
}
