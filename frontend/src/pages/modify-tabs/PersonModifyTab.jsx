// Frontend: modify tab page file for PersonModifyTab.
//
// Self-contained, like StudioModifyTab/QuoteManageTab: owns its own fetch,
// picker and save state instead of hooking into Modify.jsx's per-type
// form/search/save machinery (which is built around the media-entry and
// collection/franchise/series shapes, not a credited entity like Person).
// Reuses PersonFields from PersonAddTab so the input markup isn't duplicated
// - see the comment on that export.
//
// `initialId` is a deep link's id (/modify?id=<system_id>&type=person, the
// detail page's Edit button): that person's editor opens on mount.
import EntityModifyNotes from "../../components/forms/EntityModifyNotes";
import {
  applyMyRating,
  useFormRatingSaver,
} from "../../api/mutations/useMyRatingMutations";
import { usePageTitle } from "../../contexts/PageTitleContext";
import { CONTENT_RATING_NORMAL } from "../../config/fieldOptions";
import { editorTitle } from "../../lib/pageTitle";
import { useEffect, useMemo, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";

import PersonSubTabBar, { ALL_PEOPLE_TAB } from "../../components/forms/PersonSubTabBar";
import ScopeChips from "../../components/forms/ScopeChips";
import { toggleIn } from "../../lib/entityScopes";
import { PersonFields, useRoleScopes } from "../add-tabs/PersonAddTab";
import { endpoints } from "../../api/endpoints";
import { fetchJson, jsonBody } from "../../api/client";
import { savePersonLabels, withNsfw } from "../../components/forms/ContentLabelPicker";
import { useToast } from "../../hooks/useToast";
import SaveAndReplaceButtons from "../../components/forms/SaveAndReplaceButtons";
import { runEntityAutofill, showEntitySaveToast } from "../../lib/enrich";
import { PERSON_NAME_FIELDS } from "../../lib/naming";

function cleanString(str) {
  return (str || "").toLowerCase().replace(/[\s\p{P}\p{S}]/gu, "");
}

function personToForm(p) {
  return {
    name_en: p.name_en || "",
    name_cn: p.name_cn || "",
    name_jp: p.name_jp || "",
    name_alt: p.name_alt || "",
    display_name_field: p.display_name_field || "",
    gender: p.gender || "",
    photo_file: p.photo_file || "",
    photo_focus: p.photo_focus || null,
    mal_link: p.mal_link || "",
    anilist_link: p.anilist_link || "",
    imdb_link: p.imdb_link || "",
    twitter_link: p.twitter_link || "",
    ig_link: p.ig_link || "",
    pixiv_link: p.pixiv_link || "",
    affiliations: p.affiliations || [],
    content_rating: p.content_rating || CONTENT_RATING_NORMAL,
    content_labels: (p.content_labels || []).map((label) => label.key),
    // The viewer's own, not a column: PUT /api/me/ratings on save.
    my_rating: p.my_rating || "",
    photo_fallback_entry_id: p.photo_fallback_entry_id || null,
  };
}

export default function PersonModifyTab({ initialId = null } = {}) {
  const { showToast } = useToast();
  const queryClient = useQueryClient();
  const legalScopes = useRoleScopes();

  const [subTab, setSubTab] = useState(ALL_PEOPLE_TAB.key);
  const allPeople = subTab === ALL_PEOPLE_TAB.key;
  const [search, setSearch] = useState("");
  // Which media-type scopes of the sub-tab's role the grid is narrowed to.
  // Empty means "any scope" - the filter starts off, so the grid still lists
  // everyone holding the role up front.
  const [scopes, setScopes] = useState([]);
  const [selectedId, setSelectedId] = useState(null);
  // The record's name as last loaded or saved - the tab title. Not the
  // form's, so the tab does not change while a name is being typed.
  const [savedName, setSavedName] = useState(null);
  usePageTitle(selectedId ? editorTitle(savedName) : null);
  const saveFormRating = useFormRatingSaver();
  const [personForm, setPersonForm] = useState(null);
  const [roles, setRoles] = useState([]);
  const [submitting, setSubmitting] = useState(false);

  // Filtered by the sub-tab's role, which is what makes the sub-tab useful on
  // a list of several hundred people; the All tab sends no role and so also
  // lists people holding no type. The FORM below still edits every type they
  // hold - a person is one row.
  const { data: people = [], isLoading } = useQuery({
    queryKey: ["people-admin", subTab],
    queryFn: () =>
      fetchJson(endpoints.person.list(allPeople ? "" : `role=${subTab}`)),
    staleTime: 10_000,
  });

  const upf = (k, v) => setPersonForm((p) => ({ ...p, [k]: v }));

  // The scopes this role may be held in. A role with one legal scope (producer,
  // composer) gets no filter row at all - every person listed is in it. All
  // is not a role, so it has none either.
  const scopeChoices = allPeople ? [] : legalScopes[subTab] || [];

  // Everyone holding the sub-tab's role is listed up front, the way the System
  // Option tab lists a category's values - an admin should not have to already
  // know the name to reach the record. The search box filters that grid in
  // place, across all four name fields rather than just whichever one
  // display_name_field points at: looking someone up by their Japanese name
  // must work even when English is the configured display name.
  const filtered = useMemo(() => {
    const q = cleanString(search);
    // Scope filtering is OR, not AND: a person shown for {anime, anime-movie}
    // only has to be in scope for one of them, because a director scoped to
    // anime alone is still an anime director. Done here rather than through
    // the endpoint's ?scope= (which takes one value) - the list already
    // carries every (role, scope) row each person holds.
    const inScope =
      scopes.length === 0
        ? people
        : people.filter((p) =>
            (p.roles || []).some(
              (r) => r.role === subTab && scopes.includes(r.scope),
            ),
          );
    const matched = q
      ? inScope.filter((p) =>
          PERSON_NAME_FIELDS.some(
            ({ field }) => p[field] && cleanString(p[field]).includes(q),
          ),
        )
      : inScope;
    return [...matched].sort((a, b) =>
      (a.display_name || "").localeCompare(b.display_name || ""),
    );
  }, [people, search, scopes, subTab]);

  function loadPerson(systemId) {
    return fetchJson(endpoints.person.detail(systemId))
      .then((fresh) => {
        setSelectedId(fresh.system_id);
        setPersonForm(personToForm(fresh));
        setSavedName(fresh.display_name);
        // Every (role, scope) they hold, from the same response - the form
        // edits the whole set, because PUT replaces it.
        setRoles(fresh.roles || []);
      })
      .catch(() => showToast("error", "Failed to load person."));
  }

  function selectPerson(person) {
    loadPerson(person.system_id);
  }

  useEffect(() => {
    if (initialId) loadPerson(initialId);
    // Mount only: the deep link opens one editor, once.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  function closeEditor() {
    setSelectedId(null);
    setPersonForm(null);
    setRoles([]);
  }

  const hasAnyName = personForm
    ? PERSON_NAME_FIELDS.some(({ field }) => personForm[field]?.trim())
    : false;

  // "Save" (`replace` false) saves the edit and fetches nothing; "Save &
  // Replace" then runs POST /api/person/{id}/autofill - MAL, then TMDB,
  // blank columns only - and the form takes what it wrote.
  async function handleSave(e, { replace = true } = {}) {
    e.preventDefault();
    if (submitting || !selectedId || !hasAnyName) return;
    setSubmitting(true);
    try {
      const updated = await fetchJson(endpoints.person.update(selectedId), {
        method: "PUT",
        ...jsonBody({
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
          photo_fallback_entry_id: personForm.photo_fallback_entry_id || null,
          content_rating: personForm.content_rating || CONTENT_RATING_NORMAL,
          // PUT replaces the whole role set, so this must be every type the
          // person holds, not just the sub-tab's one.
          roles,
          // Replaced whole too; the studios this editor cannot see are kept.
          studio_ids: (personForm.affiliations || []).map((s) => s.system_id),
        }),
      });
      await queryClient.invalidateQueries({ queryKey: ["people-admin"] });
      // The rating after the person: `updated` carries the stored one, so
      // only a change is sent.
      const savedRating = await saveFormRating(
        "person", selectedId, personForm, updated, "Person",
      );
      const rated = savedRating ? applyMyRating(updated, savedRating) : updated;
      // The labels last: they are the one write that can hide the person
      // from this session. The person saved either way, so a failure here
      // says so rather than undoing the rest.
      const labelKeys = withNsfw(personForm.content_labels || []);
      try {
        await savePersonLabels(selectedId, labelKeys);
      } catch {
        showToast("error", "Person saved, but its content labels failed to save.");
      }
      const result = replace ? await runEntityAutofill("person", selectedId) : null;
      const shown = result?.entity ?? rated;
      setPersonForm({ ...personToForm(shown), content_labels: labelKeys });
      setSavedName(shown.display_name);
      // Back to the top: the toast renders at the top of the page and
      // the form is long enough to have scrolled it out of sight.
      window.scrollTo(0, 0);
      showEntitySaveToast(showToast, "Person", result);
    } catch (err) {
      showToast("error", err.message || "Update failed.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="space-y-4">
      {!selectedId && (
        <>
          <PersonSubTabBar
            withAll
            active={subTab}
            onSelect={(key) => {
              setSubTab(key);
              setSearch("");
              // The scopes are the previous role's - "movie" means nothing to
              // an author - so a sub-tab switch clears them.
              setScopes([]);
            }}
          />
          <div className="bg-surface rounded-2xl border border-border shadow-sm p-4 space-y-3">
            <ScopeChips
              choices={scopeChoices}
              selected={scopes}
              onToggle={(scope) => setScopes((prev) => toggleIn(prev, scope))}
            />
            <div className="relative">
              <i className="fas fa-search absolute left-3 top-1/2 -translate-y-1/2 text-text-faint text-sm"></i>
              <input
                className="w-full border border-border rounded-xl pl-9 pr-4 py-2.5 text-sm font-medium focus:outline-none focus:ring-2 focus:ring-brand"
                placeholder="Search people to modify..."
                value={search}
                onChange={(e) => setSearch(e.target.value)}
              />
            </div>
          </div>

          {filtered.length > 0 && (
            <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 gap-2">
              {filtered.map((p) => (
                <button
                  key={p.system_id}
                  type="button"
                  onClick={() => selectPerson(p)}
                  className="text-left px-3 py-2.5 bg-surface border border-border rounded-xl text-sm font-medium text-text-muted hover:border-brand hover:text-brand hover:bg-brand-soft transition shadow-sm truncate"
                >
                  {p.display_name}
                </button>
              ))}
            </div>
          )}

          {!isLoading && people.length === 0 && (
            <p className="text-sm text-text-faint italic">
              {allPeople ? "There are no people yet." : "Nobody holds this type yet."}
            </p>
          )}
          {!isLoading && people.length > 0 && filtered.length === 0 && (
            <p className="text-sm text-text-faint italic">
              {search
                ? allPeople
                  ? "Nobody matches that name."
                  : "Nobody with this type matches that name."
                : "Nobody holds this type in the selected scopes."}
            </p>
          )}
        </>
      )}

      {selectedId && personForm && (
        <form onSubmit={handleSave} className="space-y-4">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={closeEditor}
              className="flex items-center gap-1.5 px-3 py-1.5 border border-border rounded-lg text-sm font-bold text-text-muted hover:bg-surface-2 transition shrink-0"
            >
              <i className="fas fa-arrow-left text-xs"></i> Back
            </button>
            <span className="font-mono text-xs text-text-faint bg-surface-2 px-2 py-1 rounded truncate">
              {selectedId}
            </span>
          </div>

          <div className="bg-surface rounded-2xl border border-border shadow-sm p-6">
            <PersonFields
              personForm={personForm}
              upf={upf}
              roles={roles}
              setRoles={setRoles}
              legalScopes={legalScopes}
              ownerId={selectedId}
            />
          </div>

          <SaveAndReplaceButtons
            submitting={submitting}
            disabled={!hasAnyName}
            onSave={handleSave}
          />
        </form>
      )}

      {/* The record's notes. Outside the form: each row saves on its own. */}
      {selectedId && personForm && (
        <EntityModifyNotes ownerType="person" ownerId={selectedId} />
      )}
    </div>
  );
}
