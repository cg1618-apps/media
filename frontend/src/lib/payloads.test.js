import { describe, expect, it } from "vitest";

import {
  buildAnimeMoviePayload,
  buildAnimePayload,
  parseSeasonPart,
  buildCreditsPayload,
  cartoonFieldsPayload,
  comicFieldsPayload,
  creditsResponseToForm,
  gameFieldsPayload,
  hComicFieldsPayload,
  hGameFieldsPayload,
  hentaiFieldsPayload,
  mangaFieldsPayload,
  movieFieldsPayload,
  bookFieldsPayload,
  tvShowFieldsPayload,
} from "./payloads";

describe("source rows in the payload", () => {
  it("drops rows with a blank name", () => {
    const payload = buildAnimePayload({
      sources: [
        { kind: "access", bucket: "other", name: "  ", url: "x" },
        { kind: "access", bucket: "other", name: "Keep", url: "y" },
      ],
    });
    expect(payload.sources).toEqual([
      { kind: "access", bucket: "other", name: "Keep", url: "y", available: null },
    ]);
  });

  it("keeps two rows that share a name", () => {
    const payload = buildAnimePayload({
      sources: [
        { kind: "access", bucket: "other", name: "Same", url: "a" },
        { kind: "access", bucket: "other", name: "Same", url: "b" },
      ],
    });
    expect(payload.sources).toHaveLength(2);
  });
});

// serialization_platform is a TAG_FIELD on manga AND book (app/utils/
// credit_roles.py) and the book response already exposes it, so the book
// form has to be able to write it too - otherwise the field is readable and
// unwritable.
describe("book serialization_platform", () => {
  it("is sent to the credits endpoint as a tag", () => {
    const payload = buildCreditsPayload("book", {
      serialization_platform: "Kakuyomu, Narou",
    });
    expect(payload.tags.serialization_platform).toEqual(["Kakuyomu", "Narou"]);
  });

  it("comes back out of a credits response", () => {
    const form = creditsResponseToForm("book", {
      tags: { serialization_platform: ["Kakuyomu"] },
    });
    expect(form.serialization_platform).toBe("Kakuyomu");
  });
});

// Genre Main, Genre Sub and Label are TAG_FIELDS on seven types besides
// anime (lib/genreLabelFields.js). The map entry is what both writes them and
// prefills them on Modify, so one missing type is a field that saves nothing.
describe("manga genre and label tags", () => {
  it("are sent to the credits endpoint under their own keys", () => {
    const payload = buildCreditsPayload("manga", {
      genre_main: "Action, Drama",
      genre_sub: "Isekai",
      label: "必看",
    });
    expect(payload.tags).toEqual({
      genre_main: ["Action", "Drama"],
      genre_sub: ["Isekai"],
      label: ["必看"],
    });
  });

  it("come back out of a credits response, blank when the entry has none", () => {
    const form = creditsResponseToForm("manga", {
      tags: { genre_main: ["Action"], label: ["必看", "神作"] },
    });
    expect(form.genre_main).toBe("Action");
    expect(form.genre_sub).toBe("");
    expect(form.label).toBe("必看, 神作");
  });

  it("are mapped on every type that carries them, and not on h-comic", () => {
    for (const type of ["anime-movie", "movie", "tv-show", "cartoon", "manga", "book", "comic"]) {
      const { tags } = buildCreditsPayload(type, { genre_main: "", genre_sub: "", label: "" });
      expect(Object.keys(tags)).toEqual(["genre_main", "genre_sub", "label"]);
    }
    const { tags } = buildCreditsPayload("h-comic", { genre_main: "Action", label: "x" });
    expect(tags).toEqual({});
  });
});

// The publisher_tw / comic_publisher vocabularies are retired: every type's
// publisher field is now a `publisher` CREDIT resolving to a Publisher row,
// the way game's already was. A form still posting it as a tag writes to a
// vocabulary that no longer exists, which is a 422 on save.
describe("the publisher field posts a credit, not a tag", () => {
  it.each([
    ["anime", "distributor_tw"],
    // anime-movie shares anime's sheet header, distributor_tw, and got the
    // field for the first time in this migration.
    ["anime-movie", "distributor_tw"],
    ["manga", "publisher_tw"],
    ["book", "publisher_tw"],
    ["comic", "publisher"],
  ])("sends %s's %s under the publisher role", (mediaType, field) => {
    const payload = buildCreditsPayload(mediaType, { [field]: "木棉花, 東立" });
    expect(payload.credits.publisher).toEqual(["木棉花", "東立"]);
    expect(payload.tags.publisher_tw).toBeUndefined();
    expect(payload.tags.comic_publisher).toBeUndefined();
  });

  it.each([
    ["anime", "distributor_tw"],
    ["anime-movie", "distributor_tw"],
    ["manga", "publisher_tw"],
    ["book", "publisher_tw"],
    ["comic", "publisher"],
  ])("reads %s's %s back out of the credits half", (mediaType, field) => {
    const form = creditsResponseToForm(mediaType, {
      credits: { publisher: ["木棉花"] },
    });
    expect(form[field]).toBe("木棉花");
  });

  // Comic carried BOTH vocabularies; only one publisher field survives.
  it("leaves comic with no publisher_tw field at all", () => {
    const form = creditsResponseToForm("comic", { credits: {}, tags: {} });
    expect(form).not.toHaveProperty("publisher_tw");
  });
});

