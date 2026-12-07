// Build request payloads from the entry forms' state.

import {
  H_GAME_ART_STYLES,
  H_GAME_AUDIO_AVAILABILITY,
  H_GAME_H_ART_STYLES,
  H_GAME_H_PRESENTATIONS,
  H_GAME_PLATFORMS,
} from "../config/fieldOptions";
import { exclusiveSourceValue } from "./exclusiveSource";

// The exclusive source rides with the sources in the entry write, so the
// server checks the rule tying them on the state that one write leaves. Left
// out while the form has not loaded it, so an early save cannot clear it.
function exclusiveSourceField(form) {
  const value = exclusiveSourceValue(form);
  return value === undefined ? {} : { exclusive_source: value || null };
}

// Which form fields feed the credits endpoint for each media type, and what
// credit role / tag field key they map to there. Mirrors
// app/utils/credit_roles.py (CREDIT_ROLES, TAG_FIELDS) - keep the two in
// sync if either side's vocabulary changes.
const CREDITS_FIELD_MAP = {
  anime: {
    credits: {
      studio: "studio",
      director: "director",
      producer: "producer",
      music: "composer",
      // The TW distributor is a Publisher row, not a vocabulary value. The
      // form field keeps the legacy name the sheet header uses; only what
      // sits behind it moved. sheet_column_for("anime", "publisher") owns
      // that mapping on the backend.
      distributor_tw: "publisher",
    },
    tags: {
      genre_main: "genre_main",
      genre_sub: "genre_sub",
      label: "label",
      exclusive_source: "exclusive_source",
    },
  },
  "anime-movie": {
    // distributor_tw rides under the same legacy sheet header as anime's and
    // resolves to the same Publisher table; only the scope differs.
    credits: {
      studio: "studio",
      director: "director",
      distributor_tw: "publisher",
    },
    tags: {
      exclusive_source: "exclusive_source",
      genre_main: "genre_main",
      genre_sub: "genre_sub",
      label: "label",
    },
  },
  movie: {
    credits: { director: "director" },
    tags: {
      original_source: "original_source",
      genre_main: "genre_main",
      genre_sub: "genre_sub",
      label: "label",
    },
  },
  "tv-show": {
    credits: {},
    tags: {
      original_source: "original_source",
      genre_main: "genre_main",
      genre_sub: "genre_sub",
      label: "label",
    },
  },
  cartoon: {
    credits: {},
    tags: {
      original_source: "original_source",
      genre_main: "genre_main",
      genre_sub: "genre_sub",
      label: "label",
    },
  },
  manga: {
    credits: {
      author_plot: "author",
      author_draw: "illustrator",
      publisher_tw: "publisher",
    },
    tags: {
      serialization_platform: "serialization_platform",
      genre_main: "genre_main",
      genre_sub: "genre_sub",
      label: "label",
    },
  },
  book: {
    credits: {
      author: "author",
      illustrator: "illustrator",
      publisher_tw: "publisher",
    },
    tags: {
      serialization_platform: "serialization_platform",
      genre_main: "genre_main",
      genre_sub: "genre_sub",
      label: "label",
    },
  },
  comic: {
    // Comic carried both retired vocabularies - `publisher` (Comic Publisher)
    // and `publisher_tw` - and keeps ONE publisher field, the credit. The
    // publisher_tw column was defined and never used (spec Decision C).
    credits: {
      writer: "author",
      artist: "illustrator",
      publisher: "publisher",
    },
    tags: {
      imprint: "comic_imprint",
      continuity: "comic_continuity",
      era: "comic_era",
      events: "comic_event",
      genre_main: "genre_main",
      genre_sub: "genre_sub",
      label: "label",
    },
  },
  // The third credit target: `publisher` resolves to a Publisher row the way
  // `studio` resolves to a Studio one, so both sit under credits, not tags.
  game: {
    credits: {
      studio: "studio",
      publisher: "publisher",
      director: "director",
      composer: "composer",
    },
    tags: {
      game_genre: "game_genre",
      game_theme: "game_theme",
      game_mode: "game_mode",
      combat_mode: "combat_mode",
      game_platform: "game_platform",
      exclusive_platform: "exclusive_platform",
      label: "label",
    },
  },
  // A new type, so every form field is named for its own role or tag key -
  // no legacy sheet header to keep.
  "h-comic": {
    credits: {
      illustrator: "illustrator",
      author: "author",
      club: "club",
    },
    tags: {
      original_source: "original_source",
      h_genre_plot: "h_genre_plot",
      h_genre_appearance: "h_genre_appearance",
      h_genre_relation: "h_genre_relation",
    },
  },
  // Also new: the developer is its one credit; its genre and theme are its
  // own gated vocabularies, and it shares h-comic's three adult genre ones.
  "h-game": {
    credits: {
      studio: "studio",
    },
    tags: {
      h_game_genre: "h_game_genre",
      h_game_theme: "h_game_theme",
      h_genre_plot: "h_genre_plot",
      h_genre_appearance: "h_genre_appearance",
      h_genre_relation: "h_genre_relation",
    },
  },
  // anime's two credits, h-comic's author and its three genre fields, each
  // under its own role or tag key.
  hentai: {
    credits: {
      studio: "studio",
      director: "director",
      author: "author",
    },
    tags: {
      h_genre_plot: "h_genre_plot",
      h_genre_appearance: "h_genre_appearance",
      h_genre_relation: "h_genre_relation",
    },
  },
};

