// Frontend: page component file for Game.
//
// Shaped after Comic.jsx — the same two-column layout, the same optimistic
// PATCH helper — with one difference the play axis forces: a game has no
// episode/issue counter, so the tracker card carries no stepper and
// GameProgress renders playtime and achievements instead.
import { useState, useEffect, useMemo } from "react";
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
import { getCoverUrl, FALLBACK_SVG, getDisplayName } from "../../utils/media";
import InfoCard from "../../components/info/InfoCard";
import TimeToBeatCard from "../../components/info/TimeToBeatCard";
import { hours, progressEstimate } from "../../lib/gameHours";
import { creditLabel, creditValue } from "../../components/info/PersonLinks";
import { publisherLabel, publisherValue, studioValue } from "../../components/info/StudioLinks";
import NamingCard from "../../components/info/NamingCard";
import SourcesCard from "../../components/info/SourcesCard";
import MyCopiesEditor, { sortedByPosition } from "../../components/tracker/MyCopiesEditor";
import MyTrackerCard from "../../components/tracker/MyTrackerCard";
import GameCompletionBlock from "../../components/tracker/GameCompletionBlock";
import ChoiceGraphCard from "../../components/game-choices/ChoiceGraphCard";
import CastSection from "../../components/info/CastSection";
import { useCasting } from "../../hooks/useCasting";
import { NotesProvider } from "../notes/NotesContext";
import { NotesBlocks, NotesGroup } from "../notes/NotesTemplate";
import MediaLoadingState from "../../components/layout/MediaLoadingState";
import DetailContents, { TocSection } from "../../components/layout/DetailContents";
import PlanPlatformGroupField from "../../components/plan/PlanPlatformGroupField";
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
import { MY_RATINGS, PLAYING_STATUSES } from "../../config/fieldOptions";
import { useCanonicalPath } from "../../hooks/useCanonicalPath";
import { choicesPath, entityPath } from "../../lib/entityPath";
import ContentLabelChips from "../../components/info/ContentLabelChips";
import LazyImage from "../../components/ui/LazyImage";
import { focusStyle } from "../../lib/covers";
import { useViewScope } from "../../hooks/useViewScope";
import { runAutofill } from "../../lib/enrich";

const LIST_OPTIONS = { params: { limit: 2000 } };

const lineageLinkCls =
  "text-text underline decoration-border-strong underline-offset-4 hover:decoration-brand hover:text-brand transition";

/**
 * A score with its denominator: "96 / 100", "8.6 / 10".
 *
 * Metacritic's two figures sit on different scales, so the denominator has to
 * travel with the number - a bare "8.6" beside a bare "96" reads as a
 * catastrophe rather than a good user score. Returns null when there is no
 * score, so the InfoCard shows its em dash for the field instead of a zero.
 */
export function outOf(value, max) {
  if (value == null || value === "") return null;
  const n = Number(value);
  return Number.isFinite(n) ? `${n} / ${max}` : null;
}

// Tristate: null is "never recorded", and the InfoCard renders an em dash for
// it rather than a misleading "No". The renderer for steam_progress_sync,
// which is a boolean lock on Steam writes rather than an answer about play.
// A game with no finish line: one played anytime, or one still receiving
// content (release status Ongoing). Mark completed is not offered on it.
export function hasNoEnd(game) {
  return game?.playing_status === "Play Anytime" || game?.release_status === "Ongoing";
}

export function yesNo(value) {
  if (value == null) return null;
  return value ? "Yes" : "No";
}

/**
 * Playtime against the Main + Extra estimate (progressEstimate), and
 * achievements when the game reports a total.
 *
 * Renders nothing at all when neither figure exists: a game with no recorded
 * playtime would otherwise show "0 h / ? h", which reads as "played none of
 * it" rather than "never measured". The achievements row is likewise gated on
 * the TOTAL, not the earned count — "12 earned" with no denominator says
 * nothing about progress.
 */
