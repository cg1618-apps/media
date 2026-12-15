// Frontend: the choice graph's preview card on the game and h-game pages.
//
// A still picture - fixed height, fitted to view, no pan or zoom, no clicks -
// with the endings count, "View all", which opens the whole graph in
// ChoiceGraphModal, and "Open page", the same graph on a page of its own
// (ChoicesPage, at `pagePath`). Editing and the viewer's own marks happen
// there; the preview only shows them (done items, note marks, save badges).
// The preview is the main story's, side groups living on the tabs; the count
// is every ending of the graph, groups included - "3 / 5 endings" done for a
// viewer who marks, "5 endings" for anyone else.
//
// Rendered inside the page's NotesProvider, which is where the save badges
// come from (useChoiceGraphView).
import { useState } from "react";
import { Link } from "react-router-dom";

import { useAuth } from "../../contexts/AuthContext";
import { Button, Slip, buttonCls, eyebrowCls } from "../ui/primitives";
import ChoiceGraph from "./ChoiceGraph";
import ChoiceGraphModal from "./ChoiceGraphModal";
import { endingCounts, groupGraph } from "./choiceGraphData";
import { useChoiceGraphView } from "./useChoiceGraphView";

const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`;

export default function ChoiceGraphCard({ gameId, title, pagePath }) {
  const { isAdmin, has } = useAuth();
  const canMark = Boolean(has?.("self.personal_notes"));
  const { query, graph, marks, saves } = useChoiceGraphView(gameId);
  // null when shut; otherwise whether it opens on the new-block form.
  const [modal, setModal] = useState(null);

  const counts = endingCounts(graph, marks);
  const story = groupGraph(graph, null);
  const empty = query.isSuccess && (graph?.nodes || []).length === 0;

  const actions =
    query.isSuccess && !empty ? (
      <>
        <span data-testid="choice-counts" className={eyebrowCls}>
          {canMark
            ? `${counts.done} / ${plural(counts.endings, "ending", "endings")}`
            : plural(counts.endings, "ending", "endings")}
        </span>
        <Button size="sm" onClick={() => setModal({ adding: false })}>
          View all
        </Button>
        {pagePath ? (
          <Link to={pagePath} className={buttonCls({ size: "sm" })}>
            Open page
          </Link>
        ) : null}
      </>
    ) : null;

  return (
    <Slip title="分歧 Choices" actions={actions}>
      {query.isLoading ? (
        <p className="text-xs text-text-faint">Loading…</p>
      ) : query.isError ? (
        <p className="text-xs text-danger">
          Could not load the choices: {query.error?.message || "request failed"}
        </p>
      ) : empty ? (
        <div className="flex flex-wrap items-center justify-between gap-2">
          <p className="text-xs text-text-faint">
            No story parts yet. The graph maps this game's parts, the choices between them and
            where they lead.
          </p>
          {isAdmin ? (
            <Button size="sm" kind="primary" onClick={() => setModal({ adding: true })}>
              Add the first block
            </Button>
          ) : null}
        </div>
      ) : graph ? (
        <div data-testid="choice-preview" className="h-64 border border-border bg-surface-2">
          <ChoiceGraph graph={story} marks={marks} saves={saves} />
        </div>
      ) : null}

      {modal ? (
        <ChoiceGraphModal
          gameId={gameId}
          title={title}
          isAdmin={isAdmin}
          canMark={canMark}
          startAdding={modal.adding}
          onClose={() => setModal(null)}
        />
      ) : null}
    </Slip>
  );
}
