// Frontend: whether the page is drawn in its wide layout (Tailwind's `lg`).
//
// Prefer `lg:` classes. This is for what a class cannot do: a card that sits in
// a different column, or splits in two, on a narrow screen, where drawing both
// versions would put every value in the page twice.
//
// With no matchMedia (jsdom) the answer is wide.
import { useSyncExternalStore } from "react";

const WIDE = "(min-width: 64rem)";

function subscribe(onChange) {
  const query = window.matchMedia?.(WIDE);
  query?.addEventListener?.("change", onChange);
  return () => query?.removeEventListener?.("change", onChange);
}

const isWide = () => window.matchMedia?.(WIDE)?.matches ?? true;

export function useWideScreen() {
  return useSyncExternalStore(subscribe, isWide);
}
