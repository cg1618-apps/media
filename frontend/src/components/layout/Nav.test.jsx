import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ThemeProvider } from "../../contexts/ThemeContext";
import Nav from "./Nav";

// Nav pulls the session from context and fires search requests on typing;
// neither is what these tests are about.
// Nav asks has(permission) rather than reading isAdmin directly, so the mock
// answers from the same flag the tests already toggle: isAdmin true holds
// every permission there is, isAdmin false holds none of the manage.* or
// admin.* keys - only the member keys (the media types, self.list and the
// view.* family), which most of these tests don't exercise and so hold by
// default. `auth.member = false` makes the session a real guest, holding the
// nine ordinary media types and nothing else, which is what the guest-scope
// tests below set up. `auth.held`, when a test sets it, replaces all of that
// with an exact list - the shape /me's `permissions` has.
const MEDIA_TYPE_KEYS = [
  "media_type.anime",
  "media_type.anime-movie",
  "media_type.manga",
  "media_type.book",
  "media_type.game",
  "media_type.tv-show",
  "media_type.movie",
  "media_type.cartoon",
  "media_type.comic",
];
const GUEST_KEYS = new Set(MEDIA_TYPE_KEYS);
const MEMBER_KEYS = new Set([
  ...MEDIA_TYPE_KEYS,
  "self.list",
  "view.studio",
  "view.publisher",
  "view.person",
  "view.character",
  "view.search",
  "view.random_picker",
]);
const auth = {
  isAdmin: false,
  member: true,
  username: null,
  // The chip names the ROLE. isAdmin is has(manage.catalog), which `super`
  // holds too, so a chip driven by isAdmin alone cannot tell them apart.
  role: "guest",
  // self.requests is held only when a test says so, so the Requests link's
  // refusal case still holds every other member key.
  filesRequests: false,
  has: (permission) =>
    auth.held
      ? auth.held.includes(permission)
      : permission === "self.requests"
        ? auth.filesRequests
        : auth.isAdmin ||
          GUEST_KEYS.has(permission) ||
          (auth.member && MEMBER_KEYS.has(permission)),
  hasFeature: (feature) => (auth.features ?? []).includes(feature),
  refetchAuth: vi.fn(),
};
vi.mock("../../contexts/AuthContext", () => ({ useAuth: () => auth }));
const { hardNavigate } = vi.hoisted(() => ({ hardNavigate: vi.fn() }));
vi.mock("../../lib/hardNavigate", () => ({ hardNavigate }));
vi.mock("../../hooks/useToast", () => ({
  useToast: () => ({ showToast: vi.fn() }),
}));

beforeEach(() => {
  auth.isAdmin = false;
  auth.member = true;
  auth.username = null;
  auth.role = "guest";
  auth.filesRequests = false;
  delete auth.held;
  delete auth.features;
  delete auth.visibleGatedTypes;
  hardNavigate.mockClear();
  vi.stubGlobal(
    "fetch",
    vi.fn(() => Promise.resolve({ ok: true, json: () => Promise.resolve([]) })),
  );
});

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("the role chip names the role", () => {
  it("reads SUPER for a super account, not ADMIN", async () => {
    auth.isAdmin = true; // super holds manage.catalog, so this is true for it
    auth.username = "cg1618";
    auth.role = "super";
    renderNav("/");
    // By title, not by text: "Admin" is also a nav LINK, so a bare text
    // query matches the thing this test is not about.
    const chips = await screen.findAllByTitle("Your role");
    expect(chips[0]).toHaveTextContent(/^super$/i);
  });

  it("still reads ADMIN for the admin account", async () => {
    // The admin's real /me: its fixed set, and isAdmin false - it holds no
    // manage.catalog - so the chip has to be drawn on admin.authz.
    auth.held = [...ADMIN_PERMISSIONS];
    auth.username = "admin";
    auth.role = "admin";
    renderNav("/");
    const chips = await screen.findAllByTitle("Your role");
    expect(chips[0]).toHaveTextContent(/^admin$/i);
  });
});

