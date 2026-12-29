// Frontend: add tab page file for AnimeMovieAddTab.
//
// AnimeMovieFormBody and AnimeMovieLineageFields are the whole anime movie
// form, shared verbatim by AnimeMovieModifyTab, so the two pages lay out the
// same fields in the same order (the detail page's). The Add wrapper adds only
// the two search boxes on top: EntryAutofillSearch copies fields from an anime
// movie already in the catalogue, the MAL search links the new entry to its
// MAL record. An anime movie has a franchise but no series.
import CastEditor from "../../components/forms/CastEditor";
import { MarkableBlock } from "../../components/forms/FieldMark";
import CoverFields from "../../components/forms/CoverFields";
import EntryAutofillSearch from "../../components/forms/EntryAutofillSearch";
import EntryNameFields from "../../components/forms/EntryNameFields";
import ExternalSearchBox from "../../components/forms/ExternalSearchBox";
import FamilyLineageFields from "../../components/forms/FamilyLineageFields";
import GenreLabelFields from "../../components/forms/GenreLabelFields";
import MalAnilistScores from "../../components/forms/MalAnilistScores";
import MultiSelect from "../../components/forms/MultiSelect";
import ReleaseDateInput from "../../components/forms/ReleaseDateInput";
import SourcesEditor from "../../components/forms/SourcesEditor";
import {
  Field,
  SectionHeader,
  inputCls,
  selectCls,
} from "../../components/forms/FormField";
import { getDisplayName, getSourceValues, parseTypes } from "../../utils/media";
import { getIdleSourceValues } from "../../lib/formatters";
import {
  ANIME_MOVIE_ONA,
  ANIME_MOVIE_RELEASE_TYPES,
  FILM_RELEASE_STATUSES,
  FILM_WATCHING_STATUSES,
  MY_RATINGS,
} from "../../config/fieldOptions";
import StatusOptions from "../../components/ui/StatusOptions";
import { endpoints } from "../../api/endpoints";
import ExclusiveSourceHint from "../../components/forms/ExclusiveSourceHint";
import { useSetExclusiveSource } from "../../hooks/useSetExclusiveSource";
import OffListOption from "../../components/ui/OffListOption";

export { defaultAnimeMovie } from "../../config/formFactories";

const ROW2 = "grid grid-cols-1 md:grid-cols-2 gap-4";
const ROW3 = "grid grid-cols-1 md:grid-cols-3 gap-4";

/**
 * Switches the form's release type. An ONA has one release date, held in
 * both columns, so switching to ONA makes them one: JP is kept, and TW is
 * used only when JP is blank.
 */
export function setReleaseType(f, u, value) {
  u("release_type", value);
  if (value !== ANIME_MOVIE_ONA) return;
  const date = f.release_date_jp || f.release_date_tw || "";
  u("release_date_jp", date);
  u("release_date_tw", date);
}

/**
 * Every field below the franchise picker. `f` is the form state and `u` its
 * updater; `ownerId` is the entry's id on Modify and absent on Add - the only
 * difference between the two pages inside the body.
 */
