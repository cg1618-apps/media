// Frontend: the primary navigation tree, as data.
//
// Both the desktop tab strip and the mobile drawer render from this file, so a
// nav change is a one-place edit. Nothing here knows about styling.
//
// Item shape:
//   label    text shown to the reader
//   icon     Font Awesome class
//   to       route the item links to
//   matches  extra path prefixes that also count as "inside" this item, so a
//            detail page (/anime/123) lights up the library tab it belongs to
//   dev      true for placeholders that route to /under-development
//   divider  true for a rule between item groups (admin menu only)
//   requires the permission a viewer must hold to see this one row, for the
//            admin-only pages that sit inside a tab everyone may open. A
//            list means ANY of them, the same as <ProtectedRoute
//            anyPermission> in App.jsx
//   feature  the account feature switch this row needs (hasFeature in
//            AuthContext), the same one App.jsx's <ProtectedRoute feature>
//            asks. Checked in place of `requires`, not beside it
//   gatedType the gated media type this row belongs to. The row is drawn only
//            for a session that may see that type (canSeeGatedType in
//            lib/gatedTypes.js), the same question App.jsx's route asks
//   badge    the name of a count drawn beside the row and on its tab
//            (NAV_BADGES in Nav.jsx), read only for a viewer the row is
//            drawn for
//
// Sections either carry `items` (a single list) or `columns` (a mega-panel),
// or neither and a `to` of their own: a tab that is itself the link, with no
// panel. Besides `requires`, a section may carry
//   excludes a list of permissions; a viewer holding ANY of them is not shown
//            the section. The opposite of `requires`, for a tab meant for the
//            reading accounts and not for the ones that run the site
//   end      true to push the tab to the right end of the strip

