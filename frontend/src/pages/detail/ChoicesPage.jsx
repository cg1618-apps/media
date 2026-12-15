// Frontend: a game's or an h-game's choice graph on a page of its own, at
// /choices/game/:publicId and /choices/h-game/:publicId.
//
// The same graph, controls and drawer as the popup on the detail page
// (ChoiceGraphWorkspace), filling the whole window under the nav, so as much
// of the graph as possible is in view. Opened from the 分歧 Choices card.
//
// The page has its own NotesProvider, as the detail page does, because the
// save badges come from the viewer's `saves` notes (useChoiceGraphView).
import { Link, useParams } from "react-router-dom";

import { ChoiceGraphWorkspace } from "../../components/game-choices/ChoiceGraphModal";
import MediaLoadingState from "../../components/layout/MediaLoadingState";
import { useAuth } from "../../contexts/AuthContext";
import { usePageTitle } from "../../contexts/PageTitleContext";
import { useMediaItem } from "../../hooks/useMediaItem";
import { entityPath } from "../../lib/entityPath";
import { getDisplayName } from "../../utils/media";
import { NotesProvider } from "../notes/NotesContext";

export default function ChoicesPage({ type }) {
  const { publicId } = useParams();
  const { isAdmin, has } = useAuth();
  const canMark = Boolean(has?.("self.personal_notes"));
  const query = useMediaItem(type, publicId);
  const entry = query.data;
  const title = entry ? getDisplayName(entry, type) : null;
  usePageTitle(title ? `${title} · 分歧 Choices` : null);

  if (query.isLoading) return <MediaLoadingState isLoading loadingText="Loading choices..." />;
  if (query.isError || !entry) {
    return (
      <MediaLoadingState
        error={query.error?.message || "Not found"}
        errorTitle="Error Loading Choices"
      />
    );
  }

  return (
    <NotesProvider key={entry.system_id} ownerType={type} ownerId={entry.system_id}>
      <div className="flex h-[calc(100vh-3.5rem)] flex-col overflow-hidden border-b border-border bg-surface">
        <ChoiceGraphWorkspace
          gameId={entry.system_id}
          title={title}
          isAdmin={isAdmin}
          canMark={canMark}
          titleId="choices-page-title"
          headerEnd={
            <Link
              to={entityPath(type, entry)}
              className="font-mono text-[11px] text-text-faint hover:text-brand"
            >
              <i className="fas fa-arrow-left mr-1" aria-hidden="true"></i>
              Back to the page
            </Link>
          }
        />
      </div>
    </NotesProvider>
  );
}