export function AnimeMovieFormBody({ f, u, sources, ownerId }) {
  const setExclusiveSource = useSetExclusiveSource(f, u);
  const select = (key, label, options) => (
    <Field markKey={key} label={label}>
      <select
        className={selectCls}
        aria-label={label}
        value={f[key] ?? ""}
        onChange={(e) => u(key, e.target.value)}
      >
        <option value="">—</option>
        <OffListOption owner="anime-movie" field={key} options={options} value={f[key]} />
        {options.map((v) => (
          <option key={v} value={v}>
            {v}
          </option>
        ))}
      </select>
    </Field>
  );
  const tags = (key, label, source, placeholder, attrs) => (
    <Field markKey={key} label={label}>
      <MultiSelect
        options={getSourceValues(sources, source)}
        value={f[key]}
        onChange={(v) => u(key, v)}
        placeholder={placeholder}
        {...attrs}
      />
    </Field>
  );

  return (
    <>
      <EntryNameFields f={f} u={u} prefix="anime_movie" label="Anime Movie" />

      <MalAnilistScores f={f} u={u} />

      <SectionHeader icon="fa-chart-bar" title="My Tracker" />
      <div className={ROW3}>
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
        {select("my_rating", "My Rating", MY_RATINGS)}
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
      <div className={ROW3}>
        {select("release_status", "Release Status", FILM_RELEASE_STATUSES)}
        <Field markKey="release_type" label="Release Type">
          <select
            className={selectCls}
            aria-label="Release Type"
            value={f.release_type ?? ""}
            onChange={(e) => setReleaseType(f, u, e.target.value)}
          >
            <OffListOption options={ANIME_MOVIE_RELEASE_TYPES} value={f.release_type} />
            {ANIME_MOVIE_RELEASE_TYPES.map((v) => (
              <option key={v} value={v}>
                {v}
              </option>
            ))}
          </select>
        </Field>
        <Field markKey="length_min" label="Runtime (min)">
          <input
            className={inputCls}
            type="number"
            min="0"
            aria-label="Runtime (min)"
            value={f.length_min ?? ""}
            onChange={(e) => u("length_min", e.target.value)}
            placeholder="e.g. 120"
          />
        </Field>
      </div>
      <div className={ROW2}>
        {f.release_type === ANIME_MOVIE_ONA ? (
          // One date, written to both columns.
          <ReleaseDateInput markKey="release_date_jp"
            label="Release Date"
            value={f.release_date_jp || f.release_date_tw}
            onChange={(v) => {
              u("release_date_jp", v);
              u("release_date_tw", v);
            }}
          />
        ) : (
          <>
            <ReleaseDateInput markKey="release_date_jp"
              label="Release Date JP"
              value={f.release_date_jp}
              onChange={(v) => u("release_date_jp", v)}
            />
            <ReleaseDateInput markKey="release_date_tw"
              label="Release Date TW"
              value={f.release_date_tw}
              onChange={(v) => u("release_date_tw", v)}
            />
          </>
        )}
      </div>

      <GenreLabelFields
        mediaType="anime-movie"
        values={f}
        onChange={u}
        sources={sources}
        franchiseId={f.franchise_id}
        entryId={ownerId}
      />

      <SectionHeader icon="fa-pen-nib" title="Production" />
      <div className={ROW2}>
        {tags("studio", "Studio", { kind: "studio" }, "Select studio...", {
          idleOptions: getIdleSourceValues(sources, { kind: "studio" }),
        })}
        {tags(
          "distributor_tw",
          "Distributor TW",
          { kind: "publisher", scope: "anime-movie" },
          "Select distributor...",
          { limit: null },
        )}
      </div>
      <div className={ROW2}>
        {tags(
          "director",
          "Director",
          { kind: "person", role: "director", scope: "anime-movie" },
          "Select director...",
        )}
      </div>

      {/* Cast: character/seiyuu/role rows, saved separately via
          PUT /api/casting/anime-movie/{id} - never part of the entry
          payload. */}
      <SectionHeader icon="fa-users" title="Cast" />
      <MarkableBlock markKey="cast">
        <CastEditor
          mediaType="anime-movie"
          franchiseId={f.franchise_id}
          malLink={f.mal_link}
          entryId={ownerId}
          value={f.cast}
          onChange={(rows) => u("cast", rows)}
        />
      </MarkableBlock>

      <SectionHeader icon="fa-external-link-alt" title="Links & Sources" />
      <div className={ROW2}>
        <Field markKey="mal_id" label="MAL ID">
          <input
            className={inputCls}
            type="number"
            aria-label="MAL ID"
            value={f.mal_id ?? ""}
            onChange={(e) => u("mal_id", e.target.value)}
            placeholder="e.g. 5114"
          />
        </Field>
        <Field markKey="mal_link" label="MAL Link">
          <input
            className={inputCls}
            type="url"
            aria-label="MAL Link"
            value={f.mal_link ?? ""}
            onChange={(e) => u("mal_link", e.target.value)}
            placeholder="https://myanimelist.net/anime/..."
          />
        </Field>
      </div>
      <div className={ROW2}>
        {tags(
          "exclusive_source",
          "Exclusive Source",
          {
            kind: "option",
            category: "Platform",
            scope: "anime-movie",
            usage: "origin",
          },
          "Select exclusive platform...",
          { limit: null, max: 1, onChange: setExclusiveSource },
        )}
      </div>
      <ExclusiveSourceHint form={f} />
      <SourcesEditor
        value={f.sources}
        onChange={(rows) => u("sources", rows)}
        mediaType="anime-movie"
        sources={sources}
      />

      <CoverFields f={f} u={u} ownerType="anime-movie" ownerId={ownerId} />
    </>
  );
}

/** An anime movie sits in an `Anime Movie` franchise or an untyped one. */
const acceptsAnimeMovieFranchise = (type) =>
  !type || parseTypes(type).includes("Anime Movie");

/** The franchise picker, shared by both anime movie tabs. There is no
 *  Series picker. */

export function AnimeMovieLineageFields({ f, u, allFranchises, franchiseCollections }) {
  return (
    <FamilyLineageFields
      f={f}
      u={u}
      accepts={acceptsAnimeMovieFranchise}
      allFranchises={allFranchises}
      franchiseCollections={franchiseCollections}
    />
  );
}

export default function AnimeMovieAddTab({
  franchiseCollections,
  amf,
  uam,
  allAnimeMovies,
  animeMoviesLoading = false,
  applyAnimeMovieEntryAutofill,
  applyMalPick,
  allFranchises,
  sources,
}) {
  return (
    <div className="bg-surface rounded-2xl border border-border shadow-sm p-6 space-y-2">
      <EntryAutofillSearch
        items={allAnimeMovies}
        names={(m) => [
          m.anime_movie_name_en,
          m.anime_movie_name_cn,
          m.anime_movie_name_roman,
          m.anime_movie_name_jp,
          m.anime_movie_name_alt,
        ]}
        title={(m) => getDisplayName(m, "anime-movie")}
        franchises={allFranchises}
        onPick={applyAnimeMovieEntryAutofill}
        loading={animeMoviesLoading}
      />
      <ExternalSearchBox
        source="MAL"
        searchUrl={endpoints.animeMovie.searchMal}
        onPick={applyMalPick}
      />
      <SectionHeader icon="fa-tag" title="Titles & Naming" />
      <AnimeMovieLineageFields
        f={amf}
        u={uam}
        allFranchises={allFranchises}
        franchiseCollections={franchiseCollections}
      />
      <AnimeMovieFormBody f={amf} u={uam} sources={sources} />
    </div>
  );
}