// The IGDB numeric id is Fill's only handle on a game, and the public
// www.igdb.com link the picker stores carries a slug rather than the id - so
// the id the admin picked has to travel in the payload of its own accord.
describe("game copies", () => {
  it("carry the sale price, its currency and the hours played", () => {
    const { copies } = gameFieldsPayload({
      copies: [
        { storefront: "Steam", sell_price: "7.5", sell_currency: "EUR", hours_played: "12.5" },
        { storefront: "GOG", sell_price: "", sell_currency: "", hours_played: "" },
      ],
    });
    expect(copies[0]).toMatchObject({ sell_price: 7.5, sell_currency: "EUR", hours_played: 12.5 });
    expect(copies[1]).toMatchObject({ sell_price: null, sell_currency: null, hours_played: null });
  });
});

describe("game igdb_id", () => {
  it("is sent alongside the link", () => {
    const payload = gameFieldsPayload({
      igdb_id: "119133",
      igdb_link: "https://www.igdb.com/games/elden-ring",
    });
    expect(payload.igdb_id).toBe(119133);
    expect(payload.igdb_link).toBe("https://www.igdb.com/games/elden-ring");
  });

  it("is null when the form never got one", () => {
    expect(gameFieldsPayload({ igdb_id: "" }).igdb_id).toBeNull();
  });
});

// The Steam appid is typed in beside the store link, so a game IGDB has no
// external_games row for can still be identified by hand.
describe("game steam_appid", () => {
  it("is sent alongside the link", () => {
    const payload = gameFieldsPayload({
      steam_appid: "1245620",
      steam_link: "https://store.steampowered.com/app/1245620/",
    });
    expect(payload.steam_appid).toBe(1245620);
    expect(payload.steam_link).toBe(
      "https://store.steampowered.com/app/1245620/",
    );
  });

  it("is null when the form never got one", () => {
    expect(gameFieldsPayload({ steam_appid: "" }).steam_appid).toBeNull();
  });
});

// The three completion axes carry a vocabulary, not a boolean: "" is still
// "unknown", and "Inapplicable" says the game has none to find.
describe("game completion flags", () => {
  it("sends all three as vocabulary strings", () => {
    const payload = gameFieldsPayload({
      all_endings: "Yes",
      all_achievements: "No",
      all_collected: "Inapplicable",
    });
    expect(payload.all_endings).toBe("Yes");
    expect(payload.all_achievements).toBe("No");
    expect(payload.all_collected).toBe("Inapplicable");
  });

  it("sends an unanswered axis as null, not as a No", () => {
    const payload = gameFieldsPayload({ all_endings: "" });
    expect(payload.all_endings).toBeNull();
  });
});

// Not a completion flag: this one decides whether Steam may write playtime
// and achievements earned over what is already there.
describe("steam progress sync", () => {
  it("sends the lock as a tristate boolean", () => {
    expect(gameFieldsPayload({ steam_progress_sync: "false" }).steam_progress_sync).toBe(false);
    expect(gameFieldsPayload({ steam_progress_sync: "true" }).steam_progress_sync).toBe(true);
    expect(gameFieldsPayload({ steam_progress_sync: "" }).steam_progress_sync).toBeNull();
  });
});

describe("h-comic payloads", () => {
  it("sends each credit and tag under its own key", () => {
    const body = buildCreditsPayload("h-comic", {
      illustrator: "A, B",
      author: "",
      club: "Circle",
      original_source: "Toomics",
      h_genre_plot: "x",
      h_genre_appearance: undefined,
      h_genre_relation: "y, z",
    });
    expect(body.credits).toEqual({ illustrator: ["A", "B"], author: [], club: ["Circle"] });
    expect(body.tags).toEqual({
      original_source: ["Toomics"],
      h_genre_plot: ["x"],
      h_genre_relation: ["y", "z"],
    });
  });

  it("keeps a fractional chapters behind", () => {
    const body = hComicFieldsPayload({ region: "KR", h_comic_name_en: "T", ch_behind: "2.5" });
    expect(body.ch_behind).toBe(2.5);
  });

  it("builds the entry body without the group order the detail page owns", () => {
    const body = hComicFieldsPayload({
      region: "KR",
      h_comic_name_en: "T",
      ch_total: "12",
      ch_behind: "",
      page_fin: "",
      reading_status: "",
      sources: [{ name: " Site ", url: "" }],
    });
    expect(body.region).toBe("KR");
    expect(body.ch_total).toBe(12);
    expect(body.ch_behind).toBeNull();
    expect(body.page_fin).toBeNull();
    expect(body.reading_status).toBe("Might Read");
    expect(body.sources).toEqual([
      { kind: "access", bucket: "other", name: "Site", url: null, available: null },
    ]);
    expect("highlight_group_order" in body).toBe(false);
  });
});

