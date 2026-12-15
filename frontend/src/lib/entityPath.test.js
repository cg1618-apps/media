import { renderHook } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { choicesPath, entityPath, entitySlug, slugify, useEntityHref } from "./entityPath";

// useEntityHref reads the session through useAuth; this stands in for the
// provider with a fixed permission list.
const { authValue } = vi.hoisted(() => ({ authValue: { current: null } }));
vi.mock("../contexts/AuthContext", () => ({ useAuth: () => authValue.current }));

describe("slugify", () => {
  it("lowercases and hyphenates", () => {
    expect(slugify("Fullmetal Alchemist: Brotherhood")).toBe(
      "fullmetal-alchemist-brotherhood",
    );
  });

  it("folds accents to ASCII", () => {
    expect(slugify("Pokémon Café")).toBe("pokemon-cafe");
  });

  it("collapses runs of punctuation and trims the edges", () => {
    expect(slugify("  --K-On!!  ")).toBe("k-on");
  });

  it("returns empty for text with no Latin characters", () => {
    expect(slugify("钢之炼金术师")).toBe("");
  });

  it("truncates a long title at a hyphen boundary", () => {
    // Untruncated slug is 84 chars, well past the 60-char limit, with a
    // hyphen inside the first 60 chars for the boundary logic to find.
    const long =
      "the melancholy of haruhi suzumiya the disappearance of haruhi suzumiya movie edition";
    const fullSlug = long.replace(/ /g, "-");
    const out = slugify(long);
    expect(out.length).toBeLessThanOrEqual(60);
    expect(out.endsWith("-")).toBe(false);
    // The result is a whole-word prefix of the untruncated slug: it stops
    // exactly at a hyphen rather than mid-word.
    expect(fullSlug.startsWith(`${out}-`)).toBe(true);
  });

  it("falls back to a hard cut when there is no hyphen to break on", () => {
    // A single 70-char run of letters: slugify never inserts a hyphen, so
    // the first 60 chars contain none either and lastIndexOf("-") is -1,
    // exercising the fallback branch instead of the boundary branch.
    const long = "a".repeat(70);
    const out = slugify(long);
    expect(out).toHaveLength(60);
    expect(out).not.toHaveLength(0);
  });

  it("leaves a slug at or under the limit untouched", () => {
    const exactly60 = "a".repeat(60);
    expect(slugify(exactly60)).toBe(exactly60);
  });

  it("survives null and undefined", () => {
    expect(slugify(null)).toBe("");
    expect(slugify(undefined)).toBe("");
  });
});

describe("entitySlug", () => {
  it("prefers the English name over the Chinese one", () => {
    const anime = {
      anime_name_cn: "钢之炼金术师",
      anime_name_en: "Fullmetal Alchemist",
    };
    expect(entitySlug("anime", anime)).toBe("fullmetal-alchemist");
  });

  it("falls back to roman, then alt", () => {
    expect(entitySlug("anime", { anime_name_roman: "Hagane no Renkinjutsushi" })).toBe(
      "hagane-no-renkinjutsushi",
    );
    expect(entitySlug("anime", { anime_name_alt: "FMA" })).toBe("fma");
  });

  it("is empty when only a Chinese name exists", () => {
    expect(entitySlug("anime", { anime_name_cn: "钢之炼金术师" })).toBe("");
  });

  it("knows the irregular prefixes", () => {
    expect(entitySlug("anime-movie", { anime_movie_name_en: "Your Name" })).toBe("your-name");
    expect(entitySlug("tv-show", { tv_name_en: "Breaking Bad" })).toBe("breaking-bad");
  });

  it("uses the bare name columns for entity types", () => {
    expect(entitySlug("person", { name_en: "Hiroshi Kamiya" })).toBe("hiroshi-kamiya");
    expect(entitySlug("studio", { name_en: "Studio Bones" })).toBe("studio-bones");
  });

  it("uses list_name for an order", () => {
    expect(entitySlug("order", { list_name: "Release Order" })).toBe("release-order");
  });
});

