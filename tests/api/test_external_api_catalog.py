"""
The external-API coverage catalog and the endpoint that serves it.

The catalog is hand-authored - the fill/overwrite rules live in imperative
code inside app/services/domain/autofill.py and cannot be derived. What CAN
be checked is that it has not drifted away from the things it describes, so
every test below is a drift guard: media keys against PIPELINES, column names
against the model, pipeline flags against the spec, source keys against the
client modules.
"""

import importlib

import pytest
from sqlalchemy import inspect as sa_inspect

from app.services.integrations.catalog import (
    COLUMN_TARGETS,
    EXTERNAL_APIS,
    KEY_MISSING_BEHAVIOUR,
    SERVICES,
    WHEN_ASKED,
    WRITE_RULES,
    WRITE_TARGETS,
    catalog_payload,
)
from app.services.pipelines.specs import PIPELINES
from app.services.rbac.permissions import PERM_MANAGE_OPTIONS


def _writes(coverage):
    for block in coverage.sources:
        for write in block.writes:
            yield block, write


def _writable_fields(model) -> set[str]:
    """
    Every name the Fill pipeline may legally write on this model.

    Wider than the column list, and deliberately so: `cover_image_file` is an
    association proxy onto the entry's `media` row, not a column of the entry's
    own table, and the pipeline writes it exactly as it always did. What the
    guard is for is catching a Write() that names nothing at all, and
    all_orm_descriptors is the set that answers that - it holds columns,
    proxies and hybrids alike.
    """
    return set(sa_inspect(model).all_orm_descriptors.keys())


# ---------------------------------------------------------------------------
# Catalog integrity
# ---------------------------------------------------------------------------


def test_every_media_key_is_a_real_pipeline():
    for coverage in EXTERNAL_APIS:
        assert coverage.key in PIPELINES, coverage.key


def test_every_pipeline_is_covered():
    """A new media type must not silently miss the page."""
    assert {c.key for c in EXTERNAL_APIS} == set(PIPELINES)


@pytest.mark.parametrize("coverage", EXTERNAL_APIS, ids=lambda c: c.key)
def test_column_writes_name_real_columns(coverage):
    columns = _writable_fields(PIPELINES[coverage.key].model)
    for _block, write in _writes(coverage):
        if write.target in COLUMN_TARGETS:
            assert write.field in columns, f"{coverage.key}.{write.field}"


@pytest.mark.parametrize("coverage", EXTERNAL_APIS, ids=lambda c: c.key)
def test_keyed_by_names_a_real_column(coverage):
    columns = _writable_fields(PIPELINES[coverage.key].model)
    assert coverage.keyed_by in columns, coverage.key


@pytest.mark.parametrize("coverage", EXTERNAL_APIS, ids=lambda c: c.key)
def test_every_write_rule_is_declared(coverage):
    for _block, write in _writes(coverage):
        assert write.rule in WRITE_RULES, write.rule


@pytest.mark.parametrize("coverage", EXTERNAL_APIS, ids=lambda c: c.key)
def test_every_source_block_names_a_known_service(coverage):
    for block, _write in _writes(coverage):
        assert block.source in SERVICES, block.source


def test_every_service_client_module_imports():
    for key, service in SERVICES.items():
        assert importlib.import_module(service.module), key


def test_a_multi_source_media_type_declares_how_they_combine():
    anime = next(c for c in EXTERNAL_APIS if c.key == "anime")
    assert len(anime.sources) > 1
    assert anime.combination == "merged"

    # TMDB and OMDb are each asked only for what is empty, outside the bulk
    # Replace - so neither is fetched for every entry.
    for key in ("movie", "tv-show", "cartoon"):
        coverage = next(c for c in EXTERNAL_APIS if c.key == key)
        assert coverage.combination == "as-needed", key

    book = next(c for c in EXTERNAL_APIS if c.key == "book")
    assert book.combination == "either-or"


# ---------------------------------------------------------------------------
# The flags the page shows must be READ off the spec, never re-typed
# ---------------------------------------------------------------------------