describe("h-game payloads", () => {
  it("sends the developer credit and the five tag fields under their own keys", () => {
    const body = buildCreditsPayload("h-game", {
      studio: "Studio A",
      h_game_genre: "RPG, Puzzle",
      h_game_theme: "",
      // Game's own genre key is not an h-game field.
      game_genre: "Wrong",
      h_genre_plot: "x",
      h_genre_appearance: undefined,
      h_genre_relation: "y",
      // Game-only fields an h-game form never holds are not read.
      publisher: "P",
      director: "D",
    });
    expect(body.credits).toEqual({ studio: ["Studio A"] });
    expect(body.tags).toEqual({
      h_game_genre: ["RPG", "Puzzle"],
      h_game_theme: [],
      h_genre_plot: ["x"],
      h_genre_relation: ["y"],
    });
  });

  it("keeps an unrecorded list null and an empty one []", () => {
    const body = hGameFieldsPayload({
      dialogue_audio: null,
      h_presentation: [],
      platform: undefined,
    });
    expect(body.dialogue_audio).toBeNull();
    expect(body.h_presentation).toEqual([]);
    expect(body.platform).toBeNull();
  });

  it("sends a list in vocabulary order", () => {
    const body = hGameFieldsPayload({
      platform: ["Other", "Steam"],
      h_presentation: ["直接互動", "靜態"],
      dialogue_audio: ["H場景", "一般對話"],
      art_style: ["Live-action", "2D", "Live2D"],
      h_art_style: ["unknown", "3D模型"],
      sound_effect: ["H場景"],
    });
    expect(body.platform).toEqual(["Steam", "Other"]);
    expect(body.art_style).toEqual(["2D", "Live2D", "Live-action"]);
    expect(body.h_art_style).toEqual(["3D模型", "unknown"]);
    expect(body.sound_effect).toEqual(["H場景"]);
    expect(body.h_presentation).toEqual(["靜態", "直接互動"]);
    expect(body.dialogue_audio).toEqual(["一般對話", "H場景"]);
  });

  it("builds the entry body in h_game's columns, not game's", () => {
    const body = hGameFieldsPayload({
      h_game_name_cn: "名",
      playstyle: "ADV",
      game_type: "Base Game",
      base_game_id: "some-id",
      all_cg: "Yes",
      steam_progress_sync: "",
      language_availability: "官方中文",
      usefulness: "實用",
      achievements_total: "40",
      dlsite_link_jp: "https://www.dlsite.com/x",
      dlsite_link_tw: "",
      copies: [{ storefront: "DLsite", price_paid: "12.5" }, {}],
    });
    expect(body.h_game_name_cn).toBe("名");
    expect(body.playstyle).toBe("ADV");
    // ck_h_game_base_no_parent: a Base Game carries no parent.
    expect(body.base_game_id).toBeNull();
    expect(body.all_cg).toBe("Yes");
    expect(body).not.toHaveProperty("animation_availability");
    expect(body.steam_progress_sync).toBeNull();
    expect(body.language_availability).toBe("官方中文");
    expect(body.usefulness).toBe("實用");
    expect(body.achievements_total).toBe(40);
    expect(body.dlsite_link_jp).toBe("https://www.dlsite.com/x");
    expect(body.dlsite_link_tw).toBeNull();
    expect(body.playing_status).toBe("Might Play");
    // The purchase records are Game's: an empty row is dropped.
    expect(body.copies).toHaveLength(1);
    expect(body.copies[0]).toMatchObject({ storefront: "DLsite", price_paid: 12.5, position: 1 });
    for (const gameOnly of [
      "hours_played",
      "metacritic_score",
      "all_achievements",
      "all_collected",
      "game_name_cn",
      "highlight_group_order",
    ]) {
      expect(gameOnly in body).toBe(false);
    }
  });
});

// An h-comic's animation status is derived while a hentai adapts it, and the
// server refuses (422) a different value then - so the form leaves it out.
describe("h-comic animation_status", () => {
  it("is sent while it is hand-set", () => {
    const body = hComicFieldsPayload({
      region: "JP",
      animation_status: "Announced",
      animation_status_source: "manual",
    });
    expect(body.animation_status).toBe("Announced");
  });

  it("is left out while it is derived", () => {
    const body = hComicFieldsPayload({
      region: "JP",
      animation_status: "Animated",
      animation_status_source: "derived",
    });
    expect("animation_status" in body).toBe(false);
  });
});

describe("h-comic ehentai_link", () => {
  it("is never sent, even when a stale form still holds one", () => {
    const link = "https://e-hentai.org/g/618395/0439fa3666/";
    const payload = hComicFieldsPayload({ region: "JP", mal_link: "https://myanimelist.net/manga/1", ehentai_link: link });
    expect(payload).not.toHaveProperty("ehentai_link");
    // The mirror: the MAL link beside it is sent.
    expect(payload.mal_link).toBe("https://myanimelist.net/manga/1");
  });
});