// Form fields that hold an array value directly (comic.events, via its
// checkbox-style multi-select) rather than a comma-joined MultiSelect string.
const ARRAY_FORM_FIELDS = new Set(["events"]);

// Splits a comma-joined MultiSelect value, or passes an already-array value
// (e.g. comic.events) through, into trimmed, non-empty names.
function creditValues(raw) {
  if (Array.isArray(raw)) return raw.map((s) => String(s).trim()).filter(Boolean);
  return (raw || "")
    .split(",")
    .map((s) => s.trim())
    .filter(Boolean);
}

// Builds the PUT /api/credits/{media_type}/{entry_id} body from a form's
// current values.
//
// Only fields the form actually holds state for are included - a field whose
// value is `undefined` is left out of the body entirely, not sent as an empty
// array. The credits endpoint replaces exactly the roles/fields named in the
// body and leaves the rest alone, so this partial-payload shape is what makes
// it safe to call after every save: a field the form never loaded (e.g. an
// in-flight or failed GET /api/credits prefill) is skipped rather than wiped.
// A field the form DID load - even one the user emptied on purpose - is a
// real "" or [] value, not undefined, so it's still sent and still clears.
export function buildCreditsPayload(mediaType, form) {
  const map = CREDITS_FIELD_MAP[mediaType];
  if (!map) return { credits: {}, tags: {} };
  const credits = {};
  for (const [field, role] of Object.entries(map.credits)) {
    if (form[field] === undefined) continue;
    credits[role] = creditValues(form[field]);
  }
  const tags = {};
  for (const [field, tagKey] of Object.entries(map.tags)) {
    if (form[field] === undefined) continue;
    tags[tagKey] = creditValues(form[field]);
  }
  return { credits, tags };
}

// Reshapes GET /api/credits/{media_type}/{entry_id}'s response back into the
// form-field shape buildCreditsPayload consumes, for prefilling Modify's
// forms. Every field the media type supports is set - as "" or [], when the
// entry has no rows for that role/field - so the form ends up holding real,
// current state for all of them (not left `undefined`), and a save right
// after opening the editor reflects the database rather than clearing it.
export function creditsResponseToForm(mediaType, data) {
  const map = CREDITS_FIELD_MAP[mediaType];
  if (!map) return {};
  const credits = (data && data.credits) || {};
  const tags = (data && data.tags) || {};
  const form = {};
  for (const [field, role] of Object.entries(map.credits)) {
    form[field] = formValue(field, credits[role]);
  }
  for (const [field, tagKey] of Object.entries(map.tags)) {
    form[field] = formValue(field, tags[tagKey]);
  }
  return form;
}

function formValue(field, values) {
  const list = values || [];
  return ARRAY_FORM_FIELDS.has(field) ? list : list.join(", ");
}

export function buildAnimeMoviePayload(amf, { franchiseId } = {}) {
  // An ONA has one release date, held in both columns. The form already
  // writes both; this keeps a form that reached the payload any other way
  // (a MAL prefill fills JP alone) from sending two.
  const ona = amf.release_type === "ONA";
  const onaDate = amf.release_date_jp || amf.release_date_tw || null;
  return {
    anime_movie_name_en: amf.anime_movie_name_en || null,
    anime_movie_name_cn: amf.anime_movie_name_cn || null,
    anime_movie_name_roman: amf.anime_movie_name_roman || null,
    anime_movie_name_jp: amf.anime_movie_name_jp || null,
    anime_movie_name_alt: amf.anime_movie_name_alt || null,
    franchise_id:
      franchiseId !== undefined
        ? franchiseId || null
        : amf.franchise_id || null,
    release_status: amf.release_status || null,
    release_type: amf.release_type || "Cinema",
    watching_status: amf.watching_status || "Might Watch",
    my_rating: amf.my_rating || null,
    time_fin: amf.time_fin || null,
    mal_rating: amf.mal_rating !== "" ? parseFloat(amf.mal_rating) : null,
    mal_rank: amf.mal_rank || null,
    anilist_rating: amf.anilist_rating !== "" ? parseInt(amf.anilist_rating) : null,
    anilist_rank: amf.anilist_rank !== "" ? parseInt(amf.anilist_rank) : null,
    anilist_popularity_rank:
      amf.anilist_popularity_rank !== ""
        ? parseInt(amf.anilist_popularity_rank)
        : null,
    release_date_jp: ona ? onaDate : amf.release_date_jp || null,
    release_date_tw: ona ? onaDate : amf.release_date_tw || null,
    length_min: amf.length_min !== "" ? parseInt(amf.length_min) : null,
    mal_id: amf.mal_id !== "" ? parseInt(amf.mal_id) : null,
    mal_link: amf.mal_link || null,
    sources: sourcesPayload(amf.sources),
    ...exclusiveSourceField(amf),
    is_pinged: !!amf.is_pinged,
    watch_next: amf.watch_next ?? null,
    to_rewatch: amf.to_rewatch ?? false,
    cover_image_file: amf.cover_image_file || null,
    cover_image_focus: amf.cover_image_focus || null,
  };
}

