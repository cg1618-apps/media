// Canonical dropdown vocabularies for the Add/Modify forms.
//
// These were duplicated as inline literals across every add-tab and modify-tab.
// They live here now because the /defaults page must offer EXACTLY the values
// the Add form's <select> can display — otherwise an admin could save a default
// the form cannot render.

import { WEEKDAYS } from "./weekdays";

export { BOOK_UNIT_KINDS_BY_TYPE } from "../lib/bookUnits";

// The airing types' airing_status: anime, TV show, cartoon and hentai. The
// two film types carry FILM_RELEASE_STATUSES instead.
export const AIRING_STATUSES = [
  "Not Yet Aired",
  "Airing",
  "Finished Airing",
  "Canceled",
];

// movies.release_status and anime_movies.release_status (/api/constants
// `film_release_status`). A film is released once, so it has no Airing. The
// release_status key is shared with games, whose vocabulary is
// GAME_RELEASE_STATUSES below.
export const FILM_RELEASE_STATUSES = ["Not Released", "Released", "Canceled"];

// anime_movies.release_type. An ONA has one release date, held in both
// release_date_jp and release_date_tw. Other is a film MAL types as anything
// but Movie or ONA.
export const ANIME_MOVIE_RELEASE_TYPES = ["Cinema", "ONA", "Other"];
export const ANIME_MOVIE_ONA = "ONA";

// The two film types: they carry release_status where the other watching
// types carry airing_status, and Watch When Released where those carry
// Watch When Airs.
export const FILM_TYPES = new Set(["movie", "anime-movie"]);

export const isFilmType = (type) => FILM_TYPES.has(type);

// The whole watching vocabulary, as /api/constants serves it. No one type
// offers all of it: a film offers Watch When Released and the airing types
// Watch When Airs - see watchingStatusesFor().
export const WATCHING_STATUSES = [
  "Might Watch",
  "Plan to Watch",
  "Watch When Airs",
  "Watch When Released",
  "Active Watching",
  "Passive Watching",
  "Paused",
  "Completed",
  "Completed (解說)",
  "Temp Dropped",
  "Dropped",
  "Won't Watch",
];

export const READING_STATUSES = [
  "Might Read",
  "Plan to Read",
  "Active Reading",
  "Passive Reading",
  "Paused",
  "Completed",
  "Completed (解說)",
  "Temp Dropped",
  "Dropped",
  "Won't Read",
];

export const PLAYING_STATUSES = [
  "Might Play",
  "Plan to Play",
  "Play When Released",
  "Active Playing",
  "Passive Playing",
  "Play Anytime",
  "Paused",
  "Completed",
  "Temp Dropped",
  "Dropped",
  "Won't Play",
];

// The game vocabularies. GET /api/constants serves all eight, so these are
// the pre-fetch fallback like every list above - see CONSTANTS_FALLBACK.
export const GAME_TYPES = ["Base Game", "DLC", "Expansion", "Bundle"];

// Game and h-game's is_main (GAME_IS_MAIN in app/utils/constants.py). Their own
// vocabulary, not the shared IS_MAIN below, and a plain label: nothing ties it
// to the Remake / Remaster relation kinds.
export const GAME_IS_MAIN = ["Main", "Remake", "Remaster"];

// The platform families a game may be exclusive to (EXCLUSIVE_PLATFORMS in
// app/utils/game_vocabulary.py), in picker order - the main-platform order.
export const GAME_EXCLUSIVE_PLATFORMS = ["PC", "PlayStation", "Xbox", "Nintendo", "Mobile"];

export const COMPLETION_LEVELS = [
  "Main Story",
  "Main + Extras",
  "Post-game",
  "Completionist",
];

export const GAME_RELEASE_STATUSES = [
  "Unreleased",
  "Early Access",
  "Released",
  "Ongoing",
  "Discontinued",
  "Cancelled",
];

export const GAME_STOREFRONTS = [
  "Steam",
  "Nintendo eShop",
  "PlayStation Store",
  "Xbox Store",
  "GOG",
  "Epic Games Store",
  "Physical Store",
  "Other",
];

// Whether I have the game, not how I got it: a copy claimed for nothing is
// Owned, with "Free" as its acquisition.
export const GAME_OWNERSHIP_KINDS = [
  "Owned",
  "Wishlist",
  "Subscription",
  "Not Owned",
];