describe("hentai", () => {
  it("sends studio, director and author as credits and the three genres as tags", () => {
    const payload = buildCreditsPayload("hentai", {
      studio: "Pink Pineapple",
      director: "A, B",
      author: "W",
      h_genre_plot: "X",
      h_genre_appearance: "",
      h_genre_relation: "Y, Z",
    });
    expect(payload.credits).toEqual({
      studio: ["Pink Pineapple"],
      director: ["A", "B"],
      author: ["W"],
    });
    expect(payload.tags).toEqual({
      h_genre_plot: ["X"],
      h_genre_appearance: [],
      h_genre_relation: ["Y", "Z"],
    });
  });

  it("reads the same fields back out of a credits response", () => {
    const form = creditsResponseToForm("hentai", {
      credits: { studio: ["S"], director: [], author: ["W1", "W2"] },
      tags: { h_genre_plot: ["P"] },
    });
    expect(form).toEqual({
      studio: "S",
      director: "",
      author: "W1, W2",
      h_genre_plot: "P",
      h_genre_appearance: "",
      h_genre_relation: "",
    });
  });

  it("builds the entry body with cartoon's episode pair", () => {
    const body = hentaiFieldsPayload({
      hentai_name_cn: "C",
      series_number: "2",
      ep_total: "4",
      ep_fin: "1",
      watching_status: "",
      mal_link: "https://myanimelist.net/anime/1/x",
      mal_id: "1",
      sources: [{ name: " Site ", url: "" }],
    });
    expect(body.hentai_name_cn).toBe("C");
    expect(body.series_number).toBe(2);
    expect(body.watching_status).toBe("Might Watch");
    expect(body.mal_id).toBe(1);
    expect(body.sources).toEqual([
      { kind: "access", bucket: "other", name: "Site", url: null, available: null },
    ]);
    expect(body.ep_total).toBe(4);
    expect(body.ep_fin).toBe(1);
    // Cartoon's pair only: no anime-only counters, no reading axis.
    for (const key of ["ep_previous", "ep_special", "reading_status"]) {
      expect(key in body).toBe(false);
    }
  });

  it("sends a blank episode count as null", () => {
    const body = hentaiFieldsPayload({ ep_total: "", ep_fin: "" });
    expect(body.ep_total).toBeNull();
    expect(body.ep_fin).toBeNull();
  });

  it("clears the MAL id with the link it is derived from", () => {
    const body = hentaiFieldsPayload({ mal_link: "", mal_id: "5" });
    expect(body.mal_link).toBeNull();
    expect(body.mal_id).toBeNull();
  });

  it("sends the AniDB link, and its id only beside it", () => {
    const linked = hentaiFieldsPayload({
      anidb_link: "https://anidb.net/anime/1",
      anidb_id: "1",
    });
    expect(linked.anidb_link).toBe("https://anidb.net/anime/1");
    expect(linked.anidb_id).toBe(1);
    const cleared = hentaiFieldsPayload({ anidb_link: "", anidb_id: "5" });
    expect(cleared.anidb_link).toBeNull();
    expect(cleared.anidb_id).toBeNull();
  });
});

// The person credits of manga, book and comic are `author` and `illustrator`,
// scoped by media type (CREDIT_ROLES in app/utils/credit_roles.py). The PUT
// rejects any other key with a 400, and rejects the WHOLE body, so one retired
// key costs every credit on the entry - the publisher included.
describe("manga, book and comic person credits", () => {
  it.each([
    ["manga", { author_plot: "A", author_draw: "B" }],
    ["book", { author: "A", illustrator: "B" }],
    ["comic", { writer: "A", artist: "B" }],
  ])("%s sends author and illustrator", (mediaType, form) => {
    const payload = buildCreditsPayload(mediaType, form);
    expect(payload.credits).toEqual({ author: ["A"], illustrator: ["B"] });
  });

  it.each([
    ["manga", "author_plot", "author_draw"],
    ["book", "author", "illustrator"],
    ["comic", "writer", "artist"],
  ])("%s reads author and illustrator back out", (mediaType, a, i) => {
    const form = creditsResponseToForm(mediaType, {
      credits: { author: ["A"], illustrator: ["B"] },
      tags: {},
    });
    expect(form[a]).toBe("A");
    expect(form[i]).toBe("B");
  });
});

// The focal point rides beside the key it qualifies; a centred image sends
// null, never "", so the column holds one spelling of "no focus".
describe("cover_image_focus", () => {
  it("is sent beside the cover", () => {
    const payload = gameFieldsPayload({
      cover_image_file: "library/a.jpg",
      cover_image_focus: "30% 15%",
    });
    expect(payload.cover_image_file).toBe("library/a.jpg");
    expect(payload.cover_image_focus).toBe("30% 15%");
  });

  it("is null for a centred image", () => {
    expect(gameFieldsPayload({ cover_image_focus: "" }).cover_image_focus).toBeNull();
    expect(gameFieldsPayload({}).cover_image_focus).toBeNull();
  });
});

