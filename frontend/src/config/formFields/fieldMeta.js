// Hand-authored metadata for the Add-form fields, consumed by getFieldRegistry().
//
// Field KEYS are never written here as the source of truth — they are derived
// from the form factories in config/formFactories.js. This file only says how a
// field should be *presented* on the /defaults page and how it should behave
// during auto-fill. Anything absent falls back to a humanized label and a plain
// text input, so a newly added form field shows up automatically.
//
// Layered: COMMON_FIELD_META covers fields that repeat across media types,
// TYPE_FIELD_META adds per-type fields and overrides.
//
// Recognized keys per entry:
//   label           display name on /defaults (default: humanized field key)
//   control         "select" | "tags" | "checkbox" | "text" | "number" |
//                   "date" | "time" | "url" | "textarea" | "none"
//   options         string[] or {value,label}[] for control: "select"
//   source          {kind, category?, role?, scope?} suggestion source for
//                   control: "tags" — see getSourceValues() in lib/formatters.js
//   group           section heading on /defaults (default: "Other")
//   defaultable     false = no default can be set (entity pickers, repeaters)
//   autofillable    false = cannot be copied by auto-fill
//   lookup          "franchise" | "series" — resolves the paired _text field
//   coerce          "tristate" — boolean source value becomes "true"/"false"/""
//   hidden          true = not shown at all (paired _text fields, FK ids)

import {
  AIRING_STATUSES,
  ANIME_AIRING_TYPES,
  ANIME_ORIGINAL_OR_REMAKE,
  CARTOON_AIRING_TYPES,
  TV_SHOW_AIRING_TYPES,
  COMIC_TYPES,
  COMPLETION_LEVELS,
  FRANCHISE_TYPES,
  IS_MAIN,
  MANGA_REGIONS,
  MANGA_SERIALIZATION_STATUSES,
  MOVIE_TYPES,
  MY_RATINGS,
  GENDERS,
  PERSON_GENDERS,
  CONTENT_RATINGS,
  contentRatingLabel,
  CHARACTER_ROLES,
  BOOK_REGIONS,
  BOOK_SERIALIZATION_STATUSES,
  GAME_IS_MAIN,
  GAME_RELEASE_STATUSES,
  GAME_TYPES,
  H_COMIC_ANIMATION_STATUSES,
  H_COMIC_ORIGINALITY,
  H_COMIC_REGIONS,
  H_COMIC_USEFULNESS,
  H_GAME_LANGUAGE_AVAILABILITY,
  H_GAME_PLAYSTYLES,
  HENTAI_SOURCE_MATERIALS,
  BOOK_TYPES,
  PART_NUMS,
  PLAYING_STATUSES,
  PROGRESS_DISPLAY_OPTIONS,
  READING_STATUSES,
  RELEASE_SEASONS,
  SEASON_NUMS,
  GAME_ACHIEVEMENT_FLAGS,
  GAME_COMPLETION_FLAGS,
  TRISTATE,
  TV_REGIONS,
  AIRING_WATCHING_STATUSES,
  ANIME_MOVIE_RELEASE_TYPES,
  FILM_RELEASE_STATUSES,
  FILM_WATCHING_STATUSES,
} from "../fieldOptions";
import { WEEKDAYS } from "../weekdays";
import { STUDIO_NAME_FIELDS } from "../../lib/naming";
import { HENTAI_SOURCES } from "../../lib/hentaiForm";
import { GENRE_LABEL_FIELDS, genreLabelSource } from "../../lib/genreLabelFields";

// The display_name_field choice a studio, person and character all share. ""
// is the unset state, which falls through en -> cn -> jp -> alt; see
// displayEntityName() in lib/naming.js.
const ENTITY_DISPLAY_NAME_OPTIONS = [
  { value: "", label: "Default (English)" },
  ...STUDIO_NAME_FIELDS.map(({ key, label }) => ({ value: key, label })),
];

// The content rating of a person, studio or publisher, labelled. Never blank:
// every row carries one, Normal by default.
const CONTENT_RATING_OPTIONS = CONTENT_RATINGS.map((value) => ({
  value,
  label: contentRatingLabel(value),
}));

// A person's unset choice depends on the role: a seiyuu falls through
// cn -> jp -> en -> alt, everyone else en first.
const PERSON_DISPLAY_NAME_OPTIONS = [
  { value: "", label: "Default (English; Chinese for a seiyuu)" },
  ...STUDIO_NAME_FIELDS.map(({ key, label }) => ({ value: key, label })),
];

// What the two film types share in place of airing_status and the airing
// types' watching list. release_status is also a game key, with its own
// vocabulary, so it is declared per type rather than in COMMON_FIELD_META.
const FILM_STATUS_META = {
  watching_status: { options: FILM_WATCHING_STATUSES },
  release_status: {
    label: "Release Status",
    control: "select",
    options: FILM_RELEASE_STATUSES,
    group: "Status",
  },
};