// "Key Card" is a boxed copy holding only a download code.
export const GAME_COPY_FORMATS = ["Digital", "Physical", "Key Card"];

export const GAME_ACQUISITION_KINDS = [
  "Bought",
  "Gifted",
  "Free",
  "Bundled",
  "Subscription",
];

// The currencies a copy's price_paid and sell_price are recorded in
// (PRICE_CURRENCIES in app/utils/constants.py); the three the price columns
// already use lead it.
export const PRICE_CURRENCIES = ["USD", "JPY", "TWD", "EUR", "GBP", "KRW", "CNY"];

// The currencies the Control Center's exchange-rate table converts between:
// the three the game list prices are recorded in. FX_CURRENCIES in
// app/schemas/system.py, which refuses a rate for any other. A copy bought in
// another PRICE_CURRENCIES code keeps its own subtotal on /statistics and is
// left out of the converted totals, as a currency with no rate always is.
export const FX_CURRENCIES = ["USD", "TWD", "JPY"];

export const IS_MAIN = ["本傳", "外傳", "前傳", "後傳", "總集篇", "其他"];

export const MY_RATINGS = ["S", "A+", "A", "B", "C", "D", "E", "F"];

// A character's role in a cast (CHARACTER_ROLES in app/utils/constants.py,
// /api/constants key "character_role"), in rank order. The same vocabulary
// serves a casting's role and a character's own role; the two are
// independent and neither is derived from the other.
export const CHARACTER_ROLES = ["Main", "Core", "Important Supporting", "Supporting", "Other"];

/**
 * Where a cast row with this role sorts: CHARACTER_ROLES order, then a row
 * with no role or an unknown one.
 */
export function castRoleRank(role) {
  const i = CHARACTER_ROLES.indexOf(role);
  return i === -1 ? CHARACTER_ROLES.length : i;
}

// A character's gender (GENDERS in app/utils/constants.py, /api/constants
// key "gender"). Unset is null, not a sixth value.
export const GENDERS = ["男", "女", "中性/無性", "雙性混和", "其他"];

// A person's gender, seiyuu included (PERSON_GENDERS, key "person_gender"):
// 男 or 女, unset null. Studios and publishers have none.
export const PERSON_GENDERS = ["男", "女"];

// The content rating of a person, studio or publisher, and of each picture in
// a person's works gallery (/api/constants key "content_rating"). `normal` is
// the default and shows in every mode, safe included; `borderline` shows from
// the borderline mode up and `unrestricted` only in unrestricted. The server
// withholds a row rated above the active mode, so the SPA never filters by
// rank itself - contentRatingsVisibleIn only narrows what a filter offers.
export const CONTENT_RATING_NORMAL = "normal";
export const CONTENT_RATINGS = ["normal", "borderline", "unrestricted"];
export const CONTENT_RATING_LABELS = {
  normal: "Normal",
  borderline: "Borderline (15+)",
  unrestricted: "Unrestricted (18+)",
};

/** The display label of a content rating; an unknown value reads as itself. */
export function contentRatingLabel(value) {
  return CONTENT_RATING_LABELS[value ?? CONTENT_RATING_NORMAL] ?? value;
}

/**
 * The content ratings a session in `modeKey` can be served, in
 * CONTENT_RATINGS order: every rating up to the mode's own, where safe and
 * normal reach only `normal`. An unknown or missing mode reaches only
 * `normal` - the narrow direction.
 */
export function contentRatingsVisibleIn(modeKey) {
  const reach = { borderline: 2, unrestricted: 3 }[modeKey] ?? 1;
  return CONTENT_RATINGS.slice(0, reach);
}

// The gender a character starts with when the cast editor mints it for an
// entry of this media type. A type not listed leaves it unset. Only that
// create path reads this - the Add page's character form starts unset.
export const NEW_CAST_CHARACTER_GENDER = {
  "h-comic": "女",
  hentai: "女",
};

export const ANIME_AIRING_TYPES = [
  "TV",
  "Movie",
  "ONA",
  "OVA",
  "OAD",
  "Special",
  "Other",
];

export const CARTOON_AIRING_TYPES = ["TV", "Movie", "Special"];