describe("time_fin (Paused at)", () => {
  it("travels on the anime, anime movie and hentai bodies", () => {
    expect(buildAnimePayload({ time_fin: "14:35" }).time_fin).toBe("14:35");
    expect(buildAnimeMoviePayload({ time_fin: "1:10:00" }).time_fin).toBe(
      "1:10:00",
    );
    expect(hentaiFieldsPayload({ time_fin: "08:00" }).time_fin).toBe("08:00");
  });

  it("sends a blank as null, so the server stores no position", () => {
    expect(buildAnimePayload({ time_fin: "" }).time_fin).toBeNull();
    expect(buildAnimeMoviePayload({}).time_fin).toBeNull();
    expect(hentaiFieldsPayload({ time_fin: "" }).time_fin).toBeNull();
  });
});

// One body per type, shared by Add's create and Modify's save. The franchise
// and series ids are the caller's - it may have just created them - so they
// are never in the body built here.
describe("movie, tv show and cartoon bodies", () => {
  it.each([
    ["movie", movieFieldsPayload],
    ["tv show", tvShowFieldsPayload],
    ["cartoon", cartoonFieldsPayload],
  ])("%s leaves the franchise and series to the caller", (_, build) => {
    const body = build({ franchise_id: "f1", series_id: "s1" });
    expect("franchise_id" in body).toBe(false);
    expect("series_id" in body).toBe(false);
  });

  it.each([
    ["movie", movieFieldsPayload],
    ["tv show", tvShowFieldsPayload],
    ["cartoon", cartoonFieldsPayload],
  ])("%s falls back to the default status it is given", (_, build) => {
    expect(build({ watching_status: "" }, { defaultStatus: "Watching" }).watching_status).toBe(
      "Watching",
    );
    expect(build({ watching_status: "" }).watching_status).toBe("Might Watch");
    expect(
      build({ watching_status: "Completed" }, { defaultStatus: "Watching" })
        .watching_status,
    ).toBe("Completed");
  });

  it.each([
    ["tv show", tvShowFieldsPayload],
    ["cartoon", cartoonFieldsPayload],
  ])("%s sends the season's and the show's IMDb rating apart", (_, build) => {
    const body = build({ imdb_rating: "7.5", imdb_series_rating: "8.9" });
    expect(body.imdb_rating).toBe(7.5);
    expect(body.imdb_series_rating).toBe(8.9);
    expect(build({ imdb_series_rating: "" }).imdb_series_rating).toBeNull();
  });

  it("movie sends its IMDb rating and length as numbers and its id as typed", () => {
    const body = movieFieldsPayload({
      movie_name_en: "Mv",
      imdb_rating: "7.8",
      imdb_id: "tt0111161",
      length_min: "142",
      sources: [{ name: " Site " }],
    });
    expect(body.movie_name_en).toBe("Mv");
    expect(body.imdb_rating).toBe(7.8);
    expect(body.imdb_id).toBe("tt0111161");
    expect(body.length_min).toBe(142);
    expect(body.sources).toEqual([
      { kind: "access", bucket: "other", name: "Site", url: null, available: null },
    ]);
  });

  it.each([
    ["tv show", tvShowFieldsPayload],
    ["cartoon", cartoonFieldsPayload],
  ])("%s sends a blank episode count as null", (_, build) => {
    const body = build({ ep_total: "", ep_fin: "" });
    expect(body.ep_total).toBeNull();
    expect(body.ep_fin).toBeNull();
    expect(build({ ep_total: "12", ep_fin: "3" })).toMatchObject({
      ep_total: 12,
      ep_fin: 3,
    });
  });

  it.each([
    ["tv show", tvShowFieldsPayload],
    ["cartoon", cartoonFieldsPayload],
  ])("%s sends its runtime as a number", (_, build) => {
    expect(build({ runtime_min: "22" }).runtime_min).toBe(22);
    expect(build({ runtime_min: "" }).runtime_min).toBeNull();
    expect("length_ep_min" in build({})).toBe(false);
  });

  it("tv show sends its airing type", () => {
    expect(tvShowFieldsPayload({ airing_type: "Special" }).airing_type).toBe("Special");
    expect(tvShowFieldsPayload({ airing_type: "" }).airing_type).toBeNull();
  });
});

describe("anime release dates and runtime", () => {
  it("sends the JP and TW release dates apart, and no plain release_date", () => {
    const body = buildAnimePayload({
      release_date_jp: "2024-04",
      release_date_tw: "2024-05-01",
    });
    expect(body.release_date_jp).toBe("2024-04");
    expect(body.release_date_tw).toBe("2024-05-01");
    expect("release_date" in body).toBe(false);
    expect(buildAnimePayload({ release_date_jp: "" }).release_date_jp).toBeNull();
  });

  it("sends its runtime as a number", () => {
    expect(buildAnimePayload({ runtime_min: "24" }).runtime_min).toBe(24);
    expect(buildAnimePayload({ runtime_min: "" }).runtime_min).toBeNull();
  });
});

