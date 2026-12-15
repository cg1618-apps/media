// Frontend: page component file for Add.
import { formCountProblem } from "../../lib/progressLimit";
import { useState, useEffect, useRef } from "react";
import { Link } from "react-router-dom";
import { flushSync } from "react-dom";
import { useQueryClient } from "@tanstack/react-query";
import { useToast } from "../../hooks/useToast";
import {
  getDisplayName,
  buildAnimePayload,
  buildAnimeMoviePayload,
  cartoonFieldsPayload,
  comicFieldsPayload,
  gameFieldsPayload,
  hComicFieldsPayload,
  hGameFieldsPayload,
  hentaiFieldsPayload,
  mangaFieldsPayload,
  movieFieldsPayload,
  bookFieldsPayload,
  tvShowFieldsPayload,
} from "../../utils/media";
import { clearedForRegion } from "../../lib/hComicRegion";
import { mergeHComicAutofill } from "../../lib/restrictedSources";
import { RestrictedPrefillProvider } from "../../contexts/RestrictedPrefillContext";
import {
  requiredLabelsForFranchiseType,
  requiredLabelsForType,
} from "../../lib/gatedTypes";
import { seriesPickerItems } from "../../lib/seriesPickerItems";
import { formNames, useDuplicateWarning } from "../../hooks/useDuplicateWarning";
import { useCastCreate } from "../../hooks/useCastCreate";
import { useViewScope } from "../../hooks/useViewScope";
import {
  entitySaveBody,
  entrySaveBody,
  franchiseMissing,
  groupSaveBody,
  saveToast,
} from "../../lib/entrySave";
import { invalidateRatingReads, ratingSaveExtra } from "../../lib/recordRating";
import { entityPath } from "../../lib/entityPath";
import { entryHasName, entryNameRefusal } from "../../lib/naming";
import { useGroupQuickCreate } from "../../hooks/useGroupQuickCreate";
import { entryGroupNames, hasAnyName } from "../../lib/groupQuickCreate";
import CollectionAddTab, {
  defaultCollection,
} from "../add-tabs/CollectionAddTab";
import FranchiseAddTab, { defaultFranchise } from "../add-tabs/FranchiseAddTab";
import SeriesAddTab, { defaultSeries } from "../add-tabs/SeriesAddTab";
import {
  categoryHasAliases,
  cleanAliases,
} from "../../components/forms/AliasPicker";
import AliasTab from "../../components/forms/AliasTab";
import { categoryHasUsages } from "../../components/forms/UsagePicker";
import OptionsAddTab from "../add-tabs/OptionsAddTab";
import PersonAddTab, { defaultPerson } from "../add-tabs/PersonAddTab";
import IdentityAddTab from "../add-tabs/IdentityAddTab";
import CharacterAddTab, {
  defaultCharacter,
} from "../add-tabs/CharacterAddTab";
import StudioAddTab, { defaultStudio } from "../add-tabs/StudioAddTab";
import PublisherAddTab, {
  defaultPublisher,
} from "../add-tabs/PublisherAddTab";
import QuoteAddTab from "../add-tabs/QuoteAddTab";
import MemeAddTab from "../add-tabs/MemeAddTab";
import { emptyQuote, toQuotePayload } from "../../components/forms/QuoteForm";
import { emptyMeme, toMemePayload } from "../../components/forms/MemeForm";
import { attachUploadedImage } from "../../components/forms/ImagePicker";
import { endpoints } from "../../api/endpoints";
import { useEntryLists, GROUP_LIST_TYPES } from "../../hooks/useEntryLists";
import { ADD_TAB_LISTS, listsForTab } from "../../config/adminEntryLists";
import ContentLabelPicker, {
  GROUP_HIDES,
  GROUP_SCOPE_NOTES,
  LABELLABLE_TABS,
} from "../../components/forms/ContentLabelPicker";
import { errorMessage, fetchJson, jsonBody } from "../../api/client";
import { castIdentityProblem } from "../../lib/castOrder";
import { exclusiveSourceProblem } from "../../lib/exclusiveSource";
import MangaAddTab, { defaultManga } from "../add-tabs/MangaAddTab";
import BookAddTab, { defaultBook } from "../add-tabs/BookAddTab";
import ComicAddTab, { defaultComic } from "../add-tabs/ComicAddTab";
import GameAddTab, { defaultGame } from "../add-tabs/GameAddTab";
import HComicAddTab, {
  H_COMIC_FRANCHISE_TYPE,
  defaultHComic,
} from "../add-tabs/HComicAddTab";
import HGameAddTab, {
  H_GAME_FRANCHISE_TYPE,
  defaultHGame,
} from "../add-tabs/HGameAddTab";
import HentaiAddTab, {
  HENTAI_FRANCHISE_TYPE,
  defaultHentai,
} from "../add-tabs/HentaiAddTab";
import CartoonAddTab, { defaultCartoon } from "../add-tabs/CartoonAddTab";
import TvShowAddTab, { defaultTvShow } from "../add-tabs/TvShowAddTab";
import MovieAddTab, { defaultMovie } from "../add-tabs/MovieAddTab";
import AnimeMovieAddTab, {
  defaultAnimeMovie,
} from "../add-tabs/AnimeMovieAddTab";
import AnimeAddTab, { defaultAnime } from "../add-tabs/AnimeAddTab";
import AddedEntryNotes from "../add-tabs/AddedEntryNotes";
import {
  NO_FORM_DEFAULTS,
  autofillFields,
  loadFormDefaults,
  prefillPicks,
  resolveDefaults,
  useFormDefaults,
} from "../../hooks/useFormDefaults";
import { buildAutofillPatch, fillOnlyAutofillPatch } from "../../lib/autofill";
import {
  makeEntityMalPick,
  makeExternalPick,
  makeIgdbPick,
  makeMalPick,
  makeTmdbPick,
  personNamesTaken,
  toIntId,
  toStringId,
} from "../../lib/externalPick";
import { ADMIN_TABS } from "../../config/adminTabs";
import { PERSON_NAME_FIELDS, STUDIO_NAME_FIELDS } from "../../lib/naming";
import { CHARACTER_NAME_FIELDS } from "../add-tabs/CharacterAddTab";
import { CONTENT_RATING_NORMAL, OPTION_CATEGORIES } from "../../config/fieldOptions";
import AdminTabBar from "../../components/layout/AdminTabBar";
import { fetchAllSources } from "../../lib/sources";
import { withMediaType } from "../../lib/suggestionOrder";
import { characterTagsPayload, firstsPayload } from "../../lib/characterForm";
import {
  autofillAfterAdd,
  enrichEntry,
  showEnrichToast,
  showEntityAddToast,
} from "../../lib/enrich";
import useLabelTagSync from "../../hooks/useLabelTagSync";
import NeedsWorkAddField, {
  EMPTY_NEEDS_WORK,
} from "../../components/needs-work/NeedsWorkAddField";
import { NEEDS_WORK_OWNER_TYPES } from "../../lib/needsWork";
import EntryFlags from "../../components/forms/EntryFlags";
import FormMarksSection from "../../components/forms/FormMarksSection";
import { countriesPayload } from "../../lib/countries";

// The media types whose form carries a cast.
const CAST_TABS = new Set([
  "anime",
  "anime-movie",
  "manga",
  "book",
  "h-comic",
  "hentai",
  "game",
]);