// The admin role's fixed set (ADMIN_FIXED_PERMISSIONS in
// app/services/rbac/permissions.py), as /me's `permissions` carries it.
const ADMIN_PERMISSIONS = [
  "admin.authz",
  "manage.pipelines",
  "manage.requests",
  "manage.announcements",
  "manage.options",
  "manage.images",
  "manage.resources",
];
// A `user` as seeded (default_user_permissions): no manage.* key at all.
const USER_PERMISSIONS = [
  ...MEDIA_TYPE_KEYS,
  "view.search",
  "view.personal",
  "self.list",
  "self.personal_notes",
  "self.requests",
  "self.password",
];

function renderNav(route = "/") {
  return render(
    <ThemeProvider>
      <MemoryRouter initialEntries={[route]}>
        <Nav />
      </MemoryRouter>
    </ThemeProvider>,
  );
}

function drawer() {
  return document.querySelector("[data-nav-drawer]");
}

function tab(name) {
  return screen.getByRole("button", { name: new RegExp(name, "i") });
}

describe("Nav tabs", () => {
  it("marks the tab the current route sits under", () => {
    renderNav("/library/manga");
    expect(tab("library")).toHaveAttribute("aria-current", "page");
    expect(tab("track")).not.toHaveAttribute("aria-current");
  });

  it("marks the tab from a detail page, not just its library", () => {
    renderNav("/franchise/42");
    expect(tab("library")).toHaveAttribute("aria-current", "page");
  });

  it("marks no tab on routes outside every section", () => {
    renderNav("/");
    for (const label of ["library", "track", "explore"]) {
      expect(tab(label)).not.toHaveAttribute("aria-current");
    }
  });
});

describe("Nav panels", () => {
  it("opens a panel on click and closes it on a second click", async () => {
    const user = userEvent.setup();
    renderNav("/");
    expect(tab("track")).toHaveAttribute("aria-expanded", "false");

    await user.click(tab("track"));
    expect(tab("track")).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByRole("link", { name: /plan/i })).toBeInTheDocument();

    await user.click(tab("track"));
    expect(tab("track")).toHaveAttribute("aria-expanded", "false");
  });

  it("closes an open panel on Escape and returns focus to its tab", async () => {
    const user = userEvent.setup();
    renderNav("/");

    await user.click(tab("explore"));
    expect(tab("explore")).toHaveAttribute("aria-expanded", "true");

    await user.keyboard("{Escape}");
    expect(tab("explore")).toHaveAttribute("aria-expanded", "false");
    expect(tab("explore")).toHaveFocus();
  });

  it("groups Collection, Franchise and Series away from ACG and Reality", async () => {
    const user = userEvent.setup();
    renderNav("/");

    await user.click(tab("library"));
    const panel = document.querySelector("[data-nav-panel]");
    const columns = ["Groups", "ACG", "Reality"];
    for (const heading of columns) {
      expect(within(panel).getByText(heading)).toBeInTheDocument();
    }
    // Collection sits in the Groups column, not under Reality.
    const groupsColumn = within(panel).getByText("Groups").parentElement;
    for (const name of [/collection/i, /franchise/i, /series/i]) {
      expect(within(groupsColumn).getByRole("link", { name })).toBeInTheDocument();
    }
    expect(within(panel).queryByText("AniManga")).toBeNull();
  });
});

