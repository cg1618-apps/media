// Contract tests for the endpoint builders. These lock the exact URL strings so
// migrating raw fetch() call sites to endpoints.* is provably URL-preserving.
import { describe, it, expect } from "vitest";
import { endpoints, resource } from "./endpoints";

describe("resource() endpoints (derived from MEDIA_CONFIG)", () => {
  const cases = {
    anime: "/api/anime",
    "anime-movie": "/api/anime-movie",
    movie: "/api/movies",
    "tv-show": "/api/tv-shows",
    cartoon: "/api/cartoon",
    manga: "/api/manga",
    book: "/api/book",
    comic: "/api/comic",
    game: "/api/game",
    franchise: "/api/franchise",
    series: "/api/series",
  };

  for (const [type, base] of Object.entries(cases)) {
    it(`${type} -> ${base}`, () => {
      const r = resource(type);
      expect(r.list()).toBe(`${base}/`);
      expect(r.detail("X")).toBe(`${base}/X`);
      expect(r.create()).toBe(`${base}/`);
      expect(r.update("X")).toBe(`${base}/X`);
      expect(r.patch("X")).toBe(`${base}/X`);
      expect(r.remove("X")).toBe(`${base}/X`);
      expect(r.complete("X")).toBe(`${base}/X/complete`);
      expect(r.nameMatches()).toBe(`${base}/name-matches`);
    });
  }

  it("derives the game resource from MEDIA_CONFIG", () => {
    expect(resource("game").list()).toBe("/api/game/");
  });

  it("derives the gated h-game resource from MEDIA_CONFIG", () => {
    expect(resource("h-game").list()).toBe("/api/h-game/");
    expect(resource("h-game").patch("X")).toBe("/api/h-game/X");
  });

  it("derives the gated hentai resource from MEDIA_CONFIG", () => {
    expect(resource("hentai").list()).toBe("/api/hentai/");
    expect(resource("hentai").complete("X")).toBe("/api/hentai/X/complete");
  });

  it("derives the gated h-comic resource from MEDIA_CONFIG", () => {
    expect(resource("h-comic").list()).toBe("/api/h-comic/");
    expect(resource("h-comic").complete("X")).toBe("/api/h-comic/X/complete");
  });

  it("throws on unknown type", () => {
    expect(() => resource("nope")).toThrow();
  });
});