describe("anime ep_special", () => {
  it("is sent as text, so a lettered special survives", () => {
    expect(buildAnimePayload({ ep_special: "17.5A" }).ep_special).toBe("17.5A");
    expect(buildAnimePayload({ ep_special: " 17.5 " }).ep_special).toBe("17.5");
  });

  it("sends a blank as null", () => {
    expect(buildAnimePayload({ ep_special: "" }).ep_special).toBeNull();
    expect(buildAnimePayload({}).ep_special).toBeNull();
  });
});

describe("anime remake flag", () => {
  it("sends the chosen value", () => {
    expect(buildAnimePayload({ is_remake: true }).is_remake).toBe(true);
    expect(buildAnimePayload({ is_remake: false }).is_remake).toBe(false);
  });

  it("never sends it empty: a blank is not a remake", () => {
    // The column is NOT NULL, so a null would be refused on the way in.
    expect(buildAnimePayload({}).is_remake).toBe(false);
    expect(buildAnimePayload({ is_remake: null }).is_remake).toBe(false);
    expect(buildAnimePayload({}).original_or_remake).toBeUndefined();
  });
});

describe("book release dates", () => {
  it("sends the JP and TW release dates apart, and no plain release_date", () => {
    const body = bookFieldsPayload({
      release_date_jp: "2019-04",
      release_date_tw: "2020-05-01",
      end_date: "2023",
    });
    expect(body.release_date_jp).toBe("2019-04");
    expect(body.release_date_tw).toBe("2020-05-01");
    expect(body.end_date).toBe("2023");
    expect("release_date" in body).toBe(false);
    expect(bookFieldsPayload({ release_date_jp: "", release_date_tw: "" })).toMatchObject({
      release_date_jp: null,
      release_date_tw: null,
    });
  });
});

describe("book read order", () => {
  it("is no longer sent; comic keeps its own", () => {
    expect("read_order" in bookFieldsPayload({ read_order: "1" })).toBe(false);
    expect(comicFieldsPayload({ read_order: "2" }).read_order).toBe(2);
  });
});

