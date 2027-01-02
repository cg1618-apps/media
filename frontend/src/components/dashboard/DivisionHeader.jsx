// Frontend: the sticky header of one dashboard division - its display title
// alone. Pins below the nav; the TOC reads its height through
// `data-division-header`.
export default function DivisionHeader({ title }) {
  return (
    <div
      data-division-header
      className="sticky top-[var(--nav-h)] z-30 bg-canvas pb-2 border-b border-border-strong"
    >
      <h2 className="font-display text-3xl font-semibold text-text leading-none">
        {title}
      </h2>
    </div>
  );
}
