// Frontend: page component file for Comic.
import { useState, useEffect, useMemo } from "react";
import { releaseYear } from "../../lib/releaseDate";
import { useParams, useNavigate, Link } from "react-router-dom";
import NeedsWorkBadge from "../../components/needs-work/NeedsWorkBadge";
import ReportProblemButton from "../../components/requests/ReportProblemButton";
import { endpoints } from "../../api/endpoints";
import MarkReleaseButton from "../../components/tracker/MarkReleaseButton";
import MarkCompletedButton from "../../components/tracker/MarkCompletedButton";
import AdminActions from "../../components/layout/AdminActions";
import { useAuth } from "../../contexts/AuthContext";
import FollowedOrderPanel from "../../components/tracker/FollowedOrderPanel";
import { useToast } from "../../hooks/useToast";
import { useOwnTrackerSave } from "../../hooks/useOwnTrackerSave";
import {
  getCoverUrl,
  FALLBACK_SVG,
  getDisplayName,
  parseTypes,
} from "../../utils/media";
import InfoCard from "../../components/info/InfoCard";
import GenresCard from "../../components/info/GenresCard";
import {
  publisherLabel,
  publisherValue,
} from "../../components/info/StudioLinks";
import NamingCard from "../../components/info/NamingCard";
import SourcesCard from "../../components/info/SourcesCard";
import MyTrackerCard from "../../components/tracker/MyTrackerCard";
import ComicNotes from "./ComicNotes";
import MediaLoadingState from "../../components/layout/MediaLoadingState";
import {
  DetailBody,
  DetailColumns,
  DetailHeading,
  DetailSide,
} from "../../components/layout/DetailColumns";
import DetailContents, { TocSection } from "../../components/layout/DetailContents";
import { usePageTitle } from "../../contexts/PageTitleContext";
import {
  Button,
  Chip,
  Eyebrow,
  ProgressRule,
  RatingStamp,
  Slip,
} from "../../components/ui/primitives";
import { useMediaCacheUpdate } from "../../hooks/useMediaCacheUpdate";
import { useMediaItem } from "../../hooks/useMediaItem";
import { useMediaList } from "../../hooks/useMediaList";
import { READING_STATUSES } from "../../config/fieldOptions";
import { useCanonicalPath } from "../../hooks/useCanonicalPath";
import { entityPath } from "../../lib/entityPath";
import ContentLabelChips from "../../components/info/ContentLabelChips";
import LazyImage from "../../components/ui/LazyImage";
import { focusStyle } from "../../lib/covers";
import { useViewScope } from "../../hooks/useViewScope";
import { runAutofill } from "../../lib/enrich";

const MY_RATINGS = ["S", "A+", "A", "B", "C", "D", "E", "F"];

const LIST_OPTIONS = { params: { limit: 2000 } };

const lineageLinkCls =
  "text-text underline decoration-border-strong underline-offset-4 hover:decoration-brand hover:text-brand transition";

/**
 * events is a comma-joined multi-select. Chips rather than a comma string:
 * a Krakoan run can carry nine of them, and the list is the main thing that
 * places a run inside the era.
 */
function EventsCard({ events }) {
  return (
    <Slip title="Events">
      <div className="flex flex-wrap gap-2">
        {events.map((ev) => (
          <Chip key={ev}>{ev}</Chip>
        ))}
      </div>
    </Slip>
  );
}

