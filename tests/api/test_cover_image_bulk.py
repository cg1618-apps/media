"""
Bulk cover-image bookkeeping across every table that owns a stored image.

These guard the orphan classifier: an owner missing from the `referenced` union
in bulk_check_unused_cover_images gets its images reported as orphaned, and
bulk_delete_orphaned_cover_images then deletes them from the bucket.

Images are stored at `<owner_type>/<system_id>.jpg`, so every fixture here uses
that key rather than a bare filename.
"""

import uuid

import pytest

import app.models as models
from app.services import calculation
from app.services.integrations.image_manager import cover_key

# (owner_type, model, name_field) for every media table the bulk actions scan.
MEDIA_MODELS = [
    ("anime", models.Anime, "anime_name_en"),
    ("anime-movie", models.AnimeMovies, "anime_movie_name_en"),
    ("cartoon", models.Cartoon, "cartoon_name_en"),
    ("movie", models.Movies, "movie_name_en"),
    ("tv-show", models.TVShows, "tv_name_en"),
    ("manga", models.Manga, "manga_name_en"),
    ("book", models.Book, "book_name_en"),
    ("comic", models.Comic, "comic_name_en"),
    ("game", models.Game, "game_name_en"),
    ("h-comic", models.HComic, "h_comic_name_en"),
    ("hentai", models.Hentai, "hentai_name_en"),
    ("h-game", models.HGame, "h_game_name_en"),
]
IDS = [m.__tablename__ for _, m, _ in MEDIA_MODELS]

# The non-media tables that share the same storage: portraits and logos. They
# have no cover_image_file, which is exactly why they were being reported as
# orphaned - and then deleted.
ENTITY_MODELS = [
    ("staff", models.Person, "name_en", "photo_file"),
    ("character", models.Character, "name_en", "photo_file"),
    ("publisher", models.Publisher, "name_en", "logo_file"),
    ("studio", models.Studio, "name_en", "logo_file"),
]
ENTITY_IDS = [owner for owner, _, _, _ in ENTITY_MODELS]


def _listing(*keys):
    """Stand-in for list_all_cover_images, which takes an optional owner filter."""

    def _list(owner_type=None):
        return [k for k in keys if owner_type is None or k.startswith(f"{owner_type}/")]

    return _list


@pytest.mark.parametrize("owner,model,name_field", MEDIA_MODELS, ids=IDS)
def test_a_stamped_cover_is_never_orphaned(
    db_session, monkeypatch, owner, model, name_field
):
    system_id = uuid.uuid4()
    key = cover_key(owner, str(system_id))
    db_session.add(
        model(
            **{
                "system_id": system_id,
                name_field: "Cover Owner",
                "cover_image_file": key,
            }
        )
    )
    db_session.flush()

    monkeypatch.setattr(calculation, "list_all_cover_images", _listing(key))

    result = calculation.bulk_check_unused_cover_images(db_session)
    assert result["orphaned"] == []
    assert result["should_use"] == []


@pytest.mark.parametrize("owner,model,name_field", MEDIA_MODELS, ids=IDS)
def test_an_unstamped_cover_is_reported_as_should_use_not_orphaned(
    db_session, monkeypatch, owner, model, name_field
):
    # cover_image_file is NULL, so the file is not in `referenced` - it must
    # still be matched to its entry through the owner map rather than deleted.
    system_id = uuid.uuid4()
    key = cover_key(owner, str(system_id))
    db_session.add(model(**{"system_id": system_id, name_field: "Cover Owner"}))
    db_session.flush()

    monkeypatch.setattr(calculation, "list_all_cover_images", _listing(key))

    result = calculation.bulk_check_unused_cover_images(db_session)
    assert result["orphaned"] == []
    assert [e["system_id"] for e in result["should_use"]] == [str(system_id)]


@pytest.mark.parametrize(
    "owner,model,name_field,column", ENTITY_MODELS, ids=ENTITY_IDS
)
def test_a_portrait_or_logo_is_never_orphaned(
    db_session, monkeypatch, owner, model, name_field, column
):
    """Regression: these tables were absent from the scan, so every portrait
    and logo was reported as orphaned and deleted by the orphan sweep."""
    system_id = uuid.uuid4()
    key = cover_key(owner, str(system_id))
    db_session.add(
        model(**{"system_id": system_id, name_field: "Named Entity", column: key})
    )
    db_session.flush()

    monkeypatch.setattr(calculation, "list_all_cover_images", _listing(key))

    result = calculation.bulk_check_unused_cover_images(db_session)
    assert result["orphaned"] == []
    assert result["should_use"] == []


