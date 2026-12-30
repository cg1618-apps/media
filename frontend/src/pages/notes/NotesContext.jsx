// Frontend: the notes page's data, lifted out of the page that used to own it.
//
// `NotesTemplate` fetched the registry and the rows itself, which was fine
// while every screen rendered the whole page in one place. The game detail
// page does not: 待辦 Todo renders inside the Progress slip at the top and
// everything else renders at the bottom. Two `NotesTemplate`s would mean two
// fetches of the same two endpoints, two loading states and two error
// banners for one page.
//
// So the fetching, the mutations and the per-section rendering live here, and
// the layout components below are the things that get composed. `NotesTemplate`
// still wraps a provider around its own blocks, so the eleven owner-type
// wrappers are unchanged and no other screen had to learn about any of this.
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import { QueryClientContext } from "@tanstack/react-query";

import { useAuth } from "../../contexts/AuthContext";
import { useToast } from "../../hooks/useToast";
import { getDisplayName } from "../../lib/naming";
import * as api from "./api";
import GroupNotes from "./GroupNotes";
import UniqueSectionEditor from "./UniqueSectionEditor";
import TextSection from "./sections/TextSection";
import TextLinksSection from "./sections/TextLinksSection";
import EpisodeTextSection from "./sections/EpisodeTextSection";
import NameLinksSection from "./sections/NameLinksSection";
import NameEntriesSection from "./sections/NameEntriesSection";
import StructuredSection from "./sections/StructuredSection";
import MusicTrackSection from "./sections/MusicTrackSection";
import QuoteSection from "./sections/QuoteSection";
import MemeSection, { GroupMemeRows } from "./sections/MemeSection";
import { SectionCardProvider } from "./sections/ui";
import { kindSuggestions } from "./sections/groupPaths";

// The owner types that define sections of their own (專屬系統 Unique Systems),
// as CUSTOM_SECTION_OWNERS on the server.
const UNIQUE_SECTION_OWNERS = ["game"];
const uniqueIdOf = (section) => section.key.slice("custom:".length);
const manageCls =
  "text-text-faint hover:text-brand text-xs px-1 disabled:opacity-40 disabled:pointer-events-none";

const SHAPES = {
  text: TextSection,
  text_links: TextLinksSection,
  episode_text: EpisodeTextSection,
  name_links: NameLinksSection,
  name_entries: NameEntriesSection,
  music_track: MusicTrackSection,
  structured: StructuredSection,
};

// A deliberate, scoped exception to "the frontend never names sections".
// The shapes above are fully registry-driven: the backend can add, drop or
// relabel a `text` section and this file never changes. An `external` section
// cannot work that way - quotes and memes are backed by their own tables, their
// own endpoints and their own long-lived components, so rendering one means
// naming a component for it. Keying that off the section key (rather than
// minting a shape per section) keeps the exception to this map: the registry
// still decides whether the section exists at all, where it sits, and what it
// is called, and an external key with no component here degrades to null.
//
// Their props predate this page's shape contract, so each is adapted here
// rather than rewritten. media_type/entry_id and owner_type/owner_id are the
// same hyphenated owner keys the notes API uses.
const EXTERNAL_SHAPES = {
  quotes: ({ label, ownerType, ownerId, canWrite, onCount }) => (
    <QuoteSection
      label={label}
      mediaType={ownerType}
      entryId={ownerId}
      canWrite={canWrite}
      onCount={onCount}
    />
  ),
  memes: ({ label, ownerType, ownerId, canWrite, onCount }) => (
    <MemeSection
      label={label}
      ownerType={ownerType}
      ownerId={ownerId}
      canWrite={canWrite}
      onCount={onCount}
    />
  ),
};

// The external sections an entry's series and franchise can hold rows in too,
// and how to read and draw those rows: `fetchRows(ownerType, ownerId)` gets one
// group's, and `Rows` draws them read-only under GroupNotes' headings, the way
// a registry shape draws its own group rows. Memes qualify - a running gag
// often spans a franchise, so the registry offers the section on series and
// franchises as well as entries. Quotes do not: a quote is said in one work,
// so the registry offers that section on entries alone.
const EXTERNAL_GROUP_ROWS = {
  memes: { fetchRows: api.fetchMemes, Rows: GroupMemeRows },
};

