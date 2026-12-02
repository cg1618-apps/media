import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter, Route, Routes, useLocation } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import Character from "./Character";
import { ToastProvider } from "../../hooks/useToast";

// Reassigned per test: a guest by default, an admin where a test says so.
let auth;
vi.mock("../../contexts/AuthContext", () => ({ useAuth: () => auth }));
// The remark list, resources and personal notes are NotesTemplate's to test; here only
// that the page hands it this record as the owner.
vi.mock("../notes/NotesTemplate", () => ({
  default: ({ ownerType, ownerId }) => (
    <div data-testid="entity-notes" data-owner-type={ownerType} data-owner-id={ownerId} />
  ),
}));
// Toasts are recorded rather than rendered: ToastProvider draws nothing.
const toast = vi.hoisted(() => ({ showToast: vi.fn() }));
vi.mock("../../hooks/useToast", () => ({
  ToastProvider: ({ children }) => children,
  useToast: () => toast,
}));
// The page is behind its kind's view key, so its viewer holds the entity
// keys and the cards on it link (useEntityHref).
const ENTITY_KEYS = ["view.studio", "view.publisher", "view.person", "view.character"];
const holdsEntityKeys = (p) => ENTITY_KEYS.includes(p);

const CHARACTER = {
  system_id: "c1",
  name_en: "Yuki Nagato",
  name_cn: null,
  name_jp: "長門有希",
  name_alt: null,
  display_name_field: "en",
  display_name: "Yuki Nagato",
  gender: "女",
  role: "Core",
  my_rating: null,
  photo_file: null,
  display_photo_file: "library/haruhi-cover.jpg",
  remark: null,
  casting_count: 2,
};

const ENTRIES = {
  groups: [
    {
      media_type: "anime",
      nav_path: "/anime",
      entries: [
        {
          system_id: "a1",
          display_name: "Haruhi Suzumiya",
          cover_image_file: null,
          release_date: "2006-04-02",
          remark: "flashback only",
          seiyuu: [
            { display_name: "Minori Chihara", system_id: "p1", public_id: 1, remark: null },
            { display_name: "Second Voice", system_id: "p2", public_id: 2, remark: "child" },
          ],
        },
      ],
    },
    {
      media_type: "manga",
      nav_path: "/manga",
      entries: [],
    },
  ],
};

function mockFetch({ character = CHARACTER, entries = ENTRIES, characterOk = true } = {}) {
  global.fetch = vi.fn((url, init = {}) => {
    if (init.method === "PUT") {
      const body = JSON.parse(init.body);
      return Promise.resolve({
        ok: true,
        status: 200,
        json: () =>
          Promise.resolve({
            owner_type: "character",
            owner_id: "c1",
            my_rating: body.my_rating ?? null,
            expectation: null,
          }),
      });
    }
    if (init.method === "PATCH") {
      return Promise.resolve({
        ok: true,
        status: 200,
        json: () => Promise.resolve({ ...character, ...JSON.parse(init.body) }),
      });
    }
    if (String(url).endsWith("/entries")) {
      return Promise.resolve({ ok: true, json: () => Promise.resolve(entries) });
    }
    return Promise.resolve({
      ok: characterOk,
      status: characterOk ? 200 : 404,
      json: () => Promise.resolve(character),
    });
  });
}

function WhereAmI() {
  const location = useLocation();
  return <p>at {location.pathname + location.search}</p>;
}

function renderPage(path = "/character/c1") {
  return render(
    <QueryClientProvider client={new QueryClient()}>
    <ToastProvider>
      <MemoryRouter initialEntries={[path]}>
        <Routes>
          <Route path="/character/:publicId/:slug?" element={<Character />} />
          <Route path="/modify" element={<WhereAmI />} />
        </Routes>
      </MemoryRouter>
    </ToastProvider>
    </QueryClientProvider>,
  );
}

function patchCalls() {
  return fetch.mock.calls.filter(([, init]) => init?.method === "PATCH");
}

function putCalls() {
  return fetch.mock.calls.filter(([, init]) => init?.method === "PUT");
}

beforeEach(() => {
  auth = { isAdmin: false, has: holdsEntityKeys };
  mockFetch();
});