export function GameProgress({ game }) {
  const played = hours(game.hours_played);
  const estimate = hours(progressEstimate(game));
  const total = game.achievements_total;
  const earned = game.achievements_earned ?? 0;
  const hasAchievements = total != null && total !== "" && Number(total) > 0;

  if (!played && !estimate && !hasAchievements) return null;

  const pct = hasAchievements ? Math.min(100, Math.round((earned / Number(total)) * 100)) : null;

  return (
    <div className="space-y-3">
      {(played || estimate) && (
        <div className="flex items-baseline justify-between font-mono text-[11px] text-text-faint">
          <span>Playtime</span>
          <span className="text-text normal-case tracking-normal">
            {played || "—"}
            {estimate && <span className="text-text-faint"> / ~{estimate}</span>}
          </span>
        </div>
      )}
      {hasAchievements && (
        <div>
          <div className="flex items-baseline justify-between font-mono text-[11px] text-text-faint mb-1.5">
            <span>Achievements</span>
            <span className="text-text normal-case tracking-normal">
              {earned} / {total}
              <span className="text-text-faint"> · {pct}%</span>
            </span>
          </div>
          <ProgressRule value={pct / 100} />
        </div>
      )}
    </div>
  );
}

function money(amount, currency) {
  if (amount == null || amount === "") return null;
  return `${currency} ${amount}`;
}

/**
 * What a single copy cost, currency first: "USD 9.99".
 *
 * Not `money`: that one is called with a literal currency per price column,
 * while a copy carries its own and may carry none. A price recorded without
 * a currency is still worth showing; a currency with no price is not.
 */
function copyPrice(copy, amountKey = "price_paid", currencyKey = "price_currency") {
  const amount = copy[amountKey];
  if (amount == null || amount === "") return null;
  return [copy[currencyKey], amount].filter(Boolean).join(" ");
}

/** What a copy sold for, read as "sold EUR 7.50"; same rules as copyPrice. */
function copySale(copy) {
  const sale = copyPrice(copy, "sell_price", "sell_currency");
  return sale ? `sold ${sale}` : null;
}

/**
 * The copies a game is owned in, one row per storefront - the viewer's own.
 *
 * A viewer who can track (`canEdit`, useViewScope().ownData) gets an Edit
 * button: it swaps the rows for MyCopiesEditor, whose Save writes the whole
 * list through PUT /api/me/copies and whose Cancel drops the draft; both
 * return to this read view. With no copies the section renders nothing - the
 * rule CastSection follows on the AniManga pages, since an empty "Copies" slip
 * is a title over a blank box - except for a viewer who can edit, who gets it
 * with Edit so a first copy can be added. The Info card's "Copies" figure
 * counts these same rows.
 */
export function GameCopiesSection({ copies, canEdit = false, ownerType, mediaId }) {
  const [editing, setEditing] = useState(false);
  const sorted = sortedByPosition(copies);
  if (sorted.length === 0 && !canEdit) return null;
  const actions =
    canEdit && !editing ? (
      <Button size="sm" onClick={() => setEditing(true)}>
        Edit
      </Button>
    ) : null;
  return (
    <Slip title="Copies" actions={actions}>
      {editing ? (
        <MyCopiesEditor
          ownerType={ownerType}
          mediaId={mediaId}
          copies={copies}
          onClose={() => setEditing(false)}
        />
      ) : sorted.length === 0 ? (
        <p className="text-sm text-text-faint">No copies.</p>
      ) : (
        <div className="space-y-1.5">
          {sorted.map((copy, i) => (
            <div key={copy.system_id || i} className="flex items-center gap-2 flex-wrap">
              {copy.storefront && <Chip className="shrink-0">{copy.storefront}</Chip>}
              {copy.ownership && <Chip className="shrink-0">{copy.ownership}</Chip>}
              {copy.copy_format && <span className="text-sm text-text">{copy.copy_format}</span>}
              {copy.acquisition && (
                <span className="text-xs text-text-faint">{copy.acquisition}</span>
              )}
              {copyPrice(copy) && (
                <span className="text-xs font-mono text-text-faint">{copyPrice(copy)}</span>
              )}
              {copy.acquired_date && (
                <span className="text-xs font-mono text-text-faint">{copy.acquired_date}</span>
              )}
              {copySale(copy) && (
                <span className="text-xs font-mono text-text-faint">{copySale(copy)}</span>
              )}
              {copy.hours_played != null && copy.hours_played !== "" && (
                <span className="text-xs font-mono text-text-faint">{`${copy.hours_played} h`}</span>
              )}
              {copy.remark && <span className="text-xs text-text-faint">{copy.remark}</span>}
            </div>
          ))}
        </div>
      )}
    </Slip>
  );
}

