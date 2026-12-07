import {
  airingStatusColumn,
  franchiseColumn,
  imdbRatingColumn,
  imdbAvgRatingSort,
  imdbRatingSort,
  imdbSeriesRatingSort,
  myRatingColumn,
  myRatingSort,
  planFlagColumn,
  watchButtonColumn,
} from "../../../components/layout/libraryColumns";
import { compareTitles, getDisplayName, getSortName } from "../../../lib/naming";
import { CARTOON_AIRING_TYPES } from "../../../config/fieldOptions";
import {
  airingStatusFilter,
  genreFilters,
  myRatingFilter,
  watchStatusFilter,
} from "../../../lib/libraryFilterDefs";

// The library's title (display order) and title sort (sort order), from
// lib/naming.js.
const getTitle = (x) => getDisplayName(x, "cartoon");
const getSortKey = (x) => getSortName(x, "cartoon");

// ---------------------------------------------------------------------------
// Cartoon library config
// ---------------------------------------------------------------------------
// The library's title order: the Title sort, and the last tie-break of
// My Rating.
const compareTitle = (a, b) => compareTitles(getSortKey(a), getSortKey(b));

const CARTOON_LIBRARY_CONFIG = {
  usesSeries: true,
  navPath: "/cartoon",
  defaultSort: "title",
  searchPlaceholder: "Search cartoons, franchise, series...",

  buildSearchString(item, franchiseDict, seriesDict) {
    const f = franchiseDict[item.franchise_id];
    const s = seriesDict[item.series_id];
    const releaseYear = item.release_date ? String(item.release_date).slice(0, 4) : "";
    return [
      item.cartoon_name_cn, item.cartoon_name_en, item.cartoon_name_alt,
      f?.franchise_name_cn, f?.franchise_name_en, f?.franchise_name_roman,
      s?.series_name_cn,    s?.series_name_en,    s?.series_name_alt,
      releaseYear,
    ].filter(Boolean).join(" ");
  },

  filterDefs: [
    airingStatusFilter(),
    {
      key: "airingType",
      label: "Airing Type",
      type: "set",
      options: CARTOON_AIRING_TYPES,
      match: (item, active) => active.has(item.airing_type),
    },
    watchStatusFilter("cartoon"),
    {
      key: "officialSource",
      label: "Official Source",
      type: "set-dynamic",
      deriveOptions: (data) =>
        [...new Set(data.map((d) => d.source_official).filter(Boolean))].sort(),
      match: (item, active) => active.has(item.source_official),
    },
    // Advanced section (FilterPanel draws it collapsed).
    myRatingFilter({ advanced: true }),
    ...genreFilters(),
  ],

  sortDefs: [
    {
      key: "title",
      label: "Title",
      ascending: true,
      compare: compareTitle,
    },
    {
      key: "release_date",
      label: "Release Date",
      compare: (a, b) => new Date(b.release_date).getTime() - new Date(a.release_date).getTime(),
    },
    myRatingSort({ publicScore: imdbRatingSort, title: compareTitle }),
    imdbSeriesRatingSort,
    imdbAvgRatingSort,
  ],

  tableColumns: [
    franchiseColumn(),
    {
      key: "title_cn",
      header: "Title CN",
      tdClass: "text-xs font-bold text-text",
      render: (item) => getTitle(item),
    },
    {
      key: "title_en",
      header: "Title EN",
      thClass: "hidden md:table-cell",
      tdClass: "text-xs text-text-faint hidden md:table-cell",
      render: (item) => item.cartoon_name_en || "-",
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
      thClass: "hidden md:table-cell",
      tdClass: "text-xs text-center text-text-faint hidden md:table-cell",
      render: (item) => item.season_part || "-",
    },
    airingStatusColumn({ key: "airing", header: "Airing" }),
    {
      key: "ep",
      header: "Ep",
      personal: true,
      thClass: "hidden lg:table-cell",
      tdClass: "text-xs text-center font-mono text-text-muted hidden lg:table-cell",
      render: (item) => `${item.ep_fin ?? 0} / ${item.ep_total ?? "?"}`,
    },
    {
      key: "source",
      header: "Source",
      thClass: "hidden lg:table-cell",
      tdClass: "text-xs text-center text-text-faint hidden lg:table-cell truncate max-w-[8rem]",
      render: (item) => item.source_official || "-",
    },
    myRatingColumn(),
    imdbRatingColumn(),
    imdbRatingColumn({ field: "imdb_series_rating", key: "imdb_show", header: "Show" }),
    watchButtonColumn(),
    planFlagColumn("watch_next", "Watch Next"),
    planFlagColumn("to_rewatch", "To Rewatch"),
  ],
};

export default CARTOON_LIBRARY_CONFIG;