export const COMMON_FIELD_META = {
  // ---- Relations -------------------------------------------------------
  // Entity pickers: no meaningful default, but very useful to auto-fill.
  collection_id: {
    label: "Collection",
    control: "none",
    lookup: "collection",
    pairText: "collection_text",
    defaultable: false,
    group: "Relations",
  },
  franchise_id: {
    label: "Franchise",
    control: "none",
    lookup: "franchise",
    pairText: "franchise_text",
    defaultable: false,
    group: "Relations",
  },
  series_id: {
    label: "Series",
    control: "none",
    lookup: "series",
    pairText: "series_text",
    defaultable: false,
    group: "Relations",
  },
  collection_text: { hidden: true },
  franchise_text: { hidden: true },
  series_text: { hidden: true },
  // Not a real column - the id of an image ImagePicker uploaded before this
  // row existed, held only so the Add tab's submit handler can attach it
  // once the row is saved (see formFactories.js and ImagePicker.jsx's module
  // comment). Never configurable and never copied by auto-fill.
  pending_image_id: { hidden: true },

  // ---- Status ----------------------------------------------------------
  airing_status: {
    label: "Airing Status",
    control: "select",
    options: AIRING_STATUSES,
    group: "Status",
  },
  // The airing types' list; the two film types override it with
  // FILM_WATCHING_STATUSES (Watch When Released for Watch When Airs).
  watching_status: {
    label: "Watching Status",
    control: "select",
    options: AIRING_WATCHING_STATUSES,
    group: "Status",
  },
  reading_status: {
    label: "Reading Status",
    control: "select",
    options: READING_STATUSES,
    group: "Status",
  },
  playing_status: {
    label: "Playing Status",
    control: "select",
    options: PLAYING_STATUSES,
    group: "Status",
  },
  is_main: {
    label: "Main / Spinoff",
    control: "select",
    options: IS_MAIN,
    group: "Status",
  },
  my_rating: {
    label: "My Rating",
    control: "select",
    options: MY_RATINGS,
    group: "Status",
  },

  // ---- Progress & ratings ---------------------------------------------
  ep_total: { label: "Total Episodes", control: "number", group: "Progress" },
  ep_fin: { label: "Episodes Finished", control: "number", group: "Progress" },
  // Where playback was paused. One viewer's position in one work, so neither
  // a default nor something auto-fill may copy from another entry.
  time_fin: {
    label: "Paused at",
    control: "text",
    group: "Progress",
    defaultable: false,
    autofillable: false,
  },
  vol_fin: { label: "Volumes Finished", control: "number", group: "Progress" },
  ch_total: { label: "Total Chapters", control: "number", group: "Progress" },
  ch_fin: { label: "Chapters Finished", control: "number", group: "Progress" },
  mal_rating: { label: "MAL Rating", control: "number", group: "Ratings" },
  mal_rank: { label: "MAL Rank", control: "number", group: "Ratings" },
  anilist_rating: {
    label: "AniList Rating",
    control: "number",
    group: "Ratings",
  },
  anilist_rank: { label: "AniList Rank", control: "number", group: "Ratings" },
  anilist_popularity_rank: {
    label: "AniList Popularity Rank",
    control: "number",
    group: "Ratings",
  },
  imdb_rating: { label: "IMDb Rating", group: "Ratings" },
  imdb_series_rating: { label: "IMDb Show Rating", group: "Ratings" },

  // ---- Credits ---------------------------------------------------------
  // Where a tags control gets its suggestions. `kind` selects the endpoint:
  //   option    -> /api/options/{category}?scope=
  //   person    -> /api/person?role=&scope=
  //   studio    -> /api/studio
  //   publisher -> /api/publisher?scope=
  //
  // A publisher source carries a scope but no role: a publisher holds exactly
  // one role, so the media type is the whole key (publisher_scope in
  // app/models/staff.py). A studio source carries neither - studios have no
  // declared scope; a studio field narrows only its empty box, on how the
  // form's media type has used each studio (lib/suggestionOrder.js).
  // Splitting these is the point of the redesign: a director is an entity
  // with a profile, a genre is a vocabulary value.
  //
  // A person source always carries BOTH role and scope, and the scope is a
  // hyphenated media-type key. A scopeless query would match only the
  // people who hold the role in NO media type — there is no "offered
  // everywhere" state for it to fall back on.
  studio: {
    label: "Studio",
    control: "tags",
    source: { kind: "studio" },
    group: "Credits",
  },
  // A publisher is an entity in its own table, not a system_option value -
  // see app/models/staff.py's Publisher. The tags control quick-creates one
  // through /api/publisher the way `studio` does through /api/studio. Every
  // type that offers the field states its own scope in its own block, so this
  // common entry carries none: an unscoped fallback inherited by a new type
  // would silently query every publisher in the table.
  publisher: {
    label: "Publisher",
    control: "tags",
    source: { kind: "publisher" },
    group: "Credits",
  },
  director: {
    label: "Director",
    control: "tags",
    source: { kind: "person", role: "director", scope: "anime" },
    group: "Credits",
  },

  // ---- Release ---------------------------------------------------------
  release_date: { label: "Release Date", control: "text", group: "Release" },
  end_date: { label: "End Date", control: "text", group: "Release" },
  length_min: { label: "Runtime (min)", control: "number", group: "Release" },

  // ---- Derivation ------------------------------------------------------
  read_order: { label: "Read Order", control: "number", group: "Derivation" },

  // ---- Links -----------------------------------------------------------
  mal_id: { label: "MAL ID", control: "number", group: "Links" },
  mal_link: { label: "MAL Link", control: "url", group: "Links" },
  anilist_link: { label: "AniList Link", control: "url", group: "Links" },
  imdb_id: { label: "IMDb ID", group: "Links" },
  imdb_link: { label: "IMDb Link", control: "url", group: "Links" },

  // ---- Sources ---------------------------------------------------------
  // Repeatable {kind, bucket, name, url, available} rows. The default page
  // edits them with the same <SourcesEditor> the Add form uses, so a new
  // entry can start with the rows this collection always carries (an
  // official site, a storefront) rather than an empty block.
  sources: {
    label: "Sources",
    control: "sources",
    group: "Sources",
  },

  // ---- Flags -----------------------------------------------------------
  is_pinged: { label: "Pinged", control: "checkbox", group: "Flags" },
  watch_next: { label: "Watch Next", control: "checkbox", group: "Flags" },
  to_rewatch: { label: "To Rewatch", control: "checkbox", group: "Flags" },
  read_next: { label: "Read Next", control: "checkbox", group: "Flags" },
  to_reread: { label: "To Reread", control: "checkbox", group: "Flags" },
  play_next: { label: "Play Next", control: "checkbox", group: "Flags" },
  to_replay: { label: "To Replay", control: "checkbox", group: "Flags" },

  // ---- Media & notes ---------------------------------------------------
  cover_image_file: {
    label: "Cover Image File",
    control: "none",
    defaultable: false,
    autofillable: false,
    group: "Media",
  },
  cover_image_focus: {
    label: "Cover Image Focus",
    control: "none",
    defaultable: false,
    autofillable: false,
    group: "Media",
  },
  // The studio, publisher, person and character forms' own column. The media
  // types and the groups have no remark field: theirs is the 備註 Remark
  // list in the Notes card.
  remark: { label: "Remark", control: "textarea", group: "Notes" },
};

// The manga Anime Studio field names the anime adaptation's studio, so it is
// counted and scoped as an anime studio field is (lib/suggestionOrder.js),
// not under manga - no studio is ever credited on a manga.
// Genre Main, Genre Sub and Label (lib/genreLabelFields.js), each scoped
// to its own media type, for the GENRE_LABEL_TYPES other than anime. Anime
// keeps its own three entries below, game its own Label.
function genreLabelMeta(mediaType) {
  return Object.fromEntries(
    GENRE_LABEL_FIELDS.map(({ key, category, label }) => [
      key,
      {
        label,
        control: "tags",
        source: genreLabelSource(mediaType, category),
        group: "Classification",
      },
    ]),
  );
}

export const ANIME_STUDIO_SOURCE = Object.freeze({ kind: "studio", scope: "anime" });

// A game's developer and publisher: entity rows picked from these lists, never
// created by the game form (GameAddTab, lib/gameForm.js). The publisher list
// is the game-scoped one; an unscoped publisher descriptor suggests nothing.
export const GAME_STUDIO_SOURCE = Object.freeze({ kind: "studio" });
export const GAME_PUBLISHER_SOURCE = Object.freeze({ kind: "publisher", scope: "game" });

