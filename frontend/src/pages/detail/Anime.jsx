// Frontend: page component file for Anime.
import { useState, useEffect, useMemo } from "react";
import { animeSeasonYear } from "../../lib/releaseDate";
import { useParams, useNavigate, Link } from "react-router-dom";
import NeedsWorkBadge from "../../components/needs-work/NeedsWorkBadge";
import ReportProblemButton from "../../components/requests/ReportProblemButton";
import { useAuth } from "../../contexts/AuthContext";
import FollowedOrderPanel from "../../components/tracker/FollowedOrderPanel";
import { useToast } from "../../hooks/useToast";
import { useOwnTrackerSave } from "../../hooks/useOwnTrackerSave";
import { useViewScope } from "../../hooks/useViewScope";
import { getCoverUrl, FALLBACK_SVG, getDisplayName } from "../../utils/media";
import RelationsSection from "../../components/tracker/RelationsSection";
import { endpoints } from "../../api/endpoints";
import MarkReleaseButton from "../../components/tracker/MarkReleaseButton";
import MarkCompletedButton from "../../components/tracker/MarkCompletedButton";
import AdminActions from "../../components/layout/AdminActions";
import AnimeNotes from "./AnimeNotes";
import InfoCard from "../../components/info/InfoCard";
import GenresCard from "../../components/info/GenresCard";
import {
  publisherLabel,
  publisherValue,
  studioValue,
} from "../../components/info/StudioLinks";
import { creditValue } from "../../components/info/PersonLinks";
import NamingCard from "../../components/info/NamingCard";
import ScoreBlock from "../../components/info/ScoreBlock";
import SourcesCard from "../../components/info/SourcesCard";
import MyTrackerCard from "../../components/tracker/MyTrackerCard";
import MediaLoadingState from "../../components/layout/MediaLoadingState";
import DetailContents, { TocSection } from "../../components/layout/DetailContents";
import { usePageTitle } from "../../contexts/PageTitleContext";
import { useMediaCacheUpdate } from "../../hooks/useMediaCacheUpdate";
import { useMediaItem } from "../../hooks/useMediaItem";
import { useMediaList } from "../../hooks/useMediaList";
import { Button, RatingStamp, ProgressRule, eyebrowCls } from "../../components/ui/primitives";
import { AIRING_WATCHING_STATUSES } from "../../config/fieldOptions";
import { useCasting } from "../../hooks/useCasting";
import { useCanonicalPath } from "../../hooks/useCanonicalPath";
import { entityPath } from "../../lib/entityPath";
import ContentLabelChips from "../../components/info/ContentLabelChips";
import { focusStyle } from "../../lib/covers";
import CastSection from "../../components/info/CastSection";
import LazyImage from "../../components/ui/LazyImage";
import { formatProgress } from "../../lib/progressStep";
import { runAutofill } from "../../lib/enrich";

const MY_RATINGS = ["S", "A+", "A", "B", "C", "D", "E", "F"];

const LIST_OPTIONS = { params: { limit: 2000 } };


