"""
Tests for autofill_comic_from_comicvine.

The Comic Vine fetch and the cover download are both patched out — these tests
lock down the fill-only semantics (never overwrite what the admin typed) rather
than the network layer. Publisher/writer/artist are dropped columns now backed
by media_credit rows, so this needs a real db_session rather than a
SimpleNamespace fake.
"""

import uuid

import pytest

from app import models
from app.services.domain import autofill as autofill_module
from app.services.domain.autofill import autofill_comic_from_comicvine
from app.services.domain.credits import credit_names, replace_credits
from app.services.fetch_report import collecting
from app.services.integrations.comicvine import RecordNotFound

VOLUME_RESULT = {
    "id": 2127,
    "name": "The Amazing Spider-Man",
    "start_year": "1963",
    "count_of_issues": 441,
    "publisher": {"name": "Marvel"},
    "person_credits": [
        {"name": "Stan Lee", "role": "writer"},
        {"name": "Steve Ditko", "role": "penciler"},
    ],
    "image": {"original_url": "https://cv.example/original.jpg"},
}


def make_comic(db_session, **kwargs):
    """A real Comic row with every fillable field blank. Named, because
    every entry needs at least one name."""
    defaults = dict(
        system_id=uuid.uuid4(),
        comic_name_en="The Amazing Spider-Man",
        comicvine_id=2127,
        volume_label=None,
        release_date=None,
        issue_total=None,
        cover_image_file=None,
    )
    defaults.update(kwargs)
    comic = models.Comic(**defaults)
    db_session.add(comic)
    db_session.flush()
    return comic


@pytest.fixture
def patched(monkeypatch):
    """Patches the fetch and the cover download; records the download calls."""
    calls = {"fetch": [], "download": []}

    def fake_fetch(volume_id):
        calls["fetch"].append(volume_id)
        return VOLUME_RESULT

    def fake_download(url, owner_type, system_id):
        calls["download"].append((url, system_id))
        return "downloaded.jpg"

    monkeypatch.setattr(autofill_module, "fetch_comicvine_volume", fake_fetch)
    monkeypatch.setattr(autofill_module, "download_cover_image", fake_download)
    return calls