// The inverse of buildAnimePayload's season_part: the stored value split
// into the form's Season and Part numbers. A stored "Cour N" reads as Part
// N, so saving the form does not drop it.
export function parseSeasonPart(sp) {
  if (!sp) return { season_num: "", part_num: "" };
  const sMatch = sp.match(/\bSeason\s*(\d+)/i);
  const pMatch = sp.match(/\b(?:Part|Cour)\s*(\d+)/i);
  return {
    season_num: sMatch ? sMatch[1] : "",
    part_num: pMatch ? pMatch[1] : "",
  };
}

export function buildAnimePayload(af, { franchiseId, seriesId } = {}) {
  let season_part = "";
  if (af.season_num) season_part = `Season ${af.season_num}`;
  if (af.season_num && af.part_num) season_part += ` Part ${af.part_num}`;
  else if (!af.season_num && af.part_num) season_part = `Part ${af.part_num}`;

  return {
    anime_name_en: af.anime_name_en || null,
    anime_name_cn: af.anime_name_cn || null,
    anime_name_roman: af.anime_name_roman || null,
    anime_name_jp: af.anime_name_jp || null,
    anime_name_alt: af.anime_name_alt || null,
    franchise_id:
      franchiseId !== undefined ? franchiseId || null : af.franchise_id || null,
    series_id: seriesId !== undefined ? seriesId || null : af.series_id || null,
    season_part: season_part || null,
    airing_type: af.airing_type || null,
    airing_status: af.airing_status || null,
    watching_status: af.watching_status || "Might Watch",
    is_main: af.is_main || null,
    // Never null: the column is NOT NULL and a blank means the original.
    original_or_remake: af.original_or_remake || "Original",
    // Progress counts are floats: 2.5 episodes is kept, not truncated.
    ep_previous: af.ep_previous !== "" ? parseFloat(af.ep_previous) : null,
    ep_total: af.ep_total !== "" ? parseFloat(af.ep_total) : null,
    ep_fin: af.ep_fin !== "" ? parseFloat(af.ep_fin) : null,
    time_fin: af.time_fin || null,
    // Text, not a number: specials are numbered 17.5A, 17.5B. The server
    // writes a plain number in its shortest form (17.0 -> "17").
    ep_special: String(af.ep_special ?? "").trim() || null,
    runtime_min: int(af.runtime_min),
    my_rating: af.my_rating || null,
    mal_rating: af.mal_rating !== "" ? parseFloat(af.mal_rating) : null,
    mal_rank: af.mal_rank || null,
    anilist_rating: af.anilist_rating !== "" ? parseInt(af.anilist_rating) : null,
    anilist_rank: af.anilist_rank !== "" ? parseInt(af.anilist_rank) : null,
    anilist_popularity_rank:
      af.anilist_popularity_rank !== ""
        ? parseInt(af.anilist_popularity_rank)
        : null,
    release_season: af.release_season || null,
    release_date_jp: af.release_date_jp || null,
    release_date_tw: af.release_date_tw || null,
    broadcast_day: af.broadcast_day || null,
    broadcast_time: af.broadcast_time || null,
    my_watch_day: af.my_watch_day || null,
    mal_id: af.mal_id !== "" ? parseInt(af.mal_id) : null,
    mal_link: af.mal_link || null,
    sources: sourcesPayload(af.sources),
    ...exclusiveSourceField(af),
    is_pinged: !!af.is_pinged,
    watch_next: af.watch_next ?? null,
    to_rewatch: af.to_rewatch ?? false,
    cover_image_file: af.cover_image_file || null,
    cover_image_focus: af.cover_image_focus || null,
  };
}