describe("Nav gated types", () => {
  it("draws no Restricted tab for a session that cannot see the type", async () => {
    const user = userEvent.setup();
    auth.isAdmin = true; // every permission: the gate is the mode, not a role
    auth.visibleGatedTypes = [];
    renderNav("/");
    expect(screen.queryByRole("button", { name: /restricted/i })).toBeNull();
    await user.click(tab("library"));
    const panel = document.querySelector("[data-nav-panel]");
    expect(within(panel).getByRole("link", { name: /^manga$/i })).toBeInTheDocument();
    expect(within(panel).queryByRole("link", { name: /h-comic/i })).toBeNull();
  });

  it("offers H-Comic under Restricted once /api/auth/me names the type", async () => {
    const user = userEvent.setup();
    auth.visibleGatedTypes = ["h-comic"];
    renderNav("/");
    await user.click(tab("restricted"));
    const panel = document.querySelector("[data-nav-panel]");
    expect(within(panel).getByRole("link", { name: /h-comic/i })).toHaveAttribute(
      "href",
      "/library/h-comic",
    );
  });

  it("keeps H-Comic out of the Library panel even when it is visible", async () => {
    const user = userEvent.setup();
    auth.visibleGatedTypes = ["h-comic"];
    renderNav("/");
    await user.click(tab("library"));
    const panel = document.querySelector("[data-nav-panel]");
    expect(within(panel).getByRole("link", { name: /^manga$/i })).toBeInTheDocument();
    expect(within(panel).queryByRole("link", { name: /h-comic/i })).toBeNull();
  });

  it("marks the Restricted tab, not Library, on an h-comic page", () => {
    auth.visibleGatedTypes = ["h-comic"];
    renderNav("/h-comic/3/some-title");
    expect(tab("restricted")).toHaveAttribute("aria-current", "page");
    expect(tab("library")).not.toHaveAttribute("aria-current");
  });

  it("offers no H-Game link to a session that sees only h-comic", async () => {
    const user = userEvent.setup();
    auth.isAdmin = true;
    auth.visibleGatedTypes = ["h-comic"];
    renderNav("/");
    await user.click(tab("restricted"));
    const panel = document.querySelector("[data-nav-panel]");
    expect(within(panel).getByRole("link", { name: /h-comic/i })).toBeInTheDocument();
    expect(within(panel).queryByRole("link", { name: /h-game/i })).toBeNull();
  });

  it("offers the H-Game link once /api/auth/me names h-game", async () => {
    const user = userEvent.setup();
    auth.visibleGatedTypes = ["h-comic", "h-game"];
    renderNav("/");
    await user.click(tab("restricted"));
    const panel = document.querySelector("[data-nav-panel]");
    expect(within(panel).getByRole("link", { name: /h-game/i })).toHaveAttribute(
      "href",
      "/library/h-game",
    );
  });

  it("offers no Hentai link to a session that sees the other gated types", async () => {
    const user = userEvent.setup();
    auth.isAdmin = true;
    auth.visibleGatedTypes = ["h-comic", "h-game"];
    renderNav("/");
    await user.click(tab("restricted"));
    const panel = document.querySelector("[data-nav-panel]");
    expect(within(panel).getByRole("link", { name: /h-game/i })).toBeInTheDocument();
    expect(within(panel).queryByRole("link", { name: /^hentai$/i })).toBeNull();
  });

  it("offers the Hentai link once /api/auth/me names hentai", async () => {
    const user = userEvent.setup();
    auth.visibleGatedTypes = ["h-comic", "h-game", "hentai"];
    renderNav("/");
    await user.click(tab("restricted"));
    const panel = document.querySelector("[data-nav-panel]");
    expect(within(panel).getByRole("link", { name: /^hentai$/i })).toHaveAttribute(
      "href",
      "/library/hentai",
    );
  });
});

describe("Nav admin gating", () => {
  it("hides the Admin tab from guests", () => {
    renderNav("/");
    expect(
      screen.queryByRole("button", { name: /admin/i }),
    ).not.toBeInTheDocument();
  });

  it("shows the Admin tab to admins", () => {
    auth.isAdmin = true;
    renderNav("/");
    expect(tab("admin")).toBeInTheDocument();
  });

  it("keeps Orders out of every non-admin panel", async () => {
    const user = userEvent.setup();
    renderNav("/");

    // The member holds no quotes_memes switch and no manage.resources, so
    // Extras has nothing for it and is not drawn.
    for (const label of ["library", "track", "explore"]) {
      await user.click(tab(label));
      expect(
        screen.queryByRole("link", { name: /orders/i }),
      ).not.toBeInTheDocument();
      await user.click(tab(label));
    }
  });
});

