import { afterEach, describe, expect, it } from "vitest";
import {
  DISPLAY_ORDER,
  SORT_ORDER,
  SORT_ORDER_DISPLAY_TYPES,
} from "../config/nameOrder";
import {
  compareTitles,
  displayOrderFor,
  displayPersonName,
  displayStudioName,
  entitySortName,
  entryHasName,
  entryNameRefusal,
  getDisplayName,
  getNamingFields,
  getSortName,
} from "./naming";

describe("displayStudioName", () => {
  it("honours the chosen field", () => {
    expect(
      displayStudioName({
        name_en: "Kyoto Animation",
        name_alt: "KyoAni",
        display_name_field: "alt",
      }),
    ).toBe("KyoAni");
  });

  it("falls back when the chosen field is empty", () => {
    expect(
      displayStudioName({ name_en: "Kyoto Animation", display_name_field: "alt" }),
    ).toBe("Kyoto Animation");
  });

  it("falls back en -> cn -> jp -> alt when unchosen", () => {
    expect(displayStudioName({ name_cn: "京都動畫", name_jp: "京アニ" })).toBe("京都動畫");
    expect(displayStudioName({ name_jp: "京アニ" })).toBe("京アニ");
    expect(displayStudioName({ name_alt: "KyoAni" })).toBe("KyoAni");
  });

  it("returns an empty string for a studio with no names", () => {
    expect(displayStudioName({})).toBe("");
    expect(displayStudioName(null)).toBe("");
  });
});

describe("displayPersonName", () => {
  it("honours display_name_field", () => {
    expect(
      displayPersonName({
        name_en: "Ryan Coogler",
        name_cn: "瑞恩·庫格勒",
        display_name_field: "cn",
      }),
    ).toBe("瑞恩·庫格勒");
  });

  it("falls back when the chosen field is empty", () => {
    expect(
      displayPersonName({ name_jp: "諫山創", display_name_field: "cn" }),
    ).toBe("諫山創");
  });

  it("falls back en -> cn -> jp -> alt when unset", () => {
    expect(displayPersonName({ name_cn: "渡部高志", name_jp: "x" })).toBe(
      "渡部高志",
    );
    expect(displayPersonName({ name_alt: "only" })).toBe("only");
  });

  it("falls back cn -> jp -> en -> alt for a seiyuu, whatever else they hold", () => {
    const seiyuu = [{ role: "seiyuu", scope: "anime" }];
    const all = { name_en: "Kana Hanazawa", name_cn: "花澤香菜CN", name_jp: "花澤香菜", name_alt: "HanaKana" };
    expect(displayPersonName({ ...all, roles: seiyuu })).toBe("花澤香菜CN");
    expect(displayPersonName({ ...all, name_cn: "", roles: seiyuu })).toBe("花澤香菜");
    expect(
      displayPersonName({ ...all, name_cn: null, name_jp: null, roles: seiyuu }),
    ).toBe("Kana Hanazawa");
    expect(displayPersonName({ name_alt: "HanaKana", roles: seiyuu })).toBe("HanaKana");
    expect(
      displayPersonName({ ...all, roles: [{ role: "director", scope: "anime" }, ...seiyuu] }),
    ).toBe("花澤香菜CN");
    // A chosen field still wins.
    expect(displayPersonName({ ...all, display_name_field: "en", roles: seiyuu })).toBe(
      "Kana Hanazawa",
    );
    // The mirror: the same names on a director read English first.
    expect(displayPersonName({ ...all, roles: [{ role: "director", scope: "anime" }] })).toBe(
      "Kana Hanazawa",
    );
  });

  it("returns an empty string for a nameless person", () => {
    expect(displayPersonName({})).toBe("");
    expect(displayPersonName(null)).toBe("");
  });
});

