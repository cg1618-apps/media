// Frontend: root React component that wires providers and routes together.
import { Suspense, lazy } from "react";
import {
  BrowserRouter,
  Navigate,
  Routes,
  Route,
  useLocation,
} from "react-router-dom";
import { AuthProvider } from "./contexts/AuthContext";
import { ThemeProvider } from "./contexts/ThemeContext";
import { ToastProvider } from "./hooks/useToast";
import Layout from "./components/layout/Layout";
import ProtectedRoute from "./components/layout/ProtectedRoute";
import { LIBRARY_MEDIA_TYPE_PERMISSIONS } from "./config/navigation";
import { useConstants } from "./config/useConstants";

import Index from "./pages/public/Index";
import UnderDevelopment from "./pages/public/UnderDevelopment";
import Login from "./pages/public/Login";
import Search from "./pages/public/Search";

import Collection from "./pages/detail/Collection";
import Franchise from "./pages/detail/Franchise";
import Series from "./pages/detail/Series";
import Anime from "./pages/detail/Anime";
import AnimeMovie from "./pages/detail/AnimeMovie";
import Movie from "./pages/detail/Movie";
import TV from "./pages/detail/TV";
import Cartoon from "./pages/detail/Cartoon";
import Manga from "./pages/detail/Manga";
import Book from "./pages/detail/Book";
import Comic from "./pages/detail/Comic";
import Game from "./pages/detail/Game";
import HComic from "./pages/detail/HComic";
import HGame from "./pages/detail/HGame";
import Hentai from "./pages/detail/Hentai";


import CollectionLibrary from "./pages/library/CollectionLibrary";
import Library from "./pages/library/Library";
import FranchiseLibrary from "./pages/library/FranchiseLibrary";
import SeriesLibrary from "./pages/library/SeriesLibrary";
const StudioLibrary = lazy(() => import("./pages/library/StudioLibrary"));
const Studio = lazy(() => import("./pages/detail/Studio"));
const ChoicesPage = lazy(() => import("./pages/detail/ChoicesPage"));
const PublisherLibrary = lazy(
  () => import("./pages/library/PublisherLibrary"),
);
const Publisher = lazy(() => import("./pages/detail/Publisher"));
const PersonLibrary = lazy(() => import("./pages/library/PersonLibrary"));
const Person = lazy(() => import("./pages/detail/Person"));
const CharacterLibrary = lazy(() => import("./pages/library/CharacterLibrary"));
const Character = lazy(() => import("./pages/detail/Character"));
const Identity = lazy(() => import("./pages/detail/Identity"));


// Route-level code splitting: the admin pages, the relations canvas
// (@xyflow) and the statistics pages are a large share of the bundle and
// never needed on first paint. Each becomes its own chunk, fetched on
// first navigation.
const Order = lazy(() => import("./pages/detail/Order"));
const SeasonalDetail = lazy(() => import("./pages/public/SeasonalDetail"));
const Plan = lazy(() => import("./pages/public/Plan"));
const SeasonalOverall = lazy(() => import("./pages/public/SeasonalOverall"));
const Statistics = lazy(() => import("./pages/public/Statistics"));
const FutureReleases = lazy(() => import("./pages/public/FutureReleases"));
const Completions = lazy(() => import("./pages/public/Completions"));
const RandomPicker = lazy(() => import("./pages/public/RandomPicker"));
const Quotes = lazy(() => import("./pages/public/Quotes"));
const Memes = lazy(() => import("./pages/public/Memes"));
const Resources = lazy(() => import("./pages/public/Resources"));
const Settings = lazy(() => import("./pages/public/Settings"));
const ResetPassword = lazy(() => import("./pages/public/ResetPassword"));
const Register = lazy(() => import("./pages/public/Register"));
const MyRequests = lazy(() => import("./pages/public/MyRequests"));
const Admin = lazy(() => import("./pages/admin/Admin"));
const Add = lazy(() => import("./pages/admin/Add"));
const Modify = lazy(() => import("./pages/admin/Modify"));
const Delete = lazy(() => import("./pages/admin/Delete"));
const FormDefaults = lazy(() => import("./pages/admin/FormDefaults"));
const PickerDefaults = lazy(() => import("./pages/admin/PickerDefaults"));
const DataHistory = lazy(() => import("./pages/admin/DataHistory"));
const RequestInbox = lazy(() => import("./pages/admin/RequestInbox"));
const NeedsWork = lazy(() => import("./pages/admin/NeedsWork"));
const Orders = lazy(() => import("./pages/admin/Orders"));
const Relations = lazy(() => import("./pages/admin/Relations"));
const SystemOptions = lazy(() => import("./pages/admin/SystemOptions"));
const Aliases = lazy(() => import("./pages/admin/Aliases"));
const AliasReview = lazy(() => import("./pages/admin/AliasReview"));
const ExternalApis = lazy(() => import("./pages/admin/ExternalApis"));
const BusinessLogic = lazy(() => import("./pages/admin/BusinessLogic"));
const Images = lazy(() => import("./pages/admin/Images"));
const Roles = lazy(() => import("./pages/admin/Roles"));
const Users = lazy(() => import("./pages/admin/Users"));
const ContentLabels = lazy(() => import("./pages/admin/ContentLabels"));