// ---------------------------------------------------------------------------
// Game
// ---------------------------------------------------------------------------

const num = (v) => (v === "" || v == null ? null : Number(v));
const int = (v) => (v === "" || v == null ? null : parseInt(v, 10));
// The tristate convention every form uses: "" is unset, "true"/"false" the two
// answers. A real boolean can also arrive here, straight off a GET response.
const tri = (v) => {
  if (v === "" || v == null) return null;
  if (typeof v === "boolean") return v;
  return v === "true";
};

/**
 * The scalar half of a game's create/update body — everything but the
 * franchise and series ids, which the caller resolves (and may have just
 * created) before calling.
 *
 * `copies` follows GameCopyIO's nested-collection contract: rows the payload
 * omits are deleted, so a row with nothing in it is dropped here rather than
 * sent as an empty copy the server would have to store.
 */
export function gameFieldsPayload(f) {
  return {
    game_name_cn: f.game_name_cn || null,
    game_name_en: f.game_name_en || null,
    game_name_roman: f.game_name_roman || null,
    game_name_jp: f.game_name_jp || null,
    game_name_alt: f.game_name_alt || null,
    game_type: f.game_type || null,
    is_main: f.is_main || null,
    // ck_games_base_no_parent: a Base Game may never carry one.
    base_game_id: f.game_type === "Base Game" ? null : f.base_game_id || null,
    completion_level: f.completion_level || null,
    // A vocabulary, not a tristate - the value travels as itself so that
    // "Inapplicable" survives. "" is still the unrecorded state.
    all_endings: f.all_endings || null,
    all_achievements: f.all_achievements || null,
    all_collected: f.all_collected || null,
    steam_progress_sync: tri(f.steam_progress_sync),
    achievements_earned: int(f.achievements_earned),
    achievements_total: int(f.achievements_total),
    release_status: f.release_status || null,
    release_date: f.release_date || null,
    current_patch: f.current_patch || null,
    hours_played: num(f.hours_played),
    hltb_main: num(f.hltb_main),
    hltb_main_extra: num(f.hltb_main_extra),
    hltb_completionist: num(f.hltb_completionist),
    price_original_us: num(f.price_original_us),
    price_original_jp: num(f.price_original_jp),
    price_original_tw: num(f.price_original_tw),
    // Two scales: the metascore is a whole number out of 100, the user score
    // a decimal out of 10.
    metacritic_score: int(f.metacritic_score),
    metacritic_user_score: num(f.metacritic_user_score),
    my_rating: f.my_rating || null,
    // Both numeric ids travel on their own. `igdb_link` holds the public
    // www.igdb.com URL, which carries a slug rather than an id, so the
    // backend's link -> id derivation cannot recover it; the Steam appid is
    // typed in beside the store link for the same reason.
    igdb_id: int(f.igdb_id),
    igdb_link: f.igdb_link || null,
    steam_appid: int(f.steam_appid),
    steam_link: f.steam_link || null,
    sources: sourcesPayload(f.sources),
    copies: copiesPayload(f.copies),
    is_pinged: !!f.is_pinged,
    play_next: f.play_next ?? false,
    to_replay: f.to_replay ?? false,
    cover_image_file: f.cover_image_file || null,
    cover_image_focus: f.cover_image_focus || null,
  };
}

// ---------------------------------------------------------------------------
// Movie, TV show, cartoon, manga, book, comic
// ---------------------------------------------------------------------------
//
// One body per type, built the same way by Add's create and Modify's save.
// Like game's, each is the entry's own fields only: the franchise and series
// ids are the caller's, which resolves (and may have just created) them first
// and spreads them over the result.
//
// The status default is the caller's too, passed in as `defaultStatus`: it is
// whatever /defaults configured for the type (resolveDefaults), which the page
// holds and this module cannot see. Without one, the type's built-in default
// stands - the value the server's DEFAULT_STATUS also falls back to.
//
// A blank "finished" count is sent as null, not 0: blank is "not recorded".
// That holds on every type - ep_fin on the watching types, h-comic's
// page_fin / ch_fin, and the counts below. The list row stores the null, and
// every read serves it as 0 (LIST_FIELD_DEFAULTS in
// app/services/domain/user_list.py).

const float = (v) => (v === "" || v == null ? null : parseFloat(v));

