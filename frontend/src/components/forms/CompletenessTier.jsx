// Frontend: the data completeness tier a media entry would reach on Save, in
// the Modify page's marks section, with what the next tier up still needs.
//
// `answer` is the server's (hooks/useCompleteness.js); nothing here knows
// which field a tier needs.
import { Chip, Eyebrow } from "../ui/primitives";
import { missingLabels, nextTier } from "../../lib/completeness";

export default function CompletenessTier({ answer }) {
  if (!answer) return null;
  const next = nextTier(answer);
  const missing = next ? missingLabels(answer, next) : [];
  return (
    <div data-testid="completeness-tier" className="space-y-1">
      <Eyebrow>Data completeness</Eyebrow>
      <div className="flex flex-wrap items-center gap-2 text-sm">
        <Chip>{answer.tier}</Chip>
        <span className="font-mono text-[10px] text-text-faint">on Save</span>
      </div>
      {next && missing.length > 0 && (
        <p className="text-xs text-text-muted">
          <span className="font-mono text-[10px] text-text-faint">
            {next} needs
          </span>{" "}
          {missing.join(", ")}
        </p>
      )}
    </div>
  );
}
