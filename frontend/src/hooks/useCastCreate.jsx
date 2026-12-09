// Frontend: a save's question about the new characters in its cast.
//
// The cast editor creates nothing before the save (lib/castSave.js): a
// character typed or imported from MAL only marks its row new. Before an Add
// or Modify save sends a cast holding one, it asks how to create them
// (CastCreateModal: Quick create, or Fill in details one character at a
// time) and sends the answer in the same request. Identities and seiyuu are
// never asked about.
//
//   const { confirmNewCast, castCreateModal } = useCastCreate();
//   const cast = await confirmNewCast(castForm.cast);
//   if (!cast) return;   // cancelled: nothing is saved, nothing created
//
// confirmNewCast answers the cast unchanged, without asking, when it holds no
// new character; otherwise the cast with every row's `new_character`
// replaced by the answer for its key. Render `castCreateModal`.
import { useRef, useState } from "react";

import CastCreateModal from "../components/modals/CastCreateModal";
import { newCastCharacters, withNewCharacters } from "../lib/castSave";

export function useCastCreate() {
  const [request, setRequest] = useState(null);
  const requestCount = useRef(0);

  async function confirmNewCast(cast) {
    const characters = newCastCharacters(cast);
    if (!characters.length) return cast;
    // A fresh `key` per question, so the dialog never keeps the previous
    // one's forms.
    requestCount.current += 1;
    const key = requestCount.current;
    const answers = await new Promise((resolve) => {
      setRequest({ key, characters, resolve });
    });
    setRequest(null);
    return answers ? withNewCharacters(cast, characters, answers) : null;
  }

  const castCreateModal = request ? (
    <CastCreateModal
      key={request.key}
      characters={request.characters}
      onConfirm={(answers) => request.resolve(answers)}
      onCancel={() => request.resolve(null)}
    />
  ) : null;

  return { confirmNewCast, castCreateModal };
}