export const TV_SHOW_AIRING_TYPES = ["TV", "Special"];

export const MOVIE_TYPES = ["Reality", "Animation"];

export const TV_REGIONS = ["歐美劇", "韓劇", "日劇", "陸劇", "台劇", "動畫"];

export const MANGA_REGIONS = ["日漫", "韓漫", "國漫", "台漫", "其他"];

// Named in Chinese; app/utils/constants.py is the authority.
export const BOOK_REGIONS = ["歐美", "日本", "中國", "韓國", "台灣"];

export const BOOK_TYPES = ["小說", "輕小說", "網路小說", "短篇集", "指南/設定集", "其他"];

export const COMIC_TYPES = ["Ongoing", "Limited", "One-Shot", "Annual"];

// Comic's. Manga shares book's list below.
export const MANGA_SERIALIZATION_STATUSES = ["連載中", "停更", "腰斬", "完結"];

// H-comic's: comic's with 未出, which MAL's "Not yet published" maps to.
export const H_COMIC_SERIALIZATION_STATUSES = ["未出", ...MANGA_SERIALIZATION_STATUSES];

// Book's and manga's, in the order a run moves through them - the order the
// forms and the library filters list them in.
export const BOOK_SERIALIZATION_STATUSES = [
  "未出",
  "連載中",
  "連載中 (不穩定)",
  "連載中 (有生之年)",
  "停更",
  "可能更多",
  "完結",
  "腰斬",
];

// Progress display uses {value, label} pairs — the stored value is a short code.
// This is the FULL vocabulary, and it is only for the Form Defaults page,
// which picks the default for books of every type at once and so cannot be
// narrowed to one entry. A per-entry <select> must use
// progressDisplayOptions(book) from lib/bookUnits.js instead, which offers
// only what that book's type and unit rows can actually render.
export const PROGRESS_DISPLAY_OPTIONS = [
  { value: "", label: "— Default (derived from type) —" },
  { value: "vol_original", label: "VOL JP/KR (Original Volumes)" },
  { value: "vol_tw", label: "VOL TW (Taiwan Volumes)" },
  { value: "ch", label: "CH (Chapters)" },
  { value: "arc", label: "ARC (Arcs)" },
  { value: "arc_ch", label: "ARC + CH (Arc and chapter)" },
];

// A <select> must still show whatever is stored, even when the current option
// list does not offer it — a value left behind by a type change, a Pull, or a
// vocabulary that has since narrowed. This appends it back as a labelled,
// selectable entry so the admin sees what the row actually holds instead of
// the select silently reverting to the default option. Note that such a value
// no longer *renders* as progress: effectiveProgressDisplay() falls back to
// the derived mode when the type cannot support the stored one.
export function withLegacyProgressDisplay(options, currentValue) {
  if (!currentValue || options.some((o) => o.value === currentValue)) {
    return options;
  }
  return [...options, { value: currentValue, label: `${currentValue} (legacy)` }];
}

// A select must still show a stored value its list does not offer - restored
// by a Pull, or older data - or it would silently read as blank. The server
// lets a save keep such a value and refuses only a change to one
// (app/services/domain/fixed_choices.py), so the Modify form shows it as an
// extra option, marked. Null when the value is blank or on the list.
// `options` holds strings, numbers or {value, label} pairs.
export function offListOption(options, value) {
  if (value === null || value === undefined || value === "") return null;
  const offered = options.some(
    (o) => String(o !== null && typeof o === "object" ? o.value : o) === String(value),
  );
  if (offered) return null;
  return { value, label: `${value} (not on its list)` };
}

export const RELEASE_SEASONS = ["WIN", "SPR", "SUM", "FAL"];

export const RELEASE_MONTHS = [
  "JAN",
  "FEB",
  "MAR",
  "APR",
  "MAY",
  "JUN",
  "JUL",
  "AUG",
  "SEP",
  "OCT",
  "NOV",
  "DEC",
];

export const FRANCHISE_TYPES = [
  "Anime",
  "Manga",
  "Anime Movie",
  "TV",
  "Movie",
  "Cartoon",
  "Comic",
  "Book",
  "Game",
  // Only the gated types' franchises. /api/constants omits each for a
  // session that cannot see its type; pickers filter the fallback through
  // visibleFranchiseTypes (lib/gatedTypes.js) for the first paint too.
  "H-Comic",
  "H-Game",
  "Hentai",
];