// The permission a write to a section needs, from its `scope`: the server
// takes manage.catalog for a catalogue section and self.personal_notes for a
// personal one, and refuses the other. Quotes and memes are their own
// catalogue tables, so an external section is catalogue whatever it says.
// self.* is ownership, so the root flag does not pass it (AuthContext's has()),
// and an admin reads a personal section without its write controls.
export function writePermissionFor(section) {
  if (section.shape === "external") return "manage.catalog";
  return section.scope === "personal" ? "self.personal_notes" : "manage.catalog";
}

// Who may do what to a section and to each of its rows, as the props the
// section components take. `has` is the viewer's AuthContext has().
//
// - `canWrite` is the section's own write controls (Add, and the inline
//   editors of a section with no rows to speak of): writePermissionFor.
// - `canEditRow(note)` - Edit, Delete and a row's quick edit.
// - `canMoveRow(note)` - whether the row takes a reorder handle, and whether
//   its id is part of the order a move sends.
// - `canAddUnder(note)` - whether a new row may be drafted under it, in a
//   hierarchical section.
//
// Outside a mixed section all four are `canWrite`. A `mixed` section holds
// catalogue rows and the viewer's own personal rows (`note.personal`), and
// which kind a viewer writes is fixed by manage.catalog: its holder writes
// catalogue rows, anyone else holding self.personal_notes personal ones -
// never both. So Add shows for either; a personal row is written by
// self.personal_notes (every personal row a viewer is served is its own) and
// a catalogue row by manage.catalog; a reorder moves the rows of the kind
// the viewer writes, and the server renumbers that kind alone; and a
// catalogue row never goes under a personal parent.
//
// A mixed section flagged `kind_choice` (優點 Advantages, 缺點
// Disadvantages, 優缺點) is the exception to "never both": there the
// manage.catalog holder keeps rows of both kinds and picks each new row's
// kind, personal unless it asks. So self.personal_notes writes, edits and
// moves personal rows whoever holds it, manage.catalog does the same for
// catalogue rows, and the two kinds are reordered apart. Two more props say
// what Add offers: `choosesKind`, whether the viewer picks the kind (both
// permissions held), and `defaultPersonal`, the kind a new row gets when it
// does not - personal, except for a catalogue writer that keeps none.
export function rowAccessFor(section, has) {
  const may = (permission) => Boolean(has?.(permission));
  if (!section.mixed) {
    const canWrite = may(writePermissionFor(section));
    const always = () => canWrite;
    return { canWrite, canEditRow: always, canMoveRow: always, canAddUnder: always };
  }
  const catalogue = may("manage.catalog");
  const personal = may("self.personal_notes");
  if (section.kind_choice) {
    const byKind = (note) => (note.personal ? personal : catalogue);
    return {
      canWrite: catalogue || personal,
      choosesKind: catalogue && personal,
      defaultPersonal: personal,
      canEditRow: byKind,
      canMoveRow: byKind,
      canAddUnder: byKind,
    };
  }
  const writesCatalogue = catalogue;
  const writesPersonal = !catalogue && personal;
  return {
    canWrite: writesCatalogue || writesPersonal,
    canEditRow: (note) => (note.personal ? personal : catalogue),
    canMoveRow: (note) => (note.personal ? writesPersonal : writesCatalogue),
    canAddUnder: (note) => writesPersonal || (writesCatalogue && !note.personal),
  };
}

// A mixed section's rows, catalogue rows first and the viewer's own after,
// each kind in the order it arrived. The server sends them that way; this
// keeps a reorder's optimistic order (withSectionOrder) from interleaving
// them, and so every group drawn from them, which keeps its rows' order,
// holds its catalogue rows first too.
export function catalogueFirst(notes) {
  return [...notes.filter((n) => !n.personal), ...notes.filter((n) => n.personal)];
}

const NotesContext = createContext(null);

// `notes` with one section's rows put in `orderedIds` order, every other row
// where it was. The page draws a section in array order, so this is how a
// reorder shows before the server has answered. Ids not in the section are
// ignored. The named rows are put back into the places they held, so a row
// the list does not name keeps its place - in a mixed section, the rows of
// the kind the viewer does not move.
export function withSectionOrder(notes, section, orderedIds) {
  const position = new Map(orderedIds.map((id, i) => [id, i]));
  const named = (n) => n.section === section && position.has(n.system_id);
  const sorted = notes
    .filter(named)
    .sort((a, b) => position.get(a.system_id) - position.get(b.system_id));
  let next = 0;
  return notes.map((n) => (named(n) ? sorted[next++] : n));
}