def test_pipeline_flags_are_derived_from_the_spec():
    for entry in catalog_payload()["media"]:
        spec = PIPELINES[entry["key"]]
        assert entry["in_fill_all"] is spec.in_fill_all
        assert entry["has_bulk_replace"] is (spec.replace_select is not None)
        assert entry["fill_only"] is spec.fill_only
        assert entry["budget_limited"] is (spec.budget is not None)
        assert entry["label"] == spec.label


def test_comic_has_no_bulk_replace():
    """Game gained one with the Steam source; Comic still has none."""
    by_key = {e["key"]: e for e in catalog_payload()["media"]}
    assert by_key["comic"]["has_bulk_replace"] is False
    assert by_key["game"]["has_bulk_replace"] is True
    assert by_key["studio"]["fill_only"] is True
    assert by_key["comic"]["in_fill_all"] is False


# ---------------------------------------------------------------------------
# The rules themselves - the answer to "what is filled, what is replaced"
# ---------------------------------------------------------------------------


def _rule_for(key, source, field):
    coverage = next(c for c in EXTERNAL_APIS if c.key == key)
    block = next(b for b in coverage.sources if b.source == source)
    return next(w for w in block.writes if w.field == field).rule


def test_mal_ratings_are_the_overwritten_fields():
    assert _rule_for("anime", "tenrai", "mal_rating") == "overwrite"
    assert _rule_for("anime", "tenrai", "mal_rank") == "overwrite"
    assert _rule_for("anime", "tenrai", "release_date_jp") == "fill-only"
    assert _rule_for("anime", "tenrai", "release_date_tw") == "fill-only"
    assert _rule_for("anime", "tenrai", "runtime_min") == "fill-only"


def test_the_overwrite_rule_says_fill_writes_only_when_empty():
    """
    Every overwrite field is Replace's to rewrite and Fill's to write only
    when empty, so the rule says it once rather than each note repeating it.
    """
    description = WRITE_RULES["overwrite"]
    assert "Replace rewrites" in description
    assert "Fill writes it only when empty" in description


def test_fill_writes_the_mal_and_anilist_scores_only_when_empty():
    for key in ("anime", "anime-movie", "manga", "book"):
        coverage = next(c for c in EXTERNAL_APIS if c.key == key)
        for block in coverage.sources:
            for write in block.writes:
                if write.field in {"mal_rating", "mal_rank", "anilist_rating", "anilist_rank",
                                   "anilist_popularity_rank"}:
                    assert write.rule == "overwrite", (key, write.field)


def test_an_anime_movie_takes_its_length_and_release_type_from_mal():
    assert _rule_for("anime-movie", "tenrai", "length_min") == "fill-only"
    assert _rule_for("anime-movie", "tenrai", "release_type") == "conditional"


@pytest.mark.parametrize("key", ["manga", "book"])
def test_manga_and_book_take_the_twitter_link_alone(key):
    fields = {w.field for b, w in _writes(next(c for c in EXTERNAL_APIS if c.key == key))}
    assert "Twitter" in fields and "Official site" not in fields


def test_open_library_fills_both_release_dates():
    assert _rule_for("book", "openlibrary", "release_date_jp") == "fill-only"
    assert _rule_for("book", "openlibrary", "release_date_tw") == "fill-only"


def test_imdb_rating_is_overwritten_and_comes_from_omdb():
    assert _rule_for("movie", "omdb", "imdb_rating") == "overwrite"


def test_a_cartoon_takes_its_runtime_from_tmdb():
    assert _rule_for("cartoon", "tmdb", "runtime_min") == "fill-only"


@pytest.mark.parametrize("key", ["tv-show", "cartoon"])
def test_a_season_entry_gets_its_own_and_the_show_imdb_rating(key):
    assert _rule_for(key, "omdb", "imdb_rating") == "overwrite"
    assert _rule_for(key, "omdb", "imdb_series_rating") == "overwrite"


