// Frontend: what a pick in an Add tab's external search writes into the form.
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import {
  blankOnlyPatch,
  externalPickPatch,
  pickConflict,
  makeEntityMalPick,
  makeExternalPick,
  makeIgdbPick,
  makeMalPick,
  personNamesTaken,
  westernName,
  makeTmdbPick,
  toIntId,
  toStringId,
} from "./externalPick";

const MAL_SPEC = {
  source: "MAL",
  idField: "mal_id",
  cast: toIntId,
  linkField: "mal_link",
  nameField: "anime_name_roman",
};

const FRIEREN = {
  external_id: "52991",
  link: "https://myanimelist.net/anime/52991",
  title: "Sousou no Frieren",
  title_alt: "Frieren: Beyond Journey's End",
};

/** Runs a pick handler against `form` through a setter, returning the result. */
function applyTo(form) {
  let state = form;
  const setter = (update) => {
    state = update(state);
  };
  return { setter, read: () => state };
}

describe("externalPickPatch", () => {
  it("writes an integer id, the link, and a blank name from the title", () => {
    const patch = externalPickPatch(
      { mal_id: "", mal_link: "", anime_name_roman: "" },
      FRIEREN,
      MAL_SPEC,
    );
    expect(patch).toEqual({
      mal_id: 52991,
      mal_link: "https://myanimelist.net/anime/52991",
      anime_name_roman: "Sousou no Frieren",
    });
  });

  it("never writes a name the admin typed", () => {
    const patch = externalPickPatch(
      { mal_id: "", mal_link: "", anime_name_roman: "Frieren" },
      FRIEREN,
      MAL_SPEC,
    );
    expect(patch).toEqual({ mal_id: 52991, mal_link: FRIEREN.link });
  });

  it("writes nothing - id, link or name - over a different id", () => {
    const form = { mal_id: 1, mal_link: "", anime_name_roman: "" };
    expect(externalPickPatch(form, FRIEREN, MAL_SPEC)).toEqual({});
    expect(pickConflict(form, FRIEREN, MAL_SPEC)).toBe("1");
  });

  it("writes nothing over a different link, even with the id blank", () => {
    const form = { mal_id: "", mal_link: "https://myanimelist.net/anime/1", anime_name_roman: "" };
    expect(externalPickPatch(form, FRIEREN, MAL_SPEC)).toEqual({});
    expect(pickConflict(form, FRIEREN, MAL_SPEC)).toBe("https://myanimelist.net/anime/1");
  });

  // The mirror of the two above: the same record already held is no conflict,
  // and the blank half is filled.
  it("fills a blank link when the id already matches the pick", () => {
    const form = { mal_id: 52991, mal_link: "", anime_name_roman: "Frieren" };
    expect(pickConflict(form, FRIEREN, MAL_SPEC)).toBeNull();
    expect(externalPickPatch(form, FRIEREN, MAL_SPEC)).toEqual({ mal_link: FRIEREN.link });
  });

  it("fills a blank id when the link already matches the pick, slug and all", () => {
    const form = {
      mal_id: "",
      mal_link: "https://myanimelist.net/anime/52991/Sousou_no_Frieren/",
      anime_name_roman: "",
    };
    expect(pickConflict(form, FRIEREN, MAL_SPEC)).toBeNull();
    expect(externalPickPatch(form, FRIEREN, MAL_SPEC)).toEqual({
      mal_id: 52991,
      anime_name_roman: "Sousou no Frieren",
    });
  });

  it("writes nothing but a blank name when the form holds the same record", () => {
    const form = { mal_id: 52991, mal_link: FRIEREN.link, anime_name_roman: "" };
    expect(externalPickPatch(form, FRIEREN, MAL_SPEC)).toEqual({
      anime_name_roman: "Sousou no Frieren",
    });
  });

  it("refuses a link-only form already linked elsewhere - a person", () => {
    const spec = { linkField: "mal_link", nameField: "name_jp", nameOf: (r) => r.title_alt };
    const pick = { external_id: "185", link: "https://myanimelist.net/people/185", title: "Hanazawa, Kana", title_alt: "花澤香菜" };
    const form = { mal_link: "https://myanimelist.net/people/9", name_jp: "" };
    expect(externalPickPatch(form, pick, spec)).toEqual({});
    expect(pickConflict(form, pick, spec)).toBe("https://myanimelist.net/people/9");
  });

  it("keeps a string id as a string (Open Library, IMDb)", () => {
    const patch = externalPickPatch(
      {},
      { external_id: "OL27448W", link: "https://openlibrary.org/works/OL27448W", title: "Dune" },
      { idField: "openlibrary_id", cast: toStringId, linkField: "openlibrary_link" },
    );
    expect(patch).toEqual({
      openlibrary_id: "OL27448W",
      openlibrary_link: "https://openlibrary.org/works/OL27448W",
    });
  });

  it("writes only the link when the form has no id field, and can name from title_alt", () => {
    const patch = externalPickPatch(
      { mal_link: "", name_jp: "" },
      { external_id: "185", link: "https://myanimelist.net/people/185", title: "Hanazawa, Kana", title_alt: "花澤香菜" },
      { linkField: "mal_link", nameField: "name_jp", nameOf: (r) => r.title_alt },
    );
    expect(patch).toEqual({ mal_link: "https://myanimelist.net/people/185", name_jp: "花澤香菜" });
  });

  it("casts an unparseable integer id to blank rather than NaN", () => {
    expect(toIntId("abc")).toBe("");
    expect(toIntId("119133")).toBe(119133);
  });
});