class TestAutofillComicFromComicvine:
    def test_fills_every_blank_field(self, db_session, patched):
        comic = make_comic(db_session)
        autofill_comic_from_comicvine(comic, db_session)

        assert credit_names(db_session, comic.system_id, "publisher") == ["Marvel"]
        assert credit_names(db_session, comic.system_id, "author") == ["Stan Lee"]
        assert credit_names(db_session, comic.system_id, "illustrator") == ["Steve Ditko"]
        assert comic.release_date == "1963"
        assert comic.issue_total == 441
        assert comic.volume_label == "(1963)"
        assert comic.cover_image_file == "downloaded.jpg"

    def test_does_not_overwrite_admin_entered_values(self, db_session, patched):
        comic = make_comic(db_session, volume_label="Legacy", release_date="1999")
        replace_credits(db_session, "comic", comic.system_id, "author", ["J. M. DeMatteis"])
        replace_credits(db_session, "comic", comic.system_id, "publisher", ["Marvel UK"])
        db_session.flush()

        autofill_comic_from_comicvine(comic, db_session)

        assert credit_names(db_session, comic.system_id, "publisher") == ["Marvel UK"]
        assert credit_names(db_session, comic.system_id, "author") == ["J. M. DeMatteis"]
        assert comic.volume_label == "Legacy"
        assert comic.release_date == "1999"
        # Blank fields are still filled.
        assert credit_names(db_session, comic.system_id, "illustrator") == ["Steve Ditko"]

    @pytest.mark.parametrize("stored", ["1963", "1963-05", "1963-05-01"])
    def test_a_year_never_replaces_a_date_as_full_or_fuller(self, db_session, patched, stored):
        comic = make_comic(db_session, release_date=stored)
        autofill_comic_from_comicvine(comic, db_session)
        assert comic.release_date == stored

    def test_does_not_overwrite_an_existing_cover(self, db_session, patched):
        comic = make_comic(db_session, cover_image_file="my-own-scan.jpg")
        autofill_comic_from_comicvine(comic, db_session)

        assert comic.cover_image_file == "my-own-scan.jpg"
        assert patched["download"] == []

    def test_never_touches_the_english_name(self, db_session, patched):
        """
        comic_name_en is the entry's identity and often a deliberate shorthand;
        Comic Vine's canonical title must not replace it.
        """
        comic = make_comic(db_session, comic_name_en="ASM")
        autofill_comic_from_comicvine(comic, db_session)
        assert comic.comic_name_en == "ASM"

    def test_does_nothing_without_a_comicvine_id(self, db_session, patched):
        comic = make_comic(db_session, comicvine_id=None)
        autofill_comic_from_comicvine(comic, db_session)

        assert patched["fetch"] == []
        assert credit_names(db_session, comic.system_id, "publisher") == []

    def test_leaves_entry_untouched_when_the_volume_is_not_found(self, db_session, monkeypatch):
        monkeypatch.setattr(autofill_module, "fetch_comicvine_volume", lambda vid: None)
        comic = make_comic(db_session)
        autofill_comic_from_comicvine(comic, db_session)
        assert credit_names(db_session, comic.system_id, "publisher") == []

    def test_swallows_fetch_errors_so_one_bad_entry_cannot_abort_a_run(self, db_session, monkeypatch):
        def boom(volume_id):
            raise RuntimeError("connection reset")

        monkeypatch.setattr(autofill_module, "fetch_comicvine_volume", boom)
        comic = make_comic(db_session)

        autofill_comic_from_comicvine(comic, db_session)  # must not raise
        assert credit_names(db_session, comic.system_id, "publisher") == []

    def test_skips_the_cover_when_comicvine_has_only_a_placeholder(self, db_session, monkeypatch):
        result = dict(VOLUME_RESULT)
        result["image"] = {"original_url": "https://cv.example/img/blank.png"}
        monkeypatch.setattr(autofill_module, "fetch_comicvine_volume", lambda vid: result)

        downloads = []
        monkeypatch.setattr(
            autofill_module,
            "download_cover_image",
            lambda url, owner_type, sid: downloads.append(url) or "x.jpg",
        )

        comic = make_comic(db_session)
        autofill_comic_from_comicvine(comic, db_session)

        assert downloads == []
        assert comic.cover_image_file is None

    def test_leaves_cover_blank_when_the_download_fails(self, db_session, monkeypatch):
        monkeypatch.setattr(autofill_module, "fetch_comicvine_volume", lambda vid: VOLUME_RESULT)
        monkeypatch.setattr(autofill_module, "download_cover_image", lambda url, owner_type, sid: None)

        comic = make_comic(db_session)
        autofill_comic_from_comicvine(comic, db_session)
        assert comic.cover_image_file is None


class TestReportsAFailedFetch:
    """A comic with a Comic Vine id whose fetch comes back with nothing is a
    failure, reported - not a quiet no-op."""

    def test_an_unavailable_volume_is_a_failure(self, db_session, monkeypatch):
        monkeypatch.setattr(autofill_module, "fetch_comicvine_volume", lambda vid: None)
        comic = make_comic(db_session)
        with collecting() as report:
            autofill_comic_from_comicvine(comic, db_session)
        assert report.failures == ["Comic Vine: fetch failed (unavailable)"]

    def test_no_such_record_is_a_failure_that_says_so(self, db_session, monkeypatch):
        def missing(volume_id):
            raise RecordNotFound(f"volume {volume_id}")

        monkeypatch.setattr(autofill_module, "fetch_comicvine_volume", missing)
        comic = make_comic(db_session)
        with collecting() as report:
            autofill_comic_from_comicvine(comic, db_session)
        assert report.failures == ["Comic Vine: fetch failed (no such record)"]

    def test_no_id_reports_nothing(self, db_session, patched):
        comic = make_comic(db_session, comicvine_id=None)
        with collecting() as report:
            autofill_comic_from_comicvine(comic, db_session)
        assert report.reasons == []