export const TYPE_FIELD_META = {
  anime: {
    anime_name_en: { label: "Name (EN)", group: "Names" },
    anime_name_cn: { label: "Name (CN)", group: "Names" },
    anime_name_roman: { label: "Name (Romaji)", group: "Names" },
    anime_name_jp: { label: "Name (JP)", group: "Names" },
    anime_name_alt: { label: "Name (Alt)", group: "Names" },
    season_num: {
      label: "Season",
      control: "select",
      options: SEASON_NUMS,
      group: "Classification",
    },
    part_num: {
      label: "Part",
      control: "select",
      options: PART_NUMS,
      group: "Classification",
    },
    airing_type: {
      label: "Airing Type",
      control: "select",
      options: ANIME_AIRING_TYPES,
      group: "Classification",
    },
    // ANIME_ORIGINAL_OR_REMAKE, a column beside is_main rather than its
    // vocabulary. Not in BUILTIN_AUTOFILL: copying it from the entry a
    // remake is filled from would mark the remake as the original.
    original_or_remake: {
      label: "Original / Remake",
      control: "select",
      options: ANIME_ORIGINAL_OR_REMAKE,
      group: "Classification",
    },
    genre_main: {
      label: "Genre Main",
      control: "tags",
      source: { kind: "option", category: "Genre Main", scope: "anime" },
      group: "Classification",
    },
    genre_sub: {
      label: "Genre Sub",
      control: "tags",
      source: { kind: "option", category: "Genre Sub", scope: "anime" },
      group: "Classification",
    },
    label: {
      label: "Label",
      control: "tags",
      source: { kind: "option", category: "Label", scope: "anime" },
      group: "Classification",
    },
    ep_previous: {
      label: "Previous Episodes",
      control: "number",
      group: "Progress",
    },
    // Text: specials are numbered 17.5A, 17.5B.
    ep_special: {
      label: "Special Episodes",
      control: "text",
      group: "Progress",
    },
    runtime_min: {
      label: "Runtime (min)",
      control: "number",
      group: "Progress",
    },
    release_season: {
      label: "Release Season",
      control: "select",
      options: RELEASE_SEASONS,
      group: "Release",
    },
    // The season is read from the JP date - the broadcast it names is the
    // Japanese one. Free text, not control: "date", for the same reason as
    // anime-movie's pair.
    release_date_jp: {
      label: "Release Date (JP)",
      control: "text",
      group: "Release",
    },
    release_date_tw: {
      label: "Release Date (TW)",
      control: "text",
      group: "Release",
    },
    broadcast_day: {
      label: "Broadcast Day",
      control: "select",
      options: WEEKDAYS,
      group: "Schedule",
    },
    broadcast_time: {
      label: "Broadcast Time",
      control: "time",
      group: "Schedule",
    },
    my_watch_day: {
      label: "My Watch Day",
      control: "select",
      options: WEEKDAYS,
      group: "Schedule",
    },
    producer: {
      label: "Producer",
      control: "tags",
      source: { kind: "person", role: "producer", scope: "anime" },
      group: "Credits",
    },
    music: {
      label: "Music / Composer",
      control: "tags",
      source: { kind: "person", role: "composer", scope: "anime" },
      group: "Credits",
    },
    // The TW distributor is a Publisher row now, not a vocabulary value. The
    // field key stays `distributor_tw` because that is the sheet header and
    // the response attribute; only the source behind it moved.
    distributor_tw: {
      label: "Distributor TW",
      control: "tags",
      source: { kind: "publisher", scope: "anime" },
      group: "Credits",
    },
    exclusive_source: {
      label: "Exclusive Source",
      control: "tags",
      source: { kind: "option", category: "Platform", scope: "anime", usage: "origin" },
      group: "Sources",
    },
  },

  "anime-movie": {
    ...genreLabelMeta("anime-movie"),
    ...FILM_STATUS_META,
    // An ONA has one release date, held in both release date columns.
    release_type: {
      label: "Release Type",
      control: "select",
      options: ANIME_MOVIE_RELEASE_TYPES,
      group: "Classification",
    },
    anime_movie_name_en: { label: "Name (EN)", group: "Names" },
    anime_movie_name_cn: { label: "Name (CN)", group: "Names" },
    anime_movie_name_roman: { label: "Name (Romaji)", group: "Names" },
    anime_movie_name_jp: { label: "Name (JP)", group: "Names" },
    anime_movie_name_alt: { label: "Name (Alt)", group: "Names" },
    // Free text, not control: "date" — a native picker cannot express the
    // year-only and month-only precisions the column supports.
    release_date_jp: {
      label: "Release Date (JP)",
      control: "text",
      group: "Release",
    },
    release_date_tw: {
      label: "Release Date (TW)",
      control: "text",
      group: "Release",
    },
    // Overrides the common director only to correct its scope. Before the
    // role collapse one `anime` scope served both anime and anime movies, so
    // this tab inherited the common descriptor untouched; the scope is now
    // the media type, and an anime-movie director is scoped anime-movie.
    director: {
      label: "Director",
      control: "tags",
      source: { kind: "person", role: "director", scope: "anime-movie" },
      group: "Credits",
    },
    // New on this type: anime-movie never carried a distributor field before
    // the publisher entity migration. Same key and same sheet header as
    // anime's (sheet_column_for("anime-movie", "publisher") is
    // distributor_tw), but its own scope - a publisher offered on anime is
    // not thereby offered on anime movies. Labelled the way the detail page
    // labels it, credit_label("publisher", "anime-movie").
    distributor_tw: {
      label: "台灣代理商",
      control: "tags",
      source: { kind: "publisher", scope: "anime-movie" },
      group: "Credits",
    },
    exclusive_source: {
      label: "Exclusive Source",
      control: "tags",
      source: {
        kind: "option",
        category: "Platform",
        scope: "anime-movie",
        usage: "origin",
      },
      group: "Sources",
    },
  },

  movie: {
    ...genreLabelMeta("movie"),
    movie_name_en: { label: "Name (EN)", group: "Names" },
    movie_name_cn: { label: "Name (CN)", group: "Names" },
    movie_name_alt: { label: "Name (Alt)", group: "Names" },
    ...FILM_STATUS_META,
    // Auto-fill falls back to the configured default rather than blanking
    // the status when the source entry has none.
    release_status: { ...FILM_STATUS_META.release_status, autofillFallback: "default" },
    movie_type: {
      label: "Movie Type",
      control: "select",
      options: MOVIE_TYPES,
      group: "Classification",
    },
    release_date_tw: { label: "Release Date (TW)", control: "text", group: "Release" },
    release_date_usa: { label: "Release Date (USA)", control: "text", group: "Release" },
    director: {
      label: "Director",
      control: "tags",
      source: { kind: "person", role: "director", scope: "movie" },
      group: "Credits",
    },
    // Labelled Exclusive Source on movie only; the key stays original_source.
    original_source: {
      label: "Exclusive Source",
      control: "tags",
      source: {
        kind: "option",
        category: "Platform",
        scope: "movie",
        usage: "origin",
      },
      group: "Sources",
    },
  },

  "tv-show": {
    ...genreLabelMeta("tv-show"),
    tv_name_en: { label: "Name (EN)", group: "Names" },
    tv_name_cn: { label: "Name (CN)", group: "Names" },
    tv_name_alt: { label: "Name (Alt)", group: "Names" },
    region: {
      label: "Region",
      control: "select",
      options: TV_REGIONS,
      group: "Classification",
    },
    airing_type: {
      label: "Airing Type",
      control: "select",
      options: TV_SHOW_AIRING_TYPES,
      group: "Classification",
    },
    season_part: { label: "Season Part", group: "Classification" },
    runtime_min: {
      label: "Runtime (min)",
      control: "number",
      group: "Progress",
    },
    original_source: {
      label: "Original Source",
      control: "tags",
      source: {
        kind: "option",
        category: "Platform",
        scope: "tv-show",
        usage: "origin",
      },
      group: "Sources",
    },
  },

  cartoon: {
    ...genreLabelMeta("cartoon"),
    cartoon_name_en: { label: "Name (EN)", group: "Names" },
    cartoon_name_cn: { label: "Name (CN)", group: "Names" },
    cartoon_name_alt: { label: "Name (Alt)", group: "Names" },
    airing_type: {
      label: "Airing Type",
      control: "select",
      options: CARTOON_AIRING_TYPES,
      group: "Classification",
    },
    season_part: { label: "Season Part", group: "Classification" },
    runtime_min: {
      label: "Episode Runtime (min)",
      control: "number",
      group: "Progress",
    },
    original_source: {
      label: "Original Source",
      control: "tags",
      source: {
        kind: "option",
        category: "Platform",
        scope: "cartoon",
        usage: "origin",
      },
      group: "Sources",
    },
  },

  manga: {
    ...genreLabelMeta("manga"),
    manga_name_cn: { label: "Name (CN)", group: "Names" },
    manga_name_en: { label: "Name (EN)", group: "Names" },
    manga_name_roman: { label: "Name (Romaji)", group: "Names" },
    manga_name_jp: { label: "Name (JP)", group: "Names" },
    manga_name_alt: { label: "Name (Alt)", group: "Names" },
    region: {
      label: "Region",
      control: "select",
      options: MANGA_REGIONS,
      group: "Classification",
    },
    serialization_status: {
      label: "Serialization Status",
      control: "select",
      // Manga shares book's list; comic and h-comic keep the shorter one.
      options: BOOK_SERIALIZATION_STATUSES,
      group: "Status",
    },
    vol_total: { label: "Total Volumes", control: "number", group: "Progress" },
    // When the next volume comes out. Free text for the partial precisions,
    // and per manga by nature, so neither a default nor copied by auto-fill.
    next_vol_release_date_jp: {
      label: "Next Volume (JP)",
      control: "text",
      group: "Release",
      defaultable: false,
      autofillable: false,
    },
    next_vol_release_date_tw: {
      label: "Next Volume (TW)",
      control: "text",
      group: "Release",
      defaultable: false,
      autofillable: false,
    },
    vol_fin_page: {
      label: "Page in Current Volume",
      control: "number",
      group: "Progress",
    },
    // 原作 and 作畫 are two roles, not two credits of one role. They shared
    // `manga_author` before the collapse, which is why one person could not be
    // offered for the plot without also being offered for the art.
    author_plot: {
      label: "Author (Plot)",
      control: "tags",
      source: { kind: "person", role: "author", scope: "manga" },
      group: "Credits",
    },
    author_draw: {
      label: "Author (Art)",
      control: "tags",
      source: { kind: "person", role: "illustrator", scope: "manga" },
      group: "Credits",
    },
    // Column was not migrated — it points at the adaptation studio, not a
    // credit — but reads its suggestions from /api/studio so the same
    // names appear as the anime Studio field.
    anime_studio: {
      label: "Anime Studio",
      control: "tags",
      source: ANIME_STUDIO_SOURCE,
      group: "Credits",
    },
    serialization_platform: {
      label: "Serialization Platform",
      control: "tags",
      source: {
        kind: "option",
        category: "Serialization Platform",
        scope: "manga",
      },
      group: "Sources",
    },
    // A Publisher row - see anime's distributor_tw. The key stays the sheet
    // header's name.
    publisher_tw: {
      label: "Publisher TW",
      control: "tags",
      source: { kind: "publisher", scope: "manga" },
      group: "Credits",
    },
  },

  book: {
    ...genreLabelMeta("book"),
    book_name_cn: { label: "Name (CN)", group: "Names" },
    book_name_en: { label: "Name (EN)", group: "Names" },
    book_name_roman: { label: "Name (Romaji)", group: "Names" },
    book_name_jp: { label: "Name (JP)", group: "Names" },
    book_name_alt: { label: "Name (Alt)", group: "Names" },
    units: {
      label: "Units (Volumes / Arcs)",
      control: "none",
      defaultable: false,
      group: "Names",
    },
    region: {
      label: "Region",
      control: "select",
      options: BOOK_REGIONS,
      group: "Classification",
    },
    type: {
      label: "Type",
      control: "select",
      options: BOOK_TYPES,
      group: "Classification",
    },
    version: { label: "Version", group: "Classification" },
    serialization_status: {
      label: "Serialization Status",
      control: "select",
      options: BOOK_SERIALIZATION_STATUSES,
      group: "Status",
    },
    progress_display: {
      label: "Progress Display",
      control: "select",
      options: PROGRESS_DISPLAY_OPTIONS,
      group: "Progress",
    },
    vol_total_original: {
      label: "Total Volumes (JP/KR)",
      control: "number",
      group: "Progress",
    },
    vol_total_tw: {
      label: "Total Volumes (TW)",
      control: "number",
      group: "Progress",
    },
    arc_total: { label: "Total Arcs", control: "number", group: "Progress" },
    arc_fin: { label: "Arcs Finished", control: "number", group: "Progress" },
    // Free text, not control: "date" - a native picker cannot express the
    // year-only and month-only precisions the columns support.
    release_date_jp: {
      label: "Release Date (JP)",
      control: "text",
      group: "Release",
    },
    release_date_tw: {
      label: "Release Date (TW)",
      control: "text",
      group: "Release",
    },
    author: {
      label: "Author",
      control: "tags",
      source: { kind: "person", role: "author", scope: "book" },
      group: "Credits",
    },
    illustrator: {
      label: "Illustrator",
      control: "tags",
      source: { kind: "person", role: "illustrator", scope: "book" },
      group: "Credits",
    },
    serialization_platform: {
      label: "Serialization Platform",
      control: "tags",
      source: {
        kind: "option",
        category: "Serialization Platform",
        scope: "book",
      },
      group: "Sources",
    },
    // A Publisher row - see anime's distributor_tw.
    publisher_tw: {
      label: "Publisher TW",
      control: "tags",
      source: { kind: "publisher", scope: "book" },
      group: "Credits",
    },
    // Books with no MAL link have no other source. Fill reads
    // openlibrary_id; apply_extract_openlibrary_id rewrites it from the link
    // on every run, so whenever a link is set the link is the truth. The id
    // stays editable anyway (as mal_id is): with no link there is nothing to
    // derive it from, and a stale id left by a cleared link can only be
    // removed here.
    // As manga's: the adaptation's studio, a plain column, offered the
    // anime studios.
    anime_studio: {
      label: "Anime Studio",
      control: "tags",
      source: ANIME_STUDIO_SOURCE,
      group: "Credits",
    },
    openlibrary_link: {
      label: "Open Library Link",
      control: "url",
      group: "Links",
    },
    openlibrary_id: { label: "Open Library ID", group: "Links" },
  },

  comic: {
    ...genreLabelMeta("comic"),
    // EN leads: Western comics are known by their English titles.
    comic_name_en: { label: "Name (EN)", group: "Names" },
    comic_name_cn: { label: "Name (CN)", group: "Names" },
    comic_name_alt: { label: "Name (Alt)", group: "Names" },
    // The run designator: "Vol. 5", "(2018)", "Legacy". Free text — Marvel
    // run labels are not consistently numbered.
    volume_label: { label: "Volume Label", group: "Classification" },
    comic_type: {
      label: "Comic Type",
      control: "select",
      options: COMIC_TYPES,
      group: "Classification",
    },
    continuity: {
      label: "Continuity",
      control: "tags",
      source: { kind: "option", category: "Comic Continuity", scope: "comic" },
      group: "Classification",
    },
    era: {
      label: "Era",
      control: "tags",
      source: { kind: "option", category: "Comic Era", scope: "comic" },
      group: "Classification",
    },
    events: {
      label: "Events",
      control: "tags",
      source: { kind: "option", category: "Comic Event", scope: "comic" },
      group: "Classification",
      // Array-shaped in form state; the /defaults tags control emits a
      // comma-separated string, which coerceToShape would discard. Not
      // defaultable until the two representations agree.
      defaultable: false,
    },
    serialization_status: {
      label: "Serialization Status",
      control: "select",
      options: MANGA_SERIALIZATION_STATUSES,
      group: "Status",
    },
    issue_total: {
      label: "Total Issues",
      control: "number",
      group: "Progress",
    },
    issue_fin: {
      label: "Issues Finished",
      control: "number",
      group: "Progress",
    },
    writer: {
      label: "Writer",
      control: "tags",
      source: { kind: "person", role: "author", scope: "comic" },
      group: "Credits",
    },
    artist: {
      label: "Artist",
      control: "tags",
      source: { kind: "person", role: "illustrator", scope: "comic" },
      group: "Credits",
    },
    // Marvel, DC - the work's ORIGINAL publisher, a Publisher row like every
    // other type's. Comic used to carry a second `publisher_tw` field for a TW
    // licensor; it was defined and never used, and both it and the Comic
    // Publisher vocabulary are retired (spec Decision C).
    publisher: {
      label: "Publisher",
      control: "tags",
      source: { kind: "publisher", scope: "comic" },
      group: "Credits",
    },
    imprint: {
      label: "Imprint",
      control: "tags",
      source: { kind: "option", category: "Comic Imprint", scope: "comic" },
      group: "Credits",
    },
    // The Fill pipeline reads comicvine_id. The Comic Vine picker on the Add
    // page writes it beside the link; for a hand-typed link Fill derives it
    // from the link — so the link is the only one the admin ever types, and
    // an identifier is per-entry, never a default or a copied field.
    comicvine_id: { hidden: true },
    comicvine_link: {
      label: "Comic Vine Link",
      group: "Sources",
    },
  },

  game: {
    game_name_cn: { label: "Name (CN)", group: "Names" },
    game_name_en: { label: "Name (EN)", group: "Names" },
    game_name_roman: { label: "Name (Romaji)", group: "Names" },
    game_name_jp: { label: "Name (JP)", group: "Names" },
    game_name_alt: { label: "Name (Alt)", group: "Names" },
    game_type: {
      label: "Game Type",
      control: "select",
      options: GAME_TYPES,
      group: "Classification",
    },
    // Overrides the common is_main: games read GAME_IS_MAIN, not IS_MAIN.
    is_main: {
      label: "Main / Remake",
      control: "select",
      options: GAME_IS_MAIN,
      group: "Classification",
    },
    // The parent a DLC or expansion hangs off. An entity picker over the
    // games list, so there is nothing sensible to default it to.
    base_game_id: {
      label: "Base Game",
      control: "none",
      defaultable: false,
      group: "Relations",
    },
    release_status: {
      label: "Release Status",
      control: "select",
      options: GAME_RELEASE_STATUSES,
      group: "Status",
    },
    completion_level: {
      label: "Completion Level",
      control: "select",
      options: COMPLETION_LEVELS,
      group: "Status",
    },
    all_endings: {
      label: "All Endings",
      control: "select",
      options: GAME_COMPLETION_FLAGS,
      group: "Status",
    },
    // Stored, not derived from achievements_earned / achievements_total: a
    // game often publishes no achievement list to count against.
    // Its own vocabulary: Fully (hidden ones too) before Yes (all but those).
    all_achievements: {
      label: "All Achievements",
      control: "select",
      options: GAME_ACHIEVEMENT_FLAGS,
      group: "Status",
    },
    all_collected: {
      label: "All Collected",
      control: "select",
      options: GAME_COMPLETION_FLAGS,
      group: "Status",
    },
    // Not a completion flag: it decides whether Steam Fill/Replace may write
    // hours_played and achievements_earned over what is already there.
    steam_progress_sync: {
      label: "Steam Progress Sync",
      control: "select",
      options: TRISTATE,
      coerce: "tristate",
      group: "Status",
    },
    current_patch: { label: "Current Patch", group: "Status" },
    achievements_earned: {
      label: "Achievements Earned",
      control: "number",
      group: "Progress",
    },
    achievements_total: {
      label: "Achievements Total",
      control: "number",
      group: "Progress",
    },
    hours_played: {
      label: "Hours Played",
      control: "number",
      group: "Progress",
    },
    // The three How-Long-To-Beat tiers IGDB serves, in hours.
    hltb_main: { label: "HLTB Main", control: "number", group: "Progress" },
    hltb_main_extra: {
      label: "HLTB Main + Extra",
      control: "number",
      group: "Progress",
    },
    hltb_completionist: {
      label: "HLTB Completionist",
      control: "number",
      group: "Progress",
    },
    // price_original_* is the MSRP, Steam's list price before any sale. It is
    // not what YOU paid - that is game_copy.price_paid.
    price_original_us: { label: "MSRP (US)", control: "number", group: "Release" },
    price_original_jp: { label: "MSRP (JP)", control: "number", group: "Release" },
    price_original_tw: { label: "MSRP (TW)", control: "number", group: "Release" },
    // The Rating group, which the Add/Modify form draws as its own section
    // under Classification: my S..F verdict plus Metacritic's own two scales -
    // a whole metascore out of 100 and a decimal user score out of 10.
    // my_rating is grouped with them here, overriding the shared "Status".
    my_rating: { group: "Ratings" },
    metacritic_score: {
      label: "Metacritic",
      control: "number",
      group: "Ratings",
    },
    metacritic_user_score: {
      label: "Metacritic User",
      control: "number",
      group: "Ratings",
    },
    // Developer is a Studio row and publisher a Publisher row - two entity
    // tables, not vocabulary values. `publisher` is restated here only to
    // carry its scope; `studio` is relabelled because for a game the studio
    // IS the developer.
    publisher: {
      label: "Publisher",
      control: "tags",
      source: GAME_PUBLISHER_SOURCE,
      group: "Credits",
    },
    studio: {
      label: "Developer",
      control: "tags",
      source: GAME_STUDIO_SOURCE,
      group: "Credits",
    },
    director: {
      label: "Director",
      control: "tags",
      source: { kind: "person", role: "director", scope: "game" },
      group: "Credits",
    },
    composer: {
      label: "Composer",
      control: "tags",
      source: { kind: "person", role: "composer", scope: "game" },
      group: "Credits",
    },
    // The five game vocabularies. Values are Chinese (Game Platform is
    // brand names); the IGDB English strings live in system_option_alias
    // rows, never here.
    game_genre: {
      label: "Genre",
      control: "tags",
      source: { kind: "option", category: "Game Genre", scope: "game" },
      group: "Classification",
    },
    game_theme: {
      label: "Theme",
      control: "tags",
      source: { kind: "option", category: "Game Theme", scope: "game" },
      group: "Classification",
    },
    game_mode: {
      label: "Mode",
      control: "tags",
      source: { kind: "option", category: "Game Mode", scope: "game" },
      group: "Classification",
    },
    combat_mode: {
      label: "Combat Mode",
      control: "tags",
      source: { kind: "option", category: "Combat Mode", scope: "game" },
      group: "Classification",
    },
    // Which platform the game is on. A tag, not a source row: a game carries
    // no availability tristate and no per-platform link.
    game_platform: {
      label: "Platform",
      control: "tags",
      source: { kind: "option", category: "Game Platform", scope: "game" },
      group: "Classification",
    },
    label: {
      label: "Label",
      control: "tags",
      source: { kind: "option", category: "Label", scope: "game" },
      group: "Classification",
    },
    // Fill reads igdb_id. The IGDB picker on the Add page sets it, and it is
    // typeable: the public link carries a slug, not the id, so a link pasted
    // by hand identifies nothing on its own. No default can be set for either
    // id - an identifier is per-entry by definition.
    igdb_id: {
      label: "IGDB ID",
      control: "number",
      defaultable: false,
      group: "Links",
    },
    igdb_link: { label: "IGDB Link", control: "url", group: "Links" },
    steam_appid: {
      label: "Steam AppID",
      control: "number",
      defaultable: false,
      group: "Links",
    },
    steam_link: { label: "Steam Link", control: "url", group: "Links" },
    // Repeatable copy rows, rendered by <GameCopiesEditor>. Defaultable so a
    // collection bought mostly on one storefront can start every game there.
    copies: {
      label: "Copies",
      control: "copies",
      group: "Sources",
    },
    // The Game Add form hides the main-access block (a game is owned, not
    // streamed); the defaults editor mirrors that.
    sources: { showAccess: false },
  },

  "h-comic": {
    region: {
      label: "Region",
      control: "select",
      options: H_COMIC_REGIONS,
      group: "Classification",
    },
    h_comic_name_cn: { label: "Name (CN)", group: "Names" },
    h_comic_name_en: { label: "Name (EN)", group: "Names" },
    h_comic_name_alt: { label: "Name (Alt)", group: "Names" },
    h_comic_name_jp: { label: "Name (JP)", group: "Names" },
    h_comic_name_kr: { label: "Name (KR)", group: "Names" },
    originality: {
      label: "Originality (JP)",
      control: "select",
      options: H_COMIC_ORIGINALITY,
      group: "Classification",
    },
    animation_status: {
      label: "Animation Status (JP)",
      control: "select",
      options: H_COMIC_ANIMATION_STATUSES,
      group: "Classification",
    },
    // A position in one series - nothing sensible to default it to.
    series_number: {
      label: "Series Number (JP)",
      control: "number",
      group: "Classification",
      defaultable: false,
    },
    serialization_status: {
      label: "Serialization Status",
      control: "select",
      options: MANGA_SERIALIZATION_STATUSES,
      group: "Status",
    },
    usefulness: {
      label: "Usefulness",
      control: "select",
      options: H_COMIC_USEFULNESS,
      group: "Status",
    },
    page_total: { label: "Total Pages (JP)", control: "number", group: "Progress" },
    page_fin: { label: "Pages Read (JP)", control: "number", group: "Progress" },
    ch_behind: {
      label: "Chapters Behind Official (KR)",
      control: "number",
      group: "Progress",
    },
    illustrator: {
      label: "繪師",
      control: "tags",
      source: { kind: "person", role: "illustrator", scope: "h-comic" },
      group: "Credits",
    },
    author: {
      label: "Author (KR)",
      control: "tags",
      source: { kind: "person", role: "author", scope: "h-comic" },
      group: "Credits",
    },
    club: {
      label: "Club",
      control: "tags",
      source: { kind: "person", role: "club", scope: "h-comic" },
      group: "Credits",
    },
    original_source: {
      label: "Official Source (KR)",
      control: "tags",
      source: {
        kind: "option",
        category: "Platform",
        scope: "h-comic",
        usage: "origin",
      },
      group: "Sources",
    },
    h_genre_plot: {
      label: "Genre Plot",
      control: "tags",
      source: { kind: "option", category: "H Genre Plot", scope: "h-comic" },
      group: "Classification",
    },
    h_genre_appearance: {
      label: "Genre Appearance",
      control: "tags",
      source: { kind: "option", category: "H Genre Appearance", scope: "h-comic" },
      group: "Classification",
    },
    h_genre_relation: {
      label: "Genre Relation",
      control: "tags",
      source: { kind: "option", category: "H Genre Relation", scope: "h-comic" },
      group: "Classification",
    },
    // Derived from mal_link by the Autofill route and Fill; the form shows it read-only.
    // Copying the link copies the id with it, since the Autofill route derives one.
    mal_id: { hidden: true },
    // No id column beside it: the E-Hentai fill reads the gallery id and
    // token out of the link itself.
    ehentai_link: {
      label: "E-Hentai Link",
      control: "url",
      defaultable: false,
      autofillable: false,
      group: "Links",
    },
  },

  // Game's presentation for the columns the two share, plus h-game's own.
  // The four multi-choice lists have no default (their unset state is null,
  // "not recorded"), so /defaults offers none - inferControl says so too.
  "h-game": {
    h_game_name_cn: { label: "Name (CN)", group: "Names" },
    h_game_name_en: { label: "Name (EN)", group: "Names" },
    h_game_name_roman: { label: "Name (Romaji)", group: "Names" },
    h_game_name_jp: { label: "Name (JP)", group: "Names" },
    h_game_name_alt: { label: "Name (Alt)", group: "Names" },
    // A position in one series - nothing sensible to default it to.
    series_number: {
      label: "Series Number",
      control: "number",
      group: "Classification",
      defaultable: false,
    },
    playstyle: {
      label: "Play Style",
      control: "select",
      options: H_GAME_PLAYSTYLES,
      group: "Classification",
    },
    game_type: {
      label: "Game Type",
      control: "select",
      options: GAME_TYPES,
      group: "Classification",
    },
    // GAME_IS_MAIN, as on Game.
    is_main: {
      label: "Main / Remake",
      control: "select",
      options: GAME_IS_MAIN,
      group: "Classification",
    },
    base_game_id: {
      label: "Base Game",
      control: "none",
      defaultable: false,
      group: "Relations",
    },
    language_availability: {
      label: "Language",
      control: "select",
      options: H_GAME_LANGUAGE_AVAILABILITY,
      group: "Classification",
    },
    dialogue_audio: {
      label: "Dialogue Audio",
      control: "none",
      defaultable: false,
      group: "Classification",
    },
    sound_effect: {
      label: "Sound Effect",
      control: "none",
      defaultable: false,
      group: "Classification",
    },
    h_presentation: {
      label: "H 演出形式",
      control: "none",
      defaultable: false,
      group: "Classification",
    },
    art_style: {
      label: "Art Style",
      control: "none",
      defaultable: false,
      group: "Classification",
    },
    h_art_style: {
      label: "H 演出 Art Style",
      control: "none",
      defaultable: false,
      group: "Classification",
    },
    platform: {
      label: "Platform",
      control: "none",
      defaultable: false,
      group: "Classification",
    },
    release_status: {
      label: "Release Status",
      control: "select",
      options: GAME_RELEASE_STATUSES,
      group: "Status",
    },
    completion_level: {
      label: "Completion Level",
      control: "select",
      options: COMPLETION_LEVELS,
      group: "Status",
    },
    all_endings: {
      label: "All Endings",
      control: "select",
      options: GAME_COMPLETION_FLAGS,
      group: "Status",
    },
    all_cg: {
      label: "All CG",
      control: "select",
      options: GAME_COMPLETION_FLAGS,
      group: "Status",
    },
    steam_progress_sync: {
      label: "Steam Progress Sync",
      control: "select",
      options: TRISTATE,
      coerce: "tristate",
      group: "Status",
    },
    current_patch: { label: "Current Patch", group: "Status" },
    usefulness: {
      label: "Usefulness",
      control: "select",
      options: H_COMIC_USEFULNESS,
      group: "Ratings",
    },
    my_rating: { group: "Ratings" },
    achievements_earned: {
      label: "Achievements Earned",
      control: "number",
      group: "Progress",
    },
    achievements_total: {
      label: "Achievements Total",
      control: "number",
      group: "Progress",
    },
    hltb_main: { label: "HLTB Main", control: "number", group: "Progress" },
    hltb_main_extra: {
      label: "HLTB Main + Extra",
      control: "number",
      group: "Progress",
    },
    hltb_completionist: {
      label: "HLTB Completionist",
      control: "number",
      group: "Progress",
    },
    price_original_us: { label: "MSRP (US)", control: "number", group: "Release" },
    price_original_jp: { label: "MSRP (JP)", control: "number", group: "Release" },
    price_original_tw: { label: "MSRP (TW)", control: "number", group: "Release" },
    // The developer is h-game's one credit, a Studio row as on Game.
    studio: {
      label: "Developer",
      control: "tags",
      source: { kind: "studio" },
      group: "Credits",
    },
    game_genre: {
      label: "Genre",
      control: "tags",
      source: { kind: "option", category: "Game Genre", scope: "h-game" },
      group: "Classification",
    },
    game_theme: {
      label: "Theme",
      control: "tags",
      source: { kind: "option", category: "Game Theme", scope: "h-game" },
      group: "Classification",
    },
    h_genre_plot: {
      label: "Genre Plot",
      control: "tags",
      source: { kind: "option", category: "H Genre Plot", scope: "h-game" },
      group: "Classification",
    },
    h_genre_appearance: {
      label: "Genre Appearance",
      control: "tags",
      source: { kind: "option", category: "H Genre Appearance", scope: "h-game" },
      group: "Classification",
    },
    h_genre_relation: {
      label: "Genre Relation",
      control: "tags",
      source: { kind: "option", category: "H Genre Relation", scope: "h-game" },
      group: "Classification",
    },
    igdb_id: {
      label: "IGDB ID",
      control: "number",
      defaultable: false,
      group: "Links",
    },
    igdb_link: { label: "IGDB Link", control: "url", group: "Links" },
    steam_appid: {
      label: "Steam AppID",
      control: "number",
      defaultable: false,
      group: "Links",
    },
    steam_link: { label: "Steam Link", control: "url", group: "Links" },
    // No id column beside them: the DLsite fill reads the product id out of
    // the link itself (JP first, then TW - both name the same product).
    dlsite_link_jp: {
      label: "DLsite Link (JP)",
      control: "url",
      defaultable: false,
      group: "Links",
    },
    dlsite_link_tw: {
      label: "DLsite Link (TW)",
      control: "url",
      defaultable: false,
      group: "Links",
    },
    copies: {
      label: "Copies",
      control: "copies",
      group: "Sources",
    },
    sources: { showAccess: false },
  },

  // ep_total and ep_fin are the common progress fields, as cartoon's are.
  // The credit and genre sources are lib/hentaiForm.js's, so the defaults page suggests from the
  // same lists the form does.
  hentai: {
    hentai_name_cn: { label: "Name (CN)", group: "Names" },
    hentai_name_en: { label: "Name (EN)", group: "Names" },
    hentai_name_alt: { label: "Name (Alt)", group: "Names" },
    hentai_name_roman: { label: "Name (Romaji)", group: "Names" },
    hentai_name_jp: { label: "Name (JP)", group: "Names" },
    source_material: {
      label: "Source Material",
      control: "select",
      options: HENTAI_SOURCE_MATERIALS,
      group: "Classification",
    },
    originality: {
      label: "Originality",
      control: "select",
      options: H_COMIC_ORIGINALITY,
      group: "Classification",
    },
    // A position in one series - nothing sensible to default it to.
    series_number: {
      label: "Series Number",
      control: "number",
      group: "Classification",
      defaultable: false,
    },
    usefulness: {
      label: "Usefulness",
      control: "select",
      options: H_COMIC_USEFULNESS,
      group: "Status",
    },
    director: {
      label: "Director",
      control: "tags",
      source: HENTAI_SOURCES.director,
      group: "Credits",
    },
    author: {
      label: "Author",
      control: "tags",
      source: HENTAI_SOURCES.author,
      group: "Credits",
    },
    h_genre_plot: {
      label: "Genre Plot",
      control: "tags",
      source: HENTAI_SOURCES.h_genre_plot,
      group: "Classification",
    },
    h_genre_appearance: {
      label: "Genre Appearance",
      control: "tags",
      source: HENTAI_SOURCES.h_genre_appearance,
      group: "Classification",
    },
    h_genre_relation: {
      label: "Genre Relation",
      control: "tags",
      source: HENTAI_SOURCES.h_genre_relation,
      group: "Classification",
    },
    // Derived from mal_link by the Autofill route and Fill; the form never shows it.
    // Copying the link copies the id with it, since the Autofill route derives one.
    mal_id: { hidden: true },
    // Derived from anidb_link by the Autofill route and Fill, as mal_id is.
    anidb_id: { hidden: true },
    anidb_link: { label: "AniDB Link", control: "url", group: "Links" },
  },

  collection: {
    collection_name_en: { label: "Name (EN)", group: "Names" },
    collection_name_cn: { label: "Name (CN)", group: "Names" },
    collection_name_roman: { label: "Name (Romaji)", group: "Names" },
    collection_name_jp: { label: "Name (JP)", group: "Names" },
    collection_name_alt: { label: "Name (Alt)", group: "Names" },
    // The viewer's own rating: nothing another record holds is theirs to copy.
    my_rating: { autofillable: false },
  },

  franchise: {
    franchise_name_en: { label: "Name (EN)", group: "Names" },
    franchise_name_cn: { label: "Name (CN)", group: "Names" },
    franchise_name_roman: { label: "Name (Romaji)", group: "Names" },
    franchise_name_jp: { label: "Name (JP)", group: "Names" },
    franchise_name_alt: { label: "Name (Alt)", group: "Names" },
    // Comma-joined multi-select of FRANCHISE_TYPES.
    franchise_type: {
      label: "Franchise Type",
      control: "tags",
      options: FRANCHISE_TYPES,
      group: "Classification",
    },
    // The viewer's own rating: nothing another record holds is theirs to copy.
    my_rating: { autofillable: false },
  },

  series: {
    series_name_en: { label: "Name (EN)", group: "Names" },
    series_name_cn: { label: "Name (CN)", group: "Names" },
    series_name_alt: { label: "Name (Alt)", group: "Names" },
    // The viewer's own rating: nothing another record holds is theirs to copy.
    my_rating: { autofillable: false },
  },

  // ---- Entity tabs -----------------------------------------------------
  // A studio, person or character is credited ON entries rather than being an
  // entry, and the Add page gives none of the three an "auto-fill from an
  // existing record" search — copying one studio onto another has no meaning
  // when a studio is little more than its names. Every field below is
  // therefore autofillable: false, which leaves these tabs defaults-only.

  studio: {
    name_en: { label: "Name (EN)", group: "Names", autofillable: false },
    my_rating: { autofillable: false },
    name_cn: { label: "Name (CN)", group: "Names", autofillable: false },
    name_jp: { label: "Name (JP)", group: "Names", autofillable: false },
    name_alt: { label: "Name (Alt)", group: "Names", autofillable: false },
    display_name_field: {
      label: "Display Name",
      control: "select",
      options: ENTITY_DISPLAY_NAME_OPTIONS,
      group: "Names",
      autofillable: false,
    },
    // Comma-separated text, as the form holds it ("Japan, China").
    countries: { label: "Countries", group: "Classification", autofillable: false },
    content_rating: {
      label: "Content rating",
      control: "select",
      options: CONTENT_RATING_OPTIONS,
      group: "Classification",
      autofillable: false,
    },
    logo_file: {
      label: "Logo File",
      control: "none",
      defaultable: false,
      autofillable: false,
      group: "Media",
    },
    logo_focus: {
      label: "Logo Focus",
      control: "none",
      defaultable: false,
      autofillable: false,
      group: "Media",
    },
    // Free text, not control: "date" — both columns take YYYY, YYYY-MM or
    // YYYY-MM-DD, which a native date picker cannot express. Same reason
    // release_date above is text.
    founded_date: {
      label: "Founded Date",
      control: "text",
      group: "Release",
      autofillable: false,
    },
    defunct_date: {
      label: "Defunct Date",
      control: "text",
      group: "Release",
      autofillable: false,
    },
    website_url: {
      label: "Website URL",
      control: "url",
      group: "Links",
      autofillable: false,
    },
    mal_id: { autofillable: false },
    mal_link: { autofillable: false },
    // Entered by hand; no source fills it.
    anilist_link: { autofillable: false },
    remark: { autofillable: false },
  },

  // The studio block minus mal_id/mal_link/anilist_link: a publisher has no MAL record.
  publisher: {
    name_en: { label: "Name (EN)", group: "Names", autofillable: false },
    my_rating: { autofillable: false },
    name_cn: { label: "Name (CN)", group: "Names", autofillable: false },
    name_jp: { label: "Name (JP)", group: "Names", autofillable: false },
    name_alt: { label: "Name (Alt)", group: "Names", autofillable: false },
    display_name_field: {
      label: "Display Name",
      control: "select",
      options: ENTITY_DISPLAY_NAME_OPTIONS,
      group: "Names",
      autofillable: false,
    },
    content_rating: {
      label: "Content rating",
      control: "select",
      options: CONTENT_RATING_OPTIONS,
      group: "Classification",
      autofillable: false,
    },
    country: { label: "Country", group: "Classification", autofillable: false },
    logo_file: {
      label: "Logo File",
      control: "none",
      defaultable: false,
      autofillable: false,
      group: "Media",
    },
    logo_focus: {
      label: "Logo Focus",
      control: "none",
      defaultable: false,
      autofillable: false,
      group: "Media",
    },
    // Free text for the same reason the studio columns are: YYYY, YYYY-MM and
    // YYYY-MM-DD are all legal, which a native date picker cannot express.
    founded_date: {
      label: "Founded Date",
      control: "text",
      group: "Release",
      autofillable: false,
    },
    defunct_date: {
      label: "Defunct Date",
      control: "text",
      group: "Release",
      autofillable: false,
    },
    website_url: {
      label: "Website URL",
      control: "url",
      group: "Links",
      autofillable: false,
    },
    remark: { autofillable: false },
  },

  person: {
    name_en: { label: "Name (EN)", group: "Names", autofillable: false },
    my_rating: { autofillable: false },
    // The role x scope matrix, drawn on /defaults with the form's own
    // PersonRoleMatrix. Always "on", like the repeaters.
    roles: {
      label: "Types & Scopes",
      control: "personRoles",
      group: "Classification",
      autofillable: false,
    },
    // Saved through /api/content-labels after the person, like an entry's
    // labels, which /defaults does not offer either.
    content_labels: { hidden: true },
    name_cn: { label: "Name (CN)", group: "Names", autofillable: false },
    name_jp: { label: "Name (JP)", group: "Names", autofillable: false },
    name_alt: { label: "Name (Alt)", group: "Names", autofillable: false },
    display_name_field: {
      label: "Display Name",
      control: "select",
      options: PERSON_DISPLAY_NAME_OPTIONS,
      group: "Names",
      autofillable: false,
    },
    gender: {
      label: "Gender",
      control: "select",
      options: PERSON_GENDERS,
      group: "Classification",
      autofillable: false,
    },
    content_rating: {
      label: "Content rating",
      control: "select",
      options: CONTENT_RATING_OPTIONS,
      group: "Classification",
      autofillable: false,
    },
    photo_file: {
      label: "Photo File",
      control: "none",
      defaultable: false,
      autofillable: false,
      group: "Media",
    },
    photo_focus: {
      label: "Photo Focus",
      control: "none",
      defaultable: false,
      autofillable: false,
      group: "Media",
    },
    // Entered by hand; no source fills it.
    anilist_link: { autofillable: false },
    remark: { autofillable: false },
  },

  character: {
    name_en: { label: "Name (EN)", group: "Names", autofillable: false },
    my_rating: { autofillable: false },
    name_cn: { label: "Name (CN)", group: "Names", autofillable: false },
    name_jp: { label: "Name (JP)", group: "Names", autofillable: false },
    name_alt: { label: "Name (Alt)", group: "Names", autofillable: false },
    display_name_field: {
      label: "Display Name",
      control: "select",
      options: ENTITY_DISPLAY_NAME_OPTIONS,
      group: "Names",
      autofillable: false,
    },
    // The character's own role, independent of any casting's role.
    role: {
      label: "Role",
      control: "select",
      options: CHARACTER_ROLES,
      group: "Classification",
      autofillable: false,
    },
    gender: {
      label: "Gender",
      control: "select",
      options: GENDERS,
      group: "Classification",
      autofillable: false,
    },
    // One vocabulary each, the same for every character - no scope.
    appearance: {
      label: "Appearance",
      control: "tags",
      source: { kind: "option", category: "Character Appearance" },
      group: "Classification",
      autofillable: false,
    },
    trait: {
      label: "Trait",
      control: "tags",
      source: { kind: "option", category: "Character Trait" },
      group: "Classification",
      autofillable: false,
    },
    photo_file: {
      label: "Photo File",
      control: "none",
      defaultable: false,
      autofillable: false,
      group: "Media",
    },
    photo_focus: {
      label: "Photo Focus",
      control: "none",
      defaultable: false,
      autofillable: false,
      group: "Media",
    },
    // Entered by hand; no source fills it.
    anilist_link: { autofillable: false },
    remark: { autofillable: false },
    // Where the character first turns up, in the work's own notation. Each
    // character's own, so never auto-filled from another record.
    first_mention: {
      label: "First Mention",
      control: "text",
      group: "First Appearances",
      autofillable: false,
    },
    first_appearance: {
      label: "First Appearance",
      control: "text",
      group: "First Appearances",
      autofillable: false,
    },
    first_encounter: {
      label: "First Encounter",
      control: "text",
      group: "First Appearances",
      autofillable: false,
    },
  },
};