export default function Comic() {
  const { publicId } = useParams();
  const navigate = useNavigate();
  const { isAdmin } = useAuth();
  const { showToast } = useToast();

  const [comic, setComic] = useState(null);
  const [autofilling, setAutofilling] = useState(false);

  const comicQuery = useMediaItem("comic", publicId);
  useCanonicalPath("comic", comicQuery.data);
  // Everything past the lookup still speaks UUIDs; only the URL segment
  // changed. Resolved from the fetched row so the two can never disagree.
  const system_id = comicQuery.data?.system_id;
  const { ownData } = useViewScope();
  const franchiseQuery = useMediaList("franchise", LIST_OPTIONS);
  const seriesQuery = useMediaList("series", LIST_OPTIONS);
  const { setMediaItem, fetchMediaItem, invalidateMedia } =
    useMediaCacheUpdate("comic", publicId);

  useEffect(() => {
    if (comicQuery.data) setComic(comicQuery.data);
  }, [comicQuery.data]);

  const franchises = franchiseQuery.data || [];
  const seriesList = seriesQuery.data || [];
  const franchise = useMemo(
    () =>
      comic?.franchise_id
        ? franchises.find((f) => f.system_id === comic.franchise_id) || null
        : null,
    [franchises, comic?.franchise_id],
  );
  const series = useMemo(
    () =>
      comic?.series_id
        ? seriesList.find((s) => s.system_id === comic.series_id) || null
        : null,
    [comic?.series_id, seriesList],
  );

  const loading =
    comicQuery.isLoading || franchiseQuery.isLoading || seriesQuery.isLoading;
  const error =
    comicQuery.error?.message ||
    franchiseQuery.error?.message ||
    seriesQuery.error?.message ||
    null;

  // The viewer's own values (status, rating, progress, plan flags) go through /api/me;
  // saveRelease is the toolbar's release step, the work's half through the
  // catalogue PATCH.
  const { saveOwn, saveRelease } = useOwnTrackerSave("comic", {
    entry: comic,
    setEntry: setComic,
    setMediaItem,
    fetchMediaItem,
  });

  async function handleAutofill() {
    setAutofilling(true);
    try {
      const result = await runAutofill("comic", system_id);
      if (result.status === "error") throw new Error(result.message);
      // A warning: the entry saved, but a source failed - say which.
      showToast(
        result.status,
        result.status === "warning" ? result.message : "Autofill completed",
      );
      await invalidateMedia();
      await fetchMediaItem();
    } catch (e) {
      showToast("error", e.message);
    } finally {
      setAutofilling(false);
    }
  }

  // The heading's title, which the browser tab shows too.
  const titleMain = comic ? getDisplayName(comic, "comic") : null;
  usePageTitle(loading || error ? null : titleMain);

  if (loading) {
    return <MediaLoadingState isLoading loadingText="Loading details..." />;
  }

  if (error || !comic) {
    return (
      <MediaLoadingState
        error={error || "Comic not found"}
        errorTitle="Error Loading Comic"
      />
    );
  }

  // EN leads for comics; the CN title becomes the subtitle when it differs.
  const titleSub =
    comic.comic_name_cn && comic.comic_name_cn !== titleMain
      ? comic.comic_name_cn
      : null;

  const imageUrl = getCoverUrl(comic.cover_image_file);
  const events = parseTypes(comic.events);

  const franchiseName = franchise
    ? getDisplayName(franchise, "franchise")
    : null;

  const startYear = releaseYear(comic.release_date);
  const endYear = releaseYear(comic.end_date);
  const yearRange = startYear
    ? `${startYear}${endYear && endYear !== startYear ? ` – ${endYear}` : ""}`
    : null;

  const issueFin = comic.issue_fin ?? 0;
  const issueTotal = comic.issue_total != null ? comic.issue_total : null;
  const progress = issueTotal ? issueFin / issueTotal : issueFin > 0 ? 1 : 0;
  const progressPct = issueTotal ? Math.round(progress * 100) : null;


  return (
    <DetailContents>
      {/* Breadcrumb: a catalogue path, set in mono */}
      <div className="mb-8 flex items-center justify-between gap-3">
        <nav
          className="font-mono text-[11px] text-text-faint min-w-0 flex items-center gap-3"
          aria-label="Breadcrumb"
        >
          <Link to="/library/comic" className="hover:text-brand transition">
            Comic
          </Link>
          {franchise && (
            <>
              <span aria-hidden="true">/</span>
              <Link
                to={entityPath("franchise", franchise)}
                className="hover:text-brand transition truncate max-w-xs normal-case tracking-normal"
              >
                {franchiseName}
              </Link>
            </>
          )}
          <span aria-hidden="true">/</span>
          <span className="text-text-muted truncate max-w-xs normal-case tracking-normal">
            {titleMain}
          </span>
        </nav>
        <div className="flex shrink-0 items-center gap-3">
          <NeedsWorkBadge ownerType="comic" ownerId={system_id} />
          <ReportProblemButton
            targetType="comic"
            targetId={system_id}
            targetLabel={titleMain}
          />
        </div>
      </div>

      {/* Admin toolbar. Autofill & update is one Comic Vine fetch, blank
          columns only - a save fetches nothing, to spare the hourly quota. */}
      {isAdmin && (
        <AdminActions
          start={
            <>
              <Button onClick={() => navigate(`/modify?id=${system_id}&type=comic`)}>
                Edit
              </Button>
              <Button onClick={handleAutofill} disabled={autofilling}>
                {autofilling ? "Autofilling…" : "Autofill & update"}
              </Button>
            </>
          }
          end={
            <>
              <MarkReleaseButton type="comic" entry={comic} title={titleMain} canTrack={ownData} onPatch={saveRelease} />
              <MarkCompletedButton
                type="comic"
                entry={comic}
                onClick={async () => {
                  if (!isAdmin) return;
                  try {
                    const res = await fetch(
                      endpoints.resource("comic").complete(system_id),
                      { method: "POST", credentials: "include" },
                    );
                    if (!res.ok) throw new Error("Request failed");
                    showToast("success", "Marked as Completed!");
                    await invalidateMedia();
                    await fetchMediaItem();
                  } catch {
                    showToast("error", "Update failed");
                  }
                }}
              />
            </>
          }
        />
      )}

      {/* Main Grid */}
      <DetailColumns>
        <DetailHeading>
          {/* Header */}
          {/* No eyebrow above the title: what it repeated is on the Information
              card, and the breadcrumb names the type. */}
          <header>
            <div className="flex items-baseline gap-4 flex-wrap mb-2">
              <h1 className="font-display text-5xl sm:text-6xl font-semibold text-text leading-[0.95]">
                {titleMain}
              </h1>
              {comic.volume_label && (
                <span className="font-mono text-xl text-text-faint">
                  {comic.volume_label}
                </span>
              )}
            </div>
            {titleSub && (
              <h2 className="text-lg text-text-muted font-normal mb-4">
                {titleSub}
              </h2>
            )}
            {/* What restricts this entry, if anything. Its franchise's
                own labels are shown on the franchise, where they can be
                changed. */}
            <ContentLabelChips labels={comic.content_labels} className="mb-6" />


            {/* Franchise / Series lineage */}
            <div className="flex flex-col sm:flex-row sm:items-center gap-1 sm:gap-6 text-sm pt-3 border-t border-border">
              <div className="flex items-baseline gap-2">
                <Eyebrow>Franchise</Eyebrow>
                {franchise ? (
                  <Link to={entityPath("franchise", franchise)} className={lineageLinkCls}>
                    {franchiseName}
                  </Link>
                ) : (
                  <span className="text-text-faint">Independent</span>
                )}
              </div>
              <div className="flex items-baseline gap-2">
                <Eyebrow>Series</Eyebrow>
                {series ? (
                  <Link to={entityPath("series", series)} className={lineageLinkCls}>
                    {getDisplayName(series, "series")}
                  </Link>
                ) : (
                  <span className="text-text-faint">None</span>
                )}
              </div>
            </div>
          </header>
        </DetailHeading>

        <DetailSide
          cover={
            <div className="flex border border-border bg-surface">
              <div className="relative flex-1 min-w-0">
                <RatingStamp
                  rating={comic.my_rating}
                  size="md"
                  tilt
                  className="absolute top-2 right-2 z-10"
                />
                <div className="w-full aspect-[2/3] bg-surface-2 overflow-hidden">
                  <LazyImage
                    src={imageUrl}
                    alt="Cover"
                    className="w-full h-full object-cover"
                    style={focusStyle(comic.cover_image_focus)}
                    onError={(e) => {
                      e.target.src = FALLBACK_SVG;
                    }}
                  />
                </div>
                {/* Progress rule along the bottom edge of the cover */}
                <ProgressRule value={progress} />
                <div className="flex flex-wrap justify-between gap-x-2 px-2 py-1.5 font-mono text-[10px] text-text-faint">
                  <span>Issues</span>
                  <span className="text-text">
                    {issueFin} / {issueTotal ?? "?"}
                    {progressPct != null ? ` · ${progressPct}%` : ""}
                  </span>
                </div>
              </div>
            </div>
          }
          beside={
            <SourcesCard
              sources={comic.sources}
              coverUrl={imageUrl}
              mediaType="comic"
              comicvineLink={comic.comicvine_link}
            />
          }
        />

        <DetailBody>
          {/* Where this entry sits in the orders the viewer follows. */}
          <TocSection id="orders" label="Orders">
            <FollowedOrderPanel entryId={comic.system_id} />
          </TocSection>

          {/* My Tracker — comic tracks issues only, so the shared single-counter
              card fits without a comic-specific tracker block. */}
          <TocSection id="tracker" label="My tracker">
            <MyTrackerCard
              epFin={comic.issue_fin ?? 0}
              epTotal={comic.issue_total != null ? comic.issue_total : "?"}
              watchingStatus={comic.reading_status || "Might Read"}
              myRating={comic.my_rating}
              canTrack={ownData}
              pinged={comic.is_pinged}
              onPingedChange={(v) =>
                saveOwn({ is_pinged: v }, v ? "Pinned to the dashboard" : "Unpinned")
              }
              onEpChange={(v) =>
                saveOwn({ issue_fin: v }, "Issue progress saved")
              }
              onStatusChange={(v) =>
                saveOwn({ reading_status: v }, "Status updated")
              }
              onRatingChange={(v) =>
                saveOwn({ my_rating: v || null }, "Rating saved")
              }
              toRewatch={comic.to_reread}
              onToRewatchChange={(v) =>
                saveOwn(
                  { to_reread: v },
                  v ? "Marked for reread" : "Removed from reread",
                )
              }
              rewatchLabel="To Reread"
              statusOptions={READING_STATUSES}
              ratingOptions={MY_RATINGS}
              statusLabel="Reading Status"
            />
          </TocSection>

          {/* Detail Cards */}
          <div className="space-y-6">
            <TocSection id="naming" label="Naming">
              <NamingCard type="comic" item={comic} />
            </TocSection>
            <TocSection id="information" label="Information">
              <InfoCard
                title="Information"
                fields={[
                  // The genres are on the Genres card and the reading status
                  // on the tracker.
                  [
                    {
                      label: publisherLabel(comic, "出版商"),
                      value: publisherValue(comic),
                    },
                    { label: "Type", value: comic.comic_type },
                    { label: "Continuity", value: comic.continuity },
                    { label: "Era", value: comic.era },
                  ],
                  [
                    {
                      label: "Serialization Status",
                      value: comic.serialization_status,
                    },
                    { label: "Release Year", value: yearRange },
                    { label: "Volume Label", value: comic.volume_label },
                    {
                      label: "Issue Total",
                      value:
                        comic.issue_total != null
                          ? String(comic.issue_total)
                          : null,
                    },
                  ],
                ]}
              />
            </TocSection>
            <TocSection id="events" label="Events">
              {events.length > 0 && <EventsCard events={events} />}
            </TocSection>
            {/* Genres last; a comic has no Production card. */}
            <TocSection id="genres" label="Genres">
              <GenresCard item={comic} />
            </TocSection>
          </div>

          {/* Structured Notes */}
          <ComicNotes
            key={comic.system_id}
            comic={comic}
            series={series}
            franchise={franchise}
          />
        </DetailBody>
      </DetailColumns>
    </DetailContents>
  );
}