describe("makeExternalPick", () => {
  it("merges the patch and toasts which record it linked", () => {
    const showToast = vi.fn();
    const { setter, read } = applyTo({ mal_id: "", mal_link: "", anime_name_roman: "", other: 1 });

    makeExternalPick(setter, showToast, MAL_SPEC)(FRIEREN);

    expect(read()).toEqual({
      mal_id: 52991,
      mal_link: FRIEREN.link,
      anime_name_roman: "Sousou no Frieren",
      other: 1,
    });
    expect(showToast).toHaveBeenCalledWith("success", "Linked to MAL: Sousou no Frieren");
  });

  it("leaves a form linked elsewhere alone and says how to link another", () => {
    const showToast = vi.fn();
    const form = { mal_id: 1, mal_link: "https://myanimelist.net/anime/1", anime_name_roman: "" };
    const { setter, read } = applyTo(form);

    makeExternalPick(setter, showToast, MAL_SPEC)(FRIEREN);

    expect(read()).toEqual(form);
    expect(showToast).toHaveBeenCalledWith(
      "warning",
      "Already linked to MAL 1 - clear it first to link another.",
    );
  });
});

describe("makeTmdbPick", () => {
  const MATRIX = {
    external_id: "movie/603",
    link: "https://www.themoviedb.org/movie/603",
    title: "The Matrix",
  };
  const resolveUrl = (ref) => `/api/movies/tmdb-imdb-id?ref=${encodeURIComponent(ref)}`;
  const blank = () => ({ imdb_id: "", imdb_link: "", movie_name_en: "" });

  beforeEach(() => {
    vi.stubGlobal("fetch", vi.fn());
  });

  it("resolves the ref, then writes the IMDb id and link", async () => {
    global.fetch.mockResolvedValue({
      ok: true,
      status: 200,
      json: () =>
        Promise.resolve({ imdb_id: "tt0133093", imdb_link: "https://www.imdb.com/title/tt0133093/" }),
    });
    const showToast = vi.fn();
    const { setter, read } = applyTo(blank());

    await makeTmdbPick(setter, showToast, { resolveUrl, nameField: "movie_name_en" })(MATRIX);

    expect(global.fetch).toHaveBeenCalledWith(
      "/api/movies/tmdb-imdb-id?ref=movie%2F603",
      expect.objectContaining({ credentials: "include" }),
    );
    expect(read()).toEqual({
      imdb_id: "tt0133093",
      imdb_link: "https://www.imdb.com/title/tt0133093/",
      movie_name_en: "The Matrix",
    });
    expect(showToast).toHaveBeenCalledWith("success", expect.stringMatching(/^Linked to TMDB: The Matrix/));
  });

  it("writes only the link for a form that keeps no id field - a person", async () => {
    global.fetch.mockResolvedValue({
      ok: true,
      status: 200,
      json: () =>
        Promise.resolve({ imdb_id: "nm0000206", imdb_link: "https://www.imdb.com/name/nm0000206/" }),
    });
    const showToast = vi.fn();
    const { setter, read } = applyTo({ imdb_link: "", name_en: "", name_jp: "キアヌ" });
    const KEANU = {
      external_id: "person/6384",
      link: "https://www.themoviedb.org/person/6384",
      title: "Keanu Reeves",
    };

    await makeTmdbPick(setter, showToast, {
      resolveUrl: (ref) => `/api/person/tmdb-imdb-id?ref=${encodeURIComponent(ref)}`,
      idField: null,
      nameField: "name_en",
    })(KEANU);

    expect(read()).toEqual({
      imdb_link: "https://www.imdb.com/name/nm0000206/",
      name_en: "Keanu Reeves",
      name_jp: "キアヌ",
    });
  });

  it("leaves a form holding a different IMDb id alone and says so", async () => {
    global.fetch.mockResolvedValue({
      ok: true,
      status: 200,
      json: () =>
        Promise.resolve({ imdb_id: "tt0133093", imdb_link: "https://www.imdb.com/title/tt0133093/" }),
    });
    const showToast = vi.fn();
    const form = { imdb_id: "tt0000001", imdb_link: "", movie_name_en: "" };
    const { setter, read } = applyTo(form);

    await makeTmdbPick(setter, showToast, { resolveUrl, nameField: "movie_name_en" })(MATRIX);

    expect(read()).toEqual(form);
    expect(showToast).toHaveBeenCalledWith(
      "warning",
      "Already linked to IMDb tt0000001 - clear it first to link another.",
    );
  });

  it("fills the blank link when the form already holds the resolved IMDb id", async () => {
    global.fetch.mockResolvedValue({
      ok: true,
      status: 200,
      json: () =>
        Promise.resolve({ imdb_id: "tt0133093", imdb_link: "https://www.imdb.com/title/tt0133093/" }),
    });
    const showToast = vi.fn();
    const { setter, read } = applyTo({ imdb_id: "tt0133093", imdb_link: "", movie_name_en: "Matrix" });

    await makeTmdbPick(setter, showToast, { resolveUrl, nameField: "movie_name_en" })(MATRIX);

    expect(read()).toEqual({
      imdb_id: "tt0133093",
      imdb_link: "https://www.imdb.com/title/tt0133093/",
      movie_name_en: "Matrix",
    });
    expect(showToast).toHaveBeenCalledWith("success", expect.stringMatching(/^Linked to TMDB/));
  });

  it("writes nothing on a 404 and shows its detail as an error", async () => {
    const detail = "TMDB has no IMDb id for movie/603. Enter the IMDb link by hand.";
    global.fetch.mockResolvedValue({
      ok: false,
      status: 404,
      json: () => Promise.resolve({ detail }),
    });
    const showToast = vi.fn();
    const setter = vi.fn();

    await makeTmdbPick(setter, showToast, { resolveUrl, nameField: "movie_name_en" })(MATRIX);

    expect(setter).not.toHaveBeenCalled();
    expect(showToast).toHaveBeenCalledWith("error", detail);
  });

  it("writes nothing on a 502 and tells the admin to paste the link", async () => {
    global.fetch.mockResolvedValue({
      ok: false,
      status: 502,
      json: () => Promise.resolve({ detail: "TMDB is unreachable." }),
    });
    const showToast = vi.fn();
    const setter = vi.fn();

    await makeTmdbPick(setter, showToast, { resolveUrl, nameField: "movie_name_en" })(MATRIX);

    expect(setter).not.toHaveBeenCalled();
    expect(showToast).toHaveBeenCalledWith(
      "error",
      "TMDB is unreachable. Enter the IMDb link by hand.",
    );
  });
});

