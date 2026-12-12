// Frontend: what a pick in an Add tab's external search writes into the form.
//
// ExternalSearchBox hands over one ExternalSearchResult row; these turn it
// into form fields. A pick writes the id, the link and a name only where the
// form holds none. A form already linked to a different record of that source
// is left alone and the admin is told to clear the link first: a pick never
// swaps one record for another. A MAL pick on anime, anime movie, manga,
// book, hentai or h-comic then asks the server for the rest of MAL's record (makeMalPick) and
// fills only the fields still blank. An IGDB pick on game or h-game asks
// the server for the CN and JP names IGDB holds (makeIgdbPick) and fills
// each only where blank. Everything else is the Fill pipeline's job (or,
// for a seiyuu or character, the create path's own MAL autofill).
import { flushSync } from "react-dom";

import { fetchJson } from "../api/client";
import { endpoints } from "../api/endpoints";

/** MAL, IGDB and Comic Vine ids are integers; a non-number writes nothing. */
export function toIntId(value) {
  const n = Number.parseInt(value, 10);
  return Number.isNaN(n) ? "" : n;
}

/** Open Library ("OL…W") and IMDb ("tt…") ids are strings. */
export function toStringId(value) {
  return value == null ? "" : String(value);
}

/**
 * A link reduced to what identifies the page: no scheme, "www.", query,
 * fragment or trailing slash, and lower case.
 */