// The AniManga group: the franchise types an aggregate view - the statistics,
// the favourite AniManga franchises grid - counts as one. Not a franchise
// type itself; a franchise is typed Anime, Manga or both. Only the frontend
// aggregates over it, so the backend has no copy.
export const ANIMANGA_FRANCHISE_TYPES = ["Anime", "Manga"];

export const FRANCHISE_EXPECTATIONS = ["Highest", "High", "Medium", "Low"];

export const SEASON_NUMS = Array.from({ length: 10 }, (_, i) => String(i + 1));

export const PART_NUMS = Array.from({ length: 7 }, (_, i) => String(i + 1));

// Yes/No selects that store the STRING "true"/"false" (never a real boolean),
// with "" meaning "unset".
export const TRISTATE = ["true", "false"];

// The game completion axes - all_endings / all_collected, and h-game's
// all_endings / all_cg. Unlike TRISTATE these store the value itself, because
// the column is a vocabulary rather than a boolean. "" is still "unset";
// "Inapplicable" says the game has none of that thing to find, which is an
// answer about the game rather than an absence of one.
// Mirrors GAME_COMPLETION_FLAGS in app/utils/constants.py, served by
// GET /api/constants as `game_completion_flag`.
export const GAME_COMPLETION_FLAGS = ["Yes", "No", "Inapplicable"];

// games.all_achievements: the same answers plus "Fully". Fully is every
// achievement including the hidden ones, Yes every one except them.
// Mirrors GAME_ACHIEVEMENT_FLAGS, served as `game_achievement_flag`.
export const GAME_ACHIEVEMENT_FLAGS = ["Fully", "Yes", "No", "Inapplicable"];

// The hint the forms show under All Achievements.
export const GAME_ACHIEVEMENT_HINT = "Fully: hidden ones too · Yes: all but hidden";

// The h-comic vocabularies (app/utils/constants.py). /api/constants serves
// them only to a session that can see the gated type, so for anyone else
// these fallbacks are simply never overwritten - and never rendered, since
// no h-comic form is offered to that session.
export const H_COMIC_REGIONS = ["JP", "KR"];
export const H_COMIC_ORIGINALITY = ["原版", "同人"];
export const H_COMIC_ANIMATION_STATUSES = ["Not Animated", "Announced", "Animated"];
export const H_COMIC_USEFULNESS = ["非常實用", "實用", "特定情況實用", "不實用"];

// The h-game vocabularies (app/utils/constants.py), served the same way: only
// to a session that can see the gated type. Fixed vocabularies, not system
// options. All but the first two are multi-choice: the entry holds a list over
// the vocabulary, [] for "none of these" and null for "not recorded". The
// "null" and "unknown" options of H 演出形式 and H 演出 art style are answers
// stored as those strings, not the column's null. Dialogue audio and sound
// effect share H_GAME_AUDIO_AVAILABILITY. An h-game's usefulness is
// H_COMIC_USEFULNESS.
export const H_GAME_PLAYSTYLES = ["ADV", "VN", "RPG", "SLG", "ACT", "Other"];
export const H_GAME_LANGUAGE_AVAILABILITY = ["官方中文", "非官方中文", "中文補丁", "無中文"];
export const H_GAME_AUDIO_AVAILABILITY = ["一般對話", "H場景"];
export const H_GAME_H_PRESENTATIONS = ["靜態", "動態", "間接互動", "直接互動", "null", "unknown"];
export const H_GAME_ART_STYLES = [
  "2D",
  "2.5D",
  "3D",
  "Pixel",
  "Live2D",
  "Live-action-like",
  "Live-action",
];
export const H_GAME_H_ART_STYLES = [
  "2D",
  "Live2D",
  "2.5D",
  "3D模型",
  "Pixel",
  "Live-action-like",
  "Live-action",
  "null",
  "unknown",
];
export const H_GAME_PLATFORMS = ["Steam", "DLsite", "Nintendo", "Other"];

