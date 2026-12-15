// Frontend: centralized API endpoint builders — the single source of URL truth.
// Import these instead of hardcoding "/api/..." strings in components.
import { MEDIA_CONFIG } from "../config/mediaRegistry";

// Generic CRUD path builder for a base like "/api/anime".
function crud(base) {
  return {
    list: () => `${base}/`,
    detail: (id) => `${base}/${id}`,
    create: () => `${base}/`,
    update: (id) => `${base}/${id}`,
    patch: (id) => `${base}/${id}`,
    remove: (id) => `${base}/${id}`,
  };
}

// Per-type resource endpoints, derived from the media registry.
// Works for every key in MEDIA_CONFIG (anime, movie, manga, franchise, series, ...).
export function resource(type) {
  const cfg = MEDIA_CONFIG[type];
  if (!cfg) throw new Error(`Unknown resource type: ${type}`);
  return {
    ...crud(cfg.apiEndpoint),
    complete: (id) => `${cfg.apiEndpoint}/${id}/complete`,
    // POST { source_id }: merge that record into this one. Every media type,
    // collection, franchise and series.
    merge: (id) => `${cfg.apiEndpoint}/${id}/merge`,
    // The Add / Modify duplicate warning (hooks/useDuplicateWarning.jsx).
    nameMatches: () => `${cfg.apiEndpoint}/name-matches`,
  };
}