// Whether a section applies to this owner ROW, not just this owner type.
// `owner_where` ({column: [allowed values]}) narrows a section to some rows of
// its owner types - 亮點 Highlights is KR h-comics only - and the server
// refuses a note on any other row (422). Without the row there is nothing to
// test, so the section is kept, as it always was.
export function ownerMatches(section, owner) {
  const where = section.owner_where || {};
  if (!owner) return true;
  return Object.entries(where).every(([column, allowed]) =>
    allowed.includes(owner[column]),
  );
}

// The provider's value, or null outside one. For a component that can sit on
// a notes page or off it - the choice graph reads the viewer's saves from the
// page's notes when there are any, and draws no save badges when there are
// none.
export function useOptionalNotes() {
  return useContext(NotesContext);
}

export function useNotes() {
  const value = useContext(NotesContext);
  if (!value) {
    throw new Error("A notes component was rendered outside NotesProvider.");
  }
  return value;
}

// Who may write which section is not a prop: each section's write controls
// follow `writePermissionFor`, asked of the signed-in viewer here.
//
// `owner` is the owner row, for `owner_where`. The next three feed the
// structured shape and only matter to a section declaring the matching field:
// `nameSuggestions` for a `names` input, and the owner's stored group order
// (`groupOrder`) with the callback that saves a new one (`onGroupOrderChange`)
// for a section with `group_by`. An owner type has at most one grouped
// section, so one order is enough.
//
// `series` and `franchise` are an entry's series and franchise rows, passed by
// the entry's detail page. Each section the entry has then also shows the
// rows those two hold in the same section, read-only - see `groupNotesFor`.
// Either may be absent (an anime movie has no series), and neither is passed
// anywhere else, so every other screen is unchanged.
//
// The Not needed marks of a game's sections (`note_section_marks`) reach the
// provider two ways. The detail page passes the marked keys as
// `hiddenSections`, and those sections are dropped before layout, so a card
// left with none goes too, and with it its entry in the contents. The Modify
// page passes them as `notNeeded` with `onNotNeededChange(key, marked)`:
// every section stays, and each card draws a Not needed toggle
// (`NotNeededToggle` in sections/ui.jsx). `notNeededBusy` disables the
// toggles while Mark empty waits for its answer.
export function NotesProvider({
  ownerType,
  ownerId,
  owner,
  nameSuggestions,
  groupOrder,
  onGroupOrderChange,
  series,
  franchise,
  hiddenSections,
  notNeeded,
  onNotNeededChange,
  notNeededBusy = false,
  children,
}) {
  const [allSections, setSections] = useState([]);
  const auth = useAuth();
  const canWrite = (section) => Boolean(auth?.has?.(writePermissionFor(section)));
  const accessFor = (section) => rowAccessFor(section, auth?.has);
  // Whether the viewer may set its own personal values (note marks) on a
  // section's rows: self.personal_notes, plus every feature one of them is
  // granted by. The listing already leaves out a value the viewer lacks the
  // feature for; asking here as well keeps a stale listing from drawing a
  // control the server would refuse.
  const canMark = (section) =>
    Boolean(auth?.has?.("self.personal_notes")) &&
    [section.status_granted, ...(section.fields || []).map((f) => f.granted)]
      .filter(Boolean)
      .every((name) => Boolean(auth?.hasFeature?.(name)));
  const showToast = useToast()?.showToast;
  // The page's query client, when there is one: a group renamed in a
  // `group_by` section is renamed in the viewer's stored group order too, and
  // that order arrives with the entry (`groupOrder`), so the entry is
  // refetched. Read from the context rather than useQueryClient(), which
  // throws outside a provider, because not every screen holding notes has one.
  const queryClient = useContext(QueryClientContext);
  // Quotes and Memes follow the account's quotes_memes feature switch:
  // without it their external sections are dropped with the hidden ones
  // below, so neither renders nor fetches from /api/quote or /api/meme,
  // which would answer 401.
  // A personal section holds only the viewer's own rows, so a guest - who has
  // none and can write none - is not shown it at all, not even as an empty
  // card. A signed-in viewer always is. While auth is still loading nobody is
  // taken for a guest, so a member's personal cards do not flicker out.
  const showQuotesMemes = Boolean(auth?.hasFeature?.("quotes_memes"));
  const isGuest = auth?.loading === false && !auth?.username;
  // Callers pass fresh arrays on every render, so the joins keep the memos
  // below from recomputing on identity alone.
  const hiddenKey = (hiddenSections || []).join(",");
  const notNeededKey = (notNeeded || []).join(",");
  const notNeededSet = useMemo(
    () => new Set(notNeededKey ? notNeededKey.split(",") : []),
    [notNeededKey],
  );
  // A `hidden` section (music_status) is never a card of its own: its rows
  // belong to the sections pointing at it through `type_status_section`. It
  // is dropped here, before any layout or count sees it, so it can neither
  // render nor make the Music card count rows it does not show. A section
  // marked Not needed (`hiddenSections`) is dropped here for the same reason.
  const sections = useMemo(() => {
    const marked = new Set(hiddenKey ? hiddenKey.split(",") : []);
    return allSections.filter(
      (section) =>
        !section.hidden &&
        !marked.has(section.key) &&
        ownerMatches(section, owner) &&
        !(isGuest && section.scope === "personal") &&
        (showQuotesMemes ||
          !(section.shape === "external" && section.key in EXTERNAL_SHAPES)),
    );
  }, [allSections, owner, showQuotesMemes, isGuest, hiddenKey]);
  // {category: [values]} for every option category a section draws
  // suggestions from. Suggestions only, so a category that fails to load is
  // simply an empty list.
  const [optionValues, setOptionValues] = useState({});
  const [notes, setNotes] = useState([]);
  // Quotes and memes live in their own tables, so their rows never arrive in
  // `notes` and the page cannot count them itself. Each external section
  // reports its own count here, which is the only way a card holding one can
  // know whether it is empty.
  const [externalCounts, setExternalCounts] = useState({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  // The sections whose reorder is still being saved. The ref is the guard
  // (read synchronously by onReorder); the state is what the sections render.
  const reorderingRef = useRef(new Set());
  const [reordering, setReordering] = useState(() => new Set());

  // The game whose own sections are listed with the registry's, if any.
  const uniqueOwnerId = UNIQUE_SECTION_OWNERS.includes(ownerType) ? ownerId : null;
  const fetchSections = useCallback(
    () =>
      uniqueOwnerId
        ? api.fetchSections(ownerType, uniqueOwnerId)
        : api.fetchSections(ownerType),
    [ownerType, uniqueOwnerId],
  );

  // A note's write refetches the rows alone: the sections change only when a
  // game's own are edited (`changeUnique`).
  const reloadNotes = useCallback(async () => {
    if (!ownerType || !ownerId) return;
    try {
      setNotes(await api.fetchNotes(ownerType, ownerId));
      setError(null);
    } catch (e) {
      setError(String(e.message || e));
    }
  }, [ownerType, ownerId]);

  useEffect(() => {
    // Nothing to fetch without an owner, so stop loading rather than spinning
    // forever: `loading` starts true, and every call site reaches this hook.
    if (!ownerType || !ownerId) {
      setLoading(false);
      return;
    }
    let cancelled = false;
    setLoading(true);
    Promise.all([
      fetchSections(),
      api.fetchNotes(ownerType, ownerId),
    ])
      .then(([secs, rows]) => {
        if (cancelled) return;
        setSections(secs);
        setNotes(rows);
        setError(null);
      })
      .catch((e) => {
        if (!cancelled) setError(String(e.message || e));
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [ownerType, ownerId, fetchSections]);

  // The series' and franchise's rows, fetched through the same notes endpoint
  // their own pages use, so the visibility rules are theirs exactly: a
  // personal section returns the viewer's own rows, a gated section none, and
  // a group the viewer may not see answers 404 - which leaves it out here
  // rather than raising a banner over the entry's notes. Fetched once per
  // group; nothing on this page writes them.
  const groupOwners = useMemo(
    () =>
      [
        ["series", series],
        ["franchise", franchise],
      ].filter(([, row]) => row?.system_id),
    [series, franchise],
  );
  const groupKey = groupOwners.map(([type, row]) => `${type}:${row.system_id}`).join(",");
  // Stored with the key they were fetched for, so rows of a previous entry's
  // groups are never shown while the next entry's load.
  const [fetchedGroups, setFetchedGroups] = useState({ key: "", groups: [] });
  const groupRows = fetchedGroups.key === groupKey ? fetchedGroups.groups : [];
  useEffect(() => {
    if (!groupOwners.length) return;
    let cancelled = false;
    Promise.all(
      groupOwners.map(([ownerType, row]) =>
        Promise.resolve(api.fetchNotes(ownerType, row.system_id))
          .then((rows) => ({
            ownerType,
            owner: row,
            name: getDisplayName(row, ownerType),
            notes: Array.isArray(rows) ? rows : [],
          }))
          .catch(() => null),
      ),
    ).then((groups) => {
      if (!cancelled) setFetchedGroups({ key: groupKey, groups: groups.filter(Boolean) });
    });
    return () => {
      cancelled = true;
    };
    // groupKey stands for groupOwners: the rows are fresh objects whenever the
    // page refetches, and only their ids decide what to load.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [groupKey]);

  // The same, for the external sections in EXTERNAL_GROUP_ROWS that this
  // entry shows: their rows are not notes, so each comes from its own
  // endpoint, one request per group. `sections` has already dropped Memes for
  // a viewer without the quotes_memes switch, so nothing here asks /api/meme
  // for one, and a refusal or a failure simply leaves that group out. The
  // endpoint applies its own visibility: a meme on a group the viewer may not
  // see never arrives.
  const externalGroupKeys = sections
    .filter((s) => s.shape === "external" && s.key in EXTERNAL_GROUP_ROWS)
    .map((s) => s.key);
  const externalKey = `${groupKey}|${externalGroupKeys.join(",")}`;
  const [fetchedExternal, setFetchedExternal] = useState({ key: "", bySection: {} });
  const externalGroupRows =
    fetchedExternal.key === externalKey ? fetchedExternal.bySection : {};
  useEffect(() => {
    if (!groupOwners.length || !externalGroupKeys.length) return;
    let cancelled = false;
    Promise.all(
      externalGroupKeys.map((key) =>
        Promise.all(
          groupOwners.map(([ownerType, row]) =>
            Promise.resolve(EXTERNAL_GROUP_ROWS[key].fetchRows(ownerType, row.system_id))
              .then((rows) => ({
                ownerType,
                owner: row,
                name: getDisplayName(row, ownerType),
                notes: Array.isArray(rows) ? rows : [],
              }))
              .catch(() => null),
          ),
        ).then((groups) => [key, groups.filter(Boolean)]),
      ),
    ).then((entries) => {
      if (!cancelled) {
        setFetchedExternal({ key: externalKey, bySection: Object.fromEntries(entries) });
      }
    });
    return () => {
      cancelled = true;
    };
    // externalKey stands for groupOwners and externalGroupKeys, as groupKey
    // does above.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [externalKey]);

  // One section's rows from each group that has any, series first. A
  // singleton section takes none: it is one editable textarea, not a list a
  // group's row could join. Hidden sections never reach here. An external
  // section's come from EXTERNAL_GROUP_ROWS, already its own; one not listed
  // there takes none.
  const groupNotesFor = (section) => {
    if (section.singleton || section.hidden) return [];
    if (section.shape === "external") {
      return (externalGroupRows[section.key] || []).filter((group) => group.notes.length > 0);
    }
    return groupRows
      .map((group) => ({
        ...group,
        notes: group.notes.filter((n) => n.section === section.key),
      }))
      .filter((group) => group.notes.length > 0);
  };
  const groupCount = (section) =>
    groupNotesFor(section).reduce((total, group) => total + group.notes.length, 0);

  // Every suggestion category the page's sections name: a section's own
  // (`kind_category`, `link_text_category`) and a structured field's
  // (`option_category`). Each is fetched once, for this owner type.
  useEffect(() => {
    const categories = [
      ...new Set(
        allSections.flatMap((s) => [
          s.kind_category,
          s.link_text_category,
          ...(s.fields || []).map((f) => f.option_category),
        ]),
      ),
    ].filter(Boolean);
    if (!categories.length || !ownerType) return;
    let cancelled = false;
    Promise.all(
      categories.map((category) =>
        Promise.resolve(api.fetchOptionValues(category, ownerType))
          .then((values) => [category, Array.isArray(values) ? values : []])
          .catch(() => [category, []]),
      ),
    ).then((entries) => {
      if (!cancelled) setOptionValues((prev) => ({ ...prev, ...Object.fromEntries(entries) }));
    });
    return () => {
      cancelled = true;
    };
  }, [allSections, ownerType]);

  // Every tag field's picker (`tag_category`, the H-Comic highlight Label):
  // its category's values, most-used first. Re-read whenever the rows are,
  // since a save may have created a value or changed how often one is used.
  useEffect(() => {
    const tagFields = allSections.flatMap((s) =>
      (s.fields || [])
        .filter((f) => f.tag_category)
        .map((f) => ({ section: s.key, field: f.key, category: f.tag_category })),
    );
    if (!tagFields.length) return;
    let cancelled = false;
    Promise.all(
      tagFields.map(({ section, field, category }) =>
        Promise.resolve(api.fetchTagValues(section, field))
          .then((values) => [category, Array.isArray(values) ? values : []])
          .catch(() => [category, []]),
      ),
    ).then((entries) => {
      if (!cancelled) setOptionValues((prev) => ({ ...prev, ...Object.fromEntries(entries) }));
    });
    return () => {
      cancelled = true;
    };
  }, [allSections, notes]);

  const reportCount = useCallback((key, n) => {
    setExternalCounts((prev) => (prev[key] === n ? prev : { ...prev, [key]: n }));
  }, []);
  // One stable callback per section key: an inline lambda would change identity
  // every render and re-fire the reporting effect in every external section.
  const reporters = useRef({});
  const reporterFor = (key) =>
    (reporters.current[key] ||= (n) => reportCount(key, n));

  const bySection = useMemo(() => {
    const map = {};
    for (const n of notes) (map[n.section] ||= []).push(n);
    for (const section of allSections) {
      if (section.mixed && map[section.key]) map[section.key] = catalogueFirst(map[section.key]);
    }
    return map;
  }, [notes, allSections]);

  // {section key: [names]}: the distinct, non-blank titles of the owner's
  // rows in each section, in row order - what a structured field naming
  // `suggest_from` suggests (a side quest's NPCs, from 角色 Characters). Built
  // from the rows already loaded, so it costs no request and follows every
  // edit.
  const sectionTitles = useMemo(() => {
    const map = {};
    for (const [key, rows] of Object.entries(bySection)) {
      const names = rows.map((n) => (n.title || "").trim()).filter(Boolean);
      map[key] = [...new Set(names)];
    }
    return map;
  }, [bySection]);

  // {section key: what its rows suggest to a field naming it as
  // `suggest_kind_from`} - a build's weapon type, from 武器 Weapons' types.
  const sectionKinds = useMemo(
    () =>
      Object.fromEntries(
        allSections
          .filter((s) => bySection[s.key])
          .map((s) => [s.key, kindSuggestions(s, bySection[s.key])]),
      ),
    [allSections, bySection],
  );

  // Every write of a note. The reader is usually far from the top of the page
  // and a value typed in place has no form to close, so each write says how it
  // went: `work` runs, then a toast says `done` (a string, or a function of
  // what `work` answered) or the reason it failed. The rows are re-read either
  // way: a write of two requests may have saved the first.
  const save = useCallback(
    async (work, done) => {
      try {
        const result = await work();
        showToast?.("success", typeof done === "function" ? done(result) : done);
      } catch (e) {
        showToast?.("error", String(e.message || e));
      }
      await reloadNotes();
    },
    [reloadNotes, showToast],
  );

  const handlers = useMemo(
    () => ({
      // `marks` are the viewer's own personal values chosen in the create
      // form (an item's collect status). The row has to exist before a mark
      // can name it, so they follow the create as a second write.
      onCreate: (payload, marks) =>
        save(async () => {
          const created = await api.createNote({
            owner_type: ownerType,
            owner_id: ownerId,
            ...payload,
          });
          if (marks && Object.keys(marks).length && created?.system_id) {
            await api.markNote(created.system_id, marks);
          }
        }, "Added"),
      // `marks` are the viewer's own personal values an edit form changed;
      // they go through the mark endpoint, never the catalogue PATCH.
      onUpdate: (id, payload, marks) =>
        save(async () => {
          await api.updateNote(id, payload);
          if (marks && Object.keys(marks).length) await api.markNote(id, marks);
        }, "Saved"),
      // A row of a `kind_choice` section switched between personal and
      // public. `payload` is the content the same edit changed, if any,
      // written first so the one reload that follows shows both - the switch
      // moves the row to the end of its new kind, which only the server's
      // order says.
      onSwitchKind: (id, personal, payload) =>
        save(async () => {
          if (payload) await api.updateNote(id, payload);
          await api.switchNoteKind(id, personal);
        }, "Saved"),
      // The viewer's own personal values on one catalogue row, through the
      // mark endpoint - never the catalogue PATCH, which ignores them.
      onMark: (id, values) => save(() => api.markNote(id, values), "Saved"),
      // A new cycle of this owner for the viewer: its own collected values on
      // the rows that reset, and every beaten, are cleared.
      onNgReset: () =>
        save(
          () => api.ngReset(ownerType, ownerId),
          ({ cleared }) => `NG reset: ${cleared} cleared`,
        ),
      // One group of one section renamed, `from` to `to`, in one write - the
      // server renames every row of it the viewer could edit (and, in a
      // `group_by` section, the name in the viewer's own group order).
      onRenameGroup: (sectionKey, from, to) =>
        save(async () => {
          await api.renameGroup(ownerType, ownerId, sectionKey, from, to);
          if (allSections.find((s) => s.key === sectionKey)?.group_by) {
            queryClient?.invalidateQueries({ queryKey: ["media-item", ownerType] });
          }
        }, "Group renamed"),
      onDelete: (id) => save(() => api.deleteNote(id), "Deleted"),
      // Takes every id of the section in its new order - the endpoint refuses
      // anything else. A hierarchical section flattens its tree depth-first,
      // so sort_index ascends in the order the page draws.
      //
      // One reorder per section at a time. The next move is built from
      // `notes`, so a second one sent before the first has been reloaded would
      // be computed from a stale order and undo it; while a save is in flight
      // the section is told so (`reordering`) and disables its handles, and a
      // call that slips through anyway is dropped here. The new order is
      // applied locally first, so the dropped row stays where it was put;
      // a failed save reloads the stored order and says why.
      //
      // `personal` names the kind being renumbered, in a `kind_choice`
      // section, where the catalogue writer orders its two kinds apart; it is
      // passed on only when given, so every other section's request is as it
      // was.
      onReorder: async (section, orderedIds, personal) => {
        if (reorderingRef.current.has(section)) return;
        reorderingRef.current.add(section);
        setReordering(new Set(reorderingRef.current));
        setNotes((prev) => withSectionOrder(prev, section, orderedIds));
        const kind = personal === undefined ? [] : [personal];
        await save(
          () => api.reorderNotes(ownerType, ownerId, section, orderedIds, ...kind),
          "Order saved",
        );
        reorderingRef.current.delete(section);
        setReordering(new Set(reorderingRef.current));
      },
    }),
    [ownerType, ownerId, save, allSections, queryClient],
  );

  // A game's own sections: `editing` is the one whose definition is open - its
  // id, "new", or null for none.
  const [editing, setEditing] = useState(null);
  const canManageUnique = Boolean(uniqueOwnerId) && Boolean(auth?.has?.("manage.catalog"));
  // One write of a definition, then the sections and their rows re-read.
  // Answers whether it landed, which is when the editor closes.
  const changeUnique = async (work, done) => {
    try {
      await work();
    } catch (e) {
      showToast?.("error", String(e.message || e));
      return false;
    }
    showToast?.("success", done);
    try {
      setSections(await fetchSections());
    } catch (e) {
      setError(String(e.message || e));
    }
    await reloadNotes();
    return true;
  };
  const uniqueIds = allSections.filter((s) => s.custom).map(uniqueIdOf);
  const manageControls = (section) => {
    if (!section.custom || !canManageUnique) return null;
    const id = uniqueIdOf(section);
    const at = uniqueIds.indexOf(id);
    const move = (to) => {
      const ordered = [...uniqueIds];
      ordered.splice(to, 0, ...ordered.splice(at, 1));
      changeUnique(() => api.reorderUniqueSections(ownerId, ordered), "Order saved");
    };
    const button = (label, icon, onClick, disabled = false) => (
      <button
        type="button"
        aria-label={`${label} ${section.label}`}
        title={label}
        disabled={disabled}
        onClick={onClick}
        className={manageCls}
      >
        <i className={`fas ${icon}`}></i>
      </button>
    );
    return (
      <>
        {uniqueIds.length > 1 && (
          <>
            {button("Move up", "fa-arrow-up", () => move(at - 1), at === 0)}
            {button(
              "Move down",
              "fa-arrow-down",
              () => move(at + 1),
              at === uniqueIds.length - 1,
            )}
          </>
        )}
        {button("Edit section", "fa-sliders-h", () => setEditing(id))}
      </>
    );
  };

  // `own`, the section's own card, with the rows its entry's series and
  // franchise hold in it plugged in after its own rows (see SectionCard), drawn
  // by `Component` in its read view, and the section's Not needed toggle where
  // the page edits the marks. Unchanged when there is neither.
  const withGroupRows = (section, Component, own) => {
    const groups = groupNotesFor(section);
    // A section the game made for itself is deleted, not marked Not needed.
    const manage = manageControls(section);
    const mark = onNotNeededChange && !section.custom
      ? {
          marked: notNeededSet.has(section.key),
          onToggle: () =>
            onNotNeededChange(section.key, !notNeededSet.has(section.key)),
          busy: notNeededBusy,
        }
      : null;
    if (!groups.length && !mark && !manage) return own;
    return (
      <SectionCardProvider
        key={section.key}
        value={{
          bare: false,
          notNeeded: mark,
          manage,
          appendixCount: groups.length ? groupCount(section) : 0,
          appendix: groups.length ? (
            <GroupNotes
              section={section}
              groups={groups}
              Component={Component}
              optionValues={optionValues}
            />
          ) : null,
        }}
      >
        {own}
      </SectionCardProvider>
    );
  };

  const renderSection = (section) => {
    if (section.shape === "external") {
      const External = EXTERNAL_SHAPES[section.key];
      if (!External) return null;
      return withGroupRows(
        section,
        EXTERNAL_GROUP_ROWS[section.key]?.Rows,
        <External
          key={section.key}
          label={section.label}
          ownerType={ownerType}
          ownerId={ownerId}
          canWrite={canWrite(section)}
          onCount={reporterFor(section.key)}
        />,
      );
    }
    const Component = SHAPES[section.shape];
    if (!Component || section.hidden) return null;
    // A song list's own status: the row of its `type_status_section` whose
    // kind is this section's key, or undefined until one is written.
    const typeStatusNote = section.type_status_section
      ? (bySection[section.type_status_section] || []).find(
          (n) => n.kind === section.key,
        )
      : undefined;
    const own = (
      <Component
        key={section.key}
        section={section}
        notes={bySection[section.key] || []}
        optionValues={optionValues}
        sectionTitles={sectionTitles}
        sectionKinds={sectionKinds}
        typeStatusNote={typeStatusNote}
        {...accessFor(section)}
        canMark={canMark(section)}
        ownerId={ownerId}
        nameSuggestions={nameSuggestions}
        groupOrder={groupOrder}
        onGroupOrderChange={onGroupOrderChange}
        reordering={reordering.has(section.key)}
        {...handlers}
      />
    );
    return withGroupRows(section, Component, own);
  };

  // How many rows a card holds, which is what decides whether it opens
  // collapsed. null means "not known yet": an external section that has not
  // finished loading leaves the whole card unknown, so it stays open rather
  // than collapsing on a count that is about to change. Every section counts
  // the rows its groups hold in it too, an external one included.
  const blockCount = (secs) => {
    let total = 0;
    for (const sec of secs) {
      if (sec.shape === "external") {
        const n = externalCounts[sec.key];
        if (n == null) return null;
        total += n + groupCount(sec);
      } else {
        total += (bySection[sec.key] || []).length + groupCount(sec);
      }
    }
    return total;
  };

  // `notes`, the owner and `reloadNotes` are for a card outside the notes
  // layout that reads this page's rows: the game's choice graph badges each
  // point with the viewer's `saves` linked to it, and reloads after deleting a
  // point, which clears those links server-side.
  const value = {
    sections,
    loading,
    error,
    renderSection,
    blockCount,
    notes,
    ownerType,
    ownerId,
    reloadNotes,
    // Opens the form for a new section of the game's own; null for a viewer
    // who may not, or an owner that has none.
    addUniqueSection: canManageUnique ? () => setEditing("new") : null,
  };
  return (
    <NotesContext.Provider value={value}>
      {children}
      {editing !== null && canManageUnique && (
        <UniqueSectionEditor
          key={editing}
          gameId={ownerId}
          sectionId={editing === "new" ? null : editing}
          onSave={(definition) =>
            changeUnique(
              () =>
                editing === "new"
                  ? api.createUniqueSection(ownerId, definition)
                  : api.updateUniqueSection(editing, definition),
              editing === "new" ? "Section added" : "Saved",
            )
          }
          onDelete={() =>
            changeUnique(() => api.deleteUniqueSection(editing), "Section deleted")
          }
          onClose={() => setEditing(null)}
        />
      )}
    </NotesContext.Provider>
  );
}