// The hentai vocabulary of its own (HENTAI_SOURCE_MATERIALS). A hentai also
// reads H_COMIC_ORIGINALITY and H_COMIC_USEFULNESS above, served for it as
// for h-comic, and anime's AIRING_STATUSES. Gated the same way.
export const HENTAI_SOURCE_MATERIALS = ["Original", "Manga", "Novel", "Game"];

export const MUSIC_STATUSES = ["Need", "Pending", "No Full Version", "Done"];
// The status of a whole song list (an anime's OPs, EDs, insert songs or OST).
export const MUSIC_TYPE_STATUSES = [
  "All Done",
  "Done",
  "Need",
  "Pending",
  "No Full Version",
  "Not Done",
];

// The person_role vocabulary a credit can imply. Derived in Python from
// CREDIT_ROLES (app/utils/credit_roles.py) and served by GET /api/constants -
// this array is the pre-fetch fallback, NOT a second source of truth. It used
// to be a hand-written literal inside OptionsAddTab.jsx with nothing enforcing
// the match, which is the exact two-copies pattern the options redesign exists
// to delete.
//
// Moving it here did not stop it drifting: it sat holding the PRE-COLLAPSE
// keys (manga_author, novel_author, novel_illustrator, comic_writer,
// comic_artist) long after the 2026-09-04 collapse replaced them with author
// and illustrator, because the live API masks a wrong fallback. It is now
// pinned by test_person_role_fallback_matches_python in
// tests/unit/test_credit_roles.py.
export const PERSON_ROLES = [
  "director",
  "producer",
  "composer",
  "author",
  "illustrator",
  "club",
  "seiyuu",
  "cosplayer",
];

// Hyphenated media type keys (MEDIA_TABLES in app/utils/media_resolver.py),
// used by the Options form's scope picker. NOT person-role scopes, which are
// the coarser anime / non_anime split.
export const MEDIA_TYPES = [
  "anime",
  "anime-movie",
  "movie",
  "tv-show",
  "cartoon",
  "manga",
  "book",
  "comic",
  "game",
  // Gated: omitted by /api/constants for a session that cannot see them, and
  // filtered through visibleMediaTypes by ScopePicker, the one component
  // that renders this list, so the first paint does not name them either.
  "h-comic",
  "h-game",
  "hentai",
];

// Tier 2 CATEGORY NAMES (OPTION_CATEGORIES in app/utils/credit_roles.py), not
// their values. The Options form needs these because the categories present
// in the stored options cannot include one that has no values yet - which is
// how every new tag field starts life.
export const OPTION_CATEGORIES = [
  "Genre Main",
  "Genre Sub",
  "Label",
  "Official Source",
  // "Publisher / Distributor TW" and "Comic Publisher" were here until
  // 2026-09-07. Both vocabularies are retired: every publisher and TW
  // distributor is a `publisher` entity credited through the publisher role.
  "Comic Imprint",
  "Comic Continuity",
  "Comic Era",
  "Comic Event",
  "Game Genre",
  "Game Theme",
  "Game Mode",
  "Combat Mode",
  "Game Platform",
  // h-game's genre and theme: gated, separate from game's two.
  "H Game Genre",
  "H Game Theme",
  "H Genre Plot",
  "H Genre Appearance",
  "H Genre Relation",
  // A character's two tag lists (CHARACTER_OPTION_CATEGORIES there).
  "Character Appearance",
  "Character Trait",
  // The H-Comic highlight Label's tags (NOTE_TAG_CATEGORIES there). Gated:
  // withheld by /api/constants from a session that cannot see h-comic.
  "H-Comic Highlight Label",
  // From here on, the common options (COMMON_OPTION_CATEGORIES below).
  // What 彩蛋 Easter Eggs' and 資源 Resources' optional Group suggest.
  "Easter Egg Group",
  "Resource Group",
  // The music note sections' suggestions.
  "Song Type",
  "Song Source",
  // The game guide note sections' field suggestions.
  "Gameplay System Type",
  "Character Group",
  "Collectible Type",
  "Item Type",
  "Consumable Group",
  "Material Type",
  "Gear Type",
  "Weapon Type",
  "Accessory Type",
  "Enemy Tier",
  "Side Quest Type",
  "Geography Group",
  "Guide Resource Group",
  // The names a game's and an h-game's Guides and Notes suggest
  // (GUIDE_CATEGORY in source_fields.py).
  "Guide Source",
  // The 待補充 note's common values (NEEDS_WORK_NOTE_CATEGORY there).
  "Needs Work Note",
  // The common countries of a studio and a publisher (COUNTRY_CATEGORY there).
  "Country",
];