// The header "Log in" button is a plain link to /login wherever the visitor
// is: a login always lands on the dashboard, so there is no destination to
// carry along.
describe("Nav - the log in link", () => {
  it("is a plain /login from an ordinary page", () => {
    renderNav("/statistics");
    const links = screen.getAllByRole("link", { name: /log in/i });
    expect(links.length).toBeGreaterThan(0);
    for (const link of links) {
      expect(link).toHaveAttribute("href", "/login");
    }
  });

  it("is a plain /login on the login page, whatever its query string", () => {
    renderNav("/login?next=%2Fstatistics");
    for (const link of screen.getAllByRole("link", { name: /log in/i })) {
      expect(link).toHaveAttribute("href", "/login");
    }
  });
});

describe("Nav - logging out", () => {
  // The leak this pins: signing out only swapped the auth snapshot, so every
  // answer React Query had already cached for the outgoing account kept being
  // served - a dashboard still showing that account's rows to a guest. A full
  // load of the same page is what evicts them.
  it("reloads the page it is on rather than routing to it", async () => {
    auth.isAdmin = true;
    auth.username = "cg1618";
    const user = userEvent.setup();
    renderNav("/statistics?tab=anime");

    await user.click(screen.getByRole("button", { name: /log out/i }));

    expect(fetch).toHaveBeenCalledWith(
      "/api/auth/logout",
      expect.objectContaining({ method: "POST" }),
    );
    expect(hardNavigate).toHaveBeenCalledWith("/statistics?tab=anime");
  });
});

describe("Nav - who the strip says you are", () => {
  // The strip used to render nothing at all unless isAdmin, so a signed-in
  // account that is not an admin saw no name and no way out. All three states
  // are asserted together: the guest case alone would pass for a strip that
  // renders "Guest" unconditionally.
  it("names a logged-out visitor as a guest, with nothing to log out of", () => {
    renderNav("/");
    expect(screen.getByText("Guest")).toBeTruthy();
    expect(screen.queryByRole("button", { name: /log out/i })).toBeNull();
    expect(screen.getByRole("link", { name: /log in/i })).toBeTruthy();
  });

  it("names a signed-in account and offers it a way out, admin or not", () => {
    auth.username = "bob";
    renderNav("/");
    expect(screen.getByText("bob")).toBeTruthy();
    expect(screen.getByRole("button", { name: /log out/i })).toBeTruthy();
    // The role chip is a capability, not an identity - it stays gated. The
    // selector matters: the Admin nav TAB carries the same word.
    expect(screen.queryByText("Admin", { selector: "span" })).toBeNull();
  });

  it("keeps the role chip beside the name for a privileged account", () => {
    // cg1618 holds `super`, and this assertion used to read "Admin" - the
    // chip was a fixed word, so the test pinned the wrong role as correct.
    auth.isAdmin = true;
    auth.username = "cg1618";
    auth.role = "super";
    renderNav("/");
    expect(screen.getByText("cg1618")).toBeTruthy();
    expect(screen.getAllByTitle("Your role")[0]).toHaveTextContent(/^super$/i);
    expect(screen.getByRole("button", { name: /log out/i })).toBeTruthy();
  });
});