describe("named endpoint groups", () => {
  it("auth", () => {
    expect(endpoints.auth.login()).toBe("/api/auth/login");
    expect(endpoints.auth.logout()).toBe("/api/auth/logout");
    expect(endpoints.auth.me()).toBe("/api/auth/me");
  });

  it("options", () => {
    expect(endpoints.options.list()).toBe("/api/options/");
    expect(endpoints.options.byCategory("Studio")).toBe("/api/options/Studio");
    expect(endpoints.options.update(5)).toBe("/api/options/5");
    expect(endpoints.options.remove(5)).toBe("/api/options/5");
  });

  it("seasonal", () => {
    expect(endpoints.seasonal.list()).toBe("/api/seasonal/");
    expect(endpoints.seasonal.detail("WIN 2026")).toBe("/api/seasonal/WIN 2026");
    expect(endpoints.seasonal.currentSeason()).toBe("/api/seasonal/current-season");
    expect(endpoints.seasonal.update("WIN 2026")).toBe("/api/seasonal/WIN 2026");
  });

  it("dashboard", () => {
    expect(endpoints.dashboard.summary()).toBe("/api/dashboard/summary");
    expect(endpoints.dashboard.recent()).toBe("/api/dashboard/recent");
  });

  it("system", () => {
    expect(endpoints.system.currentSeason()).toBe("/api/system/config/current_season");
    expect(endpoints.system.logs()).toBe("/api/system/logs");
    expect(endpoints.system.log(3)).toBe("/api/system/logs/3");
    expect(endpoints.system.deleted()).toBe("/api/system/deleted");
    expect(endpoints.system.history()).toBe("/api/system/history");
    expect(endpoints.system.deletedRecord(3)).toBe("/api/system/deleted/3");
  });

  it("character", () => {
    expect(endpoints.character.list()).toBe("/api/character/");
    expect(endpoints.character.list("q=x")).toBe("/api/character/?q=x");
    expect(endpoints.character.detail(7)).toBe("/api/character/7");
    expect(endpoints.character.create()).toBe("/api/character/");
    expect(endpoints.character.update(7)).toBe("/api/character/7");
    expect(endpoints.character.remove(7, 2)).toBe("/api/character/7?castings=2");
    expect(endpoints.character.merge(7)).toBe("/api/character/7/merge");
    expect(endpoints.character.entries(7)).toBe("/api/character/7/entries");
  });

  it("person membership", () => {
    expect(endpoints.person.clubs(7)).toBe("/api/person/7/clubs");
    expect(endpoints.person.members(7)).toBe("/api/person/7/members");
  });

  it("casting", () => {
    expect(endpoints.casting.get("anime-movie", 3)).toBe(
      "/api/casting/anime-movie/3",
    );
    expect(endpoints.casting.replace("anime-movie", 3)).toBe(
      "/api/casting/anime-movie/3",
    );
  });

  it("game", () => {
    expect(endpoints.game.searchIgdb("elden")).toBe(
      "/api/game/search-igdb?q=elden&limit=10",
    );
    expect(endpoints.hGame.searchIgdb("some title")).toBe(
      "/api/h-game/search-igdb?q=some%20title&limit=10",
    );
    expect(endpoints.game.searchIgdb("elden ring", 5)).toBe(
      "/api/game/search-igdb?q=elden%20ring&limit=5",
    );
    expect(endpoints.game.igdbNames(1942)).toBe("/api/game/igdb-names/1942");
    expect(endpoints.hGame.igdbNames("12")).toBe("/api/h-game/igdb-names/12");
  });

  it("external pickers", () => {
    expect(endpoints.anime.searchMal("frieren")).toBe(
      "/api/anime/search-mal?q=frieren&limit=10",
    );
    expect(endpoints.animeMovie.searchMal("a b", 5)).toBe(
      "/api/anime-movie/search-mal?q=a%20b&limit=5",
    );
    expect(endpoints.manga.searchMal("x")).toBe("/api/manga/search-mal?q=x&limit=10");
    expect(endpoints.book.searchMal("x")).toBe("/api/book/search-mal?q=x&limit=10");
    expect(endpoints.hentai.searchMal("x")).toBe("/api/hentai/search-mal?q=x&limit=10");
    expect(endpoints.hentai.malPrefill(368)).toBe("/api/hentai/mal-prefill/368");
    expect(endpoints.hComic.searchMal("x", 5)).toBe("/api/h-comic/search-mal?q=x&limit=5");
    expect(endpoints.hComic.malPrefill(21)).toBe("/api/h-comic/mal-prefill/21");
    expect(endpoints.book.searchOpenLibrary("dune")).toBe(
      "/api/book/search-openlibrary?q=dune&limit=10",
    );
    expect(endpoints.person.searchMal("kana")).toBe(
      "/api/person/search-mal?q=kana&limit=10",
    );
    expect(endpoints.character.searchMal("lelouch")).toBe(
      "/api/character/search-mal?q=lelouch&limit=10",
    );
    expect(endpoints.movie.searchTmdb("matrix")).toBe(
      "/api/movies/search-tmdb?q=matrix&limit=10",
    );
    expect(endpoints.movie.tmdbImdbId("movie/603")).toBe(
      "/api/movies/tmdb-imdb-id?ref=movie%2F603",
    );
    expect(endpoints.tvShow.searchTmdb("x")).toBe("/api/tv-shows/search-tmdb?q=x&limit=10");
    expect(endpoints.tvShow.tmdbImdbId("tv/1399")).toBe(
      "/api/tv-shows/tmdb-imdb-id?ref=tv%2F1399",
    );
    expect(endpoints.cartoon.searchTmdb("x")).toBe("/api/cartoon/search-tmdb?q=x&limit=10");
    expect(endpoints.cartoon.tmdbImdbId("tv/1")).toBe("/api/cartoon/tmdb-imdb-id?ref=tv%2F1");
    expect(endpoints.comic.searchComicVine("saga")).toBe(
      "/api/comic/search-comicvine?q=saga&limit=10",
    );
  });

  it("dataControl", () => {
    expect(endpoints.dataControl.fill("anime")).toBe("/api/data-control/fill/anime");
    expect(endpoints.dataControl.fillAll()).toBe("/api/data-control/fill/all");
    expect(endpoints.dataControl.replace("manga")).toBe("/api/data-control/replace/manga");
    expect(endpoints.dataControl.replaceSingle("anime", "X")).toBe("/api/data-control/replace/anime/X");
    expect(endpoints.dataControl.replaceAll()).toBe("/api/data-control/replace/all");
    expect(endpoints.dataControl.pullAreas()).toBe("/api/data-control/pull/areas");
    expect(endpoints.dataControl.pullArea("anime")).toBe("/api/data-control/pull/areas/anime");
    expect(endpoints.dataControl.pullAll()).toBe("/api/data-control/pull");
    expect(endpoints.dataControl.backup()).toBe("/api/data-control/backup");
    expect(endpoints.dataControl.calculateReview()).toBe("/api/data-control/calculate/review");
    expect(endpoints.dataControl.reviewCounts()).toBe("/api/data-control/check/review-counts");
    expect(endpoints.dataControl.reviewCounts(["covers", "duplicates"])).toBe(
      "/api/data-control/check/review-counts?logic=covers&logic=duplicates",
    );
    expect(endpoints.dataControl.checkMalNamesNotMatched()).toBe(
      "/api/data-control/check/mal-names-not-matched",
    );
    expect(endpoints.dataControl.linkMalName("X")).toBe(
      "/api/data-control/mal-names-not-matched/X/link",
    );
    expect(endpoints.dataControl.createFromMalName("X")).toBe(
      "/api/data-control/mal-names-not-matched/X/create",
    );
    expect(endpoints.dataControl.calculateAll()).toBe("/api/data-control/calculate/all");
    expect(endpoints.dataControl.checkDuplicates()).toBe("/api/data-control/check/duplicates");
    expect(endpoints.dataControl.checkOrderStepsBeyondTotal()).toBe(
      "/api/data-control/check/order-steps-beyond-total",
    );
    expect(endpoints.dataControl.checkWithoutKnownTotal()).toBe(
      "/api/data-control/check/without-known-total",
    );
    expect(endpoints.dataControl.checkCompleteness()).toBe(
      "/api/data-control/check/completeness",
    );
    expect(
      endpoints.dataControl.checkCompleteness({
        mediaType: "manga",
        tier: "Temporarily complete",
        page: 2,
      }),
    ).toBe(
      "/api/data-control/check/completeness?media_type=manga&tier=Temporarily+complete&page=2",
    );
    expect(endpoints.dataControl.checkCompletenessEntry("anime", "abc")).toBe(
      "/api/data-control/check/completeness/anime/abc",
    );
    expect(endpoints.completeness.preview("tv-show", "abc")).toBe(
      "/api/completeness/tv-show/abc/preview",
    );
    expect(endpoints.completeness.marks("anime", "abc")).toBe(
      "/api/completeness/anime/abc/marks",
    );
    expect(endpoints.dataControl.checkWithoutFranchise()).toBe(
      "/api/data-control/check/without-franchise",
    );
    expect(endpoints.dataControl.checkFranchisesWithoutType()).toBe(
      "/api/data-control/check/franchises-without-type",
    );
    expect(endpoints.dataControl.checkEmptyGroups()).toBe(
      "/api/data-control/check/empty-groups",
    );
    expect(endpoints.dataControl.checkMusic()).toBe("/api/data-control/check/music");
    expect(endpoints.dataControl.checkAloneGroups()).toBe("/api/data-control/check/alone-groups");
    expect(endpoints.dataControl.markAloneGroupReviewed("series", "X")).toBe(
      "/api/data-control/check/alone-groups/series/X/reviewed",
    );
  });

  it("needsWork", () => {
    expect(endpoints.needsWork.list()).toBe("/api/needs-work");
    expect(endpoints.needsWork.mark("anime", "X")).toBe("/api/needs-work/anime/X");
    // The note field suggests from the "Needs Work Note" category only.
    expect(endpoints.needsWork).not.toHaveProperty("notes");
  });

  it("resources", () => {
    expect(endpoints.resources.list()).toBe("/api/resources");
    expect(endpoints.resources.create()).toBe("/api/resources");
    expect(endpoints.resources.patch("X")).toBe("/api/resources/X");
    expect(endpoints.resources.remove("X")).toBe("/api/resources/X");
    expect(endpoints.resources.reorder()).toBe("/api/resources/reorder");
  });

  it("gameChoice", () => {
    expect(endpoints.gameChoice.graph()).toBe("/api/game-choice/graph");
    expect(endpoints.gameChoice.createGroup()).toBe("/api/game-choice/groups");
    expect(endpoints.gameChoice.group("X")).toBe("/api/game-choice/groups/X");
    expect(endpoints.gameChoice.createNode()).toBe("/api/game-choice/nodes");
    expect(endpoints.gameChoice.node("X")).toBe("/api/game-choice/nodes/X");
    expect(endpoints.gameChoice.nextNode("X")).toBe("/api/game-choice/nodes/X/next");
    expect(endpoints.gameChoice.insertNode("X")).toBe("/api/game-choice/nodes/X/insert");
    expect(endpoints.gameChoice.linkNode("X")).toBe("/api/game-choice/nodes/X/link");
    expect(endpoints.gameChoice.unlinkNode("X")).toBe("/api/game-choice/nodes/X/unlink");
    expect(endpoints.gameChoice.nodeTree("X")).toBe("/api/game-choice/nodes/X/tree");
    expect(endpoints.gameChoice.markNode("X")).toBe("/api/game-choice/nodes/X/mark");
    expect(endpoints.gameChoice.createEdge()).toBe("/api/game-choice/edges");
    expect(endpoints.gameChoice.edge("X")).toBe("/api/game-choice/edges/X");
  });

  it("me: the caller's own ratings, book-unit opinions and highlight group order", () => {
    expect(endpoints.me.rating("franchise", "F1")).toBe("/api/me/ratings/franchise/F1");
    expect(endpoints.me.rating("studio", "S1")).toBe("/api/me/ratings/studio/S1");
    expect(endpoints.me.bookUnit("U1")).toBe("/api/me/book-units/U1");
    expect(endpoints.me.highlightGroupOrder("H1")).toBe("/api/me/highlight-group-order/H1");
    expect(endpoints.me.favorite("quote", "Q1")).toBe("/api/me/favorites/quote/Q1");
    expect(endpoints.me.favorite("meme", "M1")).toBe("/api/me/favorites/meme/M1");
  });

  it("studio and publisher take a partial PATCH, like person and character", () => {
    expect(endpoints.studio.patch("X")).toBe("/api/studio/X");
    expect(endpoints.publisher.patch("X")).toBe("/api/publisher/X");
  });
});