export const endpoints = {
  resource,

  auth: {
    login: () => "/api/auth/login",
    logout: () => "/api/auth/logout",
    me: () => "/api/auth/me",
    accessMode: () => "/api/auth/access-mode",
    // GET ?code= says whose account a reset link is for; POST spends it.
    reset: () => "/api/auth/reset",
    // GET ?code= says whether an invite link can be used; POST spends it and
    // creates the account, pending until the admin approves it.
    register: () => "/api/auth/register",
  },

  // Tier 1 closed enums. Read-only by design - they live in Python.
  constants: {
    list: () => "/api/constants",
    // Admin-only, unlike the enum list above: the external-API field
    // inventory behind /external-apis.
    externalApis: () => "/api/constants/external-apis",
  },

  options: {
    list: () => "/api/options/",
    byCategory: (category) => `/api/options/${category}`,
    entityRecords: () => "/api/options/entity-records",
    create: () => "/api/options/",
    update: (id) => `/api/options/${id}`,
    remove: (id) => `/api/options/${id}`,
  },

  // The Alias Review page and the nav badge (manage.options).
  aliases: {
    pending: () => "/api/aliases/pending",
    pendingCount: () => "/api/aliases/pending/count",
    blocked: () => "/api/aliases/blocked",
    map: () => "/api/aliases/map",
    newOption: () => "/api/aliases/new-option",
    block: () => "/api/aliases/block",
    unblock: () => "/api/aliases/unblock",
  },

  roles: {
    list: () => "/api/roles/",
    catalog: () => "/api/roles/catalog",
    detail: (id) => `/api/roles/${id}`,
    update: (id) => `/api/roles/${id}`,
    permissions: (id) => `/api/roles/${id}/permissions`,
  },

  accessModes: {
    list: () => "/api/access-modes/",
    detail: (id) => `/api/access-modes/${id}`,
    update: (id) => `/api/access-modes/${id}`,
  },

  users: {
    list: () => "/api/users/",
    create: () => "/api/users/",
    update: (id) => `/api/users/${id}`,
    remove: (id) => `/api/users/${id}`,
    accessModes: (id) => `/api/users/${id}/access-modes`,
    resetLink: (id) => `/api/users/${id}/reset-link`,
    invites: () => "/api/users/invites",
    // A pending registration is approved or declined, never edited.
    approve: (id) => `/api/users/${id}/approve`,
    reject: (id) => `/api/users/${id}/reject`,
  },

  // The caller's own account. No id in any path: these act on whoever the
  // session says you are.
  account: {
    settings: () => "/api/account/settings",
    password: () => "/api/account/password",
  },

  // The caller's own opinion of a catalogue row (self.list): its rating of a
  // collection, franchise, series, character, person, studio or publisher and
  // its expectation of a tier; and its rating and remark of one book unit.
  // Both are PUTs with a partial body - only the keys sent change, null clears.
  //
  // And the caller's own order of an h-comic's or h-game's highlight groups
  // (self.personal_notes): a PUT of `{group_order: [names] | null}` for the
  // entry's system_id, served back as the entry's `highlight_group_order`.
  me: {
    // The caller's own list row for one entry (status, progress, my_rating):
    // a PUT of the type's own keys; a foreign key is 422.
    list: (mediaId) => `/api/me/list/${mediaId}`,
    // The caller's own plan flags on one entry: a PUT of `{watch_next: bool}`
    // and the type's other spellings; answers every flag the type has.
    planFlags: (mediaId) => `/api/me/plan-flags/${mediaId}`,
    // The caller's own copies of one game or h-game: GET reads them, a PUT of
    // `{copies: [...]}` replaces them (rows omitted are deleted, [] clears).
    copies: (mediaId) => `/api/me/copies/${mediaId}`,
    rating: (ownerType, ownerId) => `/api/me/ratings/${ownerType}/${ownerId}`,
    bookUnit: (unitId) => `/api/me/book-units/${unitId}`,
    highlightGroupOrder: (mediaId) => `/api/me/highlight-group-order/${mediaId}`,
    // The caller's own favourite quote or meme (the `favourites` feature): a
    // PUT of `{is_favorite: bool}`; kind is "quote" or "meme".
    favorite: (kind, id) => `/api/me/favorites/${kind}/${id}`,
  },

  contentLabels: {
    list: () => "/api/content-labels/",
    forEntry: (mediaType, entryId) =>
      `/api/content-labels/entry/${mediaType}/${entryId}`,
    forCollection: (collectionId) =>
      `/api/content-labels/collection/${collectionId}`,
    forFranchise: (franchiseId) =>
      `/api/content-labels/franchise/${franchiseId}`,
    forSeries: (seriesId) => `/api/content-labels/series/${seriesId}`,
  },

  seasonal: {
    list: () => "/api/seasonal/",
    detail: (id) => `/api/seasonal/${id}`,
    currentSeason: () => "/api/seasonal/current-season",
    update: (id) => `/api/seasonal/${id}`,
    // Every season the viewer's visible anime aired in, with its count: the
    // All Seasons table for a viewer without a list.
    catalogue: () => "/api/seasonal/catalogue",
  },

  // Counts of the catalogue, for a viewer without a list: entries per type,
  // per anime season and per genre, over what its role and mode show.
  statistics: {
    catalogue: () => "/api/statistics/catalogue",
  },

  announcements: {
    list: () => "/api/announcements/",
    create: () => "/api/announcements/",
    update: () => "/api/announcements/",
    remove: (title) => `/api/announcements/?title=${encodeURIComponent(title)}`,
  },

  images: {
    list: (params = "") => `/api/images${params ? `?${params}` : ""}`,
    upload: () => "/api/images",
    fromEntry: () => "/api/images/from-entry",
    attach: (imageId) => `/api/images/${imageId}/attach`,
    detach: (imageId, attachmentId) =>
      `/api/images/${imageId}/attach/${attachmentId}`,
    remove: (imageId, force = false) =>
      `/api/images/${imageId}${force ? "?force=true" : ""}`,
    clearOwner: (ownerType, ownerId, role = "cover") =>
      `/api/images/owners/${ownerType}/${ownerId}/${role}`,
  },

  // Orders don't fit the resource() CRUD shape: lists and their items
  // live under one prefix, and reorder is its own verb.
  order: {
    lists: () => "/api/order/lists",
    list: (id) => `/api/order/lists/${id}`,
    createList: () => "/api/order/lists",
    updateList: (id) => `/api/order/lists/${id}`,
    patchList: (id) => `/api/order/lists/${id}`,
    removeList: (id) => `/api/order/lists/${id}`,
    duplicateList: (id) => `/api/order/lists/${id}/duplicate`,
    createItem: (listId) => `/api/order/lists/${listId}/items`,
    updateItem: (itemId) => `/api/order/items/${itemId}`,
    patchItem: (itemId) => `/api/order/items/${itemId}`,
    removeItem: (itemId) => `/api/order/items/${itemId}`,
    reorder: (listId) => `/api/order/lists/${listId}/reorder`,
    createSection: (listId) => `/api/order/lists/${listId}/sections`,
    updateSection: (sectionId) => `/api/order/sections/${sectionId}`,
    patchSection: (sectionId) => `/api/order/sections/${sectionId}`,
    removeSection: (sectionId) => `/api/order/sections/${sectionId}`,
    candidates: () => "/api/order/candidates",
    // The caller's own follows; PUT follows (replacing the group's previous
    // one) or sets the follow's importance, DELETE unfollows.
    follows: () => "/api/order/follows",
    followsForEntry: (entryId) => `/api/order/follows/entry/${entryId}`,
    follow: (listId) => `/api/order/lists/${listId}/follow`,
    // PUT marks one step of a followed order to skip, DELETE clears the mark.
    followSkip: (listId, stepId) =>
      `/api/order/lists/${listId}/follow/skips/${stepId}`,
  },

  mediaRelation: {
    kinds: () => "/api/media-relation/kinds",
    forEntry: () => "/api/media-relation/for-entry",
    inScope: () => "/api/media-relation/",
    create: () => "/api/media-relation/",
    patch: (id) => `/api/media-relation/${id}`,
    remove: (id) => `/api/media-relation/${id}`,
    resetScope: () => "/api/media-relation/scope",
    graph: () => "/api/media-relation/graph",
  },

  // One game's choice graph: its blocks (nodes), the branches and links out
  // of them (edges), and the viewer's own done/note marks on either. The graph
  // read takes `?game_id=`; node and edge writes need manage.catalog, a mark
  // needs self.personal_notes. `nextPart` creates a branch's next block and
  // points the branch at it in one write.
  gameChoice: {
    graph: () => "/api/game-choice/graph",
    createGroup: () => "/api/game-choice/groups",
    group: (id) => `/api/game-choice/groups/${id}`,
    createNode: () => "/api/game-choice/nodes",
    node: (id) => `/api/game-choice/nodes/${id}`,
    nextNode: (id) => `/api/game-choice/nodes/${id}/next`,
    insertNode: (id) => `/api/game-choice/nodes/${id}/insert`,
    linkNode: (id) => `/api/game-choice/nodes/${id}/link`,
    unlinkNode: (id) => `/api/game-choice/nodes/${id}/unlink`,
    nodeTree: (id) => `/api/game-choice/nodes/${id}/tree`,
    markNode: (id) => `/api/game-choice/nodes/${id}/mark`,
    createEdge: () => "/api/game-choice/edges",
    edge: (id) => `/api/game-choice/edges/${id}`,
  },

  formDefaults: {
    list: () => "/api/form-defaults/",
    detail: (type) => `/api/form-defaults/${type}`,
    update: (type) => `/api/form-defaults/${type}`,
    reset: (type) => `/api/form-defaults/${type}`,
  },

  randomPickerDefaults: {
    detail: (mode) => `/api/random-picker-defaults/${mode}`,
    update: (mode) => `/api/random-picker-defaults/${mode}`,
    reset: (mode) => `/api/random-picker-defaults/${mode}`,
  },

  person: {
    list: (qs = "") => `/api/person/${qs ? `?${qs}` : ""}`,
    detail: (id) => `/api/person/${id}`,
    create: () => "/api/person/",
    // POST {names}: the known persons an Add would be refused for.
    nameMatches: () => "/api/person/name-matches",
    update: (id) => `/api/person/${id}`,
    // PATCH: a partial body - the detail page's rating and remark.
    patch: (id) => `/api/person/${id}`,
    // POST: the MAL fill a save runs, blank columns only - the detail
    // page's Autofill & update. Answers the person as GET does; 422 when
    // there is nothing to fetch.
    autofill: (id) => `/api/person/${id}/autofill`,
    // The credit count the admin confirmed. Required: the API answers 409 if
    // it no longer matches, so a stale confirmation cannot delete history.
    remove: (id, credits) => `/api/person/${id}?credits=${credits}`,
    merge: (id) => `/api/person/${id}/merge`,
    entries: (id) => `/api/person/${id}/entries`,
    roleCounts: () => "/api/person/role-counts",
    roleScopes: () => "/api/person/role-scopes",
    // Club membership (person_membership). `clubs` reads and replaces the
    // clubs an artist belongs to; `members` reads and replaces a club's
    // members, in display order. PUT bodies: {club_ids} / {member_ids}.
    clubs: (id) => `/api/person/${id}/clubs`,
    members: (id) => `/api/person/${id}/members`,
    // An author's or illustrator's gallery of works. GET lists it, POST
    // (multipart, `files`) appends, PUT {attachment_ids} reorders; a single
    // picture is PATCHed {caption?, content_rating?} or DELETEd by its
    // attachment id.
    workImages: (id) => `/api/person/${id}/work-images`,
    workImage: (id, attachmentId) => `/api/person/${id}/work-images/${attachmentId}`,
    // The Add tab's MyAnimeList picker (ExternalSearchResult rows).
    searchMal: (q, limit = 10) =>
      `/api/person/search-mal?q=${encodeURIComponent(q)}&limit=${limit}`,
    // The Add tab's IMDb picker: TMDB people (IMDb has no public search),
    // and the IMDb name id + link of the one picked.
    searchImdb: (q, limit = 10) =>
      `/api/person/search-imdb?q=${encodeURIComponent(q)}&limit=${limit}`,
    tmdbImdbId: (ref) => `/api/person/tmdb-imdb-id?ref=${encodeURIComponent(ref)}`,
  },

  // A media entry's data completeness tier and its Does not exist marks
  // (app/routers/completeness.py). The field tables stay on the server.
  completeness: {
    get: (mediaType, entryId) => `/api/completeness/${mediaType}/${entryId}`,
    preview: (mediaType, entryId) =>
      `/api/completeness/${mediaType}/${entryId}/preview`,
    marks: (mediaType, entryId) =>
      `/api/completeness/${mediaType}/${entryId}/marks`,
  },

  // A game's or h-game's note sections marked Not needed
  // (app/routers/note_section_marks.py), written from the Modify page.
  noteSectionMarks: {
    put: (mediaType, entryId) => `/api/note-section-marks/${mediaType}/${entryId}`,
    markEmpty: (mediaType, entryId) =>
      `/api/note-section-marks/${mediaType}/${entryId}/mark-empty`,
  },

  credits: {
    get: (mediaType, entryId) => `/api/credits/${mediaType}/${entryId}`,
    update: (mediaType, entryId) => `/api/credits/${mediaType}/${entryId}`,
    // Per media type, how many entries use each studio, publisher, person
    // and vocabulary value - the Add/Modify suggestion order.
    usage: () => "/api/credits/usage",
  },

  // A character's other identities (admin-only). `list` takes
  // character_id= and/or name=.
  characterIdentity: {
    list: (qs = "") => `/api/character-identity/${qs ? `?${qs}` : ""}`,
    detail: (id) => `/api/character-identity/${id}`,
    create: () => "/api/character-identity/",
    update: (id) => `/api/character-identity/${id}`,
    // The cast-row count the admin confirmed; 409 if it moved.
    remove: (id, castings) => `/api/character-identity/${id}?castings=${castings}`,
    // The cast rows of this identity, grouped like character.entries.
    entries: (id) => `/api/character-identity/${id}/entries`,
  },
  character: {
    list: (qs = "") => `/api/character/${qs ? `?${qs}` : ""}`,
    detail: (id) => `/api/character/${id}`,
    create: () => "/api/character/",
    update: (id) => `/api/character/${id}`,
    // PATCH: a partial body - the detail page's rating and remark.
    patch: (id) => `/api/character/${id}`,
    // POST: the MAL fill a save runs, blank columns only - the detail
    // page's Autofill & update. Answers the character as GET does; 422 when
    // there is nothing to fetch.
    autofill: (id) => `/api/character/${id}/autofill`,
    // The casting count the admin confirmed. Required: the API answers 409 if
    // it no longer matches, so a stale confirmation cannot delete history.
    remove: (id, castings) => `/api/character/${id}?castings=${castings}`,
    merge: (id) => `/api/character/${id}/merge`,
    entries: (id) => `/api/character/${id}/entries`,
    // POST {casting_id}: that cast row's role, remark and photo replace the
    // character's (or its identity's). Answers the updated character.
    syncFromCast: (id) => `/api/character/${id}/sync-from-cast`,
    // The Add tab's MyAnimeList picker (ExternalSearchResult rows).
    searchMal: (q, limit = 10) =>
      `/api/character/search-mal?q=${encodeURIComponent(q)}&limit=${limit}`,
  },

  casting: {
    get: (mediaType, entryId) => `/api/casting/${mediaType}/${entryId}`,
    replace: (mediaType, entryId) => `/api/casting/${mediaType}/${entryId}`,
    // Entries in one franchise that have a cast, for the editor's import.
    sources: (qs) => `/api/casting/sources?${qs}`,
    // POST {media_type, mal_link}: the MAL entry's cast as cast rows.
    fromMal: () => "/api/casting/mal",
    // POST {media_type, entry_id, rows: [{character_id, identity_id}]}: each
    // row's original (role, voices), for "Sync from original".
    originals: () => "/api/casting/originals",
  },

  publisher: {
    // Optional query string, like person.list: `scope=<media-type>` narrows the
    // list to the publishers offered on that type. Called with no argument it
    // returns every publisher — which is what the admin list pages want, since
    // a publisher with no scope rows yet must still be reachable to be given
    // one.
    list: (qs = "") => `/api/publisher/${qs ? `?${qs}` : ""}`,
    detail: (id) => `/api/publisher/${id}`,
    create: () => "/api/publisher/",
    // POST {names}: the known publishers an Add would be refused for.
    nameMatches: () => "/api/publisher/name-matches",
    update: (id) => `/api/publisher/${id}`,
    // POST: IGDB's company record, blank columns only - the detail page's
    // Autofill & update, and the Add page's after its save. 422 when the
    // publisher has no IGDB link.
    autofill: (id) => `/api/publisher/${id}/autofill`,
    // PATCH: a partial body - the detail page's rating and remark.
    patch: (id) => `/api/publisher/${id}`,
    remove: (id, credits) => `/api/publisher/${id}?credits=${credits}`,
    merge: (id) => `/api/publisher/${id}/merge`,
    entries: (id) => `/api/publisher/${id}/entries`,
    // GET / PUT: the related companies - studios and publishers - each with
    // this side's remark and its kind.
    related: (id) => `/api/publisher/${id}/related`,
  },

  studio: {
    list: () => "/api/studio/",
    detail: (id) => `/api/studio/${id}`,
    create: () => "/api/studio/",
    // POST {names}: the known studios an Add would be refused for.
    nameMatches: () => "/api/studio/name-matches",
    update: (id) => `/api/studio/${id}`,
    // PATCH: a partial body - the detail page's rating and remark.
    patch: (id) => `/api/studio/${id}`,
    // POST: MAL, then IGDB, blank columns only - the detail page's
    // Autofill & update, and the Add page's after its save. Answers the
    // studio as GET does; 422 when there is nothing to fetch.
    autofill: (id) => `/api/studio/${id}/autofill`,
    remove: (id, credits) => `/api/studio/${id}?credits=${credits}`,
    merge: (id) => `/api/studio/${id}/merge`,
    entries: (id) => `/api/studio/${id}/entries`,
    // GET / PUT: the related companies - studios and publishers - each with
    // this side's remark and its kind.
    related: (id) => `/api/studio/${id}/related`,
    // GET: the people affiliated with this studio (written from the person).
    people: (id) => `/api/studio/${id}/people`,
  },

  // A franchise's CRUD is resource("franchise"); these are the routes it has
  // beyond that.
  franchise: {
    // GET / PUT: the related franchises, each with this side's remark.
    related: (id) => `/api/franchise/${id}/related`,
  },

  // A series' CRUD is resource("series"); this is the route it has beyond
  // that.
  series: {
    // GET / PUT: the related series, each with this side's remark.
    related: (id) => `/api/series/${id}/related`,
  },

  // Hand-maintained exchange rates, read by the statistics spend block and
  // written from the admin page. Not under `system`: those routes all sit
  // behind manage.pipelines, and the read has to be open to any member who
  // can open /statistics.
  planNext: {
    // Every one of the caller's own plan rows.
    list: () => "/api/plan-next/",
    // One of the caller's own plan rows: a PATCH of `{platform_group}`.
    row: (systemId) => `/api/plan-next/${systemId}`,
  },
  fxRates: {
    get: () => "/api/fx-rates",
    update: () => "/api/fx-rates",
  },

  // What the dashboard (/) reads beyond the pages it links to. `summary` is
  // the handler's (manage.requests); `recent` is a catalogue read, narrowed
  // to what the viewer may see.
  dashboard: {
    summary: () => "/api/dashboard/summary",
    recent: () => "/api/dashboard/recent",
  },

  system: {
    currentSeason: () => "/api/system/config/current_season",
    logs: () => "/api/system/logs",
    log: (id) => `/api/system/logs/${id}`,
    deleted: () => "/api/system/deleted",
    // Recent adds and edits across every media type, group and entity.
    history: () => "/api/system/history",
    deletedRecord: (id) => `/api/system/deleted/${id}`,
  },

  quotes: {
    list: (qs = "") => `/api/quote/${qs ? `?${qs}` : ""}`,
    grouped: (qs = "") => `/api/quote/grouped${qs ? `?${qs}` : ""}`,
    byEntry: (mediaType, entryId) =>
      `/api/quote/?media_type=${mediaType}&entry_id=${entryId}`,
    detail: (id) => `/api/quote/${id}`,
    create: () => "/api/quote/",
    update: (id) => `/api/quote/${id}`,
    patch: (id) => `/api/quote/${id}`,
    remove: (id) => `/api/quote/${id}`,
  },

  memes: {
    list: (qs = "") => `/api/meme/${qs ? `?${qs}` : ""}`,
    grouped: (qs = "") => `/api/meme/grouped${qs ? `?${qs}` : ""}`,
    byOwner: (ownerType, ownerId) =>
      `/api/meme/?owner_type=${ownerType}&owner_id=${ownerId}`,
    detail: (id) => `/api/meme/${id}`,
    create: () => "/api/meme/",
    update: (id) => `/api/meme/${id}`,
    patch: (id) => `/api/meme/${id}`,
    remove: (id) => `/api/meme/${id}`,
  },

  // The site-wide Resources page: a tree of groups and plain-text items. Plural
  // because `resource` (above) already names the per-media-type CRUD builder.
  resources: {
    list: () => "/api/resources",
    create: () => "/api/resources",
    patch: (id) => `/api/resources/${id}`,
    remove: (id) => `/api/resources/${id}`,
    reorder: () => "/api/resources/reorder",
  },

  // Requests and reports. `mine`, `create` and `update` are the filer's
  // (self.requests); `inbox`, `summary`, `status` and `remove` the handler's
  // (manage.requests).
  requests: {
    mine: () => "/api/requests/mine",
    create: () => "/api/requests",
    update: (id) => `/api/requests/${id}`,
    inbox: () => "/api/requests",
    summary: () => "/api/requests/summary",
    status: (id) => `/api/requests/${id}/status`,
    remove: (id) => `/api/requests/${id}`,
  },

  // 待補充 Needs Work: the marks on entries and groups, and the page that
  // lists them (the server groups by note; the page folds every note that is
  // not a common one into Other). Every route is manage.requests.
  needsWork: {
    list: () => "/api/needs-work",
    mark: (ownerType, ownerId) => `/api/needs-work/${ownerType}/${ownerId}`,
  },

  // The Add tabs' external pickers. CRUD for each type comes from
  // resource(type); these groups hold the endpoints that are not CRUD. Every
  // search answers ExternalSearchResult rows (external_id, link, title,
  // title_alt, year, detail, cover_url), or a 502 whose detail says why.
  // malPrefill(id) answers the form fields a picked MAL record fills
  // (lib/externalPick.js makeMalPick), a 404 for an unknown id, or a 502.
  anime: {
    searchMal: (q, limit = 10) =>
      `/api/anime/search-mal?q=${encodeURIComponent(q)}&limit=${limit}`,
    malPrefill: (id) => `/api/anime/mal-prefill/${encodeURIComponent(id)}`,
  },

  animeMovie: {
    searchMal: (q, limit = 10) =>
      `/api/anime-movie/search-mal?q=${encodeURIComponent(q)}&limit=${limit}`,
    malPrefill: (id) => `/api/anime-movie/mal-prefill/${encodeURIComponent(id)}`,
  },

  manga: {
    searchMal: (q, limit = 10) =>
      `/api/manga/search-mal?q=${encodeURIComponent(q)}&limit=${limit}`,
    malPrefill: (id) => `/api/manga/mal-prefill/${encodeURIComponent(id)}`,
  },

  // The gated types' pickers: MAL's Rx anime for hentai, its Hentai-genre
  // manga for h-comic. Both 404 to a session whose mode hides the type.
  hentai: {
    searchMal: (q, limit = 10) =>
      `/api/hentai/search-mal?q=${encodeURIComponent(q)}&limit=${limit}`,
    malPrefill: (id) => `/api/hentai/mal-prefill/${encodeURIComponent(id)}`,
  },

  hComic: {
    searchMal: (q, limit = 10) =>
      `/api/h-comic/search-mal?q=${encodeURIComponent(q)}&limit=${limit}`,
    malPrefill: (id) => `/api/h-comic/mal-prefill/${encodeURIComponent(id)}`,
  },

  book: {
    searchMal: (q, limit = 10) =>
      `/api/book/search-mal?q=${encodeURIComponent(q)}&limit=${limit}`,
    malPrefill: (id) => `/api/book/mal-prefill/${encodeURIComponent(id)}`,
    searchOpenLibrary: (q, limit = 10) =>
      `/api/book/search-openlibrary?q=${encodeURIComponent(q)}&limit=${limit}`,
  },

  // A TMDB result's external_id is a ref ("movie/603"), not the IMDb id the
  // row is keyed by; tmdbImdbId(ref) turns the picked one into
  // {imdb_id, imdb_link}, or a 404 when TMDB has none.
  movie: {
    searchTmdb: (q, limit = 10) =>
      `/api/movies/search-tmdb?q=${encodeURIComponent(q)}&limit=${limit}`,
    tmdbImdbId: (ref) => `/api/movies/tmdb-imdb-id?ref=${encodeURIComponent(ref)}`,
  },

  tvShow: {
    searchTmdb: (q, limit = 10) =>
      `/api/tv-shows/search-tmdb?q=${encodeURIComponent(q)}&limit=${limit}`,
    tmdbImdbId: (ref) => `/api/tv-shows/tmdb-imdb-id?ref=${encodeURIComponent(ref)}`,
  },

  cartoon: {
    searchTmdb: (q, limit = 10) =>
      `/api/cartoon/search-tmdb?q=${encodeURIComponent(q)}&limit=${limit}`,
    tmdbImdbId: (ref) => `/api/cartoon/tmdb-imdb-id?ref=${encodeURIComponent(ref)}`,
  },

  // Comic Vine allows 200 requests an hour, so its picker searches on Enter.
  comic: {
    searchComicVine: (q, limit = 10) =>
      `/api/comic/search-comicvine?q=${encodeURIComponent(q)}&limit=${limit}`,
  },

  // igdbNames(id) answers the CN and JP names IGDB holds for a picked game.
  game: {
    searchIgdb: (q, limit = 10) =>
      `/api/game/search-igdb?q=${encodeURIComponent(q)}&limit=${limit}`,
    igdbNames: (id) => `/api/game/igdb-names/${encodeURIComponent(id)}`,
  },

  // The gated h-game type's copy of the same picker endpoint. Its CRUD is
  // resource("h-game").
  hGame: {
    searchIgdb: (q, limit = 10) =>
      `/api/h-game/search-igdb?q=${encodeURIComponent(q)}&limit=${limit}`,
    igdbNames: (id) => `/api/h-game/igdb-names/${encodeURIComponent(id)}`,
  },

  dataControl: {
    fill: (type) => `/api/data-control/fill/${type}`,
    fillAll: () => "/api/data-control/fill/all",
    replace: (type) => `/api/data-control/replace/${type}`,
    replaceSingle: (type, id) => `/api/data-control/replace/${type}/${id}`,
    replaceAll: () => "/api/data-control/replace/all",
    pullAreas: () => "/api/data-control/pull/areas",
    pullArea: (area) => `/api/data-control/pull/areas/${area}`,
    pullAll: () => "/api/data-control/pull",
    backup: () => "/api/data-control/backup",
    calculateAll: () => "/api/data-control/calculate/all",
    // Calculate & Review: Calculate All's work steps, then every run and
    // check's count. `reviewCounts` counts again without the steps, every
    // logic or each one named.
    calculateReview: () => "/api/data-control/calculate/review",
    reviewCounts: (logics = []) => {
      const params = new URLSearchParams();
      logics.forEach((logic) => params.append("logic", logic));
      const query = params.toString();
      return `/api/data-control/check/review-counts${query ? `?${query}` : ""}`;
    },
    cleanScan: () => "/api/data-control/clean/scan",
    cleanApply: () => "/api/data-control/clean/apply",
    checkDuplicates: () => "/api/data-control/check/duplicates",
    // Every media entry by its data completeness tier; `mediaType` and `tier`
    // left out ask for every type and every tier's section.
    checkCompleteness: ({ mediaType, tier, page } = {}) => {
      const params = new URLSearchParams();
      if (mediaType) params.set("media_type", mediaType);
      if (tier) params.set("tier", tier);
      if (page) params.set("page", String(page));
      const query = params.toString();
      return `/api/data-control/check/completeness${query ? `?${query}` : ""}`;
    },
    checkCompletenessEntry: (mediaType, entryId) =>
      `/api/data-control/check/completeness/${mediaType}/${entryId}`,
    checkWithoutFranchise: () => "/api/data-control/check/without-franchise",
    checkFranchisesWithoutType: () =>
      "/api/data-control/check/franchises-without-type",
    checkEmptyGroups: () => "/api/data-control/check/empty-groups",
    checkValuesNotOnList: () => "/api/data-control/check/values-not-on-list",
    checkProgressAboveTotal: () => "/api/data-control/check/progress-above-total",
    checkBookTotals: () => "/api/data-control/check/book-totals",
    checkCompaniesWithoutIgdbLink: () =>
      "/api/data-control/check/companies-without-igdb-link",
    checkSequelsNotLinked: () => "/api/data-control/check/sequels-not-linked",
    checkNotNeededNoteSections: () =>
      "/api/data-control/check/not-needed-note-sections",
    clearNoteSectionMarks: () =>
      "/api/data-control/calculate/clear-note-section-marks",
    checkRelationPairRules: () => "/api/data-control/check/relation-pair-rules",
    checkOrderStepsBeyondTotal: () =>
      "/api/data-control/check/order-steps-beyond-total",
    checkWithoutKnownTotal: () => "/api/data-control/check/without-known-total",
    checkMusic: () => "/api/data-control/check/music",
    checkAloneGroups: () => "/api/data-control/check/alone-groups",
    markAloneGroupReviewed: (kind, id) =>
      `/api/data-control/check/alone-groups/${kind}/${id}/reviewed`,
    checkCoverImage: () => "/api/data-control/calculate/check-cover-image",
    setCoverFields: () => "/api/data-control/calculate/set-cover-image-fields",
    downloadMissingCovers: () => "/api/data-control/calculate/download-missing-covers",
    deleteOrphanedCovers: () => "/api/data-control/calculate/delete-orphaned-covers",
    checkUncastCharacters: () => "/api/data-control/check/uncast-characters",
    removeUncastCharacters: () =>
      "/api/data-control/calculate/remove-uncast-characters",
    checkOrphanSeasonalRows: () => "/api/data-control/check/orphan-seasonal-rows",
    removeOrphanSeasonalRows: () =>
      "/api/data-control/calculate/remove-orphan-seasonal-rows",
    checkFreeGamesWithListPrice: () =>
      "/api/data-control/check/free-games-with-list-price",
    zeroFreeGamesListPrice: () =>
      "/api/data-control/calculate/zero-free-games-list-price",
    checkBoughtCopiesWithoutListPrice: () =>
      "/api/data-control/check/bought-copies-without-list-price",
    checkMalNamesNotMatched: () => "/api/data-control/check/mal-names-not-matched",
    linkMalName: (id) => `/api/data-control/mal-names-not-matched/${id}/link`,
    createFromMalName: (id) => `/api/data-control/mal-names-not-matched/${id}/create`,
  },
};
