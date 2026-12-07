// Frontend: under one tag field, the media entry picked in "Compare with…"
// (TagReplace) set against this form's current, unsaved value: its tags as
// read-only chips in three runs - Shared, Only here (this form), Only there
// (the compared media entry). Nothing is replaced. Draws nothing while
// nothing is compared, or when neither side holds a tag in this field.
import { Chip, eyebrowCls } from "../ui/primitives";
import { splitTags } from "../../hooks/useTagSources";

export default function TagCompare({ tags, field, value }) {
  const there = tags?.compared;
  if (!there) return null;
  const mine = splitTags(value);
  const theirs = splitTags(there[field]);
  const runs = [
    ["Shared", theirs.filter((v) => mine.includes(v))],
    ["Only here", mine.filter((v) => !theirs.includes(v))],
    ["Only there", theirs.filter((v) => !mine.includes(v))],
  ].filter(([, values]) => values.length > 0);
  if (runs.length === 0) return null;
  return (
    <div data-compare={field} className="mt-1.5 flex flex-wrap items-center gap-x-3 gap-y-1">
      {runs.map(([label, values]) => (
        <span
          key={label}
          data-run={label}
          className="inline-flex flex-wrap items-center gap-1"
        >
          <span className={eyebrowCls}>{label}</span>
          {values.map((v) => (
            <Chip key={v} tone={label === "Shared" ? "ink" : "muted"}>
              {v}
            </Chip>
          ))}
        </span>
      ))}
    </div>
  );
}