def test_only_volatile_numbers_are_ever_overwritten():
    """
    The overwrite set is small on purpose: a rating, a rank and this
    collection's own progress. Everything else is fill-only, so nothing a
    person typed is ever rewritten by a pipeline.
    """
    overwritten = {
        write.field
        for coverage in EXTERNAL_APIS
        for _b, write in _writes(coverage)
        if write.rule == "overwrite"
    }
    assert overwritten == {
        "mal_rating",
        "mal_rank",
        "imdb_rating",
        "imdb_series_rating",
        "metacritic_score",
        "hours_played",
        "achievements_earned",
        "anilist_rating",
        "anilist_rank",
        "anilist_popularity_rank",
        "hltb_main",
        "hltb_main_extra",
        "hltb_completionist",
    }


@pytest.mark.parametrize("key", ["game", "h-game"])
def test_the_completion_times_are_howlongtobeats_alone(key):
    """One source per figure: IGDB writes no time, HowLongToBeat all three -
    Replace rewrites them, Fill writes them only where empty."""
    coverage = next(c for c in EXTERNAL_APIS if c.key == key)
    times = {"hltb_main", "hltb_main_extra", "hltb_completionist"}
    igdb = next(b for b in coverage.sources if b.source == "igdb")
    assert not times & {w.field for w in igdb.writes}
    for field in times:
        assert _rule_for(key, "hltb", field) == "overwrite"


@pytest.mark.parametrize("key", ["game", "h-game"])
def test_steams_progress_is_overwritten_and_its_prices_are_not(key):
    assert _rule_for(key, "steam", "achievements_earned") == "overwrite"
    assert _rule_for(key, "steam", "price_original_us") == "fill-only"
    assert _rule_for(key, "steam", "achievements_total") == "fill-only"


def test_an_h_game_has_no_hours_or_metacritic_score_to_write():
    """The mirror of the game's Steam block: the h_game table has neither
    column, so the h-game block declares neither."""
    h_game = next(c for c in EXTERNAL_APIS if c.key == "h-game")
    steam = {w.field for b, w in _writes(h_game) if b.source == "steam"}
    assert not {"hours_played", "metacritic_score"} & steam
    game = next(c for c in EXTERNAL_APIS if c.key == "game")
    assert {"hours_played", "metacritic_score"} <= {
        w.field for b, w in _writes(game) if b.source == "steam"
    }


def test_igdb_tags_an_h_game_with_nothing():
    """An h-game's genre and theme are hand-entered gated vocabularies with no
    aliases: the h-game IGDB block declares them never written, and declares
    no tag write at all. Game's block is the mirror, still alias-resolving
    both."""
    igdb = {
        key: next(
            b
            for b in next(c for c in EXTERNAL_APIS if c.key == key).sources
            if b.source == "igdb"
        )
        for key in ("game", "h-game")
    }
    h_game = {w.field: w for w in igdb["h-game"].writes}
    for field in ("h_game_genre", "h_game_theme"):
        assert h_game[field].rule == "never", field
    assert "game_genre" not in h_game and "game_theme" not in h_game
    assert not [w for w in igdb["h-game"].writes if w.target == "tag" and w.rule != "never"]
    game = {w.field: w for w in igdb["game"].writes}
    for field in ("game_genre", "game_theme"):
        assert (game[field].target, game[field].rule) == ("tag", "alias-tag")


@pytest.mark.parametrize(
    "key,source",
    [
        ("anime", "tenrai"),
        ("anime-movie", "tenrai"),
        ("manga", "tenrai"),
        ("book", "tenrai"),
        ("movie", "tmdb"),
        ("tv-show", "tmdb"),
        ("cartoon", "tmdb"),
    ],
)
def test_mal_and_tmdb_genres_tag_through_the_alias_layer(key, source):
    for field in ("genre_main", "genre_sub", "label"):
        assert _rule_for(key, source, field) == "alias-tag", (key, field)


@pytest.mark.parametrize("key", ["h-comic", "hentai"])
def test_a_gated_mal_type_takes_no_alias_tag(key):
    """The mirror: hentai and h-comic read Tenrai too, and record nothing."""
    coverage = next(c for c in EXTERNAL_APIS if c.key == key)
    assert not [w for _b, w in _writes(coverage) if w.rule == "alias-tag"]


