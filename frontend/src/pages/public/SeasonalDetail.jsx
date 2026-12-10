// Frontend: page component file for SeasonalDetail.
import { useState, useEffect } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { useParams, useNavigate } from "react-router-dom";
import { useAuth } from "../../contexts/AuthContext";
import { hasNewerListWrite } from "../../api/listWriteQueue";
import { putMyListRow } from "../../api/myList";
import { settleListSave } from "../../lib/listRowFold";
import { usePageTitle } from "../../contexts/PageTitleContext";
import { useViewScope } from "../../hooks/useViewScope";
import { useToast } from "../../hooks/useToast";
import { getRatingWeight } from "../../utils/media";
import DashboardCard from "../../components/tracker/DashboardCard";
import { progressToast } from "../../lib/progressToast";
import RatingDistributionBlock from "../../components/info/RatingDistributionBlock";
import SeasonBulkActions from "../../components/tracker/SeasonBulkActions";
import CatalogueSeasonGrid from "../../components/seasonal/CatalogueSeasonGrid";
import { Eyebrow, ProgressRule, RatingStamp, Slip } from "../../components/ui/primitives";

// Section definitions — display order and status membership
const SECTIONS = [
  {
    key: "completed",
    label: "Completed",
    statuses: ["Completed", "Completed (解說)"],
  },
  {
    key: "watching",
    label: "Watching",
    statuses: ["Active Watching", "Passive Watching", "Paused"],
  },
  {
    key: "when_airs",
    label: "Watch When Airs",
    statuses: ["Watch When Airs"],
  },
  {
    key: "planned",
    label: "Plan to Watch",
    statuses: ["Plan to Watch"],
  },
  {
    key: "might",
    label: "Might Watch",
    statuses: ["Might Watch"],
  },
  {
    key: "dropped",
    label: "Dropped",
    statuses: ["Dropped", "Temp Dropped", "Won't Watch"],
  },
];

const EXPECTATION_WEIGHT = { Highest: 0, High: 1, Medium: 2, Low: 3 };
const RATING_OPTIONS = ["S", "A+", "A", "B", "C", "D", "E", "F"];

const SEASONS = ["WIN", "SPR", "SUM", "FAL"];

function getAdjacentSeason(current, direction) {
  const parts = current.split(" ");
  if (parts.length !== 2) return null;
  const [season, year] = parts;
  const idx = SEASONS.indexOf(season);
  if (idx === -1) return null;
  if (direction === "prev") {
    return idx === 0
      ? `FAL ${parseInt(year, 10) - 1}`
      : `${SEASONS[idx - 1]} ${year}`;
  }
  return idx === SEASONS.length - 1
    ? `WIN ${parseInt(year, 10) + 1}`
    : `${SEASONS[idx + 1]} ${year}`;
}

function sortAnime(items, franchiseMap) {
  return [...items].sort((a, b) => {
    // 1. My Rating (lower weight = better)
    const rA = getRatingWeight(a.my_rating);
    const rB = getRatingWeight(b.my_rating);
    if (rA !== rB) return rA - rB;

    // 2. Franchise Expectation
    const fA = franchiseMap[a.franchise_id];
    const fB = franchiseMap[b.franchise_id];
    const eA = EXPECTATION_WEIGHT[fA?.franchise_expectation] ?? 99;
    const eB = EXPECTATION_WEIGHT[fB?.franchise_expectation] ?? 99;
    return eA - eB;
  });
}

// A count as a display figure under a mono label (the ScoreBlock pattern).
function StatFigure({ label, value }) {
  return (
    <div className="pr-6 border-r border-border last:border-r-0 last:pr-0">
      <Eyebrow className="mb-1">{label}</Eyebrow>
      <div className="font-display text-2xl leading-none tabular-nums text-text">{value}</div>
    </div>
  );
}