function normalizedLink(link) {
  return String(link)
    .trim()
    .toLowerCase()
    .replace(/^https?:\/\//, "")
    .replace(/^www\./, "")
    .replace(/[?#].*$/, "")
    .replace(/\/+$/, "");
}

/**
 * Two links to the same page. One may extend the other by a path segment -
 * MAL's ".../anime/52991" and ".../anime/52991/Sousou_no_Frieren" are one
 * page.
 */
function sameLink(a, b) {
  const x = normalizedLink(a);
  const y = normalizedLink(b);
  return x === y || x.startsWith(`${y}/`) || y.startsWith(`${x}/`);
}

/**
 * What the form is already linked to, when that is a different record from
 * the pick: the id it holds, or else the link. Null when the form holds no id
 * or link of this source, or only ones that match the picked record.
 *
 * spec: as externalPickPatch's.
 */
export function pickConflict(form, result, spec) {
  const { idField, cast = toStringId, linkField } = spec;
  const heldId = idField ? form[idField] : null;
  if (!isBlankValue(heldId) && String(heldId) !== String(cast(result.external_id)))
    return String(heldId);
  const heldLink = linkField ? form[linkField] : null;
  if (!isBlankValue(heldLink) && result.link && !sameLink(heldLink, result.link))
    return String(heldLink);
  return null;
}

/** The toast for a pick that pickConflict refused. */
export function alreadyLinkedMessage(source, held) {
  return `Already linked to ${source} ${held} - clear it first to link another.`;
}

/**
 * The form patch for one pick: the id, the link and the name, each only where
 * the form holds none. Empty when the form is linked to a different record
 * (pickConflict) - then nothing, not even a blank name, is written.
 *
 * spec: { idField?, cast?, linkField, nameField?, nameOf? }
 * - `idField` is optional: person and character forms carry only the link,
 *   and the server derives the id from it.
 * - `nameOf(result)` picks the value for `nameField` (default: the title).
 */
export function externalPickPatch(form, result, spec) {
  if (pickConflict(form, result, spec)) return {};
  const { idField, cast = toStringId, linkField, nameField, nameOf } = spec;
  const patch = {};
  if (idField && isBlankValue(form[idField])) {
    const id = cast(result.external_id);
    if (!isBlankValue(id)) patch[idField] = id;
  }
  if (linkField && isBlankValue(form[linkField]) && result.link) {
    patch[linkField] = result.link;
  }
  if (nameField && !String(form[nameField] ?? "").trim()) {
    const name = (nameOf ? nameOf(result) : result.title) || "";
    if (name) patch[nameField] = name;
  }
  return patch;
}

/**
 * Applies one pick through `setter`. Answers what the form was already linked
 * to when that refused the pick (pickConflict), else null. flushSync applies
 * it at once, so the caller knows which before it toasts.
 */
function applyPick(setter, result, spec) {
  let held = null;
  flushSync(() => {
    setter((form) => {
      held = pickConflict(form, result, spec);
      return held ? form : { ...form, ...externalPickPatch(form, result, spec) };
    });
  });
  return held;
}

/** A pick handler: merges the patch through `setter` and confirms with a toast. */
export function makeExternalPick(setter, showToast, spec) {
  return (result) => {
    const held = applyPick(setter, result, spec);
    if (held) showToast("warning", alreadyLinkedMessage(spec.source, held));
    else showToast("success", `Linked to ${spec.source}: ${result.title}`);
  };
}

/**
 * A TMDB pick. Movie, TV show and cartoon rows are keyed by IMDb, not TMDB, so
 * the picked result's ref is resolved first (`resolveUrl(ref)` answers
 * {imdb_id, imdb_link}); only then are imdb_id and imdb_link written, under
 * externalPickPatch's rules - a form already holding a different IMDb id or
 * link is left alone. A 404 (TMDB has no IMDb id) or a 502 writes nothing and
 * says so. `idField` null writes the link alone - the person form, whose
 * imdb_id the server reads out of imdb_link.
 */
export function makeTmdbPick(
  setter,
  showToast,
  { resolveUrl, nameField, idField = "imdb_id" },
) {
  return async (result) => {
    let imdb;
    try {
      imdb = await fetchJson(resolveUrl(result.external_id));
    } catch (e) {
      const reason =
        e instanceof TypeError || !e?.message
          ? "Could not reach the TMDB lookup."
          : e.message;
      showToast(
        "error",
        /by hand/i.test(reason) ? reason : `${reason} Enter the IMDb link by hand.`,
      );
      return;
    }
    if (!imdb?.imdb_id) {
      showToast("error", "TMDB has no IMDb id for this title. Enter the IMDb link by hand.");
      return;
    }
    const linked = { ...result, external_id: imdb.imdb_id, link: imdb.imdb_link };
    const held = applyPick(setter, linked, {
      idField,
      cast: toStringId,
      linkField: "imdb_link",
      nameField,
    });
    if (held) showToast("warning", alreadyLinkedMessage("IMDb", held));
    else showToast("success", `Linked to TMDB: ${result.title} (${imdb.imdb_id})`);
  };
}

/** Blank for a prefill: null, undefined, or a string of only whitespace. */
export function isBlankValue(value) {
  return value == null || (typeof value === "string" && value.trim() === "");
}

/**
 * The part of `prefill` that lands on `form`: only the fields the admin has not
 * filled. A field is unfilled when it is blank, or when it still holds its
 * `defaults` value - a starting value such as anime's "Not Yet Aired" status
 * is not something the admin chose, and MAL's value is the better one.
 */
export function blankOnlyPatch(form, prefill, defaults = {}) {
  const patch = {};
  for (const [field, value] of Object.entries(prefill || {})) {
    if (isBlankValue(value)) continue;
    const current = form[field];
    if (isBlankValue(current) || current === defaults[field]) patch[field] = value;
  }
  return patch;
}

/**
 * A MAL pick for anime, anime movie, manga, book, hentai and h-comic. A form
 * already linked to a different MAL record is left alone, nothing is
 * fetched, and the admin is told to clear the link first. Otherwise the id,
 * link and romaji name (none without a `nameField`: h-comic) land at once, exactly as makeExternalPick writes them; then
 * `prefillUrl(id)` (GET /api/<type>/mal-prefill/{id}) is fetched and merged
 * into the fields the admin has not filled (blankOnlyPatch: blank, or still
 * at the type's `defaults` value) - a value the admin typed is never
 * replaced. A response that arrives after the admin picked something else
 * (the form's mal_id moved on) is dropped. A failed fetch keeps the id and
 * link, and says the details did not load.
 *
 * flushSync applies the merge before the toast, so the toast can say whether
 * the pick was still current and how many fields it filled.
 */
export function makeMalPick(setter, showToast, { nameField, prefillUrl, defaults }) {
  const spec = {
    source: "MAL",
    idField: "mal_id",
    cast: toIntId,
    linkField: "mal_link",
    nameField,
  };
  return async (result) => {
    const pickedId = toIntId(result.external_id);
    const held = applyPick(setter, result, spec);
    if (held) {
      showToast("warning", alreadyLinkedMessage("MAL", held));
      return;
    }

    let prefill;
    try {
      prefill = await fetchJson(prefillUrl(result.external_id));
    } catch (e) {
      const reason = e instanceof TypeError || !e?.message ? "" : ` ${e.message}`;
      showToast(
        "error",
        `Linked to MAL: ${result.title}, but its details could not be loaded.${reason}`,
      );
      return;
    }

    let filled = null;
    flushSync(() => {
      setter((form) => {
        if (form.mal_id !== pickedId) {
          filled = null;
          return form;
        }
        const patch = blankOnlyPatch(form, prefill, defaults);
        filled = Object.keys(patch).length;
        return filled ? { ...form, ...patch } : form;
      });
    });
    if (filled === null) return;
    const detail =
      filled === 0
        ? "no blank field to fill"
        : `${filled} field${filled === 1 ? "" : "s"} filled`;
    showToast("success", `Linked to MAL: ${result.title} (${detail})`);
  };
}

/**
 * An IGDB pick for game and h-game. The id, link and English name land at
 * once, exactly as makeExternalPick writes them; then `namesUrl(id)`
 * (GET /api/<game|h-game>/igdb-names/{id}) answers {name_cn, name_jp} - the
 * Traditional Chinese and Japanese names IGDB holds, either null - and each
 * goes into `cnField` / `jpField` only while that field is blank. One more
 * request on a pick, so the search itself stays lean.
 *
 * A form already linked to a different IGDB game is left alone and nothing
 * is fetched. Names that arrive after the admin picked something else (the
 * form's igdb_id moved on) are dropped. A failed fetch keeps the link and
 * says the names did not load. The toast says which names were filled.
 */
export function makeIgdbPick(setter, showToast, { namesUrl, nameField, cnField, jpField }) {
  const spec = {
    source: "IGDB",
    idField: "igdb_id",
    cast: toIntId,
    linkField: "igdb_link",
    nameField,
  };
  return async (result) => {
    const pickedId = toIntId(result.external_id);
    const held = applyPick(setter, result, spec);
    if (held) {
      showToast("warning", alreadyLinkedMessage("IGDB", held));
      return;
    }

    let names;
    try {
      names = await fetchJson(namesUrl(result.external_id));
    } catch (e) {
      const reason = e instanceof TypeError || !e?.message ? "" : ` ${e.message}`;
      showToast(
        "error",
        `Linked to IGDB: ${result.title}, but its CN and JP names could not be loaded.${reason}`,
      );
      return;
    }

    let filled = null;
    flushSync(() => {
      setter((form) => {
        if (form.igdb_id !== pickedId) {
          filled = null;
          return form;
        }
        const patch = blankOnlyPatch(form, {
          [cnField]: names?.name_cn,
          [jpField]: names?.name_jp,
        });
        filled = [cnField in patch && "CN", jpField in patch && "JP"].filter(Boolean);
        return filled.length ? { ...form, ...patch } : form;
      });
    });
    if (filled === null) return;
    const detail = filled.length
      ? `${filled.join(" and ")} name${filled.length === 1 ? "" : "s"} filled`
      : "no CN or JP name filled";
    showToast("success", `Linked to IGDB: ${result.title} (${detail})`);
  };
}

/**
 * MAL's family-first name ("Hanazawa, Kana") in western order ("Kana
 * Hanazawa"). A name with no comma, or with several, is returned as MAL wrote
 * it - there is no telling which part is which.
 */
export function westernName(name) {
  const parts = String(name ?? "").split(",");
  if (parts.length !== 2) return name;
  const [family, given] = parts.map((p) => p.trim());
  return family && given ? `${given} ${family}` : name;
}

const PERSON_NAME_COLUMNS = ["name_en", "name_cn", "name_jp", "name_alt"];

/** The four name columns as the database holds them: trimmed, blank as null. */
function personNameKey(person) {
  return JSON.stringify(PERSON_NAME_COLUMNS.map((c) => String(person[c] ?? "").trim() || null));
}

/**
 * Whether another person already holds exactly these four names, so the pick
 * does not turn the form into a copy of them. The table does not enforce it:
 * names are not unique, and Add's own check (refuse_known_name) is on the
 * first name. Read from the people list this viewer can see.
 */
export async function personNamesTaken(form) {
  const people = await fetchJson(endpoints.person.list());
  const wanted = personNameKey(form);
  return (people || []).some((p) => personNameKey(p) === wanted);
}

/**
 * The person and character MAL pick: the link and MAL's native name into a
 * blank name_jp (makeExternalPick's rules), then the result's name in western
 * order (westernName) into a blank name_en - no further request to MAL.
 * `takenBy(form)` (the person form's personNamesTaken) answers whether the
 * form with that EN name would hold another person's four names; then the EN
 * name is skipped and a yellow toast says so. A takenBy that fails skips it
 * too, as nothing then says the name is free.
 */
export function makeEntityMalPick(setter, showToast, { takenBy } = {}) {
  const spec = {
    source: "MAL",
    linkField: "mal_link",
    nameField: "name_jp",
    nameOf: (result) => result.title_alt,
  };
  return async (result) => {
    const held = applyPick(setter, result, spec);
    if (held) {
      showToast("warning", alreadyLinkedMessage(spec.source, held));
      return;
    }
    const name = westernName(result.title);
    let form;
    flushSync(() => {
      setter((f) => {
        form = f;
        return f;
      });
    });
    if (name && !String(form?.name_en ?? "").trim()) {
      let taken = false;
      if (takenBy) {
        try {
          taken = await takenBy({ ...form, name_en: name });
        } catch {
          taken = true;
        }
      }
      if (taken) {
        showToast(
          "warning",
          `Linked to MAL: ${result.title}. The English name "${name}" was not filled: ` +
            "another person already has these names, or they could not be checked.",
        );
        return;
      }
      setter((f) => (String(f.name_en ?? "").trim() ? f : { ...f, name_en: name }));
    }
    showToast("success", `Linked to MAL: ${result.title}`);
  };
}