@pytest.mark.parametrize("key", ["tv-show", "cartoon"])
def test_a_tv_show_and_a_cartoon_write_the_same_paths(key):
    """A TV show's Special is routed like a cartoon's, so both carry the
    movie, season and episode paths' writes."""
    coverage = next(c for c in EXTERNAL_APIS if c.key == key)
    assert _rule_for(key, "tmdb", "ep_total") == "conditional"
    assert _rule_for(key, "tmdb", "release_date") == "fill-only"
    assert "Special" in coverage.note


def test_igdb_tags_a_game_into_label_too():
    """A genre or theme whose alias points at Label lands there."""
    assert _rule_for("game", "igdb", "label") == "alias-tag"


def test_images_land_on_local_disk():
    assert "static/covers/" in WRITE_TARGETS["image"]
    assert "Cloud Storage" not in WRITE_TARGETS["image"]


def test_no_tag_write_is_if_absent():
    """Tags follow alias-tag (or never); if-absent is a credit or source row."""
    for coverage in EXTERNAL_APIS:
        for _b, write in _writes(coverage):
            if write.target == "tag":
                assert write.rule in {"alias-tag", "never"}, (coverage.key, write.field)


def test_a_missing_key_is_reported_not_silent():
    """TMDB, OMDb, Comic Vine and IGDB report a missing key as unavailable,
    and Steam names its missing Web API pair."""
    assert "unavailable" in KEY_MISSING_BEHAVIOUR
    assert "Web API credentials not set" in KEY_MISSING_BEHAVIOUR


def test_when_asked_says_a_save_fetches_nothing():
    asked = dict(WHEN_ASKED)
    assert list(asked) == [
        "Save",
        "Autofill & update",
        "Fill",
        "Replace",
        "Download missing covers",
    ]
    assert "fetch nothing" in asked["Save"]
    assert "Fill run for that entry" in asked["Download missing covers"]
    assert catalog_payload()["when_asked"] == [
        {"key": k, "description": v} for k, v in WHEN_ASKED
    ]


def test_the_quota_and_budget_limits_are_stated_on_the_services():
    assert "database" in SERVICES["omdb"].rate_limit
    assert "200 / hour" in SERVICES["comicvine"].rate_limit
    assert "single Replace skips Steam" in SERVICES["steam"].rate_limit


def test_studio_is_fill_only_everywhere():
    studio = next(c for c in EXTERNAL_APIS if c.key == "studio")
    assert all(w.rule != "overwrite" for _b, w in _writes(studio))


# ---------------------------------------------------------------------------
# Endpoint
# ---------------------------------------------------------------------------


def test_endpoint_requires_admin(client):
    assert client.get("/api/constants/external-apis").status_code == 401


def test_endpoint_serves_the_catalog(owner_client):
    body = owner_client.get("/api/constants/external-apis").json()
    assert {e["key"] for e in body["media"]} == set(PIPELINES)
    assert body["services"]
    assert body["rules"]


def test_endpoint_payload_is_json_serialisable(owner_client):
    body = owner_client.get("/api/constants/external-apis").json()
    anime = next(e for e in body["media"] if e["key"] == "anime")
    tenrai = next(b for b in anime["sources"] if b["source"] == "tenrai")
    fields = {w["field"]: w["rule"] for w in tenrai["writes"]}
    assert fields["mal_rating"] == "overwrite"
    assert fields["airing_type"] == "fill-only"


def test_a_catalogue_editor_who_cannot_see_h_comic_is_not_told_it_exists(
    catalog_writer, db_session
):
    """
    The refusal. The `h-comic` label exists (seeded session-wide) and the
    editor's mode carries no label at all - asserted, so the narrowing has a
    hidden type to act on. The mirror is the unrestricted test below.
    """
    from app import models

    assert db_session.query(models.ContentLabel).filter_by(key="h-comic").count() == 1
    narrow = catalog_writer(extra={PERM_MANAGE_OPTIONS})
    body = narrow.get("/api/constants/external-apis").json()
    keys = {e["key"] for e in body["media"]}
    assert "h-comic" not in keys
    # Nothing ungated went with it.
    assert {"anime", "game", "studio"} <= keys


def test_unrestricted_is_told_about_h_comic(owner_client):
    body = owner_client.get("/api/constants/external-apis").json()
    assert "h-comic" in {e["key"] for e in body["media"]}