def test_a_casting_override_photo_is_never_orphaned(db_session, monkeypatch):
    """A casting may carry its own photo of a character; it lives in the same
    storage under the character folder and is referenced from that column."""
    character_id = uuid.uuid4()
    db_session.add(models.Character(system_id=character_id, name_en="Yuki"))
    anime = models.Anime(system_id=uuid.uuid4(), anime_name_en="Cast In")
    db_session.add(anime)
    db_session.flush()

    override = cover_key("character", str(uuid.uuid4()))
    db_session.add(
        models.CharacterCasting(
            character_id=character_id,
            media_type="anime",
            entry_id=anime.system_id,
            photo_file=override,
        )
    )
    db_session.flush()

    monkeypatch.setattr(calculation, "list_all_cover_images", _listing(override))

    result = calculation.bulk_check_unused_cover_images(db_session)
    assert result["orphaned"] == []


@pytest.mark.parametrize("owner,model,name_field", MEDIA_MODELS, ids=IDS)
def test_bulk_set_cover_image_fields_stamps_every_media_type(
    db_session, monkeypatch, owner, model, name_field
):
    system_id = uuid.uuid4()
    entry = model(**{"system_id": system_id, name_field: "Cover Owner"})
    db_session.add(entry)
    db_session.flush()

    monkeypatch.setattr(calculation, "cover_image_exists", lambda owner_type, sid: True)
    # commit() would end the test transaction; the assertion only needs the
    # in-session value, so keep the write local.
    monkeypatch.setattr(db_session, "commit", lambda: None)

    calculation.bulk_set_cover_image_fields(db_session)
    assert entry.cover_image_file == f"{owner}/{system_id}.jpg"


def test_orphan_deletion_only_touches_unreferenced_files(db_session, monkeypatch):
    comic_id = uuid.uuid4()
    key = cover_key("comic", str(comic_id))
    db_session.add(
        models.Comic(
            system_id=comic_id,
            comic_name_en="Amazing Spider-Man",
            cover_image_file=key,
        )
    )
    db_session.flush()

    stray = cover_key("comic", str(uuid.uuid4()))
    monkeypatch.setattr(calculation, "list_all_cover_images", _listing(key, stray))
    deleted = []
    monkeypatch.setattr(
        "app.services.integrations.image_manager.delete_cover_image",
        lambda owner_type, sid: deleted.append((owner_type, sid)),
    )

    result = calculation.bulk_delete_orphaned_cover_images(db_session)
    assert result["deleted_count"] == 1
    assert deleted == [("comic", stray.split("/")[1][:-4])]


def _missing(db_session, monkeypatch, model, owner, **columns):
    """An entry whose stamped cover file is gone."""
    system_id = uuid.uuid4()
    db_session.add(
        model(system_id=system_id, cover_image_file=cover_key(owner, str(system_id)), **columns)
    )
    db_session.flush()
    monkeypatch.setattr(calculation, "cover_image_exists", lambda owner_type, sid: False)
    monkeypatch.setattr(db_session, "commit", lambda: None)
    return db_session.get(model, system_id)


def _downloads(monkeypatch):
    """The CDN: every url downloads, and the key names the url."""
    from app.services.domain import covers

    monkeypatch.setattr(
        covers, "download_cover_image", lambda url, owner, sid: f"{owner}/{sid}.jpg?{url}"
    )


def test_download_missing_covers_refetches_comics(db_session, monkeypatch):
    from app.services.domain import covers

    comic = _missing(db_session, monkeypatch, models.Comic, "comic",
                     comic_name_en="Amazing Spider-Man", comicvine_id=1234)
    monkeypatch.setattr(
        covers, "fetch_comicvine_volume",
        lambda vid: {"image": {"original_url": "https://cv.test/c.jpg"}, "count_of_issues": 9},
    )
    _downloads(monkeypatch)

    result = calculation.bulk_download_missing_covers(db_session, system_ids=[str(comic.system_id)])

    assert comic.cover_image_file.startswith("comic/")
    assert comic.issue_total is None
    assert "Downloaded 1 of 1" in result["message"]


def test_download_missing_covers_skips_comics_without_comicvine_id(
    db_session, monkeypatch
):
    from app.services.domain import covers

    comic = _missing(db_session, monkeypatch, models.Comic, "comic", comic_name_en="Homemade Zine")
    monkeypatch.setattr(
        covers, "fetch_comicvine_volume",
        lambda vid: pytest.fail("should not fetch without a comicvine_id"),
    )

    result = calculation.bulk_download_missing_covers(db_session, system_ids=[str(comic.system_id)])
    assert "Downloaded 0 of 1" in result["message"]
    assert "1 skipped" in result["message"]