describe("Character detail page", () => {
  it("heads the page with the display name", async () => {
    renderPage();
    expect(
      await screen.findByRole("heading", { name: "Yuki Nagato" }),
    ).toBeInTheDocument();
  });

  it("groups entries by media type and names the seiyuu in each", async () => {
    renderPage();
    expect(
      await screen.findByRole("link", { name: /Haruhi Suzumiya/ }),
    ).toHaveAttribute("href", "/anime/a1");
    expect(screen.getByText("Anime")).toBeInTheDocument();
    // The seiyuu link is a genuine assertion on href, not just visible text.
    expect(screen.getByRole("link", { name: "Minori Chihara" })).toHaveAttribute(
      "href",
      "/person/1/minori-chihara",
    );
  });

  it("shows the casting's own remark on its appearance", async () => {
    renderPage();
    expect(await screen.findByText("flashback only")).toHaveAttribute(
      "data-cast-remark",
    );
  });

  it("names every seiyuu of an entry, with the remark that tells them apart", async () => {
    renderPage();
    expect(
      await screen.findByRole("link", { name: "Second Voice (child)" }),
    ).toHaveAttribute("href", "/person/2/second-voice");
  });

  it("names what the character is called in an entry that credits another name", async () => {
    mockFetch({
      entries: {
        groups: [
          {
            media_type: "anime",
            nav_path: "/anime",
            entries: [
              { ...ENTRIES.groups[0].entries[0], casting_id: "k1", credited_name: "AAA" },
            ],
          },
        ],
      },
    });
    renderPage();
    expect(await screen.findByText("as AAA")).toBeInTheDocument();
  });

  it("names no other name on an appearance without one", async () => {
    renderPage();
    await screen.findByRole("link", { name: /Haruhi Suzumiya/ });
    expect(screen.queryByText(/^as /)).toBeNull();
  });

  it("renders an empty group rather than hiding it when every entry is hidden", async () => {
    renderPage();
    // The manga group has zero visible entries, but the group heading and its
    // placeholder text must still render - it is not omitted.
    expect(await screen.findByText("Manga")).toBeInTheDocument();
    expect(
      screen.getByText("Nothing you can see here."),
    ).toBeInTheDocument();
  });

  it("says there are no appearances rather than rendering an empty page", async () => {
    mockFetch({ entries: { groups: [] } });
    renderPage();
    expect(await screen.findByText(/No appearances/i)).toBeInTheDocument();
  });

  it("renders the not-found state when the character is missing", async () => {
    mockFetch({ characterOk: false, character: { detail: "Character not found." } });
    renderPage();
    expect(await screen.findByText(/Character not found/i)).toBeInTheDocument();
  });

  it("shows the server-resolved display photo", async () => {
    renderPage();
    expect(await screen.findByAltText("Yuki Nagato photo")).toHaveAttribute(
      "src",
      "/static/library/haruhi-cover.jpg",
    );
  });

  it("shows the character's own role beside gender on the Profile card", async () => {
    renderPage();
    await screen.findByRole("heading", { name: "Yuki Nagato" });
    const profile = screen.getByText("Profile").closest("section");
    expect(within(profile).getByText("Role")).toBeInTheDocument();
    expect(within(profile).getByText("Core")).toBeInTheDocument();
    expect(within(profile).getByText("女")).toBeInTheDocument();
  });

  it("shows appearance and trait as chips on the Profile card, in stored order", async () => {
    mockFetch({
      character: { ...CHARACTER, appearance: ["Short Hair", "Glasses"], trait: ["Kuudere"] },
    });
    renderPage();
    await screen.findByRole("heading", { name: "Yuki Nagato" });
    const profile = screen.getByText("Profile").closest("section");
    const appearance = within(profile).getByText("Appearance").nextElementSibling;
    expect([...appearance.querySelectorAll("span span")].map((c) => c.textContent)).toEqual([
      "Short Hair",
      "Glasses",
    ]);
    expect(within(profile).getByText("Kuudere")).toBeInTheDocument();
  });

  it("reads an empty tag list as a dash, like any unset row", async () => {
    mockFetch({ character: { ...CHARACTER, appearance: [], trait: [] } });
    renderPage();
    await screen.findByRole("heading", { name: "Yuki Nagato" });
    const profile = screen.getByText("Profile").closest("section");
    expect(within(profile).getByText("Appearance").nextElementSibling).toHaveTextContent("—");
    expect(within(profile).getByText("Trait").nextElementSibling).toHaveTextContent("—");
  });

  it("lists MyAnimeList and AniList in the links card, and nowhere else", async () => {
    const link = "https://myanimelist.net/character/251/Yuki_Nagato";
    const anilist = "https://anilist.co/character/251";
    mockFetch({
      character: { ...CHARACTER, mal_link: link, mal_id: 251, anilist_link: anilist },
    });
    renderPage();
    const links = await screen.findByRole("region", { name: "Links" });
    expect(within(links).getByRole("link", { name: "MyAnimeList" })).toHaveAttribute(
      "href",
      link,
    );
    expect(within(links).getByRole("link", { name: "AniList" })).toHaveAttribute(
      "href",
      anilist,
    );
    // No button beside the name, no MAL row in the profile.
    expect(screen.queryByRole("link", { name: "Open on MyAnimeList" })).toBeNull();
    const profile = screen.getByText("Profile").closest("section");
    expect(within(profile).queryByText("MAL")).toBeNull();
  });

  it("draws no links card for a character linked nowhere", async () => {
    mockFetch();
    renderPage();
    await screen.findByRole("heading", { name: "Yuki Nagato" });
    expect(screen.queryByRole("region", { name: "Links" })).toBeNull();
  });

  it("sets the appearance count on the kind line above the name", async () => {
    renderPage();
    await screen.findByRole("heading", { level: 1, name: "Yuki Nagato" });
    const count = screen.getByText(/^\d+ appearances?$/);
    expect(count.parentElement).toHaveTextContent(/^Character/);
  });

  it("lists the names it has on a Naming card, and no row for an unset one", async () => {
    renderPage();
    await screen.findByRole("heading", { name: "Yuki Nagato" });
    const naming = screen.getByText("Naming").closest("section");
    for (const label of ["English", "Japanese"]) {
      expect(within(naming).getByText(label)).toBeInTheDocument();
    }
    for (const label of ["Chinese", "Alternative"]) {
      expect(within(naming).queryByText(label)).not.toBeInTheDocument();
    }
    expect(within(naming).getByText("長門有希")).toBeInTheDocument();
  });

  describe("identities", () => {
    const IDENTITY = {
      system_id: "i1",
      public_id: 3,
      display_name: "Edogawa Conan",
      display_gender: "男",
      display_photo_file: null,
    };
    const IDENTITY_ENTRIES = {
      groups: [
        {
          media_type: "anime",
          nav_path: "/anime",
          entries: [
            { system_id: "e1", casting_id: "k1", display_name: "Detective Conan", identity_name: null, seiyuu: [] },
            { system_id: "e1", casting_id: "k2", display_name: "Detective Conan", identity_name: "Edogawa Conan", seiyuu: [] },
          ],
        },
      ],
    };

    it("lists identities and one appearance card per cast row", async () => {
      mockFetch({
        character: { ...CHARACTER, identities: [IDENTITY] },
        entries: IDENTITY_ENTRIES,
      });
      renderPage();
      expect(await screen.findByRole("heading", { name: /identities/i })).toBeInTheDocument();
      expect(screen.getAllByText("Detective Conan")).toHaveLength(2);
      expect(screen.getByText("as Edogawa Conan")).toBeInTheDocument();
    });

    it("lists an identity's other names under its headline", async () => {
      mockFetch({
        character: {
          ...CHARACTER,
          identities: [
            {
              ...IDENTITY,
              name_en: "Edogawa Conan",
              name_cn: "江户川柯南",
              name_jp: "江戸川コナン",
              name_alt: null,
            },
          ],
        },
      });
      renderPage();
      await screen.findByRole("heading", { name: /identities/i });
      expect(screen.getByText("江户川柯南")).toBeInTheDocument();
      expect(screen.getByText("江戸川コナン")).toBeInTheDocument();
      // The displayed name is the headline only, not repeated as an extra line.
      expect(screen.getAllByText("Edogawa Conan")).toHaveLength(1);
    });

    it("links each identity card to the identity's own page", async () => {
      mockFetch({
        character: {
          ...CHARACTER,
          identities: [IDENTITY, { ...IDENTITY, system_id: "i2", public_id: 4, display_name: "Other" }],
        },
      });
      renderPage();
      await screen.findByRole("heading", { name: /identities/i });
      expect(screen.getByRole("link", { name: /Edogawa Conan/ })).toHaveAttribute(
        "href",
        "/identity/3/edogawa-conan",
      );
      expect(screen.getByRole("link", { name: /Other/ })).toHaveAttribute(
        "href",
        "/identity/4/other",
      );
    });

    it("draws no Identities section for a character without any", async () => {
      renderPage();
      await screen.findByRole("heading", { name: "Yuki Nagato" });
      expect(screen.queryByRole("heading", { name: /identities/i })).toBeNull();
    });
  });

  describe("as a guest", () => {
    it("shows no admin controls, and the rating as text", async () => {
      mockFetch({ character: { ...CHARACTER, my_rating: "A", remark: "Quiet." } });
      renderPage();
      await screen.findByRole("heading", { name: "Yuki Nagato" });
      expect(screen.queryByRole("button", { name: "Edit this character" })).not.toBeInTheDocument();
      expect(screen.queryByLabelText("My rating")).not.toBeInTheDocument();
      expect(screen.queryByLabelText("Remark")).not.toBeInTheDocument();
      expect(screen.getByLabelText("Rating A")).toBeInTheDocument();
    });
  });

  describe("as a member holding self.list", () => {
    // The guest test renders the same character; only the permission differs, so
    // the select's presence here is self.list's doing.
    beforeEach(() => {
      auth = { isAdmin: false, has: (p) => p === "self.list" || holdsEntityKeys(p) };
    });

    it("edits its own rating, with no admin controls", async () => {
      const user = userEvent.setup();
      mockFetch({ character: { ...CHARACTER, my_rating: "A", remark: "Quiet." } });
      renderPage();
      await user.selectOptions(await screen.findByLabelText("My rating"), "B");
      await waitFor(() => expect(putCalls()).toHaveLength(1));
      expect(putCalls()[0][0]).toBe("/api/me/ratings/character/c1");
      expect(screen.queryByRole("button", { name: "Edit this character" })).not.toBeInTheDocument();
      expect(screen.queryByLabelText("Remark")).not.toBeInTheDocument();
    });

    it("saves my rating as its own, through /api/me/ratings, and shows it", async () => {
      const user = userEvent.setup();
      renderPage();
      await user.selectOptions(await screen.findByLabelText("My rating"), "A+");
      await waitFor(() => expect(putCalls()).toHaveLength(1));
      const [url, init] = putCalls()[0];
      expect(url).toBe("/api/me/ratings/character/c1");
      expect(JSON.parse(init.body)).toEqual({ my_rating: "A+" });
      expect(patchCalls()).toHaveLength(0);
      expect(await screen.findByLabelText("Rating A+")).toBeInTheDocument();
    });

    it("saves Unrated as null", async () => {
      const user = userEvent.setup();
      mockFetch({ character: { ...CHARACTER, my_rating: "B" } });
      renderPage();
      await user.selectOptions(await screen.findByLabelText("My rating"), "");
      await waitFor(() => expect(putCalls()).toHaveLength(1));
      expect(JSON.parse(putCalls()[0][1].body)).toEqual({ my_rating: null });
    });
  });

  describe("as an admin", () => {
    // Root holds every key but the self.* family, as AuthContext's has() does:
    // an admin keeps no personal data, so it has no rating of its own.
    beforeEach(() => {
      auth = { isAdmin: true, has: (p) => !p.startsWith("self.") };
    });

    it("draws no rating editor", async () => {
      renderPage();
      await screen.findByRole("button", { name: "Edit this character" });
      expect(screen.queryByLabelText("My rating")).not.toBeInTheDocument();
    });

    it("links Edit to this character's Modify editor", async () => {
      const user = userEvent.setup();
      renderPage();
      await user.click(await screen.findByRole("button", { name: "Edit this character" }));
      expect(
        await screen.findByText("at /modify?id=c1&type=character"),
      ).toBeInTheDocument();
    });



  });
});