export default function Add() {
  const { showToast } = useToast();
  const { ownData } = useViewScope();
  const { confirmNewCast, castCreateModal } = useCastCreate();
  // The cast confirmNewCast answered for this save (new characters filled
  // in), read by entryBody.
  const confirmedCast = useRef(undefined);

  // A media entry's Add body: its columns plus credits, tags, the cast, the
  // cover picked before it existed, the 待補充 mark and the content labels
  // (last), all written by the one POST (lib/entrySave.js).
  function entryBody(mediaType, payload, form, coverImageId) {
    return entrySaveBody(
      mediaType,
      payload,
      { ...form, pending_image_id: coverImageId },
      {
        cast: CAST_TABS.has(mediaType) ? confirmedCast.current ?? [] : undefined,
        contentLabels,
        needsWork: needsWork.flagged ? needsWork : undefined,
      },
    );
  }

  // Entry lists are fetched per tab, not all twelve up front - see
  // hooks/useEntryLists.js. The aliases below keep every reader in this file
  // reading the same names it always has.
  const { lists, ensure, setList, isLoading } = useEntryLists();
  const allAnime = lists.anime;
  const allCollections = lists.collection;
  const allFranchises = lists.franchise;
  const allSeries = lists.series;
  const allAnimeMovies = lists["anime-movie"];
  const allMovies = lists.movie;
  const allTvShows = lists["tv-show"];
  const allCartoons = lists.cartoon;
  const allMangas = lists.manga;
  const allBooks = lists.book;
  const allComics = lists.comic;
  const allGames = lists.game;
  const allHComics = lists["h-comic"];
  const allHGames = lists["h-game"];
  const allHentai = lists.hentai;
  // Every submit handler appends its newly created row to the list it came
  // from, so the picker offers it without a refetch.
  const setAllAnime = (v) => setList("anime", v);
  const setAllCollections = (v) => setList("collection", v);
  const setAllFranchises = (v) => setList("franchise", v);
  const setAllSeries = (v) => setList("series", v);
  // The franchise and series an entry's save creates when the form names
  // ones that do not exist: one confirmation each, franchise first, names
  // editable.
  const { createMissingGroups, groupCreateModal } = useGroupQuickCreate({
    showToast,
    onFranchiseCreated: (nf) => setAllFranchises((prev) => [...prev, nf]),
    onSeriesCreated: (ns) => setAllSeries((prev) => [...prev, ns]),
  });
  const setAllAnimeMovies = (v) => setList("anime-movie", v);
  const setAllMovies = (v) => setList("movie", v);
  const setAllTvShows = (v) => setList("tv-show", v);
  const setAllCartoons = (v) => setList("cartoon", v);
  const setAllMangas = (v) => setList("manga", v);
  const setAllBooks = (v) => setList("book", v);
  const setAllComics = (v) => setList("comic", v);
  const setAllGames = (v) => setList("game", v);
  const setAllHComics = (v) => setList("h-comic", v);
  const setAllHGames = (v) => setList("h-game", v);
  const setAllHentai = (v) => setList("hentai", v);
  const [sources, setSources] = useState({ options: [], studios: [], people: {} });
  // Admin-configured form defaults, keyed by media type - the cache /defaults
  // writes on save. NO_FORM_DEFAULTS (the built-ins) until it loads, and on a
  // failure.
  const queryClient = useQueryClient();
  const { data: formDefaults = NO_FORM_DEFAULTS } = useFormDefaults();
  // for entry lists too is what made this page slow to first paint.
  const [sourcesLoading, setSourcesLoading] = useState(true);

  // Content labels are the same eight keys for every media type, so they
  // live on the page rather than in each per-type form object.
  const [contentLabels, setContentLabels] = useState([]);
  // The 待補充 mark, page-level for the same reason: one field for the twelve
  // media tabs and the three group tabs, sent in the create's one request.
  const [needsWork, setNeedsWork] = useState(EMPTY_NEEDS_WORK);
  const [activeTab, setActiveTab] = useState("anime");
  const [submitting, setSubmitting] = useState(false);
  const [lastAdded, setLastAddedName] = useState(null);
  // The media entry behind the "Added" banner, as { ownerType, entry }, so the
  // page can show that entry's notes. Every banner change clears it, and only
  // a media create handler sets it again, right after - so a collection or a
  // person added since never leaves a stale entry's notes on screen.
  const [lastCreated, setLastCreated] = useState(null);
  // The known records a refused studio, publisher or person Add named, as
  // { kind, matches }, linked above the form until dismissed or the next save.
  const [knownRecord, setKnownRecord] = useState(null);
  const setLastAdded = (name) => {
    setLastAddedName(name);
    setLastCreated(null);
  };

  // The duplicate warning every media type's save asks
  const { confirmNotDuplicate, duplicateModal } = useDuplicateWarning();

  // Forms
  const [af, setAf] = useState(defaultAnime());
  const [colf, setColf] = useState(defaultCollection());
  const [ff, setFf] = useState(defaultFranchise());
  const [sf, setSf] = useState(defaultSeries());
  const [amf, setAmf] = useState(defaultAnimeMovie());
  const [mf, setMf] = useState(defaultMovie());
  const [tvf, setTvf] = useState(defaultTvShow());
  const [cf, setCf] = useState(defaultCartoon());
  const [mgf, setMgf] = useState(defaultManga());
  const [nvf, setNvf] = useState(defaultBook());
  const [cmf, setCmf] = useState(defaultComic());
  const [gmf, setGmf] = useState(defaultGame());
  const [hcf, setHcf] = useState(defaultHComic());
  const [hgf, setHgf] = useState(defaultHGame());
  const [htf, setHtf] = useState(defaultHentai());
  // Quote is not a media entry, so like System Options it keeps its own
  // form state instead of going through the media form factories.
  const [qf, setQf] = useState(emptyQuote({ media_type: "", entry_id: null }));
  const uq = (patch) => setQf((prev) => ({ ...prev, ...patch }));
  const [memf, setMemf] = useState(
    emptyMeme({ owner_type: "", owner_id: null }),
  );
  const umeme = (patch) => setMemf((prev) => ({ ...prev, ...patch }));

  const [optCategory, setOptCategory] = useState("");
  const [optValues, setOptValues] = useState([""]);
  // Which media types the new values are offered in. Empty = everywhere.
  // Explicit because a save no longer derives it - see Ruling R27 and
  // components/forms/ScopePicker.jsx.
  const [optScopes, setOptScopes] = useState([]);
  // Which picker (watch / origin) new Platform values are offered in. Empty =
  // both. Explicit for the same reason as optScopes - see Ruling R27 and
  // components/forms/UsagePicker.jsx.
  const [optUsages, setOptUsages] = useState([]);
  // What external APIs call the new value. Only offered when a single value
  // is being added: the form creates N values at once and an alias belongs to
  // one value, not to the category. See components/forms/AliasPicker.jsx.
  const [optAliases, setOptAliases] = useState([]);

  // The Options tab has two sub-tabs (Options / Tags) sharing one "System
  // Options" nav entry. Person and Studio are top-level tabs under the Entity
  // group (see adminTabs.js), each with its own form state below.
  const [optionsSubTab, setOptionsSubTab] = useState("options");
  // The three entity forms start from their factories in config/formFactories.js
  // like every other tab, so the admin's /defaults overrides reach them through
  // the same freshForm() path.
  const [personForm, setPersonForm] = useState(defaultPerson());
  const [studioForm, setStudioForm] = useState(defaultStudio());
  const [publisherForm, setPublisherForm] = useState(defaultPublisher());
  const [characterForm, setCharacterForm] = useState(defaultCharacter());
  const upf = (k, v) => setPersonForm((p) => ({ ...p, [k]: v }));
  const usf = (k, v) => setStudioForm((p) => ({ ...p, [k]: v }));
  // `upf` is already the person updater on this page, so the publisher one is
  // named for its state and passed in as the tab's `upf` prop.
  const upubf = (k, v) => setPublisherForm((p) => ({ ...p, [k]: v }));
  const ucf = (k, v) => setCharacterForm((p) => ({ ...p, [k]: v }));

  // The Label field and the content-label picker, kept in step on every
  // type with that field (hooks/useLabelTagSync.js). A tab switch or a reset
  // after a create brings the labels to the open form's tags, so the picker
  // shows what this tab will save.
  const { editLabels, syncUpdater } = useLabelTagSync({
    mediaType: activeTab,
    forms: {
      anime: [af, setAf],
      "anime-movie": [amf, setAmf],
      movie: [mf, setMf],
      "tv-show": [tvf, setTvf],
      cartoon: [cf, setCf],
      manga: [mgf, setMgf],
      book: [nvf, setNvf],
      comic: [cmf, setCmf],
      game: [gmf, setGmf],
    },
    labels: contentLabels,
    setLabels: setContentLabels,
    onRefused: (message) => showToast("warning", message),
    reconcileOnChange: true,
  });

  const ua = syncUpdater("anime", (k, v) => setAf((p) => ({ ...p, [k]: v })));
  const ucol = (k, v) => setColf((p) => ({ ...p, [k]: v }));
  const uf = (k, v) => setFf((p) => ({ ...p, [k]: v }));
  const us = (k, v) => setSf((p) => ({ ...p, [k]: v }));
  const uam = syncUpdater("anime-movie", (k, v) =>
    setAmf((p) => ({ ...p, [k]: v })),
  );
  const umf = syncUpdater("movie", (k, v) =>
    setMf((p) => ({ ...p, [k]: v })),
  );
  const utf = syncUpdater("tv-show", (k, v) =>
    setTvf((p) => ({ ...p, [k]: v })),
  );
  const uc = syncUpdater("cartoon", (k, v) =>
    setCf((p) => ({ ...p, [k]: v })),
  );
  const umg = syncUpdater("manga", (k, v) =>
    setMgf((p) => ({ ...p, [k]: v })),
  );
  const unv = syncUpdater("book", (k, v) =>
    setNvf((p) => ({ ...p, [k]: v })),
  );
  const ucm = syncUpdater("comic", (k, v) =>
    setCmf((p) => ({ ...p, [k]: v })),
  );
  const ugm = syncUpdater("game", (k, v) =>
    setGmf((p) => ({ ...p, [k]: v })),
  );
  const uhc = (k, v) => setHcf((p) => ({ ...p, [k]: v }));
  const uhg = (k, v) => setHgf((p) => ({ ...p, [k]: v }));
  const uht = (k, v) => setHtf((p) => ({ ...p, [k]: v }));

  // A blank form for `type` with the admin's configured defaults applied.
  const freshForm = (type) => resolveDefaults(type, formDefaults);

  // Runs the single-entry Replace on a media entry just created - after the
  // one save that wrote its cover, credits, labels and cast, so the sources
  // see the whole media entry - and says how it went. The save stands whatever the Replace answers.
  // Answers the re-read row, or the created one when there is none.
  async function enrichCreated(mediaType, created) {
    const result = await enrichEntry(mediaType, created.system_id);
    window.scrollTo(0, 0);
    showEnrichToast(showToast, result, saveToast(mediaType, "added"));
    // New vocabulary values and people the save created join the pickers.
    fetchAllSources().then(setSources).catch(() => {});
    return result.entry ?? created;
  }

  // The active tab's own list goes out FIRST, before the twenty-odd source
  // requests, so it wins the browser's connection limit and is almost always
  // there by the time the page paints.
  useEffect(() => {
    ensure([...GROUP_LIST_TYPES, ...listsForTab(ADD_TAB_LISTS, activeTab)]);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Switching tabs fetches that tab's list if this is the first time it has
  // been opened, and nothing at all afterwards.
  useEffect(() => {
    ensure(listsForTab(ADD_TAB_LISTS, activeTab));
  }, [activeTab, ensure]);

  useEffect(() => {
    async function load() {
      // Form defaults and suggestion sources start together with the entry
      // lists above rather than after them: nothing here reads an entry list,
      // so sequencing the two only ever cost a round trip.
      const [fd, srcData] = await Promise.all([
        loadFormDefaults(queryClient),
        fetchAllSources().catch(() => ({
          options: [],
          studios: [],
          publishers: {},
          people: {},
        })),
      ]);
      setSources(srcData);
      // Seed every form from the configured defaults. Safe to do here rather
      // than in the useState initializers: the page renders a spinner until
      // sourcesLoading flips, so the first paint of the form already has these.
      // `fd` is the cached config formDefaults reads by then.
      setAf(resolveDefaults("anime", fd));
      setAmf(resolveDefaults("anime-movie", fd));
      setMf(resolveDefaults("movie", fd));
      setTvf(resolveDefaults("tv-show", fd));
      setCf(resolveDefaults("cartoon", fd));
      setMgf(resolveDefaults("manga", fd));
      setNvf(resolveDefaults("book", fd));
      setCmf(resolveDefaults("comic", fd));
      setGmf(resolveDefaults("game", fd));
      setHcf(resolveDefaults("h-comic", fd));
      setHgf(resolveDefaults("h-game", fd));
      setHtf(resolveDefaults("hentai", fd));
      setColf(resolveDefaults("collection", fd));
      setFf(resolveDefaults("franchise", fd));
      setSf(resolveDefaults("series", fd));
      setStudioForm(resolveDefaults("studio", fd));
      setPublisherForm(resolveDefaults("publisher", fd));
      setPersonForm(resolveDefaults("person", fd));
      setCharacterForm(resolveDefaults("character", fd));
      setSourcesLoading(false);
    }
    load();
  }, [queryClient]);

  // One auto-fill handler per tab. Which fields get copied comes from the
  // admin's /defaults configuration, falling back to the built-in field sets.
  // The copy is fill-only (fillOnlyAutofillPatch): a field the admin already
  // filled keeps its value. `merge` folds the patch into the form; a tab whose
  // fields depend on each other (h-comic's region and sources) passes its own.
  const applyEntryAutofill =
    (setter, type, merge = (p, patch) => ({ ...p, ...patch })) =>
    (item) => {
      const defaults = freshForm(type);
      const patch = buildAutofillPatch(
        item,
        type,
        autofillFields(type, formDefaults),
        { allFranchises, allSeries, allCollections, defaults },
      );
      let filled = 0;
      flushSync(() =>
        setter((p) => {
          const fill = fillOnlyAutofillPatch(p, patch, defaults);
          filled = Object.keys(fill).length;
          return filled ? merge(p, fill) : p;
        }),
      );
      showToast(
        "success",
        filled
          ? "Auto-filled the blank fields from the existing entry."
          : "Auto-fill: no blank field to fill.",
      );
    };
  const applyHComicEntryAutofill = applyEntryAutofill(
    setHcf,
    "h-comic",
    (p, patch) =>
      mergeHComicAutofill(p, patch, prefillPicks("h-comic", formDefaults)),
  );
  const applyHGameEntryAutofill = applyEntryAutofill(setHgf, "h-game");
  const applyHentaiEntryAutofill = applyEntryAutofill(setHtf, "hentai");

  const applyAnimeEntryAutofill = applyEntryAutofill(setAf, "anime");
  const applyAnimeMovieEntryAutofill = applyEntryAutofill(setAmf, "anime-movie");
  const applyMovieEntryAutofill = applyEntryAutofill(setMf, "movie");
  const applyTvShowEntryAutofill = applyEntryAutofill(setTvf, "tv-show");
  const applyCartoonEntryAutofill = applyEntryAutofill(setCf, "cartoon");
  const applyMangaEntryAutofill = applyEntryAutofill(setMgf, "manga");
  const applyBookEntryAutofill = applyEntryAutofill(setNvf, "book");
  const applyComicEntryAutofill = applyEntryAutofill(setCmf, "comic");
  const applyGameEntryAutofill = applyEntryAutofill(setGmf, "game");

  // The external search under each tab's auto-fill box (ExternalSearchBox).
  // A pick writes the id, the link and a name only where the form holds none,
  // and refuses a form already linked to another record of that source
  // (lib/externalPick.js). A name goes only into the column it actually is:
  //   - MAL's title is the romaji one, so anime, anime movie, manga, book and
  //     hentai get it in their Romaji column; h-comic has none, so its pick
  //     writes no name from it. Their pick then fetches the type's
  //     mal-prefill (makeMalPick) and fills every field still blank with what
  //     the save's MAL autofill would write - plus the English and Japanese
  //     titles, the synonyms as the alternative name, and the studio or
  //     author credits, which the autofill never puts on the form - so the
  //     admin sees MAL's values before saving.
  //   - Person and character get MAL's native name in name_jp, and MAL's
  //     `title` turned to western order ("Hanazawa, Kana" -> "Kana
  //     Hanazawa") in a blank name_en (makeEntityMalPick). A person's EN name
  //     is skipped, with a yellow toast, when the four names would then be
  //     another person's.
  //   - TMDB, Open Library, Comic Vine and IGDB titles are the English ones.
  //     An IGDB pick then asks for the CN and JP names IGDB holds and fills
  //     each where blank (makeIgdbPick).
  const applyAnimeMalPick = makeMalPick(setAf, showToast, {
    nameField: "anime_name_roman",
    prefillUrl: endpoints.anime.malPrefill,
    defaults: freshForm("anime"),
  });
  const applyAnimeMovieMalPick = makeMalPick(setAmf, showToast, {
    nameField: "anime_movie_name_roman",
    prefillUrl: endpoints.animeMovie.malPrefill,
    defaults: freshForm("anime-movie"),
  });
  const applyMangaMalPick = makeMalPick(setMgf, showToast, {
    nameField: "manga_name_roman",
    prefillUrl: endpoints.manga.malPrefill,
    defaults: freshForm("manga"),
  });
  const applyBookMalPick = makeMalPick(setNvf, showToast, {
    nameField: "book_name_roman",
    prefillUrl: endpoints.book.malPrefill,
    defaults: freshForm("book"),
  });
  const applyHentaiMalPick = makeMalPick(setHtf, showToast, {
    nameField: "hentai_name_roman",
    prefillUrl: endpoints.hentai.malPrefill,
    defaults: freshForm("hentai"),
  });
  const applyHComicMalPick = makeMalPick(setHcf, showToast, {
    prefillUrl: endpoints.hComic.malPrefill,
    defaults: freshForm("h-comic"),
  });
  const applyBookOpenLibraryPick = makeExternalPick(setNvf, showToast, {
    source: "Open Library",
    idField: "openlibrary_id",
    cast: toStringId,
    linkField: "openlibrary_link",
    nameField: "book_name_en",
  });
  // Person and character forms carry only mal_link; the server derives
  // mal_id from it on save.
  const applyPersonMalPick = makeEntityMalPick(setPersonForm, showToast, {
    takenBy: personNamesTaken,
  });
  const applyCharacterMalPick = makeEntityMalPick(setCharacterForm, showToast);
  // A person keeps only imdb_link; the server reads the nm id from it. The
  // English name is filled when blank, as MAL fills the Japanese one.
  const applyPersonImdbPick = makeTmdbPick(setPersonForm, showToast, {
    resolveUrl: endpoints.person.tmdbImdbId,
    idField: null,
    nameField: "name_en",
  });
  const applyMovieTmdbPick = makeTmdbPick(setMf, showToast, {
    resolveUrl: endpoints.movie.tmdbImdbId,
    nameField: "movie_name_en",
  });
  const applyTvShowTmdbPick = makeTmdbPick(setTvf, showToast, {
    resolveUrl: endpoints.tvShow.tmdbImdbId,
    nameField: "tv_name_en",
  });
  const applyCartoonTmdbPick = makeTmdbPick(setCf, showToast, {
    resolveUrl: endpoints.cartoon.tmdbImdbId,
    nameField: "cartoon_name_en",
  });
  // comicvine_id is written beside the link: the save path does not derive
  // it (only Fill does), and Fill runs on the id.
  const applyComicVinePick = makeExternalPick(setCmf, showToast, {
    source: "Comic Vine",
    idField: "comicvine_id",
    cast: toIntId,
    linkField: "comicvine_link",
    nameField: "comic_name_en",
  });
  // IGDB's public link carries a slug, so the id travels on its own. The
  // pick then asks for the CN and JP names IGDB holds (makeIgdbPick).
  const applyGameIgdbPick = makeIgdbPick(setGmf, showToast, {
    namesUrl: endpoints.game.igdbNames,
    nameField: "game_name_en",
    cnField: "game_name_cn",
    jpField: "game_name_jp",
  });
  const applyHGameIgdbPick = makeIgdbPick(setHgf, showToast, {
    namesUrl: endpoints.hGame.igdbNames,
    nameField: "h_game_name_en",
    cnField: "h_game_name_cn",
    jpField: "h_game_name_jp",
  });

  async function handleSubmit(e) {
    e.preventDefault();
    if (submitting) return;
    setKnownRecord(null);
    // At least one name and a franchise, every media type - the server
    // refuses the save without either, with the same words.
    const entryForm = {
      anime: af,
      "anime-movie": amf,
      movie: mf,
      "tv-show": tvf,
      cartoon: cf,
      manga: mgf,
      book: nvf,
      comic: cmf,
      game: gmf,
      "h-comic": hcf,
      "h-game": hgf,
      hentai: htf,
    }[activeTab];
    if (activeTab === "h-comic" && !hcf.region) {
      showToast("warning", "Choose a region first: JP or KR.");
      return;
    }
    if (entryForm && !entryHasName(entryForm, activeTab)) {
      showToast("warning", entryNameRefusal(activeTab));
      return;
    }
    if (entryForm && franchiseMissing(entryForm)) {
      showToast("warning", "Franchise is required.");
      return;
    }
    // Checked before the entry is saved: an identity row with no identity
    // would otherwise save as a second main row of its character.
    const castForm = {
      anime: af,
      "anime-movie": amf,
      manga: mgf,
      book: nvf,
      "h-comic": hcf,
      hentai: htf,
      game: gmf,
    }[activeTab];
    const castProblem = castForm && castIdentityProblem(castForm.cast);
    if (castProblem) {
      showToast("warning", castProblem);
      return;
    }
    // The exclusive source needs its platform among the Main Sources,
    // marked Available - the server refuses the save otherwise.
    const exclusiveForm = { anime: af, "anime-movie": amf }[activeTab];
    const exclusiveProblem =
      exclusiveForm && exclusiveSourceProblem(exclusiveForm);
    if (exclusiveProblem) {
      showToast("warning", exclusiveProblem);
      return;
    }
    // A count below 0, or progress above the total it displays - refused
    // by the server with the same words (lib/progressLimit.js).
    const countProblem = formCountProblem(activeTab, entryForm);
    if (countProblem) {
      showToast("warning", countProblem);
      return;
    }
    // A content label hides the new record from every access mode without
    // it - asked as Modify asks it.
    if (
      LABELLABLE_TABS.includes(activeTab) &&
      contentLabels.length > 0 &&
      !window.confirm(
        `Adding the content label ${contentLabels.join(", ")} hides ${GROUP_HIDES[activeTab] || "this entry"} from every access mode that does not carry it - possibly the one you are in now. Save anyway?`,
      )
    ) {
      return;
    }
    // New characters on the cast: Quick create or Fill in details, asked
    // once; Cancel stops the save, and nothing has been created.
    confirmedCast.current = undefined;
    if (castForm) {
      const cast = await confirmNewCast(castForm.cast || []);
      if (!cast) return;
      confirmedCast.current = cast;
    }
    setSubmitting(true);
    try {
      if (activeTab === "anime") await submitAnime();
      else if (activeTab === "collection") await submitCollection();
      else if (activeTab === "franchise") await submitFranchise();
      else if (activeTab === "series") await submitSeries();
      else if (activeTab === "anime-movie") await submitAnimeMovie();
      else if (activeTab === "movie") await submitMovie();
      else if (activeTab === "tv-show") await submitTvShow();
      else if (activeTab === "cartoon") await submitCartoon();
      else if (activeTab === "manga") await submitManga();
      else if (activeTab === "book") await submitBook();
      else if (activeTab === "comic") await submitComic();
      else if (activeTab === "game") await submitGame();
      else if (activeTab === "h-comic") await submitHComic();
      else if (activeTab === "h-game") await submitHGame();
      else if (activeTab === "hentai") await submitHentai();
      else if (activeTab === "quote") await submitQuote();
      else if (activeTab === "meme") await submitMeme();
      else if (activeTab === "options") await submitOptions();
      else if (activeTab === "studio") await submitStudio();
      else if (activeTab === "publisher") await submitPublisher();
      else if (activeTab === "person") await submitPerson();
      else if (activeTab === "character") await submitCharacter();
    } catch (e) {
      showToast("error", e?.message || "Request failed");
    } finally {
      setSubmitting(false);
    }
  }

  async function submitAnime() {

    if (!(await confirmNotDuplicate("anime", af))) return;

    // Create the franchise and series the form names but that do not exist
    let franchiseId = af.franchise_id;
    let seriesId = af.series_id;
    const groups = await createMissingGroups({
      franchiseId,
      seriesId,
      update: ua,
      franchise: !franchiseId
        ? { names: entryGroupNames(af, "anime"), type: "Anime" }
        : null,
      series: !seriesId && af.series_text.trim()
        ? { names: entryGroupNames(af, "anime"), text: af.series_text }
        : null,
    });
    if (!groups) return;
    ({ franchiseId, seriesId } = groups);

    // Create anime entry
    const payload = buildAnimePayload(af, { franchiseId, seriesId });
    const res = await fetch("/api/anime/", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(entryBody("anime", payload, af, af.pending_image_id)),
      credentials: "include",
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      showToast(
        "error",
        errorMessage(err, "Failed to create entry"),
      );
      return;
    }
    const created = await res.json();

    const entry = await enrichCreated("anime", created);
    setLastAdded(getDisplayName(created, "anime") || "New Entry");
    setAf(freshForm("anime"));
    setLastCreated({ ownerType: "anime", entry });
    setNeedsWork(EMPTY_NEEDS_WORK);
    setContentLabels([]);
    setAllAnime((prev) => [...prev, entry]);
  }

  // A collection's, franchise's or series' Add: one POST carrying the group,
  // the editor's rating and expectation, the 待補充 mark and the content
  // labels (last) - lib/entrySave.js. Answers the created row, or null when
  // the save was refused (a toast says why).
  async function postGroup(kind, payload, form, franchiseType) {
    const res = await fetch(endpoints.resource(kind).create(), {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(
        groupSaveBody(kind, payload, {
          ...ratingSaveExtra(kind, form, null, ownData),
          needsWork: needsWork.flagged ? needsWork : undefined,
          contentLabels,
          franchiseType,
        }),
      ),
      credentials: "include",
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      showToast("error", errorMessage(err, `Failed to create ${kind}`));
      return null;
    }
    const created = await res.json();
    window.scrollTo(0, 0);
    showToast("success", saveToast(kind, "added"));
    setLastAdded(getDisplayName(created, kind));
    setNeedsWork(EMPTY_NEEDS_WORK);
    setContentLabels([]);
    invalidateRatingReads(queryClient, kind);
    return created;
  }

  async function submitCollection() {
    if (!hasAnyName(entryGroupNames(colf, "collection"))) {
      showToast("warning", "At least one Collection Name must be provided.");
      return;
    }
    if (!(await confirmNotDuplicate("collection", colf))) return;
    const created = await postGroup(
      "collection",
      {
        collection_name_en: colf.collection_name_en || null,
        collection_name_cn: colf.collection_name_cn || null,
        collection_name_roman: colf.collection_name_roman || null,
        collection_name_jp: colf.collection_name_jp || null,
        collection_name_alt: colf.collection_name_alt || null,
      },
      colf,
    );
    if (!created) return;
    setColf(freshForm("collection"));
    setAllCollections((prev) => [...prev, created]);
  }

  async function submitFranchise() {
    if (!hasAnyName(entryGroupNames(ff, "franchise"))) {
      showToast("warning", "At least one Franchise Name must be provided.");
      return;
    }
    if (!(await confirmNotDuplicate("franchise", ff))) return;
    // A collection typed, not picked, is a new one: asked about first (its
    // dialog prefilled from the franchise's names), and Cancel stops the save.
    const groups = await createMissingGroups({
      update: uf,
      collection:
        !ff.collection_id && (ff.collection_text || "").trim()
          ? { names: entryGroupNames(ff, "franchise"), text: ff.collection_text }
          : null,
    });
    if (!groups) return;
    const created = await postGroup(
      "franchise",
      {
        franchise_name_en: ff.franchise_name_en || null,
        franchise_name_cn: ff.franchise_name_cn || null,
        franchise_name_roman: ff.franchise_name_roman || null,
        franchise_name_jp: ff.franchise_name_jp || null,
        franchise_name_alt: ff.franchise_name_alt || null,
        franchise_type: ff.franchise_type || null,
        collection_id: groups.collectionId || ff.collection_id || null,
      },
      ff,
      ff.franchise_type,
    );
    if (!created) return;
    setFf(freshForm("franchise"));
    setAllFranchises((prev) => [...prev, created]);
  }

  async function submitSeries() {
    if (!hasAnyName(entryGroupNames(sf, "series"))) {
      showToast("warning", "At least one Series Name must be provided.");
      return;
    }
    // The parent franchise: picked, or typed = a new one (its dialog
    // prefilled from the series' names); blank is refused.
    if (!sf.franchise_id && !(sf.franchise_text || "").trim()) {
      showToast("warning", "Franchise is required.");
      return;
    }
    if (!(await confirmNotDuplicate("series", sf))) return;
    const groups = await createMissingGroups({
      franchiseId: sf.franchise_id,
      update: us,
      franchise: !sf.franchise_id
        ? { names: entryGroupNames(sf, "series"), types: [], text: sf.franchise_text }
        : null,
    });
    if (!groups) return;
    const created = await postGroup(
      "series",
      {
        franchise_id: groups.franchiseId,
        series_name_en: sf.series_name_en || null,
        series_name_cn: sf.series_name_cn || null,
        series_name_roman: sf.series_name_roman || null,
        series_name_jp: sf.series_name_jp || null,
        series_name_alt: sf.series_name_alt || null,
      },
      sf,
    );
    if (!created) return;
    setSf(freshForm("series"));
    setAllSeries((prev) => [...prev, created]);
  }

  async function submitQuote() {
    if (!qf.media_type || !qf.entry_id) {
      showToast("warning", "A media entry must be selected.");
      return;
    }
    if (!qf.text?.trim() && !qf.image_file?.trim()) {
      showToast("warning", "A quote needs text or an image.");
      return;
    }
    try {
      const created = await fetchJson(endpoints.quotes.create(), {
        method: "POST",
        ...jsonBody(
          toQuotePayload(qf, {
            media_type: qf.media_type,
            entry_id: qf.entry_id,
          }),
        ),
      });
      // The quote had no id yet when the image was picked, so ImagePicker
      // could not attach it there - do it now that the row exists.
      if (qf.pending_image_id) {
        try {
          await attachUploadedImage(
            qf.pending_image_id,
            "quote",
            created.system_id,
            "quote",
          );
        } catch (err) {
          showToast(
            "error",
            err.message || "Quote saved, but attaching the image failed.",
          );
        }
      }
      showToast("success", "Quote appended.");
      setLastAdded(qf.text?.trim() || qf.image_file);
      // Keep the entry selected: quotes are usually added several at a time.
      setQf(emptyQuote({ media_type: qf.media_type, entry_id: qf.entry_id }));
    } catch (err) {
      showToast("error", err.message || "Failed to append quote.");
    }
  }

  async function submitMeme() {
    if (!memf.owner_type || !memf.owner_id) {
      showToast("warning", "An owner must be selected.");
      return;
    }
    if (!memf.text?.trim() && !memf.image_file?.trim()) {
      showToast("warning", "A meme needs text or an image.");
      return;
    }
    try {
      const created = await fetchJson(endpoints.memes.create(), {
        method: "POST",
        ...jsonBody(
          toMemePayload(memf, {
            owner_type: memf.owner_type,
            owner_id: memf.owner_id,
          }),
        ),
      });
      // The meme had no id yet when the image was picked, so ImagePicker
      // could not attach it there - do it now that the row exists.
      if (memf.pending_image_id) {
        try {
          await attachUploadedImage(
            memf.pending_image_id,
            "meme",
            created.system_id,
            "cover",
          );
        } catch (err) {
          showToast(
            "error",
            err.message || "Meme saved, but attaching the image failed.",
          );
        }
      }
      showToast("success", "Meme appended.");
      setLastAdded(memf.text?.trim() || memf.image_file);
      // Keep the entry selected: memes are usually added several at a time.
      setMemf(
        emptyMeme({ owner_type: memf.owner_type, owner_id: memf.owner_id }),
      );
    } catch (err) {
      showToast("error", err.message || "Failed to append meme.");
    }
  }

  async function submitOptions() {
    if (!optCategory.trim()) {
      showToast("warning", "Category is required.");
      return;
    }
    const vals = optValues.filter((v) => v.trim());
    if (vals.length === 0) {
      showToast("warning", "At least one option value is required.");
      return;
    }

    const results = await Promise.allSettled(
      vals.map((val) =>
        fetch(endpoints.options.create(), {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            category: optCategory.trim(),
            value: val.trim(),
            scopes: optScopes,
            // Same as aliases below: switching off Platform hides the picker
            // but keeps what was picked in state, and sending it would 422.
            usages: categoryHasUsages(optCategory.trim()) ? optUsages : [],
            // vals.length > 1 disables the picker, so this is empty in the
            // bulk case rather than copied onto every value. The category
            // check matters too: switching the category hides the picker but
            // leaves what was typed in state, and sending it would 422.
            aliases:
              vals.length === 1 && categoryHasAliases(optCategory.trim())
                ? cleanAliases(optAliases)
                : [],
          }),
          credentials: "include",
        }),
      ),
    );
    const succeeded = results.filter(
      (r) => r.status === "fulfilled" && r.value.ok,
    ).length;
    const failed = vals.length - succeeded;
    if (succeeded > 0) {
      showToast("success", `Successfully appended ${succeeded} option(s).`);
      setLastAdded(`${succeeded} option(s) in "${optCategory}"`);
      if (failed === 0) {
        setOptCategory("");
        setOptValues([""]);
        setOptScopes([]);
        setOptUsages([]);
        setOptAliases([]);
      }
      setSources(await fetchAllSources());
    }
    if (failed > 0 && vals.length === 1) {
      // One value is the only case that sends aliases, and a refusal names
      // its reason (two spellings of one alias, a duplicate value).
      const res = results[0].status === "fulfilled" ? results[0].value : null;
      const data = res ? await res.json().catch(() => null) : null;
      showToast("error", errorMessage(data, "1 option(s) failed to save."));
    } else if (failed > 0) {
      showToast("warning", `${failed} option(s) failed to save.`);
    }
  }

  // A studio, publisher or person Add naming a record already known is
  // refused (422); the page then links to that record, found through its
  // name-matches, beside the server's words.
  async function refusedKnownName(kind, form, res) {
    const err = await res.json().catch(() => ({}));
    showToast("error", errorMessage(err, `Failed to create ${kind}`));
    if (res.status !== 422) return;
    try {
      const matches = await fetchJson(endpoints[kind].nameMatches(), {
        method: "POST",
        ...jsonBody({ names: formNames(kind, form), exclude_id: null }),
      });
      if (matches?.length) setKnownRecord({ kind, matches });
    } catch {
      // The toast already said why; the link is a convenience.
    }
  }

  async function submitPerson() {
    const hasName = PERSON_NAME_FIELDS.some(
      ({ field }) => personForm[field]?.trim(),
    );
    if (!hasName) {
      showToast("warning", "A person needs at least one name.");
      return;
    }
    const res = await fetch(endpoints.person.create(), {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(
        entitySaveBody({
        name_en: personForm.name_en.trim() || null,
        name_cn: personForm.name_cn.trim() || null,
        name_jp: personForm.name_jp.trim() || null,
        name_alt: personForm.name_alt.trim() || null,
        display_name_field: personForm.display_name_field || null,
        gender: personForm.gender || null,
        photo_file: personForm.photo_file || null,
        photo_focus: personForm.photo_focus || null,
        mal_link: personForm.mal_link?.trim() || null,
        anilist_link: personForm.anilist_link?.trim() || null,
        imdb_link: personForm.imdb_link?.trim() || null,
        twitter_link: personForm.twitter_link?.trim() || null,
        ig_link: personForm.ig_link?.trim() || null,
        pixiv_link: personForm.pixiv_link?.trim() || null,
        content_rating: personForm.content_rating || CONTENT_RATING_NORMAL,
        roles: personForm.roles,
        studio_ids: (personForm.affiliations || []).map((s) => s.system_id),
        }, {
          ...ratingSaveExtra("person", personForm, null, ownData),
          imageId: personForm.pending_image_id,
        }),
      ),
      credentials: "include",
    });
    if (res.ok) {
      const created = await res.json();
      // The save fetches nothing; Autofill runs after it, on the record the
      // POST answered with, when that record has a source link.
      const filled = await autofillAfterAdd("person", created);
      // Back to the top, where the toast shows, as after a media entry.
      window.scrollTo(0, 0);
      showEntityAddToast(showToast, "Person", filled);
      setLastAdded((filled?.entity ?? created).display_name);
      setPersonForm(freshForm("person"));
      setSources(await fetchAllSources());
    } else {
      await refusedKnownName("person", personForm, res);
    }
  }

  // POST /api/character always creates a new row, unlike POST /api/person,
  // which refuses a known name: character names legitimately recur across
  // unrelated works.
  async function submitCharacter() {
    const hasName = CHARACTER_NAME_FIELDS.some(
      ({ field }) => characterForm[field]?.trim(),
    );
    if (!hasName) {
      showToast("warning", "A character needs at least one name.");
      return;
    }
    const res = await fetch(endpoints.character.create(), {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(
        entitySaveBody({
        name_en: characterForm.name_en.trim() || null,
        name_cn: characterForm.name_cn.trim() || null,
        name_jp: characterForm.name_jp.trim() || null,
        name_alt: characterForm.name_alt.trim() || null,
        display_name_field: characterForm.display_name_field || null,
        role: characterForm.role || null,
        gender: characterForm.gender || null,
        photo_file: characterForm.photo_file || null,
        photo_focus: characterForm.photo_focus || null,
        mal_link: characterForm.mal_link?.trim() || null,
        anilist_link: characterForm.anilist_link?.trim() || null,
        ...firstsPayload(characterForm),
        // The server creates an unknown value inside this save; the refetch
        // below makes it selectable.
        ...characterTagsPayload(characterForm),
        }, {
          ...ratingSaveExtra("character", characterForm, null, ownData),
          imageId: characterForm.pending_image_id,
        }),
      ),
      credentials: "include",
    });
    if (res.ok) {
      const created = await res.json();
      // The save fetches nothing; Autofill runs after it, on the record the
      // POST answered with, when that record has a source link.
      const filled = await autofillAfterAdd("character", created);
      // Back to the top, where the toast shows, as after a media entry.
      window.scrollTo(0, 0);
      showEntityAddToast(showToast, "Character", filled);
      setLastAdded((filled?.entity ?? created).display_name);
      setCharacterForm(freshForm("character"));
      setSources(await fetchAllSources());
    } else {
      const err = await res.json().catch(() => ({}));
      showToast("error", errorMessage(err, "Failed to create character"));
    }
  }

  async function submitStudio() {
    const hasName = STUDIO_NAME_FIELDS.some(
      ({ field }) => studioForm[field]?.trim(),
    );
    if (!hasName) {
      showToast("warning", "A studio needs at least one name.");
      return;
    }
    const res = await fetch(endpoints.studio.create(), {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(
        entitySaveBody({
        name_en: studioForm.name_en.trim() || null,
        name_cn: studioForm.name_cn.trim() || null,
        name_jp: studioForm.name_jp.trim() || null,
        name_alt: studioForm.name_alt.trim() || null,
        display_name_field: studioForm.display_name_field || null,
        logo_file: studioForm.logo_file || null,
        logo_focus: studioForm.logo_focus || null,
        countries: countriesPayload(studioForm.countries),
        website_url: studioForm.website_url || null,
        founded_date: studioForm.founded_date || null,
        defunct_date: studioForm.defunct_date || null,
        mal_id: studioForm.mal_id ? parseInt(studioForm.mal_id, 10) : null,
        mal_link: studioForm.mal_link || null,
        anilist_link: studioForm.anilist_link?.trim() || null,
        igdb_link: studioForm.igdb_link?.trim() || null,
        content_rating: studioForm.content_rating || CONTENT_RATING_NORMAL,
        }, {
          ...ratingSaveExtra("studio", studioForm, null, ownData),
          imageId: studioForm.pending_image_id,
        }),
      ),
      credentials: "include",
    });
    if (res.ok) {
      const created = await res.json();
      // The save fetches nothing; Autofill runs after it, on the record the
      // POST answered with, when that record has a source link.
      const filled = await autofillAfterAdd("studio", created);
      // Back to the top, where the toast shows, as after a media entry.
      window.scrollTo(0, 0);
      showEntityAddToast(showToast, "Studio", filled);
      setLastAdded((filled?.entity ?? created).display_name);
      setStudioForm(freshForm("studio"));
      setSources(await fetchAllSources());
    } else {
      await refusedKnownName("studio", studioForm, res);
    }
  }

  // Mirrors submitStudio() minus the two MAL columns - a publisher has no
  // MAL record to carry; IGDB is its one source.
  async function submitPublisher() {
    const hasName = STUDIO_NAME_FIELDS.some(
      ({ field }) => publisherForm[field]?.trim(),
    );
    if (!hasName) {
      showToast("warning", "A publisher needs at least one name.");
      return;
    }
    const res = await fetch(endpoints.publisher.create(), {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(
        entitySaveBody({
        name_en: publisherForm.name_en.trim() || null,
        name_cn: publisherForm.name_cn.trim() || null,
        name_jp: publisherForm.name_jp.trim() || null,
        name_alt: publisherForm.name_alt.trim() || null,
        display_name_field: publisherForm.display_name_field || null,
        logo_file: publisherForm.logo_file || null,
        logo_focus: publisherForm.logo_focus || null,
        country: publisherForm.country || null,
        website_url: publisherForm.website_url || null,
        founded_date: publisherForm.founded_date || null,
        defunct_date: publisherForm.defunct_date || null,
        igdb_link: publisherForm.igdb_link?.trim() || null,
        // Which media types offer this publisher.
        scopes: publisherForm.scopes || [],
        content_rating: publisherForm.content_rating || CONTENT_RATING_NORMAL,
        }, {
          ...ratingSaveExtra("publisher", publisherForm, null, ownData),
          imageId: publisherForm.pending_image_id,
        }),
      ),
      credentials: "include",
    });
    if (res.ok) {
      const created = await res.json();
      // As for a studio: Autofill after the save, when there is an IGDB link.
      const filled = await autofillAfterAdd("publisher", created);
      // Back to the top, where the toast shows, as after a media entry.
      window.scrollTo(0, 0);
      showEntityAddToast(showToast, "Publisher", filled);
      setLastAdded((filled?.entity ?? created).display_name);
      setPublisherForm(freshForm("publisher"));
      setSources(await fetchAllSources());
    } else {
      await refusedKnownName("publisher", publisherForm, res);
    }
  }

  async function submitAnimeMovie() {

    if (!(await confirmNotDuplicate("anime-movie", amf))) return;

    let franchiseId = amf.franchise_id;
    const groups = await createMissingGroups({
      franchiseId,
      update: uam,
      franchise: !franchiseId
        ? { names: entryGroupNames(amf, "anime_movie"), type: "Anime Movie" }
        : null,
    });
    if (!groups) return;
    franchiseId = groups.franchiseId;

    const res = await fetch("/api/anime-movie/", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(entryBody("anime-movie", buildAnimeMoviePayload(amf, { franchiseId }), amf, amf.pending_image_id)),
      credentials: "include",
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      showToast(
        "error",
        errorMessage(err, "Failed to create entry"),
      );
      return;
    }
    const created = await res.json();

    const entry = await enrichCreated("anime-movie", created);
    setLastAdded(
      getDisplayName(created, "anime-movie") || "New Anime Movie",
    );
    setAmf(freshForm("anime-movie"));
    setLastCreated({ ownerType: "anime-movie", entry });
    setNeedsWork(EMPTY_NEEDS_WORK);
    setContentLabels([]);
    setAllAnimeMovies((prev) => [...prev, entry]);
  }

  async function submitMovie() {

    if (!(await confirmNotDuplicate("movie", mf))) return;

    let franchiseId = mf.franchise_id;
    let seriesId = mf.series_id;
    const groups = await createMissingGroups({
      franchiseId,
      seriesId,
      update: umf,
      franchise: !franchiseId && mf.franchise_text.trim()
        ? { names: entryGroupNames(mf, "movie"), type: "Movie" }
        : null,
      series: !seriesId && mf.series_text.trim()
        ? { names: entryGroupNames(mf, "movie"), text: mf.series_text }
        : null,
    });
    if (!groups) return;
    ({ franchiseId, seriesId } = groups);

    const payload = {
      ...movieFieldsPayload(mf, {
        defaultStatus: freshForm("movie").watching_status,
      }),
      franchise_id: franchiseId || null,
      series_id: seriesId || null,
    };

    const res = await fetch("/api/movies/", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(entryBody("movie", payload, mf, mf.pending_image_id)),
      credentials: "include",
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      showToast(
        "error",
        errorMessage(err, "Failed to create entry"),
      );
      return;
    }
    const created = await res.json();
    const entry = await enrichCreated("movie", created);
    setLastAdded(getDisplayName(created, "movie") || "New Movie");
    setMf(freshForm("movie"));
    setLastCreated({ ownerType: "movie", entry });
    setNeedsWork(EMPTY_NEEDS_WORK);
    setContentLabels([]);
    setAllMovies((prev) => [...prev, entry]);
  }

  async function submitTvShow() {

    if (!(await confirmNotDuplicate("tv-show", tvf))) return;

    let franchiseId = tvf.franchise_id;
    let seriesId = tvf.series_id;
    const groups = await createMissingGroups({
      franchiseId,
      seriesId,
      update: utf,
      franchise: !franchiseId && tvf.franchise_text.trim()
        ? { names: entryGroupNames(tvf, "tv"), type: "TV" }
        : null,
      series: !seriesId && tvf.series_text.trim()
        ? { names: entryGroupNames(tvf, "tv"), text: tvf.series_text }
        : null,
    });
    if (!groups) return;
    ({ franchiseId, seriesId } = groups);

    const payload = {
      ...tvShowFieldsPayload(tvf, {
        defaultStatus: freshForm("tv-show").watching_status,
      }),
      franchise_id: franchiseId || null,
      series_id: seriesId || null,
    };

    const res = await fetch("/api/tv-shows/", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(entryBody("tv-show", payload, tvf, tvf.pending_image_id)),
      credentials: "include",
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      showToast(
        "error",
        errorMessage(err, "Failed to create entry"),
      );
      return;
    }
    const created = await res.json();
    const entry = await enrichCreated("tv-show", created);
    setLastAdded(getDisplayName(created, "tv-show") || "New TV Show");
    setTvf(freshForm("tv-show"));
    setLastCreated({ ownerType: "tv-show", entry });
    setNeedsWork(EMPTY_NEEDS_WORK);
    setContentLabels([]);
    setAllTvShows((prev) => [...prev, entry]);
  }

  async function submitCartoon() {

    if (!(await confirmNotDuplicate("cartoon", cf))) return;

    let franchiseId = cf.franchise_id;
    let seriesId = cf.series_id;
    const groups = await createMissingGroups({
      franchiseId,
      seriesId,
      update: uc,
      franchise: !franchiseId && cf.franchise_text.trim()
        ? { names: entryGroupNames(cf, "cartoon"), type: "Cartoon" }
        : null,
      series: !seriesId && cf.series_text.trim()
        ? { names: entryGroupNames(cf, "cartoon"), text: cf.series_text }
        : null,
    });
    if (!groups) return;
    ({ franchiseId, seriesId } = groups);

    const payload = {
      ...cartoonFieldsPayload(cf, {
        defaultStatus: freshForm("cartoon").watching_status,
      }),
      franchise_id: franchiseId || null,
      series_id: seriesId || null,
    };

    const res = await fetch("/api/cartoon/", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(entryBody("cartoon", payload, cf, cf.pending_image_id)),
      credentials: "include",
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      showToast(
        "error",
        errorMessage(err, "Failed to create entry"),
      );
      return;
    }
    const created = await res.json();
    const entry = await enrichCreated("cartoon", created);
    setLastAdded(
      getDisplayName(created, "cartoon") || "New Cartoon",
    );
    setCf(freshForm("cartoon"));
    setLastCreated({ ownerType: "cartoon", entry });
    setNeedsWork(EMPTY_NEEDS_WORK);
    setContentLabels([]);
    setAllCartoons((prev) => [...prev, entry]);
  }

  async function submitManga() {

    if (!(await confirmNotDuplicate("manga", mgf))) return;

    let franchiseId = mgf.franchise_id;
    let seriesId = mgf.series_id;
    const groups = await createMissingGroups({
      franchiseId,
      seriesId,
      update: umg,
      franchise: !franchiseId && mgf.franchise_text.trim()
        ? { names: entryGroupNames(mgf, "manga"), type: "Manga" }
        : null,
      series: !seriesId && mgf.series_text.trim()
        ? { names: entryGroupNames(mgf, "manga"), text: mgf.series_text }
        : null,
    });
    if (!groups) return;
    ({ franchiseId, seriesId } = groups);

    const payload = {
      ...mangaFieldsPayload(mgf, {
        defaultStatus: freshForm("manga").reading_status,
      }),
      franchise_id: franchiseId || null,
      series_id: seriesId || null,
    };

    const res = await fetch("/api/manga/", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(entryBody("manga", payload, mgf, mgf.pending_image_id)),
      credentials: "include",
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      showToast(
        "error",
        errorMessage(err, "Failed to create entry"),
      );
      return;
    }
    const created = await res.json();
    const entry = await enrichCreated("manga", created);
    setLastAdded(getDisplayName(created, "manga") || "New Manga");
    setMgf(freshForm("manga"));
    setLastCreated({ ownerType: "manga", entry });
    setNeedsWork(EMPTY_NEEDS_WORK);
    setContentLabels([]);
    setAllMangas((prev) => [...prev, entry]);
  }

  async function submitBook() {

    if (!(await confirmNotDuplicate("book", nvf))) return;

    let franchiseId = nvf.franchise_id;
    let seriesId = nvf.series_id;
    const groups = await createMissingGroups({
      franchiseId,
      seriesId,
      update: unv,
      franchise: !franchiseId && nvf.franchise_text.trim()
        ? { names: entryGroupNames(nvf, "book"), type: "Book" }
        : null,
      series: !seriesId && nvf.series_text.trim()
        ? { names: entryGroupNames(nvf, "book"), text: nvf.series_text }
        : null,
    });
    if (!groups) return;
    ({ franchiseId, seriesId } = groups);

    const payload = {
      ...bookFieldsPayload(nvf, {
        defaultStatus: freshForm("book").reading_status,
      }),
      franchise_id: franchiseId || null,
      series_id: seriesId || null,
    };

    const res = await fetch("/api/book/", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(entryBody("book", payload, nvf, nvf.pending_image_id)),
      credentials: "include",
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      showToast(
        "error",
        errorMessage(err, "Failed to create entry"),
      );
      return;
    }
    const created = await res.json();
    const entry = await enrichCreated("book", created);
    setLastAdded(getDisplayName(created, "book") || "New Book");
    setNvf(freshForm("book"));
    setLastCreated({ ownerType: "book", entry });
    setNeedsWork(EMPTY_NEEDS_WORK);
    setContentLabels([]);
    setAllBooks((prev) => [...prev, entry]);
  }

  async function submitComic() {

    if (!(await confirmNotDuplicate("comic", cmf))) return;

    let franchiseId = cmf.franchise_id;
    let seriesId = cmf.series_id;
    const groups = await createMissingGroups({
      franchiseId,
      seriesId,
      update: ucm,
      franchise: !franchiseId && cmf.franchise_text.trim()
        ? { names: entryGroupNames(cmf, "comic"), type: "Comic" }
        : null,
      series: !seriesId && cmf.series_text.trim()
        ? { names: entryGroupNames(cmf, "comic"), text: cmf.series_text }
        : null,
    });
    if (!groups) return;
    ({ franchiseId, seriesId } = groups);

    const payload = {
      ...comicFieldsPayload(cmf, {
        defaultStatus: freshForm("comic").reading_status,
      }),
      franchise_id: franchiseId || null,
      series_id: seriesId || null,
    };

    const res = await fetch("/api/comic/", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(entryBody("comic", payload, cmf, cmf.pending_image_id)),
      credentials: "include",
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      showToast(
        "error",
        errorMessage(err, "Failed to create entry"),
      );
      return;
    }
    const created = await res.json();
    const entry = await enrichCreated("comic", created);
    setLastAdded(getDisplayName(created, "comic") || "New Comic");
    setCmf(freshForm("comic"));
    setLastCreated({ ownerType: "comic", entry });
    setNeedsWork(EMPTY_NEEDS_WORK);
    setContentLabels([]);
    setAllComics((prev) => [...prev, entry]);
  }

  async function submitGame() {

    if (!(await confirmNotDuplicate("game", gmf))) return;

    let franchiseId = gmf.franchise_id;
    let seriesId = gmf.series_id;
    const groups = await createMissingGroups({
      franchiseId,
      seriesId,
      update: ugm,
      franchise: !franchiseId && gmf.franchise_text.trim()
        ? { names: entryGroupNames(gmf, "game"), type: "Game" }
        : null,
      series: !seriesId && gmf.series_text.trim()
        ? { names: entryGroupNames(gmf, "game"), text: gmf.series_text }
        : null,
    });
    if (!groups) return;
    ({ franchiseId, seriesId } = groups);

    const payload = {
      ...gameFieldsPayload(gmf),
      franchise_id: franchiseId || null,
      series_id: seriesId || null,
      playing_status: gmf.playing_status || freshForm("game").playing_status,
    };

    const res = await fetch("/api/game/", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(entryBody("game", payload, gmf, gmf.pending_image_id)),
      credentials: "include",
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      showToast(
        "error",
        errorMessage(err, "Failed to create entry"),
      );
      return;
    }
    const created = await res.json();
    const entry = await enrichCreated("game", created);
    setLastAdded(getDisplayName(created, "game") || "New Game");
    setGmf(freshForm("game"));
    setLastCreated({ ownerType: "game", entry });
    setNeedsWork(EMPTY_NEEDS_WORK);
    setContentLabels([]);
    setAllGames((prev) => [...prev, entry]);
  }

  async function submitHComic() {

    // An h-comic sits only in a franchise of the restricted family (the
    // server refuses any other), so a new one is created with the H-Comic
    // type - and with the h-comic label, which the server attaches on create.
    if (!(await confirmNotDuplicate("h-comic", hcf))) return;

    let franchiseId = hcf.franchise_id;
    let seriesId = hcf.series_id;
    const groups = await createMissingGroups({
      franchiseId,
      seriesId,
      update: uhc,
      franchise: !franchiseId && hcf.franchise_text.trim()
        ? { names: entryGroupNames(hcf, "h_comic"), type: H_COMIC_FRANCHISE_TYPE }
        : null,
      series: !seriesId && hcf.series_text.trim()
        ? { names: entryGroupNames(hcf, "h_comic"), text: hcf.series_text }
        : null,
    });
    if (!groups) return;
    ({ franchiseId, seriesId } = groups);

    // What the region does not use is blanked before anything is sent: the
    // server clears those columns anyway, and the KR-only author and official
    // source are this form's to clear (lib/hComicRegion.js).
    const form = clearedForRegion(hcf);

    const payload = {
      ...hComicFieldsPayload(form),
      franchise_id: franchiseId || null,
      series_id: seriesId || null,
    };

    const res = await fetch(endpoints.resource("h-comic").create(), {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(entryBody("h-comic", payload, form, hcf.pending_image_id)),
      credentials: "include",
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      showToast(
        "error",
        errorMessage(err, "Failed to create entry"),
      );
      return;
    }
    const created = await res.json();
    const entry = await enrichCreated("h-comic", created);
    setLastAdded(getDisplayName(created, "h-comic"));
    setHcf(freshForm("h-comic"));
    setLastCreated({ ownerType: "h-comic", entry });
    setNeedsWork(EMPTY_NEEDS_WORK);
    setContentLabels([]);
    setAllHComics((prev) => [...prev, entry]);
  }

  async function submitHGame() {

    // An h-game sits only in a franchise of the restricted family (the
    // server refuses any other), so a new one is created with the H-Game
    // type - and with the h-game label, which the server attaches on create.
    if (!(await confirmNotDuplicate("h-game", hgf))) return;

    let franchiseId = hgf.franchise_id;
    let seriesId = hgf.series_id;
    const groups = await createMissingGroups({
      franchiseId,
      seriesId,
      update: uhg,
      franchise: !franchiseId && hgf.franchise_text.trim()
        ? { names: entryGroupNames(hgf, "h_game"), type: H_GAME_FRANCHISE_TYPE }
        : null,
      series: !seriesId && hgf.series_text.trim()
        ? { names: entryGroupNames(hgf, "h_game"), text: hgf.series_text }
        : null,
    });
    if (!groups) return;
    ({ franchiseId, seriesId } = groups);

    const payload = {
      ...hGameFieldsPayload(hgf),
      franchise_id: franchiseId || null,
      series_id: seriesId || null,
    };

    const res = await fetch(endpoints.resource("h-game").create(), {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(entryBody("h-game", payload, hgf, hgf.pending_image_id)),
      credentials: "include",
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      showToast(
        "error",
        errorMessage(err, "Failed to create entry"),
      );
      return;
    }
    const created = await res.json();
    const entry = await enrichCreated("h-game", created);
    setLastAdded(getDisplayName(created, "h-game"));
    setHgf(freshForm("h-game"));
    setLastCreated({ ownerType: "h-game", entry });
    setNeedsWork(EMPTY_NEEDS_WORK);
    setContentLabels([]);
    setAllHGames((prev) => [...prev, entry]);
  }

  async function submitHentai() {

    // A hentai sits only in a franchise of the restricted family (the server
    // refuses any other), so a new one is created with the Hentai type - and
    // with the hentai label, which the server attaches on create.
    if (!(await confirmNotDuplicate("hentai", htf))) return;

    let franchiseId = htf.franchise_id;
    let seriesId = htf.series_id;
    const groups = await createMissingGroups({
      franchiseId,
      seriesId,
      update: uht,
      franchise: !franchiseId && htf.franchise_text.trim()
        ? { names: entryGroupNames(htf, "hentai"), type: HENTAI_FRANCHISE_TYPE }
        : null,
      series: !seriesId && htf.series_text.trim()
        ? { names: entryGroupNames(htf, "hentai"), text: htf.series_text }
        : null,
    });
    if (!groups) return;
    ({ franchiseId, seriesId } = groups);

    const payload = {
      ...hentaiFieldsPayload(htf),
      franchise_id: franchiseId || null,
      series_id: seriesId || null,
    };

    const res = await fetch(endpoints.resource("hentai").create(), {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(entryBody("hentai", payload, htf, htf.pending_image_id)),
      credentials: "include",
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      showToast(
        "error",
        errorMessage(err, "Failed to create entry"),
      );
      return;
    }
    const created = await res.json();
    const entry = await enrichCreated("hentai", created);
    setLastAdded(getDisplayName(created, "hentai"));
    setHtf(freshForm("hentai"));
    setLastCreated({ ownerType: "hentai", entry });
    setNeedsWork(EMPTY_NEEDS_WORK);
    setContentLabels([]);
    setAllHentai((prev) => [...prev, entry]);
  }

  // franchise system_id -> the name of the collection it belongs to, so every
  // tab with a franchise picker can name the wider grouping.
  const franchiseCollections = Object.fromEntries(
    allFranchises
      .filter((f) => f.collection_id)
      .map((f) => [
        f.system_id,
        allCollections.find((c) => c.system_id === f.collection_id),
      ])
      .filter(([, c]) => c)
      .map(([id, c]) => [id, getDisplayName(c, "collection")]),
  );

  const collectionItems = allCollections.map((c) => ({
    id: c.system_id,
    label: getDisplayName(c, "collection"),
    searchText: [
      c.collection_name_cn,
      c.collection_name_en,
      c.collection_name_jp,
      c.collection_name_roman,
      c.collection_name_alt,
    ]
      .filter(Boolean)
      .join(" "),
  }));

  const franchiseItems = allFranchises.map((f) => ({
    id: f.system_id,
    label: getDisplayName(f, "franchise"),
    searchText: [
      f.franchise_name_cn,
      f.franchise_name_en,
      f.franchise_name_jp,
      f.franchise_name_roman,
      f.franchise_name_alt,
    ]
      .filter(Boolean)
      .join(" "),
  }));
  // One list for every tab: FamilyLineageFields narrows it to the picked
  // franchise, or to the franchises the tab's rule offers.
  const seriesItems = seriesPickerItems(allSeries);

  // Declared categories first, then whatever else the stored options carry:
  // a category a tag field reads must be offered even before its first value
  // exists, or the field it backs renders an empty dropdown with no way in.
  const optionCategories = [
    ...new Set([
      ...OPTION_CATEGORIES,
      ...sources.options.map((o) => o.category),
    ]),
  ].sort();

  // The open tab's bag: its tags fields order by, and its studio field
  // scopes on, this media type's counts (lib/suggestionOrder.js).
  const formSources = withMediaType(sources, activeTab);

  if (sourcesLoading) {
    return (
      <div className="flex items-center justify-center py-24">
        <div className="text-center">
          <i className="fas fa-spinner fa-spin text-brand text-3xl mb-3"></i>
          <p className="text-text-faint font-medium">Loading...</p>
        </div>
      </div>
    );
  }

  // The form state and updater of the tab whose flags the marks section
  // draws - the twelve media tabs (config/entryFlags.js).
  const flagForm = {
    anime: [af, ua],
    "anime-movie": [amf, uam],
    movie: [mf, umf],
    "tv-show": [tvf, utf],
    cartoon: [cf, uc],
    manga: [mgf, umg],
    book: [nvf, unv],
    comic: [cmf, ucm],
    game: [gmf, ugm],
    "h-comic": [hcf, uhc],
    "h-game": [hgf, uhg],
    hentai: [htf, uht],
  }[activeTab];

  return (
    <RestrictedPrefillProvider config={formDefaults}>
    <div className="max-w-5xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
      {/* Header */}
      <div className="mb-6">
        <h1 className="text-2xl font-black text-text flex items-center gap-3">
          <i className="fas fa-plus-circle text-brand"></i> Append Database
        </h1>
        <p className="text-sm text-text-faint mt-1">
          Add new entries to the anime database.
        </p>
      </div>

      {knownRecord && (
        <div className="mb-4 bg-warning/15 border border-warning/40 rounded-xl px-4 py-3 flex items-center gap-3">
          <i className="fas fa-exclamation-triangle text-warning"></i>
          <span className="text-sm font-bold text-warning">
            Already known:{" "}
            {knownRecord.matches.map((match, i) => (
              <span key={match.system_id}>
                {i > 0 && ", "}
                <Link
                  to={entityPath(knownRecord.kind, match)}
                  className="underline"
                >
                  {match.name}
                </Link>
              </span>
            ))}
          </span>
          <button
            type="button"
            aria-label="Dismiss"
            onClick={() => setKnownRecord(null)}
            className="ml-auto text-warning/70 hover:text-warning"
          >
            <i className="fas fa-times text-xs"></i>
          </button>
        </div>
      )}

      {/* Last added notification */}
      {lastAdded && (
        <div className="mb-4 bg-success/15 border border-success/40 rounded-xl px-4 py-3 flex items-center gap-3">
          <i className="fas fa-check-circle text-success"></i>
          <span className="text-sm font-bold text-success">
            Added: {lastAdded}
          </span>
          <button
            onClick={() => setLastAdded(null)}
            className="ml-auto text-success/70 hover:text-success"
          >
            <i className="fas fa-times text-xs"></i>
          </button>
        </div>
      )}

      {/* The just-created entry's notes, on its own tab only - they belong to
          that entry, not to whatever the next tab is adding. */}
      {lastCreated && lastCreated.ownerType === activeTab && (
        <AddedEntryNotes
          ownerType={lastCreated.ownerType}
          entry={lastCreated.entry}
          name={lastAdded}
        />
      )}

      {/* Tabs */}
      <AdminTabBar
        tabs={ADMIN_TABS}
        activeTab={activeTab}
        onSelect={setActiveTab}
      />

      <form onSubmit={handleSubmit}>
        {/* The marks section, above the tab's own card: the entry's flags
            (Pin to dashboard, Plan Next, Redo - fields of the tab's form,
            saved with it), its 待補充 mark (saved after the create) and its
            content labels (PUT after the create). Content labels cover every
            media tab and the collection, franchise and series tabs, whose
            labels cascade to everything under them; only a franchise has
            required labels (its gated franchise type's). Needs Work covers
            the twelve media types and the three grouping tiers. */}
        <FormMarksSection>
          {flagForm && <EntryFlags type={activeTab} f={flagForm[0]} u={flagForm[1]} />}
          {NEEDS_WORK_OWNER_TYPES.has(activeTab) && (
            <NeedsWorkAddField value={needsWork} onChange={setNeedsWork} />
          )}
          {LABELLABLE_TABS.includes(activeTab) && (
            <ContentLabelPicker
              ownerType={activeTab}
              value={contentLabels}
              onChange={setContentLabels}
              onEdit={editLabels}
              required={
                activeTab === "franchise"
                  ? requiredLabelsForFranchiseType(ff.franchise_type)
                  : requiredLabelsForType(activeTab)
              }
              scopeNote={GROUP_SCOPE_NOTES[activeTab]}
            />
          )}
        </FormMarksSection>

        {/* ═══ ANIME TAB ═══ */}
        {activeTab === "anime" && (
          <AnimeAddTab
            franchiseCollections={franchiseCollections}
            af={af}
            ua={ua}
            allAnime={allAnime}
            animeLoading={isLoading("anime")}
            applyAnimeEntryAutofill={applyAnimeEntryAutofill}
            applyMalPick={applyAnimeMalPick}
            allFranchises={allFranchises}
            seriesItemsForAnime={seriesItems}
            sources={formSources}
          />
        )}

        {/* ═══ ANIME MOVIE TAB ═══ */}
        {activeTab === "anime-movie" && (
          <AnimeMovieAddTab
            franchiseCollections={franchiseCollections}
            amf={amf}
            uam={uam}
            allAnimeMovies={allAnimeMovies}
            animeMoviesLoading={isLoading("anime-movie")}
            applyAnimeMovieEntryAutofill={applyAnimeMovieEntryAutofill}
            applyMalPick={applyAnimeMovieMalPick}
            allFranchises={allFranchises}
            sources={formSources}
          />
        )}

        {/* ═══ MOVIE TAB ═══ */}
        {activeTab === "movie" && (
          <MovieAddTab
            franchiseCollections={franchiseCollections}
            mf={mf}
            umf={umf}
            allMovies={allMovies}
            moviesLoading={isLoading("movie")}
            applyMovieEntryAutofill={applyMovieEntryAutofill}
            applyTmdbPick={applyMovieTmdbPick}
            allFranchises={allFranchises}
            seriesItemsForMovie={seriesItems}
            sources={formSources}
          />
        )}

        {/* ═══ TV SHOW TAB ═══ */}
        {activeTab === "tv-show" && (
          <TvShowAddTab
            franchiseCollections={franchiseCollections}
            tvf={tvf}
            utf={utf}
            allTvShows={allTvShows}
            tvShowsLoading={isLoading("tv-show")}
            applyTvShowEntryAutofill={applyTvShowEntryAutofill}
            applyTmdbPick={applyTvShowTmdbPick}
            allFranchises={allFranchises}
            seriesItemsForTvShow={seriesItems}
            sources={formSources}
          />
        )}

        {/* ═══ CARTOON TAB ═══ */}
        {activeTab === "cartoon" && (
          <CartoonAddTab
            franchiseCollections={franchiseCollections}
            cf={cf}
            uc={uc}
            allCartoons={allCartoons}
            cartoonsLoading={isLoading("cartoon")}
            applyCartoonEntryAutofill={applyCartoonEntryAutofill}
            applyTmdbPick={applyCartoonTmdbPick}
            allFranchises={allFranchises}
            seriesItemsForCartoon={seriesItems}
            sources={formSources}
          />
        )}

        {/* ═══ MANGA TAB ═══ */}
        {activeTab === "manga" && (
          <MangaAddTab
            franchiseCollections={franchiseCollections}
            mgf={mgf}
            umg={umg}
            allMangas={allMangas}
            mangasLoading={isLoading("manga")}
            applyMangaEntryAutofill={applyMangaEntryAutofill}
            applyMalPick={applyMangaMalPick}
            allFranchises={allFranchises}
            seriesItemsForManga={seriesItems}
            sources={formSources}
          />
        )}

        {/* ═══ BOOK TAB ═══ */}
        {activeTab === "book" && (
          <BookAddTab
            franchiseCollections={franchiseCollections}
            nvf={nvf}
            unv={unv}
            allBooks={allBooks}
            booksLoading={isLoading("book")}
            applyBookEntryAutofill={applyBookEntryAutofill}
            applyMalPick={applyBookMalPick}
            applyOpenLibraryPick={applyBookOpenLibraryPick}
            allFranchises={allFranchises}
            seriesItemsForBook={seriesItems}
            sources={formSources}
          />
        )}

        {/* ═══ COMIC TAB ═══ */}
        {activeTab === "comic" && (
          <ComicAddTab
            franchiseCollections={franchiseCollections}
            cmf={cmf}
            ucm={ucm}
            allComics={allComics}
            comicsLoading={isLoading("comic")}
            applyComicEntryAutofill={applyComicEntryAutofill}
            applyComicVinePick={applyComicVinePick}
            allFranchises={allFranchises}
            seriesItemsForComic={seriesItems}
            sources={formSources}
          />
        )}

        {/* ═══ GAME TAB ═══ */}
        {activeTab === "game" && (
          <GameAddTab
            franchiseCollections={franchiseCollections}
            gmf={gmf}
            ugm={ugm}
            allFranchises={allFranchises}
            allGames={allGames}
            seriesItemsForGame={seriesItems}
            sources={formSources}
            gamesLoading={isLoading("game")}
            applyGameEntryAutofill={applyGameEntryAutofill}
            applyIgdbPick={applyGameIgdbPick}
          />
        )}

        {/* ═══ H-COMIC TAB ═══ (gated: AdminTabBar offers it only to a
            session that can see the type) */}
        {activeTab === "h-comic" && (
          <HComicAddTab
            franchiseCollections={franchiseCollections}
            hcf={hcf}
            uhc={uhc}
            allFranchises={allFranchises}
            allHComics={allHComics}
            hComicsLoading={isLoading("h-comic")}
            applyHComicEntryAutofill={applyHComicEntryAutofill}
            applyMalPick={applyHComicMalPick}
            seriesItemsForHComic={seriesItems}
            sources={formSources}
          />
        )}

        {/* ═══ H-GAME TAB ═══ (gated like the h-comic tab) */}
        {activeTab === "h-game" && (
          <HGameAddTab
            franchiseCollections={franchiseCollections}
            hgf={hgf}
            uhg={uhg}
            allFranchises={allFranchises}
            allHGames={allHGames}
            hGamesLoading={isLoading("h-game")}
            seriesItemsForHGame={seriesItems}
            sources={formSources}
            applyIgdbPick={applyHGameIgdbPick}
            applyHGameEntryAutofill={applyHGameEntryAutofill}
          />
        )}

        {/* ═══ HENTAI TAB ═══ (gated like h-comic's) */}
        {activeTab === "hentai" && (
          <HentaiAddTab
            franchiseCollections={franchiseCollections}
            htf={htf}
            uht={uht}
            allFranchises={allFranchises}
            allHentai={allHentai}
            hentaiLoading={isLoading("hentai")}
            applyHentaiEntryAutofill={applyHentaiEntryAutofill}
            applyMalPick={applyHentaiMalPick}
            seriesItemsForHentai={seriesItems}
            sources={formSources}
          />
        )}

        {/* ═══ FRANCHISE TAB ═══ */}
        {activeTab === "collection" && <CollectionAddTab cf={colf} uf={ucol} />}
        {activeTab === "franchise" && (
          <FranchiseAddTab ff={ff} uf={uf} collectionItems={collectionItems} />
        )}

        {/* ═══ SERIES TAB ═══ */}
        {activeTab === "series" && (
          <SeriesAddTab
            sf={sf}
            us={us}
            franchiseItems={franchiseItems}
            franchiseCollections={franchiseCollections}
          />
        )}

        {/* ═══ QUOTE TAB ═══ */}
        {activeTab === "quote" && <QuoteAddTab qf={qf} uq={uq} />}

        {/* ═══ MEME TAB ═══ */}
        {activeTab === "meme" && <MemeAddTab mf={memf} um={umeme} />}

        {/* ═══ ALIAS TAB ═══ */}
        {activeTab === "alias" && (
          <AliasTab
            options={sources.options}
            showToast={showToast}
            onSaved={(updated) =>
              setSources((prev) => ({
                ...prev,
                options: prev.options.map((o) =>
                  o.system_id === updated.system_id ? updated : o,
                ),
              }))
            }
          />
        )}

        {/* ═══ OPTIONS TAB ═══ */}
        {activeTab === "options" && (
          <OptionsAddTab
            optionsSubTab={optionsSubTab}
            setOptionsSubTab={setOptionsSubTab}
            optCategory={optCategory}
            setOptCategory={setOptCategory}
            optValues={optValues}
            setOptValues={setOptValues}
            optionCategories={optionCategories}
            optScopes={optScopes}
            setOptScopes={setOptScopes}
            optUsages={optUsages}
            setOptUsages={setOptUsages}
            optAliases={optAliases}
            setOptAliases={setOptAliases}
          />
        )}

        {/* ═══ STUDIO TAB ═══ */}
        {activeTab === "studio" && (
          <StudioAddTab studioForm={studioForm} usf={usf} />
        )}

        {/* ═══ PUBLISHER TAB ═══ */}
        {activeTab === "publisher" && (
          <PublisherAddTab publisherForm={publisherForm} upf={upubf} />
        )}

        {/* ═══ PERSON TAB ═══ */}
        {activeTab === "person" && (
          <div className="bg-surface rounded-2xl border border-border shadow-sm p-6">
            <PersonAddTab
              personForm={personForm}
              upf={upf}
              roles={personForm.roles}
              setRoles={(next) => upf("roles", next)}
              applyMalPick={applyPersonMalPick}
              applyImdbPick={applyPersonImdbPick}
            />
          </div>
        )}

        {/* ═══ CHARACTER TAB ═══ */}
        {activeTab === "character" && (
          <CharacterAddTab
            characterForm={characterForm}
            ucf={ucf}
            applyMalPick={applyCharacterMalPick}
            sources={formSources}
          />
        )}

        {/* ═══ IDENTITY TAB — self-contained, saves through its own button ═══ */}
        {activeTab === "identity" && <IdentityAddTab />}

        {/* Submit button. Hidden on the Identity tab, which saves through
            its own button, and on the Alias tab, which does the same: an alias is a PUT on an option that already exists, so
            there is nothing for "Append Entry" to append. */}
        <div
          className="mt-6 flex justify-end"
          hidden={activeTab === "alias" || activeTab === "identity"}
        >
          <button
            type="submit"
            disabled={
              submitting ||
              activeTab === "identity" ||
              (activeTab === "studio" &&
                !STUDIO_NAME_FIELDS.some(
                  ({ field }) => studioForm[field]?.trim(),
                )) ||
              (activeTab === "publisher" &&
                !STUDIO_NAME_FIELDS.some(
                  ({ field }) => publisherForm[field]?.trim(),
                )) ||
              (activeTab === "person" &&
                !PERSON_NAME_FIELDS.some(
                  ({ field }) => personForm[field]?.trim(),
                )) ||
              (activeTab === "character" &&
                !CHARACTER_NAME_FIELDS.some(
                  ({ field }) => characterForm[field]?.trim(),
                ))
            }
            className="flex items-center gap-2 px-6 py-3 bg-brand text-on-brand rounded-xl font-black text-sm hover:bg-brand-hover transition disabled:opacity-60"
          >
            {submitting ? (
              <i className="fas fa-spinner fa-spin"></i>
            ) : (
              <i className="fas fa-plus-circle"></i>
            )}
            {submitting ? "Saving..." : "Append Entry"}
          </button>
        </div>
      </form>

      {duplicateModal}

      {/* ── FRANCHISE / SERIES CREATE CONFIRMATION ── */}
      {groupCreateModal}
      {castCreateModal}
    </div>
    </RestrictedPrefillProvider>
  );
}
