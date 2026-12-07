// Frontend: the viewer's own copies of a game or h-game, on the My tracker card.
//
// GameCopiesEditor (the Add / Modify form's copies editor) over a draft of the
// viewer's copies, saved as one list by an explicit Save through
// PUT /api/me/copies (useSaveMyGameCopies) - the list is replaced whole, so
// the rows are not written one field at a time the way the card's other
// controls are. A refusal (a value off its list, a malformed acquired date) is
// shown under the editor and the draft is kept, so it can be corrected.
//
// The draft is null until the first edit: until then the rows are the entry's
// own `copies`, which a save refreshes (with the page's read-only Copies
// section) by invalidating the entry's query.
import { useState } from "react";

import { useSaveMyGameCopies } from "../../api/mutations/useMyGameCopies";
import { useToast } from "../../hooks/useToast";
import { copiesPayload } from "../../lib/payloads";
import GameCopiesEditor from "../forms/GameCopiesEditor";
import { Button, Eyebrow } from "../ui/primitives";

function sortedByPosition(copies) {
  return [...(copies || [])].sort((a, b) => (a.position ?? 0) - (b.position ?? 0));
}

export default function MyCopiesEditor({ ownerType, mediaId, copies }) {
  const [draft, setDraft] = useState(null);
  const [error, setError] = useState(null);
  const { mutateAsync, isPending } = useSaveMyGameCopies();
  const { showToast } = useToast();

  const rows = draft ?? sortedByPosition(copies);
  const dirty = draft !== null;

  function edit(next) {
    setDraft(next);
    setError(null);
  }

  function discard() {
    setDraft(null);
    setError(null);
  }

  async function save() {
    setError(null);
    try {
      await mutateAsync({ ownerType, mediaId, copies: copiesPayload(rows) });
      setDraft(null);
      showToast("success", "Copies saved");
    } catch (err) {
      setError(err.message || "Save failed");
    }
  }

  return (
    <div className="space-y-1.5">
      <Eyebrow className="block">Copies</Eyebrow>
      <GameCopiesEditor items={rows} onChange={edit} />
      {error && (
        <p role="alert" className="text-xs text-danger">
          {error}
        </p>
      )}
      {dirty && (
        <div className="flex gap-2 pt-1">
          <Button size="sm" kind="primary" onClick={save} disabled={isPending}>
            {isPending ? "Saving…" : "Save copies"}
          </Button>
          <Button size="sm" kind="ghost" onClick={discard} disabled={isPending}>
            Discard
          </Button>
        </div>
      )}
    </div>
  );
}