export function movieFieldsPayload(f, { defaultStatus } = {}) {
  return {
    movie_name_en: f.movie_name_en || null,
    movie_name_cn: f.movie_name_cn || null,
    movie_name_alt: f.movie_name_alt || null,
    is_main: f.is_main || null,
    release_status: f.release_status || null,
    watching_status: f.watching_status || defaultStatus || "Might Watch",
    my_rating: f.my_rating || null,
    time_fin: f.time_fin || null,
    // A number, like every other rating.
    imdb_rating: float(f.imdb_rating),
    movie_type: f.movie_type || null,
    length_min: int(f.length_min),
    release_date_usa: f.release_date_usa || null,
    release_date_tw: f.release_date_tw || null,
    // IMDb ids are strings ("tt..."), sent as typed.
    imdb_id: f.imdb_id || null,
    imdb_link: f.imdb_link || null,
    sources: sourcesPayload(f.sources),
    is_pinged: !!f.is_pinged,
    watch_next: f.watch_next ?? null,
    to_rewatch: f.to_rewatch ?? false,
    cover_image_file: f.cover_image_file || null,
    cover_image_focus: f.cover_image_focus || null,
  };
}

export function tvShowFieldsPayload(f, { defaultStatus } = {}) {
  return {
    tv_name_en: f.tv_name_en || null,
    tv_name_cn: f.tv_name_cn || null,
    tv_name_alt: f.tv_name_alt || null,
    season_part: f.season_part || null,
    airing_type: f.airing_type || null,
    region: f.region || null,
    is_main: f.is_main || null,
    airing_status: f.airing_status || null,
    watching_status: f.watching_status || defaultStatus || "Might Watch",
    ep_total: float(f.ep_total),
    ep_fin: float(f.ep_fin),
    runtime_min: int(f.runtime_min),
    time_fin: f.time_fin || null,
    my_rating: f.my_rating || null,
    imdb_rating: float(f.imdb_rating),
    imdb_series_rating: float(f.imdb_series_rating),
    release_date: f.release_date || null,
    imdb_id: f.imdb_id || null,
    imdb_link: f.imdb_link || null,
    sources: sourcesPayload(f.sources),
    is_pinged: !!f.is_pinged,
    watch_next: f.watch_next ?? null,
    to_rewatch: f.to_rewatch ?? false,
    cover_image_file: f.cover_image_file || null,
    cover_image_focus: f.cover_image_focus || null,
  };
}

export function cartoonFieldsPayload(f, { defaultStatus } = {}) {
  return {
    cartoon_name_en: f.cartoon_name_en || null,
    cartoon_name_cn: f.cartoon_name_cn || null,
    cartoon_name_alt: f.cartoon_name_alt || null,
    season_part: f.season_part || null,
    airing_type: f.airing_type || null,
    airing_status: f.airing_status || null,
    watching_status: f.watching_status || defaultStatus || "Might Watch",
    is_main: f.is_main || null,
    ep_total: float(f.ep_total),
    ep_fin: float(f.ep_fin),
    time_fin: f.time_fin || null,
    my_rating: f.my_rating || null,
    imdb_rating: float(f.imdb_rating),
    imdb_series_rating: float(f.imdb_series_rating),
    runtime_min: int(f.runtime_min),
    release_date: f.release_date || null,
    imdb_id: f.imdb_id || null,
    imdb_link: f.imdb_link || null,
    sources: sourcesPayload(f.sources),
    is_pinged: !!f.is_pinged,
    watch_next: f.watch_next ?? null,
    to_rewatch: f.to_rewatch ?? false,
    cover_image_file: f.cover_image_file || null,
    cover_image_focus: f.cover_image_focus || null,
  };
}

export function mangaFieldsPayload(f, { defaultStatus } = {}) {
  return {
    manga_name_cn: f.manga_name_cn || null,
    manga_name_en: f.manga_name_en || null,
    manga_name_roman: f.manga_name_roman || null,
    manga_name_jp: f.manga_name_jp || null,
    manga_name_alt: f.manga_name_alt || null,
    region: f.region || null,
    serialization_status: f.serialization_status || null,
    reading_status: f.reading_status || defaultStatus || "Might Read",
    is_main: f.is_main || null,
    vol_total: float(f.vol_total),
    vol_fin: float(f.vol_fin),
    vol_fin_page: int(f.vol_fin_page),
    ch_total: float(f.ch_total),
    ch_fin: float(f.ch_fin),
    my_rating: f.my_rating || null,
    mal_rating: float(f.mal_rating),
    // A string column ("#1234" as MAL prints it), sent as typed.
    mal_rank: f.mal_rank || null,
    // AniList's score is a whole number out of 100 - an int column.
    anilist_rating: int(f.anilist_rating),
    anilist_rank: int(f.anilist_rank),
    anilist_popularity_rank: int(f.anilist_popularity_rank),
    release_date: f.release_date || null,
    end_date: f.end_date || null,
    next_vol_release_date_jp: f.next_vol_release_date_jp || null,
    next_vol_release_date_tw: f.next_vol_release_date_tw || null,
    anime_studio: f.anime_studio || null,
    mal_id: int(f.mal_id),
    mal_link: f.mal_link || null,
    sources: sourcesPayload(f.sources),
    is_pinged: !!f.is_pinged,
    read_next: f.read_next ?? false,
    to_reread: f.to_reread ?? false,
    cover_image_file: f.cover_image_file || null,
    cover_image_focus: f.cover_image_focus || null,
  };
}