describe("blankOnlyPatch", () => {
  it("fills null, undefined, empty and whitespace fields, and nothing else", () => {
    const form = {
      a: null,
      b: undefined,
      c: "",
      d: "  ",
      typed: "Mine",
      zero: 0,
      status: "Not Yet Aired",
    };
    const prefill = {
      a: 1,
      b: 2,
      c: 3,
      d: 4,
      e: 5,
      typed: "MAL's",
      zero: 12,
      status: "Finished Airing",
    };
    expect(blankOnlyPatch(form, prefill)).toEqual({ a: 1, b: 2, c: 3, d: 4, e: 5 });
  });

  // An anime movie's release type: MAL's ONA replaces the Cinema a new form
  // starts with, and the mirror - a form the admin set to ONA - keeps it.
  it("replaces an untouched Cinema release type with MAL's, never a chosen one", () => {
    const defaults = { release_type: "Cinema", release_status: "Not Released" };
    const prefill = {
      release_type: "ONA",
      release_date_jp: "2024-07-01",
      release_date_tw: "2024-07-01",
    };
    expect(blankOnlyPatch({ ...defaults }, prefill, defaults)).toEqual(prefill);
    expect(
      blankOnlyPatch({ ...defaults, release_type: "ONA" }, { release_type: "Cinema" }, defaults),
    ).toEqual({});
    expect(blankOnlyPatch({ ...defaults }, { release_type: "Other" }, defaults)).toEqual({
      release_type: "Other",
    });
  });

  it("never writes a blank prefill value", () => {
    expect(blankOnlyPatch({ a: "" }, { a: "  ", b: null })).toEqual({});
  });

  it("treats a field still at its default as unfilled, and a changed one as typed", () => {
    const defaults = { status: "Not Yet Aired", ep: 0, kept: "Default" };
    const form = { status: "Not Yet Aired", ep: 0, kept: "Changed" };
    const prefill = { status: "Finished Airing", ep: 28, kept: "MAL's" };
    expect(blankOnlyPatch(form, prefill, defaults)).toEqual({
      status: "Finished Airing",
      ep: 28,
    });
  });
});