// Every distinct {role, scope} pair a "person"-sourced field asks for, deduped.
// Fetched once at page load (one /api/person request per pair) rather than
// fetched-then-filtered like options, because PersonResponse does not carry
// role/scope — the API only knows how to filter server-side.
//
// Eleven descriptors, eleven pairs — none of them coincide any more. They used
// to: before the role collapse, anime and anime-movie shared one `anime`
// director scope, and manga's 原作 and 作畫 shared `manga_author`. Now that
// the scope IS the media type, every field asks for its own pair.
// fieldOptions.test.js pins the count, so a mistyped scope surfaces as a
// changed request count rather than as a dropdown that quietly comes back
// empty.
function collectPersonSources() {
  const groups = [COMMON_FIELD_META, ...Object.values(TYPE_FIELD_META)];
  const seen = new Map();
  for (const group of groups) {
    for (const meta of Object.values(group)) {
      if (meta.source?.kind === "person") {
        const key = `${meta.source.role}|${meta.source.scope || ""}`;
        if (!seen.has(key)) seen.set(key, meta.source);
      }
    }
  }
  return [...seen.values()];
}

export const PERSON_SOURCES = collectPersonSources();

// Every distinct media type a "publisher"-sourced field asks for, deduped.
// Fetched once at page load (one /api/publisher request per scope), for the
// reason PERSON_SOURCES gives: PublisherResponse carries `scopes`, but the
// picker wants the list already narrowed, and the API knows how to narrow it.
//
// Simpler than the person case: a publisher holds exactly one role, so the
// media type IS the whole key — there is no {role, scope} pair to build.
//
// An unscoped descriptor (COMMON_FIELD_META.publisher, the fallback no live
// type uses) is deliberately skipped rather than fetched unscoped: the
// unscoped endpoint answers with every publisher in the table, which is the
// cross-type suggestion leak this fan-out exists to remove.
function collectPublisherSources() {
  const groups = [COMMON_FIELD_META, ...Object.values(TYPE_FIELD_META)];
  const seen = new Set();
  for (const group of groups) {
    for (const meta of Object.values(group)) {
      if (meta.source?.kind === "publisher" && meta.source.scope) {
        seen.add(meta.source.scope);
      }
    }
  }
  return [...seen];
}

