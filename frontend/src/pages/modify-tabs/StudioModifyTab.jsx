// Frontend: modify tab page file for StudioModifyTab.
//
// Self-contained, like QuoteManageTab/MemeManageTab: owns its own fetch,
// picker and save state instead of hooking into Modify.jsx's per-type
// form/search/save machinery (which is built around the media-entry and
// collection/franchise/series shapes, not a public entity like Studio).
// Reuses StudioFields from StudioAddTab so the input markup isn't
// duplicated - see the comment on that export.
//
// `initialId` is a deep link's id (/modify?id=<system_id>&type=studio, the
// detail page's Edit button): that studio's editor opens on mount.
import EntityModifyNotes from "../../components/forms/EntityModifyNotes";
import RelatedRecords from "../../components/info/RelatedRecords";
import { CONTENT_RATING_NORMAL } from "../../config/fieldOptions";
import { useViewScope } from "../../hooks/useViewScope";
import { invalidateRatingReads, ratingSaveExtra } from "../../lib/recordRating";
import { usePageTitle } from "../../contexts/PageTitleContext";
import { editorTitle } from "../../lib/pageTitle";
import { useEffect, useMemo, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { StudioFields } from "../add-tabs/StudioAddTab";
import ScopeChips from "../../components/forms/ScopeChips";
import { inAnyScope, scopeChoices, toggleIn } from "../../lib/entityScopes";
import { endpoints } from "../../api/endpoints";
import { fetchJson, jsonBody } from "../../api/client";
import { useToast } from "../../hooks/useToast";
import SaveAndReplaceButtons from "../../components/forms/SaveAndReplaceButtons";
import { runEntityAutofill, showEntitySaveToast } from "../../lib/enrich";
import { STUDIO_NAME_FIELDS, displayStudioName } from "../../lib/naming";
import { countriesPayload, countriesToForm } from "../../lib/countries";

function cleanString(str) {
  return (str || "").toLowerCase().replace(/[\s\p{P}\p{S}]/gu, "");
}

function studioLabel(s) {
  return s.display_name || displayStudioName(s) || "";
}

function studioToForm(s) {
  return {
    name_en: s.name_en || "",
    name_cn: s.name_cn || "",
    name_jp: s.name_jp || "",
    name_alt: s.name_alt || "",
    display_name_field: s.display_name_field || "",
    logo_file: s.logo_file || "",
    logo_focus: s.logo_focus || null,
    // No seed: no country is a value the admin can choose, and a seed here
    // would be written back on the next save of any field.
    countries: countriesToForm(s.countries),
    website_url: s.website_url || "",
    founded_date: s.founded_date || "",
    defunct_date: s.defunct_date || "",
    mal_id: s.mal_id ?? "",
    mal_link: s.mal_link || "",
    anilist_link: s.anilist_link || "",
    igdb_link: s.igdb_link || "",
    content_rating: s.content_rating || CONTENT_RATING_NORMAL,
    // The viewer's own, not a column: sent under the save's `rating`.
    my_rating: s.my_rating || "",
  };
}

export default function StudioModifyTab({ initialId = null } = {}) {
  const { showToast } = useToast();
  const queryClient = useQueryClient();

  const [search, setSearch] = useState("");
  // Which scopes the grid is narrowed to - the media types it is credited on - a studio stores no scope of its own. Empty means any scope.
  const [scopes, setScopes] = useState([]);
  const [selectedId, setSelectedId] = useState(null);
  // The record's name as last loaded or saved - the tab title. Not the
  // form's, so the tab does not change while a name is being typed.
  const [savedName, setSavedName] = useState(null);
  usePageTitle(selectedId ? editorTitle(savedName) : null);
  const { ownData } = useViewScope();
  const [studioForm, setStudioForm] = useState(null);
  // The studio as last loaded or saved: what the form's rating change is
  // measured against.
  const [loaded, setLoaded] = useState(null);
  // The Related box as the Save sends it: null until the box changes; the
  // box is remounted (relatedKey) after a save to read the stored list.
  const [relatedDraft, setRelatedDraft] = useState(null);
  const [relatedKey, setRelatedKey] = useState(0);
  const [submitting, setSubmitting] = useState(false);

  const { data: studios = [], isLoading } = useQuery({
    queryKey: ["studios-admin"],
    queryFn: () => fetchJson(endpoints.studio.list()),
    staleTime: 10_000,
  });

  const usf = (k, v) => setStudioForm((p) => ({ ...p, [k]: v }));

  // Every studio is listed up front, the way the System Option tab lists a
  // category's values - an admin should not have to already know the name to
  // reach the record. The search box filters that grid in place, across all
  // four name fields rather than just whichever one display_name_field points
  // at: looking a studio up by its Japanese name must work even when English
  // is the configured display name.
  const filtered = useMemo(() => {
    const q = cleanString(search);
    const inScope = studios.filter((r) => inAnyScope(r, scopes));
    const matched = q
      ? inScope.filter((s) =>
          STUDIO_NAME_FIELDS.some(
            ({ field }) => s[field] && cleanString(s[field]).includes(q),
          ),
        )
      : inScope;
    return [...matched].sort((a, b) =>
      studioLabel(a).localeCompare(studioLabel(b)),
    );
  }, [studios, search, scopes]);

  function loadStudio(systemId) {
    return fetchJson(endpoints.studio.detail(systemId))
      .then((fresh) => {
        setSelectedId(fresh.system_id);
        setRelatedDraft(null);
        setLoaded(fresh);
        setStudioForm(studioToForm(fresh));
        setSavedName(studioLabel(fresh));
      })
      .catch(() => showToast("error", "Failed to load studio."));
  }

  function selectStudio(studio) {
    loadStudio(studio.system_id);
  }

  useEffect(() => {
    if (initialId) loadStudio(initialId);
    // Mount only: the deep link opens one editor, once.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  function closeEditor() {
    setSelectedId(null);
    setStudioForm(null);
    setLoaded(null);
    setRelatedDraft(null);
  }

  const hasAnyName = studioForm
    ? STUDIO_NAME_FIELDS.some(({ field }) => studioForm[field]?.trim())
    : false;

  // "Save" (`replace` false) saves the edit and fetches nothing; "Save &
  // Replace" then runs POST /api/studio/{id}/autofill - blank columns
  // only - and the form takes what it wrote.
  async function handleSave(e, { replace = true } = {}) {
    e.preventDefault();
    if (submitting || !selectedId || !hasAnyName) return;
    setSubmitting(true);
    try {
      const rating = ratingSaveExtra("studio", studioForm, loaded, ownData);
      const updated = await fetchJson(endpoints.studio.update(selectedId), {
        method: "PUT",
        ...jsonBody({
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
          // No igdb_id: the server keeps the one the studio holds while the
          // link is unchanged, and derives it from an API link.
          igdb_link: studioForm.igdb_link?.trim() || null,
          content_rating: studioForm.content_rating || CONTENT_RATING_NORMAL,
          // The editor's rating, in the same request and commit.
          ...rating,
          // The related companies, whole, when the box changed.
          ...(relatedDraft !== null ? { related: relatedDraft } : {}),
        }),
      });
      await queryClient.invalidateQueries({ queryKey: ["studios-admin"] });
      if (rating.rating) invalidateRatingReads(queryClient, "studio");
      const result = replace ? await runEntityAutofill("studio", selectedId) : null;
      const shown = result?.entity ?? updated;
      setLoaded(shown);
      if (relatedDraft !== null) {
        setRelatedDraft(null);
        setRelatedKey((k) => k + 1);
      }
      setStudioForm(studioToForm(shown));
      setSavedName(studioLabel(shown));
      // Back to the top: the toast renders at the top of the page and
      // the form is long enough to have scrolled it out of sight.
      window.scrollTo(0, 0);
      showEntitySaveToast(showToast, "Studio", result);
    } catch (err) {
      showToast("error", err.message || "Update failed.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="space-y-4">
      {!selectedId && (
        <div className="space-y-4">
          <div className="bg-surface rounded-2xl border border-border shadow-sm p-4 space-y-3">
            <ScopeChips
              choices={scopeChoices(studios)}
              selected={scopes}
              onToggle={(scope) => setScopes((prev) => toggleIn(prev, scope))}
            />
            <div className="relative">
              <i className="fas fa-search absolute left-3 top-1/2 -translate-y-1/2 text-text-faint text-sm"></i>
              <input
                className="w-full border border-border rounded-xl pl-9 pr-4 py-2.5 text-sm font-medium focus:outline-none focus:ring-2 focus:ring-brand"
                placeholder="Search studios to modify..."
                value={search}
                onChange={(e) => setSearch(e.target.value)}
              />
            </div>
          </div>

          {filtered.length > 0 && (
            <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 gap-2">
              {filtered.map((s) => (
                <button
                  key={s.system_id}
                  type="button"
                  onClick={() => selectStudio(s)}
                  className="text-left px-3 py-2.5 bg-surface border border-border rounded-xl text-sm font-medium text-text-muted hover:border-brand hover:text-brand hover:bg-brand-soft transition shadow-sm truncate"
                >
                  {studioLabel(s)}
                </button>
              ))}
            </div>
          )}

          {!isLoading && studios.length === 0 && (
            <p className="text-sm text-text-faint italic">No studios yet.</p>
          )}
          {!isLoading && studios.length > 0 && filtered.length === 0 && (
            <p className="text-sm text-text-faint italic">
              {search
                ? "No studio matches that name."
                : "No studio is in the selected scopes."}
            </p>
          )}
        </div>
      )}

      {selectedId && studioForm && (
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
            <StudioFields
              studioForm={studioForm}
              usf={usf}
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

      {/* The detail page's Related box, sent by the form's Save in its one
          request (onChange); nothing is written before. */}
      {selectedId && studioForm && (
        <RelatedRecords
          key={`${selectedId}:${relatedKey}`}
          type="studio"
          recordId={selectedId}
          isAdmin
          onChange={setRelatedDraft}
        />
      )}

      {/* The record's notes. Outside the form: each row saves on its own. */}
      {selectedId && studioForm && (
        <EntityModifyNotes ownerType="studio" ownerId={selectedId} />
      )}
    </div>
  );
}