describe("makeMalPick", () => {
  const prefillUrl = (id) => `/api/anime/mal-prefill/${id}`;
  const PREFILL = {
    anime_name_en: "Frieren: Beyond Journey's End",
    anime_name_jp: "葬送のフリーレン",
    ep_total: 28,
    studio: "Madhouse",
  };
  const blank = () => ({
    mal_id: "",
    mal_link: "",
    anime_name_roman: "",
    anime_name_en: "",
    anime_name_jp: "",
    ep_total: "",
    studio: "",
  });

  function answer(body, { ok = true, status = 200 } = {}) {
    global.fetch.mockResolvedValue({ ok, status, json: () => Promise.resolve(body) });
  }

  beforeEach(() => {
    vi.stubGlobal("fetch", vi.fn());
  });

  it("links at once, then fills only the fields still blank", async () => {
    answer(PREFILL);
    const showToast = vi.fn();
    const { setter, read } = applyTo({ ...blank(), studio: "Typed Studio" });

    await makeMalPick(setter, showToast, { nameField: "anime_name_roman", prefillUrl })(FRIEREN);

    expect(global.fetch).toHaveBeenCalledWith(
      "/api/anime/mal-prefill/52991",
      expect.objectContaining({ credentials: "include" }),
    );
    expect(read()).toEqual({
      mal_id: 52991,
      mal_link: FRIEREN.link,
      anime_name_roman: "Sousou no Frieren",
      anime_name_en: "Frieren: Beyond Journey's End",
      anime_name_jp: "葬送のフリーレン",
      ep_total: 28,
      studio: "Typed Studio",
    });
    expect(showToast).toHaveBeenCalledWith(
      "success",
      "Linked to MAL: Sousou no Frieren (3 fields filled)",
    );
  });

  it("drops a response that arrives after the admin picked again", async () => {
    let resolveFetch;
    global.fetch.mockReturnValue(
      new Promise((resolve) => {
        resolveFetch = resolve;
      }),
    );
    const showToast = vi.fn();
    const { setter, read } = applyTo(blank());

    const pending = makeMalPick(setter, showToast, {
      nameField: "anime_name_roman",
      prefillUrl,
    })(FRIEREN);
    // A second pick lands before the first one's details come back.
    setter((form) => ({ ...form, mal_id: 1, mal_link: "https://myanimelist.net/anime/1" }));
    resolveFetch({ ok: true, status: 200, json: () => Promise.resolve(PREFILL) });
    await pending;

    expect(read().mal_id).toBe(1);
    expect(read().anime_name_en).toBe("");
    expect(read().studio).toBe("");
    expect(showToast).not.toHaveBeenCalled();
  });

  it("keeps the id and link when the details fail to load", async () => {
    answer({ detail: "MyAnimeList (Tenrai) is unreachable." }, { ok: false, status: 502 });
    const showToast = vi.fn();
    const { setter, read } = applyTo(blank());

    await makeMalPick(setter, showToast, { nameField: "anime_name_roman", prefillUrl })(FRIEREN);

    expect(read()).toEqual({
      ...blank(),
      mal_id: 52991,
      mal_link: FRIEREN.link,
      anime_name_roman: "Sousou no Frieren",
    });
    expect(showToast).toHaveBeenCalledWith(
      "error",
      "Linked to MAL: Sousou no Frieren, but its details could not be loaded. MyAnimeList (Tenrai) is unreachable.",
    );
  });

  it("does nothing - no prefill fetched - when the form holds a different MAL id", async () => {
    const showToast = vi.fn();
    const form = { ...blank(), mal_id: 1, mal_link: "https://myanimelist.net/anime/1" };
    const { setter, read } = applyTo(form);

    await makeMalPick(setter, showToast, { nameField: "anime_name_roman", prefillUrl })(FRIEREN);

    expect(global.fetch).not.toHaveBeenCalled();
    expect(read()).toEqual(form);
    expect(showToast).toHaveBeenCalledWith(
      "warning",
      "Already linked to MAL 1 - clear it first to link another.",
    );
  });

  it("says so when every field was already filled", async () => {
    answer({ studio: "Madhouse" });
    const showToast = vi.fn();
    const { setter } = applyTo({ ...blank(), studio: "Typed Studio" });

    await makeMalPick(setter, showToast, { nameField: "anime_name_roman", prefillUrl })(FRIEREN);

    expect(showToast).toHaveBeenCalledWith(
      "success",
      "Linked to MAL: Sousou no Frieren (no blank field to fill)",
    );
  });

  it("writes no name without a nameField - h-comic has no Romaji column", async () => {
    answer({ anime_name_jp: "葬送のフリーレン" });
    const { setter, read } = applyTo(blank());

    await makeMalPick(setter, vi.fn(), { prefillUrl })(FRIEREN);

    expect(read()).toMatchObject({
      mal_id: 52991,
      mal_link: FRIEREN.link,
      anime_name_roman: "",
      anime_name_jp: "葬送のフリーレン",
    });
  });
});