// The nine ordinary media types' keys. A role holding none of them reads no
// library at all - the admin, whose role holds no media_type.* - so the
// Library tab asks for any one of them, and so do Future Releases' row and
// route (App.jsx), which read the same lists. The gated three have their own
// Restricted tab.
export const LIBRARY_MEDIA_TYPE_PERMISSIONS = [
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

export const NAV_SECTIONS = [
  {
    key: "library",
    label: "Library",
    requires: LIBRARY_MEDIA_TYPE_PERMISSIONS,
    columns: [
      {
        heading: "Groups",
        items: [
          {
            label: "Collection",
            icon: "fas fa-boxes-stacked",
            to: "/library/collection",
            matches: ["/collection"],
          },
          {
            label: "Franchise",
            icon: "fas fa-layer-group",
            to: "/library/franchise",
            matches: ["/franchise", "/order"],
          },
          {
            label: "Series",
            icon: "fas fa-list-ol",
            to: "/library/series",
            matches: ["/series"],
          },
        ],
      },
      {
        heading: "ACG",
        items: [
          {
            label: "Anime",
            icon: "fas fa-tv",
            to: "/library/anime",
            matches: ["/anime"],
          },
          {
            label: "Anime Movie",
            icon: "fas fa-film",
            to: "/library/anime-movie",
            matches: ["/anime-movie"],
          },
          {
            label: "Manga",
            icon: "fas fa-book",
            to: "/library/manga",
            matches: ["/manga"],
          },
          {
            label: "Book",
            icon: "fas fa-book-open",
            to: "/library/book",
            matches: ["/book"],
          },
          {
            label: "Game",
            icon: "fas fa-gamepad",
            to: "/library/game",
            matches: ["/game"],
          },
        ],
      },
      {
        heading: "Reality",
        items: [
          {
            label: "Movie",
            icon: "fas fa-ticket-alt",
            to: "/library/movie",
            matches: ["/movie"],
          },
          {
            label: "TV Show",
            icon: "fas fa-video",
            to: "/library/tv-show",
            matches: ["/tv-show"],
          },
          {
            label: "Cartoon",
            icon: "fas fa-laugh-squint",
            to: "/library/cartoon",
            matches: ["/cartoon"],
          },
          {
            label: "Comic",
            icon: "fas fa-book-open",
            to: "/library/comic",
            matches: ["/comic"],
          },
        ],
      },
      {
        heading: "Entities",
        // The credited entities are a member's view of the catalogue: a guest
        // browses the media and the groups, and reads entity names as plain
        // text on those pages (useEntityHref in lib/entityPath.js). Each row
        // asks its own kind's key, as App.jsx's entity routes do. A seiyuu is
        // a person, found in the Person library under its Type filter.
        items: [
          {
            label: "Studio",
            icon: "fas fa-building",
            to: "/library/studio",
            matches: ["/studio"],
            requires: "view.studio",
          },
          {
            label: "Publisher",
            icon: "fas fa-copyright",
            to: "/library/publisher",
            matches: ["/publisher"],
            requires: "view.publisher",
          },
          {
            label: "Person",
            icon: "fas fa-user",
            to: "/library/person",
            matches: ["/person"],
            requires: "view.person",
          },
          {
            label: "Character",
            icon: "fas fa-masks-theater",
            to: "/library/character",
            matches: ["/character", "/identity"],
            requires: "view.character",
          },
        ],
      },
    ],
  },
  {
    key: "restricted",
    label: "Restricted",
    // The gated media types, apart from the library everyone browses. Every
    // row carries a `gatedType`, so a session that may see none of them is
    // left with an empty section and visibleSections drops the tab.
    items: [
      // Only a session whose mode carries the h-comic label is told the type
      // exists. App.jsx's <ProtectedRoute gatedType> asks the same question
      // for both of its routes.
      {
        label: "H-Comic",
        icon: "fas fa-book",
        to: "/library/h-comic",
        matches: ["/h-comic"],
        gatedType: "h-comic",
      },
      // Gated on h-game the same way.
      {
        label: "H-Game",
        icon: "fas fa-gamepad",
        to: "/library/h-game",
        matches: ["/h-game"],
        gatedType: "h-game",
      },
      // Gated on hentai the same way. Anime's icon, as H-Comic takes manga's
      // and H-Game game's.
      {
        label: "Hentai",
        icon: "fas fa-tv",
        to: "/library/hentai",
        matches: ["/hentai"],
        gatedType: "hentai",
      },
    ],
  },
  {
    key: "track",
    label: "Track",
    // The account's own progress: what it plans to watch and what it has
    // finished.
    items: [
      // Plan is a per-user page: its API answers 401 to a stranger and its
      // route redirects to login (App.jsx, ProtectedRoute permission="self.list"), so
      // showing the row logged out would only bounce people. self.list is the
      // nav's spelling of "a signed-in member with a library of their own" -
      // user and super hold it; guest and admin do not, since neither role
      // holds any self.* key. Settings, in the account strip, is gated the
      // same way.
      { label: "Plan", icon: "fas fa-clipboard-list", to: "/plan", requires: "self.list" },
      // Completions is built from the account's own completions, so it asks
      // self.list as Plan does.
      { label: "Completions", icon: "fas fa-history", to: "/completions", requires: "self.list" },
    ],
  },
  {
    key: "explore",
    label: "Explore",
    // The browsing pages: ways into the collection by season, by release
    // date, by chance and by the numbers.
    items: [
      // Seasonal and Future Releases read the catalogue, so each asks for any
      // ordinary media type, as the Library tab does: every viewer that reads
      // the catalogue has it, the admin does not. With a list the page is the
      // viewer's own; without one, the catalogue's. The Random Picker and
      // Statistics each ask their own key - view.random_picker and
      // view.statistics, super, user and shared, never guest. Each is what
      // App.jsx's routes ask.
      // /random/<type> lights the Random Picker row up too.
      {
        label: "Statistics",
        icon: "fas fa-chart-bar",
        to: "/statistics",
        requires: "view.statistics",
      },
      {
        label: "Seasonal",
        icon: "fas fa-leaf",
        to: "/seasonal",
        requires: LIBRARY_MEDIA_TYPE_PERMISSIONS,
      },
      {
        label: "Future Releases",
        icon: "fas fa-calendar-plus",
        to: "/future-releases",
        requires: LIBRARY_MEDIA_TYPE_PERMISSIONS,
      },
      {
        label: "Random Picker",
        icon: "fas fa-dice",
        to: "/random",
        requires: "view.random_picker",
      },
    ],
  },
  {
    key: "extras",
    label: "Extras",
    // The catalogue editors' relations and orders, then quotes and memes.
    items: [
      // Relations and Orders are ways of reading the collection, so they
      // belong here rather than in Admin — but both pages write through
      // catalogue endpoints (mediaRelation/order + resource CRUD), so the
      // rows ask for manage.catalog, same as Entry.
      {
        label: "Relations",
        icon: "fas fa-diagram-project",
        to: "/relations",
        requires: "manage.catalog",
      },
      {
        label: "Orders",
        icon: "fas fa-list-ol",
        to: "/orders",
        requires: "manage.catalog",
      },
      // Quotes and Memes follow the account's quotes_memes feature switch,
      // the one App.jsx's routes ask. Both are read-only for a member; their
      // edit controls ask manage.catalog inside the page.
      { label: "Quotes", icon: "fas fa-quote-left", to: "/quote", feature: "quotes_memes" },
      { label: "Memes", icon: "fas fa-face-grin-squint", to: "/meme", feature: "quotes_memes" },
    ],
  },
  // The account's own settings are not a section row: they sit with the
  // account in Nav.jsx's strip, beside Requests and log out.
  {
    key: "entry",
    label: "Entry",
    // Add/Modify/Delete/Form Defaults all write catalogue rows through
    // catalogue CRUD endpoints (resource(...).create/update/remove, etc.);
    // Picker Defaults writes /api/random-picker-defaults, also manage.catalog.
    // Images is the image library, manage.images - held by the admin, who
    // holds no manage.catalog, so the tab asks for either and each row for
    // its own.
    requires: ["manage.catalog", "manage.images"],
    items: [
      { label: "Add Entry", icon: "fas fa-plus-circle", to: "/add", requires: "manage.catalog" },
      { label: "Modify Entry", icon: "fas fa-edit", to: "/modify", requires: "manage.catalog" },
      {
        label: "Delete Entry",
        icon: "fas fa-trash-alt",
        to: "/delete",
        requires: "manage.catalog",
      },
      {
        label: "Form Defaults",
        icon: "fas fa-sliders-h",
        to: "/defaults",
        requires: "manage.catalog",
      },
      {
        label: "Picker Defaults",
        icon: "fas fa-dice",
        to: "/random-defaults",
        requires: "manage.catalog",
      },
      { label: "Images", icon: "fas fa-images", to: "/images", requires: "manage.images" },
    ],
  },
  {
    key: "note",
    label: "Note",
    // Each row asks its own key, so the tab asks for any of them: the admin
    // holds manage.options, admin.authz and manage.pipelines but not
    // manage.catalog, and still sees the whole section.
    requires: [
      "manage.resources",
      "manage.options",
      "admin.authz",
      "manage.catalog",
      "manage.pipelines",
    ],
    // System Options, External APIs and Alias Conversion are the three
    // read-only inventories of how the data is described: the vocabulary,
    // which columns each external API writes, and the vocabulary's
    // translations. manage.options, the key App.jsx's routes,
    // /api/options/entity-records and /api/constants/external-apis ask; an
    // option itself is written on the forms, under manage.catalog.
    items: [
      // Resources is the admin's and super's alone - manage.resources, the
      // key App.jsx's route and /api/resources ask, for reading as well as
      // editing.
      {
        label: "Resources",
        icon: "fas fa-bookmark",
        to: "/resources",
        requires: "manage.resources",
      },
      {
        label: "System Options",
        icon: "fas fa-list-check",
        to: "/options",
        requires: "manage.options",
      },
      // The label reference: every content label, which modes show it and
      // how many entries and franchises carry it. Read by super, who attaches
      // the labels, and by the admin, to see what a mode restriction does -
      // so it sits here, where both see it, rather than in Admin, which super
      // never opens. The row asks the same either-of App.jsx's route asks.
      {
        label: "Content Labels",
        icon: "fas fa-tags",
        to: "/content-labels",
        requires: ["admin.authz", "manage.catalog"],
      },
      // What the pipelines change, step by step. It explains the Control
      // Center's actions, so it takes their gate: super and admin hold
      // manage.pipelines, and nobody else.
      // App.jsx's /business-logic route asks the same.
      {
        label: "Business Logic",
        icon: "fas fa-gears",
        to: "/business-logic",
        requires: "manage.pipelines",
      },
      {
        label: "External APIs",
        icon: "fas fa-cloud-arrow-down",
        to: "/external-apis",
        requires: "manage.options",
      },
      {
        label: "Alias Conversion",
        icon: "fas fa-right-left",
        to: "/aliases",
        requires: "manage.options",
      },
    ],
  },
  {
    key: "system",
    label: "System",
    // Control Center and Data History call only /api/system/* and
    // /api/data-control/*, which require manage.pipelines — not the same
    // capability as the catalogue CRUD pages above, and not the
    // accounts/roles/labels pages below, so this is its own tab. Review
    // Queue and Clean Orphans are pipeline pages too, reached from the
    // Control Center's own links rather than listed here a second time.
    requires: "manage.pipelines",
    items: [
      { label: "Control Center", icon: "fas fa-cog", to: "/system" },
      { label: "Data History", icon: "fas fa-history", to: "/data-history" },
      // Needs Work and the inbox each ask manage.requests rather than the
      // section's key, as App.jsx's /needs-work and /request-inbox routes do,
      // and so does the rule above them. Super and the admin hold both today,
      // so the rows show wherever the tab does.
      { divider: true, requires: "manage.requests" },
      // The marks on incomplete entries and groups.
      {
        label: "待補充",
        icon: "fas fa-person-digging",
        to: "/needs-work",
        requires: "manage.requests",
      },
      {
        label: "Inbox",
        icon: "fas fa-inbox",
        to: "/request-inbox",
        requires: "manage.requests",
      },
      // The source values no alias resolves yet, with their count as a
      // badge. manage.options, the key App.jsx's /alias-review route and
      // /api/aliases ask; super and the admin hold it and the section's key
      // alike.
      { divider: true, requires: "manage.options" },
      {
        label: "Alias Review",
        icon: "fas fa-right-left",
        to: "/alias-review",
        requires: "manage.options",
        badge: "aliasPending",
      },
    ],
  },
  {
    key: "admin",
    label: "Admin",
    // Users, Roles and Access Modes are the accounts/authz surface —
    // admin.authz, not manage.catalog or manage.pipelines. `adminOnly` is
    // still read as a legacy synonym for requires: "admin.authz".
    requires: "admin.authz",
    items: [
      { label: "Users", icon: "fas fa-users", to: "/users" },
      { label: "Roles", icon: "fas fa-user-shield", to: "/roles" },
      // No `requires` of its own: the section already declares admin.authz
      // and the link inherits it. Declaring it again would be a second place
      // to keep in step with App.jsx's route gate.
      {
        label: "Access Modes",
        icon: "fas fa-eye-slash",
        to: "/access-modes",
      },
    ],
  },
  {
    key: "guide",
    label: "Guide",
    // A tab that is itself the link: no panel. It is for the accounts that
    // read the site - guest, shared and user - and not for the two that run
    // it. Those two are the only holders of these keys: manage.catalog is
    // locked on for super alone and admin.authz for the admin alone, and
    // both are locked off for the other three roles. App.jsx's /guide route
    // asks nothing; the page is the under-development one for now.
    to: "/guide",
    excludes: ["manage.catalog", "admin.authz"],
    end: true,
  },
];

// Every link in a section, whether it came from `items` or from `columns`.
export function sectionItems(section) {
  return section.columns
    ? section.columns.flatMap((c) => c.items)
    : (section.items ?? []);
}

// A prefix owns a path when it is the path itself or a parent segment of it.
// Segment-aware so "/library/anime" does not claim "/library/anime-movie".
function ownsPath(prefix, pathname) {
  return pathname === prefix || pathname.startsWith(prefix + "/");
}

// Which item the current route sits under, or null when the route belongs to
// no section (home, login, search).
// A section that is itself a link owns its own path, with no item under it.
export function activeItem(pathname, sections = NAV_SECTIONS) {
  for (const section of sections) {
    if (section.to && ownsPath(section.to, pathname)) {
      return { section, item: null };
    }
    for (const item of sectionItems(section)) {
      const prefixes = [item.to, ...(item.matches || [])].filter(Boolean);
      if (prefixes.some((p) => ownsPath(p, pathname))) return { section, item };
    }
  }
  return null;
}

// The tab to mark as current, or null on routes that own no tab.
export function activeSectionKey(pathname, sections = NAV_SECTIONS) {
  return activeItem(pathname, sections)?.section.key ?? null;
}

// The permission a section needs, or null when anyone may see it.
// `adminOnly: true` is the old spelling of requires: "admin.authz" — nothing
// in NAV_SECTIONS still uses it, but a caller with an older config object
// gets the accounts/roles/labels capability, the closest surviving match to
// what the deleted bare "admin" permission used to gate exclusively.
export function sectionRequirement(section) {
  return section.requires ?? (section.adminOnly ? "admin.authz" : null);
}

// The permission a single row needs, or null when anyone may see it. A list
// is any-of.
export function itemRequirement(item) {
  return item.requires ?? (item.adminOnly ? "admin.authz" : null);
}

// Whether a viewer meets a requirement: one permission, or any of a list.
export function meets(has, needed) {
  if (!needed) return true;
  return Array.isArray(needed) ? needed.some((p) => has(p)) : has(needed);
}

// Nobody is shown a gated row unless the caller says they may see it.
const SEES_NO_GATED_TYPE = () => false;
// Nor a feature row unless the caller says the account holds the feature.
const HOLDS_NO_FEATURE = () => false;

// The rows of one list a viewer may see. `canSeeType(type)` answers for rows
// carrying a `gatedType`, and `hasFeature(name)` for rows carrying a
// `feature`; left out, every such row is hidden.
export function visibleItems(
  items,
  has,
  canSeeType = SEES_NO_GATED_TYPE,
  hasFeature = HOLDS_NO_FEATURE,
) {
  return items.filter((item) => {
    if (item.gatedType && !canSeeType(item.gatedType)) return false;
    if (item.feature) return hasFeature(item.feature);
    return meets(has, itemRequirement(item));
  });
}

// The same section with the rows this viewer may not see removed. Returns the
// section itself when nothing was dropped, and always hands back the original
// item objects — Nav marks the current row by identity.
function withVisibleItems(section, has, canSeeType, hasFeature) {
  if (section.columns) {
    const columns = section.columns
      .map((col) => ({
        ...col,
        items: visibleItems(col.items, has, canSeeType, hasFeature),
      }))
      .filter((col) => col.items.length > 0);
    const kept = columns.reduce((n, col) => n + col.items.length, 0);
    return kept === sectionItems(section).length
      ? section
      : { ...section, columns };
  }
  if (!section.items) return section;
  const items = visibleItems(section.items, has, canSeeType, hasFeature);
  return items.length === section.items.length ? section : { ...section, items };
}

// The sections a viewer may see, each trimmed to the rows they may see. A
// section needs its `requires` met and none of its `excludes` held, and one
// left with nothing but dividers is dropped along with them.
// `canSeeType` and `hasFeature` are the gated-type and feature questions
// (see visibleItems).
export function visibleSections(
  sections,
  has,
  canSeeType = SEES_NO_GATED_TYPE,
  hasFeature = HOLDS_NO_FEATURE,
) {
  return sections
    .filter((section) => meets(has, sectionRequirement(section)))
    .filter((section) => !(section.excludes && meets(has, section.excludes)))
    .map((section) => withVisibleItems(section, has, canSeeType, hasFeature))
    .filter(
      (section) =>
        !(section.items || section.columns) ||
        sectionItems(section).some((item) => !item.divider),
    );
}