describe("entityPath", () => {
  it("builds id and slug", () => {
    const anime = { public_id: 47, anime_name_en: "Fullmetal Alchemist" };
    expect(entityPath("anime", anime)).toBe("/anime/47/fullmetal-alchemist");
  });

  it("omits the slug when there is no Latin name", () => {
    expect(entityPath("anime", { public_id: 93, anime_name_cn: "钢之炼金术师" })).toBe(
      "/anime/93",
    );
  });

  it("returns empty when the entity has no public_id, so callers can skip the link", () => {
    expect(entityPath("anime", { anime_name_en: "Nameless" })).toBe("");
    expect(entityPath("anime", null)).toBe("");
  });
});

describe("display_name fallback", () => {
  it("slugs a ref that carries only a Latin display_name", () => {
    expect(entityPath("person", { public_id: 8, display_name: "Hayao Miyazaki" })).toBe(
      "/person/8/hayao-miyazaki",
    );
  });

  it("omits the slug when the display_name is CJK", () => {
    expect(entityPath("person", { public_id: 8, display_name: "宮崎駿" })).toBe(
      "/person/8",
    );
  });

  it("prefers a real name column over display_name", () => {
    expect(
      entityPath("studio", {
        public_id: 3,
        name_en: "Studio Ghibli",
        display_name: "吉卜力",
      }),
    ).toBe("/studio/3/studio-ghibli");
  });
});

describe("identity", () => {
  it("slugs an identity by its unprefixed English name", () => {
    expect(
      entityPath("identity", {
        public_id: 3,
        name_en: "Edogawa Conan",
        name_cn: "江户川柯南",
        display_name: "江户川柯南",
      }),
    ).toBe("/identity/3/edogawa-conan");
  });

  it("falls back to name_alt, then a Latin display_name", () => {
    expect(entityPath("identity", { public_id: 3, name_alt: "Conan" })).toBe(
      "/identity/3/conan",
    );
    expect(entityPath("identity", { public_id: 3, display_name: "Edogawa Conan" })).toBe(
      "/identity/3/edogawa-conan",
    );
  });
});

describe("useEntityHref", () => {
  // Each kind of entity page has its own key. Without it that kind gets "" -
  // which every link component reads as plain text - and every other type
  // keeps its path, so a guest still reaches entries and groups.
  const KEY_FOR = {
    studio: "view.studio",
    publisher: "view.publisher",
    person: "view.person",
    character: "view.character",
    identity: "view.character",
  };
  const ALL_ENTITY_KEYS = [...new Set(Object.values(KEY_FOR))];
  function hrefFor(permissions, type, entity) {
    authValue.current = { has: (p) => permissions.includes(p) };
    const { result } = renderHook(() => useEntityHref());
    return result.current(type, entity);
  }

  const person = { public_id: 5, name_en: "Yamada Naoko" };

  it("returns no path to an entity for a viewer without any entity key", () => {
    for (const type of Object.keys(KEY_FOR)) {
      expect(hrefFor([], type, person), type).toBe("");
    }
  });

  it("links each kind on its own key and no other kind's", () => {
    for (const [type, key] of Object.entries(KEY_FOR)) {
      // Every key but this kind's: the refusal has the other three to
      // fall back on, so a "" is this kind's key missing and nothing else.
      const others = ALL_ENTITY_KEYS.filter((k) => k !== key);
      expect(hrefFor(others, type, person), type).toBe("");
      // Mirror: this kind's key alone links it.
      expect(hrefFor([key], type, person), type).toBe(`/${type}/5/yamada-naoko`);
    }
  });

  it("does not accept the retired view.entities key", () => {
    expect(hrefFor(["view.entities"], "person", person)).toBe("");
  });

  it("keeps a guest's links to entries and groups", () => {
    expect(hrefFor([], "franchise", { public_id: 2, franchise_name_en: "Mushishi" })).toBe(
      "/franchise/2/mushishi",
    );
  });
});

describe("choicesPath", () => {
  it("is /choices/<type>/<public_id>, with no slug", () => {
    expect(choicesPath("game", { public_id: 12, game_name_en: "Elden Ring" })).toBe("/choices/game/12");
    expect(choicesPath("h-game", { public_id: 3 })).toBe("/choices/h-game/3");
  });

  it("is empty without a public id", () => {
    expect(choicesPath("game", null)).toBe("");
    expect(choicesPath("game", { system_id: "x" })).toBe("");
  });
});