export default function Anime() {
  const { publicId } = useParams();
  const navigate = useNavigate();
  const { isAdmin } = useAuth();
  const { showToast } = useToast();
  const { ownData } = useViewScope();

  const [anime, setAnime] = useState(null);
  const [autofilling, setAutofilling] = useState(false);
  const animeQuery = useMediaItem("anime", publicId);
  useCanonicalPath("anime", animeQuery.data);
  // Everything past the lookup still speaks UUIDs; only the URL segment
  // changed. Resolved from the fetched row so the two can never disagree.
  const system_id = animeQuery.data?.system_id;
  const franchiseQuery = useMediaList("franchise", LIST_OPTIONS);
  const seriesQuery = useMediaList("series", LIST_OPTIONS);
  const { setMediaItem, fetchMediaItem, invalidateMedia } =
    useMediaCacheUpdate("anime", publicId);
  const castingQuery = useCasting("anime", anime?.system_id);
  const cast = castingQuery.data?.cast || [];

  useEffect(() => {
    if (animeQuery.data) setAnime(animeQuery.data);
  }, [animeQuery.data]);

  const allFranchises = franchiseQuery.data || [];
  const allSeries = seriesQuery.data || [];
  const franchise = useMemo(
    () =>
      anime?.franchise_id
        ? allFranchises.find((f) => f.system_id === anime.franchise_id) || null
        : null,
    [allFranchises, anime?.franchise_id],
  );
  const series = useMemo(
    () =>
      anime?.series_id
        ? allSeries.find((s) => s.system_id === anime.series_id) || null
        : null,
    [allSeries, anime?.series_id],
  );
  const loading =
    animeQuery.isLoading ||
    franchiseQuery.isLoading ||
    seriesQuery.isLoading;
  const error =
    animeQuery.error?.message ||
    franchiseQuery.error?.message ||
    seriesQuery.error?.message ||
    null;

  // The viewer's own values (status, rating, progress, plan flags) go through /api/me;
  // saveRelease is the toolbar's release step, the work's half through the
  // catalogue PATCH.
  const { saveOwn, saveRelease } = useOwnTrackerSave("anime", {
    entry: anime,
    setEntry: setAnime,
    setMediaItem,
    fetchMediaItem,
  });

  async function handleAutofill() {
    setAutofilling(true);
    try {
      const result = await runAutofill("anime", system_id);
      if (result.status === "error") throw new Error(result.message);
      // A warning: the entry saved, but a source failed - say which.
      showToast(
        result.status,
        result.message || "Tenrai autofill completed",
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
  const titleMain = anime
    ? getDisplayName(anime, "anime") || "Unknown"
    : null;
  usePageTitle(loading || error ? null : titleMain);

  if (loading) {
    return <MediaLoadingState isLoading loadingText="Loading details..." />;
  }

  if (error || !anime) {
    return (
      <MediaLoadingState
        error={error || "Anime not found"}
        errorTitle="Error Loading Anime"
      />
    );
  }

  const titleSub =
    anime.anime_name_en && anime.anime_name_en !== titleMain
      ? anime.anime_name_en
      : anime.anime_name_roman && anime.anime_name_roman !== titleMain
        ? anime.anime_name_roman
        : null;

  const imageUrl = getCoverUrl(anime.cover_image_file);

  const epFin = anime.ep_fin || 0;
  const epTotal = anime.ep_total != null ? anime.ep_total : "?";
  const hasCum = (anime.ep_previous || 0) > 0;
  const cumFin = anime.cum_ep_fin ?? epFin;
  const cumTotal = anime.cum_ep_total ?? epTotal;
  const epTotalDisplay =
    anime.ep_total != null
      ? hasCum && anime.cum_ep_total != null
        ? `${formatProgress(anime.ep_total)} (${formatProgress(anime.cum_ep_total)})`
        : formatProgress(anime.ep_total)
      : null;
  const progressPct =
    epTotal !== "?" ? Math.round((epFin / Number(epTotal)) * 100) : 0;

  // A special says where it sits after the season it belongs to: "Season 2
  // 第13集". With no season part the episode stands alone.
  const seasonPartDisplay =
    [
      anime.season_part,
      anime.ep_special != null && anime.ep_special !== ""
        ? `第${anime.ep_special}集`
        : null,
    ]
      .filter(Boolean)
      .join(" ") || null;

  const franchiseName = franchise
    ? getDisplayName(franchise, "franchise", "")
    : null;
  const seriesName = series
    ? getDisplayName(series, "series", "")
    : null;

  // The season names the JP broadcast, so its year is the JP date's season
  // year (a December WIN is next year's).
  const releaseSeasonYear =
    anime.release_season && anime.release_date_jp
      ? `${anime.release_season} ${animeSeasonYear(anime.release_season, anime.release_date_jp)}`
      : anime.release_season || null;


  return (
    <DetailContents>
      {/* Breadcrumb: a catalogue path, set in mono */}
      <div className="mb-8 flex items-center justify-between gap-3">
        <nav
          className="font-mono text-[11px] text-text-faint min-w-0 flex items-center gap-3"
          aria-label="Breadcrumb"
        >
          <Link to="/library/anime" className="hover:text-brand transition">
            Anime
          </Link>
          <span aria-hidden="true">/</span>
          <span className="text-text-muted truncate max-w-xs normal-case tracking-normal">
            {titleMain}
          </span>
        </nav>
        <div className="flex shrink-0 items-center gap-3">
          <NeedsWorkBadge ownerType="anime" ownerId={system_id} />
          <ReportProblemButton
            targetType="anime"
            targetId={system_id}
            targetLabel={titleMain}
          />
        </div>
      </div>

      {/* Admin toolbar: a plain instrument strip */}
      {isAdmin && (
        <AdminActions
          start={
            <>
              <Button onClick={() => navigate(`/modify?id=${system_id}`)}>
                Edit
              </Button>
              <Button onClick={handleAutofill} disabled={autofilling}>
                {autofilling ? "Autofilling…" : "Autofill & update"}
              </Button>
            </>
          }
          end={
            <>
              <MarkReleaseButton type="anime" entry={anime} title={titleMain} canTrack={ownData} onPatch={saveRelease} />
              <MarkCompletedButton
                type="anime"
                entry={anime}
                onClick={async () => {
                  if (!isAdmin) return;
                  try {
                    const res = await fetch(endpoints.resource("anime").complete(system_id), {
                      method: "POST",
                      credentials: "include",
                    });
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

      {/* Main Grid: 4 columns */}
      <div className="grid grid-cols-1 lg:grid-cols-4 gap-8">
        {/* ========== LEFT COLUMN ========== */}
        <div className="lg:col-span-1 space-y-6">
          {/* Poster: the cover and the rating stamp */}
          <div className="flex border border-border bg-surface">
            <div className="relative flex-1 min-w-0">
              <RatingStamp
                rating={anime.my_rating}
                size="md"
                tilt
                className="absolute top-2 right-2 z-10"
              />
              <div className="w-full aspect-[2/3] bg-surface-2 overflow-hidden">
                <LazyImage
                  src={imageUrl}
                  alt="Cover"
                  className="w-full h-full object-cover"
                  style={focusStyle(anime.cover_image_focus)}
                  onError={(e) => {
                    e.target.src = FALLBACK_SVG;
                  }}
                />
              </div>
              {/* Progress rule along the bottom edge of the cover */}
              <ProgressRule
                value={epTotal !== "?" ? progressPct / 100 : epFin > 0 ? 1 : 0}
              />
              <div className="flex justify-between px-2 py-1.5 font-mono text-[10px] text-text-faint">
                <span>Progress</span>
                <span className="text-text">
                  {epFin} / {epTotal}
                  {epTotal !== "?" ? ` · ${progressPct}%` : ""}
                </span>
              </div>
            </div>
          </div>

          {/* Sources */}
          <SourcesCard
            sources={anime.sources}
            coverUrl={imageUrl}
            mediaType="anime"
            malLink={anime.mal_link}
            exclusiveSource={anime.exclusive_source}
          />

          <RelationsSection mediaType="anime" entryId={anime.system_id} />
        </div>

        {/* ========== RIGHT COLUMN ========== */}
        <div className="lg:col-span-3 space-y-10">
          {/* Header & Titles */}
          {/* No eyebrow above the title: what it repeated is on the Information
              card, and the breadcrumb names the type. */}
          <header>
            <h1 className="font-display text-5xl sm:text-6xl font-semibold text-text leading-[0.95] mb-2">
              {titleMain}
            </h1>
            {titleSub && (
              <h2 className="text-lg text-text-muted font-normal mb-4">
                {titleSub}
              </h2>
            )}
            {/* What restricts this entry, if anything. Its franchise's
                own labels are shown on the franchise, where they can be
                changed. */}
            <ContentLabelChips labels={anime.content_labels} className="mb-6" />


            {/* Franchise / Series lineage */}
            <div className="flex flex-col sm:flex-row sm:items-center gap-1 sm:gap-6 text-sm mb-8 pt-3 border-t border-border">
              <div className="flex items-baseline gap-2">
                <span className={eyebrowCls}>
                  Franchise
                </span>
                {franchise ? (
                  <Link
                    to={entityPath("franchise", franchise)}
                    className="text-text underline decoration-border-strong underline-offset-4 hover:decoration-brand hover:text-brand transition"
                  >
                    {franchiseName}
                  </Link>
                ) : (
                  <span className="text-text-faint">Independent</span>
                )}
              </div>
              <div className="flex items-baseline gap-2">
                <span className={eyebrowCls}>
                  Series
                </span>
                {series ? (
                  <Link
                    to={entityPath("series", series)}
                    className="text-text underline decoration-border-strong underline-offset-4 hover:decoration-brand hover:text-brand transition"
                  >
                    {seriesName}
                  </Link>
                ) : (
                  <span className="text-text-faint">None</span>
                )}
              </div>
            </div>

            <ScoreBlock
              malScore={anime.mal_rating}
              malRank={anime.mal_rank}
              anilistScore={anime.anilist_rating}
              anilistRank={anime.anilist_rank}
              anilistPopularityRank={anime.anilist_popularity_rank}
            />
          </header>

          {/* Where this entry sits in the orders the viewer follows. */}
          <TocSection id="orders" label="Orders">
            <FollowedOrderPanel entryId={anime.system_id} />
          </TocSection>

          {/* My Tracker Block */}
          <TocSection id="tracker" label="My tracker">
            <MyTrackerCard
              epFin={epFin}
              epTotal={epTotal}
              hasCum={hasCum}
              cumFin={cumFin}
              cumTotal={cumTotal}
              watchingStatus={anime.watching_status}
              myRating={anime.my_rating}
              timeFin={anime.time_fin}
              watchNext={anime.watch_next}
              toRewatch={anime.to_rewatch}
              canTrack={ownData}
              pinged={anime.is_pinged}
              onPingedChange={(v) =>
                saveOwn({ is_pinged: v }, v ? "Pinned to the dashboard" : "Unpinned")
              }
              onEpChange={(v) =>
                saveOwn({ ep_fin: v }, "Episode progress saved")
              }
              onStatusChange={(v) =>
                saveOwn({ watching_status: v }, "Status updated")
              }
              onRatingChange={(v) =>
                saveOwn({ my_rating: v }, "Rating saved")
              }
              onTimeFinChange={(v) =>
                saveOwn({ time_fin: v }, "Paused position saved")
              }
              onWatchNextChange={(v) =>
                saveOwn(
                  { watch_next: v },
                  v ? "Added to Watch Next" : "Removed from Watch Next",
                )
              }
              onToRewatchChange={(v) =>
                saveOwn(
                  { to_rewatch: v },
                  v ? "Marked for rewatch" : "Removed from rewatch",
                )
              }
              statusOptions={AIRING_WATCHING_STATUSES}
              ratingOptions={MY_RATINGS}
            />
          </TocSection>

          {/* Naming / Information / Production (stacked) */}
          <div className="space-y-6">
            <TocSection id="naming" label="Naming">
              <NamingCard type="anime" item={anime} />
            </TocSection>
            <TocSection id="information" label="Information">
              <InfoCard
                title="Information"
                fields={[
                  // Original / Remake is shown for a remake alone: an
                  // original is the default and says nothing.
                  [
                    { label: "本傳/外傳", value: anime.is_main },
                    { label: "Airing Type", value: anime.airing_type },
                    { label: "Season Part", value: seasonPartDisplay },
                    ...(anime.original_or_remake === "Remake"
                      ? [{ label: "Original / Remake", value: anime.original_or_remake }]
                      : []),
                  ],
                  [
                    { label: "Airing Status", value: anime.airing_status },
                    { label: "Total Episodes", value: epTotalDisplay },
                    {
                      label: "Runtime (min)",
                      value:
                        anime.runtime_min != null ? String(anime.runtime_min) : null,
                    },
                  ],
                  // The season leads the dates it is derived from. The dates
                  // are shown verbatim: a year-only date must not be dressed
                  // up as a month.
                  [
                    { label: "Release Season", value: releaseSeasonYear },
                    { label: "Release Date JP", value: anime.release_date_jp || null },
                    { label: "Release Date TW", value: anime.release_date_tw || null },
                  ],
                ]}
              />
            </TocSection>
            <TocSection id="genres" label="Genres">
              <GenresCard item={anime} />
            </TocSection>
            <TocSection id="production" label="Production">
              <InfoCard
                title="Production"
                fields={[
                  [
                    { label: "Studio", value: studioValue(anime) },
                    {
                      // The heading comes from the ref the backend built, not
                      // from here — see publisherLabel.
                      label: publisherLabel(anime, "台灣代理商"),
                      value: publisherValue(anime),
                    },
                  ],
                  [
                    {
                      label: "Director",
                      value: creditValue(anime, "director", anime.director),
                    },
                    {
                      label: "Producer",
                      value: creditValue(anime, "producer", anime.producer),
                    },
                  ],
                  {
                    label: "Music",
                    value: creditValue(anime, "composer", anime.music),
                  },
                ]}
              />
            </TocSection>
          </div>

          {/* Cast */}
          <TocSection id="cast" label="Cast">
            <CastSection cast={cast} />
          </TocSection>

          {/* Structured Notes */}
          <AnimeNotes
            key={anime.system_id}
            anime={anime}
            series={series}
            franchise={franchise}
          />
        </div>
      </div>

    </DetailContents>
  );
}