export const PUBLISHER_SOURCES = collectPublisherSources();

// The field sets auto-fill copies when nothing is configured. Lifted verbatim
// from the six applyXAutofill functions that used to live in Add.jsx, so
// behavior is unchanged out of the box. anime-movie is new — it had no
// auto-fill at all before.
export const BUILTIN_AUTOFILL = {
  anime: [
    "anime_name_en",
    "anime_name_cn",
    "anime_name_roman",
    "anime_name_jp",
    "anime_name_alt",
    "franchise_id",
    "series_id",
    "airing_type",
    "is_main",
    "genre_main",
    "genre_sub",
    "studio",
  ],
  "anime-movie": [
    "anime_movie_name_en",
    "anime_movie_name_cn",
    "anime_movie_name_roman",
    "anime_movie_name_jp",
    "anime_movie_name_alt",
    "franchise_id",
    "studio",
    "director",
    "genre_main",
    "genre_sub",
  ],
  movie: [
    "movie_name_en",
    "movie_name_cn",
    "movie_name_alt",
    "franchise_id",
    "series_id",
    "is_main",
    "release_status",
    "movie_type",
    "genre_main",
    "genre_sub",
  ],
  "tv-show": [
    "tv_name_en",
    "tv_name_cn",
    "tv_name_alt",
    "franchise_id",
    "series_id",
    "season_part",
    "is_main",
    "region",
    "imdb_link",
    "genre_main",
    "genre_sub",
  ],
  cartoon: [
    "cartoon_name_en",
    "cartoon_name_cn",
    "cartoon_name_alt",
    "franchise_id",
    "series_id",
    "airing_type",
    "is_main",
    "original_source",
    "season_part",
    "imdb_link",
    "genre_main",
    "genre_sub",
  ],
  manga: [
    "manga_name_cn",
    "manga_name_en",
    "manga_name_roman",
    "manga_name_jp",
    "manga_name_alt",
    "franchise_id",
    "series_id",
    "region",
    "is_main",
    "genre_main",
    "genre_sub",
  ],
  book: [
    "book_name_cn",
    "book_name_en",
    "book_name_roman",
    "book_name_jp",
    "book_name_alt",
    "franchise_id",
    "series_id",
    "region",
    "type",
    "is_main",
    "genre_main",
    "genre_sub",
  ],
  comic: [
    "comic_name_en",
    "comic_name_cn",
    "comic_name_alt",
    "franchise_id",
    "series_id",
    "publisher",
    "imprint",
    "continuity",
    "era",
    "comic_type",
    "genre_main",
    "genre_sub",
  ],
  game: [
    "game_name_cn",
    "game_name_en",
    "game_name_roman",
    "game_name_jp",
    "game_name_alt",
    "franchise_id",
    "series_id",
    "game_type",
    "is_main",
    "base_game_id",
    "release_status",
  ],
  "h-comic": [
    "region",
    "h_comic_name_cn",
    "h_comic_name_en",
    "h_comic_name_alt",
    "h_comic_name_jp",
    "h_comic_name_kr",
    "franchise_id",
    "series_id",
    "originality",
    "club",
    "illustrator",
    "mal_link",
  ],
  "h-game": [
    "h_game_name_cn",
    "h_game_name_en",
    "h_game_name_roman",
    "h_game_name_jp",
    "h_game_name_alt",
    "franchise_id",
    "series_id",
    "game_type",
    "is_main",
    "base_game_id",
    "release_status",
    "playstyle",
    "studio",
  ],
  hentai: [
    "hentai_name_cn",
    "hentai_name_en",
    "hentai_name_alt",
    "hentai_name_roman",
    "hentai_name_jp",
    "franchise_id",
    "series_id",
    "source_material",
    "originality",
    "studio",
    "mal_link",
    "anidb_link",
  ],
  franchise: [],
  series: [],
};

// Order sections appear in on the /defaults page. Anything unlisted sorts last.
export const GROUP_ORDER = [
  "Names",
  "Relations",
  "Classification",
  "Status",
  "Progress",
  "Ratings",
  "Release",
  "Schedule",
  "Credits",
  "Derivation",
  "Links",
  "Sources",
  "Flags",
  "Media",
  "Notes",
  "Other",
];
