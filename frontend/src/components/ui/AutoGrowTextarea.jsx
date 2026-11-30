// A textarea that grows with what is typed into it, for the short free-text
// fields of a note - a description, a remark, a quote. It opens `rows` high (2
// by default) so a one-line note stays compact, fits its height to the text on
// every change, and stops at `max-h-80` (about fourteen lines), after which it
// scrolls inside rather than pushing the rest of the page down.
//
// Height is set from scrollHeight rather than CSS `field-sizing: content`,
// which Firefox does not support.
//
// Manual resize is off by default. `resizable` turns the vertical drag handle
// on, and a drag wins: once the height on the element is no longer the one this
// component last set, it stops fitting the height to the text, so the next
// keystroke does not undo the drag. `maxHeight` is a Tailwind max-height class
// replacing the `max-h-80` cap; the handle cannot drag past it either.
import { useLayoutEffect, useRef } from "react";

export default function AutoGrowTextarea({
  value,
  rows = 2,
  className = "",
  resizable = false,
  maxHeight = "max-h-80",
  ...props
}) {
  const ref = useRef(null);
  // The height this component last wrote, to tell a drag from its own fit.
  const fitted = useRef(null);
  const dragged = useRef(false);

  useLayoutEffect(() => {
    const el = ref.current;
    if (!el) return;
    if (resizable && fitted.current !== null && el.style.height !== fitted.current) {
      dragged.current = true;
    }
    if (dragged.current) return;
    // Collapse first, or scrollHeight never reports less than the current
    // height and the box could only grow.
    el.style.height = "auto";
    const style = window.getComputedStyle(el);
    const borders =
      (parseFloat(style.borderTopWidth) || 0) + (parseFloat(style.borderBottomWidth) || 0);
    el.style.height = `${el.scrollHeight + borders}px`;
    fitted.current = el.style.height;
  }, [value, resizable]);

  return (
    <textarea
      ref={ref}
      value={value}
      rows={rows}
      className={`${className} ${resizable ? "resize-y" : "resize-none"} ${maxHeight} overflow-y-auto`}
      {...props}
    />
  );
}