function SeasonalDetailWithList() {
  const queryClient = useQueryClient();
  const { seasonal_id } = useParams();
  const seasonalId = decodeURIComponent(seasonal_id);
  const navigate = useNavigate();
  // The season's rating and the episode steppers are the viewer's own (a
  // list); the bulk actions write the catalogue (manage.catalog).
  const { isAdmin } = useAuth();
  const { ownData: canTrack } = useViewScope();
  const { showToast } = useToast();

  const prevSeason = getAdjacentSeason(seasonalId, "prev");
  const nextSeason = getAdjacentSeason(seasonalId, "next");

  const [seasonal, setSeasonal] = useState(null);
  const [animeData, setAnimeData] = useState([]);
  const [franchiseMap, setFranchiseMap] = useState({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [savingRating, setSavingRating] = useState(false);
  // Bumped after a season-wide action so the season and its anime reload.
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    async function load() {
      try {
        const [sRes, aRes, fRes] = await Promise.all([
          fetch(`/api/seasonal/${encodeURIComponent(seasonalId)}`, {
            credentials: "include",
          }),
          fetch(`/api/anime/?airing_season=${encodeURIComponent(seasonalId)}`, {
            credentials: "include",
          }),
          fetch("/api/franchise/", { credentials: "include" }),
        ]);
        if (!sRes.ok) throw new Error(`Seasonal '${seasonalId}' not found.`);
        if (!aRes.ok || !fRes.ok)
          throw new Error("Failed to load seasonal data.");

        const [s, anime, franchises] = await Promise.all([
          sRes.json(),
          aRes.json(),
          fRes.json(),
        ]);
        setSeasonal(s);
        setAnimeData(anime);
        const map = {};
        franchises.forEach((f) => {
          map[f.system_id] = f;
        });
        setFranchiseMap(map);
      } catch (e) {
        setError(e.message);
      } finally {
        setLoading(false);
      }
    }
    load();
  }, [seasonalId, reloadKey]);

  async function handleRatingChange(newRating) {
    const value = newRating === "" ? null : newRating;
    setSeasonal((prev) => ({ ...prev, my_rating: value }));
    setSavingRating(true);
    try {
      const res = await fetch(
        `/api/seasonal/${encodeURIComponent(seasonalId)}`,
        {
          method: "PATCH",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ my_rating: value }),
          credentials: "include",
        },
      );
      if (!res.ok) throw new Error("Failed to save rating.");
      showToast("success", "Seasonal rating saved.");
    } catch {
      showToast("error", "Failed to save rating.");
    } finally {
      setSavingRating(false);
    }
  }

  async function handleEpChange(sysId, newVal, prevVal) {
    const before = animeData.find((a) => a.system_id === sysId);
    setAnimeData((prev) =>
      prev.map((a) =>
        a.system_id === sysId
          ? { ...a, ep_fin: newVal, cum_ep_fin: (a.ep_previous || 0) + newVal }
          : a,
      ),
    );
    try {
      const saved = await putMyListRow(sysId, { ep_fin: newVal });
      // Only the last of several quick steps settles (api/listWriteQueue.js).
      if (hasNewerListWrite(sysId)) return;
      const settle = await settleListSave(
        queryClient,
        "anime",
        before,
        saved,
        `/api/anime/${sysId}`,
      );
      setAnimeData((prev) =>
        prev.map((a) => (a.system_id === sysId ? settle(a) : a)),
      );
      showToast("success", progressToast(before, saved, "Episodes updated!"));
    } catch {
      if (hasNewerListWrite(sysId)) return;
      setAnimeData((prev) =>
        prev.map((a) =>
          a.system_id === sysId
            ? {
                ...a,
                ep_fin: prevVal,
                cum_ep_fin: (a.ep_previous || 0) + prevVal,
              }
            : a,
        ),
      );
      showToast("error", "Network error. Progress reverted.");
    }
  }

  if (loading) {
    return (
      <div className="flex items-center justify-center py-24">
        <div className="text-center">
          <i className="fas fa-spinner fa-spin text-brand text-3xl mb-3"></i>
          <p className="text-text-faint text-sm">Loading seasonal data...</p>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="max-w-7xl mx-auto px-4 py-12">
        <div className="text-center border border-danger text-danger p-6">
          <p className="font-bold">Error loading seasonal page.</p>
          <p className="text-sm mt-1">{error}</p>
        </div>
      </div>
    );
  }

  const totalEntries = animeData.length;
  const completedCount = seasonal?.entry_completed ?? 0;
  const plannedCount = seasonal?.entry_planned ?? 0;
  const droppedCount = seasonal?.entry_dropped ?? 0;
  const completionPct =
    totalEntries > 0 ? Math.round((completedCount / totalEntries) * 100) : 0;

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-12">
      {/* Hero */}
      <Slip title="Season">
        <div className="flex flex-col sm:flex-row sm:items-start gap-6">
          {/* Left: name + stats */}
          <div className="flex-1 min-w-0">
            <div className="flex items-center gap-3 mb-2">
              <button
                onClick={() =>
                  navigate(`/seasonal/${encodeURIComponent(prevSeason)}`)
                }
                className="w-8 h-8 flex items-center justify-center border border-border-strong text-text-faint hover:text-brand hover:border-brand transition shrink-0"
                title={`Previous: ${prevSeason}`}
              >
                <i className="fas fa-chevron-left text-xs"></i>
              </button>
              <h1 className="font-display text-4xl font-semibold text-text leading-none">
                {seasonalId}
              </h1>
              <button
                onClick={() =>
                  navigate(`/seasonal/${encodeURIComponent(nextSeason)}`)
                }
                className="w-8 h-8 flex items-center justify-center border border-border-strong text-text-faint hover:text-brand hover:border-brand transition shrink-0"
                title={`Next: ${nextSeason}`}
              >
                <i className="fas fa-chevron-right text-xs"></i>
              </button>
              <RatingStamp rating={seasonal?.my_rating} size="md" />
            </div>

            <div className="flex flex-wrap gap-x-6 gap-y-3 mt-5">
              <StatFigure label="Total" value={totalEntries} />
              <StatFigure label="Planned" value={plannedCount} />
              <StatFigure label="Watching" value={seasonal?.entry_watching ?? 0} />
              <StatFigure label="Completed" value={completedCount} />
              {droppedCount > 0 && <StatFigure label="Dropped" value={droppedCount} />}
            </div>

            {/* Completion bar */}
            <div className="mt-4">
              <div className="flex justify-between items-center mb-1.5">
                <Eyebrow>Completion</Eyebrow>
                <span className="font-mono text-[10px] text-text tabular-nums">
                  {completionPct}%
                </span>
              </div>
              <ProgressRule value={completionPct / 100} />
            </div>
          </div>

          {/* Right: the viewer's own rating, and the editor's season-wide actions */}
          {(canTrack || isAdmin) && (
            <div className="shrink-0 space-y-4">
              {canTrack && (
                <>
                  <Eyebrow as="label" className="block mb-1.5">
                    Seasonal rating
                  </Eyebrow>
                  <div className="flex items-center gap-2">
                    <select
                      value={seasonal?.my_rating || ""}
                      onChange={(e) => handleRatingChange(e.target.value)}
                      disabled={savingRating}
                      className="bg-surface border border-border-strong text-text text-sm px-3 py-1.5 focus:outline-none focus:ring-2 focus:ring-brand disabled:opacity-50"
                    >
                      <option value="">—</option>
                      {RATING_OPTIONS.map((r) => (
                        <option key={r} value={r}>
                          {r}
                        </option>
                      ))}
                    </select>
                    {savingRating && (
                      <i className="fas fa-spinner fa-spin text-brand text-sm"></i>
                    )}
                  </div>
                </>
              )}
              {isAdmin && (
                <SeasonBulkActions
                  anime={animeData}
                  onDone={() => setReloadKey((k) => k + 1)}
                />
              )}
            </div>
          )}
        </div>
      </Slip>

      {/* Rating Distribution */}
      <RatingDistributionBlock animeData={animeData} />

      {/* Sections */}
      <div className="space-y-12">
        {SECTIONS.map((section) => {
          const items = animeData.filter((a) =>
            section.statuses.includes(a.watching_status),
          );
          if (items.length === 0) return null;
          const sorted = sortAnime(items, franchiseMap);

          return (
            <section key={section.key}>
              <div className="flex items-center gap-3 mb-6 pb-2 border-b border-border">
                <h2 className="font-mono text-[11px] text-text-muted font-normal">
                  {section.label}
                </h2>
                <span className="font-mono text-[11px] text-text-faint tabular-nums">
                  {sorted.length}
                </span>
              </div>
              <div className="grid grid-cols-1 lg:grid-cols-2 xl:grid-cols-3 gap-6">
                {sorted.map((anime) => (
                  <DashboardCard
                    key={anime.system_id}
                    anime={anime}
                    franchise={franchiseMap[anime.franchise_id]}
                    canTrack={canTrack}
                    onEpChange={handleEpChange}
                    showMalScore
                  />
                ))}
              </div>
            </section>
          );
        })}

        {totalEntries === 0 && (
          <div className="flex flex-col items-center justify-center py-16 border border-dashed border-border-strong">
            <p className="text-text-faint text-sm">
              No anime entries for this season.
            </p>
          </div>
        )}
      </div>
    </div>
  );
}