describe("Nav - the Requests link", () => {
  // The refusal case is a signed-in member holding every other key, and an
  // admin-like session at that: only self.requests is missing, so a link that
  // disappears proves the link asked for it.
  it("is not offered without self.requests, whatever else is held", () => {
    auth.username = "bob";
    auth.isAdmin = true;
    renderNav("/");
    expect(screen.queryByRole("link", { name: /^requests$/i })).toBeNull();
  });

  it("is offered beside log out to a holder of self.requests", () => {
    auth.username = "bob";
    auth.filesRequests = true;
    renderNav("/");
    expect(screen.getByRole("link", { name: /^requests$/i })).toHaveAttribute(
      "href",
      "/requests",
    );
  });

  it("is in the phone drawer too", async () => {
    auth.username = "bob";
    auth.filesRequests = true;
    const user = userEvent.setup();
    renderNav("/");
    await user.click(screen.getByRole("button", { name: /toggle navigation/i }));
    expect(
      within(drawer()).getByRole("link", { name: /^requests$/i }),
    ).toHaveAttribute("href", "/requests");
  });
});

describe("Nav - the System tab", () => {
  it("is labelled System for a holder of manage.pipelines", () => {
    auth.isAdmin = true; // holds manage.pipelines in this mock
    renderNav("/");
    expect(screen.getByRole("button", { name: /^system$/i })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /^pipelines$/i })).toBeNull();
  });

  it("is not drawn without manage.pipelines", () => {
    renderNav("/");
    expect(screen.queryByRole("button", { name: /^system$/i })).toBeNull();
  });
});

describe("Nav - the Settings link", () => {
  // Settings sits with the account, not in a tab. self.list is the key
  // App.jsx's /settings route asks; the refusal case is a session holding
  // everything else, so a missing link is self.list's doing.
  it("is offered in the strip and the drawer to a holder of self.list", async () => {
    auth.username = "bob";
    const user = userEvent.setup();
    renderNav("/");
    expect(screen.getByRole("link", { name: /^settings$/i })).toHaveAttribute(
      "href",
      "/settings",
    );
    await user.click(screen.getByRole("button", { name: /toggle navigation/i }));
    expect(
      within(drawer()).getByRole("link", { name: /^settings$/i }),
    ).toHaveAttribute("href", "/settings");
  });

  it("is not offered without self.list, whatever else is held", async () => {
    auth.username = "admin";
    auth.isAdmin = true;
    auth.member = false;
    auth.filesRequests = true;
    // isAdmin answers yes to every key in this mock, self.list included, so
    // take self.list alone away.
    const has = auth.has;
    auth.has = (p) => (p === "self.list" ? false : has(p));
    try {
      const user = userEvent.setup();
      renderNav("/");
      expect(screen.queryByRole("link", { name: /^settings$/i })).toBeNull();
      // The strip was drawn: Requests, its neighbour, is there.
      expect(screen.getByRole("link", { name: /^requests$/i })).toBeInTheDocument();
      await user.click(screen.getByRole("button", { name: /toggle navigation/i }));
      expect(within(drawer()).queryByRole("link", { name: /^settings$/i })).toBeNull();
    } finally {
      auth.has = has;
    }
  });
});

