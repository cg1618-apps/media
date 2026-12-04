// Frontend: add tab page file for MovieAddTab.
//
// Two boxes at the top, as on every media tab: EntryAutofillSearch copies
// fields from a movie already in the catalogue, and the TMDB search under it
// links the new entry to its IMDb id. Below them sit the lineage pickers and
// the form body, both exported for MovieModifyTab, so the two pages render
// one definition of the movie form and differ only in the wrapper.
import CoverFields from "../../components/forms/CoverFields";
import EntryAutofillSearch from "../../components/forms/EntryAutofillSearch";
import EntryNameFields from "../../components/forms/EntryNameFields";
import ExternalSearchBox from "../../components/forms/ExternalSearchBox";
import FamilyLineageFields from "../../components/forms/FamilyLineageFields";
import GenreLabelFields from "../../components/forms/GenreLabelFields";
import MultiSelect from "../../components/forms/MultiSelect";
import ReleaseDateInput from "../../components/forms/ReleaseDateInput";
import SourcesEditor from "../../components/forms/SourcesEditor";
import { Field, SectionHeader, inputCls, selectCls } from "../../components/forms/FormField";
import StatusOptions from "../../components/ui/StatusOptions";
import { getDisplayName, getSourceValues, parseTypes } from "../../utils/media";
import {
  FILM_RELEASE_STATUSES,
  FILM_WATCHING_STATUSES,
  IS_MAIN,
  MOVIE_TYPES,
  MY_RATINGS,
} from "../../config/fieldOptions";
import { endpoints } from "../../api/endpoints";
import OffListOption from "../../components/ui/OffListOption";

export { defaultMovie } from "../../config/formFactories";

const row2 = "grid grid-cols-1 md:grid-cols-2 gap-4";

/**
 * Every field below the franchise/series pickers, shared verbatim by the
 * Modify tab. `ownerId` is the movie's id on Modify and absent on Add - the
 * only difference between the two pages inside the body (cover attachment
 * and TagReplace's "this entry").
 */
