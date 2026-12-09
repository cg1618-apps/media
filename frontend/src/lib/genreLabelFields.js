// Frontend: the three shared classification tags - Genre Main, Genre Sub and
// Label - as anime, anime-movie, movie, tv-show, cartoon, manga, book and
// comic carry them. Game carries only Label, under its own Genre / Theme, so
// it is not listed here.
//
// One list for the form component (components/forms/GenreLabelFields.jsx)
// and the field metadata (config/formFields/fieldMeta.js), so a field cannot
// be rendered on one and missing from the other. Every source carries the
// media type as its scope: an unscoped descriptor would offer a value scoped
// to manga on the movie form. A typed value not yet in the vocabulary is
// created by the server inside the save, scoped to the media type.
//
// GENRE_LABEL_TYPES names the types whose forms render GenreLabelFields. It
// says nothing about the detail pages: which of them draw the Genres card is
// each page's own choice (components/info/GenresCard.jsx).

export const GENRE_LABEL_TYPES = [
  "anime",
  "anime-movie",
  "movie",
  "tv-show",
  "cartoon",
  "manga",
  "book",
  "comic",
];

export const GENRE_LABEL_FIELDS = [
  { key: "genre_main", category: "Genre Main", label: "Genre Main", placeholder: "Select genres..." },
  { key: "genre_sub", category: "Genre Sub", label: "Genre Sub", placeholder: "Select sub-genres..." },
  { key: "label", category: "Label", label: "Label", placeholder: "Select labels..." },
];

/** The three form keys, for TagReplace (components/forms/TagReplace.jsx). */
export const GENRE_LABEL_KEYS = GENRE_LABEL_FIELDS.map(({ key }) => key);

/** The option source descriptor for one of the three fields on `mediaType`. */
export function genreLabelSource(mediaType, category) {
  return { kind: "option", category, scope: mediaType };
}