describe("Nav - the phone drawer", () => {
  async function openDrawer(user) {
    await user.click(screen.getByRole("button", { name: /toggle navigation/i }));
    return within(drawer());
  }

  // The drawer used to print every section's every link at once, so Track
  // and the tabs after it sat several screens below Library on a phone. Both halves
  // are asserted: the current section open alone would pass for a drawer
  // that opens everything.
  it("opens with only the current section unfolded", async () => {
    const user = userEvent.setup();
    renderNav("/plan");
    const d = await openDrawer(user);

    expect(d.getByRole("button", { name: /^track$/i })).toHaveAttribute(
      "aria-expanded",
      "true",
    );
    expect(d.getByRole("link", { name: /plan/i })).toBeInTheDocument();
    expect(d.getByRole("button", { name: /^library$/i })).toHaveAttribute(
      "aria-expanded",
      "false",
    );
    expect(d.queryByRole("link", { name: /^manga$/i })).toBeNull();
  });

  it("unfolds a section on tap and folds it on a second tap", async () => {
    const user = userEvent.setup();
    renderNav("/plan");
    const d = await openDrawer(user);

    await user.click(d.getByRole("button", { name: /^library$/i }));
    expect(d.getByRole("link", { name: /^manga$/i })).toBeInTheDocument();

    await user.click(d.getByRole("button", { name: /^library$/i }));
    expect(d.queryByRole("link", { name: /^manga$/i })).toBeNull();
  });

  it("locks the page behind it and releases it on close", async () => {
    const user = userEvent.setup();
    renderNav("/");
    await openDrawer(user);
    expect(document.body.style.overflow).toBe("hidden");

    await user.click(screen.getByRole("button", { name: /toggle navigation/i }));
    expect(drawer()).toBeNull();
    expect(document.body.style.overflow).toBe("");
  });

  // The ink row drops log out below sm, so the drawer is the only way out
  // on a phone and must carry it.
  it("carries log out for a signed-in account", async () => {
    auth.username = "bob";
    const user = userEvent.setup();
    renderNav("/");
    const d = await openDrawer(user);
    expect(d.getByRole("button", { name: /log out/i })).toBeInTheDocument();
  });
});

describe("Nav - the phone search", () => {
  // The inline search slot is md-and-up only, so below md this button is
  // the only way into the universal search.
  it("opens a search field from the ink row, focused", async () => {
    const user = userEvent.setup();
    renderNav("/");
    await user.click(screen.getByRole("button", { name: /^search$/i }));

    const fields = screen.getAllByRole("textbox", {
      name: /search the collection/i,
    });
    expect(fields).toHaveLength(2);
    expect(fields[1]).toHaveFocus();
  });

  it("closes the drawer when search opens, so the two never stack", async () => {
    const user = userEvent.setup();
    renderNav("/");
    await user.click(screen.getByRole("button", { name: /toggle navigation/i }));
    expect(drawer()).not.toBeNull();

    await user.click(screen.getByRole("button", { name: /^search$/i }));
    expect(drawer()).toBeNull();
  });
});

describe("Nav - what a guest is shown", () => {
  // A guest holds none of the view.* keys: it browses the media and group
  // libraries and nothing else. Each case asserts the member mirror with the
  // same render, so a pass means the key did the hiding.
  function guest() {
    auth.member = false;
  }

  it("offers a guest no search, desktop or phone", () => {
    guest();
    renderNav("/");
    expect(
      screen.queryByRole("textbox", { name: /search the collection/i }),
    ).toBeNull();
    expect(screen.queryByRole("button", { name: /^search$/i })).toBeNull();
  });

  it("offers a member both search entry points", () => {
    renderNav("/");
    expect(
      screen.getByRole("textbox", { name: /search the collection/i }),
    ).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /^search$/i })).toBeInTheDocument();
  });

  it("leaves a guest Library and Explore: no Track or Extras", () => {
    // Explore holds Future Releases, which reads the catalogue lists a guest
    // reads; everything else there and in Track and Extras is a member's.
    guest();
    renderNav("/");
    expect(tab("library")).toBeInTheDocument();
    expect(tab("^explore$")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /^track$/i })).toBeNull();
    expect(screen.queryByRole("button", { name: /^extras$/i })).toBeNull();
  });

  it("draws Track, Explore and Extras for a member", () => {
    // The mirror of the guest case: the same render with the member keys,
    // and the quotes_memes switch that draws Extras for a member.
    auth.features = ["quotes_memes"];
    renderNav("/");
    expect(tab("^track$")).toBeInTheDocument();
    expect(tab("^explore$")).toBeInTheDocument();
    expect(tab("^extras$")).toBeInTheDocument();
  });

  it("keeps Groups and the media types in a guest's Library, not Entities", async () => {
    guest();
    const user = userEvent.setup();
    renderNav("/");
    await user.click(tab("library"));
    const panel = document.querySelector("[data-nav-panel]");
    expect(within(panel).getByRole("link", { name: /collection/i })).toBeInTheDocument();
    expect(within(panel).getByRole("link", { name: /^anime$/i })).toBeInTheDocument();
    expect(within(panel).queryByText("Entities")).toBeNull();
    expect(within(panel).queryByRole("link", { name: /studio/i })).toBeNull();
    expect(within(panel).queryByRole("link", { name: /seiyuu/i })).toBeNull();
  });

  it("shows a member the Entities column and the extras", async () => {
    const user = userEvent.setup();
    renderNav("/");
    await user.click(tab("library"));
    const panel = document.querySelector("[data-nav-panel]");
    expect(within(panel).getByText("Entities")).toBeInTheDocument();
    expect(within(panel).getByRole("link", { name: /studio/i })).toBeInTheDocument();
    await user.click(tab("explore"));
    expect(screen.getByRole("link", { name: /random picker/i })).toBeInTheDocument();
  });
});

