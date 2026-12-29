// Frontend: the Exclusive Source field's setter on the anime and anime movie
// forms. Picking a platform also puts it under Main Sources, marked Available
// (lib/exclusiveSource.js). Main Sources marked Does not exist is unmarked,
// since it now holds a row. Clearing the field leaves the sources alone.
import { useFieldMark } from "../contexts/CompletenessContext";
import { exclusiveSourceValue, withExclusiveSource } from "../lib/exclusiveSource";

export function useSetExclusiveSource(f, u) {
  const mainMark = useFieldMark("main_sources");
  return (value) => {
    u("exclusive_source", value);
    const name = exclusiveSourceValue({ exclusive_source: value });
    if (!name) return;
    u("sources", withExclusiveSource(f.sources, name));
    if (mainMark?.marked) mainMark.toggle();
  };
}
