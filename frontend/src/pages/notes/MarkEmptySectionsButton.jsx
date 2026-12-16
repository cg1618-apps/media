// The game Modify tab's one button over its notes: every section holding no
// rows - decided by the server, over every account's rows - is marked Not
// needed in the form, for its Save to write (useNoteSectionMarks).
import { Button } from "../../components/ui/primitives";

export default function MarkEmptySectionsButton({ onClick, busy = false }) {
  return (
    <div className="flex justify-end mb-2">
      <Button size="sm" onClick={onClick} disabled={busy}>
        Mark empty sections not needed
      </Button>
    </div>
  );
}