describe("Nav - the admin, who is not root", () => {
  // The admin holds exactly its fixed set and isAdmin is false. Its header
  // carries its own pages; a `user` is the mirror, holding a non-empty set
  // with none of the admin's keys in it.
  const NOTE_ROWS = [/content labels/i, /system options/i, /alias conversion/i, /external apis/i];

  function asAdmin() {
    auth.held = [...ADMIN_PERMISSIONS];
    auth.username = "admin";
    auth.role = "admin";
  }
  function asUser() {
    auth.held = [...USER_PERMISSIONS];
    auth.username = "bob";
    auth.role = "user";
  }

  it("shows the admin Content Labels and the three Note pages under Note", async () => {
    asAdmin();
    const user = userEvent.setup();
    renderNav("/");
    await user.click(tab("note"));
    const panel = document.querySelector("[data-nav-panel]");
    for (const name of NOTE_ROWS) {
      expect(within(panel).getByRole("link", { name })).toBeInTheDocument();
    }
  });

  it("shows the admin no library, no search and no Plan", () => {
    asAdmin();
    renderNav("/");
    expect(screen.queryByRole("button", { name: /^library$/i })).toBeNull();
    expect(screen.queryByRole("button", { name: /^track$/i })).toBeNull();
    expect(screen.queryByRole("link", { name: /^plan$/i })).toBeNull();
    expect(
      screen.queryByRole("textbox", { name: /search the collection/i }),
    ).toBeNull();
    expect(screen.queryByRole("button", { name: /^search$/i })).toBeNull();
    // Its own tabs are drawn, so the header is not simply empty.
    expect(tab("admin")).toBeInTheDocument();
    expect(tab("system")).toBeInTheDocument();
  });

  it("offers the admin the Back up button, a pipeline", () => {
    asAdmin();
    renderNav("/");
    expect(screen.getByRole("button", { name: /back up/i })).toBeInTheDocument();
  });

  it("shows a user no Note tab and none of its four pages", async () => {
    asUser();
    const user = userEvent.setup();
    renderNav("/");
    // The user's header is drawn: Library and Track are there.
    expect(tab("library")).toBeInTheDocument();
    expect(tab("track")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /^note$/i })).toBeNull();
    for (const label of ["library", "track", "explore"]) {
      await user.click(tab(label));
      for (const name of NOTE_ROWS) {
        expect(screen.queryByRole("link", { name })).toBeNull();
      }
      await user.click(tab(label));
    }
  });
});