// The subset of OPTION_CATEGORIES the admin pages group under their "Tags"
// sub-tab (TAG_CATEGORIES in app/utils/credit_roles.py). Navigation only -
// both sub-tabs are the same form over the same system_option rows.
export const TAG_CATEGORIES = [
  "Genre Main",
  "Genre Sub",
  "Label",
  "Game Genre",
  "Game Theme",
  // Gated: withheld by /api/constants from a session that cannot see h-game.
  "H Game Genre",
  "H Game Theme",
  // Gated: withheld by /api/constants from a session that sees none of
  // h-comic, h-game and hentai.
  "H Genre Plot",
  "H Genre Appearance",
  "H Genre Relation",
  "Character Appearance",
  "Character Trait",
  // Gated: withheld by /api/constants from a session that cannot see h-comic.
  "H-Comic Highlight Label",
];

// The subset of OPTION_CATEGORIES the admin pages group under their "Common
// Options" sub-tab (COMMON_OPTION_CATEGORIES in app/utils/credit_roles.py):
// the suggestion-only vocabularies - 彩蛋's group names, the note sections'
// field suggestions, the music sections' Song Type and Song Source, the names
// Guides and Notes suggest, the 待補充 note's common values, and the common countries of a studio and a publisher. A value in one is added on Add and edited on Modify, and is never
// created from what was typed into the field it suggests for. Navigation
// only, like TAG_CATEGORIES; the order is the server's.
export const COMMON_OPTION_CATEGORIES = [
  "Easter Egg Group",
  "Gameplay System Type",
  "Item Type",
  "Consumable Group",
  "Material Type",
  "Collectible Type",
  "Gear Type",
  "Weapon Type",
  "Accessory Type",
  "Character Group",
  "Enemy Tier",
  "Side Quest Type",
  "Geography Group",
  "Song Type",
  "Song Source",
  "Guide Resource Group",
  "Resource Group",
  "Guide Source",
  "Needs Work Note",
  "Country",
];

// What a request or report is about, and where it stands (REQUEST_KINDS and
// REQUEST_STATUSES in app/utils/constants.py). Their human labels are in
// lib/requests.js.
export const REQUEST_KINDS = [
  "new_entry",
  "data_error",
  "incomplete_data",
  "bug",
  "other",
];

export const REQUEST_STATUSES = ["open", "done", "declined"];

// "Waiting on the release" in each spelling. Every grouping that counts one
// as planned counts both.
export const WAIT_FOR_RELEASE_STATUSES = ["Watch When Airs", "Watch When Released"];

// WATCHING_STATUSES narrowed to what one kind of type offers. Derived, not
// written out: applyConstants refreshes them in place from the full list, so
// /api/constants stays their source too.
export const FILM_WATCHING_STATUSES = [];
export const AIRING_WATCHING_STATUSES = [];

function refreshWatchingLists() {
  const narrow = (target, without) => {
    target.length = 0;
    target.push(...WATCHING_STATUSES.filter((s) => s !== without));
  };
  narrow(FILM_WATCHING_STATUSES, "Watch When Airs");
  narrow(AIRING_WATCHING_STATUSES, "Watch When Released");
}
refreshWatchingLists();

/** The watching statuses a media type offers, in cycle order. */
export function watchingStatusesFor(type) {
  return isFilmType(type) ? FILM_WATCHING_STATUSES : AIRING_WATCHING_STATUSES;
}