const AccessModes = lazy(() => import("./pages/admin/AccessModes"));
// The Book type was called Novel, and its pages lived under /novel and
// /library/novel. An old link or bookmark lands on the same page: only the
// type segment of the path is swapped, so the public id, slug, query and hash
// are carried over as they were, and `replace` keeps the dead URL out of the
// history.
function NovelToBookRedirect() {
  const { pathname, search, hash } = useLocation();
  const to = pathname.replace(/^(\/library)?\/novel(?=\/|$)/, "$1/book");
  return <Navigate to={`${to}${search}${hash}`} replace />;
}

// Orders were called watch orders, at /watch-order/<id> and /watch-orders. An
// order may mix watching, reading and playing, so the feature is an "order";
// an old link or bookmark lands on the same page the way /novel's do.
function WatchOrderToOrderRedirect() {
  const { pathname, search, hash } = useLocation();
  const to = pathname.replace(/^\/watch-order(s?)(?=\/|$)/, "/order$1");
  return <Navigate to={`${to}${search}${hash}`} replace />;
}

function RouteFallback() {
  return <div className="p-8 text-sm text-text-faint">Loading…</div>;
}

export default function App() {
  // Fetches /api/constants once on mount and, when it resolves, overwrites
  // the bundled fieldOptions.js arrays in place (see applyConstants) and
  // re-renders this tree so every <select> that maps over those arrays
  // (Add/Modify tabs, none of which call this hook themselves) switches
  // from the pre-fetch fallback to the real API-sourced values.
  useConstants();

  return (
    // The QueryClientProvider lives in main.jsx (one cache for the app);
    // provider order below: auth, then UI helpers, then routing.
    <ThemeProvider>
      <AuthProvider>
        <ToastProvider>
          <BrowserRouter
            future={{ v7_startTransition: true, v7_relativeSplatPath: true }}
          >
            <Suspense fallback={<RouteFallback />}>
            <Routes>
              <Route element={<Layout />}>
                {/* Pages anyone can visit: the dashboard, login, the
                    media and group libraries and their detail pages. */}
                <Route path="/" element={<Index />} />
                <Route path="/login" element={<Login />} />
                {/* In no menu: reached only by a reset link the admin
                    hands out, which carries its own ?code=. */}
                <Route path="/reset" element={<ResetPassword />} />
                {/* In no menu either: reached only by an invite link the
                    admin hands out, which carries its own ?code=. */}
                <Route path="/register" element={<Register />} />
                <Route
                  path="/library/collection"
                  element={<CollectionLibrary />}
                />
                <Route
                  path="/library/franchise"
                  element={<FranchiseLibrary />}
                />
                <Route path="/library/series" element={<SeriesLibrary />} />
                {/* The gated h-comic type: both of its routes ask the same
                    question navigation.js asks for its nav row -
                    canSeeGatedType - so a session that cannot see the type
                    has neither a link nor a page. The static library path
                    outranks /library/:type below. */}
                <Route element={<ProtectedRoute gatedType="h-comic" />}>
                  <Route
                    path="/library/h-comic"
                    element={<Library type="h-comic" />}
                  />
                  {/* The picker has its own key: the type's gate and
                      view.random_picker, both asked. */}
                  <Route element={<ProtectedRoute permission="view.random_picker" />}>
                    <Route
                      path="/random/h-comic"
                      element={<RandomPicker type="h-comic" />}
                    />
                  </Route>
                  <Route
                    path="/h-comic/:publicId/:slug?"
                    element={<HComic />}
                  />
                </Route>
                {/* The gated h-game type, guarded the same way. */}
                <Route element={<ProtectedRoute gatedType="h-game" />}>
                  <Route
                    path="/library/h-game"
                    element={<Library type="h-game" />}
                  />
                  {/* The picker has its own key: the type's gate and
                      view.random_picker, both asked. */}
                  <Route element={<ProtectedRoute permission="view.random_picker" />}>
                    <Route
                      path="/random/h-game"
                      element={<RandomPicker type="h-game" />}
                    />
                  </Route>
                  <Route
                    path="/h-game/:publicId/:slug?"
                    element={<HGame />}
                  />
                  <Route
                    path="/choices/h-game/:publicId"
                    element={<ChoicesPage type="h-game" />}
                  />
                </Route>
                {/* The gated hentai type, guarded the same way. */}
                <Route element={<ProtectedRoute gatedType="hentai" />}>
                  <Route
                    path="/library/hentai"
                    element={<Library type="hentai" />}
                  />
                  {/* The picker has its own key: the type's gate and
                      view.random_picker, both asked. */}
                  <Route element={<ProtectedRoute permission="view.random_picker" />}>
                    <Route
                      path="/random/hentai"
                      element={<RandomPicker type="hentai" />}
                    />
                  </Route>
                  <Route
                    path="/hentai/:publicId/:slug?"
                    element={<Hentai />}
                  />
                </Route>
                {/* Book was Novel; the old library path outranks
                    /library/:type and sends its visitor on. */}
                <Route path="/library/novel" element={<NovelToBookRedirect />} />
                <Route path="/library/:type" element={<Library />} />
                <Route path="/anime/:publicId/:slug?" element={<Anime />} />
                <Route
                  path="/anime-movie/:publicId/:slug?"
                  element={<AnimeMovie />}
                />
                <Route path="/movie/:publicId/:slug?" element={<Movie />} />
                <Route path="/tv-show/:publicId/:slug?" element={<TV />} />
                <Route path="/cartoon/:publicId/:slug?" element={<Cartoon />} />
                <Route path="/manga/:publicId/:slug?" element={<Manga />} />
                <Route path="/book/:publicId/:slug?" element={<Book />} />
                <Route
                  path="/novel/:publicId/:slug?"
                  element={<NovelToBookRedirect />}
                />
                <Route path="/comic/:publicId/:slug?" element={<Comic />} />
                <Route path="/game/:publicId/:slug?" element={<Game />} />
                <Route path="/choices/game/:publicId" element={<ChoicesPage type="game" />} />
                <Route path="/collection/:publicId/:slug?" element={<Collection />} />
                <Route path="/franchise/:publicId/:slug?" element={<Franchise />} />
                <Route path="/series/:publicId/:slug?" element={<Series />} />
                <Route path="/order/:publicId/:slug?" element={<Order />} />
                <Route
                  path="/watch-order/:publicId/:slug?"
                  element={<WatchOrderToOrderRedirect />}
                />
                <Route path="/watch-orders" element={<WatchOrderToOrderRedirect />} />
                <Route
                  path="/under-development"
                  element={<UnderDevelopment />}
                />
                {/* The Guide is not written yet, so it shows the holding page.
                    Open to everyone: the nav offers it to guest, shared and
                    user only (navigation.js's `excludes`), but no one is sent
                    to log in for opening it. */}
                <Route path="/guide" element={<UnderDevelopment />} />

                {/* Everything below is a member's view, closed to a guest.
                    Each block asks one view.* key, the same one
                    navigation.js asks for the rows that link here - the two
                    permission surfaces have to agree. */}

                {/* The credited entities: their libraries and detail pages,
                    one key per kind. Entity names on the open pages render
                    as plain text without that kind's key (useEntityHref). */}
                <Route element={<ProtectedRoute permission="view.studio" />}>
                  <Route path="/library/studio" element={<StudioLibrary />} />
                  <Route path="/studio/:publicId/:slug?" element={<Studio />} />
                </Route>
                <Route element={<ProtectedRoute permission="view.publisher" />}>
                  <Route
                    path="/library/publisher"
                    element={<PublisherLibrary />}
                  />
                  <Route path="/publisher/:publicId/:slug?" element={<Publisher />} />
                </Route>
                {/* A seiyuu is a person: the Person library's Type filter
                    finds them, and an old /library/seiyuu link lands there. */}
                <Route element={<ProtectedRoute permission="view.person" />}>
                  <Route path="/library/person" element={<PersonLibrary />} />
                  <Route
                    path="/library/seiyuu"
                    element={<Navigate to="/library/person" replace />}
                  />
                  <Route path="/person/:publicId/:slug?" element={<Person />} />
                </Route>
                {/* An identity is a page of a character. */}
                <Route element={<ProtectedRoute permission="view.character" />}>
                  <Route
                    path="/library/character"
                    element={<CharacterLibrary />}
                  />
                  <Route path="/character/:publicId/:slug?" element={<Character />} />
                  <Route path="/identity/:publicId/:slug?" element={<Identity />} />
                </Route>

                {/* Search, which reaches every table at once. Nav.jsx hides
                    NavSearch on the same key. */}
                <Route element={<ProtectedRoute permission="view.search" />}>
                  <Route path="/search" element={<Search />} />
                </Route>

                {/* The Random Picker asks its own key, as the gated
                    /random/h-* routes above do. */}
                <Route element={<ProtectedRoute permission="view.random_picker" />}>
                  <Route path="/random" element={<RandomPicker />} />
                  <Route path="/random/:type" element={<RandomPicker />} />
                </Route>
                {/* Future Releases and Seasonal read the catalogue: any
                    viewer that reads one ordinary media type opens them, the
                    same list navigation.js asks for their rows and the Library
                    tab. Each page draws the viewer's own version with a list
                    (self.list) and the catalogue's without one. */}
                <Route
                  element={<ProtectedRoute anyPermission={LIBRARY_MEDIA_TYPE_PERMISSIONS} />}
                >
                  <Route path="/future-releases" element={<FutureReleases />} />
                  <Route path="/seasonal" element={<SeasonalOverall />} />
                  <Route
                    path="/seasonal/:seasonal_id"
                    element={<SeasonalDetail />}
                  />
                </Route>
                {/* Statistics asks its own key, view.statistics - super, user
                    and shared, never guest - as /api/statistics/catalogue
                    and navigation.js's row do. */}
                <Route element={<ProtectedRoute permission="view.statistics" />}>
                  <Route path="/statistics" element={<Statistics />} />
                </Route>
                {/* The site-wide Resources page is the admin's and super's
                    alone: manage.resources gates /api/resources reads and
                    writes both, so a member is not shown it at all. */}
                <Route element={<ProtectedRoute permission="manage.resources" />}>
                  <Route path="/resources" element={<Resources />} />
                </Route>
                <Route element={<ProtectedRoute feature="quotes_memes" />}>
                  <Route path="/quote" element={<Quotes />} />
                  <Route path="/meme" element={<Memes />} />
                </Route>

                {/* Per-user pages: a plan queue and a list's completions
                    belong to one account, and their APIs 401 a stranger.

                    `permission="self.list"`, not `requireAuth`. These asked
                    two different questions until 2026-09-12: the route let in
                    any signed-in account while navigation.js listed the links
                    only for self.list holders, so the NAV was the stricter
                    surface and these pages were reachable but unlisted - the
                    opposite of the usual mismatch, and harder to notice
                    because nothing looks broken. The two surfaces have to ask
                    the same question; self.list is the right one, since every
                    control on these pages writes the viewer's own rows. */}
                <Route element={<ProtectedRoute permission="self.list" />}>
                  <Route path="/completions" element={<Completions />} />
                  <Route path="/plan" element={<Plan />} />
                </Route>

                {/* Any signed-in member, not an admin: this block asks for
                    self.list explicitly. The admin does not pass - its role
                    holds no self.* key, since an admin keeps no library of
                    its own. */}
                <Route element={<ProtectedRoute permission="self.list" />}>
                  <Route path="/settings" element={<Settings />} />
                </Route>

                {/* The filer's own requests. self.requests, the key the
                    header's Requests link asks: user and super, never the
                    admin account (its role holds no self.* key). */}
                <Route element={<ProtectedRoute permission="self.requests" />}>
                  <Route path="/requests" element={<MyRequests />} />
                </Route>

                {/* The handler's inbox: its own permission, not the
                    pipelines', though navigation.js lists it under the
                    System tab. */}
                <Route element={<ProtectedRoute permission="manage.requests" />}>
                  <Route path="/request-inbox" element={<RequestInbox />} />
                  {/* 待補充 Needs Work: the marks on incomplete entries and
                      groups, handled by whoever handles incomplete-data
                      reports. /api/needs-work asks manage.requests too. */}
                  <Route path="/needs-work" element={<NeedsWork />} />
                </Route>

                {/* Catalogue work. manage.catalog is what the SPA's isAdmin
                    has meant since Phase A, so a super account reaches all of
                    these. */}
                <Route element={<ProtectedRoute permission="manage.catalog" />}>
                  <Route path="/add" element={<Add />} />
                  <Route path="/modify" element={<Modify />} />
                  <Route path="/delete" element={<Delete />} />
                  <Route path="/defaults" element={<FormDefaults />} />
                  <Route path="/random-defaults" element={<PickerDefaults />} />
                  <Route path="/orders" element={<Orders />} />
                  <Route path="/relations" element={<Relations />} />
                </Route>

                {/* The Note pages - the vocabulary, its translations and which
                    columns each external API writes. manage.options, the key
                    /api/options/entity-records and /api/constants/external-apis
                    ask: the admin's and super's. Read-only for both - an
                    option is written on the forms, under manage.catalog. */}
                <Route element={<ProtectedRoute permission="manage.options" />}>
                  <Route path="/options" element={<SystemOptions />} />
                  <Route path="/aliases" element={<Aliases />} />
                  <Route path="/external-apis" element={<ExternalApis />} />
                  {/* The pending source values and the three actions on
                      them. Listed under the System tab in navigation.js,
                      but the same key as the pages above: /api/aliases asks
                      manage.options. */}
                  <Route path="/alias-review" element={<AliasReview />} />
                </Route>

                {/* The image library: manage.images, the key /api/images
                    asks. */}
                <Route element={<ProtectedRoute permission="manage.images" />}>
                  <Route path="/images" element={<Images />} />
                </Route>

                {/* Pipeline work: these pages call only /api/system/* and
                    /api/data-control/*, which require manage.pipelines, not
                    manage.catalog. */}
                <Route element={<ProtectedRoute permission="manage.pipelines" />}>
                  <Route path="/system" element={<Admin />} />
                  <Route path="/data-history" element={<DataHistory />} />
                  {/* Listed under Note, but it explains the pipelines, so it
                      takes their gate: super and admin, nobody else. */}
                  <Route path="/business-logic" element={<BusinessLogic />} />
                </Route>

                {/* The label reference. Read by the admin, to see what each
                    mode shows, and by super, who attaches the labels - the
                    same either-of the server's GET /api/content-labels/ asks,
                    and the same list navigation.js asks for the row. */}
                <Route
                  element={
                    <ProtectedRoute anyPermission={["admin.authz", "manage.catalog"]} />
                  }
                >
                  <Route path="/content-labels" element={<ContentLabels />} />
                </Route>

                {/* Changing who may do what. Admin only. */}
                <Route element={<ProtectedRoute permission="admin.authz" />}>
                  <Route path="/roles" element={<Roles />} />
                  <Route path="/users" element={<Users />} />
                  {/* Same gate as its neighbours, and the same one
                      navigation.js asks for this link - a route gate and its
                      nav entry must ask the same question. */}
                  <Route path="/access-modes" element={<AccessModes />} />
                </Route>
              </Route>
            </Routes>
            </Suspense>
          </BrowserRouter>
        </ToastProvider>
      </AuthProvider>
    </ThemeProvider>
  );
}