def test_a_narrow_catalogue_editor_is_not_told_through_the_services_either(
    catalog_writer, db_session
):
    """
    The refusal, on the services list. The h-comic and h-game labels exist
    (seeded session-wide) and the mode carries none - asserted, so there is a
    hidden type to narrow by. A service that feeds gated types only is gone,
    and a shared one no longer names them. The mirror is the next test.
    """
    from app import models

    assert db_session.query(models.ContentLabel).filter(
        models.ContentLabel.key.in_(["h-comic", "h-game", "hentai"])
    ).count() == 3
    body = (
        catalog_writer(extra={PERM_MANAGE_OPTIONS})
        .get("/api/constants/external-apis")
        .json()
    )
    services = {s["key"]: s for s in body["services"]}
    assert "dlsite" not in services
    assert "h-comic" not in services["tenrai"]["feeds"]
    assert "hentai" not in services["tenrai"]["feeds"]
    # Nothing ungated went with them.
    assert "anime" in services["tenrai"]["feeds"]
    assert "igdb" in services


def test_unrestricted_is_told_about_the_gated_services(owner_client):
    body = owner_client.get("/api/constants/external-apis").json()
    services = {s["key"]: s for s in body["services"]}
    assert services["dlsite"]["feeds"] == ["h-game"]
    assert "h-comic" in services["tenrai"]["feeds"]
    assert "hentai" in services["tenrai"]["feeds"]


def test_h_comic_and_hentai_are_filled_by_tenrai_alone(owner_client):
    """Neither AniDB nor E-Hentai is a source. Asked as the owner, who sees
    every gated type, so their absence is not the narrowing at work."""
    body = owner_client.get("/api/constants/external-apis").json()
    services = {s["key"] for s in body["services"]}
    assert "anidb" not in services
    assert "ehentai" not in services
    assert "dlsite" in services
    for key in ("h-comic", "hentai"):
        media = next(e for e in body["media"] if e["key"] == key)
        assert [s["source"] for s in media["sources"]] == ["tenrai"]


def test_a_catalogue_editor_who_cannot_see_hentai_is_not_told_it_exists(
    catalog_writer, db_session
):
    """
    The refusal for the second gated type. The `hentai` label exists (seeded
    session-wide) and the editor's mode carries no label at all - asserted,
    so the narrowing has a hidden type to act on.
    """
    from app import models

    assert db_session.query(models.ContentLabel).filter_by(key="hentai").count() == 1
    narrow = catalog_writer(extra={PERM_MANAGE_OPTIONS})
    keys = {e["key"] for e in narrow.get("/api/constants/external-apis").json()["media"]}
    assert "hentai" not in keys
    assert {"anime", "game", "studio"} <= keys


def test_unrestricted_is_told_about_hentai_and_its_tenrai_writes(owner_client):
    """The mirror, and what the row says: four fill-only fields and the two
    reference links from Tenrai."""
    body = owner_client.get("/api/constants/external-apis").json()
    hentai = next(e for e in body["media"] if e["key"] == "hentai")
    tenrai = next(s for s in hentai["sources"] if s["source"] == "tenrai")
    written = {w["field"]: w["rule"] for w in tenrai["writes"] if w["rule"] != "never"}
    assert written == {
        "airing_status": "fill-only",
        "release_date": "fill-only",
        "ep_total": "fill-only",
        "cover_image_file": "if-empty",
        "Official site": "if-absent",
        "Twitter": "if-absent",
    }


@pytest.mark.parametrize("key", ["person-mal", "person-tmdb"])
def test_the_person_pipelines_are_fill_only_everywhere(key):
    person = next(c for c in EXTERNAL_APIS if c.key == key)
    assert all(w.rule != "overwrite" for _b, w in _writes(person))


def test_person_tmdb_reads_tmdb_by_the_imdb_id():
    person = next(c for c in EXTERNAL_APIS if c.key == "person-tmdb")
    assert person.keyed_by == "imdb_id"
    assert [b.source for b in person.sources] == ["tmdb"]
    assert {w.field for _b, w in _writes(person)} >= {"name_en", "photo_file", "gender"}