describe("manga, book and comic bodies", () => {
  it.each([
    ["manga", mangaFieldsPayload],
    ["book", bookFieldsPayload],
    ["comic", comicFieldsPayload],
  ])("%s leaves the franchise and series to the caller", (_, build) => {
    const body = build({ franchise_id: "f1", series_id: "s1" });
    expect("franchise_id" in body).toBe(false);
    expect("series_id" in body).toBe(false);
  });

  it.each([
    ["manga", mangaFieldsPayload],
    ["book", bookFieldsPayload],
    ["comic", comicFieldsPayload],
  ])("%s falls back to the default status it is given", (_, build) => {
    expect(build({ reading_status: "" }, { defaultStatus: "Reading" }).reading_status).toBe(
      "Reading",
    );
    expect(build({ reading_status: "" }).reading_status).toBe("Might Read");
  });

  it("manga sends its next volume's dates, a blank one as null", () => {
    const body = mangaFieldsPayload({
      next_vol_release_date_jp: "2027-01-05",
      next_vol_release_date_tw: "",
    });
    expect(body.next_vol_release_date_jp).toBe("2027-01-05");
    expect(body.next_vol_release_date_tw).toBeNull();
  });

  // A blank "finished" count is "not recorded", not zero chapters read.
  it("manga sends blank finished counts as null", () => {
    const body = mangaFieldsPayload({ vol_fin: "", vol_fin_page: "", ch_fin: "" });
    expect(body.vol_fin).toBeNull();
    expect(body.vol_fin_page).toBeNull();
    expect(body.ch_fin).toBeNull();
  });

  it("manga sends typed counts as whole numbers", () => {
    const body = mangaFieldsPayload({
      vol_total: "10",
      vol_fin: "3",
      vol_fin_page: "12",
      ch_total: "90",
      ch_fin: "0",
    });
    expect(body).toMatchObject({
      vol_total: 10,
      vol_fin: 3,
      vol_fin_page: 12,
      ch_total: 90,
      ch_fin: 0,
    });
  });

  it("book sends blank finished counts as null", () => {
    const body = bookFieldsPayload({ vol_fin: "", arc_fin: "", ch_fin: "" });
    expect(body.vol_fin).toBeNull();
    expect(body.arc_fin).toBeNull();
    expect(body.ch_fin).toBeNull();
  });

  it("book keeps a half volume", () => {
    const body = bookFieldsPayload({ vol_fin: "2.5", arc_fin: "1", ch_fin: "40" });
    expect(body).toMatchObject({ vol_fin: 2.5, arc_fin: 1, ch_fin: 40 });
  });

  it("comic sends a blank finished issue count as null", () => {
    expect(comicFieldsPayload({ issue_fin: "" }).issue_fin).toBeNull();
    expect(comicFieldsPayload({ issue_fin: "7", issue_total: "12" })).toMatchObject({
      issue_fin: 7,
      issue_total: 12,
    });
  });

  // mal_rank is a string column ("#1234" as MAL prints it).
  it.each([
    ["manga", mangaFieldsPayload],
    ["book", bookFieldsPayload],
  ])("%s sends its MAL rank as typed", (_, build) => {
    expect(build({ mal_rank: "#1234" }).mal_rank).toBe("#1234");
    expect(build({ mal_rank: "" }).mal_rank).toBeNull();
  });

  // anilist_rating is an int column on both (0-100).
  it.each([
    ["manga", mangaFieldsPayload],
    ["book", bookFieldsPayload],
  ])("%s sends its AniList fields as whole numbers", (_, build) => {
    expect(
      build({
        anilist_rating: "78",
        anilist_rank: "120",
        anilist_popularity_rank: "45",
      }),
    ).toMatchObject({
      anilist_rating: 78,
      anilist_rank: 120,
      anilist_popularity_rank: 45,
    });
  });

  it("book drops empty unit rows and numbers the rest", () => {
    const body = bookFieldsPayload({
      units: [
        { unit_kind: "volume", unit_key: "", name_cn: "", name_en: "", remark: "", ch_count: "" },
        { unit_kind: "volume", unit_key: "1", name_cn: "", name_en: "", remark: "", ch_count: "8" },
      ],
    });
    expect(body.units).toEqual([
      {
        unit_kind: "volume",
        unit_key: "1",
        name_cn: "",
        name_en: "",
        ch_count: 8,
        release_date_jp: null,
        release_date_tw: null,
        position: 1,
      },
    ]);
  });

  it("book keeps a unit row that holds only a release date", () => {
    const body = bookFieldsPayload({
      units: [
        { unit_kind: "volume", unit_key: "", name_cn: "", name_en: "", ch_count: "",
          release_date_jp: "", release_date_tw: "2027-03" },
        { unit_kind: "volume", unit_key: "", name_cn: "", name_en: "", ch_count: "",
          release_date_jp: "", release_date_tw: "" },
      ],
    });
    expect(body.units).toEqual([
      expect.objectContaining({ position: 1, release_date_jp: null, release_date_tw: "2027-03" }),
    ]);
  });

  it("book never sends a unit's cover, which the image library writes", () => {
    const body = bookFieldsPayload({
      units: [{ system_id: "u1", unit_kind: "volume", unit_key: "1", ch_count: null,
        cover_image_file: "library/abc.jpg" }],
    });
    expect(body.units[0]).not.toHaveProperty("cover_image_file");
  });

  it("book sends none of a unit's personal values", () => {
    // A row read back from the server carries the viewer's own rating and
    // remark; they belong to PUT /api/me/book-units, not the catalogue
    // write, and a remark alone does not keep an otherwise empty row.
    const body = bookFieldsPayload({
      units: [
        { system_id: "u1", unit_kind: "arc", unit_key: "a", name_cn: "", name_en: "",
          ch_count: 10, my_rating: "S", remark: "mine", display_key: "a" },
        { unit_kind: "volume", unit_key: "", name_cn: "", name_en: "", remark: "only", ch_count: "" },
      ],
    });
    expect(body.units).toEqual([
      { system_id: "u1", unit_kind: "arc", unit_key: "a", name_cn: "", name_en: "",
        ch_count: 10, release_date_jp: null, release_date_tw: null, position: 1 },
    ]);
  });

  it("comic sends its Comic Vine id as typed, link or no link", () => {
    expect(comicFieldsPayload({ comicvine_id: "2127" }).comicvine_id).toBe(2127);
    expect(comicFieldsPayload({ comicvine_id: "x" }).comicvine_id).toBeNull();
    expect(comicFieldsPayload({ comicvine_id: "" }).comicvine_id).toBeNull();
  });
});

// A blank "finished" count is "not recorded", not zero watched or read - on
// every type, not only the ones whose bodies are built above.
describe("blank finished counts on the other bodies", () => {
  it("anime sends a blank finished episode count as null", () => {
    expect(buildAnimePayload({ ep_fin: "" }).ep_fin).toBeNull();
    expect(buildAnimePayload({ ep_fin: "0" }).ep_fin).toBe(0);
  });

  it("h-comic sends blank finished page and chapter counts as null", () => {
    const body = hComicFieldsPayload({ region: "KR", page_fin: "", ch_fin: "" });
    expect(body.page_fin).toBeNull();
    expect(body.ch_fin).toBeNull();
    expect(hComicFieldsPayload({ region: "JP", page_fin: "0" }).page_fin).toBe(0);
  });
});

// The two film types carry release_status where the airing types carry
// airing_status; an anime movie also carries its release type.
describe("film release status and anime movie release type", () => {
  it("movie sends release_status and no airing_status", () => {
    const body = movieFieldsPayload({ release_status: "Released" });
    expect(body.release_status).toBe("Released");
    expect("airing_status" in body).toBe(false);
  });

  it("anime movie sends release_status and release_type, and no airing_status", () => {
    const body = buildAnimeMoviePayload({ release_status: "Not Released", release_type: "ONA" });
    expect(body.release_status).toBe("Not Released");
    expect(body.release_type).toBe("ONA");
    expect("airing_status" in body).toBe(false);
    expect(buildAnimeMoviePayload({}).release_type).toBe("Cinema");
  });

  it("an ONA sends its one date in both columns, JP first", () => {
    const ona = (jp, tw) =>
      buildAnimeMoviePayload({ release_type: "ONA", release_date_jp: jp, release_date_tw: tw });
    expect(ona("2025-01", "2025-03")).toMatchObject({
      release_date_jp: "2025-01",
      release_date_tw: "2025-01",
    });
    expect(ona("", "2025-03")).toMatchObject({
      release_date_jp: "2025-03",
      release_date_tw: "2025-03",
    });
  });

  it("a Cinema release keeps its two dates apart", () => {
    const body = buildAnimeMoviePayload({
      release_type: "Cinema",
      release_date_jp: "2025-01",
      release_date_tw: "2025-03",
    });
    expect(body).toMatchObject({ release_date_jp: "2025-01", release_date_tw: "2025-03" });
  });
});