/**
 * One unit as BookUnitWrite takes it: the unit's own columns, renumbered by
 * its place in the list. A read row also carries the viewer's own `my_rating`
 * and `remark` and the server's `display_key`; none of them is the unit's, so
 * none is sent - a reader's rating and remark go through
 * PUT /api/me/book-units/{unit_id}. Nor is `cover_image_file`: the image
 * library writes it when a cover is attached or cleared.
 */
export function bookUnitPayload(u, i) {
  const payload = {
    unit_kind: u.unit_kind,
    position: i + 1,
    unit_key: u.unit_key ?? null,
    name_cn: u.name_cn ?? null,
    name_en: u.name_en ?? null,
    ch_count: u.ch_count === "" || u.ch_count == null ? null : Number(u.ch_count),
    release_date_jp: u.release_date_jp || null,
    release_date_tw: u.release_date_tw || null,
  };
  if (u.system_id) payload.system_id = u.system_id;
  return payload;
}

/**
 * Book counts are floats throughout - a half volume is a real position.
 * `units` follows BookUnitWrite's nested-collection contract: rows the
 * payload omits are deleted, so a row with nothing in it is dropped here.
 */
export function bookFieldsPayload(f, { defaultStatus } = {}) {
  return {
    book_name_cn: f.book_name_cn || null,
    book_name_en: f.book_name_en || null,
    book_name_roman: f.book_name_roman || null,
    book_name_jp: f.book_name_jp || null,
    book_name_alt: f.book_name_alt || null,
    region: f.region || null,
    type: f.type || null,
    version: f.version || null,
    is_main: f.is_main || null,
    anime_studio: f.anime_studio || null,
    serialization_status: f.serialization_status || null,
    reading_status: f.reading_status || defaultStatus || "Might Read",
    progress_display: f.progress_display || null,
    vol_total_original: float(f.vol_total_original),
    vol_total_tw: float(f.vol_total_tw),
    vol_fin: float(f.vol_fin),
    arc_total: float(f.arc_total),
    arc_fin: float(f.arc_fin),
    ch_total: float(f.ch_total),
    ch_fin: float(f.ch_fin),
    my_rating: f.my_rating || null,
    mal_rating: float(f.mal_rating),
    mal_rank: f.mal_rank || null,
    anilist_rating: int(f.anilist_rating),
    anilist_rank: int(f.anilist_rank),
    anilist_popularity_rank: int(f.anilist_popularity_rank),
    release_date_jp: f.release_date_jp || null,
    release_date_tw: f.release_date_tw || null,
    end_date: f.end_date || null,
    units: (f.units || [])
      .filter(
        (u) =>
          (u.unit_key && u.unit_key.trim()) ||
          (u.name_cn && u.name_cn.trim()) ||
          (u.name_en && u.name_en.trim()) ||
          u.release_date_jp ||
          u.release_date_tw ||
          u.ch_count !== "",
      )
      .map((u, i) => bookUnitPayload(u, i)),
    mal_id: int(f.mal_id),
    mal_link: f.mal_link || null,
    openlibrary_link: f.openlibrary_link || null,
    openlibrary_id: f.openlibrary_id || null,
    sources: sourcesPayload(f.sources),
    is_pinged: !!f.is_pinged,
    read_next: f.read_next ?? false,
    to_reread: f.to_reread ?? false,
    cover_image_file: f.cover_image_file || null,
    cover_image_focus: f.cover_image_focus || null,
  };
}

export function comicFieldsPayload(f, { defaultStatus } = {}) {
  return {
    comic_name_en: f.comic_name_en || null,
    comic_name_cn: f.comic_name_cn || null,
    comic_name_alt: f.comic_name_alt || null,
    volume_label: f.volume_label || null,
    comic_type: f.comic_type || null,
    release_date: f.release_date || null,
    end_date: f.end_date || null,
    issue_total: float(f.issue_total),
    issue_fin: float(f.issue_fin),
    serialization_status: f.serialization_status || null,
    reading_status: f.reading_status || defaultStatus || "Might Read",
    read_order: float(f.read_order),
    my_rating: f.my_rating || null,
    // Editable on its own, beside the link or without one: the id is what
    // Fill runs on, so it travels as typed. A non-number sends null.
    comicvine_id: int(f.comicvine_id) || null,
    comicvine_link: f.comicvine_link || null,
    sources: sourcesPayload(f.sources),
    is_pinged: !!f.is_pinged,
    read_next: f.read_next ?? false,
    to_reread: f.to_reread ?? false,
    cover_image_file: f.cover_image_file || null,
    cover_image_focus: f.cover_image_focus || null,
  };
}