describe("hentai names", () => {
  it("resolves the display name CN -> EN -> Roman -> Alt -> JP", () => {
    expect(getDisplayName({ hentai_name_cn: "C", hentai_name_en: "E" }, "hentai")).toBe("C");
    expect(getDisplayName({ hentai_name_alt: "A", hentai_name_roman: "R" }, "hentai")).toBe("R");
    expect(getDisplayName({ hentai_name_jp: "J", hentai_name_alt: "A" }, "hentai")).toBe("A");
    expect(getDisplayName({ hentai_name_jp: "J" }, "hentai")).toBe("J");
  });

  it("shows all five names on the naming card", () => {
    expect(getNamingFields({}, "hentai").map((f) => f.label)).toEqual([
      "Chinese",
      "English",
      "Japanese",
      "Romaji",
      "Alternative",
    ]);
  });
});

describe("h-comic names", () => {
  it("resolves the display name CN -> EN -> Alt -> JP -> KR", () => {
    expect(getDisplayName({ h_comic_name_en: "E", h_comic_name_kr: "K" }, "h-comic")).toBe("E");
    expect(getDisplayName({ h_comic_name_kr: "K" }, "h-comic")).toBe("K");
    expect(getDisplayName({ h_comic_name_cn: "C", h_comic_name_en: "E" }, "h-comic")).toBe("C");
  });

  it("sorts by the English name first", () => {
    expect(getSortName({ h_comic_name_cn: "C", h_comic_name_en: "E" }, "h-comic")).toBe("E");
  });

  it("shows only the region's own name on the naming card", () => {
    const labels = (region) =>
      getNamingFields({ region }, "h-comic").map((f) => f.label);
    expect(labels("JP")).toContain("Japanese");
    expect(labels("JP")).not.toContain("Korean");
    expect(labels("KR")).toContain("Korean");
    expect(labels("KR")).not.toContain("Japanese");
  });
});

describe("comic names", () => {
  const comic = { comic_name_cn: "蝙蝠俠", comic_name_en: "Batman", comic_name_alt: "The Bat" };

  it("lists the naming card CN first, like every other type", () => {
    expect(getNamingFields(comic, "comic").map((f) => f.label)).toEqual([
      "Chinese",
      "English",
      "Alternative",
    ]);
  });

  it("displays and sorts by the English name: a Comic displays in sort order", () => {
    expect(getDisplayName(comic, "comic")).toBe("Batman");
    expect(getSortName(comic, "comic")).toBe("Batman");
  });
});

// The names are chosen so the orders each replaced would pick another one:
// the old display chains read Alt before Roman and JP, and the old sorts read
// Alt before CN.
describe("one display order and one sort order", () => {
  it("are the server's (app/utils/name_order.py)", () => {
    expect(DISPLAY_ORDER).toEqual(["cn", "en", "roman", "alt", "jp", "kr"]);
    expect(SORT_ORDER).toEqual(["en", "roman", "cn", "alt", "jp", "kr"]);
    expect(SORT_ORDER_DISPLAY_TYPES).toEqual(["comic"]);
    expect(displayOrderFor("comic")).toBe(SORT_ORDER);
    expect(displayOrderFor("series")).toBe(DISPLAY_ORDER);
  });

  it.each([
    ["anime", { anime_name_roman: "Roman", anime_name_alt: "Alt" }, "Roman", "Roman"],
    ["anime-movie", { anime_movie_name_jp: "JP", anime_movie_name_alt: "Alt" }, "Alt", "Alt"],
    ["game", { game_name_roman: "Roman", game_name_alt: "Alt" }, "Roman", "Roman"],
    ["movie", { movie_name_cn: "中", movie_name_alt: "Alt" }, "中", "中"],
    ["tv-show", { tv_name_cn: "中", tv_name_alt: "Alt" }, "中", "中"],
    ["cartoon", { cartoon_name_cn: "中", cartoon_name_alt: "Alt" }, "中", "中"],
    ["book", { book_name_cn: "中", book_name_en: "EN" }, "中", "EN"],
    ["comic", { comic_name_cn: "中", comic_name_en: "EN" }, "EN", "EN"],
    ["h-comic", { h_comic_name_jp: "JP", h_comic_name_kr: "KR" }, "JP", "JP"],
    [
      "series",
      { series_name_cn: "中", series_name_roman: "Roman", series_name_alt: "Alt" },
      "中",
      "Roman",
    ],
    ["franchise", { franchise_name_roman: "Roman", franchise_name_alt: "Alt" }, "Roman", "Roman"],
    ["collection", { collection_name_jp: "JP", collection_name_alt: "Alt" }, "Alt", "Alt"],
  ])("%s displays and sorts by its first filled name", (type, item, display, sort) => {
    expect(getDisplayName(item, type)).toBe(display);
    expect(getSortName(item, type)).toBe(sort);
  });

  it("skips blank names and trims the one it shows", () => {
    expect(getDisplayName({ series_name_cn: "  ", series_name_en: " EN " }, "series")).toBe("EN");
  });

  it("takes either spelling of a type key", () => {
    expect(getDisplayName({ tv_name_cn: "中" }, "tv_show")).toBe("中");
    expect(getDisplayName({ anime_movie_name_cn: "中" }, "anime_movie")).toBe("中");
  });

  it("gives a nameless group its placeholder, or the fallback passed", () => {
    expect(getDisplayName({}, "series")).toBe("Unknown Series");
    expect(getDisplayName({}, "franchise")).toBe("Unknown Title");
    expect(getDisplayName({}, "franchise", "Unknown")).toBe("Unknown");
    expect(getDisplayName({}, "anime")).toBe("");
  });
});

