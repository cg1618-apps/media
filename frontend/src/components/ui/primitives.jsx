// Frontend: the "archive" design primitives.
//
// The UI is styled as a physical media archive: index slips, spine labels,
// a rating stamp. Every page composes these instead of inventing its own
// card/badge/label markup, so the look stays consistent and a change here
// changes it everywhere. See docs/frontend/design-system.md.

// The caption face: small mono, faint, in the casing the text is written in
// and at the face's own letter-spacing. Nothing is set in capitals for
// style - see docs/frontend/design-system.md, rule 2. A label that is not an
// Eyebrow element uses the class string itself.
export const eyebrowCls = "font-mono text-[10px] text-text-faint";

// A slip's title, and any section title drawn outside a Slip.
export const sectionTitleCls = "font-mono text-[11px] text-text-muted";

// A small mono caption - the label above a value, a section title, a
// breadcrumb. `as` lets it be a heading when it titles a section.
export function Eyebrow({ as: Tag = "div", className = "", children, ...rest }) {
  return (
    <Tag
      className={`${eyebrowCls} ${className}`}
      {...rest}
    >
      {children}
    </Tag>
  );
}

// An index slip: a flat bordered section with a mono title on a dotted rule.
// `actions` sits at the right end of the title row. `padded={false}` lets
// tables and lists run edge to edge.
export function Slip({
  title,
  actions,
  padded = true,
  className = "",
  bodyClassName = "",
  children,
  ...rest
}) {
  return (
    <section className={`bg-surface border border-border ${className}`} {...rest}>
      {(title || actions) && (
        <div className="flex items-center gap-3 px-4 py-2.5 border-b border-border">
          {title && (
            <h3 className={`${sectionTitleCls} shrink-0`}>
              {title}
            </h3>
          )}
          <span className="flex-1 border-t border-dotted border-border-strong/60" />
          {actions && <div className="flex items-center gap-2 shrink-0">{actions}</div>}
        </div>
      )}
      <div className={`${padded ? "p-4" : ""} ${bodyClassName}`}>{children}</div>
    </section>
  );
}

// The rating stamp: an outlined square in the brand hue with the rank letter
// set in the display face. `size` is "sm" (cards, lists) or "md" (detail).
// A null rating renders nothing - there is no "unrated" stamp.
export function RatingStamp({ rating, size = "sm", tilt = false, className = "" }) {
  if (!rating) return null;
  const dims =
    size === "md"
      ? "w-11 h-11 border-2 text-2xl"
      : "w-7 h-7 border text-sm";
  return (
    <span
      className={`inline-flex items-center justify-center shrink-0 border-brand text-brand font-display font-bold leading-none bg-surface/85 ${dims} ${
        tilt ? "rotate-[-6deg]" : ""
      } ${className}`}
      title={`My rating: ${rating}`}
      aria-label={`Rating ${rating}`}
    >
      {rating}
    </span>
  );
}

// A chip: mono text on a faint fill with a hairline border and a slight
// radius - softer than the slips around it. Colour does not encode a
// category - every chip is ink, except `tone="brand"` for the one thing the
// page wants to point at, `tone="danger"` for destructive/critical states, and
// `hue` (below) where design rule 5 sanctions a type colour.
const CHIP_TONES = {
  ink: "border-border bg-surface-2/60 text-text-muted",
  brand: "border-brand/40 bg-brand-soft text-brand",
  danger: "border-danger/40 bg-danger/10 text-danger",
  muted: "border-border bg-surface-2/40 text-text-faint",
};
// `dashed` is the identity tag. A dashed line means "identity" across the
// app (the cast editor's identity rows, the cast slip's thumbnails), so this
// chip is a dashed outline with no fill, set apart from the filled role chip
// it sits beside. It replaces the tone rather than adding to it: two border
// colours on one element resolve by stylesheet order, not class order.
const CHIP_DASHED = "border-dashed border-border-strong bg-transparent text-text-muted";
// `hue` takes a type's colour classes from config/scopeColors.js (typeHue),
// for the few places design rule 5 lets colour name a type. Like `dashed`, it
// replaces the tone rather than adding to it.
export function Chip({ tone = "ink", dashed = false, hue = null, className = "", children, ...rest }) {
  const look = dashed ? CHIP_DASHED : hue || CHIP_TONES[tone] || CHIP_TONES.ink;
  return (
    <span
      className={`inline-flex items-center gap-1 border rounded-[4px] px-1.5 py-0.5 font-mono text-[10px] leading-none whitespace-nowrap ${look} ${className}`}
      {...rest}
    >
      {children}
    </span>
  );
}

// A thin progress rule. `value` in [0, 1].
export function ProgressRule({ value, className = "" }) {
  const pct = Math.max(0, Math.min(1, value || 0)) * 100;
  return (
    <div className={`h-1 bg-surface-2 ${className}`} role="progressbar" aria-valuenow={Math.round(pct)} aria-valuemin={0} aria-valuemax={100}>
      <div className="h-full bg-brand transition-all duration-500" style={{ width: `${pct}%` }} />
    </div>
  );
}

// Buttons. Three kinds only: `primary` (brand fill), `outline` (ink border),
// `danger` (destructive, outlined red). No icons unless the label is absent.
const BUTTON_KINDS = {
  primary: "bg-brand text-on-brand hover:bg-brand-hover",
  outline: "border border-border-strong text-text hover:border-text bg-surface",
  danger: "border border-danger text-danger hover:bg-danger hover:text-white",
  ghost: "text-text-muted hover:text-text hover:bg-surface-2",
};
/** A Button's classes, for a link that should look like one. */
export function buttonCls({ kind = "outline", size = "md" } = {}) {
  const pad = size === "sm" ? "px-2.5 py-1 text-xs" : "px-3 py-1.5 text-sm";
  return `inline-flex items-center justify-center gap-2 font-medium transition disabled:opacity-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand ${pad} ${BUTTON_KINDS[kind] || BUTTON_KINDS.outline}`;
}

// `type` defaults to "button", not the browser's "submit": Enter in a form's
// field clicks the form's first submit button, so an untyped action Button
// above the form's own Save (the person form's gallery Upload) would run on
// every Enter. A Button that submits says type="submit".
export function Button({
  kind = "outline",
  size = "md",
  type = "button",
  className = "",
  children,
  ...rest
}) {
  return (
    <button
      type={type}
      className={`${buttonCls({ kind, size })} ${className}`}
      {...rest}
    >
      {children}
    </button>
  );
}

// The one control that resets a filter set. Every filter set has it (see
// docs/frontend/design-system.md, "Filters"); it renders only while something
// in that set is on, so an untouched strip carries no dead button.
export function ClearAllButton({ active, onClick, className = "" }) {
  if (!active) return null;
  return (
    <button
      type="button"
      onClick={onClick}
      className={`font-mono text-[10px] text-text-faint hover:text-danger transition ${className}`}
    >
      Clear all
    </button>
  );
}