def test_check_cover_image_reports_a_game_whose_file_is_gone(db_session, monkeypatch):
    """The missing-file scan hand-lists its models; Game was never added, so a
    game with a stamped cover and no file was silently never checked."""
    game_id = uuid.uuid4()
    db_session.add(
        models.Game(
            system_id=game_id,
            game_name_en="Hollow Knight",
            cover_image_file=cover_key("game", str(game_id)),
        )
    )
    db_session.flush()

    monkeypatch.setattr(calculation, "list_all_cover_images", _listing())
    monkeypatch.setattr(
        calculation, "cover_image_exists", lambda owner_type, sid: False
    )

    result = calculation.bulk_check_cover_image(db_session)
    assert [m["system_id"] for m in result["missing"]] == [str(game_id)]
    assert result["total_checked"] == 1


def test_download_missing_covers_falls_back_to_steam_for_games(db_session, monkeypatch):
    """IGDB first, then Steam's capsule while the cover is still empty - and a
    game linked only to Steam is re-fetched rather than skipped."""
    from app.services.domain import covers

    igdb_game = _missing(db_session, monkeypatch, models.Game, "game",
                         game_name_en="Hollow Knight", steam_appid=367520, igdb_id=1234)
    steam_game = _missing(db_session, monkeypatch, models.Game, "game",
                          game_name_en="Hollow Knight", steam_appid=367520)

    calls = []

    def fake_igdb(entry):
        calls.append(("igdb", entry.system_id))

    def fake_steam(entry):
        calls.append(("steam", entry.system_id))
        entry.cover_image_file = cover_key("game", str(entry.system_id))

    def fake_header(entry):
        calls.append(("header", entry.system_id))

    monkeypatch.setitem(
        covers.COVER_SOURCES,
        "game",
        (
            (covers._has("igdb_id"), covers._game_cover("IGDB", fake_igdb)),
            (covers._has("steam_appid"), covers._game_cover("Steam", fake_steam)),
            (covers._has("steam_appid"), covers._game_cover("Steam", fake_header)),
        ),
    )

    result = calculation.bulk_download_missing_covers(
        db_session, system_ids=[str(igdb_game.system_id), str(steam_game.system_id)]
    )
    assert sorted(calls, key=str) == sorted(
        [
            ("igdb", igdb_game.system_id),
            ("steam", igdb_game.system_id),
            ("steam", steam_game.system_id),
        ],
        key=str,
    )
    assert calls.index(("igdb", igdb_game.system_id)) < calls.index(("steam", igdb_game.system_id))
    assert "Downloaded 2 of 2" in result["message"]


def test_download_missing_covers_skips_games_without_any_id(db_session, monkeypatch):
    """No igdb_id and no steam_appid: there is nothing to fetch from."""
    game = _missing(db_session, monkeypatch, models.Game, "game", game_name_en="Some Itch Game")

    result = calculation.bulk_download_missing_covers(db_session, system_ids=[str(game.system_id)])
    assert "Downloaded 0 of 1" in result["message"]
    assert "1 skipped" in result["message"]


# A Tenrai record rich in everything a Fill would write.
_RICH_MAL = {
    "type": "Other",
    "status": "Finished Airing",
    "aired": {"prop": {"from": {"day": 1, "month": 1, "year": 2020}}},
    "duration": "1 hr 40 min",
    "score": 8.0,
    "rank": 10,
    "episodes": 3,
    "published": {"prop": {"from": {"day": 1, "month": 1, "year": 2020}}},
    "volumes": 5,
    "chapters": 40,
    "external": [{"name": "Twitter", "url": "https://twitter.com/x"}],
    "studios": [
        {"mal_id": 11, "name": "Madhouse", "url": "https://myanimelist.net/anime/producer/11"}
    ],
    "authors": [
        {"mal_id": 22, "name": "Doe, Jane", "url": "https://myanimelist.net/people/22",
         "role": "Story"}
    ],
    "images": {"jpg": {"image_url": "https://cdn.test/mal.jpg"}},
}