describe("compareTitles", () => {
  const original = String.prototype.localeCompare;
  afterEach(() => {
    String.prototype.localeCompare = original;
  });

  it("puts Latin titles before CJK ones even when the browser collates zh-TW", () => {
    // What a zh-TW browser does to localeCompare with no locale: Han first.
    String.prototype.localeCompare = function (that, locales, options) {
      return original.call(this, that, locales ?? "zh-TW", options);
    };
    expect("黑神話".localeCompare("Alpha")).toBeLessThan(0);
    expect(["黑神話", "Zeta", "Item 10", "Alpha", "Item 2"].sort(compareTitles)).toEqual([
      "Alpha",
      "Item 2",
      "Item 10",
      "Zeta",
      "黑神話",
    ]);
  });

  it("treats a missing name as empty", () => {
    expect(compareTitles(null, "Alpha")).toBeLessThan(0);
    expect(compareTitles(undefined, "")).toBe(0);
  });
});

describe("entitySortName", () => {
  it("reads the English name first, then the display name", () => {
    expect(entitySortName({ name_en: "Kana Hanazawa", display_name: "花澤香菜" })).toBe(
      "Kana Hanazawa",
    );
    expect(entitySortName({ name_cn: "花澤香菜", display_name: "花澤香菜" })).toBe("花澤香菜");
    expect(entitySortName(null)).toBe("");
  });
});

describe("entryHasName", () => {
  it("refuses a form whose every name is blank", () => {
    expect(
      entryHasName({ anime_name_en: "  ", anime_name_cn: "", anime_name_jp: null }, "anime"),
    ).toBe(false);
  });

  // The mirror, on the names the old CN-or-EN check ignored: any one name
  // passes, a KR-only h-comic and an Alt-only anime included.
  it.each([
    ["anime", { anime_name_alt: "Alt" }],
    ["h-comic", { h_comic_name_kr: "KR" }],
    ["tv-show", { tv_name_cn: "CN" }],
  ])("passes a %s with one name", (type, form) => {
    expect(entryHasName(form, type)).toBe(true);
  });
});

describe("entryNameRefusal", () => {
  it("words the refusal as the server does", () => {
    expect(entryNameRefusal("movie")).toBe("A Movie entry needs at least one name.");
    expect(entryNameRefusal("anime-movie")).toBe(
      "An Anime Movie entry needs at least one name.",
    );
    expect(entryNameRefusal("h-comic")).toBe("An H-Comic entry needs at least one name.");
    expect(entryNameRefusal("tv-show")).toBe("A TV Show entry needs at least one name.");
  });
});