describe("Nav - the Resources link", () => {
  it("is not offered to a user", async () => {
    auth.held = [...USER_PERMISSIONS];
    auth.features = ["quotes_memes"];
    auth.username = "bob";
    const user = userEvent.setup();
    renderNav("/");
    // Extras is drawn (Quotes), so the missing row is the gate's, not a
    // missing nav.
    await user.click(tab("extras"));
    expect(screen.getByRole("link", { name: /quotes/i })).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: /^resources$/i })).toBeNull();
    expect(screen.queryByRole("button", { name: /note/i })).toBeNull();
  });

  it("is offered to super", async () => {
    // Super holds every key but admin.authz.
    auth.isAdmin = true;
    auth.held = [...USER_PERMISSIONS, "manage.catalog", "manage.resources"];
    auth.username = "cg1618";
    auth.role = "super";
    const user = userEvent.setup();
    renderNav("/");
    await user.click(tab("note"));
    expect(screen.getByRole("link", { name: /^resources$/i })).toHaveAttribute(
      "href",
      "/resources",
    );
  });
});

describe("Nav - the Guide link", () => {
  // Guide is a tab that is itself the link - no panel opens. It is drawn for
  // guest, shared and user, and not for super or the admin. Each refusal
  // holds a non-empty set with tabs of its own, so a missing Guide is the
  // exclusion's doing; the guest and user cases are the mirror.
  function guideLink(scope = screen) {
    return scope.queryByRole("link", { name: /^guide$/i });
  }

  it("is a link to /guide at the right end of the tab strip, for a guest", () => {
    auth.member = false;
    renderNav("/");
    const link = guideLink();
    expect(link).toHaveAttribute("href", "/guide");
    expect(link.className).toMatch(/\bml-auto\b/);
    expect(link).not.toHaveAttribute("aria-current");
    // It sits after every tab button in the strip.
    const strip = link.parentElement;
    expect(strip.lastElementChild).toBe(link);
  });

  it("is offered to a user", () => {
    auth.held = [...USER_PERMISSIONS];
    auth.username = "bob";
    auth.role = "user";
    renderNav("/");
    expect(guideLink()).toBeInTheDocument();
  });

  it("is not offered to super", () => {
    auth.isAdmin = true;
    auth.held = [...USER_PERMISSIONS, "manage.catalog", "manage.pipelines"];
    auth.username = "cg1618";
    auth.role = "super";
    renderNav("/");
    expect(tab("^entry$")).toBeInTheDocument();
    expect(guideLink()).toBeNull();
  });

  it("is not offered to the admin", () => {
    auth.held = [...ADMIN_PERMISSIONS];
    auth.username = "admin";
    auth.role = "admin";
    renderNav("/");
    expect(tab("^admin$")).toBeInTheDocument();
    expect(guideLink()).toBeNull();
  });

  it("marks itself current on /guide", () => {
    renderNav("/guide");
    expect(guideLink()).toHaveAttribute("aria-current", "page");
  });

  it("is a plain link in the phone drawer too", async () => {
    const user = userEvent.setup();
    renderNav("/");
    await user.click(screen.getByRole("button", { name: /toggle navigation/i }));
    const d = within(drawer());
    expect(d.getByRole("link", { name: /^guide$/i })).toHaveAttribute("href", "/guide");
    expect(d.queryByRole("button", { name: /^guide$/i })).toBeNull();
  });
});

describe("the Alias Review badge", () => {
  it("shows the pending count on the System tab for a holder of manage.options", async () => {
    auth.held = [...ADMIN_PERMISSIONS];
    auth.username = "admin";
    auth.role = "admin";
    fetch.mockImplementation((url) =>
      Promise.resolve({
        ok: true,
        json: () =>
          Promise.resolve(String(url).includes("/api/aliases/pending/count") ? { count: 7 } : []),
      }),
    );
    renderNav("/");
    expect(await screen.findByLabelText("7 pending")).toBeInTheDocument();
  });

  it("never asks for the count without manage.options", async () => {
    auth.held = [...USER_PERMISSIONS];
    auth.username = "member";
    auth.role = "user";
    renderNav("/");
    await screen.findAllByTitle("Your role").catch(() => null);
    const asked = fetch.mock.calls.some(([url]) => String(url).includes("/api/aliases/"));
    expect(asked).toBe(false);
    expect(screen.queryByLabelText(/pending$/)).toBeNull();
  });
});
