// Frontend: page component file for GameNotes.
//
// The notes page for one game, for the Modify tab. Game.jsx does not use it:
// that page splits its notes around the layout with one NotesProvider, 待辦
// Todo in the Progress slip and everything else at the bottom.
//
// Only here are sections marked Not needed: each card carries the toggle, and
// one button above them marks every empty section (useNoteSectionMarks).
import NotesTemplate from "../notes/NotesTemplate";
import MarkEmptySectionsButton from "../notes/MarkEmptySectionsButton";
import { useNoteSectionMarks } from "../notes/useNoteSectionMarks";

export default function GameNotes({ game }) {
  const marks = useNoteSectionMarks("game", game);
  return (
    <>
      {marks.canMark && (
        <MarkEmptySectionsButton onClick={marks.markEmpty} busy={marks.busy} />
      )}
      <NotesTemplate
        ownerType="game"
        ownerId={game.system_id}
        {...marks.templateProps}
      />
    </>
  );
}
