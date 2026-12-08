// Frontend: the edit format of a game or h-game's Copies section.
//
// GameCopiesEditor (the Add / Modify form's copies editor) over a draft of the
// viewer's own copies, taken when Edit opens it, and saved as one list by Save
// through PUT /api/me/copies (useSaveMyGameCopies) - the list is replaced
// whole. A save toasts and calls onClose; the entry's query is invalidated,
// so the section's read view follows. A refusal (a value off its list, a
// malformed acquired date) is shown under the editor and the draft is kept,
// so it can be corrected. Cancel calls onClose and drops the draft.
import { useState } from "react";

import { useSaveMyGameCopies } from "../../api/mutations/useMyGameCopies";
import { useToast } from "../../hooks/useToast";
import { copiesPayload } from "../../lib/payloads";
import GameCopiesEditor from "../forms/GameCopiesEditor";
import { Button } from "../ui/primitives";

export function sortedByPosition(copies) {
  return [...(copies || [])].sort((a, b) => (a.position ?? 0) - (b.position ?? 0));
}

export default function MyCopiesEditor({ ownerType, mediaId, copies, onClose }) {
  const [draft, setDraft] = useState(() => sortedByPosition(copies));
  const [error, setError] = useState(null);
  const { mutateAsync, isPending } = useSaveMyGameCopies();
  const { showToast } = useToast();

  function edit(next) {
    setDraft(next);
    setError(null);
  }

  async function save() {
    setError(null);
    try {
      await mutateAsync({ ownerType, mediaId, copies: copiesPayload(draft) });
      showToast("success", "Copies saved");
      onClose();
    } catch (err) {
      setError(err.message || "Save failed");
    }
  }

  return (
    <div className="space-y-3">
      <GameCopiesEditor items={draft} onChange={edit} />
      {error && (
        <p role="alert" className="text-xs text-danger">
          {error}
        </p>
      )}
      <div className="flex gap-2">
        <Button size="sm" kind="primary" onClick={save} disabled={isPending}>
          {isPending ? "Saving…" : "Save"}
        </Button>
        <Button size="sm" onClick={onClose} disabled={isPending}>
          Cancel
        </Button>
      </div>
    </div>
  );
}