class TestCreditsMatchedByName:
    def test_an_ambiguous_writer_is_skipped_and_the_rest_is_filled(
        self, db_session, patched
    ):
        """Two people answer to the writer's name: that credit is left for the
        owner, and the artist, publisher and cover after it still land."""
        db_session.add_all(
            [models.Person(name_en="Stan Lee"), models.Person(name_jp="stan lee")]
        )
        db_session.flush()
        comic = make_comic(db_session)

        with collecting() as report:
            autofill_comic_from_comicvine(comic, db_session)

        assert credit_names(db_session, comic.system_id, "author") == []
        assert credit_names(db_session, comic.system_id, "illustrator") == ["Steve Ditko"]
        assert credit_names(db_session, comic.system_id, "publisher") == ["Marvel"]
        assert comic.cover_image_file == "downloaded.jpg"
        assert report.failures == []
        assert report.warnings == [
            "Comic Vine: 'Stan Lee' matches several people; not credited"
        ]

    def test_a_person_found_without_the_role_is_credited_and_named(
        self, db_session, patched
    ):
        person = models.Person(name_en="Stan Lee")
        db_session.add(person)
        db_session.flush()
        comic = make_comic(db_session)

        with collecting() as report:
            autofill_comic_from_comicvine(comic, db_session)

        assert credit_names(db_session, comic.system_id, "author") == ["Stan Lee"]
        db_session.refresh(person)
        assert ("author", "comic") in {(r.role, r.scope) for r in person.roles}
        assert report.warnings == ["Comic Vine: 'Stan Lee' was given the author role"]

    def test_a_person_found_with_the_role_raises_no_warning(self, db_session, patched):
        """The mirror case: the same match, the role already held."""
        other = make_comic(db_session, comicvine_id=None)
        replace_credits(db_session, "comic", other.system_id, "author", ["Stan Lee"])
        comic = make_comic(db_session)

        with collecting() as report:
            autofill_comic_from_comicvine(comic, db_session)

        assert credit_names(db_session, comic.system_id, "author") == ["Stan Lee"]
        assert report.reasons == []

    def test_a_new_person_raises_no_warning(self, db_session, patched):
        comic = make_comic(db_session)
        with collecting() as report:
            autofill_comic_from_comicvine(comic, db_session)
        assert credit_names(db_session, comic.system_id, "author") == ["Stan Lee"]
        assert report.reasons == []


# ---------------------------------------------------------------------------
# The Autofill & update button: the single Replace route
# ---------------------------------------------------------------------------


def test_the_autofill_button_route_fills_a_comic_from_comicvine(
    owner_client, db_session, patched
):
    comic = make_comic(db_session, comic_name_en="ASM", volume_label="Legacy")

    res = owner_client.post(f"/api/data-control/replace/comic/{comic.system_id}")

    assert res.status_code == 200
    assert patched["fetch"] == [2127]
    db_session.expire_all()
    filled = db_session.get(models.Comic, comic.system_id)
    assert filled.issue_total == 441
    # Fill-only, like the Fill Comic pipeline.
    assert filled.volume_label == "Legacy"
    assert credit_names(db_session, comic.system_id, "publisher") == ["Marvel"]


def test_the_autofill_button_route_warns_when_the_hourly_budget_is_spent(
    owner_client, db_session, patched, monkeypatch
):
    """The entry is saved and left as it was; the answer is a 200 warning,
    not an error, so the page keeps the save and says to try later."""
    from app.services.integrations.comicvine import comicvine_rate_limiter

    monkeypatch.setattr(comicvine_rate_limiter, "has_capacity", lambda: False)
    comic = make_comic(db_session, comic_name_en="ASM")

    res = owner_client.post(f"/api/data-control/replace/comic/{comic.system_id}")

    assert res.status_code == 200, res.text
    assert res.json() == {
        "status": "warning",
        "message": "ASM saved, but: Comic Vine: hourly budget spent; try again later",
        "warnings": ["Comic Vine: hourly budget spent; try again later"],
    }
    assert patched["fetch"] == []
    db_session.expire_all()
    assert db_session.get(models.Comic, comic.system_id).issue_total is None


def test_the_autofill_button_route_warns_when_comicvine_fails(
    owner_client, db_session, monkeypatch
):
    def boom(volume_id):
        raise RuntimeError("Comic Vine is down")

    monkeypatch.setattr(autofill_module, "fetch_comicvine_volume", boom)
    comic = make_comic(db_session, comic_name_en="ASM")

    res = owner_client.post(f"/api/data-control/replace/comic/{comic.system_id}")

    assert res.status_code == 200, res.text
    assert res.json()["status"] == "warning"
    assert res.json()["warnings"] == ["Comic Vine: fetch failed (Comic Vine is down)"]
