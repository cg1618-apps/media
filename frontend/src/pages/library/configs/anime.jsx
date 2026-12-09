import {
  airingStatusColumn,
  anilistPopularitySort,
  anilistRatingSort,
  franchiseColumn,
  malRatingColumn,
  malRatingSort,
  myRatingColumn,
  myRatingSort,
  planFlagColumn,
  runtimeSort,
  watchButtonColumn,
} from "../../../components/layout/libraryColumns";
import LazyImage from "../../../components/ui/LazyImage";
import { BAHAMUT_VALUE } from "../../../lib/formatters";
import { sourceIconUrl } from "../../../lib/sourceIcons";
import { animeSeasonYear, releaseScore } from "../../../lib/releaseDate";
import {
  getBahaRow,
  getDisplayName,
  getSortName,
  isBaha,
} from "../../../utils/media";
import {
  airingStatusFilter,
  exclusiveSourceFilter,
  genreFilters,
  myRatingFilter,
  rangeFilter,
  watchStatusFilter,
} from "../../../lib/libraryFilterDefs";
import { compareTitles } from "../../../lib/naming";

// ---------------------------------------------------------------------------
// Release date sort score: the JP date, then the TW one, first-of-period for
// the precision an entry does not carry.
// ---------------------------------------------------------------------------
function getReleaseSortScore(item) {
  return releaseScore(item.release_date_jp || item.release_date_tw);
}

