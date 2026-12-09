// Frontend: the hentai form's credit and tag fields - which suggestion source
// each reads. A typed value not yet in its vocabulary is created by the
// server inside the save, under the field's role and scope.
//
// One list for the form and the defaults page, so a field cannot be offered
// from one source on one and another on the other. The director and the
// author carry their role AND their scope - `director|hentai` is the list
// their pickers offer. The author is h-comic's role, so the writer of the h-comic a
// hentai adapts is one person on both. A studio is unscoped,
// as every studio is. The three genres are h-comic's vocabularies, shared,
// and asked for under the hentai scope.
export const HENTAI_SOURCES = Object.freeze({
  studio: { kind: "studio" },
  director: { kind: "person", role: "director", scope: "hentai" },
  author: { kind: "person", role: "author", scope: "hentai" },
  h_genre_plot: { kind: "option", category: "H Genre Plot", scope: "hentai" },
  h_genre_appearance: { kind: "option", category: "H Genre Appearance", scope: "hentai" },
  h_genre_relation: { kind: "option", category: "H Genre Relation", scope: "hentai" },
});