describe("westernName", () => {
  it("turns MAL's family-first name around", () => {
    expect(westernName("Hanazawa, Kana")).toBe("Kana Hanazawa");
  });
  it.each(["Kana", "Lee, Jr., John", ""])("leaves %j as MAL wrote it", (name) => {
    expect(westernName(name)).toBe(name);
  });
});

describe("makeEntityMalPick", () => {
  const KANA = {
    external_id: "185",
    link: "https://myanimelist.net/people/185",
    title: "Hanazawa, Kana",
    title_alt: "花澤香菜",
  };

  it("fills the link, the JP name and a blank EN name in western order", async () => {
    const showToast = vi.fn();
    const { setter, read } = applyTo({ mal_link: "", name_en: "", name_jp: "" });
    await makeEntityMalPick(setter, showToast)(KANA);
    expect(read()).toMatchObject({
      mal_link: KANA.link,
      name_jp: "花澤香菜",
      name_en: "Kana Hanazawa",
    });
    expect(showToast).toHaveBeenCalledWith("success", "Linked to MAL: Hanazawa, Kana");
  });

  it("keeps a typed EN name", async () => {
    const { setter, read } = applyTo({ mal_link: "", name_en: "Kana", name_jp: "" });
    await makeEntityMalPick(setter, vi.fn())(KANA);
    expect(read().name_en).toBe("Kana");
  });

  it("skips the EN name with a warning when the four names are taken", async () => {
    const showToast = vi.fn();
    const takenBy = vi.fn(async (form) => form.name_en === "Kana Hanazawa");
    const { setter, read } = applyTo({ mal_link: "", name_en: "", name_jp: "" });
    await makeEntityMalPick(setter, showToast, { takenBy })(KANA);
    expect(read().name_en).toBe("");
    expect(read().name_jp).toBe("花澤香菜");
    expect(showToast).toHaveBeenCalledWith(
      "warning",
      expect.stringContaining('"Kana Hanazawa" was not filled'),
    );
  });
});