export function MovieFormBody({ f, u, sources, ownerId }) {
  const choice = (key, label, options) => (
    <Field markKey={key} label={label}>
      <select
        className={selectCls}
        aria-label={label}
        value={f[key] ?? ""}
        onChange={(e) => u(key, e.target.value)}
      >
        <option value="">—</option>
        <OffListOption owner="movie" field={key} options={options} value={f[key]} />
        {options.map((v) => (
          <option key={v} value={v}>
            {v}
          </option>
        ))}
      </select>
    </Field>
  );

  return (
    <>
      <EntryNameFields f={f} u={u} prefix="movie" label="Movie" names={["cn", "en", "alt"]} />

      <SectionHeader icon="fa-star" title="Scores" />
      <div className={row2}>
        <Field markKey="imdb_rating" label="IMDb Rating" hint="e.g. 9.2">
          <input
            className={inputCls}
            type="number"
            step="0.1"
            min="0"
            max="10"
            aria-label="IMDb Rating"
            value={f.imdb_rating ?? ""}
            onChange={(e) => u("imdb_rating", e.target.value)}
            placeholder="9.2"
          />
        </Field>
      </div>

      <SectionHeader icon="fa-chart-bar" title="My Tracker" />
      <div className={row2}>
        <Field markKey="watching_status" label="Watching Status">
          <select
            className={selectCls}
            aria-label="Watching Status"
            value={f.watching_status ?? ""}
            onChange={(e) => u("watching_status", e.target.value)}
          >
            <StatusOptions statuses={FILM_WATCHING_STATUSES} value={f.watching_status} />
          </select>
        </Field>
        {choice("my_rating", "My Rating", MY_RATINGS)}
      </div>
      <div className={row2}>
        <Field markKey="time_fin" label="Paused at">
          <input
            className={inputCls}
            type="text"
            aria-label="Paused at"
            value={f.time_fin ?? ""}
            onChange={(e) => u("time_fin", e.target.value)}
            placeholder="1:10:00"
          />
        </Field>
      </div>

      <SectionHeader icon="fa-info-circle" title="Information" />
      <div className={row2}>
        {choice("is_main", "Main / Spinoff", IS_MAIN)}
        {choice("movie_type", "Movie Type", MOVIE_TYPES)}
      </div>
      <div className={row2}>
        {choice("release_status", "Release Status", FILM_RELEASE_STATUSES)}
        <Field markKey="length_min" label="Runtime (min)">
          <input
            className={inputCls}
            type="number"
            min="0"
            aria-label="Runtime (min)"
            value={f.length_min ?? ""}
            onChange={(e) => u("length_min", e.target.value)}
            placeholder="120"
          />
        </Field>
      </div>
      <div className={row2}>
        <ReleaseDateInput markKey="release_date_tw"
          label="Release Date TW"
          value={f.release_date_tw}
          onChange={(v) => u("release_date_tw", v)}
        />
        <ReleaseDateInput markKey="release_date_usa"
          label="Release Date USA"
          value={f.release_date_usa}
          onChange={(v) => u("release_date_usa", v)}
        />
      </div>

      <GenreLabelFields
        mediaType="movie"
        values={f}
        onChange={u}
        sources={sources}
        franchiseId={f.franchise_id}
        seriesId={f.series_id}
        entryId={ownerId}
      />

      <SectionHeader icon="fa-pen-nib" title="Production" />
      <div className={row2}>
        <Field markKey="director" label="Director">
          <MultiSelect
            options={getSourceValues(sources, {
              kind: "person",
              role: "director",
              scope: "non_anime",
            })}
            value={f.director ?? ""}
            onChange={(v) => u("director", v)}
            placeholder="Select or type director..."
          />
        </Field>
      </div>

      <SectionHeader icon="fa-external-link-alt" title="Links & Sources" />
      <div className={row2}>
        <Field markKey="imdb_id" label="IMDb ID" hint="Full IMDb ID (e.g. tt1234567)">
          <input
            className={inputCls}
            type="text"
            aria-label="IMDb ID"
            value={f.imdb_id ?? ""}
            onChange={(e) => u("imdb_id", e.target.value)}
            placeholder="tt1234567"
          />
        </Field>
        <Field markKey="imdb_link" label="IMDb Link">
          <input
            className={inputCls}
            type="url"
            aria-label="IMDb Link"
            value={f.imdb_link ?? ""}
            onChange={(e) => u("imdb_link", e.target.value)}
            placeholder="https://www.imdb.com/title/tt..."
          />
        </Field>
      </div>
      <div className={row2}>
        {/* Labelled Exclusive Source on movie only; the key is original_source. */}
        <Field markKey="original_source" label="Exclusive Source">
          <MultiSelect
            options={getSourceValues(sources, {
              kind: "option",
              category: "Platform",
              scope: "movie",
              usage: "origin",
            })}
            value={f.original_source ?? ""}
            onChange={(v) => u("original_source", v)}
            placeholder="Select exclusive platform(s)..."
          />
        </Field>
      </div>
      <SourcesEditor
        value={f.sources}
        onChange={(rows) => u("sources", rows)}
        mediaType="movie"
        sources={sources}
      />

      <CoverFields f={f} u={u} ownerType="movie" ownerId={ownerId} />
    </>
  );
}

/** Movie franchises, or untyped ones - a franchise of any other type is not offered. */
const acceptsMovieFranchise = (type) => !type || parseTypes(type).includes("Movie");

/** The franchise and series pickers, shared by both movie tabs. */
export function MovieLineageFields({
  f,
  u,
  allFranchises,
  seriesItemsForMovie,
  franchiseCollections,
}) {
  return (
    <FamilyLineageFields
      f={f}
      u={u}
      accepts={acceptsMovieFranchise}
      allFranchises={allFranchises}
      seriesItems={seriesItemsForMovie}
      franchiseCollections={franchiseCollections}
    />
  );
}

export default function MovieAddTab({
  franchiseCollections,
  mf,
  umf,
  allMovies,
  moviesLoading = false,
  applyMovieEntryAutofill,
  applyTmdbPick,
  allFranchises,
  seriesItemsForMovie,
  sources,
}) {
  return (
    <div className="bg-surface rounded-2xl border border-border shadow-sm p-6 space-y-2">
      <EntryAutofillSearch
        items={allMovies}
        names={(m) => [m.movie_name_en, m.movie_name_cn, m.movie_name_alt]}
        title={(m) => getDisplayName(m, "movie")}
        franchises={allFranchises}
        badge={(m) => m.movie_type}
        onPick={applyMovieEntryAutofill}
        loading={moviesLoading}
      />
      <ExternalSearchBox
        source="TMDB"
        searchUrl={endpoints.movie.searchTmdb}
        onPick={applyTmdbPick}
        hint="A pick looks up the IMDb id TMDB holds for it; the entry is keyed by IMDb."
      />
      <SectionHeader icon="fa-tag" title="Titles & Naming" />
      <MovieLineageFields
        f={mf}
        u={umf}
        allFranchises={allFranchises}
        seriesItemsForMovie={seriesItemsForMovie}
        franchiseCollections={franchiseCollections}
      />
      <MovieFormBody f={mf} u={umf} sources={sources} />
    </div>
  );
}