// Shape-matched to GET /api/constants. Rendered only until the fetch resolves.
export const CONSTANTS_FALLBACK = {
  watching_status: WATCHING_STATUSES,
  reading_status: READING_STATUSES,
  playing_status: PLAYING_STATUSES,
  airing_status: AIRING_STATUSES,
  film_release_status: FILM_RELEASE_STATUSES,
  anime_movie_release_type: ANIME_MOVIE_RELEASE_TYPES,
  anime_airing_type: ANIME_AIRING_TYPES,
  cartoon_airing_type: CARTOON_AIRING_TYPES,
  tv_show_airing_type: TV_SHOW_AIRING_TYPES,
  franchise_type: FRANCHISE_TYPES,
  franchise_expectation: FRANCHISE_EXPECTATIONS,
  my_rating: MY_RATINGS,
  gender: GENDERS,
  person_gender: PERSON_GENDERS,
  content_rating: CONTENT_RATINGS,
  character_role: CHARACTER_ROLES,
  is_main: IS_MAIN,
  game_is_main: GAME_IS_MAIN,
  movie_type: MOVIE_TYPES,
  tv_region: TV_REGIONS,
  manga_region: MANGA_REGIONS,
  book_region: BOOK_REGIONS,
  book_type: BOOK_TYPES,
  comic_type: COMIC_TYPES,
  game_type: GAME_TYPES,
  completion_level: COMPLETION_LEVELS,
  game_release_status: GAME_RELEASE_STATUSES,
  game_completion_flag: GAME_COMPLETION_FLAGS,
  game_achievement_flag: GAME_ACHIEVEMENT_FLAGS,
  game_storefront: GAME_STOREFRONTS,
  game_ownership: GAME_OWNERSHIP_KINDS,
  game_copy_format: GAME_COPY_FORMATS,
  game_acquisition: GAME_ACQUISITION_KINDS,
  manga_serialization_status: MANGA_SERIALIZATION_STATUSES,
  book_serialization_status: BOOK_SERIALIZATION_STATUSES,
  h_comic_serialization_status: H_COMIC_SERIALIZATION_STATUSES,
  h_comic_region: H_COMIC_REGIONS,
  h_comic_originality: H_COMIC_ORIGINALITY,
  h_comic_animation_status: H_COMIC_ANIMATION_STATUSES,
  h_comic_usefulness: H_COMIC_USEFULNESS,
  h_game_playstyle: H_GAME_PLAYSTYLES,
  h_game_language_availability: H_GAME_LANGUAGE_AVAILABILITY,
  h_game_audio_availability: H_GAME_AUDIO_AVAILABILITY,
  h_game_h_presentation: H_GAME_H_PRESENTATIONS,
  h_game_art_style: H_GAME_ART_STYLES,
  h_game_h_art_style: H_GAME_H_ART_STYLES,
  h_game_platform: H_GAME_PLATFORMS,
  hentai_source_material: HENTAI_SOURCE_MATERIALS,
  day_of_week: WEEKDAYS,
  music_status: MUSIC_STATUSES,
  music_type_status: MUSIC_TYPE_STATUSES,
  person_role: PERSON_ROLES,
  media_type: MEDIA_TYPES,
  option_categories: OPTION_CATEGORIES,
  tag_categories: TAG_CATEGORIES,
  common_option_categories: COMMON_OPTION_CATEGORIES,
  request_kind: REQUEST_KINDS,
  request_status: REQUEST_STATUSES,
};

// Every Add/Modify tab imports the arrays above (e.g. `AIRING_STATUSES`) and
// maps over them directly, so they are the actual values rendered in every
// <select>. useConstants() calls this once, after GET /api/constants
// resolves, to overwrite each array's CONTENTS in place (never reassign the
// binding — every importer holds a reference to the same array object, and
// only an in-place mutation is visible to code that already imported it).
// That makes /api/constants the effective source of truth for every
// consumer without threading the hook through each tab: these arrays are
// the pre-fetch fallback only, exactly as CONSTANTS_FALLBACK documents.
//
// Deliberate trade-off: mutating an array a component already imported
// works ONLY because array identity never changes — React never sees a new
// prop/state value, so this mutation cannot trigger a re-render on its own.
// That is exactly why App.jsx also calls useConstants() once at the root:
// its setState is what forces the one re-render that lets every already-
// mounted <select> read the arrays' new contents. Skip that call and this
// function silently does nothing visible until the next unrelated render.
export function applyConstants(data) {
  if (!data) return;
  for (const [key, target] of Object.entries(CONSTANTS_FALLBACK)) {
    const values = data[key];
    if (!Array.isArray(values) || !Array.isArray(target)) continue;
    target.length = 0;
    target.push(...values);
  }
  refreshWatchingLists();
}