export default function Game() {
  const { publicId } = useParams();
  const navigate = useNavigate();
  const { isAdmin } = useAuth();
  const { showToast } = useToast();

  const [game, setGame] = useState(null);
  const [autofilling, setAutofilling] = useState(false);

  const gameQuery = useMediaItem("game", publicId);
  const castingQuery = useCasting("game", gameQuery.data?.system_id);
  const cast = castingQuery.data?.cast || [];
  useCanonicalPath("game", gameQuery.data);
  // Everything past the lookup still speaks UUIDs; only the URL segment
  // changed. Resolved from the fetched row so the two can never disagree.
  const system_id = gameQuery.data?.system_id;
  const { ownData } = useViewScope();
  const franchiseQuery = useMediaList("franchise", LIST_OPTIONS);
  const seriesQuery = useMediaList("series", LIST_OPTIONS);
  const { setMediaItem, fetchMediaItem, invalidateMedia } = useMediaCacheUpdate("game", publicId);

  useEffect(() => {
    if (gameQuery.data) setGame(gameQuery.data);
  }, [gameQuery.data]);

  const franchises = franchiseQuery.data || [];
  const seriesList = seriesQuery.data || [];
  const franchise = useMemo(
    () =>
      game?.franchise_id ? franchises.find((f) => f.system_id === game.franchise_id) || null : null,
    [franchises, game?.franchise_id]
  );
  const series = useMemo(
    () => (game?.series_id ? seriesList.find((s) => s.system_id === game.series_id) || null : null),
    [game?.series_id, seriesList]
  );

  const loading = gameQuery.isLoading || franchiseQuery.isLoading || seriesQuery.isLoading;
  const error =
    gameQuery.error?.message || franchiseQuery.error?.message || seriesQuery.error?.message || null;

  // The viewer's own values (status, rating, progress, plan flags) go through /api/me;
  // saveRelease is the toolbar's release step, the work's half through the
  // catalogue PATCH. performPatch below is that PATCH, for the completion axes.
  const { saveOwn, saveRelease } = useOwnTrackerSave("game", {
    entry: game,
    setEntry: setGame,
    setMediaItem,
    fetchMediaItem,
  });

  async function performPatch(payload, msg) {
    if (!isAdmin) return;
    setGame((prev) => ({ ...prev, ...payload }));
    try {
      const res = await fetch(endpoints.resource("game").patch(system_id), {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
        credentials: "include",
      });
      if (!res.ok) throw new Error("Sync failed");
      showToast("success", msg || "Saved");
      const updated = await res.json();
      setGame(updated);
      setMediaItem(updated);
    } catch {
      showToast("error", "Update failed");
      fetchMediaItem();
    }
  }

  async function handleAutofill() {
    setAutofilling(true);
    try {
      const result = await runAutofill("game", system_id);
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
  const titleMain = game ? getDisplayName(game, "game") : null;
  usePageTitle(loading || error ? null : titleMain);

  if (loading) {
    return <MediaLoadingState isLoading loadingText="Loading details..." />;
  }

  if (error || !game) {
    return <MediaLoadingState error={error || "Game not found"} errorTitle="Error Loading Game" />;
  }

  const titleSub = game.game_name_en && game.game_name_en !== titleMain ? game.game_name_en : null;

  const imageUrl = getCoverUrl(game.cover_image_file);
  const franchiseName = franchise ? getDisplayName(franchise, "franchise") : null;

  // The cover rule shows playtime, per the design: how far in you are is the
  // one number worth reading off the poster, against Main + Extra.
  const estimate = progressEstimate(game);
  const coverProgress =
    game.hours_played != null && estimate
      ? Math.min(1, Number(game.hours_played) / estimate)
      : 0;


  return (
    // One provider around the whole page, because the notes are rendered in
    // two places: 待辦 Todo inside the Progress slip below, and everything
    // else at the bottom. Two NotesTemplates would be two fetches of the same two
    // endpoints, two loading states and two error banners for one page.
    <NotesProvider
      key={game.system_id}
      ownerType="game"
      ownerId={game.system_id}
      series={series}
      franchise={franchise}
      // Sections marked Not needed on the Modify page are left out for
      // everyone, and a card left with none goes with them.
      hiddenSections={Object.keys(game.note_section_marks || {})}
    >
      <DetailContents>
        <div className="mb-8 flex items-center justify-between gap-3">
          <nav
            className="font-mono text-[11px] text-text-faint min-w-0 flex items-center gap-3"
            aria-label="Breadcrumb"
          >
            <Link to="/library/game" className="hover:text-brand transition">
              Game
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
            <NeedsWorkBadge ownerType="game" ownerId={system_id} />
            <ReportProblemButton
              targetType="game"
              targetId={system_id}
              targetLabel={titleMain}
            />
          </div>
        </div>

        {isAdmin && (
          <AdminActions
            start={
              <>
                <Button onClick={() => navigate(`/modify?id=${system_id}&type=game`)}>
                  Edit
                </Button>
                <Button onClick={handleAutofill} disabled={autofilling}>
                  {autofilling ? "Autofilling…" : "Autofill & update"}
                </Button>
              </>
            }
            end={
              <>
                <MarkReleaseButton type="game" entry={game} title={titleMain} canTrack={ownData} onPatch={saveRelease} />
                {!hasNoEnd(game) && <MarkCompletedButton
                  type="game"
                  entry={game}
                  onClick={async () => {
                    if (!isAdmin) return;
                    try {
                      const res = await fetch(endpoints.resource("game").complete(system_id), {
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
                />}
              </>
            }
          />
        )}

        <div className="grid grid-cols-1 lg:grid-cols-4 gap-8">
          {/* ========== LEFT COLUMN ========== */}
          <div className="lg:col-span-1 space-y-6">
            <div className="flex border border-border bg-surface">
              <div className="relative flex-1 min-w-0">
                <RatingStamp
                  rating={game.my_rating}
                  size="md"
                  tilt
                  className="absolute top-2 right-2 z-10"
                />
                <div className="w-full aspect-[2/3] bg-surface-2 overflow-hidden">
                  <LazyImage
                    src={imageUrl}
                    alt="Cover"
                    className="w-full h-full object-cover"
                    style={focusStyle(game.cover_image_focus)}
                    onError={(e) => {
                      e.target.src = FALLBACK_SVG;
                    }}
                  />
                </div>
                <ProgressRule value={coverProgress} />
                <div className="flex justify-between px-2 py-1.5 font-mono text-[10px] text-text-faint">
                  <span>Played</span>
                  <span className="text-text">
                    {game.hours_played != null ? `${game.hours_played} h` : "—"}
                    {estimate ? ` / ~${estimate} h` : ""}
                  </span>
                </div>
              </div>
            </div>

            <SourcesCard
              sources={game.sources}
              coverUrl={imageUrl}
              mediaType="game"
              igdbLink={game.igdb_link}
              steamLink={game.steam_link}
              gameExclusive={game.exclusive_platform}
            />
          </div>

          {/* ========== RIGHT COLUMN ========== */}
          <div className="lg:col-span-3 space-y-10">
            {/* No eyebrow above the title: what it repeated is on the Information
                card, and the breadcrumb names the type. */}
            <header>
              <div className="flex items-baseline gap-4 flex-wrap mb-2">
                <h1 className="font-display text-5xl sm:text-6xl font-semibold text-text leading-[0.95]">
                  {titleMain}
                </h1>
              </div>
              {titleSub && <h2 className="text-lg text-text-muted font-normal mb-4">{titleSub}</h2>}

              {/* What restricts this entry, if anything. Its franchise's own
                  labels are shown on the franchise, where they can be
                  changed. */}
              <ContentLabelChips labels={game.content_labels} className="mb-6" />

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

            {/* Where this entry sits in the orders the viewer follows. */}
            <TocSection id="orders" label="Orders">
              <FollowedOrderPanel entryId={game.system_id} />
            </TocSection>

            {/* My Tracker — no stepper: a game has no unit to count off, so the
              playtime and achievement figures live in GameProgress below. */}
            <TocSection id="tracker" label="My tracker">
              <MyTrackerCard
                watchingStatus={game.playing_status || "Might Play"}
                statusOptions={PLAYING_STATUSES}
                statusLabel="Playing Status"
                myRating={game.my_rating}
                ratingOptions={MY_RATINGS}
                canTrack={ownData}
                pinged={game.is_pinged}
                onPingedChange={(v) =>
                  saveOwn({ is_pinged: v }, v ? "Pinned to the dashboard" : "Unpinned")
                }
                onStatusChange={(v) => saveOwn({ playing_status: v }, "Status updated")}
                onRatingChange={(v) => saveOwn({ my_rating: v || null }, "Rating saved")}
                watchNext={game.play_next}
                watchNextGroup={
                  <PlanPlatformGroupField
                    mediaType="game"
                    entryId={game.system_id}
                    queued={game.play_next}
                  />
                }
                watchNextLabel="Play Next"
                onWatchNextChange={(v) =>
                  saveOwn({ play_next: v }, v ? "Added to Play Next" : "Removed from Play Next")
                }
                toRewatch={game.to_replay}
                rewatchLabel="To Replay"
                onToRewatchChange={(v) =>
                  saveOwn({ to_replay: v }, v ? "Marked to replay" : "Removed from replay")
                }
              />
            </TocSection>

            {/* How deep the finish went, and the three axes beside it. Next to
              the tracker rather than in Information: these are answers about a
              playthrough, not facts about the game. */}
            <TocSection id="completion" label="Completion">
              <GameCompletionBlock
                game={game}
                isAdmin={isAdmin}
                onChange={(patch) => performPatch(patch, "Completion updated")}
              />
            </TocSection>

            {/* Progress and 待辦 Todo in one card. How far in I am and what I
              still mean to do are the same question asked twice, and they
              were two cards a page apart - so the backlog was read after
              every other note rather than beside the playtime it belongs to.
              GameProgress renders nothing when there is no playtime and no
              achievement total, which leaves the card holding the todo lists
              alone; that is fine, and better than an empty Progress card. */}
            <TocSection id="progress" label="進度/待辦">
              <Slip title="進度/待辦 Progress and Todo">
                <div className="space-y-4">
                  <GameProgress game={game} />
                  <NotesGroup groupKey="todo" />
                </div>
              </Slip>
            </TocSection>

            {/* The choice graph: a shared map of the options and where they
              lead, with the viewer's saves (from 待辦 above) pinned to its
              points. Its own card, inside the NotesProvider so the saves are
              there to read. */}
            <TocSection id="choices" label="分歧">
              <ChoiceGraphCard
                gameId={game.system_id}
                title={titleMain}
                pagePath={choicesPath("game", game)}
              />
            </TocSection>

            <div className="space-y-6">
              <TocSection id="naming" label="Naming">
                <NamingCard type="game" item={game} />
              </TocSection>
              <TocSection id="information" label="Information">
                <InfoCard
                  title="Information"
                  fields={[
                    [
                      { label: "Type", value: game.game_type },
                      { label: "Main / Remake", value: game.is_main },
                      // Shown only for a DLC or expansion that names one.
                      ...(game.base_game
                        ? [
                            {
                              label: "Base Game",
                              value: (
                                <Link
                                  to={entityPath("game", game.base_game)}
                                  className="text-brand hover:underline"
                                >
                                  {game.base_game.display_name}
                                </Link>
                              ),
                            },
                          ]
                        : []),
                    ],
                    [
                      { label: "Platform", value: game.game_platform },
                      { label: "Mode", value: game.game_mode },
                      { label: "Combat Mode", value: game.combat_mode },
                    ],
                  ]}
                />
              </TocSection>
              <TocSection id="genres" label="Genres">
                <InfoCard
                  title="Genres"
                  fields={[
                    { label: "Genre", value: game.game_genre },
                    { label: "Theme", value: game.game_theme },
                    { label: "Label", value: game.label },
                  ]}
                />
              </TocSection>
              <TocSection id="production-release" label="Production & Release">
                <InfoCard
                  title="Production & Release"
                  fields={[
                    [
                      { label: "Developer", value: studioValue(game) },
                      {
                        label: publisherLabel(game, "發行商"),
                        value: publisherValue(game),
                      },
                    ],
                    [
                      {
                        label: creditLabel(game, "director", "Director"),
                        value: creditValue(game, "director", game.director),
                      },
                      {
                        label: creditLabel(game, "composer", "Composer"),
                        value: creditValue(game, "composer", game.composer),
                      },
                    ],
                    [
                      { label: "Release Status", value: game.release_status },
                      { label: "Release Date", value: game.release_date },
                      { label: "Current Patch", value: game.current_patch },
                    ],
                  ]}
                />
              </TocSection>
              <TocSection id="reception" label="Reception">
                <InfoCard
                  title="Reception"
                  fields={[
                    [
                      // Metacritic's public verdict, not mine - my_rating is the
                      // stamp on the cover.
                      {
                        label: "Metacritic",
                        value: outOf(game.metacritic_score, 100),
                      },
                      {
                        label: "Metacritic User",
                        value: outOf(game.metacritic_user_score, 10),
                      },
                    ],
                  ]}
                />
              </TocSection>
              <TocSection id="time-to-beat" label="Time to Beat">
                <TimeToBeatCard entry={game} />
              </TocSection>
              <TocSection id="prices" label="Prices">
                <InfoCard
                  title="Prices"
                  fields={[
                    [
                      {
                        label: "MSRP (US)",
                        value: money(game.price_original_us, "USD"),
                      },
                      {
                        label: "MSRP (JP)",
                        value: money(game.price_original_jp, "JPY"),
                      },
                      {
                        label: "MSRP (TW)",
                        value: money(game.price_original_tw, "TWD"),
                      },
                    ],
                  ]}
                />
              </TocSection>
              <TocSection id="library" label="Library">
                <InfoCard
                  title="Library"
                  fields={[
                    [
                      // Derived from the copy rows server-side, never stored.
                      { label: "Ownership", value: game.ownership },
                      {
                        label: "Copies",
                        value: game.copies?.length ? String(game.copies.length) : null,
                      },
                    ],
                    // Playing status and the four completion axes are NOT here:
                    // they are editable in My tracker and the Completion block
                    // above. This one is a fact about the source - whether Steam
                    // may write this entry's progress - so it sits with the copies.
                    // Shown only when set.
                    ...(game.steam_progress_sync != null
                      ? [{ label: "Steam Progress Sync", value: yesNo(game.steam_progress_sync) }]
                      : []),
                  ]}
                />
              </TocSection>
            </div>

            <TocSection id="copies" label="Copies">
              <GameCopiesSection
                copies={game.copies}
                canEdit={ownData}
                ownerType="game"
                mediaId={game.system_id}
              />
            </TocSection>

            <NotesBlocks
              // Rendered in the Progress slip at the top instead.
              hideGroups={["todo"]}
              // The cast is not a note, so it sits just above the 圖鑑 card
              // beside the 角色 notes it is read with - a sibling of the
              // card, not a section inside it.
              beforeGroup={{
                compendium: (
                  <TocSection id="cast" label="Cast">
                    <CastSection cast={cast} />
                  </TocSection>
                ),
              }}
            />
          </div>
        </div>
      </DetailContents>
    </NotesProvider>
  );
}