@pytest.mark.parametrize(
    "model, owner, columns, untouched",
    [
        # Airing type Other is fetched too.
        (models.Anime, "anime", {"anime_name_en": "A", "airing_type": "Other"},
         ("airing_status", "mal_rating", "ep_total", "release_date_jp")),
        (models.AnimeMovies, "anime-movie", {"anime_movie_name_en": "M"},
         ("mal_rating", "length_min", "release_date_jp", "release_type")),
        (models.Manga, "manga", {"manga_name_en": "G"},
         ("serialization_status", "mal_rating", "vol_total")),
        (models.Hentai, "hentai", {"hentai_name_en": "H"}, ("airing_status", "ep_total")),
        (models.HComic, "h-comic", {"h_comic_name_en": "C"},
         ("serialization_status", "release_date")),
        (models.Book, "book", {"book_name_en": "B", "mal_link": "https://myanimelist.net/manga/1"},
         ("serialization_status", "mal_rating")),
    ],
)
def test_download_missing_covers_writes_the_cover_only(
    db_session, monkeypatch, model, owner, columns, untouched
):
    from app.services.domain import covers

    entry = _missing(db_session, monkeypatch, model, owner, mal_id=1, **columns)
    monkeypatch.setattr(covers, "fetch_tenrai_anime_data", lambda mal_id: _RICH_MAL)
    monkeypatch.setattr(covers, "fetch_tenrai_manga_novel_data", lambda mal_id: _RICH_MAL)
    _downloads(monkeypatch)
    before = {c: getattr(entry, c) for c in untouched}

    result = calculation.bulk_download_missing_covers(
        db_session, system_ids=[str(entry.system_id)]
    )

    assert "Downloaded 1 of 1" in result["message"]
    assert entry.cover_image_file.endswith("https://cdn.test/mal.jpg")
    assert {c: getattr(entry, c) for c in untouched} == before
    db_session.flush()
    assert db_session.query(models.MediaSource).filter_by(media_id=entry.system_id).count() == 0
    assert db_session.query(models.MediaCredit).filter_by(media_id=entry.system_id).count() == 0


def test_a_book_with_no_mal_cover_takes_the_open_library_cover(db_session, monkeypatch):
    from app.services.domain import covers

    book = _missing(db_session, monkeypatch, models.Book, "book", book_name_en="B",
                    mal_id=1, openlibrary_id="OL1W")
    monkeypatch.setattr(covers, "fetch_tenrai_manga_novel_data", lambda mal_id: {"images": {}})
    monkeypatch.setattr(covers, "fetch_openlibrary_work", lambda work_id, **kw: {"work": {}})
    monkeypatch.setattr(
        covers, "map_openlibrary_to_book_data",
        lambda raw: {"cover_image_url": "https://ol.test/123.jpg"},
    )
    _downloads(monkeypatch)

    calculation.bulk_download_missing_covers(db_session, system_ids=[str(book.system_id)])
    assert book.cover_image_file.endswith("https://ol.test/123.jpg")


def test_a_cover_referenced_only_by_the_media_row_is_not_orphaned(
    db_session, monkeypatch
):
    """
    The nine entry tables no longer store cover_image_file - `media` does. The
    orphan scan must therefore read it from there, or every entry cover in
    storage is reported as a stray and bulk_delete_orphaned_cover_images
    deletes the lot.
    """
    a = models.Anime(anime_name_cn="有封面")
    db_session.add(a)
    db_session.flush()
    key = cover_key("anime", str(a.system_id))
    a.cover_image_file = key
    db_session.flush()

    monkeypatch.setattr(calculation, "list_all_cover_images", lambda: [key])

    result = calculation.bulk_check_unused_cover_images(db_session)

    assert result["orphaned"] == []
    assert result["should_use"] == []


def test_the_cover_is_stored_on_the_media_row(db_session):
    """cover_image_file on an entry is a proxy onto its media row."""
    a = models.Anime(anime_name_cn="封面位置")
    a.cover_image_file = "anime/x.jpg"
    db_session.add(a)
    db_session.flush()

    assert "cover_image_file" not in models.Anime.__table__.columns
    assert (
        db_session.query(models.Media)
        .filter_by(system_id=a.system_id)
        .one()
        .cover_image_file
        == "anime/x.jpg"
    )


@pytest.mark.parametrize(
    "model, owner, columns",
    [
        (models.Cartoon, "cartoon", {"cartoon_name_en": "Holiday Special", "airing_type": "Special"}),
        (models.TVShows, "tv-show", {"tv_name_en": "Holiday Special", "airing_type": "Special"}),
    ],
)
def test_a_special_takes_its_show_poster_from_tmdb_alone(db_session, monkeypatch, model, owner, columns):
    """A Special TMDB calls an episode is covered with its show's poster, and
    the cover download asks OMDb nothing: it holds no image, and its daily
    quota is spent only on ratings."""
    from app.services.domain import covers

    entry = _missing(db_session, monkeypatch, model, owner, imdb_id="tt0000900", **columns)
    monkeypatch.setattr(
        covers, "fetch_tmdb_data",
        lambda imdb_id: {
            "_media_type": "episode", "air_date": "2019-12-24", "still_path": "/still.jpg",
            "_show": {"poster_path": "/show.jpg"},
        },
    )
    assert not hasattr(covers, "fetch_omdb_data")
    _downloads(monkeypatch)

    calculation.bulk_download_missing_covers(db_session, system_ids=[str(entry.system_id)])
    assert entry.cover_image_file.endswith("https://image.tmdb.org/t/p/w500/show.jpg")