// ---------------------------------------------------------------------------
// H-Comic
// ---------------------------------------------------------------------------

/**
 * The scalar half of an h-comic's create/update body - everything but the
 * franchise and series ids, which the caller resolves (and may have just
 * created) first.
 *
 * `f` should already be `clearedForRegion(form)` (lib/hComicRegion.js): the
 * server clears the columns a region does not use anyway, and blanking them
 * here keeps the request saying what will be stored. `highlight_group_order`
 * is not in the form or the entry at all - it is each viewer's own, written
 * through PUT /api/me/highlight-group-order - so it is never sent from here.
 */
export function hComicFieldsPayload(f) {
  // A derived animation status (a hentai adapts this h-comic) is not the
  // form's to write: the server refuses (422) any value but the served one,
  // so it is left out and the stored hand-set value stays as it is.
  const derived = f.animation_status_source === "derived";
  return {
    region: f.region || null,
    h_comic_name_cn: f.h_comic_name_cn || null,
    h_comic_name_en: f.h_comic_name_en || null,
    h_comic_name_alt: f.h_comic_name_alt || null,
    h_comic_name_jp: f.h_comic_name_jp || null,
    h_comic_name_kr: f.h_comic_name_kr || null,
    originality: f.originality || null,
    ...(derived ? {} : { animation_status: f.animation_status || null }),
    series_number: int(f.series_number),
    serialization_status: f.serialization_status || null,
    page_total: float(f.page_total),
    ch_total: float(f.ch_total),
    ch_behind: float(f.ch_behind),
    release_date: f.release_date || null,
    end_date: f.end_date || null,
    // The link is the MAL key's source of truth, as on hentai: the write
    // hook derives the id from it, and clearing the link clears the id.
    mal_link: f.mal_link || null,
    mal_id: f.mal_link ? int(f.mal_id) : null,
    reading_status: f.reading_status || "Might Read",
    my_rating: f.my_rating || null,
    usefulness: f.usefulness || null,
    page_fin: float(f.page_fin),
    ch_fin: float(f.ch_fin),
    sources: sourcesPayload(f.sources),
    read_next: f.read_next ?? false,
    to_reread: f.to_reread ?? false,
    cover_image_file: f.cover_image_file || null,
    cover_image_focus: f.cover_image_focus || null,
  };
}

// ---------------------------------------------------------------------------
// H-Game
// ---------------------------------------------------------------------------

// The source rows as every entry body sends them (SourceWrite[]): nameless
// rows dropped, blanks nulled. h-game also shares game's purchase records
// (game_copy), shaped by copiesPayload below.
function sourcesPayload(rows) {
  return (rows || [])
    .filter((s) => (s.name || "").trim())
    .map((s) => ({
      kind: s.kind || "access",
      bucket: s.bucket || "other",
      name: s.name.trim(),
      url: (s.url || "").trim() || null,
      available: s.available ?? null,
    }));
}

// Also the body of the My tracker card's PUT /api/me/copies (MyCopiesEditor).
export function copiesPayload(rows) {
  return (rows || [])
    .filter((c) => c.storefront || c.ownership || c.copy_format)
    .map((c, i) => ({
      ...(c.system_id ? { system_id: c.system_id } : {}),
      storefront: c.storefront || null,
      ownership: c.ownership || null,
      copy_format: c.copy_format || null,
      acquisition: c.acquisition || null,
      price_paid: num(c.price_paid),
      price_currency: c.price_currency || null,
      acquired_date: c.acquired_date || null,
      sell_price: num(c.sell_price),
      sell_currency: c.sell_currency || null,
      hours_played: num(c.hours_played),
      remark: c.remark || null,
      position: i + 1,
    }));
}

/**
 * A multi-choice list as the h-game schemas take it: null is "not recorded"
 * and travels as null; a list travels as a list, [] included ("none of
 * these"), in vocabulary order when one is given. The server de-duplicates
 * and orders again, so this is only so the request says what will be stored.
 */
export function choiceList(value, vocabulary) {
  if (value == null) return null;
  const held = new Set(Array.isArray(value) ? value : [value]);
  if (!vocabulary) return [...held];
  return [
    ...vocabulary.filter((v) => held.has(v)),
    ...[...held].filter((v) => !vocabulary.includes(v)),
  ];
}

/**
 * The scalar half of an h-game's create/update body - everything but the
 * franchise and series ids, which the caller resolves (and may have just
 * created) first.
 *
 * Game's shape for the columns the two share, minus the ones h_game lacks.
 * `highlight_group_order` is not in the form or the entry at all - it is
 * each viewer's own, written through PUT /api/me/highlight-group-order - so
 * it is never sent from here.
 */