// ---------------------------------------------------------------------------
// Anime library config
// ---------------------------------------------------------------------------
const ANIME_LIBRARY_CONFIG = {
  usesSeries: true,
  navPath: "/anime",
  defaultSort: "title",
  searchPlaceholder: "Search anime, franchise, season, studio...",

  // -- Search ----------------------------------------------------------------
  buildSearchString(item, franchiseDict, seriesDict) {
    const SEASON_MAP = { WIN: "Winter", SPR: "Spring", SUM: "Summer", FAL: "Fall" };
    const f = franchiseDict[item.franchise_id];
    const s = seriesDict[item.series_id];
    const fullSeason = item.release_season
      ? SEASON_MAP[item.release_season.toUpperCase()] ?? ""
      : "";
    // The season names the JP broadcast, so its year is the JP date's season
    // year (a December WIN is next year's).
    const year = animeSeasonYear(item.release_season, item.release_date_jp) || "";
    const seasonYear =
      item.release_season && year ? `${item.release_season}${year}` : "";
    const fullSeasonYear = fullSeason && year ? `${fullSeason}${year}` : "";
    return [
      item.anime_name_cn, item.anime_name_en, item.anime_name_roman,
      item.anime_name_jp,  item.anime_name_alt,
      f?.franchise_name_cn, f?.franchise_name_en, f?.franchise_name_roman,
      f?.franchise_name_jp, f?.franchise_name_alt,
      s?.series_name_cn,    s?.series_name_en,
      item.release_season,  fullSeason,
      item.release_date_jp, item.release_date_tw,
      seasonYear,           fullSeasonYear,
      item.genre_main,      item.genre_sub,      item.studio,
      item.label,
    ]
      .filter(Boolean)
      .join(" ");
  },

  // -- Filters ---------------------------------------------------------------
  filterDefs: [
    {
      key: "airingType",
      label: "Airing Type",
      type: "set",
      options: ["TV", "Movie", "ONA", "OVA", "OAD", "Special"],
      match: (item, active) => active.has(item.airing_type),
    },
    airingStatusFilter(),
    watchStatusFilter("anime"),
    // Advanced section (FilterPanel draws it collapsed).
    {
      key: "remake",
      label: "Remake",
      type: "set",
      advanced: true,
      options: ["Not remake", "Remake"],
      match: (item, active) => active.has(item.is_remake ? "Remake" : "Not remake"),
    },
    exclusiveSourceFilter(),
    // Runtime in minutes: minutes per episode.
    rangeFilter("runtime", "Runtime", (x) => x.runtime_min, { unit: "min" }),
    myRatingFilter({ advanced: true }),
    ...genreFilters(),
  ],

  // -- Sorts -----------------------------------------------------------------
  sortDefs: [
    { key: "title",        label: "Title",        ascending: true, compare: titleCompare },
    { key: "release_date", label: "Release Date",  compare: (a, b) => getReleaseSortScore(b) - getReleaseSortScore(a) },
    myRatingSort({ publicScore: malRatingSort, title: titleCompare }),
    malRatingSort,
    anilistRatingSort,
    anilistPopularitySort,
    runtimeSort("runtime_min"),
  ],

  // -- Table columns ---------------------------------------------------------
  tableColumns: [
    franchiseColumn(),
    {
      key: "title",
      header: "Title",
      render: (item) => {
        const main = getDisplayName(item, "anime");
        const sub  = item.anime_name_en || item.anime_name_roman || "";
        return (
          <>
            <div className="text-xs font-bold text-text leading-tight line-clamp-1">{main}</div>
            {sub && sub !== main && (
              <div className="text-[9px] text-text-faint line-clamp-1">{sub}</div>
            )}
          </>
        );
      },
    },
    {
      key: "type",
      header: "Type",
      thClass: "hidden md:table-cell",
      tdClass: "text-xs text-center font-bold text-text-muted hidden md:table-cell",
      render: (item) => item.airing_type || "-",
    },
    {
      key: "season",
      header: "Season",
      thClass: "hidden lg:table-cell",
      tdClass: "text-xs text-center text-text-faint hidden lg:table-cell",
      render: (item) => item.season_part || "-",
    },
    airingStatusColumn({ hidden: null }),
    {
      key: "ep",
      header: "Ep",
      personal: true,
      thClass: "hidden sm:table-cell",
      tdClass: "text-xs text-center font-mono text-text-muted hidden sm:table-cell",
      render: (item) => {
        const fin   = item.cum_ep_fin   ?? (item.ep_fin   || 0);
        const total = item.cum_ep_total ?? (item.ep_total  != null ? item.ep_total : "?");
        return `${fin} / ${total}`;
      },
    },
    myRatingColumn(),
    malRatingColumn({ hidden: "xl" }),
    {
      key: "studio",
      header: "Studio",
      thClass: "hidden xl:table-cell",
      tdClass: "text-xs text-center text-text-faint hidden xl:table-cell truncate max-w-[8rem]",
      render: (item) => item.studio || "-",
    },
    {
      key: "baha",
      header: "動畫瘋",
      tdClass: "text-center",
      stopPropagation: true,
      render: (item) => {
        if (!isBaha(item)) return "-";
        const bahaRow = getBahaRow(item);
        const logo = (
          <LazyImage
            src={sourceIconUrl(BAHAMUT_VALUE)}
            className={`w-4 h-4 rounded-sm bg-white object-contain inline-block ${bahaRow?.url ? "" : "opacity-50 grayscale"}`}
            alt={BAHAMUT_VALUE}
          />
        );
        return bahaRow?.url ? (
          <a
            href={bahaRow.url}
            target="_blank"
            rel="noreferrer"
            className="hover:scale-110 transition-transform inline-block"
          >
            {logo}
          </a>
        ) : logo;
      },
    },
    watchButtonColumn(),
    planFlagColumn("watch_next", "Watch Next"),
    planFlagColumn("to_rewatch", "To Rewatch"),
  ],
};

// ---------------------------------------------------------------------------
// 3-tier title sort: franchise → series → anime
// ---------------------------------------------------------------------------
function titleCompare(a, b, franchiseDict, seriesDict) {
  const fA = franchiseDict[a.franchise_id];
  const fB = franchiseDict[b.franchise_id];
  const anameA = getSortName(a, "anime");
  const anameB = getSortName(b, "anime");
  const fnA = fA ? getSortName(fA, "franchise") : anameA;
  const fnB = fB ? getSortName(fB, "franchise") : anameB;
  const cmpF = compareTitles(fnA, fnB);
  if (cmpF !== 0) return cmpF;
  const snA = seriesDict[a.series_id] ? getSortName(seriesDict[a.series_id], "series") : "";
  const snB = seriesDict[b.series_id] ? getSortName(seriesDict[b.series_id], "series") : "";
  const cmpS = compareTitles(snA, snB);
  if (cmpS !== 0) return cmpS;
  return compareTitles(anameA, anameB);
}

export default ANIME_LIBRARY_CONFIG;