describe("personNamesTaken", () => {
  afterEach(() => vi.unstubAllGlobals());
  const people = [{ name_en: "Kana Hanazawa", name_cn: null, name_jp: "花澤香菜", name_alt: null }];

  beforeEach(() => {
    vi.stubGlobal(
      "fetch",
      vi.fn(() => Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve(people) })),
    );
  });

  it("is true when another person holds all four names", async () => {
    await expect(
      personNamesTaken({ name_en: "Kana Hanazawa", name_cn: "", name_jp: "花澤香菜", name_alt: " " }),
    ).resolves.toBe(true);
  });

  it("is false when any one of the four differs", async () => {
    await expect(
      personNamesTaken({ name_en: "Kana Hanazawa", name_cn: "花澤香菜", name_jp: "花澤香菜" }),
    ).resolves.toBe(false);
  });
});

describe("makeIgdbPick", () => {
  const namesUrl = (id) => `/api/game/igdb-names/${id}`;
  const WITCHER = {
    external_id: "1942",
    link: "https://www.igdb.com/games/the-witcher-3-wild-hunt",
    title: "The Witcher 3: Wild Hunt",
  };
  const spec = {
    namesUrl,
    nameField: "game_name_en",
    cnField: "game_name_cn",
    jpField: "game_name_jp",
  };
  const blank = () => ({
    igdb_id: "",
    igdb_link: "",
    game_name_en: "",
    game_name_cn: "",
    game_name_jp: "",
  });

  function answer(body, { ok = true, status = 200 } = {}) {
    global.fetch.mockResolvedValue({ ok, status, json: () => Promise.resolve(body) });
  }

  beforeEach(() => {
    vi.stubGlobal("fetch", vi.fn());
  });

  it("links, then fills the blank CN and JP names and says which", async () => {
    answer({ name_cn: "巫師3：狂獵", name_jp: "ウィッチャー3 ワイルドハント" });
    const showToast = vi.fn();
    const { setter, read } = applyTo(blank());

    await makeIgdbPick(setter, showToast, spec)(WITCHER);

    expect(global.fetch).toHaveBeenCalledWith(
      "/api/game/igdb-names/1942",
      expect.objectContaining({ credentials: "include" }),
    );
    expect(read()).toEqual({
      igdb_id: 1942,
      igdb_link: WITCHER.link,
      game_name_en: "The Witcher 3: Wild Hunt",
      game_name_cn: "巫師3：狂獵",
      game_name_jp: "ウィッチャー3 ワイルドハント",
    });
    expect(showToast).toHaveBeenCalledWith(
      "success",
      "Linked to IGDB: The Witcher 3: Wild Hunt (CN and JP names filled)",
    );
  });

  it("keeps a name the admin typed and fills only the other", async () => {
    answer({ name_cn: "巫師3：狂獵", name_jp: "ウィッチャー3" });
    const showToast = vi.fn();
    const { setter, read } = applyTo({ ...blank(), game_name_cn: "巫師3" });

    await makeIgdbPick(setter, showToast, spec)(WITCHER);

    expect(read().game_name_cn).toBe("巫師3");
    expect(read().game_name_jp).toBe("ウィッチャー3");
    expect(showToast).toHaveBeenCalledWith(
      "success",
      "Linked to IGDB: The Witcher 3: Wild Hunt (JP name filled)",
    );
  });

  it("says so when IGDB has neither name", async () => {
    answer({ name_cn: null, name_jp: null });
    const showToast = vi.fn();
    const { setter, read } = applyTo(blank());

    await makeIgdbPick(setter, showToast, spec)(WITCHER);

    expect(read().game_name_cn).toBe("");
    expect(read().game_name_jp).toBe("");
    expect(showToast).toHaveBeenCalledWith(
      "success",
      "Linked to IGDB: The Witcher 3: Wild Hunt (no CN or JP name filled)",
    );
  });

  it("keeps the link when the names fail to load", async () => {
    answer({ detail: "IGDB could not be reached." }, { ok: false, status: 502 });
    const showToast = vi.fn();
    const { setter, read } = applyTo(blank());

    await makeIgdbPick(setter, showToast, spec)(WITCHER);

    expect(read().igdb_id).toBe(1942);
    expect(read().game_name_cn).toBe("");
    expect(showToast).toHaveBeenCalledWith(
      "error",
      "Linked to IGDB: The Witcher 3: Wild Hunt, but its CN and JP names could not be loaded. IGDB could not be reached.",
    );
  });

  it("drops names that arrive after the admin picked another game", async () => {
    let resolveFetch;
    global.fetch.mockReturnValue(
      new Promise((resolve) => {
        resolveFetch = resolve;
      }),
    );
    const showToast = vi.fn();
    const { setter, read } = applyTo(blank());

    const pending = makeIgdbPick(setter, showToast, spec)(WITCHER);
    setter((form) => ({ ...form, igdb_id: 7, igdb_link: "https://www.igdb.com/games/other" }));
    resolveFetch({
      ok: true,
      status: 200,
      json: () => Promise.resolve({ name_cn: "巫師3：狂獵", name_jp: "x" }),
    });
    await pending;

    expect(read().game_name_cn).toBe("");
    expect(showToast).not.toHaveBeenCalled();
  });

  it("asks nothing when the form is linked to another IGDB game", async () => {
    const showToast = vi.fn();
    const form = { ...blank(), igdb_id: 7, igdb_link: "https://www.igdb.com/games/other" };
    const { setter, read } = applyTo(form);

    await makeIgdbPick(setter, showToast, spec)(WITCHER);

    expect(global.fetch).not.toHaveBeenCalled();
    expect(read()).toEqual(form);
    expect(showToast).toHaveBeenCalledWith(
      "warning",
      "Already linked to IGDB 7 - clear it first to link another.",
    );
  });
});