// Without a list: the season's anime as the catalogue has them, with no
// status split, no counters built from a list and no season rating. The
// editor's season-wide actions stay, since they write the catalogue.
function SeasonalDetailCatalogue() {
  const { seasonal_id } = useParams();
  const seasonalId = decodeURIComponent(seasonal_id);
  const navigate = useNavigate();
  const { isAdmin } = useAuth();
  const prevSeason = getAdjacentSeason(seasonalId, "prev");
  const nextSeason = getAdjacentSeason(seasonalId, "next");

  const [animeData, setAnimeData] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    async function load() {
      setLoading(true);
      try {
        const res = await fetch(
          `/api/anime/?airing_season=${encodeURIComponent(seasonalId)}`,
          { credentials: "include" },
        );
        if (!res.ok) throw new Error("Failed to load seasonal data.");
        setAnimeData(await res.json());
        setError(null);
      } catch (e) {
        setError(e.message);
      } finally {
        setLoading(false);
      }
    }
    load();
  }, [seasonalId, reloadKey]);

  if (loading) {
    return (
      <div className="flex items-center justify-center py-24">
        <div className="text-center">
          <i className="fas fa-spinner fa-spin text-brand text-3xl mb-3"></i>
          <p className="text-text-faint text-sm">Loading seasonal data...</p>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="max-w-7xl mx-auto px-4 py-12">
        <div className="text-center border border-danger text-danger p-6">
          <p className="font-bold">Error loading seasonal page.</p>
          <p className="text-sm mt-1">{error}</p>
        </div>
      </div>
    );
  }

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-12">
      <Slip title="Season">
        <div className="flex flex-col sm:flex-row sm:items-start gap-6">
          <div className="flex-1 min-w-0">
            <div className="flex items-center gap-3 mb-2">
              <button
                onClick={() => navigate(`/seasonal/${encodeURIComponent(prevSeason)}`)}
                className="w-8 h-8 flex items-center justify-center border border-border-strong text-text-faint hover:text-brand hover:border-brand transition shrink-0"
                title={`Previous: ${prevSeason}`}
              >
                <i className="fas fa-chevron-left text-xs"></i>
              </button>
              <h1 className="font-display text-4xl font-semibold text-text leading-none">
                {seasonalId}
              </h1>
              <button
                onClick={() => navigate(`/seasonal/${encodeURIComponent(nextSeason)}`)}
                className="w-8 h-8 flex items-center justify-center border border-border-strong text-text-faint hover:text-brand hover:border-brand transition shrink-0"
                title={`Next: ${nextSeason}`}
              >
                <i className="fas fa-chevron-right text-xs"></i>
              </button>
            </div>
            <div className="flex flex-wrap gap-x-6 gap-y-3 mt-5">
              <StatFigure label="Total" value={animeData.length} />
            </div>
          </div>
          {isAdmin && (
            <div className="shrink-0">
              <SeasonBulkActions anime={animeData} onDone={() => setReloadKey((k) => k + 1)} />
            </div>
          )}
        </div>
      </Slip>
      <CatalogueSeasonGrid anime={animeData} />
    </div>
  );
}

// With a list, the viewer's own season; without one, the catalogue's.
export default function SeasonalDetail() {
  const { ownData } = useViewScope();
  // Both branches head the page with the season id, which the URL names
  // before anything loads; the browser tab shows it too.
  const { seasonal_id } = useParams();
  usePageTitle(decodeURIComponent(seasonal_id));
  return ownData ? <SeasonalDetailWithList /> : <SeasonalDetailCatalogue />;
}
