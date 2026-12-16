// Frontend: page component file for HGameNotes.
//
// The notes page for one h-game, for the Modify tab. HGame.jsx does not use
// it: that page splits its notes around the layout with one NotesProvider, as
// Game.jsx does. It hands the notes page what the 亮點 Highlights section
// reads - the entry row, and the viewer's own group order with the callback
// that saves a new one. An h-game has no cast, so there are no name
// suggestions.
//
// Only here are sections marked Not needed, as on GameNotes.
import NotesTemplate from "../notes/NotesTemplate";
import MarkEmptySectionsButton from "../notes/MarkEmptySectionsButton";
import { useNoteSectionMarks } from "../notes/useNoteSectionMarks";

export default function HGameNotes({
  hGame,
  onGroupOrderChange,
  notNeeded,
  onNotNeededChange,
}) {
  const marks = useNoteSectionMarks(
    "h-game",
    hGame.system_id,
    notNeeded,
    onNotNeededChange,
  );
  return (
    <>
      {marks.canMark && (
        <MarkEmptySectionsButton onClick={marks.markEmpty} busy={marks.busy} />
      )}
      <NotesTemplate
        ownerType="h-game"
        ownerId={hGame.system_id}
        owner={hGame}
        groupOrder={hGame.highlight_group_order}
        onGroupOrderChange={onGroupOrderChange}
        {...marks.templateProps}
      />
    </>
  );
}