describe("progress counts and totals travel as floats", () => {
  it.each([
    [(f) => buildAnimePayload({ ep_previous: "", ...f }), ["ep_previous", "ep_total", "ep_fin"]],
    [tvShowFieldsPayload, ["ep_total", "ep_fin"]],
    [cartoonFieldsPayload, ["ep_total", "ep_fin"]],
    [hentaiFieldsPayload, ["ep_total", "ep_fin"]],
    [mangaFieldsPayload, ["vol_total", "vol_fin", "ch_total", "ch_fin"]],
    [comicFieldsPayload, ["issue_total", "issue_fin"]],
    [hComicFieldsPayload, ["page_total", "page_fin", "ch_total", "ch_fin"]],
  ])("keeps a fraction (%#)", (build, fields) => {
    const form = Object.fromEntries(fields.map((key) => [key, "2.5"]));
    const body = build(form);
    for (const key of fields) expect(body[key]).toBe(2.5);
  });

  it("keeps a page of a volume whole", () => {
    // Mirror: vol_fin_page is not a progress count, so it stays an integer.
    expect(mangaFieldsPayload({ vol_fin_page: "12.7" }).vol_fin_page).toBe(12);
  });
});

// is_pinged pins the entry to the dashboard's Pinged division. It is a
// personal flag on the nine ordinary types only; the gated types' APIs
// refuse it with a 422, so their bodies must never carry the key.
describe("is_pinged", () => {
  it.each([
    ["anime", buildAnimePayload],
    ["anime movie", buildAnimeMoviePayload],
    ["movie", movieFieldsPayload],
    ["tv show", tvShowFieldsPayload],
    ["cartoon", cartoonFieldsPayload],
    ["manga", mangaFieldsPayload],
    ["book", bookFieldsPayload],
    ["comic", comicFieldsPayload],
    ["game", gameFieldsPayload],
  ])("round-trips on the %s body", (_, build) => {
    expect(build({ is_pinged: true }).is_pinged).toBe(true);
    expect(build({ is_pinged: false }).is_pinged).toBe(false);
    // A form that never set it sends false, not undefined or null.
    expect(build({}).is_pinged).toBe(false);
  });

  it.each([
    ["h-comic", hComicFieldsPayload],
    ["h-game", hGameFieldsPayload],
    ["hentai", hentaiFieldsPayload],
  ])("is never sent on the %s body", (_, build) => {
    // Set on the form, so the absence proves the builder drops it.
    expect("is_pinged" in build({ is_pinged: true })).toBe(false);
  });
});

// A game's Exclusive Source travels as the exclusive_platform tag, one value.
describe("a game's exclusive platform", () => {
  it("loads from and saves to the exclusive_platform tag", () => {
    expect(creditsResponseToForm("game", { credits: {}, tags: { exclusive_platform: ["PC"] } }).exclusive_platform).toBe("PC");
    expect(buildCreditsPayload("game", { exclusive_platform: "Nintendo" }).tags.exclusive_platform).toEqual(["Nintendo"]);
    expect(buildCreditsPayload("game", { exclusive_platform: "" }).tags.exclusive_platform).toEqual([]);
  });
});

describe("parseSeasonPart", () => {
  it("reads a season and a part", () => {
    expect(parseSeasonPart("Season 2 Part 1")).toEqual({ season_num: "2", part_num: "1" });
  });

  it("reads a stored Cour as the part, so a save does not lose it", () => {
    expect(parseSeasonPart("Cour 2")).toEqual({ season_num: "", part_num: "2" });
    expect(parseSeasonPart("Season 3 Cour 2")).toEqual({ season_num: "3", part_num: "2" });
  });

  it("is empty for nothing stored", () => {
    expect(parseSeasonPart(null)).toEqual({ season_num: "", part_num: "" });
  });
});

describe("To Rewatch on anime and cartoon", () => {
  it("sends the anime form's to_rewatch", () => {
    expect(buildAnimePayload({ to_rewatch: true }).to_rewatch).toBe(true);
    expect(buildAnimePayload({}).to_rewatch).toBe(false);
  });

  it("sends the cartoon form's to_rewatch", () => {
    expect(cartoonFieldsPayload({ to_rewatch: true }).to_rewatch).toBe(true);
    expect(cartoonFieldsPayload({}).to_rewatch).toBe(false);
  });
});