export function hGameFieldsPayload(f) {
  return {
    h_game_name_cn: f.h_game_name_cn || null,
    h_game_name_en: f.h_game_name_en || null,
    h_game_name_roman: f.h_game_name_roman || null,
    h_game_name_jp: f.h_game_name_jp || null,
    h_game_name_alt: f.h_game_name_alt || null,
    series_number: int(f.series_number),
    playstyle: f.playstyle || null,
    game_type: f.game_type || null,
    is_main: f.is_main || null,
    // ck_h_game_base_no_parent: a Base Game may never carry one.
    base_game_id: f.game_type === "Base Game" ? null : f.base_game_id || null,
    completion_level: f.completion_level || null,
    all_endings: f.all_endings || null,
    all_cg: f.all_cg || null,
    steam_progress_sync: tri(f.steam_progress_sync),
    achievements_earned: int(f.achievements_earned),
    achievements_total: int(f.achievements_total),
    release_status: f.release_status || null,
    release_date: f.release_date || null,
    current_patch: f.current_patch || null,
    hltb_main: num(f.hltb_main),
    hltb_main_extra: num(f.hltb_main_extra),
    hltb_completionist: num(f.hltb_completionist),
    price_original_us: num(f.price_original_us),
    price_original_jp: num(f.price_original_jp),
    price_original_tw: num(f.price_original_tw),
    language_availability: f.language_availability || null,
    dialogue_audio: choiceList(f.dialogue_audio, H_GAME_AUDIO_AVAILABILITY),
    sound_effect: choiceList(f.sound_effect, H_GAME_AUDIO_AVAILABILITY),
    h_presentation: choiceList(f.h_presentation, H_GAME_H_PRESENTATIONS),
    art_style: choiceList(f.art_style, H_GAME_ART_STYLES),
    h_art_style: choiceList(f.h_art_style, H_GAME_H_ART_STYLES),
    platform: choiceList(f.platform, H_GAME_PLATFORMS),
    playing_status: f.playing_status || "Might Play",
    my_rating: f.my_rating || null,
    usefulness: f.usefulness || null,
    igdb_id: int(f.igdb_id),
    igdb_link: f.igdb_link || null,
    steam_appid: int(f.steam_appid),
    steam_link: f.steam_link || null,
    dlsite_link_jp: f.dlsite_link_jp || null,
    dlsite_link_tw: f.dlsite_link_tw || null,
    sources: sourcesPayload(f.sources),
    copies: copiesPayload(f.copies),
    play_next: f.play_next ?? false,
    to_replay: f.to_replay ?? false,
    cover_image_file: f.cover_image_file || null,
    cover_image_focus: f.cover_image_focus || null,
  };
}

// ---------------------------------------------------------------------------
// Hentai
// ---------------------------------------------------------------------------

/**
 * The scalar half of a hentai's create/update body - everything but the
 * franchise and series ids, which the caller resolves (and may have just
 * created) first.
 *
 * Progress is cartoon's pair: `ep_total` on the entry, `ep_fin` on the
 * viewer's list row. `mal_link` and `anidb_link` are their keys' source of
 * truth: the Autofill route and Fill derive
 * `mal_id` and `anidb_id` from them, so an id travels only beside its link,
 * and clearing the link clears the id.
 */
export function hentaiFieldsPayload(f) {
  return {
    hentai_name_cn: f.hentai_name_cn || null,
    hentai_name_en: f.hentai_name_en || null,
    hentai_name_alt: f.hentai_name_alt || null,
    hentai_name_roman: f.hentai_name_roman || null,
    hentai_name_jp: f.hentai_name_jp || null,
    source_material: f.source_material || null,
    originality: f.originality || null,
    series_number: int(f.series_number),
    airing_status: f.airing_status || null,
    release_date: f.release_date || null,
    ep_total: float(f.ep_total),
    ep_fin: float(f.ep_fin),
    time_fin: f.time_fin || null,
    mal_link: f.mal_link || null,
    mal_id: f.mal_link ? int(f.mal_id) : null,
    anidb_link: f.anidb_link || null,
    anidb_id: f.anidb_link ? int(f.anidb_id) : null,
    watching_status: f.watching_status || "Might Watch",
    my_rating: f.my_rating || null,
    usefulness: f.usefulness || null,
    sources: sourcesPayload(f.sources),
    watch_next: f.watch_next ?? false,
    to_rewatch: f.to_rewatch ?? false,
    cover_image_file: f.cover_image_file || null,
    cover_image_focus: f.cover_image_focus || null,
  };
}