// The remark list, resources and personal notes are this character's notes block.
it("draws the remark list, resources and personal notes for this character", async () => {
  renderPage();
  const notes = await screen.findByTestId("entity-notes");
  expect(notes).toHaveAttribute("data-owner-type", "character");
  expect(notes.getAttribute("data-owner-id")).toBeTruthy();
});

describe("the character's firsts", () => {
  it("lists only the firsts that are set, under First Appearances", async () => {
    mockFetch({
      character: { ...CHARACTER, first_mention: "第1卷 第3章", first_encounter: "S1 ep 8" },
    });
    renderPage();
    const card = (await screen.findByText("First Appearances")).closest("section");
    expect(within(card).getByText("First Mention")).toBeInTheDocument();
    expect(within(card).getByText("第1卷 第3章")).toBeInTheDocument();
    expect(within(card).getByText("First Encounter")).toBeInTheDocument();
    expect(within(card).getByText("S1 ep 8")).toBeInTheDocument();
    expect(within(card).queryByText("First Appearance")).toBeNull();
  });

  it("shows no First Appearances card when none is set", async () => {
    renderPage();
    await screen.findByRole("heading", { name: "Yuki Nagato" });
    expect(screen.queryByText("First Appearances")).toBeNull();
  });
});

describe("Character Autofill & update", () => {
  const ADMIN = { isAdmin: true, has: (p) => !p.startsWith("self.") };
  const LINKED = {
    ...CHARACTER,
    mal_id: 251,
    mal_link: "https://myanimelist.net/character/251",
  };

  function autofillCalls() {
    return fetch.mock.calls.filter(
      ([url, init]) => init?.method === "POST" && String(url).endsWith("/autofill"),
    );
  }

  it("is not offered to a viewer who cannot edit the catalogue", async () => {
    mockFetch({ character: LINKED });
    renderPage();
    await screen.findByRole("heading", { name: "Yuki Nagato" });
    expect(screen.queryByRole("button", { name: /Autofill/ })).not.toBeInTheDocument();
  });

  it("is not offered for a character with no MAL link", async () => {
    auth = ADMIN;
    renderPage();
    await screen.findByRole("button", { name: "Edit this character" });
    expect(screen.queryByRole("button", { name: /Autofill/ })).not.toBeInTheDocument();
  });

  it("fills from MAL and shows what came back", async () => {
    auth = ADMIN;
    mockFetch({ character: LINKED });
    const user = userEvent.setup();
    renderPage();
    const button = await screen.findByRole("button", { name: "Autofill & update" });
    mockFetch({ character: { ...LINKED, display_name: "Nagato Yuki" } });
    await user.click(button);

    await waitFor(() => expect(autofillCalls()).toHaveLength(1));
    expect(autofillCalls()[0][0]).toBe("/api/character/c1/autofill");
    expect(await screen.findByRole("heading", { name: "Nagato Yuki" })).toBeInTheDocument();
    await waitFor(() =>
      expect(toast.showToast).toHaveBeenCalledWith("success", "Autofill completed"),
    );
  });

  it("shows a failed source in yellow, and still takes what came back", async () => {
    auth = ADMIN;
    mockFetch({ character: LINKED });
    const user = userEvent.setup();
    renderPage();
    const button = await screen.findByRole("button", { name: "Autofill & update" });
    mockFetch({
      character: {
        ...LINKED,
        display_name: "Nagato Yuki",
        autofill_warnings: ["MAL: fetch failed (unavailable)"],
      },
    });
    await user.click(button);

    expect(await screen.findByRole("heading", { name: "Nagato Yuki" })).toBeInTheDocument();
    await waitFor(() =>
      expect(toast.showToast).toHaveBeenCalledWith(
        "warning",
        "Autofill ran, but: MAL: fetch failed (unavailable)",
      ),
    );
  });

  it("toasts the reason when there is nothing to fetch", async () => {
    auth = ADMIN;
    mockFetch({ character: LINKED });
    const user = userEvent.setup();
    renderPage();
    const button = await screen.findByRole("button", { name: "Autofill & update" });
    global.fetch = vi.fn(() =>
      Promise.resolve({
        ok: false,
        status: 422,
        statusText: "Unprocessable Entity",
        json: () => Promise.resolve({ detail: "This character has no MAL link to autofill from." }),
      }),
    );
    await user.click(button);

    await waitFor(() =>
      expect(toast.showToast).toHaveBeenCalledWith(
        "error",
        "This character has no MAL link to autofill from.",
      ),
    );
    expect(screen.getByRole("heading", { name: "Yuki Nagato" })).toBeInTheDocument();
  });
});
